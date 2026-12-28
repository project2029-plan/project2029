"""The three badges each part of the document carries, on its own page and on the home page.

  review     how far the author has gone with it (contents.yml `status:`)
  readiness  whether a member of Congress could act on it now
  AI-like    how machine-like the writing reads (hooks/reads.py; not a detector)
"""
import html
import os
import re

import contents  # hooks/contents.py
import reads     # hooks/reads.py

# Open fact-check tags. "[VERIFY] tags" in a status note talks about tags; it isn't one.
OPEN_VERIFY = re.compile(r"\[VERIFY(?!\] tags)")

READINESS = {
    "ready":   ("Ready for action", "Read through by the author, idea sound, every fact sourced."),
    "discuss": ("Ready to discuss", "Facts sourced, but the author hasn't read it through yet. Good for "
                                    "debate and markup, not yet for a bill."),
    "check":   ("Needs fact-checks", "Some claims are still marked [VERIFY]: they need a source before "
                                     "anyone acts on them."),
    "hold":    ("Not ready", "The core idea is in question. Don't act on it until it's rebuilt."),
}
AI_NOTE = ("How machine-like the writing reads, 0 to 100, compared with the rest of the document. "
           "It counts habits like bolded lead-ins, stacked bullets, and stock phrases against first "
           "person and questions. It is not an AI detector. The author says plainly that this draft "
           "was written with AI help; this shows which pages still read that way.")


def open_checks(root, src):
    try:
        return len(OPEN_VERIFY.findall(open(os.path.join(root, src), encoding="utf-8").read()))
    except OSError:
        return 0


def readiness(root, src, status):
    if status == "rethinking":
        return "hold", READINESS["hold"][0]
    n = open_checks(root, src)
    if n:
        return "check", f"{READINESS['check'][0]}: {n} open"
    if status == "reviewed":
        return "ready", READINESS["ready"][0]
    return "discuss", READINESS["discuss"][0]


def ai_band(score):
    return "high" if score >= 67 else "mid" if score >= 34 else "low"


def render(root, src):
    """HTML for a page's badges, or "" for pages outside the table of contents."""
    status = contents.status_for(root, src)
    if not status:
        return ""
    label, text = contents.STATUSES[status]
    out = [f'<span class="badge status-{status}" title="{html.escape(text)}">{html.escape(label)}</span>']
    key, rlabel = readiness(root, contents.chapter_for(src) or src, status)
    out.append(f'<span class="badge ready-{key}" title="{html.escape(READINESS[key][1])}">'
               f'{html.escape(rlabel)}</span>')
    score = reads.scores(root).get(src)
    if score is not None:
        out.append(f'<span class="badge ai-{ai_band(score)}" title="{html.escape(AI_NOTE)}">'
                   f"AI-like writing: {score}/100</span>")
    return '<span class="badges">' + " ".join(out) + "</span>"
