#!/usr/bin/env python3
"""Regenerate the README.md badges (header + Index) and its Index section.

Usage:
    python site/build_index.py          # rewrite the Index block and site/img/*.svg badges
    python site/build_index.py --check  # exit 1 if the Index block or badges are out of date

The generated README parts are:
  * the three shields-style header badges (license, live catalogue, tool count),
  * a two-column grid of colored domain badges (one per master domain, showing
    the domain's tool count and linking to its first section), and
  * one collapsible <details> block per domain listing every section with its
    tool count and a jump link.

GitHub strips custom CSS from READMEs, so colors come from flat-square SVG
badges generated here and committed under site/img/ (served from GitHub Pages
at https://www.shenouda.nl/osint-tools/catalogue/img/). Self-hosting keeps the
README independent of shields.io, which intermittently times out and leaves
badges broken; structure comes from HTML tables + <details> (GFM).
"""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_catalogue as bc

README = os.path.join(ROOT, "README.md")
IMG_DIR = os.path.join(ROOT, "site", "img")
BADGE_BASE = "https://www.shenouda.nl/osint-tools/catalogue/img/"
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

# Static header badges: file -> (label, message, color).
HEADER_BADGES = {
    "header-license.svg": ("License", "GPLv3", "007ec6"),
    "header-catalogue.svg": ("Live catalogue", "online", "2ea44f"),
}
HEADER_TOOLS_SVG = "header-tools.svg"

# shields.io badge URLs in the README header -> our own copies in site/img/.
HEADER_REPLACEMENTS = [
    ("https://img.shields.io/badge/License-GPLv3-blue.svg", "header-license.svg"),
    ("https://img.shields.io/badge/Live%20catalogue-online-2ea44f", "header-catalogue.svg"),
]
HEADER_TOOLS_RE = re.compile(r"https://img\.shields\.io/badge/tools-\d+-blue")
SHIELDS_HOST_RE = re.compile(r"img\.shields\.io")

# Advance width in px of each character at Verdana 11px (measured from
# verdana.ttf). Digits and any character not listed default to 7px.
CHAR_WIDTH = {
    " ": 4, "\u00b7": 4, "&": 8, "(": 5, ")": 5, ",": 4, ".": 4, "-": 5,
    "a": 7, "b": 7, "c": 6, "d": 7, "e": 7, "f": 4, "g": 7, "h": 7, "i": 3,
    "j": 4, "k": 7, "l": 3, "m": 11, "n": 7, "o": 7, "p": 7, "q": 7, "r": 5,
    "s": 6, "t": 4, "u": 7, "v": 7, "w": 9, "x": 7, "y": 7, "z": 6,
    "A": 8, "B": 8, "C": 8, "D": 8, "E": 7, "F": 6, "G": 9, "H": 8, "I": 5,
    "J": 5, "K": 8, "L": 6, "M": 9, "N": 8, "O": 9, "P": 7, "Q": 9, "R": 8,
    "S": 8, "T": 7, "U": 8, "V": 8, "W": 11, "X": 8, "Y": 7, "Z": 8,
}


def text_px(text):
    """Width in px of text rendered at Verdana 11px."""
    return sum(CHAR_WIDTH.get(ch, 7) for ch in text)


def badge_key(order, count):
    return "domain-%02d-%d.svg" % (order, count)


def badge_src(order, count):
    return BADGE_BASE + badge_key(order, count)


def badge_svg(label, message, color, style="flat-square"):
    """Render a shields-style badge SVG (local file, no third-party service).

    style="flat-square" is the square domain-grid look; style="flat" is the
    rounded, lightly shaded look used by the header badges.
    """
    lw = text_px(label) + 12
    mw = text_px(message) + 12
    total = lw + mw
    title = html.escape("%s: %s" % (label, message), quote=True)
    texts = (
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">'
        '<text x="%g" y="14" textLength="%d" lengthAdjust="spacingAndGlyphs">%s</text>'
        '<text x="%g" y="14" textLength="%d" lengthAdjust="spacingAndGlyphs">%s</text>'
        "</g>"
    ) % (
        lw / 2.0, text_px(label), html.escape(label, quote=False),
        lw + mw / 2.0, text_px(message), html.escape(message, quote=False),
    )
    head = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="20" role="img" aria-label="%s">'
        "<title>%s</title>"
    ) % (total, title, title)
    if style == "flat":
        return "".join([
            head,
            '<linearGradient id="s" x2="0" y2="100%">'
            '<stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
            '<stop offset="1" stop-opacity=".1"/></linearGradient>',
            '<clipPath id="r"><rect width="%d" height="20" rx="3" fill="#fff"/></clipPath>' % total,
            '<g clip-path="url(#r)">'
            '<rect width="%d" height="20" fill="#555"/>'
            '<rect x="%d" width="%d" height="20" fill="#%s"/>'
            '<rect width="%d" height="20" fill="url(#s)"/>'
            "</g>" % (lw, lw, mw, color, total),
            texts,
            "</svg>\n",
        ])
    return "".join([
        head,
        '<g shape-rendering="crispEdges">'
        '<rect width="%d" height="20" fill="#555"/>'
        '<rect x="%d" width="%d" height="20" fill="#%s"/>'
        "</g>" % (lw, lw, mw, color),
        texts,
        "</svg>\n",
    ])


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


