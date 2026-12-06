#!/usr/bin/env python3
"""Restructure a filtered vault into an idea-centred Quartz content tree.

  python3 restructure.py --in path/to/filtered-content --site path/to/quartz

Reads  : <in>/  (filtered vault: notes + Tags/ hub notes). Never modified.
Writes : <site>/content/  (rebuilt from scratch), pipeline/hub_classes.json, pipeline/restructure_report.md

What it does
  1. classifies every Tags/ hub as IDEA / PERSON / SOURCE        (hubs.py, people.txt, hub_overrides.json)
  2. moves hubs:  IDEA -> Ideas/, PERSON -> People/, SOURCE -> Sources/  (wikilinks resolve by name, so nothing breaks)
  3. computes idea co-occurrence (notes tagged with both) -> `related:` frontmatter on idea hubs (graph edges)
  4. in every note, moves leading person/source tag lines into a collapsed 'Source & people' callout at the bottom
  5. writes Ideas/index.md (all ideas) and index.md (home: top ideas by note count)
"""
import argparse, collections, json, math, os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hubs import load_hubs, classify_all, index_notes  # noqa: E402
import hubs as hubs_mod  # noqa: E402

LINK_RE = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|[^\]]*)?\]\]")
TAGLINE_RE = re.compile(r"^(?:\[\[[^\]]+\]\]\s*)+$")
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)
SKIP_SOURCES = {"", "n/a", "na", "me", "none"}
FOLDER = {"IDEA": "Ideas", "PERSON": "People", "SOURCE": "Sources"}
TOP_HOME, MORE_HOME, MIN_REL_SHARED, MAX_RELATED = 30, 60, 3, 6
ACRONYMS = {"eu","us","uk","ai","nhs","nato","gdp","iq","r&d","cfd","bom","dc","ccc","roc","smr","ofgem","desnz","neso","doge","ooda","covid","mp","fb"}

WL_RE = re.compile(r"(?<!!)\[\[([^\]\|#]+)(#[^\]\|]*)?(?:\|([^\]]*))?\]\]")

def qualify(text, hub_path, note_names=None):
    """[[economics]] / [[Economics]] -> [[Ideas/economics|economics]]. Quartz resolves wikilinks case-sensitively
    and gives up when a note and a hub share a name, so every link to a hub is path-qualified."""
    def rep(m):
        hp = hub_path.get(nk(m.group(1).strip()))
        if not hp:
            actual = (note_names or {}).get(nk(m.group(1).strip()))
            if actual and actual != m.group(1).strip():     # same note, different apostrophe/case in the link text
                disp = m.group(3) if m.group(3) is not None else m.group(1).strip()
                return "[[%s%s|%s]]" % (actual, m.group(2) or "", disp)
            return m.group(0)
        disp = m.group(3) if m.group(3) is not None else m.group(1).strip()
        return "[[%s%s|%s]]" % (hp, m.group(2) or "", disp)
    return WL_RE.sub(rep, text)

def nk(s):
    """Lookup key for hub names: curly apostrophes -> straight, lower-case (the vault mixes both)."""
    return s.replace("\u2019", "'").replace("\u2018", "'").lower()

def md_escape(s):
    return re.sub(r"([\\*_\[\]<>`])", r"\\\1", s)

def jstr(s):
    return json.dumps(s, ensure_ascii=False)

