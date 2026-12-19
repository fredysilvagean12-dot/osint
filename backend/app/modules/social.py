from __future__ import annotations

import asyncio
import logging

from ..aliases import alias_variants
from ..models import Candidate, ModuleOutcome
from .base import BaseModule, SearchContext, dedupe_candidates

logger = logging.getLogger(__name__)

SOCIAL_SITES: list[tuple[str, str]] = [
    ("LinkedIn", "linkedin.com"),
    ("Instagram", "instagram.com"),
    ("X", "x.com"),
    ("Facebook", "facebook.com"),
]


class SocialNameModule(BaseModule):
    id = "social"
    label = "Nombre / alias en redes sociales"

    async def run(self, context: SearchContext) -> ModuleOutcome:
        query = context.query
        aliases = alias_variants(query.name, query.email)
        if context.settings.offline or (not query.name and not query.email):
            return ModuleOutcome(meta={"aliases": aliases[:6], "skipped": True})

        tasks = []

        if query.name:
            tasks.append(self._github(context, query.name))
            for platform, domain in SOCIAL_SITES[:3]:
                tasks.append(self._dork(
                    context,
                    platform,
                    f'"{query.name}" site:{domain}',
                    {"nombre"},
                ))

        if query.email and aliases:
            alias = aliases[0]
            tasks.append(self._dork(
                context,
                "Redes",
                f'"{alias}" (site:instagram.com OR site:x.com OR site:github.com)',
                {"alias", "correo"},
            ))

        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        candidates: list[Candidate] = []
        for outcome in outcomes:
            if isinstance(outcome, Exception):
                logger.info("Consulta social falló: %s", type(outcome).__name__)
                continue
            candidates.extend(outcome)

        return ModuleOutcome(
            candidates=dedupe_candidates(candidates)[:10],
            meta={"aliases": aliases[:6], "queries": len(tasks), "providers": ["github", "duckduckgo/serper"]},
        )

    async def _github(self, context: SearchContext, name: str) -> list[Candidate]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if context.settings.github_token:
            headers["Authorization"] = f"Bearer {context.settings.github_token}"

        response = await context.http.get(
            "https://api.github.com/search/users",
            params={"q": f"{name} in:name", "per_page": 3},
            headers=headers,
        )
        if response.status_code != 200:
            return []

        payload = response.json()
        candidates: list[Candidate] = []
        for item in payload.get("items", [])[:3]:
            login = item.get("login")
            if not login:
                continue
            candidates.append(Candidate(
                source=self.id,
                platform="GitHub",
                title=f"@{login}",
                url=item.get("html_url") or f"https://github.com/{login}",
                snippet="Perfil público de GitHub",
                image_url=item.get("avatar_url"),
                matched_clues={"nombre"},
                metadata={"provider": "github", "account_type": item.get("type", "User")},
            ))
        return candidates

    async def _dork(
        self,
        context: SearchContext,
        platform: str,
        query: str,
        clues: set[str],
    ) -> list[Candidate]:
        hits = await context.web.search(query, limit=2)
        return [
            Candidate(
                source=self.id,
                platform=platform,
                title=hit.title,
                url=hit.url,
                snippet=hit.snippet,
                matched_clues=set(clues),
                metadata={"query": query, "engine": hit.engine},
            )
            for hit in hits
        ]
