#!/usr/bin/env python3
"""Differential coverage suite: BloodOAS vs oasdiff on shared spec pairs.

Usage:
    python3 scripts/diff/run.py
    scripts/diff/run.sh

By default this script:
  1. builds BloodOAS from the current checkout into bench/tools/bloodoas
     (override with --skip-build or --bloodoas PATH);
  2. ensures pinned oasdiff 1.46.0 is present in bench/tools/oasdiff, downloading
     the same release asset used by bench/fetch_tools.sh if needed;
  3. downloads pinned public OpenAPI specs into bench/corpus/diff/specs/ when not
     already cached there and generates deterministic revisions with
     scripts/diff/mutations.py;
  4. runs every fixture pair and every public-spec mutation pair through
     `bloodoas check --format json` and `oasdiff breaking --format json`;
  5. normalizes both outputs to comparable change keys (see normalize.py), matches
     findings per operation and target, writes raw artifacts to bench/diff-results/,
     and writes docs/DIFFERENTIAL.md.

Standard library only (Python 3.8+). Raw artifacts under bench/diff-results/ and
downloaded specs under bench/corpus/ are ignored by git.
"""

import argparse
import collections
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

import mutations  # noqa: E402
import normalize  # noqa: E402


OASDIFF_VERSION = "1.46.0"

PUBLIC_SPECS = (
    {
        "id": "petstore",
        "title": "Swagger Petstore (OpenAPI Generator sample)",
        "url": "https://raw.githubusercontent.com/OpenAPITools/openapi-generator/"
        "fd7b3c16da00557317c9d533a3bf99dace3577b0/"
        "modules/openapi-generator/src/test/resources/3_0/petstore.json",
        "repo": "OpenAPITools/openapi-generator",
        "path": "modules/openapi-generator/src/test/resources/3_0/petstore.json",
        "commit": "fd7b3c16da00557317c9d533a3bf99dace3577b0",
        "sha256": "4ae4310caae87f1b2f4ad8dee06d1e5a6e1df044e6caf5111e9597353a3fd53c",
        "expected_bytes": 24832,
        "notes": "Small canonical Petstore sample in JSON (OpenAPI 3.0.0).",
    },
    {
        "id": "openai",
        "title": "OpenAI API",
        "url": "https://raw.githubusercontent.com/openai/openai-openapi/"
        "8485dc76e807cb2a35b6aa1dee6843ae8f73286e/openapi.json",
        "repo": "openai/openai-openapi",
        "path": "openapi.json",
        "commit": "8485dc76e807cb2a35b6aa1dee6843ae8f73286e",
        "sha256": "354e3712cfc9cab0b8930de8861454e48602a2a96408ecdc65442b7f83fe44b8",
        "expected_bytes": 5646524,
        "notes": "Medium/large OpenAPI 3.1 spec; contains deprecated operations, which matters for operation removal.",
    },
    {
        "id": "stripe",
        "title": "Stripe API",
        "url": "https://raw.githubusercontent.com/stripe/openapi/"
        "659d57df0bc18a5d473acdb5b2c42c667ba2485e/openapi/spec3.json",
        "repo": "stripe/openapi",
        "path": "openapi/spec3.json",
        "commit": "659d57df0bc18a5d473acdb5b2c42c667ba2485e",
        "sha256": "7cff4cc46d0654101a36a3302f7544640f5f73e4f3cad6f264f0e23c19fa1776",
        "expected_bytes": 8317513,
        "notes": "Large OpenAPI 3.0 spec; same family of corpus as bench/run.sh, pinned to a commit here.",
    },
)


