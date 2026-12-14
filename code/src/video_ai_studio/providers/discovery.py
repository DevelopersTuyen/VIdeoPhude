"""Public indexed video discovery, with an optional official Brave Search API.

Search snippets are evidence from a web index, not platform-wide trending statistics.
No login, captcha bypass, private platform endpoint or invented video is used.
"""

import asyncio
import base64
import contextlib
import html
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from video_ai_studio.domain.content import (
    ResearchResults,
    VideoReference,
    ranked_references,
    video_url,
)
from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.research_browser import browser_index_rows
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.publishing import split_hashtags


def platform_search_url(platform, query):
    encoded = quote(query, safe="")
    return {
        "tiktok": "https://www.tiktok.com/search?q=" + encoded,
        "douyin": "https://www.douyin.com/search/" + encoded,
        "youtube": "https://www.youtube.com/results?search_query=" + encoded,
        "rednote": "https://www.xiaohongshu.com/search_result?keyword=" + encoded,
    }[platform]


INDEX_SCOPES = {
    "youtube": ("youtube.com/watch", "youtube.com/shorts", "youtu.be"),
    "tiktok": ("tiktok.com/@",),
    "douyin": ("douyin.com/video",),
    "rednote": ("xiaohongshu.com/explore", "rednote.com/discovery/item"),
}


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain(value):
    parser = PlainHTML()
    parser.feed(str(value))
    return " ".join(" ".join(parser.parts).split())


def unwrap_bing(value):
    if value.startswith("https://www.bing.com/ck/a?"):
        wrapped = parse_qs(urlsplit(html.unescape(value)).query).get("u", [""])[0]
        if wrapped.startswith("a1"):
            try:
                raw = wrapped[2:]
                return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode()
            except (ValueError, UnicodeDecodeError):
                return ""
    return value


def references(rows, platform, source):
    results, seen = [], set()
    for row in rows:
        raw = unwrap_bing(html.unescape(str(row.get("url", ""))))
        parsed = urlsplit(raw)
        if parsed.hostname in {"www.google.com", "google.com"} and parsed.path == "/url":
            raw = parse_qs(parsed.query).get("q", parse_qs(parsed.query).get("url", [""]))[0]
        url = video_url(raw, platform)
        title = plain(row.get("title", ""))[:1000]
        if not url or not title:
            continue
        extra = row.get("extra_snippets", [])
        snippet = plain(
            str(row.get("description", ""))
            + " "
            + " ".join(value for value in extra if isinstance(value, str))
            if isinstance(extra, list)
            else row.get("description", "")
        )[:1800]
        tags = split_hashtags(title + " " + snippet)[1]
        item = VideoReference(platform, url, title, snippet, tags, source)
        if item.identity not in seen:
            results.append(item)
            seen.add(item.identity)
    return results


def rss_rows(body):
    try:
        root = ET.fromstring(body)
        return [
            {
                "url": item.findtext("link", ""),
                "title": item.findtext("title", ""),
                "description": item.findtext("description", ""),
            }
            for item in root.findall(".//item")
        ]
    except ET.ParseError as exc:
        raise WorkflowError("content.search_blocked") from exc


def bing_html_rows(body):
    # Restrict extraction to organic result cards, never ads, navigation or page scripts.
    rows = []
    for block in re.split(r'<li\b[^>]*class="b_algo"[^>]*>', body)[1:]:
        heading = re.search(
            r'<h2\b[^>]*>.*?<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S | re.I
        )
        if heading:
            description = re.search(r"<p\b[^>]*>(.*?)</p>", block, re.S | re.I)
            rows.append(
                {
                    "url": heading[1],
                    "title": heading[2],
                    "description": description[1] if description else "",
                }
            )
    return rows


async def _download(url, params, headers, cancel):
    import httpx

    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
        async with client.stream("GET", url, params=params, headers=headers) as response:
            if response.status_code in {401, 403}:
                raise WorkflowError(
                    "content.search_auth" if "api.search.brave" in url else "content.search_blocked"
                )
            if response.status_code == 429:
                raise WorkflowError("content.search_limit")
            if response.status_code not in {200, 422}:
                raise WorkflowError("content.search_failed")
            data = bytearray()
            async for chunk in response.aiter_bytes():
                check_cancel(cancel)
                data.extend(chunk)
                if len(data) > 2_500_000:
                    raise WorkflowError("content.search_failed")
            if response.status_code == 422:
                import json

                try:
                    code = json.loads(data).get("error", {}).get("code", "")
                except (ValueError, TypeError, AttributeError):
                    code = ""
                raise WorkflowError(
                    "content.search_auth"
                    if str(code).startswith("SUBSCRIPTION_TOKEN")
                    else "content.search_failed"
                )
            return data.decode("utf8", errors="replace")


def fetch(url, params, headers, cancel):
    import httpx

    async def run():
        task = asyncio.create_task(_download(url, params, headers, cancel))
        try:
            while not task.done():
                check_cancel(cancel)
                await asyncio.wait({task}, timeout=0.1)
            check_cancel(cancel)
            return await task
        finally:
            if not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    network_policy().require_internet()
    try:
        with network_policy().operation(cancel):
            return asyncio.run(run())
    except httpx.HTTPError as exc:
        raise WorkflowError("content.search_failed") from exc


