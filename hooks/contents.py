"""Read contents.yml, the document's table of contents, and build the site menu from it.

Parts listed there but not written yet stay out of the menu; the home page shows them as "coming".
A chapter's Project 2025 analysis lives at drafts/p2025/<same file name>.
"""
import os

import yaml

P2025_DIR = "drafts/p2025"


def load(root):
    """[(section title or None, [{"file", "title"}])], in reading order."""
    with open(os.path.join(root, "contents.yml"), encoding="utf-8") as f:
        raw = yaml.safe_load(f) or []

    def item(x):
        return {"file": x, "title": None} if isinstance(x, str) else {"file": x["file"], "title": x.get("title")}

    groups = []
    for entry in raw:
        if "section" in entry:
            groups.append((entry["section"], [item(x) for x in entry.get("items", [])]))
        else:
            groups.append((None, [item(entry)]))
    return groups


def companion(src):
    """Where a chapter's Project 2025 analysis lives, or None for pages that don't have one."""
    if not src.startswith("drafts/") or src.startswith(P2025_DIR + "/"):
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
