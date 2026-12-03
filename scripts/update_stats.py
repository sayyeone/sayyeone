"""Auto-update spent-my-time.svg and github-stats.svg with live GitHub data."""

import json
import os
import re
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

USERNAME = os.environ.get("GITHUB_USER", "sayyeone")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG_DIR = os.path.join(ROOT, "header.svg")


def fetch(url: str) -> str:
    headers = {"User-Agent": "sayyeone-profile-updater"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_contributions(year: int | None = None) -> str:
    url = f"https://github.com/users/{USERNAME}/contributions"
    if year is not None:
        url += f"?from={year}-01-01&to={year}-12-31"
    return fetch(url)


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_spent_my_time(daily: list[dict]) -> str:
    days = list(daily[-175:])
    while days and (datetime.strptime(days[0]["date"], "%Y-%m-%d").weekday() + 1) % 7 != 0:
        days.pop(0)
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)][-24:]

    level_colors = {
        0: ("#1B0E26", "1"),
        1: ("#6D2158", "0.85"),
        2: ("#A82A7B", "0.9"),
        3: ("#E0409D", "0.95"),
        4: ("#FF7AC6", "1"),
    }

    month_labels, cell_lines = [], []
    last_month = None
    for w_idx, week in enumerate(weeks):
        x = 698 + w_idx * 34
        delay = round(w_idx * 0.45, 2)
        if week:
            dt = datetime.strptime(week[0]["date"], "%Y-%m-%d")
            m_abbr = dt.strftime("%b")
            if m_abbr != last_month and (w_idx == 0 or dt.day <= 14):
                month_labels.append(f'<text class="sans" x="{x}" y="264" font-size="19" fill="#C999CE">{m_abbr}</text>')
                last_month = m_abbr
        for d_idx, day in enumerate(week):
            y = 282 + d_idx * 34
            lvl = day["level"]
            fill, op = level_colors.get(lvl, ("#1B0E26", "1"))
            if lvl == 0:
                cell_lines.append(f'  <rect x="{x}" y="{y}" width="27" height="27" rx="6" fill="{fill}" stroke="#331747" stroke-width="0.8"/>')
            else:
                cell_lines.append(f'  <rect class="cell" x="{x}" y="{y}" width="27" height="27" rx="6" fill="{fill}" fill-opacity="{op}" style="animation-delay:{delay:.2f}s"/>')

    target = os.path.join(SVG_DIR, "spent-my-time.svg")
    with open(target, "r", encoding="utf-8") as f:
        existing = f.read()

    # Update month labels + cells cleanly between Mon/Wed/Fri and scanline
    pattern = re.compile(
        r'(<rect x="1458" y="207"[^>]+/>\s*\n)(.*?)(\s*<text class="sans" x="620" y="336")',
        re.DOTALL,
    )
    existing = pattern.sub(rf'\1\n{chr(10).join(month_labels)}\n\3', existing, count=1)

    cell_pattern = re.compile(
        r'(<text class="sans" x="620" y="472"[^>]+>Fri</text>\s*<g>\s*)(.*?)(\s*</g>\s*<g clip-path="url\(#heat\)">)',
        re.DOTALL,
    )
    existing = cell_pattern.sub(rf'\1{chr(10).join(cell_lines)}\n    \3', existing, count=1)
    with open(target, "w", encoding="utf-8") as f:
        f.write(existing)
    return target


def digit_col(x: float, target_digit: int, y_base: float = 218.0, font_size: int = 72, step: float = 100.8):
    offset = (10 + target_digit) * step
    texts = [
        f'<text x="{x}" y="{y_base + i * step:.1f}" text-anchor="middle" font-size="{font_size}" font-weight="800" fill="url(#numfill)">{i % 10}</text>'
        for i in range(20)
    ]
    return offset, "\n".join(texts)


