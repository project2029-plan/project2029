"""Build the home page: the contents list with stats for each item, and the picture.

Stats, worked out each time the site builds:
  authors        distinct people in the file's git history
  open comments  open `reader-comment` issues naming the page, plus Hypothesis annotations on it
  votes          👍 / 👎 on the page's giscus discussion (GitHub Discussions, Announcements category)
  words          words in the file

Network lookups (GitHub, Hypothesis) never break the build: if one fails, that number shows as "–".
"""
import html
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import badges    # hooks/badges.py: review, readiness and AI-like writing badges
import contents  # hooks/contents.py: the table of contents in contents.yml
from suggest_links import RENAMED  # same site-path -> repo-path map as the edit links

PLACEHOLDER = re.compile(r"<!-- HOME_PAGE:.*?-->", re.S)
CAPTION = (
    "Ask not what your country can do for you — ask what you can do for your country: "
    "A plan for what our Government can do for our country in 2029."
)
PHOTO = "assets/capitol-night.jpg"
CREDIT = (
    'Photo: the U.S. Capitol at night, January 2006, by '
    '<a href="https://commons.wikimedia.org/wiki/File:US_Capitol_Building_at_night_Jan_2006.jpg">Diliff</a>, '
    "public domain, via Wikimedia Commons."
)
NETWORK_TTL = 600  # seconds; `mkdocs serve` rebuilds on every save, so don't re-ask each time

_state = {"rows": None, "net": {}, "net_time": 0.0}


# ---------- stats ----------

def _words(path):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return 0
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"\]\([^)]*\)", "]", text)  # drop link targets, keep link text
    return len(re.findall(r"[A-Za-z0-9][\w'’.-]*", text))


def _authors(root, repo_path):
    try:
        out = subprocess.run(
            ["git", "log", "--follow", "--format=%ae", "--", repo_path],
            cwd=root, capture_output=True, text=True, timeout=20, check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    emails = {e.strip().lower() for e in out.splitlines() if e.strip()}
    return len(emails) or None


def _get_json(url, headers=None, timeout=5):
    req = urllib.request.Request(url, headers={"User-Agent": "project2029-site", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _github_token():
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        return tok
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True,
                              timeout=10, check=True).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _open_issue_counts(repo_url):
    """{repo path: number of open reader-comment issues}, or None if GitHub can't be reached."""
    m = re.match(r"https://github\.com/([^/]+/[^/]+)", repo_url.rstrip("/"))
    if not m:
        return None
    headers = {"Accept": "application/vnd.github+json"}
    tok = _github_token()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    counts, page = {}, 1
    try:
        while True:
            items = _get_json(
                f"https://api.github.com/repos/{m.group(1)}/issues"
                f"?state=open&labels=reader-comment&per_page=100&page={page}", headers)
            for it in items:
                if "pull_request" in it:
                    continue
                found = re.search(r"###\s*Page\s+(\S+)", it.get("body") or "")
                if found:
                    counts[found.group(1)] = counts.get(found.group(1), 0) + 1
            if len(items) < 100:
                return counts
            page += 1
    except Exception:
        return None


VOTES_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    discussions(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        title
        category { name }
        reactionGroups { content reactors { totalCount } }
      }
    }
  }
}"""


def _votes(repo_url):
    """{page path without slashes: (up, down)} from the giscus discussions, or None if unreachable."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)", repo_url.rstrip("/"))
    tok = _github_token()
    if not m or not tok:
        return None
    votes, cursor = {}, None
    try:
        while True:
            body = json.dumps({"query": VOTES_QUERY,
                               "variables": {"owner": m.group(1), "name": m.group(2), "cursor": cursor}})
            req = urllib.request.Request(
                "https://api.github.com/graphql", data=body.encode(),
                headers={"Authorization": f"Bearer {tok}", "User-Agent": "project2029-site"})
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.load(r)["data"]["repository"]["discussions"]
            for d in data["nodes"]:
                if d["category"]["name"] != "Announcements":
                    continue
                count = {g["content"]: g["reactors"]["totalCount"] for g in d["reactionGroups"]}
                votes[d["title"].strip("/")] = (count.get("THUMBS_UP", 0), count.get("THUMBS_DOWN", 0))
            if not data["pageInfo"]["hasNextPage"]:
                return votes
            cursor = data["pageInfo"]["endCursor"]
    except Exception:
        return None


