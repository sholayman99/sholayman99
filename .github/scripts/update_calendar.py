#!/usr/bin/env python3
"""Fetch GitHub contribution chart and render Dark Bento calendar & telemetry SVGs."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
import urllib.request

USERNAME = "sholayman99"
CALENDAR_OUT = Path("assets/calendar.svg")
TELEMETRY_OUT = Path("assets/bento-telemetry.svg")

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', 'Cascadia Code', 'SF Mono', Consolas, Menlo, monospace"

SCORE_COLORS = {
    "0": "#131d18",
    "1": "#174e32",
    "2": "#22864b",
    "3": "#34d399",
    "4": "#4ade80",
}


def fetch_ghchart_inner(username: str) -> str:
    url = f"https://ghchart.rshah.org/4ade80/{username}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; GitHubAction/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw_svg = resp.read().decode("utf-8")
    match = re.search(r"<svg[^>]*>(.*?)</svg>", raw_svg, re.DOTALL)
    if not match:
        raise ValueError("Failed to parse ghchart SVG content")
    return match.group(1)


def load_existing_inner(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    match = re.search(r"<g[^>]*id=\"cal-grid\"[^>]*>(.*?)</g>", raw, re.DOTALL)
    if match:
        return match.group(1)
    match = re.search(r"<g transform=\"translate\([^)]+\)\">(.*?)</g>", raw, re.DOTALL)
    if not match:
        raise ValueError("Failed to extract existing calendar grid")
    return match.group(1)


def compute_metrics(inner_svg: str) -> dict:
    rect_matches = re.findall(r"<rect([^>]+)/>", inner_svg)
    days: list[tuple[str, int]] = []
    for attrs in rect_matches:
        d_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', attrs)
        s_m = re.search(r'data-score="(\d+)"', attrs)
        if d_m and s_m:
            days.append((d_m.group(1), int(s_m.group(1))))

    days.sort(key=lambda x: x[0])
    active_days = sum(1 for _, s in days if s > 0)

    longest_streak = 0
    running = 0
    prev_dt = None
    for d_str, s in days:
        dt = datetime.strptime(d_str, "%Y-%m-%d").date()
        if s > 0:
            if prev_dt and (dt - prev_dt) == timedelta(days=1):
                running += 1
            else:
                running = 1
            longest_streak = max(longest_streak, running)
        else:
            running = 0
        prev_dt = dt

    # Current streak (allow today to be 0 if day hasn't ended yet)
    current_streak = 0
    for idx in range(len(days) - 1, -1, -1):
        _, s = days[idx]
        if s > 0:
            current_streak += 1
        elif idx == len(days) - 1:
            continue
        else:
            break

    monthly_active: dict[str, int] = defaultdict(int)
    monthly_score: dict[str, int] = defaultdict(int)
    for d_str, s in days:
        ym = d_str[:7]
        if s > 0:
            monthly_active[ym] += 1
        monthly_score[ym] += s

    sorted_months = sorted(monthly_score.keys())[-12:]
    month_bars = []
    for ym in sorted_months:
        label = datetime.strptime(ym + "-01", "%Y-%m-%d").strftime("%b").upper()
        month_bars.append((ym, label, monthly_active[ym], monthly_score[ym]))

    peak_month = max(month_bars, key=lambda x: x[3]) if month_bars else ("", "N/A", 0, 0)
    latest_date = days[-1][0] if days else datetime.now(timezone.utc).strftime("%Y-%m-%d")

    return {
        "total_days": len(days),
        "active_days": active_days,
        "longest_streak": longest_streak,
        "current_streak": current_streak,
        "month_bars": month_bars,
        "peak_month_label": f"{peak_month[1]} ({peak_month[2]}d)",
        "latest_date": latest_date,
    }


def style_calendar_inner(inner_content: str) -> str:
    rect_pattern = re.compile(r"<rect([^>]+)/>")

    def replace_rect(match: re.Match) -> str:
        attrs = match.group(1)
        score_match = re.search(r'data-score="(\d+)"', attrs)
        score = score_match.group(1) if score_match else "0"
        color = SCORE_COLORS.get(score, "#131d18")
        attrs = re.sub(r"fill:[^;]+;", f"fill:{color};", attrs)
        if "rx=" not in attrs:
            attrs += ' rx="2" ry="2"'
        return f"<rect{attrs}/>"

    styled = rect_pattern.sub(replace_rect, inner_content)
    styled = re.sub(r"fill:#767676;", "fill:#64748b;", styled)
    return styled


def render_calendar_svg(styled_inner: str, metrics: dict) -> str:
    legend_rects = []
    for idx, lvl in enumerate(["0", "1", "2", "3", "4"]):
        legend_rects.append(
            f'<rect x="{938 + idx * 14}" y="25" width="10" height="10" rx="2.5" fill="{SCORE_COLORS[lvl]}"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="244" viewBox="0 0 1080 244" role="img" aria-label="{USERNAME} GitHub contributions">
  <defs>
    <radialGradient id="cal-glow" cx="0.88" cy="0.08" r="0.65">
      <stop offset="0" stop-color="#4ade80" stop-opacity="0.09"/>
      <stop offset="1" stop-color="#4ade80" stop-opacity="0"/>
    </radialGradient>
    <style>
      text {{ font-family: {SANS}; }}
    </style>
  </defs>
  <g transform="translate(0, 4)">
    <rect width="1080" height="236" rx="18" fill="#0a100d"/>
    <rect width="1080" height="236" rx="18" fill="url(#cal-glow)"/>
    <rect x="0.6" y="0.6" width="1078.8" height="234.8" rx="17.4" fill="none" stroke="#1d2e25" stroke-width="1.2"/>

    <rect x="28" y="29" width="14" height="2" rx="1" fill="#4ade80"/>
    <text x="50" y="34" font-family="{MONO}" font-size="11.5" font-weight="600" letter-spacing="2" fill="#4ade80">09 · CONTRIBUTION CADENCE</text>
    <text x="275" y="34" font-family="{MONO}" font-size="11.5" fill="#64748b">@{USERNAME} · 365-DAY HEATMAP</text>

    <text x="928" y="34" text-anchor="end" font-family="{MONO}" font-size="11" fill="#64748b">LESS</text>
    {"".join(legend_rects)}
    <text x="1050" y="34" text-anchor="end" font-family="{MONO}" font-size="11" fill="#64748b">MORE</text>

    <line x1="28" y1="50" x2="1052" y2="50" stroke="#16221b" stroke-width="1"/>
    <g id="cal-grid" transform="translate(28, 62) scale(1.53)">
{styled_inner}
    </g>
  </g>
</svg>"""


