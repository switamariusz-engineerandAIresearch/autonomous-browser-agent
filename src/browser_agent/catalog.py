"""Search index for the local Northstar docs site."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Article:
    title: str
    href: str
    blurb: str
    tags: str


CATALOG: tuple[Article, ...] = (
    Article(
        title="2.4.1 Security Release Notes",
        href="/releases/2-4-1-security.html",
        blurb="Security fix for the 2.4 line. The notes include the patch identifier to record after rollout.",
        tags="2.4 security release notes patch",
    ),
    Article(
        title="2.4 upgrade guide",
        href="/releases/index.html",
        blurb="How to move a cluster from 2.3 to the 2.4 line.",
        tags="2.4 upgrade release guide",
    ),
    Article(
        title="Security bulletin archive",
        href="/security/index.html",
        blurb="Older bulletins for supported Northstar lines.",
        tags="security bulletin archive",
    ),
    Article(
        title="Getting started",
        href="/guides/getting-started.html",
        blurb="Install the CLI and connect it to a local cluster.",
        tags="install setup guide",
    ),
    Article(
        title="API reference",
        href="/guides/api.html",
        blurb="HTTP endpoints for sessions, clusters, and tokens.",
        tags="api reference http",
    ),
)


def rank_results(query: str, catalog: tuple[Article, ...] = CATALOG) -> list[Article]:
    terms = [term for term in query.lower().split() if term]
    scored: list[tuple[int, int, Article]] = []
    for index, article in enumerate(catalog):
        haystack = f"{article.title} {article.blurb} {article.tags}".lower()
        score = sum(1 for term in terms if term in haystack)
        if score:
            scored.append((score, -index, article))
    scored.sort(reverse=True)
    return [article for _, _, article in scored]
