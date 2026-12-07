#!/usr/bin/env python3
"""Generate 3D Obsidian & Electric Cobalt animated SVG contribution matrix
and GitHub Download & Star Tracker cards. Python stdlib only."""
import argparse
import calendar
import datetime as dt
import html
import json
import math
import os
import random
import urllib.error
import urllib.request
from pathlib import Path

QUERY = '''query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            weekday
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}'''

LEVELS = {
    'NONE': 0,
    'FIRST_QUARTILE': 1,
    'SECOND_QUARTILE': 2,
    'THIRD_QUARTILE': 3,
    'FOURTH_QUARTILE': 4,
}

THEMES = {
    'dark': {
        'bg': '#050814',
        'bg2': '#0B1533',
        'card': '#0A1229',
        'border': '#1B2D59',
        'corner': '#2979FF',
        'corner2': '#FF3355',
        'text': '#EEF5FF',
        'muted': '#84A0CC',
        'accent': '#2979FF',
        'ice': '#52C8FF',
        'core': '#F2FBFF',
        'crimson': '#FF3355',
        'under_glow1': '#1F70FF',
        'under_glow2': '#1847BA',
        'under_op': '0.42',
        'bar_track': '#111E3D',
        # [top0, top1, leftTop, leftBot, rightTop, rightBot, rimColor, rimOp]
        'cubes': [
            ('#0A1024', '#121D38', '#0F1A36', '#14358A', '#080E1E', '#0C2466', '#529BFF', '0.45'),
            ('#102666', '#1847BA', '#1847BA', '#2979FF', '#0A205C', '#144EC7', '#6CAEFF', '0.75'),
            ('#144EC7', '#1F70FF', '#1F70FF', '#52B8FF', '#0D358F', '#1F70FF', '#8FD2FF', '0.88'),
            ('#1E84E8', '#52C8FF', '#3CA4FF', '#9EE6FF', '#1257B3', '#2E96FF', '#CBEFFF', '0.95'),
            ('#8CE0FF', '#F0FAFF', '#7CE0FF', '#FFFFFF', '#207BFF', '#AEEBFF', '#FFFFFF', '1.00'),
        ],
    },
    'light': {
        'bg': '#F2F7FF',
        'bg2': '#E3EEFF',
        'card': '#FFFFFF',
        'border': '#C2D4F2',
        'corner': '#1557F0',
        'corner2': '#E62E4D',
        'text': '#0B142B',
        'muted': '#4E6288',
        'accent': '#1557F0',
        'ice': '#0099F0',
        'core': '#FFFFFF',
        'crimson': '#E62E4D',
        'under_glow1': '#2979FF',
        'under_glow2': '#428CFF',
        'under_op': '0.22',
        'bar_track': '#DCE8FA',
        'cubes': [
            ('#E2EBF8', '#CEDCEF', '#BACCE4', '#96B7E6', '#A9BFE0', '#7AA2DC', '#FFFFFF', '0.85'),
            ('#9BC4FF', '#6EA4F5', '#6EA4F5', '#428CFF', '#4B82D9', '#2066DC', '#E8F2FF', '0.90'),
            ('#428CFF', '#2066DC', '#2979FF', '#52C8FF', '#1449AE', '#1E74FF', '#FFFFFF', '0.95'),
            ('#1557F0', '#0D3CB5', '#1557F0', '#78E2FF', '#082882', '#1E74FF', '#FFFFFF', '1.00'),
            ('#78E2FF', '#FFFFFF', '#52C8FF', '#F0FAFF', '#0E44B8', '#78E2FF', '#FFFFFF', '1.00'),
        ],
    },
}


def api_headers(token):
    headers = {
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'AprionoN-Profile-Generator',
    }
    if token:
        headers['Authorization'] = f'Bearer {token}'
    return headers


def rest_get(url, token):
    req = urllib.request.Request(url, headers=api_headers(token))
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.load(resp)


