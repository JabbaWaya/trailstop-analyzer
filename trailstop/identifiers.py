"""Einlesen von Kennungslisten für die Übersichtsansicht."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .data import is_valid_isin, is_valid_wkn

_HEADER_WORDS = {"wkn", "isin", "kennung", "identifier", "id"}
_ISIN_SHAPE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


@dataclass(frozen=True)
class IdentifierList:
    """Geparste Kennungen inklusive verworfener Zeilen und Duplikate."""

    valid: list[str]
    invalid: list[tuple[str, str]]
    duplicates: list[str]


def parse_identifier_list(text: str) -> IdentifierList:
    """Zerlegt Texteingaben in WKN/ISIN und meldet ungültige sowie doppelte Zeilen."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return IdentifierList(valid=[], invalid=[], duplicates=[])

    has_header = re.split(r"[\s;,]+", lines[0].upper())[0].lower() in _HEADER_WORDS
    if has_header:
        tokens = [re.split(r"[\s;,]+", line)[0].upper() for line in lines[1:]]
    else:
        tokens = [token.upper() for line in lines for token in re.split(r"[\s;,]+", line) if token]

    valid: list[str] = []
    invalid: list[tuple[str, str]] = []
    duplicates: list[str] = []
    seen: set[str] = set()

    for token in tokens:
        if not token:
            continue
        if token in seen:
            duplicates.append(token)
            continue
        if is_valid_isin(token) or is_valid_wkn(token):
            seen.add(token)
            valid.append(token)
            continue
        reason = "ISIN-Prüfziffer ungültig" if _ISIN_SHAPE.fullmatch(token) else "weder ISIN noch WKN"
        invalid.append((token, reason))

    return IdentifierList(valid=valid, invalid=invalid, duplicates=duplicates)
