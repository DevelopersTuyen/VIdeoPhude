"""Read public platform search pages headlessly and close the owned browser before 100%."""

import asyncio
import socket
from time import monotonic, sleep
from urllib.parse import parse_qs, unquote, urlsplit

from video_ai_studio.domain.content import ResearchQuery, ResearchResults, ranked_references
from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.discovery import platform_search_url, references
from video_ai_studio.providers.guest_browser import browser_session
from video_ai_studio.services.connectivity import network_policy

PLATFORM_INSPECT = r"""((platform) => {
  const selectors = {
    youtube: 'a[href*="/watch?v="], a[href*="/shorts/"]',
    tiktok: 'a[href*="/video/"]',
    douyin: 'a[href*="/video/"], a[href*="modal_id="]',
    rednote: 'a[href*="/explore/"], a[href*="/discovery/item/"]'
  };
  const selector = selectors[platform];
  const visible = e => e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const dialogs = [...document.querySelectorAll('[role="dialog"], [aria-modal="true"]')].filter(visible);
  const verification = /captcha|verifycenter|\/sorry\//i.test(location.pathname)
    || /captcha|security verification|unusual traffic|安全验证|验证码/i.test(document.title)
    || /our systems have detected unusual traffic|verify you are human/i.test(document.body?.innerText || '');
  const login = dialogs.some(d => /log in|sign in|登录|登入|đăng nhập/i.test(d.innerText))
    || /\/(login|passport|signin)(\/|$)/i.test(location.pathname);
  const text = (document.body?.innerText || '').slice(0, 5000);
  const restricted = /安全限制|access denied|访问受限|IP at risk|request blocked/i.test(document.title + '\n' + text);
  const unavailable = /something went wrong|something wrong with the server|service unavailable/i.test(text);
  const rows = [];
  for (const a of [...document.querySelectorAll(selector)].filter(visible).slice(0, 100)) {
    let card = a.closest('ytd-video-renderer, ytd-rich-item-renderer, ytd-grid-video-renderer, '
      + 'yt-lockup-view-model, ytm-shorts-lockup-view-model, ytd-reel-item-renderer, '
      + 'section.note-item, [data-e2e="search_top-item"], '
      + '[data-e2e="search-card-container"], [data-e2e="search-common-link"]');
    if (!card) {
      card = a;
      for (let i = 0; i < 4 && card.parentElement; i++) {
        const parent = card.parentElement;
        if (parent.querySelectorAll(selector).length > 4 || (parent.innerText || '').length > 2500) break;
        card = parent;
      }
    }
    const heading = card.querySelector('#video-title, [data-e2e="search-card-video-caption"], '
      + '[data-e2e="video-desc"], .title, h3, h2');
    const title = heading?.innerText || a.getAttribute('title') || a.getAttribute('aria-label')
      || a.innerText || a.querySelector('img')?.getAttribute('alt') || '';
    rows.push({url: a.href, title: title.trim().slice(0, 1000),
      description: (card.innerText || '').trim().slice(0, 1800)});
  }
  return {url: location.href, verification, login, restricted, unavailable, rows, ready: document.readyState};
})"""


def current_search_page(current, source, platform):
    """Do not read stale cards before the new navigation reaches its search URL."""
    try:
        actual, expected = urlsplit(current), urlsplit(source)
        if actual.scheme != "https":
            return False
        hosts = {expected.hostname}
        if platform == "rednote":
            hosts.update({"www.rednote.com", "www.xiaohongshu.com"})
        if actual.hostname not in hosts:
            return False
        key = {"youtube": "search_query", "tiktok": "q", "rednote": "keyword"}.get(platform)
        if key:
            return parse_qs(actual.query).get(key) == parse_qs(expected.query).get(key)
        return unquote(actual.path).rstrip("/") == unquote(expected.path).rstrip("/")
    except ValueError:
        return False


