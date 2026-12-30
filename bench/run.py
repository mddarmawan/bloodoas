#!/usr/bin/env python3
"""Benchmark bloodoas against other OpenAPI diff CLIs on one spec pair.

Reads binaries from bench/tools/ (or PATH): bloodoas, oasdiff, openapi-changes.
Prints a Markdown table with median/mean/min wall time, peak RSS and binary size.
Standard library only.
"""

import argparse
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time

CMDS = {
    "bloodoas": lambda exe, base, rev: [exe, "check", base, rev],
    "oasdiff": lambda exe, base, rev: [exe, "breaking", base, rev],
    "openapi-changes": lambda exe, base, rev: [exe, "report", base, rev],
}
VERSION_ARGS = {
    "bloodoas": ["--version"],
    "oasdiff": ["--version"],
    "openapi-changes": ["version"],
}


def find_tool(tools_dir, name):
    candidate = os.path.join(tools_dir, name)
    if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
        return candidate
    return shutil.which(name)


def tool_version(exe, name):
    try:
        out = subprocess.run(
            [exe] + VERSION_ARGS[name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=10,
        ).stdout.strip()
        return out.splitlines()[0][:48] if out else "?"
    except Exception:
        return "?"


def time_run(cmd, runs):
    durations = []
    exit_code = None
    for _ in range(runs):
        start = time.perf_counter()
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        durations.append((time.perf_counter() - start) * 1000.0)
        exit_code = proc.returncode
    return durations, exit_code


def peak_rss_mb(cmd):
    time_bin = "/usr/bin/time"
    if not os.path.exists(time_bin):
        return None
    if platform.system() == "Darwin":
        args = [time_bin, "-l"] + cmd
        rss_re = re.compile(r"(\d+)\s+maximum resident set size")
        scale = 1024.0 * 1024.0
    else:
        args = [time_bin, "-v"] + cmd
        rss_re = re.compile(r"Maximum resident set size \(kbytes\):\s*(\d+)")
        scale = 1024.0
    proc = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    match = rss_re.search(proc.stderr)
    if not match:
        return None
    return int(match.group(1)) / scale


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--label", default="spec pair")
    parser.add_argument("--tools", default="bench/tools")
    parser.add_argument("--runs", type=int, default=15)
    parser.add_argument("--warmup", type=int, default=3)
    args = parser.parse_args()

    print(f"### {args.label}")
    print()
    print("| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    found = False
    for name in ("bloodoas", "oasdiff", "openapi-changes"):
        exe = find_tool(args.tools, name)
        if not exe:
            continue
        found = True
        cmd = CMDS[name](exe, args.base, args.revision)
        for _ in range(args.warmup):
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        durations, exit_code = time_run(cmd, args.runs)
        rss = peak_rss_mb(cmd)
        size_mb = os.path.getsize(exe) / (1024.0 * 1024.0)
        rss_text = f"{rss:.1f}" if rss is not None else "n/a"
        version = tool_version(exe, name)
        print(
            f"| {name} | {version} | {statistics.median(durations):.1f} | "
            f"{statistics.mean(durations):.1f} | {min(durations):.1f} | "
            f"{rss_text} | {size_mb:.2f} | {exit_code} |"
        )
    print()
    if not found:
        print("No benchmark binaries found; run `bench/fetch_tools.sh` and build `bench/tools/bloodoas`.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
