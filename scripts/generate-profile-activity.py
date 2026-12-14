"""Generate profile activity visuals from GitHub API data.

Only public repository metadata and the public-facing contribution calendar
are queried. No credentials or raw API responses are written to disk.
"""
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

USER = "ronin-07"
OUT = Path("assets/v3/activity")
OUT.mkdir(parents=True, exist_ok=True)
TOKEN = os.environ.get("GH_TOKEN", "")
SELECTED = ["schizophrenia-detection-brain-mri", "idlcv-project4-pothole-detection",
            "study-hub", "rep-and-lap", "sentiment-analysis"]
COLORS = ["#7185df", "#64b9c9", "#a48bd8", "#d9a966", "#719f93", "#91a0b7"]

def request(url, data=None, authenticated=False):
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "ronin-07-profile-dashboard"}
    if authenticated and TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    if data is not None:
        headers["Content-Type"] = "application/json"
    with urlopen(Request(url, data=data, headers=headers), timeout=30) as resp:
        return json.load(resp)

def frame(title, width, height, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
<title>{escape(title)}</title>
<style>.panel{{fill:#151e2e;stroke:#354364}}.text{{fill:#e9edf7}}.muted{{fill:#abb9d0}}.rule{{stroke:#354364}}.track{{fill:#2b384e}}
@media(prefers-color-scheme:light){{.panel{{fill:#f5f6fa;stroke:#cdd5e6}}.text{{fill:#1f2d45}}.muted{{fill:#53627b}}.rule{{stroke:#cdd5e6}}.track{{fill:#dce1ec}}}}</style>
<rect class="panel" x="1" y="1" width="{width-2}" height="{height-2}" rx="14" stroke-width="2"/>
{body}</svg>"""

def text(x, y, value, size=17, cls="text", family="Arial,sans-serif", anchor="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{cls}" font-family="{family}" font-size="{size}">{escape(str(value))}</text>'

def write(name, svg):
    # Parse before publishing; do not overwrite a working graphic with malformed XML.
    import xml.etree.ElementTree as ET
    ET.fromstring(svg)
    path = OUT / name
    path.write_text(svg + "\n", encoding="utf-8")

def stats():
    user = request("https://api.github.com/users/" + USER)
    repos = []
    for page in range(1, 21):
        chunk = request(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in chunk if not r.get("private"))
        if len(chunk) < 100:
            break
    own = [r for r in repos if not r.get("fork")]
    stars = sum(r.get("stargazers_count", 0) for r in own)
    languages = Counter()
    for name in SELECTED:
        languages.update(request(f"https://api.github.com/repos/{USER}/{name}/languages"))
    top = languages.most_common(5)
    total = sum(languages.values())
    if len(languages) > 5:
        top.append(("Other", total - sum(n for _, n in top)))
    body = text(35, 44, "GitHub activity", 29, family="Georgia,serif")
    for x, label, value in [(35, "Public repositories", user["public_repos"]),
                            (448, "Stars on non-fork public repos", stars),
                            (866, "Followers", user["followers"])]:
        body += text(x, 100, value, 45, family="Georgia,serif")
        body += text(x, 128, label, 17, "muted")
    body += '<path class="rule" d="M35 155H1245"/>'
    body += text(35, 190, "Languages in five selected projects", 23, family="Georgia,serif")
    body += text(35, 217, "Share of GitHub Linguist source bytes, not skill level", 15, "muted")
    left = 35
    for i, (name, count) in enumerate(top):
        width = count / total * 1210 if total else 0
        body += f'<rect x="{left:.2f}" y="235" width="{width:.2f}" height="15" rx="3" fill="{COLORS[i]}"/>'
        left += width
        x, y = 35 + (i % 3) * 405, 282 + (i // 3) * 30
        body += f'<circle cx="{x+6}" cy="{y-5}" r="5" fill="{COLORS[i]}"/>'
        body += text(x+20, y, f"{name}: {count / total * 100:.1f}%" if total else name, 16, "muted")
    write("stats.svg", frame("GitHub repository statistics and selected-project languages", 1280, 340, body))

def calendar():
    # The token is the workflow's repository-scoped GITHUB_TOKEN.
    # This requests only the calendar that GitHub exposes for this user.
    query = """query($login:String!){
      user(login:$login){contributionsCollection{
        contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}
      }}
    }"""
    data = request("https://api.github.com/graphql",
                   json.dumps({"query": query, "variables": {"login": USER}}).encode(),
                   authenticated=True)
    if data.get("errors"):
        raise RuntimeError("GitHub GraphQL contribution calendar unavailable")
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    max_count = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0)
    # Isometric bars: height is proportional to the actual daily count.
    body = text(35, 45, "Contribution terrain", 29, family="Georgia,serif")
    body += text(35, 73, f'{cal["totalContributions"]:,} contributions in GitHub’s returned calendar', 17, "muted")
    for row in reversed(range(7)):
        for col, w in enumerate(weeks):
            day = next((d for d in w["contributionDays"] if d["weekday"] == row), None)
            if day is None:
                continue
            n = day["contributionCount"]
            x = 70 + col * 19 + row * 7
            y = 206 + row * 13 - col * 1.15
            h = 2 if not n else 6 + 75 * n / max(1, max_count)
            color = "#40516a" if not n else COLORS[min(4, int(4 * n / max(1, max_count)))]
            tip = escape(f'{day["date"]}: {n} contributions')
            body += f'<g><title>{tip}</title><path d="M{x} {y-h:.2f}l9 -4 10 5 -9 4z" fill="{color}"/><path d="M{x} {y-h:.2f}l10 5v{h:.2f}l-10 -5z" fill="{color}" opacity=".72"/><path d="M{x+10} {y-h+5:.2f}l9 -4v{h:.2f}l-9 4z" fill="{color}" opacity=".44"/></g>'
    body += text(35, 326, "Each block = one day · Height = daily contributions · Calendar supplied by GitHub", 16, "muted")
    write("terrain.svg", frame("Isometric contribution calendar", 1280, 350, body))

if __name__ == "__main__":
    stats()
    calendar()