def fetch_contributions(login, token):
    if not token:
        raise SystemExit('Set GITHUB_TOKEN or CONTRIBUTION_TOKEN; or run --demo.')
    now = dt.datetime.now(dt.timezone.utc)
    start = (now - dt.timedelta(days=364)).replace(hour=0, minute=0, second=0, microsecond=0)
    payload = {
        'query': QUERY,
        'variables': {'login': login, 'from': start.isoformat(), 'to': now.isoformat()},
    }
    headers = api_headers(token)
    headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps(payload).encode('utf-8'),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            result = json.load(resp)
    except urllib.error.HTTPError as e:
        raise SystemExit(f'GitHub GraphQL HTTP {e.code}. Check token and permissions.') from None
    if result.get('errors'):
        raise SystemExit('GitHub GraphQL error: ' + '; '.join(e.get('message', 'Unknown error') for e in result['errors']))
    user = result.get('data', {}).get('user')
    if not user:
        raise SystemExit('GitHub user not found or inaccessible.')
    return user['contributionsCollection']['contributionCalendar']


def fetch_tracker_stats(login, token):
    repos = rest_get(f'https://api.github.com/users/{login}/repos?per_page=100&type=owner', token)
    total_stars = 0
    total_forks = 0
    total_downloads = 0
    total_releases = 0
    repo_rows = []

    for repo in repos:
        if repo.get('private'):
            continue
        name = repo['name']
        stars = int(repo.get('stargazers_count', 0))
        forks = int(repo.get('forks_count', 0))
        total_stars += stars
        total_forks += forks
        dl = 0
        rel_count = 0
        try:
            releases = rest_get(f'https://api.github.com/repos/{login}/{name}/releases?per_page=100', token)
            rel_count = len(releases)
            dl = sum(
                int(asset.get('download_count', 0))
                for rel in releases
                for asset in rel.get('assets', [])
            )
        except urllib.error.HTTPError:
            pass
        total_downloads += dl
        total_releases += rel_count
        if stars > 0 or dl > 0 or rel_count > 0:
            repo_rows.append({
                'name': name,
                'stars': stars,
                'downloads': dl,
                'releases': rel_count,
            })

    repo_rows.sort(key=lambda r: (r['downloads'], r['stars'], r['releases']), reverse=True)
    return {
        'stars': total_stars,
        'forks': total_forks,
        'downloads': total_downloads,
        'releases': total_releases,
        'public_repos': len([r for r in repos if not r.get('private')]),
        'top_repos': repo_rows[:2],
    }


