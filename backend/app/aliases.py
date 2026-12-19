from __future__ import annotations

import re
import unicodedata

_ALIAS_SAFE = re.compile(r"[^a-z0-9._-]+")


def normalize_alias(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_value = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _ALIAS_SAFE.sub("", ascii_value.lower()).strip("._-")


def extract_email_aliases(email: str) -> list[str]:
    """Variantes del alias de un correo (sin dominio, sin +tag, sin puntos)."""

    if "@" not in email:
        return []
    local = email.split("@", 1)[0].strip().lower()
    if not local:
        return []

    base = local.split("+", 1)[0] or local
    variants = {
        base,
        base.replace(".", ""),
        base.replace("-", ""),
        base.replace("_", ""),
        base.replace(".", "_"),
        base.replace(".", "-"),
    }

    return sorted({normalize_alias(item) for item in variants if len(normalize_alias(item)) >= 2})


def alias_variants(name: str | None, email: str | None) -> list[str]:
    """Alias probables a partir del nombre y del correo."""

    aliases: set[str] = set(extract_email_aliases(email or ""))

    if name:
        words = [normalize_alias(word) for word in name.split()]
        words = [word for word in words if word]
        if words:
            first = words[0]
            last = words[-1]
            aliases.add(first)
            if len(words) > 1:
                aliases.update({
                    f"{first}.{last}",
                    f"{first}{last}",
                    f"{first}.{last[0]}",
                    f"{first[0]}{last}",
                    f"{last}.{first}",
                })

    return sorted(alias for alias in aliases if len(alias) >= 3)