class IndexedVideoSearch:
    def __init__(self, api_key="", requester=fetch, browser_fallback=browser_index_rows):
        self.api_key = api_key
        self.requester = requester
        self.browser_fallback = browser_fallback

    @staticmethod
    def _fatal(error):
        return error.key.startswith("network.") or error.key in {
            "status.cancelled",
            "content.browser_cleanup_failed",
        }

    def _batches(self, platform, phrase, language, query, cancel):
        """Bounded recovery. A blocked RSS request must not skip the other sources."""
        import json

        site = " OR ".join("site:" + scope for scope in INDEX_SCOPES[platform])
        literal = re.sub(r'["\r\n]', " ", phrase).strip()
        exact, natural = f'({site}) "{literal}"', f"({site}) {literal}"
        terms = (exact, natural)
        if self.api_key:
            for term in terms:
                for offset in range(2):
                    check_cancel(cancel)
                    source = "https://api.search.brave.com/res/v1/web/search"
                    params = {
                        "q": term,
                        "count": 20,
                        "country": query.country,
                        "offset": offset,
                        "extra_snippets": "true",
                    }
                    if language:
                        params["search_lang"] = "zh-hans" if language == "zh" else language
                    if query.days:
                        params["freshness"] = "pw" if query.days == 7 else "pm"
                    try:
                        data = json.loads(
                            self.requester(
                                source, params, {"X-Subscription-Token": self.api_key}, cancel
                            )
                        )
                        rows = data.get("web", {}).get("results", [])
                        yield (
                            rows,
                            source + "?" + urlencode({"q": term, "offset": offset}),
                            term,
                            None,
                        )
                        if not data.get("query", {}).get("more_results_available"):
                            break
                    except WorkflowError as error:
                        if self._fatal(error):
                            raise
                        yield [], source, term, error.key
                        if error.key in {"content.search_auth", "content.search_limit"}:
                            return
                        break
                    except (ValueError, KeyError, TypeError, AttributeError):
                        yield [], source, term, "content.search_failed"
                        break
            return

        source = "https://www.bing.com/search"
        for term, kind in ((exact, "rss"), (natural, "rss"), (natural, "html")):
            check_cancel(cancel)
            network_policy().require_internet()
            params = {
                "q": term,
                "setlang": language or query.language,
                "mkt": {"VN": "vi-VN", "CN": "zh-CN", "US": "en-US", "ALL": "en-US"}[query.country],
            }
            if kind == "rss":
                params["format"] = "rss"
            if query.days:
                params["qft"] = 'interval="7"' if query.days == 7 else 'interval="9"'
            try:
                body = self.requester(source, params, {}, cancel)
                rows = rss_rows(body) if kind == "rss" else bing_html_rows(body)
                yield rows, source + "?" + urlencode({"q": term}), term, None
            except WorkflowError as error:
                if self._fatal(error):
                    raise
                yield [], source, term, error.key
                if error.key == "content.search_limit":
                    break
            except (ValueError, KeyError, TypeError, AttributeError):
                yield [], source, term, "content.search_failed"
        if self.browser_fallback:
            check_cancel(cancel)
            network_policy().require_internet()
            try:
                rows, source = self.browser_fallback(
                    natural,
                    language or query.language,
                    cancel,
                    days=query.days,
                    country=query.country,
                )
                yield rows, source, natural, None
            except WorkflowError as error:
                if self._fatal(error):
                    raise
                yield [], "https://www.google.com/search", natural, error.key
            except (ValueError, KeyError, TypeError, AttributeError):
                yield [], "https://www.google.com/search", natural, "content.search_failed"

    def search(self, query, report, cancel):
        phrases = query.search_phrases()
        network_policy().require_internet()
        check_cancel(cancel)
        results = ResearchResults(query)
        rejected = set()
        for index, platform in enumerate(query.platforms):
            buckets, error = [], None
            rejected_before = len(rejected)
            for phrase_index, (language, phrase) in enumerate(phrases):
                check_cancel(cancel)
                bucket = []
                report(
                    Progress(
                        "research",
                        percent=round(
                            (index * len(phrases) + phrase_index)
                            / (len(query.platforms) * len(phrases))
                            * 95
                        ),
                        message="content.searching_phrase",
                        params={"platform": platform, "query": phrase},
                    )
                )
                for rows, source, term, failure in self._batches(
                    platform, phrase, language, query, cancel
                ):
                    percent = round(
                        (index * len(phrases) + phrase_index)
                        / (len(query.platforms) * len(phrases))
                        * 95
                    )
                    report(
                        Progress(
                            "research",
                            percent=percent,
                            message="content.searching_phrase",
                            params={"platform": platform, "query": term},
                        )
                    )
                    accepted = []
                    for item in references(rows, platform, source):
                        if query.score(item.title, item.snippet):
                            accepted.append(item)
                        else:
                            rejected.add(item.identity)
                    bucket = ranked_references(query, [*bucket, *accepted])
                    results.attempts.append(
                        {
                            "platform": platform,
                            "source": source.split("?")[0],
                            "query": term,
                            "raw": len(rows),
                            "accepted": len(accepted),
                            "error": failure or "",
                        }
                    )
                    if failure:
                        error = failure
                    if len(bucket) >= query.limit:
                        break
                buckets.append(bucket)
                if error == "content.search_auth":
                    break
            # Interleave languages before stable relevance sorting so equally
            # relevant hits do not all come from the first selected language.
            combined = [
                bucket[row]
                for row in range(max((len(b) for b in buckets), default=0))
                for bucket in buckets
                if row < len(bucket)
            ]
            collected = ranked_references(query, combined, limit=query.limit)
            results.items.extend(collected)
            results.filtered_count = len(rejected)
            if not collected:
                results.issues[platform] = error or (
                    "content.search_irrelevant"
                    if len(rejected) > rejected_before
                    else "content.search_empty"
                )
            report(
                Progress(
                    "research",
                    percent=round((index + 1) / len(query.platforms) * 95),
                    message="content.platform_found",
                    params={"count": len(results.items), "research_results": results.to_dict()},
                )
            )
        check_cancel(cancel)
        report(
            Progress("research", "done", 100, "content.search_done", {"count": len(results.items)})
        )
        return results
