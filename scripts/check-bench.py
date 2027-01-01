#!/usr/bin/env python3
"""Check benchmark results against generous absolute regression ceilings.

Reads the Markdown written by bench/run.sh / bench/run.py and fails when the
BloodOAS Stripe row exceeds the wall-time median ceiling or the peak RSS
ceiling. Ceilings are loose on purpose: GitHub-hosted runners are shared and
slower than local machines, and medians move with load. Standard library only.
"""

import argparse
import pathlib
import sys

DEFAULT_RESULTS = "bench/results.md"
DEFAULT_MAX_STRIPE_MEDIAN_MS = 2000.0
DEFAULT_MAX_STRIPE_RSS_MB = 250.0


def parse_results(text):
    sections = []
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("### "):
            current = {"title": stripped[4:].strip(), "rows": {}}
            sections.append(current)
            continue
        if current is None or not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 7 or cells[0] != "bloodoas":
            continue
        try:
            median_ms = float(cells[2])
            rss_text = cells[5]
            rss_mb = None if rss_text in ("", "n/a", "-") else float(rss_text)
        except ValueError as exc:
            raise ValueError(f"cannot parse bloodoas row in {current['title']!r}: {stripped}") from exc
        current["rows"]["bloodoas"] = {"median_ms": median_ms, "peak_rss_mb": rss_mb}
    return sections


def main():
    parser = argparse.ArgumentParser(
        description="Fail if bloodoas Stripe benchmark results exceed regression ceilings."
    )
    parser.add_argument("results", nargs="?", default=DEFAULT_RESULTS, help="bench results Markdown")
    parser.add_argument(
        "--max-stripe-median-ms",
        type=float,
        default=DEFAULT_MAX_STRIPE_MEDIAN_MS,
        help=f"Stripe median wall-time ceiling in ms (default {DEFAULT_MAX_STRIPE_MEDIAN_MS:g})",
    )
    parser.add_argument(
        "--max-stripe-rss-mb",
        type=float,
        default=DEFAULT_MAX_STRIPE_RSS_MB,
        help=f"Stripe peak RSS ceiling in MB (default {DEFAULT_MAX_STRIPE_RSS_MB:g})",
    )
    args = parser.parse_args()

    try:
        text = pathlib.Path(args.results).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"check-bench: cannot read {args.results}: {exc}", file=sys.stderr)
        return 2

    try:
        sections = parse_results(text)
    except ValueError as exc:
        print(f"check-bench: {exc}", file=sys.stderr)
        return 2

    stripe = next((section for section in sections if "stripe" in section["title"].lower()), None)
    if stripe is None:
        print(f"check-bench: no Stripe section found in {args.results}", file=sys.stderr)
        return 2
    row = stripe["rows"].get("bloodoas")
    if row is None:
        print(f"check-bench: no bloodoas row in Stripe section of {args.results}", file=sys.stderr)
        return 2

    median_ms = row["median_ms"]
    rss_mb = row["peak_rss_mb"]
    print(f"check-bench: {args.results} ({stripe['title']})")
    print(
        f"check-bench: bloodoas Stripe median {median_ms:.1f} ms "
        f"(ceiling {args.max_stripe_median_ms:g} ms)"
    )
    if rss_mb is None:
        print(
            f"check-bench: bloodoas Stripe peak RSS n/a "
            f"(ceiling {args.max_stripe_rss_mb:g} MB; RSS check skipped)"
        )
    else:
        print(
            f"check-bench: bloodoas Stripe peak RSS {rss_mb:.1f} MB "
            f"(ceiling {args.max_stripe_rss_mb:g} MB)"
        )

    failed = False
    if median_ms > args.max_stripe_median_ms:
        print(
            f"check-bench: FAIL Stripe median {median_ms:.1f} ms exceeds ceiling "
            f"{args.max_stripe_median_ms:g} ms",
            file=sys.stderr,
        )
        failed = True
    if rss_mb is not None and rss_mb > args.max_stripe_rss_mb:
        print(
            f"check-bench: FAIL Stripe peak RSS {rss_mb:.1f} MB exceeds ceiling "
            f"{args.max_stripe_rss_mb:g} MB",
            file=sys.stderr,
        )
        failed = True
    if failed:
        return 1
    print("check-bench: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
