#!/usr/bin/env python3
"""Build site/tools-data.js from the repository README.md.

Usage:
    python site/build_catalogue.py

Parses the README into:
  * master domains (the numbered groups in the "## Index" section),
  * sections (## / ### / #### headings that contain entries),
  * tool entries of the form "- [Name](https://url) - Description".

Writes the JavaScript data file consumed by site/script.js (works from
file:// and static hosts like GitHub Pages).
"""
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
OUT = os.path.join(ROOT, "site", "tools-data.js")

# Headings whose content is meta information, not a tool section.
SKIP_SECTIONS = {
    "features", "index", "contributing", "license", "licensing",
    "acknowledgments", "acknowledgements", "new categories",
    "table of contents", "roadmap", "contributors", "sponsors",
}

HEADING_RE = re.compile(r"^(#{1,4})\s+(.*?)\s*$")
MASTER_RE = re.compile(r"^#{4}\s+(\d+)\.\s+(.*?)\s*$")
SUMMARY_RE = re.compile(r"<summary>.*?<b>\s*(\d+)\.\s*(.*?)\s*</b>", re.I)
INDEX_LINK_RE = re.compile(r"^\s*-\s+\[((?:\[[^\]]*\]|[^\]])+)\]\(#([^)]+)\)")
ENTRY_RE = re.compile(r"^\s*[-*+]\s+\[([^\]]+)\]\((https?://[^)\s]+)\)\s*(?:[-–—:]\s*)?(.*)$")

SPECIAL_NAMES = {
    "url's": "Domain / IP / DNS",
    "throwaway contact/temporary contact": "Throwaway Contact / Temporary Contact",
    "youtube": "YouTube",
    "linkedin": "LinkedIn",
    "tiktok": "TikTok",
    "onlyfans": "OnlyFans",
    "extremist / far-right": "Extremist / Far-Right",
    "[can] corporation": "[CAN] Corporation",
    "police / le / fed": "Police / LE / Fed",
    "whois": "Whois",
    "iot": "IoT",
    "dork": "Dorking",
}

ACRONYMS = {
    "ai": "AI", "osint": "OSINT", "ip": "IP", "dns": "DNS", "cse": "CSE", "iot": "IoT",
    "id": "ID", "vin": "VIN", "can": "CAN", "le": "LE", "fed": "Fed", "uk": "UK",
    "us": "US", "usa": "USA", "tv": "TV", "url": "URL", "pdf": "PDF", "sms": "SMS",
    "api": "API", "seo": "SEO", "gps": "GPS", "atm": "ATM", "llm": "LLM", "ml": "ML",
    "llms": "LLMs", "urls": "URLs",
}


def normalize_heading(title):
    """Lowercase ASCII-ish key used for skip checks and lookups."""
    t = title.strip().lower()
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def github_slug(title):
    """GitHub-style anchor slug for a markdown heading."""
    t = title.strip().lower()
    t = re.sub(r"[^\w\- ]", "", t, flags=re.UNICODE)
    return t.replace(" ", "-")


def display_category(heading):
    raw = heading.strip()
    key = raw.lower()
    if key in SPECIAL_NAMES:
        return SPECIAL_NAMES[key]
    if not raw:
        return raw
    if raw.isupper() or raw.islower():
        words = re.split(r"(\s+|[\/()&])", raw)
        out = []
        for w in words:
            low = w.lower()
            if low in ACRONYMS:
                out.append(ACRONYMS[low])
            elif w.strip() and w not in "/()&" and not w.isspace():
                out.append(w.capitalize())
            else:
                out.append(w)
        return "".join(out)
    return raw


def clean_description(desc):
    text = desc.strip()
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[*_]{1,3}", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = text.rstrip(" -–—")
    if text and not text.endswith((".", "!", "?", ")")):
        text += "."
    return text


def parse_masters(lines):
    """Parse the ## Index section into (masters, anchor->master) maps.

    Supports both the classic layout (#### N. Title followed by nested links)
    and the compact collapsible layout (HTML details/summary blocks with
    "<summary>... <b>N. Title</b> ...</summary>" followed by section links).
    """
    masters = {}
    anchor_master = {}
    in_index = False
    current = None
    for line in lines:
        h = HEADING_RE.match(line)
        if h:
            level, title = len(h.group(1)), h.group(2).strip()
            if level == 2:
                in_index = normalize_heading(title) == "index"
                current = None
                continue
        if not in_index:
            continue
        m = MASTER_RE.match(line) or SUMMARY_RE.search(line)
        if m:
            current = {"name": m.group(2).strip(), "order": int(m.group(1))}
            masters[current["order"]] = current
            continue
        lk = INDEX_LINK_RE.match(line)
        if lk and current is not None:
            anchor_master[lk.group(2).strip().lower()] = current["name"]
    ordered = [masters[k] for k in sorted(masters)]
    return ordered, anchor_master


