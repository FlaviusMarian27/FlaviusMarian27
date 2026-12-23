"""Builds dist/stats.svg and dist/langs.svg from the GitHub GraphQL API.

Runs inside the GitHub Action (needs GITHUB_TOKEN). Same Tokyo Night / router theme
as the rest of the profile, so the cards never depend on a public stats server.
Local test without network:  python3 gen_stats.py --demo
"""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape as esc

USER = os.environ.get("GH_USER", "FlaviusMarian27")
OUT = os.environ.get("OUT_DIR", "dist")
HIDE_LANGS = {"Jupyter Notebook", "QML", "SIP", "Makefile", "CMake", "Batchfile", "Dockerfile"}
EXCLUDE_REPOS = set()          # e.g. {"MP3_converter"} if one repo skews the languages
TOP_N = 8

BG, PANEL = "#0b0e17", "#11141f"
CYAN, BLUE, PINK, GREEN, YEL, RED = "#7dcfff", "#7aa2f7", "#bb9af7", "#9ece6a", "#e0af68", "#f7768e"
DIM, TXT = "#565f89", "#c0caf5"
FONT = "Consolas,'JetBrains Mono','DejaVu Sans Mono','Courier New',monospace"
PALETTE = [CYAN, BLUE, PINK, GREEN, YEL, RED, "#73daca", "#ff9e64", "#2ac3de", DIM]

Q_CONTRIB = """query($login:String!){ user(login:$login){ createdAt
  contributionsCollection{ totalCommitContributions restrictedContributionsCount
    contributionCalendar{ totalContributions } } } }"""
Q_PRS = """query($login:String!){ user(login:$login){ pullRequests{ totalCount } } }"""


