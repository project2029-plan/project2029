"""Open links to other websites in a new tab.

Sources are cited inline, so a reader checking one shouldn't lose their place in
the chapter. Links within the site (other chapters, the analysis, the decisions
file) still open in the same tab, like any page of a book.
"""
import re

_LINK = re.compile(r'<a\s+([^>]*?)href="(https?://[^"]+)"([^>]*)>')


def on_page_content(html, page, config, files):
    site = (config.get("site_url") or "").rstrip("/")

    def mark(m):
        before, url, after = m.groups()
        attrs = before + after
        if (site and url.startswith(site)) or "target=" in attrs:
            return m.group(0)
        return f'<a {before}href="{url}"{after} target="_blank" rel="noopener">'

    return _LINK.sub(mark, html)
