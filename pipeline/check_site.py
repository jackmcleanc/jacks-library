#!/usr/bin/env python3
"""Post-build checks for the idea-centred site. Exit code != 0 on any hard failure.

  python3 check_site.py --site path/to/quartz
"""
import argparse, collections, json, os, re, subprocess, sys, urllib.parse

ap = argparse.ArgumentParser()
ap.add_argument("--site", default=".")
ap.add_argument("--max-files", type=int, default=20000)
ap.add_argument("--skip-links", action="store_true")
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
pub, content = os.path.join(a.site, "public"), os.path.join(a.site, "content")
fails = []
def ok(msg): print("OK   ", msg)
def bad(msg): print("FAIL ", msg); fails.append(msg)

# 1. file count and size limits (Cloudflare Pages: 20,000 files, 25 MiB per file)
n, biggest = 0, 0
for r, _, fs in os.walk(pub):
    for f in fs:
        n += 1; biggest = max(biggest, os.path.getsize(os.path.join(r, f)))
(ok if n < a.max_files else bad)("file count %d (limit %d)" % (n, a.max_files))
(ok if biggest < 25 * 1024 * 1024 else bad)("largest file %.1f MB (limit 25)" % (biggest / 1e6))

# 2. excluded-name grep (public HTML + source content, which includes frontmatter 'Source:' lines)
pats = os.path.join(HERE, "excluded_name_patterns.txt")
if not os.path.exists(pats):
    pats = os.path.join(HERE, "examples", "excluded-name-patterns.example.txt")
for label, path in (("public/", pub), ("content/", content)):
    r = subprocess.run(["rg", "-i", "-F", "-c", "-f", pats, path], capture_output=True, text=True)
    hits = [l for l in r.stdout.splitlines() if l]
    (ok if not hits else bad)("excluded-name grep in %s: %d files with hits" % (label, len(hits)))
    if hits: print("      e.g.", hits[:5])

# 3. graph / content index: no PERSON/SOURCE hubs, no links to them
ci = json.load(open(os.path.join(pub, "static", "contentIndex.json")))
hidden = [k for k, v in ci.items() if k.startswith(("People/", "Sources/")) or v.get("hubClass") in ("person", "source")]
(ok if not hidden else bad)("contentIndex has %d person/source hub entries (%d entries total)" % (len(hidden), len(ci)))
badl = sum(1 for v in ci.values() for l in v["links"] if l.startswith(("People/", "Sources/")))
(ok if badl == 0 else bad)("contentIndex links to person/source hubs: %d" % badl)
ideas = {k: v for k, v in ci.items() if v.get("hubClass") == "idea"}
edges = sum(1 for v in ideas.values() for l in v["links"] if l in ideas)
connected = {k for k, v in ideas.items() if v["count"] >= 3 and any(l in ideas for l in v["links"])} | \
            {l for k, v in ideas.items() if v["count"] >= 3 for l in v["links"] if l in ideas and ideas[l]["count"] >= 3}
(ok if len(ideas) > 0 and edges > 0 else bad)("idea hubs in graph data: %d (global graph shows %d connected, %d idea->idea edges)" % (len(ideas), len(connected), edges))
note_idea_links = sum(1 for v in ci.values() if v.get("hubClass") is None for l in v["links"] if l in ideas)
ok("note -> idea links kept in graph data: %d" % note_idea_links)
# 4. public output has no old Tags hub folder and no tag listing of people/sources
(ok if not os.path.isdir(os.path.join(pub, "Tags")) else bad)("no legacy Tags/ pages in output")
idx = open(os.path.join(pub, "index.html"), encoding="utf-8").read()
for w in ("Sources/", "People/"):
    (ok if ('href="./%s' % w) not in idx and ("/%s" % w) not in idx else bad)("home page does not link to %s" % w)
(ok if "Ideas/" in idx else bad)("home page links to ideas")

# 5. internal link check on a sample + all People/Sources/Ideas pages
if not a.skip_links:
    missing = collections.Counter(); checked = 0
    href_re = re.compile(r'href="([^"#?]+)(?:#[^"]*)?"')
    for r, _, fs in os.walk(pub):
        for f in fs:
            if not f.endswith(".html"): continue
            base = os.path.relpath(os.path.join(r, f), pub)
            t = open(os.path.join(r, f), encoding="utf-8", errors="replace").read()
            for h in href_re.findall(t):
                if re.match(r"^[a-z]+:", h) or h.startswith("//"): continue
                p = os.path.normpath(os.path.join(os.path.dirname(base), urllib.parse.unquote(h)))
                checked += 1
                if not (os.path.exists(os.path.join(pub, p)) or os.path.exists(os.path.join(pub, p + ".html")) or os.path.exists(os.path.join(pub, p, "index.html"))):
                    missing[(os.path.relpath(p))] += 1
    print("      internal links checked: %d, distinct missing targets: %d" % (checked, len(missing)))
    if len(missing) > 20: bad("too many missing link targets (%d): %s" % (len(missing), list(missing)[:5]))
    else:
        ok("missing link targets: %d %s" % (len(missing), list(missing)[:5]))
print("RESULT:", "FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