class NativeSearchPage:
    def __init__(self, port, *, timeout=28, pause=0.6, scrolls=6):
        self.port, self.timeout, self.pause, self.scrolls = port, timeout, pause, scrolls
        self.client = self.socket = None
        self.sequence = 0

    @property
    def endpoint(self):
        return f"http://127.0.0.1:{self.port}"

    def _socket_url(self, value, kind):
        url = urlsplit(value)
        if (
            url.scheme != "ws"
            or url.hostname != "127.0.0.1"
            or url.port != self.port
            or not url.path.startswith("/devtools/" + kind + "/")
        ):
            raise WorkflowError("content.search_failed")
        return value

    async def __aenter__(self):
        import aiohttp

        self.client = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8), trust_env=False)
        try:
            async with self.client.put(self.endpoint + "/json/new?about:blank") as response:
                target = await response.json()
            self.socket = await self.client.ws_connect(
                self._socket_url(target["webSocketDebuggerUrl"], "page"), max_msg_size=2_500_000
            )
            return self
        except BaseException:
            await self.client.close()
            raise

    async def __aexit__(self, *_):
        if self.socket:
            await self.socket.close()
        if self.client:
            await self.client.close()

    async def rpc(self, method, params, cancel):
        check_cancel(cancel)
        network_policy().require_internet()
        self.sequence += 1
        identifier = self.sequence
        await self.socket.send_json({"id": identifier, "method": method, "params": params})
        deadline = monotonic() + 8
        while monotonic() < deadline:
            check_cancel(cancel)
            network_policy().require_internet()
            try:
                message = await self.socket.receive_json(timeout=0.15)
            except TimeoutError:
                continue
            if message.get("id") == identifier:
                if "error" in message:
                    detail = str(message["error"].get("message", "")).lower()
                    if method == "Runtime.evaluate" and (
                        "execution context" in detail or "context was destroyed" in detail
                    ):
                        return {}
                    raise WorkflowError("content.search_failed")
                return message.get("result", {})
        raise WorkflowError("content.platform_timeout")

    async def search(self, platform, phrase, limit, cancel, on_count):
        import json

        source = platform_search_url(platform, phrase)
        await self.rpc("Page.enable", {}, cancel)
        await self.rpc("Runtime.enable", {}, cancel)
        # Clear the previous platform's login/error DOM before the next navigation.
        await self.rpc("Page.navigate", {"url": "about:blank"}, cancel)
        for _ in range(15):
            blank = await self.rpc(
                "Runtime.evaluate", {"expression": "location.href", "returnByValue": True}, cancel
            )
            if blank.get("result", {}).get("value") == "about:blank":
                break
            await asyncio.sleep(0.1)
        else:
            raise WorkflowError("content.platform_timeout")
        result = await self.rpc("Page.navigate", {"url": source}, cancel)
        if result.get("errorText"):
            raise WorkflowError("content.search_failed")
        expression = PLATFORM_INSPECT + "(" + json.dumps(platform) + ")"
        deadline, stable, scroll_count = monotonic() + self.timeout, 0, 0
        collected = {}
        while monotonic() < deadline:
            for _ in range(max(1, round(self.pause / 0.1))):
                check_cancel(cancel)
                network_policy().require_internet()
                await asyncio.sleep(0.1)
            result = await self.rpc(
                "Runtime.evaluate", {"expression": expression, "returnByValue": True}, cancel
            )
            page = result.get("result", {}).get("value", {})
            if not isinstance(page, dict):
                continue
            if page.get("restricted"):
                raise WorkflowError("content.platform_restricted")
            if page.get("unavailable") and not page.get("rows"):
                raise WorkflowError("content.platform_unavailable")
            if not current_search_page(page.get("url", ""), source, platform):
                # Login/consent/captcha redirects cannot yield usable public search cards.
                if page.get("verification") or page.get("login"):
                    raise WorkflowError(
                        "content.platform_login" if page.get("login") else "content.search_blocked"
                    )
                continue
            if page.get("verification") or page.get("login"):
                raise WorkflowError(
                    "content.platform_login" if page.get("login") else "content.search_blocked"
                )
            before = len(collected)
            for row in page.get("rows", []):
                if isinstance(row, dict) and isinstance(row.get("url"), str):
                    previous = collected.get(row["url"])
                    if previous is None or len(str(row.get("title", ""))) > len(
                        str(previous.get("title", ""))
                    ):
                        collected[row["url"]] = row
            if len(collected) != before:
                on_count(len(collected))
                stable = 0
            else:
                stable += 1
            relevant = ranked_references(
                ResearchQuery(phrase, (platform,)), references(collected.values(), platform, source)
            )
            if collected and (
                len(relevant) >= limit * 2 or (scroll_count >= self.scrolls and stable >= 2)
            ):
                break
            if collected and scroll_count < self.scrolls:
                await self.rpc(
                    "Runtime.evaluate",
                    {"expression": "window.scrollBy(0, Math.max(600, innerHeight * 0.8))"},
                    cancel,
                )
                scroll_count += 1
        return list(collected.values()), source

    async def close_browser(self):
        """Only the browser endpoint on the newly allocated profile/port is allowed."""
        import aiohttp

        try:
            async with self.client.get(self.endpoint + "/json/version") as response:
                data = await response.json()
            url = self._socket_url(data["webSocketDebuggerUrl"], "browser")
            async with self.client.ws_connect(url) as ws:
                await ws.send_json({"id": 1, "method": "Browser.close"})
                await ws.receive(timeout=2)
        except (
            OSError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            aiohttp.ClientError,
            WorkflowError,
        ):
            # browser_session still owns its process handle and applies the cleanup fallback.
            pass


