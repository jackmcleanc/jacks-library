#!/usr/bin/env python3
"""Privacy-filter an Obsidian vault snapshot into publishable content.

Does not publish or push anything.

  python3 publish_filter.py --src path/to/vault --dst path/to/filtered-content --out path/to/report-dir

Exclusions are applied by note path (from an exclusion list) with unicode and
apostrophe-normalised matching, then by any extra paths you add after re-grepping
new notes for names. The script also drops AppleDouble files, .DS_Store, iCloud
" 2.md" duplicates and the .obsidian folder; cleans tag-hub bullets that point
at excluded notes; turns leftover wikilinks to excluded notes into plain text;
and keeps attachments only if a published note still references them.

This is a cleaned copy of the filter used for Jacks Library. Hard-coded names,
vault paths and private exclusion lists from the live pipeline are not included.
Point --exclude-list and --person-hubs at your own lists (see examples/).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import unicodedata

WIKI = re.compile(r"\[\[([^\[\]]+?)\]\]")
HERE = os.path.dirname(os.path.abspath(__file__))


def nk(s: str) -> str:
    """Normalised key for path/title matching: NFC, curly quotes -> straight, lower-case."""
    s = unicodedata.normalize("NFC", s)
    return (
        s.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .lower()
    )


def title_of(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def link_target(inner: str) -> str:
    inner = inner.split("|")[0].split("#")[0].strip()
    inner = inner.replace("\\", "/")
    base = os.path.basename(inner)
    # Only strip a .md suffix. splitext would break titles that contain a
    # mid-name dot, e.g. "U.S. energy production".
    if base.lower().endswith(".md"):
        base = base[:-3]
    return base


def _read_list(path: str | None) -> list[str]:
    if not path or not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        out.append(line.split("\t")[0].strip())
    return out


def load_exclusions(exclude_list: str | None, extra_list: str | None):
    reasons = {}
    for p in _read_list(exclude_list):
        reasons[p] = "excluded by path list"
    for p in _read_list(extra_list):
        reasons.setdefault(p, "excluded by extra path list")
    return reasons, set(reasons)


def should_skip_file(name: str) -> bool:
    if name.startswith("._"):
        return True
    if name == ".DS_Store":
        return True
    stem, ext = os.path.splitext(name)
    if ext.lower() == ".md" and stem.endswith(" 2"):
        return True
    return False


def collect_src_files(src: str):
    files = []
    skipped_junk = 0
    for dp, dns, fns in os.walk(src):
        dns[:] = [d for d in dns if d != ".obsidian" and not d.startswith("._")]
        for f in fns:
            rel = os.path.relpath(os.path.join(dp, f), src)
            if should_skip_file(f) or "/.obsidian/" in rel.replace("\\", "/") or os.path.basename(rel) == ".DS_Store":
                skipped_junk += 1
                continue
            files.append((os.path.join(dp, f), rel))
    return files, skipped_junk


def clean_hub_text(text: str, excluded_titles_l: set):
    """Return (new_text, n_removed_links, n_removed_bullets) or (None, ...) if empty."""
    lines = text.split("\n")
    out = []
    removed_links = 0
    removed_bullets = 0

    def is_excluded_link(inner):
        return nk(link_target(inner)) in excluded_titles_l

    i = 0
    while i < len(lines):
        line = lines[i]
        links = list(WIKI.finditer(line))
        excl = [m for m in links if is_excluded_link(m.group(1))]
        keep = [m for m in links if not is_excluded_link(m.group(1))]
        stripped = line.strip()
        is_bullet = stripped.startswith(("- ", "* ", "• ")) or (
            stripped.startswith("-") and stripped[1:2] in (" ", "[", "")
        )
        if excl and is_bullet and not keep:
            removed_bullets += 1
            removed_links += len(excl)
            i += 1
            continue
        if excl:
            def repl(m):
                nonlocal removed_links
                if is_excluded_link(m.group(1)):
                    removed_links += 1
                    return ""
                return m.group(0)

            newline = WIKI.sub(repl, line)
            if re.match(r"^\s*[-*•]\s*$", newline):
                removed_bullets += 1
                i += 1
                continue
            newline = re.sub(r"  +", " ", newline).rstrip()
            out.append(newline)
        else:
            out.append(line)
        i += 1

    cleaned = []
    j = 0
    while j < len(out):
        if out[j].startswith("## "):
            k = j + 1
            while k < len(out) and out[k].strip() == "":
                k += 1
            if k >= len(out) or out[k].startswith("## ") or out[k].startswith("# "):
                j = k
                continue
        cleaned.append(out[j])
        j += 1

    text2 = "\n".join(cleaned)
    text2 = re.sub(r"\n{3,}", "\n\n", text2).strip() + "\n"
    remain = [link_target(m.group(1)) for m in WIKI.finditer(text2)]
    nlinks = len(remain)
    text2 = re.sub(r"(?m)^(\d+) notes\s*$", f"{nlinks} notes", text2, count=1)
    if nlinks == 0:
        return None, removed_links, removed_bullets
    return text2, removed_links, removed_bullets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="Path to the vault snapshot")
    ap.add_argument("--dst", required=True, help="Directory to write filtered content into")
    ap.add_argument("--out", default=None, help="Directory for exclusion reports and stats")
    ap.add_argument("--keep", default=None, help="Optional folder of hub notes to add back under Tags/")
    ap.add_argument(
        "--exclude-list",
        default=os.path.join(HERE, "examples", "excluded-notes.example.txt"),
        help="Tab-separated path list of notes to drop (first column is the path)",
    )
    ap.add_argument(
        "--extra-excluded",
        default=None,
        help="Optional extra path list from a later name grep",
    )
    ap.add_argument(
        "--person-hubs",
        default=os.path.join(HERE, "examples", "person-hubs.example.txt"),
        help="Tag-hub names (one per line) to drop entirely",
    )
    a = ap.parse_args()
    src, dst, pub = a.src, a.dst, a.out or os.path.dirname(os.path.abspath(a.dst))

    reasons, excluded = load_exclusions(a.exclude_list, a.extra_excluded)
    person_hubs = {nk(x) for x in _read_list(a.person_hubs)}
    print(f"exclusions: {len(excluded)} paths, {len(person_hubs)} person hubs")

    excluded_nk = {nk(p) for p in excluded}
    present_nk = set()
    for dp, dns, fns in os.walk(src):
        for f in fns:
            present_nk.add(nk(os.path.relpath(os.path.join(dp, f), src)))
    missing = [p for p in excluded if nk(p) not in present_nk]
    if missing:
        print("exclusion paths no longer in this snapshot: %d" % len(missing))

    excluded_titles_l = {nk(title_of(p)) for p in excluded}

    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(dst, exist_ok=True)

    src_files, skipped_junk = collect_src_files(src)

    # The vault can hold the same note twice, once with a curly (’) and once
    # with a straight (') apostrophe in the file name. Keep the variant that
    # wikilinks actually point at (tie -> curly), drop the other.
    groups = {}
    for abs_p, rel in src_files:
        if rel.endswith(".md"):
            groups.setdefault(nk(rel), []).append((abs_p, rel))
    dupes = {k: v for k, v in groups.items() if len(v) > 1}
    if dupes:
        linked = {}
        for abs_p, rel in src_files:
            if rel.endswith(".md"):
                for m in WIKI.finditer(open(abs_p, errors="ignore").read()):
                    t = link_target(m.group(1))
                    linked[t] = linked.get(t, 0) + 1
        drop = set()
        differing = []
        for k, v in dupes.items():
            v.sort(key=lambda x: (-linked.get(title_of(x[1]), 0), "\u2019" not in x[1], x[1]))
            for x in v[1:]:
                drop.add(x[1])
            if len({hashlib.md5(open(x[0], "rb").read()).hexdigest() for x in v}) > 1:
                differing.append([x[1] for x in v])
        src_files = [(a_, r_) for a_, r_ in src_files if r_ not in drop]
        print(
            "apostrophe-variant duplicate notes dropped: %d (%d pairs differ in content)"
            % (len(drop), len(differing))
        )

    if a.keep and os.path.isdir(a.keep):
        for f in sorted(os.listdir(a.keep)):
            if f.endswith(".md"):
                src_files.append((os.path.join(a.keep, f), os.path.join("Tags", f)))
                print("keep (added back):", f)

    md_src = [rel for _, rel in src_files if rel.endswith(".md")]
    print(f"source files after junk drop: {len(src_files)} (md={len(md_src)}), junk skipped={skipped_junk}")

    copied_md = []
    copied_other = []
    skipped_ex = 0
    for abs_p, rel in src_files:
        if nk(rel) in excluded_nk:
            skipped_ex += 1
            continue
        dest_path = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        shutil.copy2(abs_p, dest_path)
        if rel.endswith(".md"):
            copied_md.append(rel)
        else:
            copied_other.append(rel)
    print(f"copied md={len(copied_md)} other={len(copied_other)} skipped_excluded={skipped_ex}")

    hubs_cleaned = hubs_dropped_empty = hubs_dropped_person = 0
    total_removed_links = total_removed_bullets = 0
    dropped_hubs = []
    tags_dir = os.path.join(dst, "Tags")
    if os.path.isdir(tags_dir):
        for fn in list(os.listdir(tags_dir)):
            if not fn.endswith(".md") or fn.startswith("._"):
                continue
            rel = os.path.join("Tags", fn)
            path = os.path.join(tags_dir, fn)
            stem = title_of(fn)
            if nk(stem) in person_hubs:
                os.remove(path)
                hubs_dropped_person += 1
                dropped_hubs.append(rel + " (person hub)")
                if rel in copied_md:
                    copied_md.remove(rel)
                continue
            text = open(path, errors="ignore").read()
            has = any(nk(link_target(m.group(1))) in excluded_titles_l for m in WIKI.finditer(text))
            if not has:
                continue
            new_text, rl, rb = clean_hub_text(text, excluded_titles_l)
            total_removed_links += rl
            total_removed_bullets += rb
            if new_text is None:
                os.remove(path)
                hubs_dropped_empty += 1
                dropped_hubs.append(rel + " (empty after cleaning)")
                if rel in copied_md:
                    copied_md.remove(rel)
            else:
                open(path, "w", encoding="utf-8").write(new_text)
                hubs_cleaned += 1
    print(
        f"hubs cleaned={hubs_cleaned} dropped_empty={hubs_dropped_empty} "
        f"dropped_person={hubs_dropped_person} links_removed={total_removed_links} "
        f"bullets_removed={total_removed_bullets}"
    )

    body_stripped = []
    for rel in list(copied_md):
        if rel.startswith("Tags/"):
            continue
        path = os.path.join(dst, rel)
        text = open(path, errors="ignore").read()
        hits = [m for m in WIKI.finditer(text) if nk(link_target(m.group(1))) in excluded_titles_l]
        if not hits:
            continue

        def repl(m):
            if nk(link_target(m.group(1))) in excluded_titles_l:
                inner = m.group(1)
                visible = inner.split("|")[1] if "|" in inner else link_target(inner)
                return visible
            return m.group(0)

        open(path, "w", encoding="utf-8").write(WIKI.sub(repl, text))
        body_stripped.append((rel, [m.group(0) for m in hits]))
    print(f"non-hub notes with excluded wikilinks stripped to plain text: {len(body_stripped)}")

    used = set()
    att_rx = re.compile(
        r"(?:!?\[\[|/attachments/|attachments/)([^\]|/\n]+?\.(?:png|jpe?g|gif|webp|pdf|svg|mp3|mp4|m4a|wav))",
        re.I,
    )
    for rel in copied_md:
        text = open(os.path.join(dst, rel), errors="ignore").read()
        for m in att_rx.findall(text):
            used.add(os.path.basename(m))

    att_dst = os.path.join(dst, "attachments")
    kept_atts, dropped_atts = [], []
    if os.path.isdir(att_dst):
        for f in list(os.listdir(att_dst)):
            if f.startswith("._") or f == ".DS_Store" or f not in used:
                os.remove(os.path.join(att_dst, f))
                dropped_atts.append(f)
            else:
                kept_atts.append(f)
        if not os.listdir(att_dst):
            os.rmdir(att_dst)
    att_bytes = sum(os.path.getsize(os.path.join(att_dst, f)) for f in kept_atts) if kept_atts else 0
    print(f"attachments kept={len(kept_atts)} ({att_bytes} bytes) dropped={len(dropped_atts)} referenced={len(used)}")

    for dp, dns, fns in os.walk(dst, topdown=False):
        if not dns and not fns:
            os.rmdir(dp)

    pub_md, pub_other = [], []
    for dp, dns, fns in os.walk(dst):
        for f in fns:
            rel = os.path.relpath(os.path.join(dp, f), dst)
            (pub_md if rel.endswith(".md") else pub_other).append(rel)
    print(f"final published md={len(pub_md)} other={len(pub_other)}")

    os.makedirs(pub, exist_ok=True)
    with open(os.path.join(pub, "excluded_notes_final.txt"), "w", encoding="utf-8") as fh:
        fh.write("# Final exclusion list (relative to the vault root)\n")
        fh.write(f"# union {len(excluded)}\n\n")
        for p in sorted(excluded):
            fh.write(f"{p}\t{reasons[p]}\n")
    with open(os.path.join(pub, "dropped_hubs.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(dropped_hubs) + ("\n" if dropped_hubs else ""))
    stats = {
        "source_md_after_junk_drop": len(md_src),
        "junk_files_skipped": skipped_junk,
        "excluded_union": len(excluded),
        "published_md": len(pub_md),
        "hubs_cleaned": hubs_cleaned,
        "hubs_dropped_empty": hubs_dropped_empty,
        "hubs_dropped_person": hubs_dropped_person,
        "hub_links_removed": total_removed_links,
        "hub_bullets_removed": total_removed_bullets,
        "body_wikilinks_stripped": len(body_stripped),
        "attachments_kept_count": len(kept_atts),
        "attachments_kept_bytes": att_bytes,
        "attachments_dropped_count": len(dropped_atts),
    }
    json.dump(stats, open(os.path.join(pub, "build_stats.json"), "w"), indent=1, ensure_ascii=False)
    print("STATS", json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
