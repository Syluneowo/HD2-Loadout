"""Public project metadata and stable Windows release discovery."""

import json
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener

AUTHOR = "Syluneowo"
REPO = f"{AUTHOR}/HD2-Loadout"
PROJECT = f"https://github.com/{REPO}"
RELEASES = f"{PROJECT}/releases"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
VERSION = "0.5.3"
TAG = f"v{VERSION}"
AGENT = f"HD2-Loadout/{VERSION} (+{PROJECT}/issues)"
LIMIT = 512 * 1024


def version(tag):
    if not isinstance(tag, str) or not re.fullmatch(
        r"v(?:0|[1-9]\d{0,7})(?:\.(?:0|[1-9]\d{0,7})){2}", tag, re.ASCII
    ):
        raise ValueError("Invalid release tag")
    return tuple(int(n) for n in tag[1:].split("."))


def parse_release(raw):
    """Only accept stable releases that actually have the Windows package attached."""
    if len(raw) > LIMIT:
        raise ValueError("Oversized release metadata")
    item = json.loads(raw)
    if (
        not isinstance(item, dict)
        or item.get("draft") is not False
        or item.get("prerelease") is not False
    ):
        raise ValueError("Expected a published stable release")
    tag = item.get("tag_name")
    version(tag)
    assets = item.get("assets")
    filename = f"HD2-Loadout-{tag}-windows-x64.zip"
    if not isinstance(assets, list) or not any(
        isinstance(asset, dict) and asset.get("name") == filename and asset.get("state") == "uploaded"
        for asset in assets
    ):
        raise ValueError("Windows package unavailable")
    return tag


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def metadata():
    request = Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": AGENT})
    with build_opener(_NoRedirect()).open(request, timeout=8) as response:
        return response.read(LIMIT + 1)


def latest():
    return parse_release(metadata())


def release_page(tag):
    # Never open URLs supplied by remote metadata.
    version(tag)
    return f"{RELEASES}/tag/{tag}"
