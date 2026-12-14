"""Combine real platform cards and indexed video links, preserving per-source evidence."""

from dataclasses import replace

from video_ai_studio.domain.content import ResearchResults, ranked_references
from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.discovery import IndexedVideoSearch
from video_ai_studio.providers.platform_search import PlatformBrowserSearch
from video_ai_studio.services.connectivity import network_policy


class CombinedVideoSearch:
    def __init__(
        self,
        api_key="",
        *,
        platform_factory=PlatformBrowserSearch,
        index_factory=IndexedVideoSearch,
    ):
        self.api_key = api_key
        self.platform_factory, self.index_factory = platform_factory, index_factory

    def search(self, query, report, cancel):
        query.search_phrases()
        check_cancel(cancel)
        network_policy().require_internet()
        results = ResearchResults(query, method="combined")
        # An explicitly configured API is preferred. Without a key, direct
        # platform cards avoid an empty/blocked web index hiding useful videos.
        providers = (
            (lambda: self.index_factory(self.api_key), self.platform_factory)
            if self.api_key
            else (self.platform_factory, lambda: self.index_factory(""))
        )
        for stage, factory in enumerate(providers):
            missing = tuple(
                p
                for p in query.platforms
                if sum(item.platform == p for item in results.items) < query.limit
            )
            if not missing:
                break
            check_cancel(cancel)
            network_policy().require_internet()
            narrowed = replace(query, platforms=missing)

            def forward(event, stage=stage):
                # Child completion does not complete the combined search. All
                # owned browser cleanup must finish before the final 100%.
                percent = stage * 50 + round((event.percent or 0) * 0.45)
                params = {k: v for k, v in event.params.items() if k != "research_results"}
                if "research_results" in event.params:
                    partial = ResearchResults.from_dict(event.params["research_results"])
                    merged = [*results.items, *partial.items]
                    live = replace(
                        results,
                        cached=False,
                        items=[
                            item
                            for p in query.platforms
                            for item in ranked_references(
                                query,
                                (item for item in merged if item.platform == p),
                                limit=query.limit,
                            )
                        ],
                        issues=results.issues | partial.issues,
                    )
                    params["research_results"] = live.to_dict()
                report(replace(event, percent=percent, state="running", params=params))

            try:
                found = factory().search(narrowed, forward, cancel)
                results.attempts.extend(found.attempts)
                results.filtered_count += found.filtered_count
                for platform, issue in found.issues.items():
                    if platform not in results.issues or issue not in {
                        "content.search_empty",
                        "content.search_irrelevant",
                    }:
                        results.issues[platform] = issue
                combined = [*results.items, *found.items]
                results.items = [
                    item
                    for p in query.platforms
                    for item in ranked_references(
                        query, (item for item in combined if item.platform == p), limit=query.limit
                    )
                ]
                for p in missing:
                    if any(item.platform == p for item in results.items):
                        results.issues.pop(p, None)
            except WorkflowError as error:
                if IndexedVideoSearch._fatal(error):
                    raise
                for p in missing:
                    results.issues[p] = error.key
            report(
                Progress(
                    "research",
                    percent=45 if stage == 0 else 95,
                    message="content.platform_found",
                    params={"count": len(results.items), "research_results": results.to_dict()},
                )
            )
        check_cancel(cancel)
        report(
            Progress("research", "done", 100, "content.search_done", {"count": len(results.items)})
        )
        return results