def log(message):
    print(message, file=sys.stderr, flush=True)


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(url, destination, expected_sha256=None, timeout=240):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if expected_sha256 is None:
            if destination.stat().st_size > 0:
                return False
        elif sha256_file(destination) == expected_sha256:
            return False
    log("Downloading %s" % url)
    request = urllib.request.Request(url, headers={"User-Agent": "bloodoas-diff-suite/1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        with tempfile.NamedTemporaryFile(dir=str(destination.parent), delete=False) as temp:
            temp_path = Path(temp.name)
            shutil.copyfileobj(response, temp, length=1024 * 1024)
    try:
        if expected_sha256 is not None:
            actual = sha256_file(temp_path)
            if actual != expected_sha256:
                raise RuntimeError(
                    "checksum mismatch for %s: expected %s, got %s"
                    % (url, expected_sha256, actual)
                )
        os.replace(temp_path, destination)
    finally:
        if temp_path.exists():
            temp_path.unlink()
    return True


def run_command(command, cwd=ROOT, timeout=240, check=False):
    try:
        proc = subprocess.run(
            command,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("command not found: %s (%s)" % (command[0], exc))
    if check and proc.returncode != 0:
        raise RuntimeError(
            "command failed (%s): %s\n%s" % (proc.returncode, " ".join(command), proc.stderr.strip())
        )
    return proc


def tool_version(command):
    try:
        proc = run_command(command, timeout=30)
        output = (proc.stdout or proc.stderr).strip().splitlines()
        return output[0] if output else "?"
    except Exception:
        return "?"


def ensure_bloodoas(root, args):
    binary = Path(args.bloodoas) if args.bloodoas else root / "bench/tools/bloodoas"
    if args.skip_build:
        if not binary.exists():
            raise RuntimeError("--skip-build requested but %s does not exist" % binary)
        return binary, tool_version([str(binary), "--version"])
    log("Building BloodOAS from current checkout...")
    proc = run_command(["blood", "build", "-o", str(binary)])
    if proc.returncode != 0:
        raise RuntimeError("blood build failed:\n%s\n%s" % (proc.stdout, proc.stderr))
    return binary, tool_version([str(binary), "--version"])


def ensure_oasdiff(root):
    tools_dir = root / "bench/tools"
    binary = tools_dir / "oasdiff"
    if binary.exists() and os.access(binary, os.X_OK):
        version = tool_version([str(binary), "--version"])
        if OASDIFF_VERSION in version:
            return binary, version
    system = platform.system()
    machine = platform.machine()
    if system == "Darwin" and machine == "arm64":
        asset = "oasdiff_1.46.0_darwin_all.tar.gz"
    elif system == "Linux" and machine in ("x86_64", "amd64"):
        asset = "oasdiff_1.46.0_linux_amd64.tar.gz"
    elif system == "Linux" and machine in ("aarch64", "arm64"):
        asset = "oasdiff_1.46.0_linux_arm64.tar.gz"
    else:
        found = shutil.which("oasdiff")
        if found:
            version = tool_version([found, "--version"])
            if OASDIFF_VERSION in version:
                return Path(found), version
        raise RuntimeError(
            "no prebuilt oasdiff %s for %s-%s and none on PATH" % (OASDIFF_VERSION, system, machine)
        )
    url = "https://github.com/oasdiff/oasdiff/releases/download/v%s/%s" % (OASDIFF_VERSION, asset)
    tools_dir.mkdir(parents=True, exist_ok=True)
    archive = tools_dir / "oasdiff.tar.gz"
    download_file(url, archive)
    with tarfile.open(archive, "r:gz") as tar:
        try:
            member = tar.getmember("oasdiff")
        except KeyError:
            member = next(m for m in tar.getmembers() if m.name.endswith("/oasdiff"))
        extracted = tar.extractfile(member)
        if extracted is None:
            raise RuntimeError("oasdiff binary missing from %s" % asset)
        temp = tools_dir / "oasdiff.tmp"
        with temp.open("wb") as handle:
            shutil.copyfileobj(extracted, handle)
    os.chmod(temp, 0o755)
    os.replace(temp, binary)
    archive.unlink()
    version = tool_version([str(binary), "--version"])
    if OASDIFF_VERSION not in version:
        raise RuntimeError("downloaded oasdiff has unexpected version: %s" % version)
    return binary, version


def fixture_pairs(root):
    pairs = []
    fixtures_dir = root / "fixtures"
    for base in sorted(fixtures_dir.glob("*-base.yaml")):
        revision = base.with_name(base.name.replace("-base.yaml", "-revision.yaml"))
        if not revision.exists():
            continue
        name = base.name[: -len("-base.yaml")]
        pairs.append(
            {
                "id": "fixture-%s" % name,
                "kind": "fixture",
                "title": name,
                "base": base.relative_to(root).as_posix(),
                "revision": revision.relative_to(root).as_posix(),
                "variant": None,
                "mutation": "checked-in fixture revision",
            }
        )
    petstore_base = fixtures_dir / "base.yaml"
    petstore_rev = fixtures_dir / "revision.yaml"
    if petstore_base.exists() and petstore_rev.exists():
        pairs.append(
            {
                "id": "fixture-petstore",
                "kind": "fixture",
                "title": "petstore",
                "base": petstore_base.relative_to(root).as_posix(),
                "revision": petstore_rev.relative_to(root).as_posix(),
                "variant": None,
                "mutation": "checked-in fixture revision",
            }
        )
    for name, base_rel, rev_rel in (
        ("multi", "fixtures/multi/base/openapi.yaml", "fixtures/multi/revision/openapi.yaml"),
        (
            "multi-inline",
            "fixtures/multi/base-inline.yaml",
            "fixtures/multi/revision-inline.yaml",
        ),
    ):
        if (root / base_rel).exists() and (root / rev_rel).exists():
            pairs.append(
                {
                    "id": "fixture-%s" % name,
                    "kind": "fixture",
                    "title": name,
                    "base": base_rel,
                    "revision": rev_rel,
                    "variant": None,
                    "mutation": "checked-in multi-file fixture revision",
                }
            )
    pairs.sort(key=lambda pair: pair["id"])
    return pairs


def public_pairs(root, corpus_root):
    pairs = []
    spec_metadata = []
    for spec in PUBLIC_SPECS:
        spec_dir = corpus_root / "specs" / spec["id"]
        base_path = spec_dir / "base.json"
        download_file(spec["url"], base_path, expected_sha256=spec["sha256"])
        with base_path.open("r", encoding="utf-8") as handle:
            base_doc = json.load(handle)
        paths = base_doc.get("paths") if isinstance(base_doc.get("paths"), dict) else {}
        components = base_doc.get("components") if isinstance(base_doc.get("components"), dict) else {}
        schemas = components.get("schemas") if isinstance(components.get("schemas"), dict) else {}
        operation_count = 0
        for item in paths.values():
            if isinstance(item, dict):
                for method in normalize.HTTP_METHODS:
                    if isinstance(item.get(method), dict):
                        operation_count += 1
        revisions = mutations.generate_revisions(base_doc, spec_dir / "revisions")
        meta = dict(spec)
        meta.update(
            {
                "base_path": base_path.relative_to(root).as_posix(),
                "actual_bytes": base_path.stat().st_size,
                "actual_sha256": sha256_file(base_path),
                "openapi": base_doc.get("openapi"),
                "path_count": len(paths),
                "operation_count": operation_count,
                "schema_count": len(schemas),
                "revisions": [],
            }
        )
        for revision in revisions:
            meta["revisions"].append(
                {
                    "variant": revision["variant"],
                    "title": revision["title"],
                    "applicable": revision["applicable"],
                    "description": revision["description"],
                    "bytes": revision["path"].stat().st_size if revision["path"] else None,
                }
            )
            if not revision["applicable"]:
                continue
            rev_rel = revision["path"].relative_to(root).as_posix()
            pairs.append(
                {
                    "id": "public-%s-%s" % (spec["id"], revision["variant"]),
                    "kind": "public",
                    "title": "%s: %s" % (spec["title"], revision["variant"]),
                    "spec_id": spec["id"],
                    "variant": revision["variant"],
                    "mutation": revision["description"],
                    "base": base_path.relative_to(root).as_posix(),
                    "revision": rev_rel,
                }
            )
        spec_metadata.append(meta)
    return pairs, spec_metadata


def normalize_comparison(blood_findings, oas_findings):
    blood_items = []
    for index, finding in enumerate(blood_findings):
        entries = normalize.blood_entries(finding)
        keys = {entry["key"] for entry in entries}
        blood_items.append((index, finding, entries, keys))
    oas_items = []
    for index, finding in enumerate(oas_findings):
        entries = normalize.oasdiff_entries(finding)
        keys = {entry["key"] for entry in entries}
        oas_items.append((index, finding, entries, keys))

    blood_all = set().union(*(item[3] for item in blood_items)) if blood_items else set()
    oas_all = set().union(*(item[3] for item in oas_items)) if oas_items else set()
    shared = blood_all & oas_all

    blood_matched = [item for item in blood_items if item[3] & oas_all]
    oas_matched = [item for item in oas_items if item[3] & blood_all]
    blood_unmatched = [item for item in blood_items if not (item[3] & oas_all)]
    oas_unmatched = [item for item in oas_items if not (item[3] & blood_all)]

    def key_dict(key):
        return {"scope": key[0], "family": key[1], "target": key[2]}

    def key_text(key):
        return "%s :: %s :: %s" % key

    matched_keys = sorted(key_text(key) for key in shared)

    # Group unmatched BloodOAS findings by their primary change key.
    blood_groups = collections.OrderedDict()
    for index, finding, entries, _keys in blood_unmatched:
        primary = entries[0]
        key = primary["key"]
        group = blood_groups.setdefault(
            key,
            {
                "key": key_text(key),
                "scope": key[0],
                "family": key[1],
                "target": key[2],
                "rule": finding.get("rule"),
                "findings": [],
            },
        )
        group["findings"].append(normalize.summarize_finding_bos(finding))
    blood_only = []
    classification_counts = collections.defaultdict(lambda: {"keys": 0, "findings": 0})
    for group in blood_groups.values():
        first_finding = group["findings"][0]
        entry_like = {"target": group["target"]}
        category, rationale = normalize.classify_blood_only(
            group["rule"], entry_like, first_finding
        )
        group["category"] = category
        group["rationale"] = rationale
        blood_only.append(group)
        classification_counts[category]["keys"] += 1
        classification_counts[category]["findings"] += len(group["findings"])
    blood_only.sort(key=lambda item: (item["category"], item["family"], item["scope"], item["target"]))

    # Group unmatched oasdiff findings by their primary change key.
    oas_groups = collections.OrderedDict()
    for index, finding, entries, _keys in oas_unmatched:
        primary = entries[0]
        key = primary["key"]
        group = oas_groups.setdefault(
            key,
            {
                "key": key_text(key),
                "scope": key[0],
                "family": key[1],
                "target": key[2],
                "oasdiff_ids": [],
                "findings": [],
            },
        )
        oid = finding.get("id")
        if oid not in group["oasdiff_ids"]:
            group["oasdiff_ids"].append(oid)
        group["findings"].append(normalize.summarize_finding_oas(finding))
    oas_only = sorted(
        oas_groups.values(), key=lambda item: (item["family"], item["scope"], item["target"])
    )

    return {
        "bloodoas_findings": len(blood_findings),
        "oasdiff_findings": len(oas_findings),
        "matched_keys_count": len(shared),
        "matched_keys": matched_keys,
        "bloodoas_matched_findings": len(blood_matched),
        "oasdiff_matched_findings": len(oas_matched),
        "oasdiff_only_keys_count": len(oas_only),
        "oasdiff_only_findings": sum(len(group["findings"]) for group in oas_only),
        "bloodoas_only_keys_count": len(blood_only),
        "bloodoas_only_findings": sum(len(group["findings"]) for group in blood_only),
        "bloodoas_only": blood_only,
        "oasdiff_only": oas_only,
        "bloodoas_only_classification": dict(classification_counts),
    }


def run_pair(root, bloodoas, oasdiff, pair, results_dir):
    base_rel = pair["base"]
    revision_rel = pair["revision"]
    base_path = root / base_rel
    revision_path = root / revision_rel
    pair_result = dict(pair)
    pair_result["base_bytes"] = base_path.stat().st_size
    pair_result["revision_bytes"] = revision_path.stat().st_size
    errors = []

    blood_proc = run_command(
        [str(bloodoas), "check", base_rel, revision_rel, "--format", "json"]
    )
    raw_dir = results_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    blood_raw_path = raw_dir / (pair["id"] + ".bloodoas.json")
    blood_raw_path.write_text(blood_proc.stdout, encoding="utf-8")
    blood_findings = []
    if blood_proc.returncode not in (0, 1):
        errors.append(
            "bloodoas exit %d: %s" % (blood_proc.returncode, blood_proc.stderr.strip()[:400])
        )
    try:
        parsed = json.loads(blood_proc.stdout) if blood_proc.stdout.strip() else {}
        blood_findings = parsed.get("findings", []) if isinstance(parsed, dict) else []
    except json.JSONDecodeError as exc:
        errors.append("bloodoas JSON parse error: %s" % exc)

    oas_proc = run_command(
        [str(oasdiff), "breaking", base_rel, revision_rel, "--format", "json"]
    )
    oas_raw_path = raw_dir / (pair["id"] + ".oasdiff.json")
    oas_raw_path.write_text(oas_proc.stdout, encoding="utf-8")
    oas_findings = []
    if oas_proc.returncode != 0:
        errors.append(
            "oasdiff exit %d: %s" % (oas_proc.returncode, oas_proc.stderr.strip()[:400])
        )
    try:
        output = oas_proc.stdout.strip()
        parsed = json.loads(output) if output else []
        if parsed is None:
            parsed = []
        if isinstance(parsed, list):
            oas_findings = parsed
        else:
            errors.append("oasdiff JSON output was not a list")
    except json.JSONDecodeError as exc:
        errors.append("oasdiff JSON parse error: %s" % exc)

    pair_result["bloodoas"] = {
        "exit_code": blood_proc.returncode,
        "finding_count": len(blood_findings),
        "findings": [normalize.summarize_finding_bos(f) for f in blood_findings],
        "raw_file": blood_raw_path.relative_to(root).as_posix(),
    }
    pair_result["oasdiff"] = {
        "exit_code": oas_proc.returncode,
        "finding_count": len(oas_findings),
        "findings": [normalize.summarize_finding_oas(f) for f in oas_findings],
        "raw_file": oas_raw_path.relative_to(root).as_posix(),
    }
    pair_result["errors"] = errors
    if errors:
        pair_result["comparison"] = {
            "bloodoas_findings": len(blood_findings),
            "oasdiff_findings": len(oas_findings),
            "matched_keys_count": 0,
            "matched_keys": [],
            "bloodoas_matched_findings": 0,
            "oasdiff_matched_findings": 0,
            "oasdiff_only_keys_count": 0,
            "oasdiff_only_findings": 0,
            "bloodoas_only_keys_count": 0,
            "bloodoas_only_findings": 0,
            "bloodoas_only": [],
            "oasdiff_only": [],
            "bloodoas_only_classification": {},
        }
    else:
        pair_result["comparison"] = normalize_comparison(blood_findings, oas_findings)
    return pair_result


def aggregate_results(pair_results):
    totals = collections.Counter()
    gap_categories = collections.defaultdict(
        lambda: {"keys": 0, "findings": 0, "examples": []}
    )
    blood_categories = collections.defaultdict(
        lambda: {"keys": 0, "findings": 0, "rationales": set(), "examples": []}
    )
    blood_rules = collections.defaultdict(
        lambda: {"keys": 0, "findings": 0, "categories": set()}
    )
    by_kind = collections.defaultdict(collections.Counter)
    for pair in pair_results:
        comp = pair["comparison"]
        kind = pair["kind"]
        totals["pairs"] += 1
        totals["errors"] += len(pair.get("errors", []))
        totals["bloodoas_findings"] += comp["bloodoas_findings"]
        totals["oasdiff_findings"] += comp["oasdiff_findings"]
        totals["matched_keys"] += comp["matched_keys_count"]
        totals["bloodoas_matched_findings"] += comp["bloodoas_matched_findings"]
        totals["oasdiff_matched_findings"] += comp["oasdiff_matched_findings"]
        totals["oasdiff_only_keys"] += comp["oasdiff_only_keys_count"]
        totals["oasdiff_only_findings"] += comp["oasdiff_only_findings"]
        totals["bloodoas_only_keys"] += comp["bloodoas_only_keys_count"]
        totals["bloodoas_only_findings"] += comp["bloodoas_only_findings"]
        by_kind[kind]["pairs"] += 1
        by_kind[kind]["bloodoas_findings"] += comp["bloodoas_findings"]
        by_kind[kind]["oasdiff_findings"] += comp["oasdiff_findings"]
        by_kind[kind]["matched_keys"] += comp["matched_keys_count"]
        by_kind[kind]["bloodoas_matched_findings"] += comp["bloodoas_matched_findings"]
        by_kind[kind]["oasdiff_matched_findings"] += comp["oasdiff_matched_findings"]
        by_kind[kind]["oasdiff_only_keys"] += comp["oasdiff_only_keys_count"]
        by_kind[kind]["oasdiff_only_findings"] += comp["oasdiff_only_findings"]
        by_kind[kind]["bloodoas_only_keys"] += comp["bloodoas_only_keys_count"]
        by_kind[kind]["bloodoas_only_findings"] += comp["bloodoas_only_findings"]
        for group in comp["oasdiff_only"]:
            category = "+".join(group["oasdiff_ids"]) or group["family"]
            entry = gap_categories[category]
            entry["keys"] += 1
            entry["findings"] += len(group["findings"])
            if len(entry["examples"]) < 3:
                entry["examples"].append((pair["id"], group["key"]))
        for group in comp["bloodoas_only"]:
            category = group["category"]
            entry = blood_categories[category]
            entry["keys"] += 1
            entry["findings"] += len(group["findings"])
            entry["rationales"].add(group["rationale"])
            if len(entry["examples"]) < 3:
                entry["examples"].append((pair["id"], group["key"]))
            rule_entry = blood_rules[group["rule"]]
            rule_entry["keys"] += 1
            rule_entry["findings"] += len(group["findings"])
            rule_entry["categories"].add(category)
    return {
        "totals": dict(totals),
        "by_kind": {kind: dict(counts) for kind, counts in sorted(by_kind.items())},
        "gap_categories": gap_categories,
        "blood_categories": blood_categories,
        "blood_rules": blood_rules,
    }


# ------------------------------- report --------------------------------------


def esc(text):
    value = "" if text is None else str(text)
    return value.replace("|", "\\|").replace("\n", "<br>")


def md_table(headers, rows):
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(esc(cell) for cell in row) + " |")
    return "\n".join(lines)


def fmt_int(value):
    return "{:,}".format(int(value))


def build_report(metadata, pair_results, spec_metadata, aggregate):
    totals = aggregate["totals"]
    lines = []
    lines.append("# Differential coverage: BloodOAS vs oasdiff")
    lines.append("")
    lines.append(
        "This report is generated by `scripts/diff/run.py` (one command: `scripts/diff/run.sh`). "
        "It compares BloodOAS findings with oasdiff breaking-change findings on the same base/revision "
        "spec pairs and separates agreed breaking changes, oasdiff-only coverage gaps, and BloodOAS-only findings."
    )
    lines.append("")
    lines.append("## Run metadata")
    lines.append("")
    lines.append(
        md_table(
            ["Field", "Value"],
            [
                ("Generated (UTC)", metadata["generated"]),
                ("Platform", metadata["platform"]),
                ("BloodOAS binary", "`bench/tools/bloodoas` (%s)" % metadata["bloodoas_version"]),
                ("BloodOAS compiler", metadata.get("blood_version") or "n/a"),
                (
                    "oasdiff binary",
                    "`bench/tools/oasdiff` (%s, pinned %s)"
                    % (metadata["oasdiff_version"], OASDIFF_VERSION),
                ),
                ("Python", metadata["python"]),
                ("Commands", "`bloodoas check BASE REV --format json`; `oasdiff breaking BASE REV --format json`"),
                ("Raw artifacts", "`bench/diff-results/results.json`, `bench/diff-results/raw/*.json`"),
            ],
        )
    )
    lines.append("")
    lines.append("## Headline numbers")
    lines.append("")
    lines.append(
        md_table(
            ["Metric", "Value"],
            [
                ("Spec pairs", fmt_int(totals.get("pairs", 0))),
                ("Pair errors", fmt_int(totals.get("errors", 0))),
                ("BloodOAS findings", fmt_int(totals.get("bloodoas_findings", 0))),
                ("oasdiff breaking findings", fmt_int(totals.get("oasdiff_findings", 0))),
                ("Matched change keys", fmt_int(totals.get("matched_keys", 0))),
                (
                    "BloodOAS findings matched",
                    fmt_int(totals.get("bloodoas_matched_findings", 0)),
                ),
                (
                    "oasdiff findings matched",
                    fmt_int(totals.get("oasdiff_matched_findings", 0)),
                ),
                (
                    "oasdiff-only change keys (coverage gaps)",
                    fmt_int(totals.get("oasdiff_only_keys", 0)),
                ),
                (
                    "oasdiff-only raw findings",
                    fmt_int(totals.get("oasdiff_only_findings", 0)),
                ),
                (
                    "BloodOAS-only change keys",
                    fmt_int(totals.get("bloodoas_only_keys", 0)),
                ),
                (
                    "BloodOAS-only raw findings",
                    fmt_int(totals.get("bloodoas_only_findings", 0)),
                ),
            ],
        )
    )
    lines.append("")
    lines.append("By corpus kind:")
    lines.append("")
    kind_rows = []
    for kind in sorted(aggregate["by_kind"]):
        counts = aggregate["by_kind"][kind]
        kind_rows.append(
            [
                kind,
                fmt_int(counts.get("pairs", 0)),
                fmt_int(counts.get("bloodoas_findings", 0)),
                fmt_int(counts.get("oasdiff_findings", 0)),
                fmt_int(counts.get("matched_keys", 0)),
                fmt_int(counts.get("oasdiff_only_keys", 0)),
                fmt_int(counts.get("oasdiff_only_findings", 0)),
                fmt_int(counts.get("bloodoas_only_keys", 0)),
                fmt_int(counts.get("bloodoas_only_findings", 0)),
            ]
        )
    lines.append(
        md_table(
            [
                "Kind",
                "Pairs",
                "BloodOAS findings",
                "oasdiff findings",
                "Matched keys",
                "oasdiff-only keys",
                "oasdiff-only findings",
                "BloodOAS-only keys",
                "BloodOAS-only findings",
            ],
            kind_rows,
        )
    )
    lines.append("")

    lines.append("## Method and matching")
    lines.append("")
    lines.append(
        "- BloodOAS is built from the current checkout with `blood build -o bench/tools/bloodoas`; "
        "oasdiff is pinned to version 1.46.0 (the same release used by `bench/run.sh`) and downloaded "
        "to `bench/tools/oasdiff` when absent."
    )
    lines.append(
        "- Every pair is run through `bloodoas check --format json` and `oasdiff breaking --format json`. "
        "Both commands use the default rule sets; no policy, ignore, or severity configuration is applied."
    )
    lines.append(
        "- Findings are normalized into a change key `(scope, family, target)`: `scope` is `METHOD /path` "
        "(with path template parameter names erased, so `/pets/{id}` and `/pets/{petId}` match) or `global`; "
        "`family` is the BloodOAS rule name (oasdiff rule ids are mapped onto equivalent families); `target` "
        "identifies the changed property path, parameter name/location (including object-valued parameter "
        "property paths), response status, media type, header, schema root, discriminator mapping, or "
        "security scheme/flow/scope."
    )
    lines.append(
        "- Property paths are normalized across representations: oasdiff `allOf[...]`/`oneOf[...]` qualifiers "
        "are stripped, BloodOAS `customer.email` and `items[]` become `customer/email` and `items/items`, and "
        "oasdiff's root-array `items/` prefix and array-item property `items` aliases are accepted. "
        "`parameter-location-changed` expands to the old-location removal plus new-location required addition, "
        "which matches oasdiff's split representation. Security requirement removal is compared by scheme "
        "because BloodOAS reports global policy removal once while oasdiff reports inherited endpoint removal. "
        "OpenAPI 3.1 type-list changes map oasdiff scalar type IDs whose text carries comma-separated type "
        "lists onto `type-list-narrowed`/`type-list-widened`, and oasdiff response-body checks that omit the "
        "status code match through a `response:?:schema` alias. Const, dependentRequired, webhook, and "
        "callback checks map onto the matching BloodOAS rule families and targets; oasdiff reports "
        "array-item and union-branch const changes with an empty property name, which matches through "
        "nested-root aliases. Callback removal is a BloodOAS-only extra rule because oasdiff 1.46.0 has "
        "no active callback checks."
    )
    lines.append(
        "- A raw finding can contribute multiple keys (the two sides of a parameter location change) or alias "
        "keys (root array item representations). A finding is counted as matched when at least one of its keys "
        "is present on the other side. Multiple oasdiff findings sharing one key (for example several enum "
        "values removed from one property, or several constraint changes on one property) collapse onto one "
        "BloodOAS finding, so matched raw finding counts can exceed matched change key counts."
    )
    lines.append(
        "- `oasdiff-only` means no BloodOAS change key matched the oasdiff finding. These are reported as "
        "coverage gaps, grouped by oasdiff rule id, with the raw count noted. `BloodOAS-only` means no oasdiff "
        "breaking finding matched; these are classified as `oasdiff-non-breaking` (oasdiff has an equivalent "
        "check at info/compatible level or intentionally only breaks on a narrower case), `bloodoas-extra-rule` "
        "(no equivalent oasdiff breaking check), or `needs-review` (unexplained)."
    )
    lines.append("")

    lines.append("## Corpus")
    lines.append("")
    lines.append("### Existing fixtures")
    lines.append("")
    fixture_pairs = [pair for pair in pair_results if pair["kind"] == "fixture"]
    fixture_rows = []
    for pair in fixture_pairs:
        fixture_rows.append(
            [
                "`%s`" % pair["id"],
                "`%s`" % pair["base"],
                "`%s`" % pair["revision"],
                fmt_int(pair["base_bytes"]),
                fmt_int(pair["revision_bytes"]),
                esc(pair["mutation"]),
            ]
        )
    lines.append(
        md_table(
            ["Pair", "Base", "Revision", "Base bytes", "Revision bytes", "Revision source"],
            fixture_rows,
        )
    )
    lines.append("")
    lines.append(
        "Fixture pairs come from the repository's checked-in `fixtures/` directory. "
        "The multi-file pairs read external `$ref` files relative to `fixtures/multi/{base,revision}/` "
        "(`multi`) and use the bundled inline copies (`multi-inline`)."
    )
    lines.append("")
    lines.append("### Public specs")
    lines.append("")
    public_rows = []
    for spec in spec_metadata:
        source = "[%s@%s `%s`](%s)" % (
            spec["repo"],
            spec["commit"][:12],
            spec["path"],
            spec["url"],
        )
        public_rows.append(
            [
                spec["title"],
                source,
                spec["openapi"],
                fmt_int(spec["actual_bytes"]),
                fmt_int(spec["path_count"]),
                fmt_int(spec["operation_count"]),
                fmt_int(spec["schema_count"]),
                "`%s`" % spec["actual_sha256"],
            ]
        )
    lines.append(
        md_table(
            [
                "Spec",
                "Pinned source",
                "OpenAPI",
                "Base bytes",
                "Paths",
                "Operations",
                "Schemas",
                "Base SHA-256",
            ],
            public_rows,
        )
    )
    lines.append("")
    lines.append("Exact pinned source URLs:")
    lines.append("")
    for spec in spec_metadata:
        lines.append("- **%s**: %s" % (spec["title"], spec["url"]))
    lines.append("")
    lines.append(
        "Downloaded bases are cached under `bench/corpus/diff/specs/<id>/base.json` (ignored by git); "
        "the harness verifies the SHA-256 above and re-downloads on mismatch. Revisions are regenerated "
        "deterministically on every run from the pinned base into "
        "`bench/corpus/diff/specs/<id>/revisions/<variant>.json`."
    )
    lines.append("")
    lines.append("### Public deterministic revisions")
    lines.append("")
    revision_rows = []
    for spec in spec_metadata:
        for revision in spec["revisions"]:
            revision_rows.append(
                [
                    spec["id"],
                    "`%s`" % revision["variant"],
                    esc(revision["title"]),
                    "yes" if revision["applicable"] else "no",
                    fmt_int(revision["bytes"]) if revision["bytes"] is not None else "n/a",
                    esc(revision["description"]),
                ]
            )
    lines.append(
        md_table(
            ["Spec", "Variant", "Mutation", "Applicable", "Revision bytes", "Applied change"],
            revision_rows,
        )
    )
    lines.append("")
    lines.append("### Public mutation coverage summary")
    lines.append("")
    mutation_rows = []
    for variant, title in [(name, label) for name, label, _fn in mutations.MUTATIONS]:
        applicable_specs = []
        for spec in spec_metadata:
            for revision in spec["revisions"]:
                if revision["variant"] == variant and revision["applicable"]:
                    applicable_specs.append(spec["id"])
                    break
        pairs = [
            pair
            for pair in pair_results
            if pair.get("kind") == "public" and pair.get("variant") == variant
        ]
        blood_total = sum(pair["comparison"]["bloodoas_findings"] for pair in pairs)
        oas_total = sum(pair["comparison"]["oasdiff_findings"] for pair in pairs)
        matched_total = sum(pair["comparison"]["matched_keys_count"] for pair in pairs)
        oas_only_total = sum(pair["comparison"]["oasdiff_only_keys_count"] for pair in pairs)
        blood_only_total = sum(pair["comparison"]["bloodoas_only_keys_count"] for pair in pairs)
        mutation_rows.append(
            [
                "`%s`" % variant,
                esc(title),
                "%d/%d%s"
                % (
                    len(applicable_specs),
                    len(spec_metadata),
                    " (%s)" % ", ".join("`%s`" % name for name in applicable_specs)
                    if applicable_specs
                    else "",
                ),
                fmt_int(len(pairs)),
                fmt_int(blood_total),
                fmt_int(oas_total),
                fmt_int(matched_total),
                fmt_int(oas_only_total),
                fmt_int(blood_only_total),
            ]
        )
    lines.append(
        md_table(
            [
                "Variant",
                "Mutation",
                "Applicable specs",
                "Pairs",
                "BloodOAS findings",
                "oasdiff findings",
                "Matched keys",
                "oasdiff-only keys",
                "BloodOAS-only keys",
            ],
            mutation_rows,
        )
    )
    lines.append("")
    lines.append(
        "Mutation rules are deterministic: walk paths in document order and HTTP methods in fixed order "
        "(`get`, `put`, `post`, `delete`, `options`, `head`, `patch`, `trace`), inspect responses in status "
        "order (`200`, `201`, then lexicographic), and pick the first matching property/parameter (sorted "
        "lexicographically where a choice is needed). Response and request body mutations resolve and clone "
        "local `$ref` targets before editing so the change stays scoped to that operation where possible. "
        "Every generated revision is validated before it is written (JSON object, preserved OpenAPI version, "
        "`info` and `paths`, JSON serialization round-trip, and difference from the base spec). A mutation "
        "with no applicable target in a pinned spec is recorded as not applicable instead of fabricating a "
        "revision. No randomness, timestamps, or network state affect revision bytes."
    )
    lines.append("")
    lines.append(
        "Caveats: the public specs are external projects and their content reflects the pinned commits above. "
        "OpenAI's first GET operation (`GET /assistants`) is marked `deprecated: true`, which exercises the "
        "difference between BloodOAS `operation-removed` and oasdiff's deprecation-aware "
        "`api-removed-without-deprecation`. Petstore is the OpenAPI Generator sample, not the Swagger Petstore "
        "YAML, so it stays JSON-parseable with the Python standard library. Stripe is the same upstream spec "
        "family used by `bench/run.sh` but pinned to a commit here. The mutation corpus has %d deterministic "
        "mutations per public spec, applied only where an applicable target exists. Object-valued parameter "
        "properties appear in Stripe and one OpenAI query parameter; OpenAPI 3.1 type lists and webhooks "
        "appear only in OpenAI; existing `const` values appear only in OpenAI, while eligible request "
        "properties and object bodies for `const`/`dependentRequired` additions exist in all three specs; "
        "callbacks and existing `dependentRequired` maps do not appear in the pinned public specs, so those "
        "variants are recorded as not applicable instead of fabricating revisions. The checked-in const and "
        "extensions fixtures exercise the batch 6 const, dependentRequired, webhook, and callback rules, and "
        "the remaining fixtures exercise the wider BloodOAS rule set."
        % len(mutations.MUTATIONS)
    )
    lines.append("")

    lines.append("## Aggregate findings")
    lines.append("")
    lines.append("### Top oasdiff-only coverage gaps")
    lines.append("")
    gap_rows = []
    for category, entry in sorted(
        aggregate["gap_categories"].items(),
        key=lambda item: (-item[1]["keys"], -item[1]["findings"], item[0]),
    ):
        examples = "; ".join("`%s` in `%s`" % (key, pair_id) for pair_id, key in entry["examples"])
        gap_rows.append(
            [
                "`%s`" % category,
                fmt_int(entry["keys"]),
                fmt_int(entry["findings"]),
                examples,
            ]
        )
    if not gap_rows:
        gap_rows.append(["(none)", "0", "0", ""])
    lines.append(md_table(["oasdiff rule category", "Gap keys", "Raw findings", "Examples"], gap_rows))
    lines.append("")
    lines.append("### BloodOAS-only findings by classification")
    lines.append("")
    classification_rows = []
    for category, entry in sorted(
        aggregate["blood_categories"].items(),
        key=lambda item: (-item[1]["keys"], item[0]),
    ):
        rationales = "; ".join(sorted(entry["rationales"]))
        examples = "; ".join("`%s` in `%s`" % (key, pair_id) for pair_id, key in entry["examples"])
        classification_rows.append(
            [
                "`%s`" % category,
                fmt_int(entry["keys"]),
                fmt_int(entry["findings"]),
                rationales,
                examples,
            ]
        )
    if not classification_rows:
        classification_rows.append(["(none)", "0", "0", "", ""])
    lines.append(
        md_table(
            ["Classification", "Keys", "Raw findings", "Rationale", "Examples"],
            classification_rows,
        )
    )
    lines.append("")
    lines.append("By BloodOAS rule:")
    lines.append("")
    rule_rows = []
    for rule, entry in sorted(
        aggregate["blood_rules"].items(), key=lambda item: (-item[1]["keys"], item[0])
    ):
        rule_rows.append(
            [
                "`%s`" % rule,
                fmt_int(entry["keys"]),
                fmt_int(entry["findings"]),
                ", ".join("`%s`" % category for category in sorted(entry["categories"])),
            ]
        )
    if not rule_rows:
        rule_rows.append(["(none)", "0", "0", ""])
    lines.append(md_table(["BloodOAS rule", "Keys", "Raw findings", "Classification"], rule_rows))
    lines.append("")

    lines.append("## Per-pair results")
    lines.append("")
    pair_rows = []
    for pair in pair_results:
        comp = pair["comparison"]
        status = "error" if pair.get("errors") else "ok"
        pair_rows.append(
            [
                "`%s`" % pair["id"],
                pair["kind"],
                fmt_int(pair["base_bytes"]),
                fmt_int(pair["revision_bytes"]),
                fmt_int(comp["bloodoas_findings"]),
                fmt_int(comp["oasdiff_findings"]),
                fmt_int(comp["matched_keys_count"]),
                fmt_int(comp["bloodoas_matched_findings"]),
                fmt_int(comp["oasdiff_matched_findings"]),
                fmt_int(comp["oasdiff_only_keys_count"]),
                fmt_int(comp["oasdiff_only_findings"]),
                fmt_int(comp["bloodoas_only_keys_count"]),
                fmt_int(comp["bloodoas_only_findings"]),
                status,
            ]
        )
    lines.append(
        md_table(
            [
                "Pair",
                "Kind",
                "Base bytes",
                "Revision bytes",
                "BloodOAS findings",
                "oasdiff findings",
                "Matched keys",
                "BloodOAS matched findings",
                "oasdiff matched findings",
                "oasdiff-only keys",
                "oasdiff-only findings",
                "BloodOAS-only keys",
                "BloodOAS-only findings",
                "Status",
            ],
            pair_rows,
        )
    )
    lines.append("")
    lines.append("### Public mutation pair details")
    lines.append("")
    public_rows = []
    for pair in pair_results:
        if pair["kind"] != "public":
            continue
        comp = pair["comparison"]
        public_rows.append(
            [
                "`%s`" % pair["id"],
                esc(pair["mutation"]),
                fmt_int(comp["bloodoas_findings"]),
                fmt_int(comp["oasdiff_findings"]),
                fmt_int(comp["matched_keys_count"]),
                fmt_int(comp["oasdiff_only_keys_count"]),
                fmt_int(comp["bloodoas_only_keys_count"]),
            ]
        )
    lines.append(
        md_table(
            [
                "Pair",
                "Applied change",
                "BloodOAS findings",
                "oasdiff findings",
                "Matched keys",
                "oasdiff-only keys",
                "BloodOAS-only keys",
            ],
            public_rows,
        )
    )
    lines.append("")

    lines.append("## oasdiff-only findings (coverage gaps)")
    lines.append("")
    gap_detail_rows = []
    for pair in pair_results:
        for group in pair["comparison"]["oasdiff_only"]:
            findings_text = "; ".join(
                "%s: %s" % (finding["id"], finding["text"] or "")
                for finding in group["findings"]
            )
            gap_detail_rows.append(
                [
                    "`%s`" % pair["id"],
                    "`%s`" % group["key"],
                    ", ".join("`%s`" % oid for oid in group["oasdiff_ids"]),
                    esc(findings_text),
                ]
            )
    if not gap_detail_rows:
        gap_detail_rows.append(["(none)", "", "", ""])
    lines.append(md_table(["Pair", "Change key", "oasdiff rule", "Finding text"], gap_detail_rows))
    lines.append("")

    lines.append("## BloodOAS-only findings")
    lines.append("")
    blood_detail_rows = []
    for pair in pair_results:
        for group in pair["comparison"]["bloodoas_only"]:
            subjects = "; ".join(
                finding.get("subject") or "" for finding in group["findings"]
            )
            blood_detail_rows.append(
                [
                    "`%s`" % pair["id"],
                    "`%s`" % group["key"],
                    "`%s`" % group["rule"],
                    esc(subjects),
                    "`%s`" % group["category"],
                    esc(group["rationale"]),
                ]
            )
    if not blood_detail_rows:
        blood_detail_rows.append(["(none)", "", "", "", "", ""])
    lines.append(
        md_table(
            ["Pair", "Change key", "BloodOAS rule", "Subject", "Classification", "Rationale"],
            blood_detail_rows,
        )
    )
    lines.append("")

    lines.append("## Matched change keys by pair")
    lines.append("")
    matched_rows = []
    for pair in pair_results:
        keys = pair["comparison"]["matched_keys"]
        matched_rows.append(
            [
                "`%s`" % pair["id"],
                fmt_int(len(keys)),
                "<br>".join("`%s`" % key for key in keys) if keys else "",
            ]
        )
    lines.append(md_table(["Pair", "Matched keys", "Keys"], matched_rows))
    lines.append("")

    if totals.get("errors", 0):
        lines.append("## Pair errors")
        lines.append("")
        error_rows = []
        for pair in pair_results:
            for error in pair.get("errors", []):
                error_rows.append(["`%s`" % pair["id"], esc(error)])
        lines.append(md_table(["Pair", "Error"], error_rows))
        lines.append("")

    lines.append("## Reproduce")
    lines.append("")
    lines.append("```sh")
    lines.append("export PATH=\"$HOME/.blood/bin:$PATH\"")
    lines.append("scripts/diff/run.sh")
    lines.append("```")
    lines.append("")
    lines.append(
        "The harness rebuilds `bench/tools/bloodoas`, downloads `bench/tools/oasdiff` if absent, "
        "fetches/caches the pinned public specs, regenerates revisions, rewrites "
        "`bench/diff-results/` raw artifacts and results JSON, and writes this file. "
        "See `scripts/diff/README.md` for options and artifact layout."
    )
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip-build", action="store_true", help="reuse existing bench/tools/bloodoas")
    parser.add_argument("--bloodoas", help="use this BloodOAS binary instead of building")
    parser.add_argument(
        "--report",
        default="docs/DIFFERENTIAL.md",
        help="markdown report path (default docs/DIFFERENTIAL.md)",
    )
    args = parser.parse_args()

    root = ROOT
    results_dir = root / "bench/diff-results"
    corpus_root = root / "bench/corpus/diff"
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "raw").mkdir(parents=True, exist_ok=True)

    bloodoas, bloodoas_version = ensure_bloodoas(root, args)
    oasdiff, oasdiff_version = ensure_oasdiff(root)
    blood_version = tool_version(["blood", "--version"])

    log("Preparing corpus...")
    fixture_list = fixture_pairs(root)
    public_list, spec_metadata = public_pairs(root, corpus_root)
    all_pairs = fixture_list + public_list
    log("Collected %d pairs (%d fixtures, %d public)" % (len(all_pairs), len(fixture_list), len(public_list)))

    pair_results = []
    for index, pair in enumerate(all_pairs, 1):
        log("[%d/%d] %s" % (index, len(all_pairs), pair["id"]))
        pair_results.append(run_pair(root, bloodoas, oasdiff, pair, results_dir))

    aggregate = aggregate_results(pair_results)
    metadata = {
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "platform": "%s %s (%s)" % (platform.system(), platform.release(), platform.machine()),
        "python": platform.python_version(),
        "bloodoas_version": bloodoas_version,
        "blood_version": blood_version,
        "oasdiff_version": oasdiff_version,
        "oasdiff_pinned": OASDIFF_VERSION,
        "commands": {
            "bloodoas": "bloodoas check BASE REV --format json",
            "oasdiff": "oasdiff breaking BASE REV --format json",
        },
    }

    results_document = {
        "metadata": metadata,
        "public_specs": spec_metadata,
        "aggregate": {
            "totals": aggregate["totals"],
            "by_kind": aggregate["by_kind"],
            "gap_categories": {
                category: {
                    "keys": entry["keys"],
                    "findings": entry["findings"],
                    "examples": [
                        {"pair": pair_id, "key": key} for pair_id, key in entry["examples"]
                    ],
                }
                for category, entry in aggregate["gap_categories"].items()
            },
            "bloodoas_only_classification": {
                category: {
                    "keys": entry["keys"],
                    "findings": entry["findings"],
                    "rationales": sorted(entry["rationales"]),
                    "examples": [
                        {"pair": pair_id, "key": key} for pair_id, key in entry["examples"]
                    ],
                }
                for category, entry in aggregate["blood_categories"].items()
            },
            "bloodoas_only_rules": {
                rule: {
                    "keys": entry["keys"],
                    "findings": entry["findings"],
                    "categories": sorted(entry["categories"]),
                }
                for rule, entry in aggregate["blood_rules"].items()
            },
        },
        "pairs": pair_results,
    }
    (results_dir / "results.json").write_text(
        json.dumps(results_document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    report = build_report(metadata, pair_results, spec_metadata, aggregate)
    report_path = root / args.report
    report_path.write_text(report, encoding="utf-8")
    (results_dir / "DIFFERENTIAL.md").write_text(report, encoding="utf-8")

    totals = aggregate["totals"]
    log(
        "Done: %d pairs, %d BloodOAS findings, %d oasdiff findings, "
        "%d matched keys, %d oasdiff-only keys, %d BloodOAS-only keys, %d errors"
        % (
            totals.get("pairs", 0),
            totals.get("bloodoas_findings", 0),
            totals.get("oasdiff_findings", 0),
            totals.get("matched_keys", 0),
            totals.get("oasdiff_only_keys", 0),
            totals.get("bloodoas_only_keys", 0),
            totals.get("errors", 0),
        )
    )
    if totals.get("errors", 0):
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        sys.exit(2)
