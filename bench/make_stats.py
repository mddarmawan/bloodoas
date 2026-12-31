#!/usr/bin/env python3
"""Render docs/pictures/stats-{light,dark}.svg from bench/results.md.

Run after bench/run.sh so the graphics always match the measured numbers.
Standard library only.
"""

import html
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "bench" / "results.md"
OUT_DIR = ROOT / "docs" / "pictures"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "card": "#161b22",
        "border": "#30363d",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "accent": "#3fb950",
        "bar_other": "#58a6ff",
        "bar_third": "#8b949e",
        "track": "#21262d",
    },
    "light": {
        "bg": "#ffffff",
        "card": "#f6f8fa",
        "border": "#d0d7de",
        "text": "#1f2328",
        "muted": "#656d76",
        "accent": "#1a7f37",
        "bar_other": "#0969da",
        "bar_third": "#8c959f",
        "track": "#eaeef2",
    },
}


def parse_results(text):
    sections = []
    current = None
    for line in text.splitlines():
        if line.startswith("### "):
            current = {"title": line[4:], "rows": {}}
            sections.append(current)
        elif line.startswith("| ") and current is not None:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 8 and cells[0] in ("bloodoas", "oasdiff", "openapi-changes"):
                current["rows"][cells[0]] = {
                    "version": cells[1],
                    "median": float(cells[2]),
                    "rss": float(cells[5]),
                    "size": float(cells[6]),
                }
    return sections


def ratio(big, small):
    r = big / small
    if r >= 10:
        return f"{r:.0f}x"
    return f"{r:.1f}x"


def ms(value):
    if value >= 100:
        return f"{value:.0f}"
    return f"{value:.1f}"


def esc(text):
    return html.escape(text, quote=True)


def text(x, y, value, size, fill, weight="400", anchor="start", spacing=None):
    extra = f' letter-spacing="{spacing}"' if spacing else ""
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}"{extra}>{esc(value)}</text>'
    )


