"""Point each page's edit and comment links at the real file in the repo.

The site reads drafts through symlinks in docs/, so MkDocs's own edit links would
point at docs/drafts/..., which GitHub can't edit. This maps them back, and adds a
"Suggest an edit / Comment" line under each page's title.
"""
import html
import os
import re
from urllib.parse import quote

from mkdocs.utils import get_relative_url

import badges    # hooks/badges.py: review, readiness and AI-like writing badges
import contents  # hooks/contents.py: where each chapter's Project 2025 analysis lives

# Site path -> path in the repo, for files linked into docs/ under another name.
RENAMED = {"tracker.md": "README.md", "themes.md": "THEMES.md", "index.md": "docs/index.md", "how-to-contribute.md": "docs/how-to-contribute.md"}


def _repo_path(src_uri: str) -> str:
    return RENAMED.get(src_uri, src_uri)


def on_page_markdown(markdown, page, config, files):
    repo = config["repo_url"].rstrip("/")
    path = _repo_path(page.file.src_uri)
    page.edit_url = f"{repo}/edit/main/{path}"

    if page.file.src_uri == "index.md":
        return markdown

    title = page.title or path
    m = re.match(r"(Chapter \d+|Introduction|Appendix)", title)
    tag = m.group(1) if m else title.split(":")[0][:40]
    comment_url = (
        f"{repo}/issues/new?template=comment.yml"
        f"&title={quote(f'[{tag}] ')}&chapter={quote(path)}"
    )
    # Link a chapter to its Project 2025 analysis, and an analysis back to its chapter.
    src = page.file.src_uri
    related = ""
    partner = contents.companion(src) or contents.chapter_for(src)
    pf = files.get_file_from_path(partner) if partner else None
    if pf is not None:
        href = get_relative_url(pf.url, page.file.url)
        label = "📎 Project 2025 analysis" if contents.companion(src) else "← Back to the chapter"
        related = f'<a href="{href}">{label}</a> · '
    # Say how finished the page is, and ask for the kind of help it needs.
    banner = ""
    root = os.path.dirname(config["config_file_path"])
    status = contents.status_for(root, src)
    if status:
        label, text = contents.STATUSES[status]
        banner = (
            f'\n\n<p class="page-badges">{badges.render(root, src)}</p>\n'
            f'\n<div class="admonition page-status status-{status}">'
            f'<p class="admonition-title">{html.escape(label)}</p>'
            f"<p>{html.escape(text)}</p></div>\n"
        )
    bar = (
        f'\n\n<p class="suggest-bar">{related}'
        f'<a href="{page.edit_url}">✎ Suggest an edit</a> · '
        f'<a href="{comment_url}">💬 Comment on this page</a> · '
        f"or highlight any passage to annotate it</p>\n\n"
    )
    # Put the bar right after the first H1, or at the top if there is none.
    lines = markdown.split("\n")
    for i, line in enumerate(lines):
        if line.startswith("# "):
            return "\n".join(lines[: i + 1]) + banner + bar + "\n".join(lines[i + 1 :])
    return banner + bar + markdown
