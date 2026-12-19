#!/usr/bin/env python3
"""Check every tool link in README.md and write a dead-link report (Markdown).

Usage:
    python scripts/check_links.py [--output dead-links.md] [--workers 32]

Exit code is always 0; when dead links are found they are written to the
--output file (default: dead-links.md). When everything is fine the output
file is removed so the workflow knows not to open an issue.

HTTP 401/403/429/999 responses are treated as bot-blocked (alive) rather than
dead, and every failing URL is retried with a second user agent and finally
with a HEAD request before it is reported.
"""
import argparse
import os
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import requests
except Exception:  # pragma: no cover - requests missing on some runners
    requests = None

ENTRY_RE = re.compile(r"^\s*[-*+]\s+\[([^\]]+)\]\((https?://[^)\s]+)\)")
HEADING_RE = re.compile(r"^(#{2,4})\s+(.*?)\s*$")
SKIP_SECTIONS = {
    "features", "index", "contributing", "license", "licensing", "acknowledgments",
    "acknowledgements", "new categories", "table of contents", "roadmap",
    "contributors", "sponsors",
}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
HEADERS_ALT = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
BLOCKED_CODES = (401, 403, 429, 999)


def normalize_heading(title):
    t = title.strip().lower()
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _request(method, url, headers, timeout):
    if requests is not None:
        r = requests.request(method, url, headers=headers, timeout=timeout, allow_redirects=True, stream=True)
        code = r.status_code
        r.close()
        return code
    import urllib.request
    import urllib.error
    req = urllib.request.Request(url, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(64)
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


def check(url, timeout=15):
    last = ""
    attempts = [("GET", HEADERS), ("GET", HEADERS_ALT), ("HEAD", HEADERS)]
    for method, headers in attempts:
        try:
            code = _request(method, url, headers, timeout)
            if 200 <= code < 400:
                return {"status": code, "state": "ok"}
            if code in BLOCKED_CODES:
                return {"status": code, "state": "blocked"}
            last = str(code)
        except Exception as exc:
            last = type(exc).__name__
    return {"status": last, "state": "dead", "error": last}


def collect_entries(lines):
    entries, seen = [], set()
    h2 = h3 = h4 = ""
    skipping = False
    for line in lines:
        h = HEADING_RE.match(line)
        if h:
            level, title = len(h.group(1)), h.group(2).strip()
            if level == 2:
                h2, h3, h4 = title, "", ""
                skipping = normalize_heading(title) in SKIP_SECTIONS
            elif level == 3:
                h3, h4 = title, ""
            elif level == 4:
                h4 = title
            continue
        if skipping or not h2:
            continue
        m = ENTRY_RE.match(line)
        if not m:
            continue
        url = m.group(2).strip()
        key = url.rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        parts = []
        for part in (h2, h3, h4):
            if part and part not in parts:
                parts.append(part)
        entries.append({"name": m.group(1).strip(), "url": url, "category": " › ".join(parts)})
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="dead-links.md")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--timeout", type=int, default=15)
    args = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    lines = open(os.path.join(root, "README.md"), encoding="utf-8").read().splitlines()
    entries = collect_entries(lines)
    results = {}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(check, e["url"], args.timeout): e["url"] for e in entries}
        for fut in as_completed(futs):
            results[futs[fut]] = fut.result()
    dead = [e for e in entries if results[e["url"]]["state"] == "dead"]
    blocked = [e for e in entries if results[e["url"]]["state"] == "blocked"]
    print("checked", len(entries), "links | dead:", len(dead), "| bot-blocked:", len(blocked))
    out = os.path.join(root, args.output)
    if not dead:
        if os.path.exists(out):
            os.remove(out)
        print("No dead links found.")
        return 0
    rows = ["## Dead or unreachable links", "", "| Category | Tool | URL | Result |", "| --- | --- | --- | --- |"]
    for e in sorted(dead, key=lambda x: (x["category"], x["name"].lower())):
        res = results[e["url"]]
        detail = ("HTTP " + res["status"]) if str(res["status"]).isdigit() and res["status"] != "0" else ("connection error (" + res.get("error", "unknown") + ")")
        rows.append("| " + e["category"] + " | " + e["name"].replace("|", "/") + " | " + e["url"] + " | " + detail + " |")
    text = "Automated link check: " + str(len(dead)) + " of " + str(len(entries)) + " links failed. Bot-protected links (401/403/429/999) are not listed.\n\n" + "\n".join(rows) + "\n"
    open(out, "w", encoding="utf-8", newline="\n").write(text)
    print("report written to", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
