import json
import re
import subprocess
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path


LOGIN = "DumbWeirdoC"
YEAR = datetime.now(timezone.utc).year
OUTPUT = Path(__file__).resolve().parents[1] / "assets"
QUERY = """
query($cursor: String, $start: DateTime!) {
  user(login: "DumbWeirdoC") {
    name
    repositories(first: 50, after: $cursor, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      pageInfo { endCursor hasNextPage }
      totalCount
      nodes { stargazerCount languages(first: 50, orderBy: {field: SIZE, direction: DESC}) {
        edges { size node { name color } }
      } }
    }
    year: contributionsCollection(from: $start) {
      commitContributionsByRepository(maxRepositories: 100) {
        repository { isPrivate }
        contributions { totalCount }
      }
    }
    recent: contributionsCollection {
      commitContributionsByRepository(maxRepositories: 100) { repository { isPrivate nameWithOwner } }
      pullRequestContributionsByRepository(maxRepositories: 100) { repository { isPrivate nameWithOwner } }
      issueContributionsByRepository(maxRepositories: 100) { repository { isPrivate nameWithOwner } }
    }
  }
  prs: search(query: "author:DumbWeirdoC is:pr is:public", type: ISSUE, first: 1) { issueCount }
  issues: search(query: "author:DumbWeirdoC is:issue is:public", type: ISSUE, first: 1) { issueCount }
}
"""

ICONS = (
    "M8 2l2 4 4 .5-3 3 .7 4L8 11.5l-3.7 2 .7-4-3-3L6 6z",
    "M1 8h4m6 0h4 M11 8a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
    "M4 5v6M12 8v3 M12 8a4 4 0 0 0-4-4H7m2-2L7 4l2 2 M2.5 3a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0 M2.5 13a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0 M10.5 13a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0",
    "M14 8a6 6 0 1 1-12 0 6 6 0 0 1 12 0 M8 4.7v3.7m0 2.4v.2",
    "M3 2h10v12H3a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zm0 9h10M6 4v4",
)


def fetch(cursor=None):
    variables = {"start": f"{YEAR}-01-01T00:00:00Z", "cursor": cursor}
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"], input=json.dumps({"query": QUERY, "variables": variables}),
        text=True, encoding="utf-8", capture_output=True, timeout=60,
    )
    if result.returncode:
        raise SystemExit(result.stderr.strip())
    return json.loads(result.stdout)["data"]


def card(width, height, title, content):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">
  <title id="title">{escape(title)}</title>
  <rect width="{width}" height="{height}" rx="7" fill="#0b0f19"/>
  <g font-family="Segoe UI, Ubuntu, Arial, sans-serif" fill="#94a3b8">
    <text x="25" y="34" fill="#6366f1" font-size="18" font-weight="600">{escape(title)}</text>
{content}
  </g>
</svg>
'''


def stats_card(name, metrics, count):
    labels = ("Total Stars Earned", f"Total Commits ({YEAR})", "Total PRs", "Total Issues", "Contributed to (last year)")
    rows = []
    for index, (label, value, icon) in enumerate(zip(labels, metrics, ICONS)):
        y = 63 + 24 * index
        rows.append(f'''    <path d="{icon}" transform="translate(25 {y - 11})" fill="none" stroke="#38bdf8" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"/>
    <text x="48" y="{y}" font-size="13" font-weight="600">{label}:</text>
    <text x="229" y="{y}" font-size="13">{value:,}</text>''')
    return card(495, 195, f"{name}'s GitHub Stats", "\n".join(rows) + f'''
    <circle cx="410" cy="99" r="37" fill="none" stroke="#6366f1" stroke-width="5"/>
    <text x="410" y="108" text-anchor="middle" font-size="27" font-weight="700">{count:,}</text>
    <text x="410" y="154" text-anchor="middle" font-size="12">Public repositories</text>
    <text x="25" y="182" font-size="10">Public GitHub activity</text>''')


def languages_card(sizes, colors):
    languages = sizes.most_common(5)
    total = sum(sizes.values())
    remainder = total - sum(size for _, size in languages)
    if remainder:
        languages.append(("Other", remainder))
    if not languages:
        return card(300, 165, "Most Used Languages", '    <text x="25" y="76" font-size="13">No public language data.</text>')
    bars, labels = [], []
    left = 25.0
    for index, (name, value) in enumerate(languages):
        scale = value / total
        color = colors.get(name, "#64748b")
        x, y = 25 + index % 2 * 125, 88 + index // 2 * 23
        bars.append(f'      <rect x="{left:.3f}" y="48" width="{250 * scale:.3f}" height="8" fill="{color}"/>')
        labels.append(f'''    <circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{color}"/>
    <text x="{x + 15}" y="{y}" font-size="11">{escape(name)} {scale:.1%}</text>''')
        left += 250 * scale
    return card(300, 165, "Most Used Languages", '''    <clipPath id="language-bar"><rect x="25" y="48" width="250" height="8" rx="4"/></clipPath>
    <g clip-path="url(#language-bar)">
''' + "\n".join(bars) + "\n    </g>\n" + "\n".join(labels))


def main():
    data = fetch()
    user = data["user"]
    repos = user["repositories"]
    count = repos["totalCount"]
    stars, sizes, colors = 0, Counter(), {}
    while True:
        for repo in repos["nodes"]:
            stars += repo["stargazerCount"]
            for entry in repo["languages"]["edges"]:
                name = entry["node"]["name"]
                sizes[name] += entry["size"]
                color = entry["node"]["color"] or ""
                if re.fullmatch(r"#[a-fA-F0-9]{6}", color):
                    colors[name] = color
        page = repos["pageInfo"]
        if not page["hasNextPage"]:
            break
        repos = fetch(page["endCursor"])["user"]["repositories"]
    commits = sum(row["contributions"]["totalCount"]
                  for row in user["year"]["commitContributionsByRepository"] if not row["repository"]["isPrivate"])
    contributed = {row["repository"]["nameWithOwner"] for rows in user["recent"].values() for row in rows
                   if not row["repository"]["isPrivate"]}
    metrics = (stars, commits, data["prs"]["issueCount"], data["issues"]["issueCount"], len(contributed))
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "github-stats.svg").write_text(stats_card(user["name"] or LOGIN, metrics, count), encoding="utf-8", newline="\n")
    (OUTPUT / "top-languages.svg").write_text(languages_card(sizes, colors), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
