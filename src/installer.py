"""Stage an opt-in update for the portable Windows build, without modifying the running app."""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

import project

ROOT = Path(__file__).resolve().parents[1]
HELPER = "HD2-Updater.exe"
PAYLOAD = "HD2-Loadout"
MAX_DOWNLOAD = 256 * 1024**2
MAX_EXPANDED = 768 * 1024**2
FILES = frozenset(
    (
        "HD2-Loadout.exe",
        HELPER,
        "HD2-Loadout.cmd",
        "Loadout-Keyboard.cmd",
        "Setup-Images.cmd",
        "START-HERE.txt",
        "THIRD-PARTY.txt",
        "LICENSE",
        "NOTICE.md",
        "README.md",
        "README.zh-CN.md",
        "CHANGELOG.md",
        "CONTRIBUTING.md",
        "requirements.txt",
        "Guide.html",
    )
)
DIRS = frozenset(("runtime", "src", "tools", "licenses"))


class Cancelled(Exception):
    pass


def portable(root):
    return (
        Path(sys.executable).resolve().parent == root / "runtime"
        and (root / "Guide.html").is_file()
        and not (root / ".git").exists()
        and all(
            (root / f).is_file() for f in (HELPER, "HD2-Loadout.exe", "src/app.py", "runtime/pythonw.exe")
        )
    )


def release(tag):
    """Refresh metadata on click. Pin the asset name and digest to this exact release."""
    if project.version(tag) <= project.version(project.TAG):
        raise ValueError("Not a newer release")
    raw = project.metadata()
    if project.parse_release(raw) != tag:
        raise ValueError("Release changed")
    name = f"HD2-Loadout-{tag}-windows-x64.zip"
    matches = [a for a in json.loads(raw)["assets"] if isinstance(a, dict) and a.get("name") == name]
    if len(matches) != 1:
        raise ValueError("Ambiguous asset")
    asset = matches[0]
    size = asset.get("size")
    digest = asset.get("digest")
    if not isinstance(digest, str) or not re.fullmatch("sha256:[a-f0-9]{64}", digest):
        raise ValueError("No GitHub digest")
    if type(size) is not int or not 0 < size <= MAX_DOWNLOAD:
        raise ValueError("Invalid download size")
    return f"{project.RELEASES}/download/{tag}/{name}", size, digest[7:]


class AssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != "https" or parsed.netloc not in {
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
            "github-releases.githubusercontent.com",
        }:
            raise ValueError("Unexpected download destination")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(target, tag, progress):
    url, size, expected = release(tag)
    seen = 0
    digest = hashlib.sha256()
    req = Request(url, headers={"User-Agent": project.AGENT, "Accept": "application/octet-stream"})
    with build_opener(AssetRedirect()).open(req, timeout=60) as response, target.open("xb") as out:
        if response.status != 200:
            raise OSError("Unable to fetch package")
        while block := response.read(256 * 1024):
            seen += len(block)
            if seen > size:
                raise ValueError("Excess data")
            digest.update(block)
            out.write(block)
            progress(seen * 85 // size)
    if seen != size or digest.hexdigest() != expected:
        raise ValueError("Download verification failed")


def _validate_archive(z):
    """Only allow the portable layout. User data and paths outside the package are excluded."""
    files = z.infolist()
    if len(files) > 5000 or sum(f.file_size for f in files) > MAX_EXPANDED:
        raise ValueError("Excess archive size")
    seen = set()
    top = set()
    for entry in files:
        parts = entry.filename.split("/")
        if (
            len(parts) < 2
            or parts[0] != PAYLOAD
            or len(entry.filename) > 200
            or entry.flag_bits & 1
            or stat.S_ISLNK(entry.external_attr >> 16)
            or entry.filename.lower() in seen
            or any(
                not re.fullmatch(r"[a-zA-Z0-9_.-]+", p)
                or p.endswith(".")
                or re.fullmatch(r"(?:aux|prn|con|nul|com\d|lpt\d)", p.split(".")[0], re.I)
                for p in parts
            )
            or (parts[1] not in (FILES if len(parts) == 2 else DIRS))
            or (parts[1:3] == ["src", "assets"] and parts[3:4] not in (["wiki"], ["icons.json"]))
        ):
            raise ValueError("Unexpected package entry")
        top.add(parts[1])
        seen.add(entry.filename.lower())
    if top != FILES | DIRS or any(
        f"{PAYLOAD}/{f}".lower() not in seen
        for f in (
            "src/app.py",
            "src/project.py",
            "src/assets/icons.json",
            "runtime/pythonw.exe",
            "src/assets/wiki/CREDITS.txt",
        )
    ):
        raise ValueError("Incomplete package")
    return files


def unpack(archive, work, tag, progress):
    with ZipFile(archive) as z:
        files = _validate_archive(z)
        for i, entry in enumerate(files):
            dest = work / entry.filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, dest.open("xb") as out:
                shutil.copyfileobj(src, out, 256 * 1024)
            progress(86 + (i + 1) * 13 // len(files))
    folder = work / PAYLOAD
    text = (folder / "src/project.py").read_text("utf-8")
    if f'VERSION = "{tag[1:]}"' not in text.splitlines():
        raise ValueError("Incorrect application version")
    for item in (HELPER, "HD2-Loadout.exe", "runtime/pythonw.exe"):
        with (folder / item).open("rb") as f:
            if f.read(2) != b"MZ":
                raise ValueError("Missing Windows application")


def stage(root, tag, progress):
    if root != ROOT or not portable(root):
        raise ValueError("Portable installation required")
    work = root / (".hd2-update-" + uuid.uuid4().hex)
    work.mkdir()
    try:
        archive = work / "update.zip"
        _download(archive, tag, progress)
        unpack(archive, work, tag, progress)
        archive.unlink()
        # The trusted current helper runs from its own folder after the parent exits.
        shutil.copyfile(root / HELPER, work / HELPER)
        progress(100)
        return work
    except Exception:
        discard(work)
        raise


def discard(work):
    if (
        work.parent == ROOT
        and re.fullmatch(r"\.hd2-update-[0-9a-f]{32}", work.name)
        and not (work / "previous").exists()
    ):
        shutil.rmtree(work, ignore_errors=True)


def start(work, keyboard):
    if work.parent != ROOT or not re.fullmatch(r"\.hd2-update-[0-9a-f]{32}", work.name):
        raise ValueError("Unexpected update folder")
    return subprocess.Popen(
        [str(work / HELPER), str(os.getpid()), "keyboard" if keyboard else "controller"],
        cwd=work,
        close_fds=True,
    )
