"""Helpers for Algeria administrative divisions (wilaya/daira/commune) using algeria-geo."""
from __future__ import annotations

import algeria_geo as geo


def wilaya_choices(*, include_empty: bool = True) -> list[tuple[str, str]]:
    choices: list[tuple[str, str]] = [("", "---------")] if include_empty else []
    for w in geo.get_wilayas():
        choices.append((w.code, f"{w.code} - {w.name_ar}"))
    return choices


def daira_choices(wilaya_code: str = "", *, include_empty: bool = True) -> list[tuple[str, str]]:
    choices: list[tuple[str, str]] = [("", "---------")] if include_empty else []
    dairas = geo.get_dairas(str(wilaya_code).zfill(2)) if wilaya_code else geo.get_all_dairas()
    for d in dairas:
        choices.append((d.code, d.name_ar))
    return choices


def commune_choices(wilaya_code: str = "", daira_code: str = "", *, include_empty: bool = True) -> list[tuple[str, str]]:
    choices: list[tuple[str, str]] = [("", "---------")] if include_empty else []
    if daira_code:
        communes = geo.get_communes_by_daira(str(daira_code))
    elif wilaya_code:
        communes = geo.get_communes(str(wilaya_code).zfill(2))
    else:
        communes = geo.get_all_communes()
    for c in communes:
        choices.append((c.code, c.name_ar))
    return choices


def wilaya_name(code: str) -> str:
    if not code:
        return ""
    w = geo.get_wilaya(str(code).zfill(2))
    return w.name_ar if w else str(code)


def daira_name(code: str) -> str:
    if not code:
        return ""
    d = geo.get_daira(str(code))
    return d.name_ar if d else str(code)


def commune_name(code: str) -> str:
    if not code:
        return ""
    c = geo.get_commune(str(code))
    return c.name_ar if c else str(code)


def wilaya_label(code: str) -> str:
    if not code:
        return ""
    w = geo.get_wilaya(str(code).zfill(2))
    if not w:
        return str(code)
    return f"{w.code} - {w.name_ar}"
