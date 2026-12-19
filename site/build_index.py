#!/usr/bin/env python3
"""Regenerate the README.md "## Index" section.

Usage:
    python site/build_index.py          # rewrite the Index block in README.md
    python site/build_index.py --check  # exit 1 if the Index block is out of date

The generated Index has two parts:
  * a two-column grid of colored shields.io badges (one per master domain,
    showing the domain's tool count and linking to its first section), and
  * one collapsible <details> block per domain listing every section with its
    tool count and a jump link.

GitHub strips custom CSS from READMEs, so colors come from shields.io badges
and structure comes from HTML tables + <details> (both supported by GFM).
"""
import html
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_catalogue as bc

README = os.path.join(ROOT, "README.md")
START = "<!-- INDEX:START -->"
END = "<!-- INDEX:END -->"

# Distinct color + emoji per master domain (keyed by the domain order number).
COLORS = {
    1: "7c3aed", 2: "b91c1c", 3: "1d4ed8", 4: "0f766e", 5: "db2777", 6: "ea580c",
    7: "059669", 8: "b45309", 9: "4338ca", 10: "334155", 11: "4d7c0f", 12: "0e7490",
    13: "92400e",
}
EMOJI = {
    1: "🧠", 2: "🛡️", 3: "📡", 4: "👤", 5: "💬", 6: "🖼️", 7: "🗺️", 8: "💼",
    9: "🏛️", 10: "⚔️", 11: "🎯", 12: "🧰", 13: "📚",
}
FALLBACK_COLORS = ["2563eb", "9333ea", "c2410c", "15803d", "be123c", "0369a1"]
FALLBACK_EMOJI = "📌"


def escape_badge(text):
    """Escape text for a shields.io static badge path segment."""
    text = text.replace("-", "--").replace("_", "__")
    return urllib.parse.quote(text, safe="")


def badge_url(label, message, color):
    return "https://img.shields.io/badge/%s-%s-%s?style=flat-square" % (
        escape_badge(label), escape_badge(message), color)


def tool_label(n):
    return "%d tool" % n if n == 1 else "%d tools" % n


def _tokens(text):
    return [t for t in re.split(r"[^a-z0-9]+", text.lower()) if t]


def _token_match(a, b):
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)):
        return True
    return False


def domain_anchor(name, cats):
    """Pick the section that best represents a master domain.

    Prefers the domain's first section in README order, but if a section name
    shares words with the domain name (e.g. "Social Media & Messaging" ->
    "Social Media"), that section's top anchor is used instead.
    """
    if not cats:
        return ""
    domain_tokens = _tokens(name)
    best, best_score = cats[0], 0
    for cat in cats:
        cat_tokens = _tokens(cat["name"])
        score = sum(1 for dt in domain_tokens if any(_token_match(dt, ct) for ct in cat_tokens))
        if score > best_score:
            best, best_score = cat, score
    return best["top"]


def build_index(payload):
    by_master = {}
    for cat in payload["categories"]:
        by_master.setdefault(cat["master"], []).append(cat)

    cells = []
    blocks = []
    for master in payload["masters"]:
        order, name = master["order"], master["name"]
        cats = by_master.get(name, [])
        count = sum(len(c["tools"]) for c in cats)
        color = COLORS.get(order, FALLBACK_COLORS[(order - 1) % len(FALLBACK_COLORS)])
        emoji = EMOJI.get(order, FALLBACK_EMOJI)
        anchor = domain_anchor(name, cats)
        label = "%d · %s" % (order, name)
        alt = "%d. %s — %s" % (order, name, tool_label(count))
        cells.append('<a href="#%s"><img src="%s" alt="%s"></a>' % (
            anchor, badge_url(label, tool_label(count), color), html.escape(alt, quote=True)))

        lines = [
            "<details>",
            "<summary>%s <b>%d. %s</b> — %s · %d sections</summary>" % (emoji, order, name, tool_label(count), len(cats)),
            "",
        ]
        for c in cats:
            lines.append("- [%s](#%s) — %s" % (c["name"], c["anchor"], tool_label(len(c["tools"]))))
        lines += ["", "</details>"]
        blocks.append("\n".join(lines))

    rows = []
    for i in range(0, len(cells), 2):
        tds = "".join('<td align="center">%s</td>' % c for c in cells[i:i + 2])
        rows.append("<tr>" + tds + "</tr>")
    table = '<table align="center">\n' + "\n".join(rows) + "\n</table>"

    total = "{:,}".format(payload["total"])
    intro = "**%d domains · %d sections · %s tools.** Click a colored domain badge to jump in, or expand a domain to see all its sections." % (
        len(payload["masters"]), len(payload["categories"]), total)

    return "\n".join([START, intro, "", table, "", "\n\n".join(blocks), END])


def heading_slugs(text):
    """GitHub-style anchor slugs for every markdown heading in the document."""
    seen = {}
    slugs = set()
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if not m:
            continue
        slug = bc.github_slug(m.group(2))
        if slug in seen:
            seen[slug] += 1
            slug = "%s-%d" % (slug, seen[slug])
        else:
            seen[slug] = 0
        slugs.add(slug)
    return slugs


def replace_index(text, block):
    if START in text and END in text:
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _m: block, text, flags=re.S)
    m = re.search(r"(^## Index\s*\n)(.*?)(?=^## )", text, flags=re.S | re.M)
    if not m:
        raise SystemExit("README.md has no '## Index' section")
    return text[:m.start(2)] + "\n" + block + "\n\n" + text[m.end(2):]


def main():
    check = "--check" in sys.argv
    text = open(README, encoding="utf-8").read()
    before = bc.parse_readme(text, warn=False)
    if not before["masters"]:
        raise SystemExit("could not parse master domains from the current Index")
    block = build_index(before)
    new_text = replace_index(text, block)

    after = bc.parse_readme(new_text, warn=True)
    sig = lambda p: (
        p["total"],
        [(m["order"], m["name"], m["count"]) for m in p["masters"]],
        [(c["name"], c["master"], c["anchor"], c["top"], len(c["tools"])) for c in p["categories"]],
    )
    if sig(before) != sig(after):
        print("ERROR: regenerated Index changed the parsed catalogue; aborting", file=sys.stderr)
        sys.exit(1)
    slugs = heading_slugs(new_text)
    missing = sorted({a for c in after["categories"] for a in (c["anchor"], c["top"]) if a not in slugs})
    if missing:
        print("ERROR: anchors without a matching heading:", missing, file=sys.stderr)
        sys.exit(1)

    if check:
        if new_text != text:
            print("README.md Index is out of date — run: python site/build_index.py", file=sys.stderr)
            sys.exit(1)
        print("README.md Index is up to date:", after["total"], "tools,", len(after["categories"]), "sections,", len(after["masters"]), "domains")
        return
    if new_text == text:
        print("README.md Index already up to date")
        return
    open(README, "w", encoding="utf-8", newline="\n").write(new_text)
    print("README.md Index rebuilt:", after["total"], "tools,", len(after["categories"]), "sections,", len(after["masters"]), "domains")
    for m in after["masters"]:
        print("  %2d. %-48s %4d" % (m["order"], m["name"], m["count"]))


if __name__ == "__main__":
    main()