class Node:
    def __init__(self, level, title, line_no):
        self.level = level
        self.title = title
        self.line_no = line_no
        self.entries = []
        self.children = []


def parse_readme(text, warn=True):
    lines = text.splitlines()
    ordered_masters, anchor_master = parse_masters(lines)

    # Pass 1: build a heading tree from the content sections.
    roots = []
    stack = []
    skipping = False
    for i, line in enumerate(lines):
        h = HEADING_RE.match(line)
        if h:
            level, title = len(h.group(1)), h.group(2).strip()
            if level == 1:
                continue
            if level == 2:
                stack = []
                skipping = normalize_heading(title) in SKIP_SECTIONS
                if skipping:
                    continue
            if skipping:
                continue
            node = Node(level, title, i)
            while stack and stack[-1].level >= level:
                stack.pop()
            if stack:
                stack[-1].children.append(node)
            else:
                roots.append(node)
            stack.append(node)
            continue
        if skipping:
            continue
        e = ENTRY_RE.match(line)
        if e and stack:
            stack[-1].entries.append({
                "name": e.group(1).strip(),
                "url": e.group(2).strip(),
                "desc": clean_description(e.group(3)),
            })

    def master_for(node, ancestors):
        for n in reversed(ancestors + [node]):
            slug = github_slug(n.title).lower()
            if slug in anchor_master:
                return anchor_master[slug]
        return "Other"

    sections = []
    seen_sections = set()

    def add_section(title, master, entries, anchor_title=None, top_title=None):
        if not entries:
            return
        name = display_category(title)
        if name in seen_sections:
            name = (master + " — " + name) if master and master != "Other" else name + " (2)"
        seen_sections.add(name)
        anchor_title = anchor_title or title
        sections.append({
            "name": name,
            "master": master,
            "anchor": github_slug(anchor_title),
            "top": github_slug(top_title or anchor_title),
            "tools": list(entries),
        })

    def walk(node, ancestors, top_title=None):
        master = master_for(node, ancestors)
        top = top_title or node.title
        children = node.children
        if not children:
            add_section(node.title, master, node.entries, node.title, top)
            return
        # Direct entries on a parent heading (e.g. ## Social Media + ### OnlyFans).
        if node.entries:
            add_section(node.title, master, node.entries, node.title, top)
        # Collapse a lone subsection (no children of its own) into the H2 name.
        if node.level == 2 and not node.entries and len(children) == 1 and not children[0].children:
            child = children[0]
            add_section(node.title, master_for(child, ancestors + [node]), child.entries, node.title, top)
            return
        for child in children:
            walk(child, ancestors + [node], top)

    for root in roots:
        walk(root, [], None)

    masters_payload = [{"name": m["name"], "order": m["order"], "count": 0} for m in ordered_masters]
    master_index = {m["name"]: m for m in masters_payload}
    categories = []
    total = 0
    seen_urls = {}
    for sec in sections:
        tools = []
        for t in sec["tools"]:
            key = re.sub(r"^https?://(www\.)?", "", t["url"].lower()).split("#")[0].rstrip("/")
            if key in seen_urls:
                if warn:
                    print("WARNING duplicate url:", t["url"], "in", sec["name"], "(already in", seen_urls[key] + ")")
                continue
            seen_urls[key] = sec["name"]
            host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", t["url"]).split("/")[0])
            tools.append({"name": t["name"], "url": t["url"], "desc": t["desc"], "host": host})
        if not tools:
            continue
        master = sec["master"]
        if master not in master_index:
            master_index[master] = {"name": master, "order": 999, "count": 0}
            masters_payload.append(master_index[master])
            if warn and master == "Other":
                print("WARNING section without master domain:", sec["name"])
        master_index[master]["count"] += len(tools)
        total += len(tools)
        categories.append({
            "name": sec["name"],
            "master": master,
            "anchor": sec["anchor"],
            "top": sec["top"],
            "tools": tools,
        })

    masters_payload = [m for m in masters_payload if m["count"] > 0]
    payload = {
        "source": "README.md",
        "total": total,
        "masters": masters_payload,
        "categories": categories,
    }
    return payload


def build(verbose=True):
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    payload = parse_readme(text, warn=verbose)
    js = "/* Generated by site/build_catalogue.py from README.md. Do not edit by hand. */\n"
    js += "window.OSINT_CATALOGUE = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(js)
    if verbose:
        print("domains:", len(payload["masters"]), "sections:", len(payload["categories"]),
              "tools:", payload["total"], "->", os.path.relpath(OUT, ROOT), len(js), "bytes")
        for m in payload["masters"]:
            print("  %2d. %-48s %4d" % (m["order"], m["name"], m["count"]))
    return payload


if __name__ == "__main__":
    p = build()
    if p["total"] == 0:
        print("ERROR: no tools parsed from README.md", file=sys.stderr)
        sys.exit(1)
