"""Read Markdown for the fixed project and release links, without opening a browser."""

import json
from pathlib import Path
from urllib.request import Request, build_opener

import project

ROOT = Path(__file__).resolve().parents[1]
TAG_PREFIX = project.RELEASES + "/tag/"
API = f"https://api.github.com/repos/{project.REPO}/releases"


def validate(url: str) -> str:
    if isinstance(url, str):
        if url in (project.PROJECT, project.RELEASES):
            return url
        if url.startswith(TAG_PREFIX):
            project.version(url[len(TAG_PREFIX) :])
            return url
    raise ValueError("Unknown project link")


def _text(stream):
    data = stream.read(project.LIMIT + 1)
    if len(data) > project.LIMIT:
        raise ValueError("Oversized response")
    text = data.decode("utf-8-sig").strip()
    if not text or text.lower().startswith(("<!doctype html", "<html")):
        raise ValueError("Expected Markdown or release metadata")
    return text


def _readme(english):
    return "README.md" if english else "README.zh-CN.md"


def content_local(url: str, english: bool) -> str:
    name = _readme(english) if validate(url) == project.PROJECT else "CHANGELOG.md"
    with (ROOT / name).open("rb") as stream:
        return _text(stream)


def _fetch(endpoint, accept):
    request = Request(endpoint, headers={"Accept": accept, "User-Agent": project.AGENT})
    with build_opener(project._NoRedirect()).open(request, timeout=8) as response:
        return _text(response)


def content_live(url: str, english: bool) -> str:
    if validate(url) == project.PROJECT:
        raw = f"https://raw.githubusercontent.com/{project.REPO}/main/{_readme(english)}"
        return _fetch(raw, "text/plain")
    tag = url[len(TAG_PREFIX) :] if url.startswith(TAG_PREFIX) else None
    endpoint = f"{API}/tags/{tag}" if tag else f"{API}?per_page=5"
    data = json.loads(_fetch(endpoint, "application/vnd.github+json"))
    rows = [data] if tag else data
    if not isinstance(rows, list):
        raise ValueError("Invalid release list")
    sections = []
    for row in rows:
        if not isinstance(row, dict) or row.get("draft") is not False:
            continue
        version = row.get("tag_name")
        title = row.get("name") or version
        notes = row.get("body") or ("No release notes." if english else "暂无更新说明。")
        if not all(isinstance(s, str) and s.strip() for s in (version, title, notes)):
            raise ValueError("Invalid release metadata")
        if tag and version != tag:
            raise ValueError("Release tag changed")
        sections.append(f"## {title}\n\n**{version}**\n\n{notes}")
        if len(sections) == 5:
            break
    if not sections:
        raise ValueError("No published releases")
    return "\n\n---\n\n".join(sections)