def render_telemetry_svg(metrics: dict) -> str:
    bars = metrics["month_bars"]
    max_score = max((b[3] for b in bars), default=1) or 1

    bar_elems = []
    start_x = 34
    slot_w = 49
    max_h = 84
    base_y = 166
    for i, (_, label, active_d, score) in enumerate(bars):
        bh = max(8, int(round((score / max_score) * max_h)))
        bx = start_x + i * slot_w
        by = base_y - bh
        is_peak = score == max_score
        fill = "#4ade80" if is_peak else ("#22c55e" if score >= max_score * 0.6 else "#185335")
        bar_elems.append(
            f'<rect x="{bx}" y="{by}" width="32" height="{bh}" rx="6" fill="{fill}"/>'
            f'<text x="{bx + 16}" y="{by - 6}" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{"#86efac" if is_peak else "#64748b"}">{active_d}d</text>'
            f'<text x="{bx + 16}" y="{base_y + 18}" text-anchor="middle" font-family="{MONO}" font-size="10.5" fill="#94a3b8">{label}</text>'
        )

    active_pct = int(round((metrics["active_days"] / max(1, metrics["total_days"])) * 100))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="212" viewBox="0 0 1080 212" role="img" aria-label="GitHub activity telemetry">
  <defs>
    <radialGradient id="tel-glow" cx="0.15" cy="0.1" r="0.7">
      <stop offset="0" stop-color="#4ade80" stop-opacity="0.09"/>
      <stop offset="1" stop-color="#4ade80" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Left Tile: 12-Month Momentum -->
  <g transform="translate(0, 4)">
    <rect width="640" height="204" rx="18" fill="#0a100d"/>
    <rect width="640" height="204" rx="18" fill="url(#tel-glow)"/>
    <rect x="0.6" y="0.6" width="638.8" height="202.8" rx="17.4" fill="none" stroke="#1d2e25" stroke-width="1.2"/>

    <rect x="28" y="28" width="14" height="2" rx="1" fill="#4ade80"/>
    <text x="50" y="33" font-family="{MONO}" font-size="11.5" font-weight="600" letter-spacing="2" fill="#4ade80">07 · MONTHLY MOMENTUM</text>
    <text x="612" y="33" text-anchor="end" font-family="{MONO}" font-size="11" fill="#64748b">ACTIVE DAYS / MONTH</text>

    <line x1="28" y1="166" x2="612" y2="166" stroke="#18261e" stroke-width="1"/>
    {"".join(bar_elems)}
  </g>

  <!-- Right Tile: Cadence Metrics -->
  <g transform="translate(654, 4)">
    <rect width="426" height="204" rx="18" fill="#0a100d"/>
    <rect x="0.6" y="0.6" width="424.8" height="202.8" rx="17.4" fill="none" stroke="#1d2e25" stroke-width="1.2"/>

    <rect x="26" y="28" width="14" height="2" rx="1" fill="#4ade80"/>
    <text x="48" y="33" font-family="{MONO}" font-size="11.5" font-weight="600" letter-spacing="2" fill="#4ade80">08 · CADENCE TELEMETRY</text>

    <!-- 2x2 Sub-Cards -->
    <rect x="26" y="52" width="176" height="62" rx="11" fill="#0e1713" stroke="#1e3026"/>
    <text x="40" y="75" font-family="{MONO}" font-size="10.5" fill="#64748b">ACTIVE DAYS (12M)</text>
    <text x="40" y="101" font-family="{MONO}" font-size="22" font-weight="700" fill="#f8fafc">{metrics["active_days"]}<tspan font-size="12" fill="#4ade80"> ({active_pct}%)</tspan></text>

    <rect x="216" y="52" width="176" height="62" rx="11" fill="#0e1713" stroke="#1e3026"/>
    <text x="230" y="75" font-family="{MONO}" font-size="10.5" fill="#64748b">LONGEST STREAK</text>
    <text x="230" y="101" font-family="{MONO}" font-size="22" font-weight="700" fill="#4ade80">{metrics["longest_streak"]} <tspan font-size="12" fill="#94a3b8">days</tspan></text>

    <rect x="26" y="124" width="176" height="62" rx="11" fill="#0e1713" stroke="#1e3026"/>
    <text x="40" y="147" font-family="{MONO}" font-size="10.5" fill="#64748b">PEAK MONTH</text>
    <text x="40" y="172" font-family="{MONO}" font-size="17" font-weight="700" fill="#e2e8f0">{metrics["peak_month_label"]}</text>

    <rect x="216" y="124" width="176" height="62" rx="11" fill="#0e1713" stroke="#1e3026"/>
    <text x="230" y="147" font-family="{MONO}" font-size="10.5" fill="#64748b">CURRENT STREAK</text>
    <text x="230" y="172" font-family="{MONO}" font-size="17" font-weight="700" fill="#86efac">{metrics["current_streak"]}d <tspan font-size="11" fill="#64748b">· {metrics["latest_date"]}</tspan></text>
  </g>
</svg>"""


def main() -> None:
    use_local = "--from-existing" in sys.argv
    try:
        if use_local:
            inner = load_existing_inner(CALENDAR_OUT)
        else:
            inner = fetch_ghchart_inner(USERNAME)
    except Exception as exc:
        print(f"Error loading contribution data: {exc}", file=sys.stderr)
        sys.exit(1)

    metrics = compute_metrics(inner)
    styled_inner = style_calendar_inner(inner)

    CALENDAR_OUT.write_text(render_calendar_svg(styled_inner, metrics) + "\n", encoding="utf-8")
    TELEMETRY_OUT.write_text(render_telemetry_svg(metrics) + "\n", encoding="utf-8")
    print(
        f"Updated {CALENDAR_OUT} and {TELEMETRY_OUT} "
        f"(active={metrics['active_days']}, longest_streak={metrics['longest_streak']})."
    )


if __name__ == "__main__":
    main()