def _votes_for(votes, page_url):
    """Match a page to its discussion: giscus titles discussions by the page's URL path."""
    if not votes:
        return None
    want = page_url.strip("/")
    for title, v in votes.items():
        if title == want or title.endswith("/" + want):
            return v
    return None


def _annotation_count(page_url):
    q = urllib.parse.urlencode({"uri": page_url, "limit": 0})
    return _get_json(f"https://api.hypothes.is/api/search?{q}").get("total", 0)


def _network_stats(config, rows):
    now = time.time()
    if _state["net"] and now - _state["net_time"] < NETWORK_TTL:
        return _state["net"]
    issues = _open_issue_counts(config["repo_url"])
    site = (config.get("site_url") or "").rstrip("/") + "/"
    notes = {}
    if site != "/":
        def one(row):
            try:
                return row["src"], _annotation_count(site + row["url"])
            except Exception:
                return row["src"], None
        with ThreadPoolExecutor(8) as pool:
            notes = dict(pool.map(one, rows))
    _state["net"] = {"issues": issues, "notes": notes, "votes": _votes(config["repo_url"])}
    _state["net_time"] = now
    return _state["net"]


# ---------- contents ----------

def _title(path, fallback):
    try:
        for line in open(path, encoding="utf-8"):
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return fallback


def _row(root, f, title=None):
    src = f.src_uri
    repo_path = RENAMED.get(src, src)
    return {
        "src": src,
        "repo_path": repo_path,
        "url": f.url,
        "title": title or _title(f.abs_src_path, src),
        "words": _words(f.abs_src_path),
        "authors": _authors(root, repo_path),
    }


def on_nav(nav, config, files):
    """Lay out the home page contents from contents.yml; written parts get stats."""
    root = os.path.dirname(config["config_file_path"])
    groups, rows = [], []
    for section, items in contents.load(root):
        entries = []
        for it in items:
            f = files.get_file_from_path(it["file"])
            if f is None:
                entries.append({"planned": True,
                                "title": it["title"] or os.path.basename(it["file"])})
                continue
            row = _row(root, f)
            row["status"] = it["status"]
            rows.append(row)
            extra = contents.companion(it["file"])
            cf = files.get_file_from_path(extra) if extra else None
            if cf is not None:
                row["analysis"] = _row(root, cf, "Project 2025 analysis")
                rows.append(row["analysis"])
            entries.append(row)
        groups.append((section, entries))
    working = []
    for src, label in (("tracker.md", "Status tracker"), ("themes.md", "Themes")):
        f = files.get_file_from_path(src)
        if f is not None:
            row = _row(root, f, label)
            rows.append(row)
            working.append(row)
    groups.append(("Working documents", working))
    _state["rows"] = (groups, rows)
    return nav


def _n(value, word):
    if value is None:
        return f"– {word}s"
    return f"{value:,} {word}{'' if value == 1 else 's'}"