def cap(s):
    """Display name for a hub: sentence case, known acronyms upper-cased."""
    words = s.split(" ")
    words = [w.upper() if w.lower() in ACRONYMS else w for w in words]
    t = " ".join(words)
    return t[:1].upper() + t[1:]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--site", required=True)
    ap.add_argument("--hubs-dir", default="Tags")
    a = ap.parse_args()
    t0 = time.time()
    src, out = a.src, os.path.join(a.site, "content")

    # ---- 1. classify hubs ---------------------------------------------------------------
    hubs = load_hubs(src, a.hubs_dir)
    def _cfg(*names):
        for n in names:
            p = os.path.join(HERE, n)
            if os.path.exists(p):
                return p
        return names[-1]
    classes = classify_all(
        hubs,
        _cfg("hub_overrides.json", "examples/hub_overrides.example.json"),
        _cfg("people.txt", "examples/people.example.txt"),
    )
    hub_by_lower = {nk(h["name"]): h for h in hubs}
    cls_of = {nk(k): v["cls"] for k, v in classes.items()}
    hub_path = {nk(k): "%s/%s" % (FOLDER[v["cls"]], k) for k, v in classes.items()}
    json.dump(dict(sorted(classes.items(), key=lambda kv: (kv[1]["cls"], -kv[1]["count"], kv[0]))),
              open(os.path.join(HERE, "hub_classes.json"), "w"), indent=1, ensure_ascii=False)

    # ---- fresh output tree ----------------------------------------------------------------
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    base_paths, _ = index_notes(src, a.hubs_dir)
    note_names = {k: os.path.basename(v[0])[:-3] for k, v in base_paths.items() if len(v) == 1}
    # ---- 2/3/4. notes: copy + rewrite; collect idea co-occurrence ------------------------------
    note_ideas = []                       # per note: set of idea-hub names (lower)
    n_notes = n_rewritten = 0
    skipped_top = {"Home.md"}             # old vault dashboard (folder + people tag lists); replaced by index.md
    for root, dirs, files in os.walk(src):
        rel_root = os.path.relpath(root, src)
        if rel_root == a.hubs_dir or rel_root.startswith(a.hubs_dir + os.sep):
            dirs[:] = []; continue
        os.makedirs(os.path.join(out, rel_root), exist_ok=True)
        for f in files:
            sp, dp = os.path.join(root, f), os.path.normpath(os.path.join(out, rel_root, f))
            if rel_root == "." and f in skipped_top:
                continue
            if not f.endswith(".md"):
                shutil.copy2(sp, dp); continue
            text = open(sp, encoding="utf-8").read()
            if rel_root == "." and f == "index.md":
                continue                  # regenerated below
            n_notes += 1
            new, ideas = rewrite_note(text, cls_of, hub_path, note_names)
            note_ideas.append(ideas)
            if new != text:
                n_rewritten += 1
                open(dp, "w", encoding="utf-8").write(new)
                shutil.copystat(sp, dp)
            else:
                shutil.copy2(sp, dp)

    # co-occurrence among idea hubs
    idea_n = {nk(h["name"]): h["n"] for h in hubs if classes[h["name"]]["cls"] == "IDEA"}
    pair = collections.Counter()
    for ideas in note_ideas:
        s = sorted(ideas)
        for i in range(len(s)):
            for j in range(i + 1, len(s)):
                pair[(s[i], s[j])] += 1
    neigh = collections.defaultdict(list)
    for (x, y), sh in pair.items():
        if sh < MIN_REL_SHARED: continue
        score = sh / math.sqrt(max(idea_n.get(x, 1), 1) * max(idea_n.get(y, 1), 1))
        neigh[x].append((score, y)); neigh[y].append((score, x))
    related = {h: [hub_by_lower[o]["name"] for _, o in sorted(v, reverse=True)[:MAX_RELATED]] for h, v in neigh.items()}

    # ---- hubs -----------------------------------------------------------------------------
    def note_link(name):
        """Plain [[name]] when unambiguous; path-qualified when several notes share the name or a hub does."""
        ps = sorted(base_paths.get(nk(name), []))
        if len(ps) == 1 and nk(name) not in hub_path:
            return "[[%s]]" % name
        if ps:
            return "[[%s|%s]]" % (ps[0][:-3].replace(os.sep, "/"), name)
        return "[[%s]]" % name
    for h in hubs:
        cls = classes[h["name"]]["cls"]
        d = os.path.join(out, FOLDER[cls]); os.makedirs(d, exist_ok=True)
        links = sorted({l for l in h["links"]}, key=str.lower)
        fm = ["---", "title: " + jstr(cap(h["name"])), "Source:", "hubclass: " + cls.lower(), "notecount: %d" % h["n"]]
        if cls == "IDEA":
            rel = related.get(nk(h["name"]), [])
            fm.append("related: [" + ", ".join(jstr(r) for r in rel) + "]")
            body = ["", "%d notes" % h["n"], ""]
            if rel:
                body += ["**Related ideas:** " + " · ".join("[[Ideas/%s|%s]]" % (r, cap(r)) for r in rel), ""]
            body += ["## Notes", ""] + ["- " + note_link(l) for l in links]
        else:
            body = ["", "# " + h["name"], "", "%d notes" % h["n"], ""] + ["- " + note_link(l) for l in links]
        fm.append("---")
        open(os.path.join(d, h["name"] + ".md"), "w", encoding="utf-8").write("\n".join(fm + body) + "\n")

    # ---- Ideas/index.md + index.md ---------------------------------------------------------
    descr_path = os.path.join(HERE, "descriptions.json")
    if not os.path.exists(descr_path):
        descr_path = os.path.join(HERE, "examples", "descriptions.example.json")
    descr = {k.lower(): v for k, v in json.load(open(descr_path)).items() if not k.startswith("_")} if os.path.exists(descr_path) else {}
    ideas = sorted([h for h in hubs if classes[h["name"]]["cls"] == "IDEA"], key=lambda h: (-h["n"], h["name"].lower()))
    def link(h): return "[[Ideas/%s|%s]]" % (h["name"], cap(h["name"]))
    big = [h for h in ideas if h["n"] >= 3]
    az = sorted(big, key=lambda h: h["name"].lower())
    idx = ["---", "title: Ideas", "nolist: true", "---", "",
           "Every idea in the library, biggest first, then A–Z. Each idea page lists its notes and links to related ideas.", "",
           "## By number of notes", ""]
    idx += ["- %s (%d)" % (link(h), h["n"]) for h in big]
    idx += ["", "## A–Z", ""]
    letter = None
    for h in az:
        L = h["name"][:1].upper()
        L = L if L.isalpha() else "#"
        if L != letter:
            letter = L; idx += ["", "### " + L, ""]
        idx.append("- %s (%d)" % (link(h), h["n"]))
    small = [h for h in ideas if h["n"] < 3]
    if small:
        idx += ["", "## Small ideas (1–2 notes)", ""] + ["- " + link(h) for h in sorted(small, key=lambda h: h["name"].lower())]
    open(os.path.join(out, "Ideas", "index.md"), "w", encoding="utf-8").write("\n".join(idx) + "\n")

    top, more = ideas[:TOP_HOME], ideas[TOP_HOME:TOP_HOME + MORE_HOME]
    home = ["---", "title: Jack's Library", "---", "",
            "A library of ideas. Start from a topic; every idea gathers the notes about it, wherever they came from.", "",
            "## Main ideas", ""]
    for h in top:
        d = descr.get(nk(h["name"]))
        home.append("- **%s** (%d notes)%s" % (link(h), h["n"], " — " + d if d else ""))
    home += ["", "## Browse all ideas", "", " · ".join("[[Ideas/%s|%s]]" % (h["name"], cap(h["name"])) for h in more),
             "", "**[[Ideas/index|All %d ideas →]]**" % len(ideas), ""]
    open(os.path.join(out, "index.md"), "w", encoding="utf-8").write("\n".join(home))

    # ---- report ----------------------------------------------------------------------------
    cnt = collections.Counter(v["cls"] for v in classes.values())
    dropped = sum(h["dropped"] for h in hubs)
    rep = ["# restructure report", "", "input: %s" % src, "hub list entries dropped (note not in vault): %d" % dropped, "empty hubs skipped (all entries dangling): %d" % len(hubs_mod.EMPTY_HUBS), "notes processed: %d (rewritten: %d)" % (n_notes, n_rewritten),
           "hubs: %s" % dict(cnt), "idea hubs with related edges: %d" % len(related), "seconds: %.1f" % (time.time() - t0), ""]
    for c in ("IDEA", "PERSON", "SOURCE"):
        names = sorted([k for k, v in classes.items() if v["cls"] == c], key=lambda k: -classes[k]["count"])
        rep += ["## %s (%d) top 40" % (c, len(names)), ", ".join("%s (%d)" % (k, classes[k]["count"]) for k in names[:40]), ""]
    rep += ["## Review queue: hubs classified only by heuristic and with 5+ notes (check these after a re-sync)", ""]
    for k, v in sorted(classes.items(), key=lambda kv: -kv[1]["count"]):
        if v["count"] >= 5 and v["cls"] != "IDEA" and v["reason"].startswith("name found"):
            rep.append("- %s -> %s (%d) [%s]" % (k, v["cls"], v["count"], v["reason"]))
    open(os.path.join(HERE, "restructure_report.md"), "w").write("\n".join(rep) + "\n")
    print("hubs", dict(cnt), "| notes", n_notes, "rewritten", n_rewritten, "| %.1fs" % (time.time() - t0))

