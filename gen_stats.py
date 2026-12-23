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

Q_USER = """query($login:String!){ user(login:$login){
  name createdAt
  pullRequests{ totalCount }
  issues{ totalCount }
  followers{ totalCount }
  contributionsCollection{ totalCommitContributions restrictedContributionsCount
    contributionCalendar{ totalContributions } }
}}"""
Q_REPOS = """query($login:String!,$after:String){ user(login:$login){
  repositories(first:100, after:$after, ownerAffiliations:OWNER, isFork:false){
    pageInfo{ hasNextPage endCursor }
    nodes{ name stargazerCount
      languages(first:20, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } }
  }}}"""


def gql(query, **vars_):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": vars_}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]


def fetch():
    u = gql(Q_USER, login=USER)["user"]
    repos, after = [], None
    while True:
        page = gql(Q_REPOS, login=USER, after=after)["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    cc = u["contributionsCollection"]
    langs = {}
    for r in repos:
        if r["name"] in EXCLUDE_REPOS:
            continue
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            if n not in HIDE_LANGS:
                langs[n] = langs.get(n, 0) + e["size"]
    return {
        "contrib": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "repos": len(repos),
        "stars": sum(r["stargazerCount"] for r in repos),
        "since": u["createdAt"][:4],
        "langs": langs,
    }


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
                 f'<tspan fill="{DIM}"> {dots} </tspan><tspan fill="{c}" font-weight="700">{v:,}</tspan></text>')
    o.append(f'<text x="{W-24}" y="{H-18}" text-anchor="end" font-size="11" fill="{DIM}">'
             f'on GitHub since {s["since"]} · auto-updated daily</text>')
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