def _req(url, body=None):
    hdr = {"Accept": "application/vnd.github+json", "User-Agent": "profile-stats"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        hdr["Authorization"] = f"Bearer {tok}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=hdr)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def gql(query, **vars_):
    """Returns the data part even when GitHub reports partial errors; None on failure."""
    try:
        res = _req("https://api.github.com/graphql", {"query": query, "variables": vars_})
    except Exception as e:  # noqa: BLE001
        print("graphql failed:", e, file=sys.stderr)
        return None
    if res.get("errors"):
        print("graphql errors:", res["errors"], file=sys.stderr)
    return (res.get("data") or {}).get("user")


def fetch():
    s = {"contrib": None, "commits": None, "prs": None, "repos": 0, "stars": 0, "since": "", "langs": {}}
    # repos + languages via REST (always readable for public repos)
    page = 1
    while True:
        repos = _req(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}")
        for r in repos:
            if r.get("fork"):
                continue
            s["repos"] += 1
            s["stars"] += r.get("stargazers_count", 0)
            if r["name"] in EXCLUDE_REPOS:
                continue
            try:
                for lang, size in _req(r["languages_url"]).items():
                    if lang not in HIDE_LANGS:
                        s["langs"][lang] = s["langs"].get(lang, 0) + size
            except Exception as e:  # noqa: BLE001
                print("languages failed for", r["name"], e, file=sys.stderr)
        if len(repos) < 100:
            break
        page += 1
    try:
        s["since"] = _req(f"https://api.github.com/users/{USER}")["created_at"][:4]
    except Exception as e:  # noqa: BLE001
        print("user failed:", e, file=sys.stderr)
    # contributions via GraphQL (best effort)
    u = gql(Q_CONTRIB, login=USER)
    if u and u.get("contributionsCollection"):
        cc = u["contributionsCollection"]
        s["contrib"] = cc["contributionCalendar"]["totalContributions"]
        s["commits"] = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
    u = gql(Q_PRS, login=USER)
    if u and u.get("pullRequests"):
        s["prs"] = u["pullRequests"]["totalCount"]
    else:
        try:
            s["prs"] = _req(f"https://api.github.com/search/issues?q=author:{USER}+type:pr&per_page=1")["total_count"]
        except Exception as e:  # noqa: BLE001
            print("pr search failed:", e, file=sys.stderr)
    return s


def head(w, h):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{CYAN}"/><stop offset=".5" stop-color="{BLUE}"/><stop offset="1" stop-color="{PINK}"/>
  </linearGradient>
  <style>
    text {{ font-family: {FONT}; }}
    .led {{ animation: led 1.6s ease-in-out infinite; }}
    @keyframes led {{ 50% {{ opacity: .35; }} }}
    .grow {{ animation: grow 1.4s ease-out both; transform-origin: left; transform-box: fill-box; }}
    @keyframes grow {{ from {{ transform: scaleX(0); }} }}
  </style>
</defs>
<rect width="{w}" height="{h}" rx="16" fill="{BG}"/>
<rect x="4" y="4" width="{w-8}" height="{h-8}" rx="13" fill="{PANEL}" stroke="url(#g)" stroke-width="1.6"/>
'''


def stats_svg(s):
    W, H = 490, 240
    o = [head(W, H)]
    o.append(f'<text x="24" y="40" font-size="14"><tspan fill="{PINK}" font-weight="700">R1-UPT</tspan>'
             f'<tspan fill="{DIM}">#</tspan><tspan fill="{TXT}"> show counters</tspan></text>')
    o.append(f'<line x1="24" y1="54" x2="{W-24}" y2="54" stroke="{DIM}" stroke-opacity=".35"/>')
    rows = [("contributions (1y)", s["contrib"], CYAN), ("commits (1y)", s["commits"], BLUE),
            ("pull requests", s["prs"], PINK), ("public repos", s["repos"], GREEN),
            ("stars earned", s["stars"], YEL)]
    for i, (k, v, c) in enumerate(rows):
        y = 84 + i * 28
        dots = "." * (30 - len(k))
        o.append(f'<circle cx="30" cy="{y-5}" r="4" fill="{c}" class="led" style="animation-delay:{i*.25}s"/>')
        o.append(f'<text x="44" y="{y}" font-size="14" xml:space="preserve"><tspan fill="{TXT}">{k}</tspan>'
                 f'<tspan fill="{DIM}"> {dots} </tspan><tspan fill="{c}" font-weight="700">{"—" if v is None else f"{v:,}"}</tspan></text>')
    o.append(f'<text x="{W-24}" y="{H-18}" text-anchor="end" font-size="11" fill="{DIM}">'
             f'{("on GitHub since " + s["since"] + " · ") if s["since"] else ""}auto-updated daily</text>')
    return "\n".join(o) + "\n</svg>"


def langs_svg(langs):
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:TOP_N]
    W, H = 490, 240
    o = [head(W, H)]
    o.append(f'<text x="24" y="40" font-size="14"><tspan fill="{PINK}" font-weight="700">R1-UPT</tspan>'
             f'<tspan fill="{DIM}">#</tspan><tspan fill="{TXT}"> show languages</tspan></text>')
    o.append(f'<line x1="24" y1="54" x2="{W-24}" y2="54" stroke="{DIM}" stroke-opacity=".35"/>')
    bx, bw = 24, W - 48
    o.append(f'<clipPath id="bar"><rect x="{bx}" y="70" width="{bw}" height="10" rx="5"/></clipPath>')
    o.append(f'<rect x="{bx}" y="70" width="{bw}" height="10" rx="5" fill="#1f2335"/><g clip-path="url(#bar)">')
    shown = sum(v for _, v in top) or 1
    x = bx
    for i, (n, v) in enumerate(top):
        w = bw * v / shown
        o.append(f'<rect class="grow" style="animation-delay:{i*.08:.2f}s" x="{x:.1f}" y="70" width="{w:.1f}" '
                 f'height="10" fill="{PALETTE[i % len(PALETTE)]}"/>')
        x += w
    o.append("</g>")
    for i, (n, v) in enumerate(top):
        col, row = i % 2, i // 2
        x, y = 30 + col * 225, 112 + row * 26
        o.append(f'<circle cx="{x}" cy="{y-5}" r="5" fill="{PALETTE[i % len(PALETTE)]}"/>')
        o.append(f'<text x="{x+14}" y="{y}" font-size="13.5"><tspan fill="{TXT}">{esc(n)}</tspan>'
                 f'<tspan fill="{DIM}"> {100*v/total:.1f}%</tspan></text>')
    return "\n".join(o) + "\n</svg>"


if __name__ == "__main__":
    if "--demo" in sys.argv:
        s = {"contrib": 1073, "commits": 870, "prs": 6, "repos": 24, "stars": 3, "since": "2023",
             "langs": {"Python": 40, "C": 25, "TypeScript": 12, "Vue": 8, "Java": 7, "C++": 4, "Go": 3, "HTML": 2}}
    else:
        s = fetch()
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/stats.svg", "w", encoding="utf-8").write(stats_svg(s))
    open(f"{OUT}/langs.svg", "w", encoding="utf-8").write(langs_svg(s["langs"]))
    print("stats written:", {k: v for k, v in s.items() if k != "langs"})
