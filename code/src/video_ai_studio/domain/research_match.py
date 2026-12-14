"""Conservative lexical relevance, independent of AI and web providers."""

import math
import re
import unicodedata

HAN = re.compile(r"[㐀-䶿一-鿿]")
GENERIC_WORDS = {
    "video",
    "videos",
    "clip",
    "clips",
    "short",
    "shorts",
    "watch",
    "xem",
    "the",
    "a",
    "an",
    "of",
    "for",
    "and",
    "with",
    "ve",
    "cua",
    "cac",
    "va",
}

# Small, explicit vocabulary for common intents. These aliases classify observed
# metadata; they neither invent video links nor translate a user's search silently.
INTENTS = (
    (
        (
            "video hai",
            "hai huoc",
            "vui nhon",
            "funny video",
            "funny videos",
            "comedy",
            "搞笑",
            "搞笑视频",
            "喜剧视频",
            "幽默视频",
        ),
        (
            r"\bhài\b",
            r"\bcười\b",
            r"\b(?:funny|comedy|comedian|humor|humour)\b",
            r"hai\s*huoc|vui\s*nhon|funny\s*video|cuoi\s*(?:vo|vl|te|ra|xiu)|搞笑|喜剧|爆笑",
        ),
    ),
    (
        (
            "phan phu",
            "phanphu",
            "setting powder",
            "loose powder",
            "pressed powder",
            "散粉",
            "蜜粉",
            "定妆粉",
        ),
        (
            r"\bphan\s+phu\b|#phanphu\w*|\bphanphu\b|(?:setting|loose|pressed|finishing)\s*powder|散粉|蜜粉|定妆粉",
        ),
    ),
    (
        (
            "video ai",
            "ai video",
            "aivideo",
            "ai generated video",
            "ai生成视频",
            "ai视频",
            "视频ai",
            "人工智能视频",
        ),
        (
            r"(?<![A-Za-z0-9])AI(?![A-Za-z0-9])",
            r"#ai\b",
            r"\bai\s*(?:video|generated|animation)\b",
            r"video\s*ai\b(?!\s+(?:cung|ma|biet|xem|la|thi)\b)|tri\s*tue\s*nhan\s*tao|artificial intelligence|ai生成|ai视频|人工智能",
            r"\b(?:veo\s*[23]|sora\s*2)\b",
        ),
    ),
)


def folded(value):
    value = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    return "".join(c for c in value if unicodedata.category(c) != "Mn")


def matches_keywords(phrase, text):
    """A shared word such as 'Mỹ' alone cannot match 'mỹ phẩm phấn nền'.

    This is a text check, not a claim about unseen video content. Keep empty results
    rather than replace a user's specific subject with a loosely related hit.
    """
    wanted, actual = folded(phrase), folded(text).replace("_", " ")
    query_compact = re.sub(r"[\W_]+", "", wanted)
    for triggers, patterns in INTENTS:
        if wanted.strip("# ") in triggers or query_compact in {
            re.sub(r"[\W_]+", "", trigger) for trigger in triggers
        }:
            # Preserve uppercase AI and Vietnamese accents where folding would
            # confuse the acronym with 'ai' (who), or hài with 'hai' (two).
            for pattern in patterns:
                target = (
                    text
                    if pattern == r"(?<![A-Za-z0-9])AI(?![A-Za-z0-9])"
                    else text.casefold()
                    if pattern in {r"\bhài\b", r"\bcười\b"}
                    else actual
                )
                if re.search(pattern, target):
                    return True
            return False
    if HAN.search(wanted):
        core = wanted
        for generic in ("视频", "影片", "短片"):
            core = core.replace(generic, "")
        if HAN.search(core):
            wanted = core
        chars = set(HAN.findall(wanted))
        found = set(HAN.findall(actual)) & chars
        pairs = {
            wanted[i : i + 2]
            for i in range(len(wanted) - 1)
            if HAN.fullmatch(wanted[i]) and HAN.fullmatch(wanted[i + 1])
        }
        return len(found) >= min(len(chars), max(2, math.ceil(len(chars) / 2))) and (
            not pairs or any(pair in actual for pair in pairs)
        )
    words = re.findall(r"[^\W_]+", wanted)
    meaningful = [word for word in words if word not in GENERIC_WORDS]
    words = meaningful or words
    actual_words = set(re.findall(r"[^\W_]+", actual))
    # Deduplicate query words; never count the same name repeated in a title as coverage.
    words = list(dict.fromkeys(words))
    if not words:
        return False
    found = sum(word in actual_words for word in words)
    if len(words) == 1:
        return found == 1
    if found >= max(2, math.ceil(len(words) * 0.65)):
        return True
    normalized_text = " " + " ".join(re.findall(r"[^\W_]+", actual)) + " "
    tail = " " + " ".join(words[-2:]) + " "
    return found >= max(2, math.ceil(len(words) / 2)) and tail in normalized_text


def relevance_score(phrase, title, snippet=""):
    """Metadata match score, not a probability of relevance or a content analysis."""
    if matches_keywords(phrase, title):
        wanted = " ".join(folded(phrase).split())
        score = 100 if wanted in " ".join(folded(title).split()) else 85
        if wanted in {"video ai", "ai video", "aivideo"} and re.search(
            r"huong dan|lam chu|cho nguoi moi|how to|tutorial|generators|\btools\b|cong cu",
            folded(title),
        ):
            score -= 25
        return score
    return 55 if matches_keywords(phrase, snippet) else 0


def query_language(text):
    if HAN.search(text):
        return "zh"
    if folded(text) != text.casefold():
        return "vi"
    return ""
