#!/usr/bin/env python3
"""Every link a person can click that goes to depz.ai carries utm tags (owner decision 2026-12-11:
the direct page URL + utm_source/utm_medium/utm_campaign, no redirects, no depz.ai/r/ short links).

Every tracked text file is scanned for ``https://depz.ai...``; each URL must carry the three tags
(lowercase [a-z0-9-]) and be one of CAMPAIGNS, or match ``EXEMPT`` below (embedded images: not
links). ``ci/site_links.json`` lists every tagged link (file, url, utm_*) and must be exactly what the
scan finds. LICENSE and this script and its table are not scanned.

    python ci/check_site_links.py          # check (exit 1 on a difference)
    python ci/check_site_links.py --write  # rewrite ci/site_links.json
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "ci" / "site_links.json"
CAMPAIGNS = {"sensor-sdk", "sensor-viewer"}
NOT_SCANNED = re.compile(r"(^|/)(LICENSE[^/]*|NOTICE[^/]*)$|^ci/(check_site_links\.py|site_links\.json)$")
# (url regex, reason): not tagged on purpose.
EXEMPT = [
    (r"https://depz\.ai/examples/[A-Za-z0-9_.-]+\.(webp|png|jpe?g|gif)", "embedded images of the site (not links)"),
]
URL = re.compile(r"https?://(?:www\.|sensor-viewer\.)?depz\.ai(?:[/?#][^\s\"'<>)\]`\\]*)?")
VALUE = re.compile(r"^[a-z0-9-]+$")


def found() -> tuple[list[dict], list[str]]:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    links, problems = [], []
    for path in filter(None, files):
        if NOT_SCANNED.search(path) or not (ROOT / path).is_file():
            continue
        try:
            text = (ROOT / path).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for m in URL.finditer(text):
            url = html.unescape(m.group(0)).rstrip(".,;")
            if any(re.fullmatch(rx, url) for rx, _ in EXEMPT):
                continue
            parts = urlsplit(url)
            q = parse_qs(parts.query)
            miss = [k for k in ("utm_source", "utm_medium", "utm_campaign") if len(q.get(k, [])) != 1]
            bad = [k for k, v in q.items() if k.startswith("utm_") and not all(VALUE.match(x) for x in v)]
            if (parts.scheme != "https" or parts.netloc not in ("depz.ai", "sensor-viewer.depz.ai") or miss or bad
                    or parts.path.startswith("/r/") or (not miss and q["utm_campaign"][0] not in CAMPAIGNS)):
                problems.append(f"{path}: {url}: untagged, wrong host/campaign or a /r/ short link ({miss or bad or ''})")
                continue
            links.append({"file": path, "url": url, "utm_source": q["utm_source"][0], "utm_medium": q["utm_medium"][0],
                          "utm_campaign": q["utm_campaign"][0], "utm_content": q.get("utm_content", [""])[0]})
    links.sort(key=lambda d: (d["file"], d["url"]))
    return links, problems


def table() -> dict:
    return {"about": "Every human-clickable link to depz.ai in this repository, tagged (ci/check_site_links.py writes and "
                     "checks it; direct page URLs, no redirects). utm_source: github (READMEs) or examples (code comments); "
                     "utm_medium: readme or docs; utm_campaign: the product.",
            "exempt": [{"urls": rx, "reason": r} for rx, r in EXEMPT], "links": found()[0]}


def main(argv: list[str]) -> int:
    problems = found()[1]
    if "--write" in argv:
        TABLE.write_text(json.dumps(table(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    elif not TABLE.is_file() or json.loads(TABLE.read_text(encoding="utf-8")) != table():
        problems.append("ci/site_links.json is not what the scan finds: python ci/check_site_links.py --write")
    for p in problems:
        print(p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