def browser_closed(port, timeout=4):
    deadline = monotonic() + timeout
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                pass
        except OSError:
            return True
        if monotonic() >= deadline:
            return False
        sleep(0.05)


class PlatformBrowserSearch:
    def __init__(
        self,
        session_factory=browser_session,
        page_factory=NativeSearchPage,
        closed_check=browser_closed,
    ):
        self.session_factory, self.page_factory, self.closed_check = (
            session_factory,
            page_factory,
            closed_check,
        )

    def search(self, query, report, cancel):
        import aiohttp

        phrases = query.search_phrases()
        network_policy().require_internet()
        check_cancel(cancel)
        report(Progress("research", percent=0, message="content.browser_starting"))
        results, port, closed = ResearchResults(query, method="platform_browser"), None, False
        try:
            with network_policy().operation(cancel), self.session_factory(cancel) as port:
                try:
                    asyncio.run(self._search_pages(port, query, phrases, results, report, cancel))
                except (
                    OSError,
                    TimeoutError,
                    ValueError,
                    KeyError,
                    TypeError,
                    AttributeError,
                    aiohttp.ClientError,
                ) as exc:
                    raise WorkflowError("content.search_failed") from exc
        finally:
            if port is not None:
                closed = self.closed_check(port)
        if not closed:
            raise WorkflowError("content.browser_cleanup_failed")
        check_cancel(cancel)
        report(
            Progress("research", "done", 100, "content.browser_done", {"count": len(results.items)})
        )
        return results

    async def _search_pages(self, port, query, phrases, results, report, cancel):
        import aiohttp

        completed, total, rejected = 0, len(query.platforms) * len(phrases), set()
        page = self.page_factory(port)
        async with page:
            try:
                for platform in query.platforms:
                    buckets, error, rejected_before = [], None, len(rejected)
                    for _, phrase in phrases:
                        check_cancel(cancel)
                        network_policy().require_internet()
                        percent = round(completed / total * 95)
                        report(
                            Progress(
                                "research",
                                percent=percent,
                                message="content.searching_phrase",
                                params={"platform": platform, "query": phrase},
                            )
                        )
                        try:
                            rows, source = await page.search(
                                platform,
                                phrase,
                                query.limit,
                                cancel,
                                lambda count: report(
                                    Progress(
                                        "research",
                                        percent=percent,
                                        message="content.platform_scanning",
                                        params={"platform": platform, "count": count},
                                    )
                                ),
                            )
                            bucket = []
                            for item in references(rows, platform, source):
                                if not query.score(item.title, item.snippet):
                                    if item.identity not in rejected:
                                        rejected.add(item.identity)
                                        results.filtered_count += 1
                                else:
                                    bucket.append(item)
                            results.attempts.append(
                                {
                                    "platform": platform,
                                    "source": source,
                                    "query": phrase,
                                    "raw": len(rows),
                                    "accepted": len(bucket),
                                    "error": "",
                                }
                            )
                            buckets.append(bucket)
                        except WorkflowError as exc:
                            if exc.key.startswith("network."):
                                raise
                            error = exc.key
                            results.attempts.append(
                                {
                                    "platform": platform,
                                    "source": "platform_browser",
                                    "query": phrase,
                                    "raw": 0,
                                    "accepted": 0,
                                    "error": exc.key,
                                }
                            )
                        except (
                            OSError,
                            TimeoutError,
                            ValueError,
                            KeyError,
                            TypeError,
                            AttributeError,
                            aiohttp.ClientError,
                        ):
                            error = "content.search_failed"
                        completed += 1
                    items = []
                    for index in range(max((len(bucket) for bucket in buckets), default=0)):
                        for bucket in buckets:
                            if index < len(bucket):
                                items.append(bucket[index])
                    items = ranked_references(query, items, limit=query.limit)
                    results.items.extend(items)
                    if error:
                        results.issues[platform] = error
                    elif not items:
                        results.issues[platform] = (
                            "content.search_irrelevant"
                            if len(rejected) > rejected_before
                            else "content.search_empty"
                        )
                    report(
                        Progress(
                            "research",
                            percent=round(completed / total * 95),
                            message="content.platform_found",
                            params={
                                "count": len(results.items),
                                "research_results": results.to_dict(),
                            },
                        )
                    )
            finally:
                report(
                    Progress(
                        "research",
                        percent=round(completed / total * 95),
                        message="content.browser_closing",
                    )
                )
                await page.close_browser()