def _domain_stats(payload):
    """Yield (order, name, count, color, emoji, cats) per master domain."""
    by_master = {}
    for cat in payload["categories"]:
        by_master.setdefault(cat["master"], []).append(cat)
    for master in payload["masters"]:
        order, name = master["order"], master["name"]
        cats = by_master.get(name, [])
        count = sum(len(c["tools"]) for c in cats)
        color = COLORS.get(order, FALLBACK_COLORS[(order - 1) % len(FALLBACK_COLORS)])
        emoji = EMOJI.get(order, FALLBACK_EMOJI)
        yield order, name, count, color, emoji, cats


def build_index(payload):
    cells = []
    blocks = []
    for order, name, count, color, emoji, cats in _domain_stats(payload):
        anchor = domain_anchor(name, cats)
        alt = "%d. %s \u2014 %s" % (order, name, tool_label(count))
        cells.append('<a href="#%s"><img src="%s" alt="%s"></a>' % (
            anchor, badge_src(order, count), html.escape(alt, quote=True)))

        lines = [
            "<details>",
            "<summary>%s <b>%d. %s</b> \u2014 %s \u00b7 %d sections</summary>" % (emoji, order, name, tool_label(count), len(cats)),
            "",
        ]
        for c in cats:
            lines.append("- [%s](#%s) \u2014 %s" % (c["name"], c["anchor"], tool_label(len(c["tools"]))))
        lines += ["", "</details>"]
        blocks.append("\n".join(lines))

    rows = []
    for i in range(0, len(cells), 2):
        tds = "".join('<td align="center">%s</td>' % c for c in cells[i:i + 2])
        rows.append("<tr>" + tds + "</tr>")
    table = '<table align="center">\n' + "\n".join(rows) + "\n</table>"

    total = "{:,}".format(payload["total"])
    intro = "**%d domains \u00b7 %d sections \u00b7 %s tools.** Click a colored domain badge to jump in, or expand a domain to see all its sections." % (
        len(payload["masters"]), len(payload["categories"]), total)

    return "\n".join([START, intro, "", table, "", "\n\n".join(blocks), END])


def fix_header_badges(text):
    """Point the README header badges at our own files in site/img/."""
    for old, name in HEADER_REPLACEMENTS:
        text = text.replace(old, BADGE_BASE + name)
    return HEADER_TOOLS_RE.sub(BADGE_BASE + HEADER_TOOLS_SVG, text)


def build_badges(payload):
    """Return {filename: svg} for every badge in site/img/."""
    out = {}
    for order, name, count, color, _emoji, _cats in _domain_stats(payload):
        label = "%d \u00b7 %s" % (order, name)
        out[badge_key(order, count)] = badge_svg(label, tool_label(count), color)
    for fname, (label, message, color) in HEADER_BADGES.items():
        out[fname] = badge_svg(label, message, color, style="flat")
    out[HEADER_TOOLS_SVG] = badge_svg("tools", "{:,}".format(payload["total"]), "007ec6", style="flat")
    return out


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def _existing_badges():
    """Filenames of the generated *.svg badges currently in site/img/."""
    if not os.path.isdir(IMG_DIR):
        return []
    return sorted(f for f in os.listdir(IMG_DIR) if f.endswith(".svg"))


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
    new_text = replace_index(fix_header_badges(text), block)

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
    if SHIELDS_HOST_RE.search(new_text):
        print("ERROR: README.md still references img.shields.io \u2014 replace it with a self-hosted badge in site/img/",
              file=sys.stderr)
        sys.exit(1)

    badges = build_badges(before)
    outdated = sorted(name for name, svg in badges.items() if _read(os.path.join(IMG_DIR, name)) != svg)
    stale = sorted(set(_existing_badges()) - set(badges))

    if check:
        if new_text != text:
            print("README.md badges/index are out of date \u2014 run: python site/build_index.py", file=sys.stderr)
            sys.exit(1)
        if outdated or stale:
            print("site/img badges are out of date (%s) \u2014 run: python site/build_index.py"
                  % ", ".join(outdated + stale), file=sys.stderr)
            sys.exit(1)
        print("README.md Index is up to date:", after["total"], "tools,", len(after["categories"]),
              "sections,", len(after["masters"]), "domains,", len(badges), "badges")
        return

    if new_text != text:
        open(README, "w", encoding="utf-8", newline="\n").write(new_text)
        print("README.md Index rebuilt:", after["total"], "tools,", len(after["categories"]),
              "sections,", len(after["masters"]), "domains")
        for m in after["masters"]:
            print("  %2d. %-48s %4d" % (m["order"], m["name"], m["count"]))
    else:
        print("README.md Index already up to date")
    if outdated:
        os.makedirs(IMG_DIR, exist_ok=True)
        for name in outdated:
            open(os.path.join(IMG_DIR, name), "w", encoding="utf-8", newline="\n").write(badges[name])
        print("Badges written:", ", ".join(outdated))
    for name in stale:
        os.remove(os.path.join(IMG_DIR, name))
        print("Removed stale badge:", name)
    if not outdated and not stale:
        print("Badges already up to date:", len(badges), "files in site/img")


if __name__ == "__main__":
    main()
