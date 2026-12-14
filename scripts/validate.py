#!/usr/bin/env python3
"""Validate the static site before it is allowed onto main.

Checks, all stdlib only so it runs on any runner:
  1. JSON parses for data/*.json
  2. index.html contains exactly one ld+json block and it parses
  3. ld+json Person.sameAs entries are 2xx when fetched (skipped with --offline)
  4. sitemap.xml is well-formed and every <loc> is reachable (skipped offline)
  5. robots.txt exists and references the sitemap
  6. no TODO(confirm) left in index.html (they belong in data files only)

Usage: python3 scripts/validate.py [--offline]
Exit code 0 = pass, 1 = fail.
"""
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

ROOT = __file__.rsplit("/scripts/", 1)[0]
OFFLINE = "--offline" in sys.argv
UA = {"User-Agent": "rickhh-site-validator/1.0 (+https://rickhh.github.io/)"}
fails = []


def ok(msg):
    print(f"  ok   {msg}")


def bad(msg):
    print(f"  FAIL {msg}")
    fails.append(msg)


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    r = urllib.request.urlopen(req, timeout=timeout)
    return r.getcode()


print("== data/*.json ==")
for name in ("profile.json", "publications.json"):
    try:
        json.load(open(f"{ROOT}/data/{name}", encoding="utf-8"))
        ok(name)
    except Exception as e:
        bad(f"{name}: {e}")

print("== index.html ld+json ==")
h = open(f"{ROOT}/index.html", encoding="utf-8").read()
blocks = re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', h)
if len(blocks) != 1:
    bad(f"expected 1 ld+json block, found {len(blocks)}")
else:
    try:
        d = json.loads(blocks[0])
        ok(f"parsed ({len(d.get('@graph', []))} nodes)")
        person = next((n for n in d["@graph"] if n.get("@type") == "Person"), None)
        if not person:
            bad("no Person node in @graph")
        elif OFFLINE:
            print(f"  skip sameAs check (offline): {person.get('sameAs')}")
        else:
            for u in person.get("sameAs", []):
                try:
                    c = fetch(u)
                    ok(f"sameAs {c} {u}")
                except Exception as e:
                    bad(f"sameAs {u}: {e}")
    except Exception as e:
        bad(f"ld+json does not parse: {e}")

print("== sitemap.xml ==")
try:
    tree = ET.parse(f"{ROOT}/sitemap.xml")
    locs = [e.text for e in tree.getroot().iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    ok(f"well-formed, {len(locs)} urls")
    if OFFLINE:
        print("  skip loc reachability (offline)")
    else:
        for u in locs:
            try:
                c = fetch(u)
                ok(f"loc {c} {u}")
            except Exception as e:
                bad(f"loc {u}: {e}")
except Exception as e:
    bad(f"sitemap.xml: {e}")

print("== robots.txt ==")
try:
    r = open(f"{ROOT}/robots.txt", encoding="utf-8").read()
    if "Sitemap:" in r and "sitemap.xml" in r:
        ok("references sitemap")
    else:
        bad("robots.txt does not reference sitemap.xml")
except Exception as e:
    bad(f"robots.txt: {e}")

print("== placeholder leak ==")
if "TODO(confirm)" in h:
    bad("TODO(confirm) found in index.html — belongs in data/*.json only")
else:
    ok("no TODO(confirm) in index.html")

print()
if fails:
    print(f"FAILED {len(fails)} check(s)")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("all checks passed")
