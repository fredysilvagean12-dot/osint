from __future__ import annotations

import asyncio
import re

from ..models import Candidate, ModuleOutcome
from .base import BaseModule, SearchContext, dedupe_candidates, host_label

_PHONE_DIGITS = re.compile(r"\D+")

_LINE_TYPES = {
    0: "fijo",
    1: "movil",
    2: "fijo o movil",
    3: "gratuito",
    4: "tarifa premium",
    5: "costo compartido",
    6: "voip",
    7: "personal",
    8: "pager",
    9: "uan",
    10: "buzon de voz",
    -1: "desconocido",
}


def analyze_phone(raw: str, region: str = "PE") -> dict[str, object]:
    """Valida y normaliza el teléfono con phonenumbers si está disponible."""

    raw = raw.strip()
    if not raw:
        return {"valid": False, "reason": "vacío"}

    try:
        import phonenumbers
    except ImportError:
        digits = _PHONE_DIGITS.sub("", raw)
        valid = 7 <= len(digits) <= 15
        return {
            "valid": valid,
            "e164": f"+{digits}" if valid else None,
            "national": raw,
            "region": region,
            "carrier": None,
            "line_type": "desconocido",
            "library": "regex",
        }

    try:
        number = phonenumbers.parse(raw, region)
    except phonenumbers.NumberParseException:
        return {"valid": False, "reason": "no se pudo interpretar", "library": "phonenumbers"}

    valid = phonenumbers.is_valid_number(number)
    line_type = phonenumbers.number_type(number)
    try:
        from phonenumbers import carrier

        carrier_name = carrier.name_for_number(number, "es") or None
    except Exception:
        carrier_name = None
    return {
        "valid": valid,
        "possible": phonenumbers.is_possible_number(number),
        "e164": phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164),
        "national": phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.NATIONAL),
        "international": phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        "region": phonenumbers.region_code_for_number(number),
        "carrier": carrier_name,
        "line_type": _LINE_TYPES.get(line_type, "desconocido"),
        "library": "phonenumbers",
    }


class PhoneLookupModule(BaseModule):
    id = "phone"
    label = "Validación y búsqueda de teléfono"

    async def run(self, context: SearchContext) -> ModuleOutcome:
        raw = (context.query.phone or "").strip()
        if not raw:
            return ModuleOutcome(meta={"skipped": True})

        analysis = analyze_phone(raw, context.settings.default_phone_region)
        meta: dict[str, object] = {"analysis": analysis}

        if context.settings.offline:
            return ModuleOutcome(meta=meta)

        e164 = analysis.get("e164")
        national = analysis.get("national") or raw
        if not e164 and len(_PHONE_DIGITS.sub("", raw)) < 7:
            return ModuleOutcome(meta=meta)

        queries = [
            ("Web", f'"{e164 or national}"'),
            ("Facebook", f'"{national}" site:facebook.com'),
            ("Directorio", f'"{e164 or national}" (contacto OR whatsapp OR telefono)'),
        ]

        outcomes = await asyncio.gather(
            *(context.web.search(query, limit=2) for _, query in queries),
            return_exceptions=True,
        )

        candidates: list[Candidate] = []
        for (platform, query), outcome in zip(queries, outcomes):
            if isinstance(outcome, Exception):
                continue
            for hit in outcome:
                candidates.append(Candidate(
                    source=self.id,
                    platform=platform if platform != "Web" else host_label(hit.url),
                    title=hit.title,
                    url=hit.url,
                    snippet=hit.snippet,
                    matched_clues={"telefono"},
                    metadata={"query": query, "engine": hit.engine},
                ))

        return ModuleOutcome(
            candidates=dedupe_candidates(candidates)[:6],
            meta=meta,
        )
