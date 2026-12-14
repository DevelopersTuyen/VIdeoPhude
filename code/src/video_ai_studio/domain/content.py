"""Content research data, independent of Qt and AI/search SDKs."""

import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from video_ai_studio.domain.research_match import matches_keywords, query_language, relevance_score
from video_ai_studio.domain.workflow import WorkflowError

RESEARCH_PLATFORMS = {
    "tiktok": ("www.tiktok.com",),
    "douyin": ("www.douyin.com",),
    "youtube": ("www.youtube.com", "youtu.be"),
    "rednote": ("www.xiaohongshu.com", "www.rednote.com"),
}


def utc_now():
    return datetime.now(UTC).isoformat()


def video_url(value: str, platform: str) -> str | None:
    """Accept actual video/item links only, with exact hosts; never AI-generated URLs."""
    try:
        u = urlsplit(value)
        host = (u.hostname or "").lower()
        allowed = {h.removeprefix("www.") for h in RESEARCH_PLATFORMS[platform]}
        if (
            u.scheme != "https"
            or host.removeprefix("www.") not in allowed
            or u.username
            or u.password
            or u.port not in {None, 443}
        ):
            return None
        query = parse_qs(u.query)
        if platform == "youtube":
            identifier = (
                u.path.strip("/")
                if host == "youtu.be"
                else (
                    query.get("v", [""])[0]
                    if u.path == "/watch"
                    else u.path.rsplit("/", 1)[-1]
                    if u.path.startswith("/shorts/")
                    else ""
                )
            )
            return (
                "https://www.youtube.com/watch?v=" + identifier
                if re.fullmatch(r"[A-Za-z0-9_-]{11}", identifier)
                else None
            )
        if platform == "tiktok":
            match = re.fullmatch(r"/@[^/]+/video/(\d+)(?:/)?", u.path)
            return (
                urlunsplit(("https", "www.tiktok.com", u.path.rstrip("/"), "", ""))
                if match
                else None
            )
        if platform == "douyin":
            match = re.fullmatch(r"/video/(\d+)/?", u.path)
            identifier = match[1] if match else query.get("modal_id", [""])[0]
            return "https://www.douyin.com/video/" + identifier if identifier.isdigit() else None
        if re.fullmatch(r"/(?:explore|discovery/item)/[a-fA-F0-9]{24}/?", u.path):
            # Rednote share tokens are needed to open some public items.
            kept = {k: query[k][0] for k in ("xsec_token", "xsec_source", "type") if k in query}
            return urlunsplit(("https", host, u.path.rstrip("/"), urlencode(kept), ""))
    except (ValueError, KeyError, TypeError):
        pass
    return None


@dataclass(frozen=True)
class ResearchQuery:
    text: str
    platforms: tuple[str, ...] = ("tiktok",)
    country: str = "VN"
    language: str = "vi"
    days: int = 0
    limit: int = 10
    variants: tuple[str, ...] = ()
    search_languages: tuple[str, ...] = ()
    translations: tuple[tuple[str, str], ...] = ()

    def validate(self):
        if (
            not isinstance(self.text, str)
            or not 1 <= len(self.text.strip()) <= 300
            or not self.platforms
            or len(set(self.platforms)) != len(self.platforms)
            or any(p not in RESEARCH_PLATFORMS for p in self.platforms)
            or self.country not in {"VN", "US", "CN", "ALL"}
            or self.language not in {"vi", "en", "zh"}
            or self.days not in {0, 7, 30}
            or type(self.limit) is not int
            or not 1 <= self.limit <= 20
            or len(self.variants) > 2
            or any(not isinstance(x, str) or not 1 <= len(x.strip()) <= 300 for x in self.variants)
            or len(set(self.search_languages)) != len(self.search_languages)
            or any(code not in {"vi", "en", "zh"} for code in self.search_languages)
            or any(
                not isinstance(row, (tuple, list))
                or len(row) != 2
                or row[0] not in self.search_languages
                or not isinstance(row[1], str)
                or not 1 <= len(row[1].strip()) <= 300
                for row in self.translations
            )
            or len({row[0] for row in self.translations}) != len(self.translations)
        ):
            raise WorkflowError("content.invalid_query")

    def search_phrases(self):
        self.validate()
        if not self.search_languages:
            return ((query_language(self.text), self.text.strip()),)
        translated = dict(self.translations)
        if set(translated) != set(self.search_languages):
            raise WorkflowError("content.translate_required")
        return tuple((code, translated[code].strip()) for code in self.search_languages)

    def matches(self, text):
        phrases = [self.text, *(row[1] for row in self.translations)]
        return any(matches_keywords(phrase, text) for phrase in phrases)

    def score(self, title, snippet=""):
        return max(
            relevance_score(phrase, title, snippet)
            for phrase in (self.text, *(row[1] for row in self.translations))
        )


@dataclass(frozen=True)
class VideoReference:
    platform: str
    url: str
    title: str
    snippet: str = ""
    hashtags: tuple[str, ...] = ()
    source_url: str = ""
    retrieved_at: str = field(default_factory=utc_now)
    published_at: str = ""
    views: int | None = None
    author: str = ""

    @property
    def identity(self):
        u = urlsplit(self.url)
        return (
            self.platform
            + ":"
            + (parse_qs(u.query).get("v", [u.path.rstrip("/").rsplit("/", 1)[-1]])[0])
        )


@dataclass
class ResearchResults:
    query: ResearchQuery
    items: list[VideoReference] = field(default_factory=list)
    issues: dict[str, str] = field(default_factory=dict)
    retrieved_at: str = field(default_factory=utc_now)
    cached: bool = False
    explanations: dict[str, str] = field(default_factory=dict)
    translated_titles: dict[str, str] = field(default_factory=dict)
    filtered_count: int = 0
    method: str = "indexed"
    attempts: list[dict] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, value):
        q = dict(value["query"])
        q["platforms"] = tuple(q["platforms"])
        q["variants"] = tuple(q.get("variants", ()))
        q["search_languages"] = tuple(q.get("search_languages", ()))
        q["translations"] = tuple(tuple(row) for row in q.get("translations", ()))
        query = ResearchQuery(**q)
        query.validate()
        items = []
        filtered = int(value.get("filtered_count", 0))
        for row in value["items"][:80]:
            row = dict(row)
            row["hashtags"] = tuple(row.get("hashtags", ()))
            item = VideoReference(**row)
            if video_url(item.url, item.platform):
                if query.matches(item.title + " " + item.snippet):
                    items.append(item)
                else:
                    filtered += 1
        return cls(
            query,
            ranked_references(query, items),
            value.get("issues", {}),
            value["retrieved_at"],
            True,
            value.get("explanations", {}),
            value.get("translated_titles", {}),
            filtered,
            value.get("method", "indexed"),
            [
                {
                    key: entry[key]
                    for key in ("platform", "source", "query", "raw", "accepted", "error")
                    if key in entry and isinstance(entry[key], (str, int))
                }
                for entry in value.get("attempts", [])[:128]
                if isinstance(entry, dict)
            ],
        )


def ranked_references(query, items, *, limit=None):
    """Deduplicate before the final limit, retaining the best observed metadata."""
    unique = {}
    for item in items:
        score = query.score(item.title, item.snippet)
        if not score:
            continue
        previous = unique.get(item.identity)
        if previous is None or score > query.score(previous.title, previous.snippet):
            unique[item.identity] = item
    return sorted(
        unique.values(), key=lambda item: query.score(item.title, item.snippet), reverse=True
    )[:limit]
