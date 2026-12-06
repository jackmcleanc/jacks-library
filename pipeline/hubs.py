"""Hub discovery + classification (IDEA / PERSON / SOURCE) for a Quartz-bound Obsidian vault.

Usage (library): from hubs import load_hubs, classify_all
A 'hub' is a note in <content>/Tags/ whose body is "N notes" followed by a list of [[wikilinks]]."""
import os, re, json, collections
from classify_rules import *

# Folder-name fragment used when deciding whether an ambiguous scripture-book
# hub is really a source. Matches a folder in this vault; change if yours differs.
LIBRARY_FOLDER_MARKERS = ("Gospel Library",)

def nk(s):
    """Lookup key: curly -> straight apostrophes, lower-case."""
    return s.replace("\u2019", "'").replace("\u2018", "'").lower()

def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def read_head(path, n=1200):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read(n)

def source_of(path):
    m = re.match(r"---\r?\nSource:[ \t]*(.*)\r?\n", read_head(path))
    return m.group(1).strip().strip("'\"") if m else ""

def index_notes(content_dir, hubs_dir="Tags"):
    """basename -> [relative paths] for all non-hub notes, plus path->Source."""
    base, src = {}, {}
    for root, _, files in os.walk(content_dir):
        rel_root = os.path.relpath(root, content_dir)
        if rel_root == hubs_dir or rel_root.startswith(hubs_dir + os.sep):
            continue
        for f in files:
            if f.endswith(".md"):
                rel = os.path.normpath(os.path.join(rel_root, f))
                base.setdefault(nk(f[:-3]), []).append(rel)
    for name, paths in base.items():
        for p in paths:
            src[p] = source_of(os.path.join(content_dir, p))
    return base, src

KEEP_HUBS = set(l.strip().lower() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "keep_hubs.txt"), encoding="utf-8") if l.strip()) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "keep_hubs.txt")) else set()
EMPTY_HUBS = []

def load_hubs(content_dir, hubs_dir="Tags"):
    base, src = index_notes(content_dir, hubs_dir)
    hubs = []
    d = os.path.join(content_dir, hubs_dir)
    for f in sorted(os.listdir(d)):
        if not f.endswith(".md"):
            continue
        name = f[:-3]
        text = open(os.path.join(d, f), encoding="utf-8").read()
        links = [l.split("|")[0].strip() for l in re.findall(r"^- \[\[(.+?)\]\]", text, re.M)]
        m = re.search(r"^(\d+) notes", text, re.M)
        declared = int(m.group(1)) if m else len(links)
        # drop links to notes that are not in the published vault (e.g. ' 2' iCloud duplicates removed upstream)
        seen, valid = set(), []
        for l in links:
            if nk(l) in base and nk(l) not in seen:
                seen.add(nk(l)); valid.append(l)
        if not valid and links:
            if name.lower() in KEEP_HUBS:   # explicitly kept (see keep_hubs.txt): publish as is
                valid = list(dict.fromkeys(links))
            else:                            # every entry points at a note that is not in the vault -> empty hub, skip
                EMPTY_HUBS.append(name)
                continue
        dropped = len(links) - len(valid)
        links = valid
        n = len(links)
        folders, sources = collections.Counter(), collections.Counter()
        for l in links:
            ps = base.get(nk(l))
            if ps:
                parts = ps[0].split(os.sep)
                folders["/".join(parts[:2]) if parts[0] == "01 Main" else parts[0]] += 1
                sources[src.get(ps[0], "")] += 1
        tot = sum(sources.values()) or 1
        lname = name.lower()
        name_share = sum(v for k, v in sources.items() if k.lower().startswith(lname)) / tot
        top = sources.most_common(1)[0] if sources else ("", 0)
        gl = sum(v for k, v in folders.items() if any(m in k for m in LIBRARY_FOLDER_MARKERS)) / tot
        hubs.append(dict(name=name, name_share=name_share, n=n, declared=declared, dropped=dropped, links=links, nsrc=len(sources), top_source=top[0],
                         top_share=top[1] / tot, gl_share=gl,
                         folders=folders.most_common(3)))
    return hubs

def is_scripture_book(h):
    nm = h["name"].lower()
    if nm in AMBIGUOUS_SCRIPTURE:
        # a scripture book hub is almost entirely Gospel Library scripture notes whose Source starts with the book name
        return h["gl_share"] >= 0.8 and h["name_share"] >= 0.6
    return nm in BOM_BOOKS or nm in BIBLE_BOOKS or nm in OTHER_SCRIPTURE

def provenance(h):
    """If the hub name appears in its dominant Source string, return 'PERSON' or 'SOURCE', else None."""
    if h["top_share"] < 0.5 or not h["top_source"]:
        return None
    s = h["top_source"]; hn = norm(h["name"])
    if not hn:
        return None
    parts = [p.strip() for p in s.split(" - ")]
    prefix = parts[0].lower()
    if prefix == "book" and len(parts) >= 3:
        title, author = norm(parts[1]), norm(" ".join(parts[2:]))
        author = re.sub(r"\(.*", "", author).strip()
        if hn in author.split() or hn == author or (hn in author and len(hn) > 4):
            return "PERSON"
        if hn in title:
            return "SOURCE"
        return None
    if re.match(r"^general conference \d{4}-\d{2}$", prefix) or prefix in (("dwarkesh", "byu") + tuple(WORKPLACE_SOURCE_PREFIXES)) or len(parts) == 1:
        tail = norm(" ".join(parts[1:])) if len(parts) > 1 else norm(parts[0])
        if len(parts) == 1 and not (hn == tail or tail.endswith(" " + hn)):
            return None
        if hn == tail or (hn in tail.split() and len(tail.split()) <= 2):
            # single surname / 'first last' => a speaker or guest
            toks = tail.split()
            if prefix in (("dwarkesh", "byu") + tuple(WORKPLACE_SOURCE_PREFIXES)):
                return "PERSON" if len(toks) <= 3 else "SOURCE"
            # General Conference / bare names: a single token is a speaker surname if it recurs across several
            # talks (nsrc>=2); otherwise it is far more likely a one-word talk title. Two+ words => talk title.
            if len(toks) == 1:
                return "PERSON"
            return "SOURCE"
        if tail.startswith(hn + " "):  # e.g. "john curtice local elections"
            return "PERSON" if prefix in tuple(WORKPLACE_SOURCE_PREFIXES) else "SOURCE"
        if hn in tail:
            return "SOURCE"
        return None
    if hn in norm(s):
        return "SOURCE"
    return None

def classify(h, overrides, people):
    nm = h["name"]; low = nm.lower()
    if low in overrides:
        return overrides[low], "override"
    if is_scripture_book(h):
        return "SOURCE", "scripture book"
    for rx in SOURCE_RE:
        if rx.search(low):
            return "SOURCE", "provenance name pattern"
    if low in people:
        return "PERSON", "named person (people list)"
    p = provenance(h)
    if p:
        return p, "name found in dominant Source (%s)" % h["top_source"][:60]
    return "IDEA", "default: topic/concept"

def classify_all(hubs, overrides_path, people_path):
    overrides = {k.lower(): v for k, v in json.load(open(overrides_path)).items() if not k.startswith("_")} if os.path.exists(overrides_path) else {}
    people = set(l.strip().lower() for l in open(people_path, encoding="utf-8") if l.strip() and not l.startswith("#")) if os.path.exists(people_path) else set()
    out = {}
    for h in hubs:
        c, why = classify(h, overrides, people)
        out[h["name"]] = dict(cls=c, count=h["n"], reason=why)
    return out