def on_page_markdown(markdown, page, config, files):
    if page.file.src_uri != "index.md" or not PLACEHOLDER.search(markdown):
        return markdown
    groups, rows = _state["rows"]
    root = os.path.dirname(config["config_file_path"])
    net = _network_stats(config, rows)
    issues, notes = net["issues"], net["notes"]

    def comments(row):
        i = None if issues is None else issues.get(row["repo_path"], 0)
        a = notes.get(row["src"])
        if i is None and a is None:
            return None
        return (i or 0) + (a or 0)

    out = ['<div class="home-grid">', '<nav class="home-toc" aria-label="Contents">']
    chapters = [r for r in rows if r["title"] != "Project 2025 analysis"]
    total_words = sum(r["words"] for r in chapters)
    known = [c for c in (comments(r) for r in rows) if c is not None]
    out.append(
        f'<p class="home-totals">{len(chapters)} documents · {total_words:,} words · '
        f'{_n(sum(known) if known else None, "open comment")}</p>'
    )
    tally = {}
    for r in chapters:
        if r.get("status"):
            tally[r["status"]] = tally.get(r["status"], 0) + 1
    ready = {}
    for r in chapters:
        if r.get("status"):
            k, _ = badges.readiness(root, r["repo_path"], r["status"])
            ready[k] = ready.get(k, 0) + 1
    out.append(
        '<p class="home-status">'
        + " ".join(f'<span class="badge status-{k}">{html.escape(contents.STATUSES[k][0])}: {n}</span>'
                   for k, n in sorted(tally.items(), key=lambda kv: list(contents.STATUSES).index(kv[0])))
        + "<br>"
        + " ".join(f'<span class="badge ready-{k}">{html.escape(badges.READINESS[k][0])}: {n}</span>'
                   for k, n in sorted(ready.items(), key=lambda kv: list(badges.READINESS).index(kv[0])))
        + "</p>"
    )

    def stats(r):
        parts = [_n(r["authors"], "author"), _n(comments(r), "open comment"), _n(r["words"], "word")]
        v = _votes_for(net.get("votes"), r["url"]) if r["url"] else None
        if v:
            parts.append(f"👍 {v[0]} · 👎 {v[1]}")
        return " · ".join(parts)

    for title, items in groups:
        if not items:
            continue
        if title:
            out.append(f"<h3>{html.escape(title)}</h3>")
        out.append("<ul>")
        for r in items:
            if r.get("planned"):
                out.append(f'<li class="planned"><span class="title">{html.escape(r["title"])}</span>'
                           '<span class="stats">Coming</span></li>')
                continue
            badge = " " + badges.render(root, r["src"]) if r.get("status") else ""
            line = (f'<li><a href="{html.escape(r["url"])}">{html.escape(r["title"])}</a>{badge}'
                    f'<span class="stats">{stats(r)}</span>')
            a = r.get("analysis")
            if a:
                line += (f'<span class="analysis"><a href="{html.escape(a["url"])}">Project 2025 analysis</a>'
                         f' · {stats(a)}</span>')
            out.append(line + "</li>")
        out.append("</ul>")
    out.append(
        '<p class="legend"><strong>Has the author read it through?</strong> '
        + " ".join(f'<span class="badge status-{k}">{html.escape(label)}</span> {html.escape(text)}'
                   for k, (label, text) in contents.STATUSES.items())
        + "</p>"
    )
    out.append(
        '<p class="legend"><strong>Is it ready for action?</strong> '
        + " ".join(f'<span class="badge ready-{k}">{html.escape(label)}</span> {html.escape(text)}'
                   for k, (label, text) in badges.READINESS.items())
        + "</p>"
    )
    out.append(
        '<p class="legend"><strong>How AI-like does it read?</strong> '
        f'<span class="badge ai-low">AI-like writing: 0–33</span> <span class="badge ai-mid">34–66</span> '
        f'<span class="badge ai-high">67–100</span> {html.escape(badges.AI_NOTE)}</p>'
    )
    out.append(
        '<p class="legend">Authors: people whose edits are in the page\'s history. '
        "Open comments: reader comments not yet resolved, plus margin annotations. "
        "👍 / 👎: votes from GitHub accounts at the bottom of each page. "
        'Numbers update each time the site rebuilds. <a href="how-to-contribute/">How to contribute</a></p>'
    )
    out.append("</nav>")
    out.append(
        f'<figure class="home-figure"><img src="{PHOTO}" '
        'alt="The United States Capitol at night, lit up, with the American flag flying below the dome">'
        f"<figcaption><em>{html.escape(CAPTION)}</em>"
        f'<span class="credit">{CREDIT}</span></figcaption></figure>'
    )
    out.append("</div>")
    return PLACEHOLDER.sub("\n".join(out), markdown)
