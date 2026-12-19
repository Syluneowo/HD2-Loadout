"""Fail when a tracked file could contain a local install or calibration."""

import re
import subprocess
import sys
from pathlib import PurePosixPath


def check():
    records = subprocess.check_output(["git", "ls-files", "--stage", "-z"]).split(b"\0")
    errors = []
    allowed = {
        ".py",
        ".md",
        ".toml",
        ".spec",
        ".txt",
        ".yml",
        ".yaml",
        ".ps1",
        ".gitignore",
        ".gitattributes",
    }
    for record in records:
        if not record:
            continue
        attrs, name = record.split(b"\t", 1)
        path = PurePosixPath(name.decode("utf-8"))
        if not attrs.startswith((b"100644 ", b"100755 ")):
            errors.append(path)
            continue
        if str(path) == "src/scope.ico":
            continue
        if (
            path.suffix not in allowed
            and str(path)
            not in (
                ".gitignore",
                ".gitattributes",
                "LICENSE",
                "src/assets/icons.json",
                "tools/Launcher.cs",
                "tools/Updater.cs",
            )
        ) or path.parts[0] in {"data", "research", "local", "private", "build", "dist"}:
            errors.append(path)
            continue
        blob = subprocess.check_output(["git", "cat-file", "blob", attrs.split()[1].decode()])
        text = blob.decode("utf-8-sig")
        if re.search(
            r"(?i)(?:\b[a-z]:[/\\]|/U[s]ers/|/h[o]me/|codex-cl[ip]{2}board-|[0-9a-f]{26}\.dat|[0-9a-f]{26}-session|github_pat_[0-9a-z_]{18,}|gh[pousr]_[0-9a-z]{24,})",
            text,
        ):
            errors.append(path)
    if errors:
        print("Review staged files:", *[str(p) for p in errors], sep="\n")
        return 1
    print("Tracked source privacy check passed")
    return 0


if __name__ == "__main__":
    sys.exit(check())
