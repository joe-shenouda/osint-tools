# Contributing Guidelines

Thanks for helping keep **OSINT Tools for Everyone** accurate, active, and comprehensive!

## Criteria for inclusion

- **OSINT relevant:** the tool or resource must directly aid intelligence gathering, reconnaissance, security research, or investigations.
- **Active and live:** the link must load. No parked domains, spam, or scam sites.
- **No duplicates:** search `README.md` (or the [online catalogue](https://www.shenouda.nl/osint-tools/catalogue/)) before adding a tool so it is not listed twice.
- **No malicious content:** no malware, credential stealers, or illegal services.

## Entry format

Add your entry under the most relevant section of `README.md` using this format:

```markdown
- [Tool Name](https://example.com/) - Concise one-sentence description ending with a period.
```

- Keep descriptions factual, neutral, and short.
- Avoid promotional hype ("the best tool ever", "super fast").
- Put the tool in the correct master domain: the 13 numbered groups in the `## Index` section map every `##` / `###` / `####` heading to a domain.
- If adding a new sub-category, ensure it has at least 3 relevant tools; the Index is generated automatically from the README headings by `python site/build_index.py`.

## Moved or broken links

- **Check for domain migrations:** services frequently migrate (`.org` → `.net`, rebrands, moving to GitHub). Check for a new official home before removing an entry.
- **Permanently defunct tools:** if a project is confirmed shut down with no active successor, submit a PR to remove it.
- The weekly **link check** workflow opens a `link-report` issue listing dead links. Bot-protected links (HTTP 401/403/429/999) are treated as alive.

## Submission process

1. **Fork and branch:** create a branch on your fork (e.g. `git checkout -b add-tool-name`).
2. **Update `README.md`:** add or update the tool in the appropriate section.
3. **Refresh the Index and catalogue:** run `python site/build_index.py` and `python site/build_catalogue.py` so the Index counts and `site/tools-data.js` match the README.
4. **Verify the link:** confirm it loads cleanly. Optionally run `python scripts/check_links.py`.
5. **Open a PR:** use a concise title (e.g. `Add ToolName to Reconnaissance` or `Fix moved domain for ToolName`).

By contributing you agree that your contributions are licensed under the GNU General Public License v3.0 (see `LICENSE`).
