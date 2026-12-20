from __future__ import annotations

import asyncio
import logging
import re

from ..models import Candidate, ModuleOutcome
from .base import BaseModule, SearchContext, dedupe_candidates, host_label

logger = logging.getLogger(__name__)


class WebDorkModule(BaseModule):
    id = "web"
    label = "Web abierta (dorks) y registros públicos"

    async def run(self, context: SearchContext) -> ModuleOutcome:
        query = context.query
        if context.settings.offline:
            return ModuleOutcome(meta={"queries": 0, "skipped": True})

        searches: list[tuple[str, set[str]]] = []
        if query.name:
            searches.append((f'"{query.name}" (correo OR contacto OR telefono)', {"nombre"}))
            searches.append((f'"{query.name}" filetype:pdf', {"nombre", "web"}))
            searches.append((f'"{query.name}" site:gob.pe', {"nombre", "registro", "web"}))
        if query.email:
            searches.append((f'"{query.email}"', {"correo"}))
        if query.phone:
            searches.append((f'"{query.phone}"', {"telefono"}))
        if query.name and query.city:
            searches.append((f'"{query.name}" "{query.city}"', {"nombre", "ciudad"}))
        searches = searches[:4]

        if not searches and not query.name:
            return ModuleOutcome(meta={"queries": 0})

        async def run_query(search_query: str, clues: set[str]) -> list[tuple[object, set[str], str]]:
            hits = await context.web.search(search_query, limit=3)
            return [(hit, clues, search_query) for hit in hits]

        records_task = asyncio.create_task(self._public_records(context))
        outcomes = await asyncio.gather(
            *(run_query(search_query, clues) for search_query, clues in searches),
            return_exceptions=True,
        )
        try:
            candidates: list[Candidate] = await records_task
        except Exception:
            logger.info("Consulta de registros públicos falló")
            candidates = []

        phone_digits = re.sub(r"\D", "", query.phone or "")

        for outcome in outcomes:
            if isinstance(outcome, Exception):
                logger.info("Consulta web falló: %s", type(outcome).__name__)
                continue
            for hit, clues, search_query in outcome:
                matched = set(clues)
                haystack = f"{hit.title} {hit.snippet}".lower()
                if query.name and query.name.lower() in haystack:
                    matched.add("nombre")
                if query.email and query.email.lower() in haystack:
                    matched.add("correo")
                if phone_digits and phone_digits in re.sub(r"\D", "", haystack):
                    matched.add("telefono")

                host = host_label(hit.url)
                is_record = host.endswith("gob.pe") or "sunat" in host
                if is_record:
                    matched.update({"registro", "web"})

                candidates.append(Candidate(
                    source=self.id,
                    platform="Registros públicos" if is_record else host,
                    title=hit.title,
                    url=hit.url,
                    snippet=hit.snippet,
                    matched_clues=matched,
                    metadata={"query": search_query, "engine": hit.engine},
                ))

        return ModuleOutcome(
            candidates=dedupe_candidates(candidates)[:10],
            meta={
                "queries": len(searches),
                "public_records_configured": bool(context.settings.public_records_endpoint),
                "dorks": [search_query for search_query, _ in searches],
            },
        )

    async def _public_records(self, context: SearchContext) -> list[Candidate]:
        endpoint = context.settings.public_records_endpoint
        name = context.query.name
        if not endpoint or not name:
            return []

        headers = {"Accept": "application/json", "User-Agent": context.settings.user_agent}
        if context.settings.public_records_api_key:
            headers["Authorization"] = f"Bearer {context.settings.public_records_api_key}"

        response = await context.http.get(endpoint, params={"q": name}, headers=headers)
        if response.status_code != 200:
            return []

        payload = response.json()
        if isinstance(payload, list):
            items = payload
        else:
            items = payload.get("results") or payload.get("data") or []

        candidates: list[Candidate] = []
        for item in items[:4]:
            if not isinstance(item, dict):
                continue
            title = item.get("razon_social") or item.get("name") or item.get("title") or name
            url = item.get("url") or item.get("source_url") or endpoint
            summary = item.get("estado") or item.get("summary") or item.get("description") or "Registro público"
            candidates.append(Candidate(
                source=self.id,
                platform="Registros públicos",
                title=str(title),
                url=str(url),
                snippet=str(summary)[:180],
                matched_clues={"nombre", "registro", "web"},
                metadata={"provider": "public_records"},
            ))
        return candidates
