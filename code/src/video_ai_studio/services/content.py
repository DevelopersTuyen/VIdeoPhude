"""Build posting proposals from the latest subtitle snapshot, with full-text chunking."""

import hashlib
import json
import re

from video_ai_studio.domain.content import ResearchResults, utc_now
from video_ai_studio.domain.workflow import TARGET_LANGUAGES, Progress, WorkflowError, check_cancel
from video_ai_studio.media.clips import clip_segments
from video_ai_studio.providers.content_ai import LocalContentAI
from video_ai_studio.providers.contracts import ContentModel
from video_ai_studio.services.publishing import normalize_hashtags
from video_ai_studio.storage.jobs import write_json


def object_schema(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


STRING = {"type": "string"}
STRINGS = {"type": "array", "items": STRING, "maxItems": 12}
VARIANT_SCHEMA = object_schema(
    {key: STRING for key in ("title", "caption", "hook", "cta")} | {"hashtags": STRINGS}
)
PROPOSAL_SCHEMA = object_schema(
    {
        "summary": STRING,
        "audience": STRING,
        "topics": STRINGS,
        "variants": {"type": "array", "items": VARIANT_SCHEMA, "minItems": 3, "maxItems": 3},
    }
)


def transcript_text(segments):
    return "\n".join(cue.text.strip() for cue in segments if cue.text.strip()) + "\n"


def posting_segments(result):
    if not result.options.clip.changed:
        return result.segments
    duration = result.info.duration or max((s.end for s in result.segments), default=0)
    return clip_segments(result.segments, result.options.clip, duration)


def split_text(text, size=6000):
    # No discarded middle section, including a single very long subtitle.
    return [text[i : i + size] for i in range(0, len(text), size)]


def proposal_identity(result, platform, language, audience):
    context = {
        "text": transcript_text(posting_segments(result)),
        "title": result.info.title,
        "platform": platform,
        "language": language,
        "audience": audience,
    }
    return hashlib.sha256(
        json.dumps(context, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def read_proposal(result, platform, language, audience):
    path = (
        result.output_dir
        / "publish"
        / "ai"
        / (proposal_identity(result, platform, language, audience) + ".json")
    )
    try:
        data = json.loads(path.read_text(encoding="utf8"))
        validate_proposal(data)
        return data
    except (OSError, ValueError, KeyError, TypeError, WorkflowError):
        return None


def clean_string(value, limit=5000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise WorkflowError("content.invalid_ai")
    return value.strip()


def validate_proposal(data):
    clean_string(data["summary"])
    clean_string(data["audience"], 1000)
    if not isinstance(data["topics"], list) or not 1 <= len(data["topics"]) <= 12:
        raise WorkflowError("content.invalid_ai")
    for topic in data["topics"]:
        clean_string(topic, 200)
    if not isinstance(data["variants"], list) or len(data["variants"]) != 3:
        raise WorkflowError("content.invalid_ai")
    for variant in data["variants"]:
        for key in ("title", "caption", "hook", "cta"):
            clean_string(variant[key], 5000)
            if re.search(r"https?://|www\.", variant[key], re.I):
                raise WorkflowError("content.invalid_ai")
        if not isinstance(variant["hashtags"], list) or not 1 <= len(variant["hashtags"]) <= 12:
            raise WorkflowError("content.invalid_ai")
        for tag in variant["hashtags"]:
            clean_string(tag, 100)
        variant["hashtags"] = list(normalize_hashtags(" ".join(variant["hashtags"])))
        if not variant["hashtags"]:
            raise WorkflowError("content.invalid_ai")


class ContentAssistant:
    def __init__(self, settings, ai: ContentModel | None = None):
        self.ai = ai or LocalContentAI(settings)
        self.settings = settings

    def propose(self, result, platform, language, audience, report, cancel):
        segments = posting_segments(result)
        text = transcript_text(segments)
        if not text.strip():
            raise WorkflowError("content.no_subtitles")
        if language not in TARGET_LANGUAGES or len(audience) > 300:
            raise WorkflowError("content.invalid_query")
        output_language = TARGET_LANGUAGES[language]
        self.ai.prepare(cancel)
        chunks = split_text(text)
        notes = []
        for index, chunk in enumerate(chunks):
            check_cancel(cancel)
            report(
                Progress(
                    "content",
                    percent=round(index / (len(chunks) + 1) * 100),
                    message="content.reading",
                    params={"count": index + 1, "total": len(chunks)},
                )
            )
            if len(chunks) == 1:
                notes = [chunk]
                break
            part = self.ai.ask(
                "Summarize this consecutive subtitle excerpt faithfully in "
                + output_language
                + ". Preserve important events, names and facts. At most 1200 characters.",
                {"part": index + 1, "subtitles": chunk},
                object_schema({"summary": STRING}),
                cancel,
            )
            notes.append(clean_string(part["summary"], 1600))
        # Hierarchical reduction keeps the entire video represented within the model context.
        while len("\n".join(notes)) > 9000:
            reduced = []
            for batch in split_text("\n".join(notes), 6000):
                check_cancel(cancel)
                part = self.ai.ask(
                    "Merge these ordered summaries faithfully in "
                    + output_language
                    + ". At most 1200 characters.",
                    {"summaries": batch},
                    object_schema({"summary": STRING}),
                    cancel,
                )
                reduced.append(clean_string(part["summary"], 1600))
            notes = reduced
        report(Progress("content", percent=90, message="content.writing"))
        instruction = "You are a video editor. Write in "
        instruction += (
            output_language
            + ". Use the actual subtitle story, not merely the source title. Provide a faithful summary, "
            "audience, topics, and exactly three distinct posting variants: curiosity, storytelling, "
            "informative. Each has title, caption, hook, cta and 3-8 relevant hashtags. Avoid claims "
            "unsupported by the video, clickbait misinformation, or claims that hashtags are trending. "
            "Never write URLs, website addresses or example links. Do not transfer numbers between "
            "different facts (e.g. two years of sales experience is not two years of language study)."
        )
        context = {
            "source_title": result.info.title,
            "platform": platform,
            "audience": audience,
            "subtitles_or_summaries": notes,
        }
        for attempt in range(2):
            data = self.ai.ask(instruction, context, PROPOSAL_SCHEMA, cancel)
            try:
                validate_proposal(data)
                break
            except (ValueError, KeyError, TypeError, WorkflowError) as exc:
                if attempt:
                    raise WorkflowError("content.invalid_ai") from exc
                instruction += (
                    " The previous response was invalid. All fields must be nonempty; "
                    "exactly three variants, 3-8 single-word hashtags each, and NO URLs anywhere."
                )
        check_cancel(cancel)
        identity = proposal_identity(result, platform, language, audience)
        data.update(
            fingerprint=identity,
            platform=platform,
            language=language,
            model=self.settings.ollama_model,
            generated_at=utc_now(),
            hashtags_status="suggested_not_verified_trending",
        )
        folder = result.output_dir / "publish" / "ai"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (identity + "-transcript.txt")).write_text(text, encoding="utf8")
        readable = [data["summary"], "", data["audience"], " · ".join(data["topics"])]
        for index, variant in enumerate(data["variants"], 1):
            readable.extend(
                [
                    "",
                    f"{index}. {variant['title']}",
                    variant["caption"],
                    variant["hook"],
                    variant["cta"],
                    " ".join(variant["hashtags"]),
                ]
            )
        (folder / (identity + "-posts.txt")).write_text("\n".join(readable) + "\n", encoding="utf8")
        write_json(folder / (identity + ".json"), data)
        report(Progress("content", state="done", percent=100, message="content.generated"))
        return data

    def expand_query(self, query, report, cancel):
        translated = self.translate_query(query, ("zh", "en"), report, cancel)
        return [translated[code] for code in ("zh", "en")]

    def translate_query(self, query, languages, report, cancel):
        if (
            not isinstance(query, str)
            or not 1 <= len(query.strip()) <= 300
            or not languages
            or any(code not in {"vi", "en", "zh"} for code in languages)
        ):
            raise WorkflowError("content.invalid_query")
        self.ai.prepare(cancel)
        for attempt in range(2):
            report(Progress("content", message="content.translating_query"))
            data = self.ai.ask(
                "Translate the user's EXACT search keywords, preserving every specific product, "
                "category, modifier and brand. Do not broaden the topic, drop words, suggest new "
                "subjects, or interpret a generic shared word as a person's name. "
                "Each requested field must use its language: vi=Vietnamese, en=English, "
                "zh=Simplified Chinese characters (not Vietnamese or pinyin). "
                "Return only faithful keyword translations, no site operators or explanations. "
                + (
                    "Previous output used a wrong language. Use Chinese characters for zh, "
                    "Vietnamese for vi, and English for en."
                    if attempt
                    else ""
                ),
                {
                    "exact_user_keywords": query.strip(),
                    "requested_languages": {code: TARGET_LANGUAGES[code] for code in languages},
                },
                object_schema({code: STRING for code in languages}),
                cancel,
            )
            try:
                phrases = {code: clean_string(data[code], 300) for code in languages}
                if all(
                    bool(re.search(r"[㐀-䶿一-鿿]", value)) == (code == "zh")
                    for code, value in phrases.items()
                ):
                    return phrases
            except (ValueError, KeyError, TypeError, WorkflowError):
                pass
        raise WorkflowError("content.invalid_ai")

    def explain(self, results, report, cancel):
        if not results.items:
            raise WorkflowError("content.no_results")
        self.ai.prepare(cancel)
        output_language = TARGET_LANGUAGES[results.query.language]
        mapped, titles = {}, {}
        for start in range(0, len(results.items), 4):
            check_cancel(cancel)
            entries = [
                {
                    "id": i,
                    "title": results.items[i].title[:1000],
                    "snippet": results.items[i].snippet[:500],
                }
                for i in range(start, min(start + 4, len(results.items)))
            ]
            report(
                Progress(
                    "content",
                    percent=round(start / len(results.items) * 100),
                    message="content.analyzing",
                )
            )
            data = self.ai.ask(
                "Write BOTH translated_title AND reason entirely in "
                + output_language
                + ". Explain briefly why each search result is or is not relevant to the topic. "
                "Do not write English explanations unless English is the requested language. Use only given "
                "titles/snippets, not unseen video content. Return exact numeric IDs; no new results or URLs.",
                {"topic": results.query.text, "results": entries},
                object_schema(
                    {
                        "results": {
                            "type": "array",
                            "items": object_schema(
                                {
                                    "id": {"type": "integer"},
                                    "reason": STRING,
                                    "translated_title": STRING,
                                }
                            ),
                        }
                    }
                ),
                cancel,
            )
            try:
                rows = data["results"]
                if not isinstance(rows, list) or len(rows) != len(entries):
                    raise ValueError()
                expected = {entry["id"] for entry in entries}
                for row in rows:
                    identifier = row["id"]
                    if (
                        type(identifier) is not int
                        or identifier not in expected
                        or identifier in mapped
                    ):
                        raise ValueError()
                    mapped[identifier] = clean_string(row["reason"], 1000)
                    titles[identifier] = clean_string(row["translated_title"], 1000)
            except (ValueError, KeyError, TypeError) as exc:
                raise WorkflowError("content.invalid_ai") from exc
        check_cancel(cancel)
        return ResearchResults(
            results.query,
            list(results.items),
            dict(results.issues),
            results.retrieved_at,
            results.cached,
            {results.items[i].identity: reason for i, reason in mapped.items()},
            {results.items[i].identity: title for i, title in titles.items()},
            results.filtered_count,
            results.method,
            list(results.attempts),
        )
