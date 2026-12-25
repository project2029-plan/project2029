# Contributing to Project 2029

This is an open draft. Suggestions are welcome from anyone. The easiest way in is the reading
site: every page has **Suggest an edit**, **Comment**, and inline annotation. See the site's home
"How to contribute" page (`docs/how-to-contribute.md`) for the details and for what makes a suggestion land.

## For editors

- `drafts/` holds the chapters; `README.md` is the status tracker; `THEMES.md` holds the principles
  every chapter is checked against.
- Every change goes through a pull request so there's a record of what changed and why, including
  the editor's own changes. Small fixes can be merged right away; anything that changes a position
  should link to the issue or [DECIDE] it settles.
- Reader comments arrive as issues labeled `reader-comment` and land on the project board.
- When you add a chapter, add it to `nav:` in `mkdocs.yml`.

## Preview the site locally

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/mkdocs serve      # then open http://127.0.0.1:8000

## License

Project 2029 is licensed [CC BY 4.0](LICENSE). By suggesting an edit or contributing text, you
agree that your contribution is shared under the same license.
