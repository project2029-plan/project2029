"""Read contents.yml, the document's table of contents, and build the site menu from it.

Parts listed there but not written yet stay out of the menu; the home page shows them as "coming".
A chapter's Project 2025 analysis lives at drafts/p2025/<same file name>.

Each part can carry a `status:` saying how finished it is (see STATUSES). Parts without one are
"incomplete"; a Project 2025 analysis shares its chapter's status.
"""
import os
import re

import yaml

P2025_DIR = "drafts/p2025"
DECISIONS_DIR = "drafts/decisions"  # a chapter's decisions: scaffolding, linked from its header
DEFAULT_STATUS = "incomplete"

# status key -> (label, what it tells the reader)
STATUSES = {
    "reviewed": (
        "Read through by the author",
        "The author has read this page through and stands behind it. Corrections and better "
        "sources are still welcome.",
    ),
    "incomplete": (
        "Ideas incomplete",
        "First draft. The author hasn't given this page a full read-through yet, so ideas may be "
        "missing, thin, or out of order. Help fill it in: add what's missing, cut what doesn't "
        "pass the kitchen-table test, and bring sources.",
    ),
    "rethinking": (
        "Ideas may be unsound",
        "The author isn't sure the core idea here is right. This chapter may be rebuilt from the "
        "ground up or dropped. Critiques, alternatives, and better ideas are especially welcome.",
    ),
}


def load(root):
    """[(section title or None, [{"file", "title"}])], in reading order."""
    with open(os.path.join(root, "contents.yml"), encoding="utf-8") as f:
        raw = yaml.safe_load(f) or []

    def item(x):
        if isinstance(x, str):
            x = {"file": x}
        status = x.get("status") or DEFAULT_STATUS
        if status not in STATUSES:
            raise ValueError(f"contents.yml: unknown status {status!r} for {x['file']} "
                             f"(use one of: {', '.join(STATUSES)})")
        return {"file": x["file"], "title": x.get("title"), "status": status}

    groups = []
    for entry in raw:
        if "section" in entry:
            groups.append((entry["section"], [item(x) for x in entry.get("items", [])]))
        else:
            groups.append((None, [item(entry)]))
    return groups


def status_for(root, src):
    """The status key of a page in contents.yml (or of the chapter an analysis belongs to), else None."""
    src = chapter_for(src) or src
    for _, items in load(root):
        for it in items:
            if it["file"] == src:
                return it["status"]
    return None


def companion(src):
    """Where a chapter's Project 2025 analysis lives, or None for pages that don't have one."""
    if not src.startswith("drafts/") or src.startswith((P2025_DIR + "/", DECISIONS_DIR + "/")):
        return None
    return f"{P2025_DIR}/{os.path.basename(src)}"


def chapter_for(src):
    """The chapter a Project 2025 analysis belongs to, or None."""
    if src.startswith(P2025_DIR + "/"):
        return "drafts/" + os.path.basename(src)
    return None


def on_config(config):
    root = os.path.dirname(config["config_file_path"])
    docs = config["docs_dir"]
    nav = list(config["nav"] or [])
    for section, items in load(root):
        written = [i["file"] for i in items if os.path.exists(os.path.join(docs, i["file"]))]
        if not written:
            continue
        if section:
            nav.append({section: written})
        else:
            nav.extend(written)
    config["nav"] = nav
    return config


# In the left menu each section's grey heading ("Section 1: ...") repeats its first link, the
# section opener ("Section 1 - ..."). Mark those sections so the stylesheet can hide the heading
# on wide screens and draw a line between sections instead (overrides/main.html).
_OPENER_SECTION = re.compile(
    r'(<li class="md-nav__item[^"]*md-nav__item--section[^"]*)'
    r'(">\s*<input [^>]*>\s*<label class="md-nav__link"[^>]*>\s*<span class="md-ellipsis">\s*Section \d)'
)


def on_post_page(output, page, config):
    return _OPENER_SECTION.sub(r"\1 nav-opener-section\2", output)
