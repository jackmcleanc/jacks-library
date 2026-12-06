# Jacks Library

The publishing setup for my Obsidian vault, **Jacks Library**: a filtered, ideas-centred static site built with [Quartz 4](https://quartz.jzhao.xyz) and deployed to Cloudflare Pages behind Cloudflare Access.

I built this with AI coding agents. The live site is private. This repository is the configuration, the custom pipeline and a handful of **sample notes**. It does not contain my real vault.

## Architecture

```
Obsidian vault ("Jacks Library")
        │
        │  iCloud, plus the Google Drive Sync plugin so the same vault
        │  can be opened on other devices. The vault itself was compiled
        │  from a long-running set of Google Docs.
        ▼
Snapshot of the vault
        │
        │  pipeline/publish_filter.py
        │  drops notes that name people I know, iCloud " 2.md"
        │  duplicates, AppleDouble files, and unreferenced attachments
        ▼
Filtered content
        │
        │  pipeline/restructure.py
        │  classifies tag hubs as idea, person or source;
        │  ideas become the primary navigation
        ▼
Quartz 4.5.2 build  →  public/
        │
        │  wrangler pages deploy
        ▼
Cloudflare Pages, locked with Cloudflare Access
```

The site is organised around ideas, not around people or the book a note happened to be filed in. Tag hubs are classified as IDEA, PERSON or SOURCE. Idea hubs go in `Ideas/`, appear on the home page (largest first), and form the graph. Person and source hubs are still written so wikilinks resolve, but they are kept out of the content index, the graph, the explorer and the home page. On each note, person and source tags are moved into a collapsed “Source & people” callout.

A typical note looks like this (YAML `Source:`, then one lowercase `[[tag]]` per line, then two blank lines, then the body):

```markdown
---
Source: Me
---
[[institutions]]
[[economics]]


- Institutions compound because they change what people can usefully assume about each other.
```

`Source: Me` is for my own thoughts. Otherwise the field names the speaker or writer, or `N/A` if that is unknown.

## What’s in this repository

- `quartz.config.ts` and `quartz.layout.ts` — the live Quartz configuration (British English, no analytics, Open Graph images off so a large vault stays under Cloudflare Pages’ 20,000-file limit).
- `quartz/styles/custom.scss` — quieter styling for person and source links.
- `patches/` — the diffs applied to Quartz 4.5.2 (path handling for titles that contain `%` or a mid-name dot, plus the idea-centred explorer, graph and content index). See `patches/README.md`.
- `pipeline/` — the filter, the idea-centred restructure, hub classification, post-build checks, and a deploy script. Private name lists from the live pipeline are not included; `pipeline/examples/` has made-up stand-ins.
- `docs/cloudflare-pages.md` — build and Access settings, without account IDs, tokens or login emails.
- `content/` — a sample home page and four illustrative notes, clearly marked as samples.

To build a site, clone [Quartz 4.5.2](https://github.com/jackyzha0/quartz), apply the patches, copy in the config files, and point Quartz at a content directory. For a real vault, run the filter first:

```bash
python3 pipeline/publish_filter.py --src path/to/vault --dst path/to/filtered --out path/to/report
python3 pipeline/restructure.py --in path/to/filtered --site path/to/quartz
# then, in the Quartz directory:
NODE_OPTIONS=--max-old-space-size=8192 npx quartz build
```

`pipeline/build_and_deploy.sh` wraps the last steps and can optionally deploy with Wrangler. It expects `CLOUDFLARE_API_TOKEN` in the environment if you pass `--deploy`.

## Privacy

The live publish set excludes notes that mention people I know. If a name is uncertain, it is treated as someone I know until I say otherwise. The exclusion lists and name patterns used in production are private and are not in this repository.

## Licence

The pipeline and configuration in this repository are MIT licensed (see `LICENSE`). Quartz itself is MIT licensed by Jack Zhao (see `LICENSE-QUARTZ.txt`). The sample notes are illustrative only.
