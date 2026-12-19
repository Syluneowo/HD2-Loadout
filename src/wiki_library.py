"""Separate the Wiki review queue from the user's offline direction library."""

import json
import logging
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from wiki_parser import parse_page

ORIGIN = "https://helldivers.wiki.gg"
SOURCE = ORIGIN + "/wiki/Stratagems"
LICENSE = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
API = ORIGIN + "/api.php?action=parse&page=Stratagems&prop=text%7Crevid&format=json&formatversion=2"
AGENT = "HD2-Loadout/0.5.0-beta.1 (+https://github.com/Syluneowo/HD2-Loadout/issues)"
MAX_SIZE = 2 * 1024 * 1024
ROW_KEYS = {"seq", "name", "source", "group", "event", "icon"}


class Backoff(OSError):
    def __init__(self, retry):
        super().__init__("Wiki rate limit")
        try:
            seconds = int(retry)
        except (TypeError, ValueError):
            try:
                seconds = int((parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError, OverflowError):
                seconds = 60
        self.seconds = max(10, min(86400, seconds))


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _get(url, content_type, limit):
    req = Request(url, headers={"User-Agent": AGENT, "Accept": content_type})
    try:
        with build_opener(_NoRedirect()).open(req, timeout=10) as response:
            if response.status != 200 or response.headers.get_content_type() != content_type:
                raise ValueError("Unexpected Wiki response")
            body = response.read(limit + 1)
            if not body or len(body) > limit:
                raise ValueError("Invalid Wiki response size")
            return body
    except HTTPError as exc:
        if exc.code == 429:
            raise Backoff(exc.headers.get("Retry-After")) from exc
        raise


def _validate(rows):
    if not isinstance(rows, list) or len(rows) > 512:
        raise ValueError("Unexpected library size")
    items = {}
    names = set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or row.keys() != ROW_KEYS
            or type(row["event"]) is not bool
            or not all(isinstance(row[k], str) for k in ROW_KEYS - {"event"})
        ):
            raise ValueError("Invalid library entry")
        seq, name, icon = row["seq"], row["name"].casefold(), row["icon"]
        if (
            not re.fullmatch("[0123]{3,16}", seq)
            or seq == "02130"
            or seq in items
            or name in names
            or row["group"] not in ("支", "防", "鹰", "轨")
            or any(
                not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./'’&()\-]{0,95}", text)
                or "//" in text
                or ".." in text
                for text in (name, row["source"])
            )
            or (
                icon
                and (
                    ".." in icon
                    or not re.fullmatch(
                        r"/images/[A-Za-z0-9][A-Za-z0-9_.-]{0,144}\.svg\?[0-9a-fA-F]{6,32}", icon
                    )
                )
            )
        ):
            raise ValueError("Invalid entry or conflicting directions")
        names.add(name)
        items[seq] = row
    return items


def _read(path):
    if not path.exists():
        return 0, 0, {}
    if path.stat().st_size > MAX_SIZE:
        raise ValueError("Invalid library size")
    doc = json.loads(path.read_text("utf-8"))
    if (
        not isinstance(doc, dict)
        or doc.get("version") != 1
        or doc.get("source") != SOURCE
        or any(type(doc.get(k)) is not int or not 0 < doc[k] < 10**11 for k in ("revision", "checked"))
    ):
        raise ValueError("Unexpected library format")
    return doc["revision"], doc["checked"], _validate(doc.get("rows"))


def _save(path, revision, checked, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    doc = {
        "version": 1,
        "source": SOURCE,
        "license": LICENSE,
        "revision": revision,
        "checked": checked,
        "rows": list(rows.values()),
    }
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(path)


def _active(folder, base):
    _, _, approved = _read(folder / "wiki" / "accepted.json")
    return {s: r for s, r in approved.items() if s not in base}


def accepted(folder: Path, base: dict[str, str]) -> dict[str, dict]:
    try:
        return _active(folder, base)
    except (ValueError, OSError, RecursionError):
        logging.warning("The approved library is unreadable. Using the original library.")
        return {}


def _compare(rows, base, approved, previous):
    if not base or not base.keys() <= rows.keys():
        raise ValueError("Missing or changed built-in directions")
    by_name = {v.casefold(): s for s, v in base.items()}
    for collection in (approved, previous):
        for seq, old in collection.items():
            by_name[old["name"].casefold()] = seq
            if seq in rows and (old["name"].casefold(), old["group"]) != (
                rows[seq]["name"].casefold(),
                rows[seq]["group"],
            ):
                raise ValueError("Changed stratagem identity")
    for s, r in rows.items():
        if by_name.get(r["name"].casefold(), s) != s:
            raise ValueError("Conflicting directions")


def cached(folder, base):
    """Return the last valid review list, never silently replace unreadable approvals."""
    active = _active(folder, base)
    rev, checked, rows = _read(folder / "wiki" / "available.json")
    if rev:
        _compare(rows, base, active, {})
    pending = [r for s, r in rows.items() if s not in base and s not in active]
    return checked, sorted(pending, key=lambda r: r["event"]), len(active)


def check(folder, base):
    doc = json.loads(_get(API, "application/json", MAX_SIZE))
    p = doc.get("parse") if isinstance(doc, dict) else None
    if (
        not isinstance(p, dict)
        or p.get("title") != "Stratagems"
        or p.get("pageid") != 556
        or type(p.get("revid")) is not int
        or not 0 < p["revid"] < 10**11
    ):
        raise ValueError("Unexpected Wiki page")
    rows = _validate(parse_page(p.get("text")))
    path = folder / "wiki" / "available.json"
    try:
        last, _, previous = _read(path)
    except (ValueError, RecursionError):
        last, previous = 0, {}
    if p["revid"] < last:
        raise ValueError("Older Wiki revision")
    _compare(rows, base, _active(folder, base), previous)
    _save(path, p["revid"], int(time.time()), rows)


def approve(folder, base, selected):
    """Only accept the exact entries the user saw, even if the cache was replaced."""
    path = folder / "wiki"
    active = _active(folder, base)
    rev, checked, rows = _read(path / "available.json")
    _compare(rows, base, active, {})
    chosen = _validate(selected)
    if not chosen or any(s in active or s in base or rows.get(s) != r for s, r in chosen.items()):
        raise ValueError("Review list changed")
    combined = _validate(list(active.values()) + list(chosen.values()))
    _save(path / "accepted.json", rev, checked, combined)
    # Only this explicit action fetches icons. No third-party SVG is stored or executed.
    missing = 0
    delay = 0
    for seq, entry in chosen.items():
        if not entry["icon"] or delay:
            missing += 1
            continue
        try:
            from wiki_icons import render_icon

            svg = _get(ORIGIN + entry["icon"], "image/svg+xml", 65536)
            png = render_icon(svg, entry["group"])
            target = path / "icons" / (seq + ".png")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".png.tmp")
            tmp.write_bytes(png)
            tmp.replace(target)
        except Exception as exc:
            # A missing/malformed reference never prevents manual use or local calibration.
            if isinstance(exc, Backoff):
                delay = exc.seconds
            logging.warning("No Wiki template for %s (%s)", seq, type(exc).__name__)
            missing += 1
    return missing, delay
