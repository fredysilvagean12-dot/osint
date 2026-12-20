from __future__ import annotations

import asyncio
import hashlib
import logging
import re

import httpx

from ..aliases import extract_email_aliases, normalize_alias
from ..models import Candidate, ModuleOutcome
from .base import BaseModule, SearchContext, dedupe_candidates

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")

DISPOSABLE_DOMAINS: set[str] = {
    "10minutemail.com",
    "guerrillamail.com",
    "mailinator.com",
    "sharklasers.com",
    "tempmail.com",
    "trashmail.com",
    "yopmail.com",
}


def is_valid_email_syntax(email: str) -> bool:
    return bool(_EMAIL_RE.match(email.strip()))


async def resolve_mx(domain: str) -> list[str]:
    """Resuelve registros MX; si dnspython no está, usa A/AAAA como señal débil."""

    try:
        import dns.asyncresolver
    except ImportError:
        try:
            infos = await asyncio.wait_for(
                asyncio.get_running_loop().getaddrinfo(domain, None),
                timeout=5,
            )
        except (OSError, asyncio.TimeoutError):
            return []
        return sorted({str(info[4][0]) for info in infos})[:4]

    try:
        resolver = dns.asyncresolver.Resolver()
        resolver.lifetime = 5
        resolver.timeout = 5
        answer = await resolver.resolve(domain, "MX")
    except Exception:
        # Sin configuración de resolver (p. ej. Termux) o dominio sin MX.
        return []
    return sorted({str(record.exchange).rstrip(".") for record in answer})[:5]


class EmailLookupModule(BaseModule):
    id = "email"
    label = "Verificación de correo y alias"

    async def run(self, context: SearchContext) -> ModuleOutcome:
        email = (context.query.email or "").strip().lower()
        if not email:
            return ModuleOutcome(meta={"skipped": True})

        meta: dict[str, object] = {
            "syntax": is_valid_email_syntax(email),
            "aliases": extract_email_aliases(email),
        }
        if not meta["syntax"]:
            return ModuleOutcome(meta=meta)

        domain = email.rsplit("@", 1)[1]
        meta["domain"] = domain
        meta["disposable"] = domain in DISPOSABLE_DOMAINS

        candidates: list[Candidate] = []

        if context.settings.offline:
            meta["mx"] = []
            meta["mx_found"] = None
        else:
            mx = await resolve_mx(domain)
            meta["mx"] = mx
            meta["mx_found"] = bool(mx)
            gravatar, github = await asyncio.gather(
                self._gravatar(context, email),
                self._github_email(context, email),
                return_exceptions=True,
            )
            if isinstance(gravatar, list):
                candidates.extend(gravatar)
            if isinstance(github, list):
                candidates.extend(github)

        return ModuleOutcome(
            candidates=dedupe_candidates(candidates)[:6],
            meta=meta,
        )

    async def _gravatar(self, context: SearchContext, email: str) -> list[Candidate]:
        digest = hashlib.md5(email.encode("utf-8")).hexdigest()
        avatar_url = f"https://www.gravatar.com/avatar/{digest}?s=240&d=404"
        profile_url = f"https://www.gravatar.com/{digest}"
        headers = {"User-Agent": context.settings.user_agent}

        try:
            response = await context.http.get(f"https://www.gravatar.com/{digest}.json", headers=headers)
        except httpx.HTTPError:
            return []

        candidates: list[Candidate] = []
        if response.status_code == 200:
            entry = (response.json().get("entry") or [{}])[0]
            display_name = entry.get("displayName") or "Perfil público de Gravatar"
            about = " ".join(str(entry.get("aboutMe") or "").split())[:160]
            candidates.append(Candidate(
                source=self.id,
                platform="Gravatar",
                title=display_name,
                url=entry.get("profileUrl") or profile_url,
                snippet=about or "Perfil público asociado al correo.",
                image_url=entry.get("thumbnailUrl") or avatar_url,
                matched_clues={"correo", "alias"},
                metadata={"provider": "gravatar"},
            ))
            for account in (entry.get("accounts") or [])[:3]:
                if not isinstance(account, dict) or not account.get("url"):
                    continue
                candidates.append(Candidate(
                    source=self.id,
                    platform=account.get("shortname") or "Cuenta vinculada",
                    title=account.get("display") or account.get("username") or "Cuenta pública",
                    url=account["url"],
                    snippet="Cuenta pública vinculada al perfil de Gravatar.",
                    matched_clues={"correo", "alias"},
                    metadata={"provider": "gravatar_account"},
                ))
            return candidates

        try:
            head = await context.http.head(avatar_url, headers=headers, follow_redirects=True)
        except httpx.HTTPError:
            return []
        if head.status_code == 200:
            candidates.append(Candidate(
                source=self.id,
                platform="Gravatar",
                title="Avatar público asociado al correo",
                url=profile_url,
                snippet="Existe un avatar público para este correo.",
                image_url=avatar_url,
                matched_clues={"correo"},
                metadata={"provider": "gravatar_avatar"},
            ))
        return candidates

    async def _github_email(self, context: SearchContext, email: str) -> list[Candidate]:
        if not context.settings.github_token:
            return []

        response = await context.http.get(
            "https://api.github.com/search/users",
            params={"q": f"{email} in:email", "per_page": 3},
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {context.settings.github_token}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        if response.status_code != 200:
            return []

        candidates: list[Candidate] = []
        for item in response.json().get("items", [])[:3]:
            login = item.get("login")
            if not login:
                continue
            candidates.append(Candidate(
                source=self.id,
                platform="GitHub",
                title=f"@{login}",
                url=item.get("html_url") or f"https://github.com/{login}",
                snippet="Cuenta de GitHub vinculada al correo consultado.",
                image_url=item.get("avatar_url"),
                matched_clues={"correo", "alias"},
                metadata={"provider": "github_email"},
            ))
        return candidates


def alias_matches(account_alias: str, email: str) -> bool:
    """Utilidad para pruebas: ¿el alias de la cuenta coincide con el correo?"""

    return normalize_alias(account_alias) in extract_email_aliases(email)