def render_github_stats(
    user: dict,
    total_contrib: int,
    last_year: str,
    longest_streak: int,
    longest_range: tuple[str, str],
    non_fork_count: int,
    hours: list[int],
    langs: list[tuple[str, int, str]],
    commits: list[dict],
) -> str:
    public_repos = user["public_repos"]
    followers = user["followers"]

    off1, col1 = digit_col(90.5, (total_contrib // 100) % 10)
    off2, col2 = digit_col(135.5, (total_contrib // 10) % 10)
    off3, col3 = digit_col(180.5, total_contrib % 10)
    off_s, col_s = digit_col(472.0, longest_streak % 10, y_base=207.0, font_size=46, step=64.4)
    off_r1, col_r1 = digit_col(910.5, (public_repos // 10) % 10)
    off_r2, col_r2 = digit_col(955.5, public_repos % 10)

    max_h = max(hours) or 1
    bars_svg, bar_kfs = [], []
    for h_idx, val in enumerate(hours):
        bx = 112.4 + h_idx * 42.83
        bh = max(4.0, round((val / max_h) * 92.0, 1)) if val > 0 else 3.0
        by = round(472.0 - bh, 1)
        fill = "url(#barPeak)" if 19 <= h_idx <= 23 else "url(#bar)"
        kname = f"kb{h_idx}"
        t0, t1 = round(10.0 + h_idx * 0.35, 2), round(15.0 + h_idx * 0.35, 2)
        bar_kfs.append(f"@keyframes {kname}{{0%,{t0}%{{transform:scaleY(0)}} {t1}%,100%{{transform:scaleY(1)}}}}")
        bars_svg.append(f'<rect class="b" x="{bx:.1f}" y="{by}" width="26" height="{bh}" rx="5" fill="{fill}" style="animation:{kname} 14s infinite"/>')

    circ, gap, offset = 427.26, 3.0, -1.5
    donut_arcs, donut_kfs, legend_rows = [], [], []
    for idx, (lname, pct, col) in enumerate(langs):
        seg_len = max(1.0, round((pct / 100.0) * circ - gap, 2))
        kname = f"kd{idx}"
        t_start, t_end = round(16.0 + idx * 2.5, 2), round(19.0 + idx * 2.5, 2)
        donut_kfs.append(f"@keyframes {kname}{{0%,{t_start}%{{stroke-dasharray:0 {circ}}} {t_end}%,100%{{stroke-dasharray:{seg_len} {circ}}}}}")
        donut_arcs.append(
            f'<circle cx="450" cy="676" r="68" fill="none" stroke="{col}" stroke-width="26" '
            f'stroke-dasharray="{seg_len} {circ}" stroke-dashoffset="{offset:.2f}" '
            f'transform="rotate(-90 450 676)" style="animation:{kname} 14s infinite"/>'
        )
        offset -= (seg_len + gap)
        ly = 618 + idx * 31
        legend_rows.append(
            f'<circle cx="74" cy="{ly - 5}" r="5.5" fill="{col}"/>'
            f'<text x="92" y="{ly}" font-size="14.5" fill="#F8E7F2">{esc(lname)}</text>'
            f'<text x="320" y="{ly}" text-anchor="end" font-size="14.5" font-weight="700" fill="#D8A7CC">{pct}%</text>'
        )

    commit_rows = []
    for i, c in enumerate(commits[:4]):
        cy = 612 + i * 44
        commit_rows.append(f'''  <g transform="translate(636, {cy})">
    <rect width="498" height="36" rx="9" fill="#FF7AC6" fill-opacity="0.06" stroke="#FF7AC6" stroke-opacity="0.22"/>
    <rect x="8" y="7" width="66" height="22" rx="6" fill="#FF7AC6" fill-opacity="0.18"/>
    <text class="mono" x="41" y="22" text-anchor="middle" font-size="11.5" font-weight="700" fill="#FF9ED0">{c["sha"]}</text>
    <text class="mono" x="84" y="16" font-size="11.5" font-weight="700" fill="#C084FC">{esc(c["repo"])}</text>
    <text class="sans" x="488" y="16" text-anchor="end" font-size="11" fill="#A67BA8">{c["date"]} WIB</text>
    <text class="sans" x="84" y="31" font-size="12" fill="#F8E7F2">{c["msg"]}</text>
  </g>''')

    s_range = f"{longest_range[0]} to {longest_range[1]}" if longest_range[0] else "Active"
    top_lang_name, top_lang_pct, _ = langs[0] if langs else ("JavaScript", 0, "#FF7AC6")

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 830" width="1200" height="830" role="img" aria-labelledby="t d">
  <title id="t">GitHub Stats &amp; Real Commits — Adisty Fatika (@{USERNAME})</title>
  <desc id="d">Real GitHub statistics for @{USERNAME}: {total_contrib} total contributions, {longest_streak}-day longest streak, {public_repos} public repositories, hourly commit activity (UTC+7), top languages, and recent commits.</desc>
  <style>
    text {{ font-family: 'Segoe UI', Inter, system-ui, -apple-system, Arial, sans-serif; font-variant-numeric: tabular-nums; }}
    .mono {{ font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace; }}
    .b {{ transform-box: fill-box; transform-origin: 50% 100%; }}
    #content {{ animation: master 14s infinite; }}
    @keyframes master {{ 0% {{ opacity: 0; }} 3% {{ opacity: 1; }} 94% {{ opacity: 1; }} 98% {{ opacity: 0; }} 100% {{ opacity: 0; }} }}
    @keyframes k1 {{ 0%,3.5% {{ transform: translateY(0px); animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 16%,100% {{ transform: translateY(-{off1:.1f}px); }} }}
    @keyframes k2 {{ 0%,4.5% {{ transform: translateY(0px); animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 17%,100% {{ transform: translateY(-{off2:.1f}px); }} }}
    @keyframes k3 {{ 0%,5.5% {{ transform: translateY(0px); animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 18%,100% {{ transform: translateY(-{off3:.1f}px); }} }}
    @keyframes k4 {{ 0%,4.6% {{ stroke-dashoffset: 389.56; animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 17%,100% {{ stroke-dashoffset: 0; }} }}
    @keyframes k5 {{ 0%,17% {{ opacity: 0; }} 20%,100% {{ opacity: 1; }} }}
    @keyframes k6 {{ 0%,4.6% {{ transform: translateY(0px); animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 17%,100% {{ transform: translateY(-{off_s:.1f}px); }} }}
    @keyframes k8 {{ 0%,5.7% {{ transform: translateY(0px); animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 18%,100% {{ transform: translateY(-{off_r1:.1f}px); }} }}
    @keyframes k9 {{ 0%,6.6% {{ transform: translateY(0px); animation-timing-function: cubic-bezier(.2,.8,.2,1); }} 19%,100% {{ transform: translateY(-{off_r2:.1f}px); }} }}
    @keyframes k10 {{ 0%,18% {{ opacity: 0; }} 22%,100% {{ opacity: 1; }} }}
    {chr(10).join(bar_kfs)}
    {" ".join(donut_kfs)}
    @keyframes k40 {{ 0%,27% {{ opacity: 0; }} 31%,100% {{ opacity: 1; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .dot {{ display: none; }} }}
  </style>

  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#09040F"/><stop offset="0.55" stop-color="#170820"/><stop offset="1" stop-color="#0B0414"/>
    </linearGradient>
    <radialGradient id="glowA" cx="0.12" cy="0.06" r="0.55"><stop offset="0" stop-color="#FF7AC6" stop-opacity="0.22"/><stop offset="1" stop-color="#FF7AC6" stop-opacity="0"/></radialGradient>
    <radialGradient id="glowB" cx="0.92" cy="0.96" r="0.5"><stop offset="0" stop-color="#C084FC" stop-opacity="0.2"/><stop offset="1" stop-color="#C084FC" stop-opacity="0"/></radialGradient>
    <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#FF9ED0" fill-opacity="0.075"/></pattern>
    <linearGradient id="numfill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#FFD1E8"/></linearGradient>
    <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF9ED0"/><stop offset="0.55" stop-color="#F43F98"/><stop offset="1" stop-color="#C084FC"/></linearGradient>
    <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#C084FC"/><stop offset="1" stop-color="#6B21A8" stop-opacity="0.75"/></linearGradient>
    <linearGradient id="barPeak" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FF9ED0"/><stop offset="1" stop-color="#E11D84"/></linearGradient>
    <linearGradient id="tileEdge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF7AC6" stop-opacity="0.65"/><stop offset="0.5" stop-color="#F472B6" stop-opacity="0.4"/><stop offset="1" stop-color="#C084FC" stop-opacity="0.65"/></linearGradient>
    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <clipPath id="frame"><rect width="1200" height="830" rx="28"/></clipPath>
  </defs>

  <g clip-path="url(#frame)">
    <rect width="1200" height="830" fill="url(#bg)"/>
    <rect width="1200" height="830" fill="url(#dots)"/>
    <rect width="1200" height="830" fill="url(#glowA)"/>
    <rect width="1200" height="830" fill="url(#glowB)"/>
  </g>
  <rect x="0.5" y="0.5" width="1199" height="829" rx="28" fill="none" stroke="#FF7AC6" stroke-opacity="0.26"/>

  <g id="content">
    <text x="40" y="52" font-size="27" font-weight="800" fill="#FFF0F8" letter-spacing="-0.3">GitHub Stats &amp; Real Commits</text>
    <text x="40" y="76" font-size="14" fill="#D8A7CC">Adisty Fatika Ardani (@{USERNAME})  •  Telkom University  •  Indonesia</text>
    <g transform="translate(970, 38)">
      <rect width="190" height="32" rx="16" fill="#FF7AC6" fill-opacity="0.12" stroke="#FF7AC6" stroke-opacity="0.4"/>
      <circle cx="18" cy="16" r="4.5" fill="#4ADE80"><animate attributeName="opacity" values="1;0.3;1" dur="2s" repeatCount="indefinite"/></circle>
      <text class="mono" x="32" y="21" font-size="12" font-weight="700" fill="#FFD6EB">REAL GITHUB DATA</text>
    </g>

    <rect x="40" y="96" width="300" height="190" rx="20" fill="#FFFFFF" fill-opacity="0.04" stroke="#FF7AC6" stroke-opacity="0.2" stroke-width="1"/>
    <text x="68" y="138" font-size="15" font-weight="600" fill="#D8A7CC">Total contributions</text>
    <clipPath id="c_total"><rect x="64" y="156" width="144" height="81"/></clipPath>
    <g clip-path="url(#c_total)">
      <g style="animation:k1 14s infinite;transform:translateY(-{off1:.1f}px)">{col1}</g>
      <g style="animation:k2 14s infinite;transform:translateY(-{off2:.1f}px)">{col2}</g>
      <g style="animation:k3 14s infinite;transform:translateY(-{off3:.1f}px)">{col3}</g>
    </g>
    <text x="68" y="260" font-size="13" font-weight="600" fill="#FF9ED0">Oct 2024 to present ({last_year} last year)</text>

    <rect x="360" y="96" width="480" height="190" rx="20" fill="#FFFFFF" fill-opacity="0.04" stroke="url(#tileEdge)" stroke-width="1.4"/>
    <circle cx="472" cy="191" r="62" fill="none" stroke="#FFFFFF" stroke-opacity="0.1" stroke-width="10"/>
    <circle cx="472" cy="191" r="62" fill="none" stroke="url(#ring)" stroke-width="10" stroke-linecap="round" stroke-dasharray="389.56" stroke-dashoffset="0" transform="rotate(-90 472 191)" filter="url(#glow)" style="animation:k4 14s infinite"/>
    <circle class="dot" r="3.5" fill="#FFFFFF" style="animation:k5 14s infinite;opacity:1"><animateMotion dur="6s" repeatCount="indefinite" path="M 472,129 A 62,62 0 1,1 471.99,129"/></circle>
    <clipPath id="c_streak"><rect x="444" y="167" width="56" height="51"/></clipPath>
    <g clip-path="url(#c_streak)"><g style="animation:k6 14s infinite;transform:translateY(-{off_s:.1f}px)">{col_s}</g></g>
    <text x="472" y="229" text-anchor="middle" font-size="12" font-weight="600" fill="#D8A7CC">days</text>
    <text x="574" y="172" font-size="19" font-weight="700" fill="#FFF0F8">Longest streak</text>
    <text x="574" y="198" font-size="14" fill="#FF9ED0" font-weight="600">{s_range}</text>
    <text x="574" y="226" font-size="13" fill="#D8A7CC">{followers} followers on GitHub</text>

    <rect x="860" y="96" width="300" height="190" rx="20" fill="#FFFFFF" fill-opacity="0.04" stroke="#C084FC" stroke-opacity="0.22" stroke-width="1"/>
    <text x="888" y="138" font-size="15" font-weight="600" fill="#D8A7CC">Public repositories</text>
    <clipPath id="c_repos"><rect x="884" y="156" width="98" height="81"/></clipPath>
    <g clip-path="url(#c_repos)">
      <g style="animation:k8 14s infinite;transform:translateY(-{off_r1:.1f}px)">{col_r1}</g>
      <g style="animation:k9 14s infinite;transform:translateY(-{off_r2:.1f}px)">{col_r2}</g>
    </g>
    <text x="988" y="218" font-size="20" font-weight="600" fill="#D8A7CC">repos</text>
    <text x="888" y="260" font-size="13" font-weight="600" fill="#C084FC">{non_fork_count} original projects</text>

    <rect x="40" y="306" width="1120" height="200" rx="20" fill="#FFFFFF" fill-opacity="0.04" stroke="#FF7AC6" stroke-opacity="0.18" stroke-width="1"/>
    <text x="68" y="344" font-size="17" font-weight="700" fill="#FFF0F8">Commits by hour</text>
    <text x="1132" y="344" text-anchor="end" font-size="13" fill="#D8A7CC">UTC+7 (WIB)</text>
    <line x1="100" y1="472" x2="1132" y2="472" stroke="#FFFFFF" stroke-opacity="0.16"/>
    <text x="90" y="476" text-anchor="end" font-size="11" fill="#D8A7CC">0</text>
    <line x1="100" y1="446" x2="1132" y2="446" stroke="#FFFFFF" stroke-opacity="0.06"/>
    <text x="90" y="450" text-anchor="end" font-size="11" fill="#D8A7CC">5</text>
    <line x1="100" y1="420" x2="1132" y2="420" stroke="#FFFFFF" stroke-opacity="0.06"/>
    <text x="90" y="424" text-anchor="end" font-size="11" fill="#D8A7CC">10</text>
    <line x1="100" y1="394" x2="1132" y2="394" stroke="#FFFFFF" stroke-opacity="0.06"/>
    <text x="90" y="398" text-anchor="end" font-size="11" fill="#D8A7CC">15</text>
    <g style="animation:k10 14s infinite"><rect x="916" y="356" width="212" height="120" rx="10" fill="#FF7AC6" fill-opacity="0.1"/><text x="1022" y="372" text-anchor="middle" font-size="12" font-weight="600" fill="#FF9ED0">Peak hours (19:00–23:00)</text></g>
    {chr(10).join(bars_svg)}
    <text x="125.4" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">00</text>
    <text x="253.9" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">03</text>
    <text x="382.4" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">06</text>
    <text x="510.9" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">09</text>
    <text x="639.4" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">12</text>
    <text x="767.9" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">15</text>
    <text x="896.4" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">18</text>
    <text x="1024.9" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">21</text>
    <text x="1110.6" y="492" text-anchor="middle" font-size="11" fill="#D8A7CC">23</text>

    <rect x="40" y="526" width="550" height="276" rx="20" fill="#FFFFFF" fill-opacity="0.04" stroke="#FF7AC6" stroke-opacity="0.18" stroke-width="1"/>
    <text x="68" y="566" font-size="17" font-weight="700" fill="#FFF0F8">Top languages by repository</text>
    {"".join(legend_rows)}
    <circle cx="450" cy="676" r="68" fill="none" stroke="#FFFFFF" stroke-opacity="0.06" stroke-width="26"/>
    {"".join(donut_arcs)}
    <g style="animation:k40 14s infinite"><text x="450" y="680" text-anchor="middle" font-size="24" font-weight="800" fill="url(#numfill)">{top_lang_pct}%</text><text x="450" y="698" text-anchor="middle" font-size="12" fill="#D8A7CC">{esc(top_lang_name)}</text></g>

    <rect x="610" y="526" width="550" height="276" rx="20" fill="#FFFFFF" fill-opacity="0.04" stroke="#C084FC" stroke-opacity="0.22" stroke-width="1"/>
    <text x="636" y="566" font-size="17" font-weight="700" fill="#FFF0F8">Latest real commits</text>
    <text class="mono" x="1134" y="566" text-anchor="end" font-size="12" fill="#FF9ED0">github.com/{USERNAME}</text>
    {chr(10).join(commit_rows)}
  </g>
</svg>
'''
    target = os.path.join(SVG_DIR, "github-stats.svg")
    with open(target, "w", encoding="utf-8") as f:
        f.write(svg)
    return target


def main():
    user = json.loads(fetch(f"https://api.github.com/users/{USERNAME}"))
    repos = json.loads(fetch(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed"))
    non_fork = [r for r in repos if isinstance(r, dict) and not r.get("fork")]

    contrib_html = fetch_contributions()
    m_year = re.search(r"([\d,]+)\s+contributions\s+in\s+the\s+last\s+year", contrib_html)
    last_year = m_year.group(1) if m_year else "0"

    cells = re.findall(
        r'id="(contribution-day-component-\d+-\d+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
        contrib_html,
    )
    if not cells:
        raw = re.findall(
            r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-\d+-\d+)"[^>]*data-level="(\d)"',
            contrib_html,
        )
        cells = [(cid, dt, lvl) for dt, cid, lvl in raw]

    daily = sorted([{"date": dt, "level": int(lvl)} for _, dt, lvl in cells], key=lambda x: x["date"])

    created_year = int(user["created_at"][:4])
    current_year = datetime.now(timezone.utc).year
    total_contrib = 0
    for y in range(created_year, current_year + 1):
        try:
            h = fetch_contributions(y)
            my = re.search(r"([\d,]+)\s+contributions?", h)
            if my:
                total_contrib += int(my.group(1).replace(",", ""))
        except Exception:
            pass

    longest_streak, longest_range = 0, ("", "")
    cur, cur_start = 0, ""
    for d in daily:
        if d["level"] > 0:
            if cur == 0:
                cur_start = d["date"]
            cur += 1
            if cur >= longest_streak:
                longest_streak = cur
                longest_range = (cur_start, d["date"])
        else:
            cur = 0

    hours = [0] * 24
    commits = []
    for r in non_fork[:10]:
        try:
            cs = json.loads(fetch(f"https://api.github.com/repos/{USERNAME}/{r['name']}/commits?per_page=10"))
            for c in cs:
                dt = datetime.strptime(c["commit"]["author"]["date"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=7)
                hours[dt.hour] += 1
                msg = c["commit"]["message"].splitlines()[0]
                if len(msg) > 52:
                    msg = msg[:49] + "..."
                commits.append({
                    "sha": c["sha"][:7],
                    "repo": r["name"],
                    "msg": esc(msg),
                    "date": dt.strftime("%Y-%m-%d %H:%M"),
                })
        except Exception:
            pass
    commits.sort(key=lambda x: x["date"], reverse=True)

    lang_counts = Counter(r["language"] for r in non_fork if r.get("language"))
    total_lang_repos = sum(lang_counts.values()) or 1
    top4 = lang_counts.most_common(4)
    other_cnt = total_lang_repos - sum(c for _, c in top4)
    palette = ["#FF7AC6", "#FB923C", "#C084FC", "#F43F5E", "#38BDF8"]
    langs = []
    used_pct = 0
    for idx, (name, cnt) in enumerate(top4):
        pct = round(cnt * 100 / total_lang_repos)
        used_pct += pct
        langs.append((name, pct, palette[idx]))
    if other_cnt > 0:
        langs.append(("PHP / TS / Py / C++", max(1, 100 - used_pct), palette[4]))

    render_spent_my_time(daily)
    render_github_stats(user, total_contrib, last_year, longest_streak, longest_range, len(non_fork), hours, langs, commits)
    print(f"Updated SVGs for @{USERNAME}: total={total_contrib}, streak={longest_streak}, repos={user['public_repos']}")


if __name__ == "__main__":
    main()
