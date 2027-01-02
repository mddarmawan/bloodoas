#!/usr/bin/env python3
"""Update the Scoop and WinGet manifests from a release version and SHA256SUMS.txt.

Usage:
    python3 packaging/update-checksums.py 0.21.0 SHA256SUMS.txt
    python3 packaging/update-checksums.py 0.21.0 https://github.com/mddarmawan/bloodoas/releases/download/v0.21.0/SHA256SUMS.txt
    python3 packaging/update-checksums.py 0.21.0 SHA256SUMS.txt --check

The SHA256SUMS source can be a local file, an http(s) URL or - for stdin.
Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import urllib.request
from pathlib import Path

PACKAGING_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGING_DIR.parent
REPO_URL = "https://github.com/mddarmawan/bloodoas"
ASSET = "bloodoas-windows-x64.exe"
PACKAGE_ID = "mddarmawan.BloodOAS"

SCOOP_MANIFEST = PACKAGING_DIR / "scoop" / "bloodoas.json"
WINGET_VERSION = PACKAGING_DIR / "winget" / f"{PACKAGE_ID}.yaml"
WINGET_INSTALLER = PACKAGING_DIR / "winget" / f"{PACKAGE_ID}.installer.yaml"
WINGET_LOCALE = PACKAGING_DIR / "winget" / f"{PACKAGE_ID}.locale.en-US.yaml"

VERSION_RE = re.compile(r"^[vV]?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SUMS_LINE_RE = re.compile(r"^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$")


class PackagingError(Exception):
    pass


def parse_version(raw: str) -> str:
    match = VERSION_RE.match(raw.strip())
    if not match:
        raise PackagingError(f"version {raw!r} must look like X.Y.Z")
    return match.group(1)


def parse_date(raw: str) -> str:
    if not DATE_RE.match(raw):
        raise PackagingError(f"date {raw!r} must use YYYY-MM-DD")
    try:
        datetime.date.fromisoformat(raw)
    except ValueError as exc:
        raise PackagingError(f"date {raw!r} is not a valid calendar date") from exc
    return raw


def load_sums(source: str) -> str:
    if source == "-":
        return sys.stdin.read()
    if re.match(r"^https?://", source):
        request = urllib.request.Request(source, headers={"User-Agent": "bloodoas-packaging"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except OSError as exc:
            raise PackagingError(f"could not download {source}: {exc}") from exc
    try:
        return Path(source).read_text(encoding="utf-8")
    except OSError as exc:
        raise PackagingError(f"could not read {source}: {exc}") from exc


def extract_sha256(sums: str) -> str:
    for line in sums.splitlines():
        match = SUMS_LINE_RE.match(line)
        if match and match.group(2) == ASSET:
            return match.group(1).lower()
    raise PackagingError(f"{ASSET} is missing from the checksums")


def read_document(path: Path) -> tuple[str, str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise PackagingError(f"could not read {path}: {exc}") from exc
    newline = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8").replace("\r\n", "\n"), newline


def render_document(text: str, newline: str) -> bytes:
    return text.replace("\n", newline).encode("utf-8")


def replace_yaml_field(text: str, field: str, value: str, path: Path) -> str:
    pattern = re.compile(rf"(?m)^([ \t]*){re.escape(field)}:[^\n]*$")
    updated, count = pattern.subn(lambda match: f"{match.group(1)}{field}: {value}", text)
    if count == 0:
        raise PackagingError(f"{field} not found in {path.relative_to(REPO_ROOT).as_posix()}")
    if count > 1:
        raise PackagingError(f"{field} appears {count} times in {path.relative_to(REPO_ROOT).as_posix()}")
    return updated


def update_scoop(version: str, sha256: str, document: str) -> str:
    try:
        data = json.loads(document)
    except json.JSONDecodeError as exc:
        raise PackagingError(f"{SCOOP_MANIFEST.relative_to(REPO_ROOT).as_posix()} is not valid JSON: {exc}") from exc
    data["version"] = version
    architecture = data.setdefault("architecture", {})
    entry = architecture.setdefault("64bit", {})
    entry["url"] = f"{REPO_URL}/releases/download/v{version}/{ASSET}"
    entry["hash"] = sha256
    return json.dumps(data, indent=4, ensure_ascii=False) + "\n"


def update_winget_version(version: str, document: str) -> str:
    return replace_yaml_field(document, "PackageVersion", version, WINGET_VERSION)


def update_winget_installer(version: str, sha256: str, release_date: str | None, document: str) -> str:
    document = replace_yaml_field(document, "PackageVersion", version, WINGET_INSTALLER)
    if release_date is not None:
        document = replace_yaml_field(document, "ReleaseDate", release_date, WINGET_INSTALLER)
    url = f"{REPO_URL}/releases/download/v{version}/{ASSET}"
    document = replace_yaml_field(document, "InstallerUrl", url, WINGET_INSTALLER)
    return replace_yaml_field(document, "InstallerSha256", sha256.upper(), WINGET_INSTALLER)


def update_winget_locale(version: str, document: str) -> str:
    document = replace_yaml_field(document, "PackageVersion", version, WINGET_LOCALE)
    pattern = re.compile(r"(?m)^([ \t]*ReleaseNotesUrl:[ \t]*\S*/releases/tag/)v[^\s]+$")
    document, count = pattern.subn(lambda match: f"{match.group(1)}v{version}", document)
    if count != 1:
        relative = WINGET_LOCALE.relative_to(REPO_ROOT).as_posix()
        raise PackagingError(f"ReleaseNotesUrl tag not found exactly once in {relative}")
    return document


def plan_changes(version: str, sha256: str, release_date: str | None) -> list[tuple[Path, bytes]]:
    updates = [
        (SCOOP_MANIFEST, lambda document: update_scoop(version, sha256, document)),
        (WINGET_VERSION, lambda document: update_winget_version(version, document)),
        (WINGET_INSTALLER, lambda document: update_winget_installer(version, sha256, release_date, document)),
        (WINGET_LOCALE, lambda document: update_winget_locale(version, document)),
    ]
    changes = []
    for path, updater in updates:
        document, newline = read_document(path)
        changes.append((path, render_document(updater(document), newline)))
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Update the Scoop and WinGet manifests from a BloodOAS release version and SHA256SUMS.txt.",
    )
    parser.add_argument("version", help="release version without the tag prefix, for example 0.21.0")
    parser.add_argument("sums", help="path to SHA256SUMS.txt, an http(s) URL, or - for stdin")
    parser.add_argument(
        "--date",
        help="release date (YYYY-MM-DD) for the WinGet ReleaseDate field; defaults to today in UTC when writing",
    )
    parser.add_argument("--check", action="store_true", help="do not write files; exit 1 if any manifest is out of date")
    args = parser.parse_args(argv)

    try:
        version = parse_version(args.version)
        release_date = parse_date(args.date) if args.date else None
        sha256 = extract_sha256(load_sums(args.sums))
        if release_date is None and not args.check:
            release_date = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        changes = plan_changes(version, sha256, release_date)
    except PackagingError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    changed = []
    for path, data in changes:
        relative = path.relative_to(REPO_ROOT).as_posix()
        if path.read_bytes() == data:
            continue
        changed.append(relative)
        if not args.check:
            path.write_bytes(data)

    if args.check:
        if changed:
            for relative in changed:
                print(f"out of date: {relative}")
            return 1
        print(f"manifests match bloodoas {version} ({ASSET} sha256 {sha256})")
        return 0

    if changed:
        for relative in changed:
            print(f"updated {relative}")
    else:
        print("manifests already up to date")
    print(f"bloodoas {version} {ASSET} sha256 {sha256}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