def demo_data():
    end = dt.date(2026, 12, 7)
    start = end - dt.timedelta(days=364)
    rng = random.Random(42)
    weeks = []
    total = 0
    for i in range(365):
        date = start + dt.timedelta(days=i)
        weekday = (date.weekday() + 1) % 7
        if i == 0 or weekday == 0:
            weeks.append({'contributionDays': []})
        chance = 0.10 if i < 330 else 0.63
        n = rng.randint(1, 14) if rng.random() < chance else 0
        total += n
        lvl_name = list(LEVELS)[0 if n == 0 else min(4, 1 + (n - 1) // 3)]
        weeks[-1]['contributionDays'].append({
            'date': date.isoformat(),
            'weekday': weekday,
            'contributionCount': n,
            'contributionLevel': lvl_name,
        })
    cal = {'totalContributions': total, 'weeks': weeks}
    stats = {
        'stars': 32,
        'forks': 3,
        'downloads': 763,
        'releases': 6,
        'public_repos': 4,
        'top_repos': [
            {'name': 'Bubble-Android', 'stars': 31, 'downloads': 763, 'releases': 5},
            {'name': 'ChisaTL-Firefox-Extension-Community-Edition', 'stars': 1, 'downloads': 0, 'releases': 1},
        ],
    }
    return cal, stats


def glossy_cube(cx, cy, h, vx_w, vy_w, vx_d, vy_d, lvl, theme, gap=0.88):
    hw_x, hw_y = vx_w * 0.5 * gap, vy_w * 0.5 * gap
    hd_x, hd_y = vx_d * 0.5 * gap, vy_d * 0.5 * gap
    bx, by = cx - hw_x - hd_x, cy - hw_y - hd_y
    rx, ry = cx + hw_x - hd_x, cy + hw_y - hd_y
    fx, fy = cx + hw_x + hd_x, cy + hw_y + hd_y
    lx, ly = cx - hw_x + hd_x, cy - hw_y + hd_y

    rim = THEMES[theme]['cubes'][lvl][6]
    rim_op = float(THEMES[theme]['cubes'][lvl][7])

    left_pts = f'{lx:.1f},{ly-h:.1f} {fx:.1f},{fy-h:.1f} {fx:.1f},{fy:.1f} {lx:.1f},{ly:.1f}'
    right_pts = f'{fx:.1f},{fy-h:.1f} {rx:.1f},{ry-h:.1f} {rx:.1f},{ry:.1f} {fx:.1f},{fy:.1f}'
    top_pts = f'{bx:.1f},{by-h:.1f} {rx:.1f},{ry-h:.1f} {fx:.1f},{fy-h:.1f} {lx:.1f},{ly-h:.1f}'
    bevel = f'M{lx:.1f},{ly-h:.1f} L{fx:.1f},{fy-h:.1f} L{rx:.1f},{ry-h:.1f}'
    front_edge = f'M{fx:.1f},{fy-h:.1f} L{fx:.1f},{fy:.1f}'
    bw = '1.3' if lvl >= 3 else '0.9'

    return (
        f'<polygon points="{left_pts}" fill="url(#cl-{theme}-{lvl})"/>'
        f'<polygon points="{right_pts}" fill="url(#cr-{theme}-{lvl})"/>'
        f'<polygon points="{top_pts}" fill="url(#ct-{theme}-{lvl})" stroke="{rim}" stroke-opacity="{rim_op*0.45:.2f}" stroke-width="0.6"/>'
        f'<path d="{bevel}" fill="none" stroke="{rim}" stroke-opacity="{rim_op:.2f}" stroke-width="{bw}" stroke-linejoin="round"/>'
        f'<path d="{front_edge}" fill="none" stroke="{rim}" stroke-opacity="{rim_op*0.65:.2f}" stroke-width="0.7"/>'
    )


def render_contrib(data, login, theme):
    t = THEMES[theme]
    esc = html.escape
    weeks = data['weeks']
    total = data['totalContributions']
    if not weeks or len(weeks) > 54:
        raise ValueError('Unexpected number of calendar weeks')

    wave_dur = 4.4
    vx_w, vy_w = 13.8, 1.65
    vx_d, vy_d = -11.4, 6.6
    ox, oy = 128.0, 96.0

    max_count = max(
        (day['contributionCount'] for wk in weeks for day in wk['contributionDays']),
        default=1,
    )
    max_count = max(1, max_count)

    out = []
    add = out.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="255" viewBox="0 0 900 255" role="img" aria-labelledby="c-title c-desc">')
    add(f'<title id="c-title">3D Contribution Matrix | {esc(login)}</title>')
    add(f'<desc id="c-desc">{total} contributions rendered as an animated 3D glossy obsidian and electric cobalt cube matrix.</desc>')
    add('<style>text{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}.mono{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}'
        '@keyframes w0{0%,100%{transform:translateY(0)}50%{transform:translateY(-5.5px)}}'
        '@keyframes w1{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}'
        '@keyframes w2{0%,100%{transform:translateY(0)}50%{transform:translateY(-9.2px)}}'
        '@keyframes w3{0%,100%{transform:translateY(0)}50%{transform:translateY(-10.4px)}}'
        '@keyframes w4{0%,100%{transform:translateY(0)}50%{transform:translateY(-11.6px)}}'
        '.c0{animation:w0 3.6s ease-in-out infinite}.c1{animation:w1 3.6s ease-in-out infinite}.c2{animation:w2 3.6s ease-in-out infinite}.c3{animation:w3 3.6s ease-in-out infinite}.c4{animation:w4 3.6s ease-in-out infinite}</style>')

    add('<defs>')
    add(f'<linearGradient id="bg-{theme}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="{t["bg"]}"/><stop offset="100%" stop-color="{t["bg2"]}"/></linearGradient>')
    add(f'<radialGradient id="uglow-{theme}" cx="58%" cy="56%" r="50%"><stop offset="0%" stop-color="{t["under_glow1"]}" stop-opacity="{t["under_op"]}"/><stop offset="52%" stop-color="{t["under_glow2"]}" stop-opacity="0.22"/><stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/></radialGradient>')
    add(f'<radialGradient id="uglow2-{theme}" cx="26%" cy="52%" r="38%"><stop offset="0%" stop-color="{t["under_glow2"]}" stop-opacity="0.22"/><stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/></radialGradient>')
    add(f'<filter id="glow-{theme}" x="-45%" y="-45%" width="190%" height="190%"><feGaussianBlur stdDeviation="2.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
    for idx, (t0, t1, l0, l1, r0, r1, _, _) in enumerate(t['cubes']):
        add(f'<linearGradient id="ct-{theme}-{idx}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="{t0}"/><stop offset="100%" stop-color="{t1}"/></linearGradient>')
        add(f'<linearGradient id="cl-{theme}-{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{l0}"/><stop offset="100%" stop-color="{l1}"/></linearGradient>')
        add(f'<linearGradient id="cr-{theme}-{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{r0}"/><stop offset="100%" stop-color="{r1}"/></linearGradient>')
    add('</defs>')

    # Chamfered frame + Electric Cobalt & Crimson corner brackets
    frame_pts = '18,2 882,2 898,18 898,237 882,253 18,253 2,237 2,18'
    add(f'<polygon points="{frame_pts}" fill="url(#bg-{theme})" stroke="{t["border"]}" stroke-width="1.5"/>')
    add(f'<polygon points="{frame_pts}" fill="url(#uglow-{theme})"/>')
    add(f'<polygon points="{frame_pts}" fill="url(#uglow2-{theme})"/>')
    add(f'<path d="M2,32 L2,18 L18,2 L48,2" fill="none" stroke="{t["corner"]}" stroke-width="2.5"/>')
    add(f'<path d="M852,2 L882,2 L898,18 L898,32" fill="none" stroke="{t["corner2"]}" stroke-width="2.5"/>')
    add(f'<path d="M2,223 L2,237 L18,253 L48,253" fill="none" stroke="{t["corner2"]}" stroke-width="2.5"/>')
    add(f'<path d="M852,253 L882,253 L898,237 L898,223" fill="none" stroke="{t["corner"]}" stroke-width="2.5"/>')

    # Under-bed cobalt glow
    n_weeks = len(weeks)
    p0x, p0y = ox - 12, oy - 6
    p1x, p1y = ox + (n_weeks - 1) * vx_w + 14, oy + (n_weeks - 1) * vy_w - 4
    p2x, p2y = ox + (n_weeks - 1) * vx_w + 6 * vx_d + 12, oy + (n_weeks - 1) * vy_w + 6 * vy_d + 12
    p3x, p3y = ox + 6 * vx_d - 14, oy + 6 * vy_d + 10
    bed_op = '0.16' if theme == 'dark' else '0.10'
    add(f'<polygon points="{p0x:.1f},{p0y:.1f} {p1x:.1f},{p1y:.1f} {p2x:.1f},{p2y:.1f} {p3x:.1f},{p3y:.1f}" fill="{t["accent"]}" opacity="{bed_op}" filter="url(#glow-{theme})"/>')

    # Month labels
    prev_m = None
    last_label = -10
    for w, week in enumerate(weeks):
        days = week['contributionDays']
        if not days:
            continue
        m = dt.date.fromisoformat(days[0]['date']).month
        if m != prev_m and w - last_label >= 4:
            add(f'<text x="{ox + w * vx_w - 4:.1f}" y="{oy + w * vy_w - 24:.1f}" font-size="11" class="mono" fill="{t["muted"]}">{calendar.month_abbr[m].upper()}</text>')
            last_label = w
        prev_m = m

    # 3D Glossy Cube Matrix (back-to-front painter's order)
    base_heights = [14.0, 19.0, 24.0, 30.0, 36.0]
    wave_dur = 3.6
    for w, week in enumerate(weeks):
        for day in week['contributionDays']:
            d = day['weekday']
            lvl = LEVELS.get(day.get('contributionLevel', 'NONE'), 0)
            count = day['contributionCount']
            cx = ox + w * vx_w + d * vx_d
            cy = oy + w * vy_w + d * vy_d

            phase = -((w * 0.14 + d * 0.28) % wave_dur)
            if lvl == 0:
                h = 14.0 + math.sin(w * 0.45 + d * 0.9) * 2.0
            else:
                h = base_heights[lvl] + min(5.0, (count / max_count) * 5.0)

            title_xml = f'<title>{esc(day["date"])}: {count} contributions</title>' if count > 0 else ''
            add(f'<g class="c{lvl}" style="animation-delay:{phase:.2f}s">{title_xml}')
            add(glossy_cube(cx, cy, h, vx_w, vy_w, vx_d, vy_d, lvl, theme))
            add('</g>')

    # Footer: total contributions + 3D cube legend
    add(f'<text x="24" y="236" font-size="12" font-weight="600" class="mono" fill="{t["text"]}">{total:,} <tspan font-weight="400" fill="{t["muted"]}">contributions</tspan></text>')
    add(f'<text x="716" y="236" font-size="10.5" class="mono" fill="{t["muted"]}">Less</text>')
    for i in range(5):
        add(glossy_cube(756 + i * 20, 233, 6.0 + i * 2.2, 10.5, 1.3, -8.0, 4.5, i, theme, gap=0.9))
    add(f'<text x="854" y="236" font-size="10.5" class="mono" fill="{t["muted"]}">More</text>')
    add('</svg>')
    return '\n'.join(out)


def short_name(name, limit=28):
    return name if len(name) <= limit else name[:limit - 1] + '…'


def render_tracker(stats, login, theme):
    t = THEMES[theme]
    esc = html.escape
    top = stats['top_repos']
    max_dl = max(1, *(r['downloads'] for r in top)) if top else 1
    max_stars = max(1, stats['stars'])

    out = []
    add = out.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="142" viewBox="0 0 900 142" role="img" aria-labelledby="t-title t-desc">')
    add(f'<title id="t-title">GitHub Download &amp; Star Tracker | {esc(login)}</title>')
    add(f'<desc id="t-desc">{stats["downloads"]} total release downloads and {stats["stars"]} GitHub stars across {stats["public_repos"]} public repositories.</desc>')
    add('<style>text{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}.mono{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}'
        '@keyframes pulse{0%,100%{opacity:.45}50%{opacity:1}}.p{animation:pulse 2.4s ease-in-out infinite}.b{animation:pulse 3.2s ease-in-out infinite}</style>')
    add('<defs>')
    add(f'<linearGradient id="tbg-{theme}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="{t["bg"]}"/><stop offset="100%" stop-color="{t["bg2"]}"/></linearGradient>')
    add(f'<linearGradient id="tbar-{theme}" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="{t["accent"]}"/><stop offset="70%" stop-color="{t["ice"]}"/><stop offset="100%" stop-color="{t["core"]}"/></linearGradient>')
    glow_op = '0.28' if theme == 'dark' else '0.14'
    add(f'<radialGradient id="tglow-{theme}" cx="20%" cy="50%" r="45%"><stop offset="0%" stop-color="{t["under_glow1"]}" stop-opacity="{glow_op}"/><stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/></radialGradient>')
    add('</defs>')

    frame_pts = '16,2 884,2 898,16 898,126 884,140 16,140 2,126 2,16'
    add(f'<polygon points="{frame_pts}" fill="url(#tbg-{theme})" stroke="{t["border"]}" stroke-width="1.5"/>')
    add(f'<polygon points="{frame_pts}" fill="url(#tglow-{theme})"/>')
    add(f'<path d="M2,28 L2,16 L16,2 L44,2" fill="none" stroke="{t["corner"]}" stroke-width="2.5"/>')
    add(f'<path d="M856,2 L884,2 L898,16 L898,28" fill="none" stroke="{t["corner2"]}" stroke-width="2.5"/>')
    add(f'<path d="M2,114 L2,126 L16,140 L44,140" fill="none" stroke="{t["corner2"]}" stroke-width="2.5"/>')
    add(f'<path d="M856,140 L884,140 L898,126 L898,114" fill="none" stroke="{t["corner"]}" stroke-width="2.5"/>')

    # KPI 1: Total Release Downloads
    add(f'<rect x="24" y="22" width="198" height="98" rx="10" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>')
    add(f'<circle cx="46" cy="44" r="4.5" fill="{t["ice"]}" class="p"/>')
    add(f'<text x="58" y="48" font-size="11" font-weight="600" class="mono" fill="{t["muted"]}">TOTAL DOWNLOADS</text>')
    add(f'<text x="42" y="88" font-size="32" font-weight="800" class="mono" fill="{t["text"]}">{stats["downloads"]:,}</text>')
    add(f'<text x="42" y="108" font-size="11" class="mono" fill="{t["ice"]}">{stats["releases"]} GitHub Releases</text>')

    # KPI 2: Total GitHub Stars
    add(f'<rect x="238" y="22" width="184" height="98" rx="10" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>')
    add(f'<path d="M260,38 L262.2,42.5 L267.2,43.2 L263.6,46.7 L264.4,51.6 L260,49.3 L255.6,51.6 L256.4,46.7 L252.8,43.2 L257.8,42.5 Z" fill="{t["accent"]}"/>')
    add(f'<text x="275" y="48" font-size="11" font-weight="600" class="mono" fill="{t["muted"]}">GITHUB STARS</text>')
    add(f'<text x="256" y="88" font-size="32" font-weight="800" class="mono" fill="{t["text"]}">{stats["stars"]:,}</text>')
    add(f'<text x="256" y="108" font-size="11" class="mono" fill="{t["muted"]}">{stats["forks"]} Forks · {stats["public_repos"]} Public Repos</text>')

    # Divider
    add(f'<line x1="442" y1="26" x2="442" y2="116" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="3 3"/>')

    # Right Breakdown Bars
    add(f'<text x="462" y="40" font-size="11" font-weight="600" class="mono" fill="{t["muted"]}">TOP REPOSITORY TRACKER</text>')
    row_ys = [(64, 72), (104, 112)]
    for idx, repo in enumerate(top[:2]):
        ty, by = row_ys[idx]
        name = esc(short_name(repo['name']))
        if repo['downloads'] > 0:
            meta = f'↓ {repo["downloads"]:,}  ·  ★ {repo["stars"]:,}'
            bar_w = max(24, int(round((repo['downloads'] / max_dl) * 410)))
            meta_color = t['ice']
        else:
            rel_txt = f'{repo["releases"]} release' if repo['releases'] == 1 else f'{repo["releases"]} releases'
            meta = f'{rel_txt}  ·  ★ {repo["stars"]:,}'
            bar_w = max(22, int(round((repo['stars'] / max_stars) * 410)))
            meta_color = t['muted']

        add(f'<text x="462" y="{ty}" font-size="12.5" font-weight="700" fill="{t["text"]}">{name}</text>')
        add(f'<text x="872" y="{ty}" text-anchor="end" font-size="11.5" class="mono" fill="{meta_color}">{meta}</text>')
        add(f'<rect x="462" y="{by}" width="410" height="8" rx="4" fill="{t["bar_track"]}"/>')
        if idx == 0:
            add(f'<rect x="462" y="{by}" width="{bar_w}" height="8" rx="4" fill="url(#tbar-{theme})" class="b"/>')
        else:
            add(f'<rect x="462" y="{by}" width="{bar_w}" height="8" rx="4" fill="{t["accent"]}"/>')

    add('</svg>')
    return '\n'.join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--user', required=True)
    parser.add_argument('--out', default='assets')
    parser.add_argument('--demo', action='store_true')
    args = parser.parse_args()

    if args.demo:
        cal, stats = demo_data()
    else:
        token = os.environ.get('CONTRIBUTION_TOKEN') or os.environ.get('GITHUB_TOKEN')
        cal = fetch_contributions(args.user, token)
        stats = fetch_tracker_stats(args.user, token)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        contrib_path = out_dir / f'contrib-{theme}.svg'
        contrib_path.write_text(render_contrib(cal, args.user, theme), encoding='utf-8')
        print(contrib_path)

        tracker_path = out_dir / f'tracker-{theme}.svg'
        tracker_path.write_text(render_tracker(stats, args.user, theme), encoding='utf-8')
        print(tracker_path)


if __name__ == '__main__':
    main()