def rewrite_note(text, cls_of, hub_path, note_names):
    """Return (new_text, set_of_idea_hub_names_linked_anywhere_in_note)."""
    m = FM_RE.match(text)
    fm, body = (text[:m.end()], text[m.end():]) if m else ("", text)
    src_m = re.search(r"^Source:[ \t]*(.*)$", fm, re.M)
    source = src_m.group(1).strip().strip("'\"") if src_m else ""
    ideas = set()
    for l in LINK_RE.findall(body):
        k = nk(l.strip())
        if cls_of.get(k) == "IDEA":
            ideas.add(k)
    lines = body.split("\n")
    i, keep, moved = 0, [], []
    while i < len(lines) and TAGLINE_RE.match(lines[i].strip()):
        names = [n.strip() for n in LINK_RE.findall(lines[i])]
        mv = [n for n in names if cls_of.get(nk(n)) in ("PERSON", "SOURCE")]
        if len(mv) == len(names):
            moved += mv
        elif mv:                                   # mixed line: split
            keep.append(" ".join("[[%s]]" % n for n in names if n not in mv)); moved += mv
        else:
            keep.append(lines[i])
        i += 1
    if not moved and source.lower() in SKIP_SOURCES:
        return fm + qualify(body, hub_path, note_names), ideas
    rest = lines[i:]
    new_body = "\n".join(keep + rest) if moved else body
    callout = []
    if moved or source.lower() not in SKIP_SOURCES:
        callout = ["", "", "> [!sources]- Source & people"]
        if source.lower() not in SKIP_SOURCES:
            callout += ["> Source: " + md_escape(source)]
        if moved:
            if source.lower() not in SKIP_SOURCES: callout += [">"]
            seen, uniq = set(), []
            for n in moved:
                if nk(n) not in seen: seen.add(nk(n)); uniq.append(n)
            callout += ["> " + " · ".join("[[%s]]" % n for n in uniq)]
    return fm + qualify(new_body.rstrip("\n") + "\n" + "\n".join(callout) + "\n", hub_path, note_names), ideas

if __name__ == "__main__":
    main()