def build_svg(theme_name, small, big):
    t = THEMES[theme_name]
    b = small["rows"]["bloodoas"]
    o = small["rows"]["oasdiff"]
    bb = big["rows"]["bloodoas"]
    ob = big["rows"]["oasdiff"]
    cb = big["rows"]["openapi-changes"]

    width = 1200
    height = 486
    parts = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="bloodoas benchmarks: {ms(b["median"])} ms on the Petstore fixture, '
        f'{ms(bb["median"])} ms on the 8.3 MB Stripe spec, {bb["rss"]:.1f} MB peak memory, '
        f'{bb["size"]:.2f} MB binary.">'
    )
    parts.append(
        "<style>text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}</style>"
    )
    parts.append(f'<rect width="{width}" height="{height}" rx="14" fill="{t["bg"]}"/>')
    parts.append(
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" '
        f'fill="none" stroke="{t["border"]}"/>'
    )

    cards = [
        (
            f'{ms(b["median"])} ms',
            "Petstore fixture check",
            f'oasdiff {ms(o["median"])} ms  ·  {ratio(o["median"], b["median"])} faster',
        ),
        (
            f'{ms(bb["median"])} ms',
            "Stripe spec (8.3 MB, 431 paths)",
            f'oasdiff {ms(ob["median"])} ms  ·  {ratio(ob["median"], bb["median"])} faster',
        ),
        (
            f'{bb["rss"]:.1f} MB',
            "peak memory on the Stripe spec",
            f'oasdiff {ob["rss"]:.0f} MB  ·  {ratio(ob["rss"], bb["rss"])} less memory',
        ),
        (
            f'{bb["size"]:.2f} MB',
            "single native binary, no runtime",
            f'oasdiff {ob["size"]:.1f} MB  ·  {ratio(ob["size"], bb["size"])} smaller',
        ),
    ]
    margin = 28
    gap = 16
    card_w = (width - 2 * margin - 3 * gap) / 4
    card_y = 24
    card_h = 162
    for i, (value, label, sub) in enumerate(cards):
        x = margin + i * (card_w + gap)
        parts.append(
            f'<rect x="{x:.1f}" y="{card_y}" width="{card_w:.1f}" height="{card_h}" rx="12" '
            f'fill="{t["card"]}" stroke="{t["border"]}"/>'
        )
        parts.append(text(round(x + 20, 1), card_y + 64, value, 40, t["accent"], "700"))
        parts.append(text(round(x + 20, 1), card_y + 96, label, 14, t["text"]))
        parts.append(text(round(x + 20, 1), card_y + 124, sub, 12, t["muted"]))

    chart_title = (
        f'Wall time on the Stripe spec (lower is better)  ·  '
        f'openapi-changes {ms(cb["median"])} ms, oasdiff {ms(ob["median"])} ms'
    )
    parts.append(text(margin, 214, chart_title, 13, t["muted"], "600", spacing="0.3"))

    bars = [
        ("bloodoas", "BloodOAS", bb["median"], t["accent"]),
        ("openapi-changes", "openapi-changes", cb["median"], t["bar_other"]),
        ("oasdiff", "oasdiff", ob["median"], t["bar_third"]),
    ]
    max_value = max(v for _, _, v, _ in bars)
    bar_x = 186
    bar_max_w = 720
    bar_h = 20
    row_y = 230
    row_step = 34
    parts.append(f'<rect x="{bar_x}" y="{row_y}" width="{bar_max_w}" height="{3 * row_step - 8}" rx="6" fill="{t["track"]}" opacity="0.35"/>')
    for i, (key, label, value, color) in enumerate(bars):
        y = row_y + i * row_step
        is_ours = key == "bloodoas"
        parts.append(text(margin, y + 15, label, 14, t["text"] if is_ours else t["muted"], "700" if is_ours else "400"))
        w = max(6.0, bar_max_w * value / max_value)
        parts.append(f'<rect x="{bar_x}" y="{y + 2}" width="{w:.1f}" height="{bar_h}" rx="6" fill="{color}"/>')
        parts.append(text(round(bar_x + w + 10, 1), y + 17, f"{ms(value)} ms", 13, t["text"], "700" if is_ours else "400"))

    parts.append(text(margin, 354, "Peak memory and binary size on the Stripe spec (lower is better)", 13, t["muted"], "600", spacing="0.3"))

    def metric_group(x_label, x_bar, max_w, values):
        rows = [
            ("bloodoas", "BloodOAS", values[0], t["accent"]),
            ("openapi-changes", "openapi-changes", values[1], t["bar_other"]),
            ("oasdiff", "oasdiff", values[2], t["bar_third"]),
        ]
        top = 372
        step = 30
        h = 18
        max_v = max(v for _, _, v, _ in rows)
        out = []
        for i, (key, label, value, color) in enumerate(rows):
            y = top + i * step
            ours = key == "bloodoas"
            out.append(text(x_label, y + 14, label, 13, t["text"] if ours else t["muted"], "700" if ours else "400"))
            w = max(6.0, max_w * value / max_v)
            out.append(f'<rect x="{x_bar}" y="{y + 2}" width="{w:.1f}" height="{h}" rx="5" fill="{color}"/>')
            label_text = f"{value:.2f} MB" if value < 1 else (f"{value:.0f} MB" if value >= 10 else f"{value:.1f} MB")
            out.append(text(round(x_bar + w + 8, 1), y + 15, label_text, 12, t["text"], "700" if ours else "400"))
        return "\n".join(out)

    parts.append(metric_group(margin, 178, 300, [bb["rss"], cb["rss"], ob["rss"]]))
    parts.append(metric_group(620, 742, 300, [bb["size"], cb["size"], ob["size"]]))

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    if not RESULTS.exists():
        print("bench/results.md not found; run bench/run.sh first", file=sys.stderr)
        return 1
    sections = parse_results(RESULTS.read_text())
    if len(sections) < 2:
        print("bench/results.md needs the fixture and Stripe tables", file=sys.stderr)
        return 1
    small, big = sections[0], sections[1]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        out = OUT_DIR / f"stats-{theme}.svg"
        out.write_text(build_svg(theme, small, big))
        print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
