from __future__ import annotations

import asyncio
import logging
from urllib.parse import urljoin

from ..aliases import alias_variants
from ..images import extract_og_image, fetch_public_html
from ..models import Candidate, ModuleOutcome
from .base import BaseModule, SearchContext, dedupe_candidates

logger = logging.getLogger(__name__)

SOCIAL_SITES: list[tuple[str, str]] = [
    ("Instagram", "instagram.com"),
    ("TikTok", "tiktok.com"),
    ("Facebook", "facebook.com"),
    ("X", "x.com"),
    ("LinkedIn", "linkedin.com"),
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
            # Dorks dirigidos a cada red en paralelo; con SerpApi se obtienen
            # además miniaturas/avatares comparables biométricamente.
            for platform, domain in SOCIAL_SITES:
                tasks.append(self._site_search(context, platform, query.name, domain))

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

        # Miniaturas/avatares para comparar biométricamente: si el buscador no
        # dio una, se lee og:image de la página del perfil (máximo 4 en paralelo).
        await self._fill_avatars(context, candidates)

        return ModuleOutcome(
            candidates=dedupe_candidates(candidates)[:14],
            meta={
                "aliases": aliases[:6],
                "queries": len(tasks),
                "providers": ["github", "serpapi/google" if context.settings.serpapi_key else "duckduckgo/serper"],
                "sites": [domain for _, domain in SOCIAL_SITES],
            },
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

    async def _fill_avatars(self, context: SearchContext, candidates: list[Candidate]) -> None:
        pending = [candidate for candidate in candidates if not candidate.image_url][:4]

        async def fill(candidate: Candidate) -> None:
            html = await fetch_public_html(
                context.http,
                candidate.url,
                max_bytes=262_144,
                user_agent=context.settings.user_agent,
            )
            if not html:
                return
            image = extract_og_image(html)
            if image:
                candidate.image_url = urljoin(candidate.url, image)
                candidate.metadata["avatar_source"] = "og:image"

        await asyncio.gather(*(fill(candidate) for candidate in pending), return_exceptions=True)

    async def _site_search(
        self,
        context: SearchContext,
        platform: str,
        name: str,
        domain: str,
    ) -> list[Candidate]:
        query = f'"{name}" site:{domain}'
        if context.settings.serpapi_key:
            hits = await context.web.search_serpapi(query, limit=2)
        else:
            hits = await context.web.search(query, limit=2)

        return [
            Candidate(
                source=self.id,
                platform=platform,
                title=hit.title,
                url=hit.url,
                snippet=hit.snippet,
                image_url=hit.thumbnail,
                matched_clues={"nombre"},
                metadata={"query": query, "engine": hit.engine, "provider": f"{platform.lower()}_search"},
            )
            for hit in hits
        ]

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
