"""How machine-like each page reads, 0-100, for the "AI-like writing" badge.

Not an AI detector. It counts writing habits readers associate with AI-written and templated text,
per 1,000 words of prose (tables, block quotes, headings, code and link targets left out):
  AI-leaning:    bold lead-ins, bullet lines, "Label: sentence", lists of three, "not X, but Y",
                 stock phrases, em dashes
  human-leaning: first person, questions, varied sentence length
Each signal is compared across every page in the document (plus the author's own How to contribute
page as a yardstick), and the total is scaled so the most machine-like page is 100 and the most
human is 0. Pages under 300 words get no score.
"""
import os
import re
import statistics

import contents  # hooks/contents.py

REFERENCE = "docs/how-to-contribute.md"
MIN_WORDS = 300
STOCK = [
    "delve", "crucial", "robust", "landscape", "tapestry", "foster", "leverage", "seamless",
    "pivotal", "underscore", "navigate", "at its core", "it's worth noting", "in today's",
    "holistic", "streamline", "empower", "ensure that", "a testament", "game-changer",
    "the bottom line", "here's the thing", "make no mistake", "let's be clear", "simply put",
    "in short", "in other words", "the result:", "the point:", "the lesson:", "the goal:",
]
AI_SIGNALS = ["emdash", "not_x_but_y", "bold_lead", "triplet", "colon_reveal", "stock", "bullets"]
HUMAN_SIGNALS = ["first_person", "questions", "burstiness"]

_cache = {"key": None, "scores": {}}


def _prose(text):
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    keep = [ln for ln in text.splitlines()
            if not ln.strip().startswith(("|", ">", "#", "*Responds to"))]
    text = "\n".join(keep)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    return re.sub(r"\(\[[^\]]*\]\)", "", text)


def _measure(path):
    t = _prose(open(path, encoding="utf-8").read())
    words = re.findall(r"[A-Za-z][\w'’-]*", t)
    if len(words) < MIN_WORDS:
        return None
    k = 1000 / len(words)
    low = t.lower()
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", t)) if len(s.split()) > 2]
    lens = [len(s.split()) for s in sentences] or [1]
    mean = statistics.mean(lens)
    return {
        "emdash": (t.count("—") + t.count(" -- ")) * k,
        "not_x_but_y": len(re.findall(
            r"\b(not|isn't|aren't|wasn't|never)\b[^.;:]{1,60}[,;:—]\s*(but|it's|it is|they're|we)\b", low)) * k,
        "bold_lead": len(re.findall(r"^\s*(?:[-*]|\d+\.)?\s*\*\*[^*]{2,80}[.:]\*\*", t, flags=re.M)) * k,
        "triplet": len(re.findall(r"\b\w+(?: \w+)?, \w+(?: \w+)?, and \w+", t)) * k,
        "colon_reveal": len(re.findall(r"\b\w+:\s+[a-z]", t)) * k,
        "stock": sum(low.count(p) for p in STOCK) * k,
        "bullets": len(re.findall(r"^\s*(?:[-*]|\d+\.)\s", t, flags=re.M)) * k,
        "first_person": len(re.findall(r"\b(I|I'm|I've|me|my)\b", t)) * k,
        "questions": t.count("?") * k,
        "burstiness": statistics.pstdev(lens) / mean if mean else 0,
    }


def _pages(root):
    out = [REFERENCE]
    for _, items in contents.load(root):
        for it in items:
            out.append(it["file"])
            c = contents.companion(it["file"])
            if c:
                out.append(c)
    return [p for p in out if os.path.exists(os.path.join(root, p))]


def scores(root):
    """{repo path: 0-100}, for every scored page. Recomputed only when a file changes."""
    pages = _pages(root)
    key = tuple((p, os.path.getmtime(os.path.join(root, p))) for p in pages)
    if key == _cache["key"]:
        return _cache["scores"]
    measured = {p: m for p in pages if (m := _measure(os.path.join(root, p)))}
    if len(measured) < 2:
        _cache.update(key=key, scores={})
        return {}

    def z(sig):
        vals = [m[sig] for m in measured.values()]
        mu, sd = statistics.mean(vals), statistics.pstdev(vals) or 1
        return {p: (m[sig] - mu) / sd for p, m in measured.items()}

    zs = {s: z(s) for s in AI_SIGNALS + HUMAN_SIGNALS}
    raw = {p: sum(zs[s][p] for s in AI_SIGNALS) - sum(zs[s][p] for s in HUMAN_SIGNALS) for p in measured}
    lo, hi = min(raw.values()), max(raw.values())
    result = {p: round(100 * (v - lo) / ((hi - lo) or 1)) for p, v in raw.items()}
    _cache.update(key=key, scores=result)
    return result
