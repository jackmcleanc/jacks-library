# Quartz patches

These are the changes made to [Quartz 4.5.2](https://github.com/jackyzha0/quartz) for Jacks Library. This repository ships the custom configuration, styles and pipeline, not a fork of the whole Quartz source tree.

Apply them after you clone Quartz 4.5.2 into a working directory:

```bash
git clone --branch v4.5.2 https://github.com/jackyzha0/quartz.git
cd quartz
git apply path/to/jacks-library/patches/path-handling.path.ts.patch
git apply path/to/jacks-library/patches/path-handling.links.ts.patch
git apply path/to/jacks-library/patches/idea-centred.patch
cp path/to/jacks-library/quartz.config.ts .
cp path/to/jacks-library/quartz.layout.ts .
cp path/to/jacks-library/quartz/styles/custom.scss quartz/styles/custom.scss
```

The `idea-centred.patch` also updates `quartz.layout.ts` and `quartz/styles/custom.scss`. The copies in this repository are the already-patched files, included so you can read them without applying a patch.

## Path handling

Note titles in the vault can contain a raw `%` (for example `30% gdp`) or a mid-name dot (for example `U.S.`). Stock Quartz treats some of those as URL encoding or as a file extension, which broke links on a static host.

- `path-handling.path.ts.patch` — slugify dots, add `safeDecodeURI`, and only treat real content or asset suffixes as file extensions.
- `path-handling.links.ts.patch` — the same `%` tolerance when decoding internal link targets.

The first of those also documents why `getFileExtension` is a whitelist rather than `/\.[A-Za-z0-9]+$/`.

## Idea-centred navigation

`idea-centred.patch` changes the explorer, graph, content index, folder listing and link styles so ideas are the primary structure:

- Explorer starts with an open Ideas section, largest hubs first. Origin folders are collapsed and relabelled. Tiny idea hubs stay off the sidebar.
- The global graph shows idea hubs only, sized by note count. Person and source hubs are omitted from the content index, so they do not appear in search or the graph.
- Links to people and sources get quieter CSS classes. A `nolist` frontmatter flag hides the automatic folder listing, used on the Ideas index.
- Explorer gains an `openFolders` option so Ideas can start expanded while other folders stay collapsed.

These patches go with `pipeline/restructure.py`, which classifies tag hubs, moves them into `Ideas/`, `People/` and `Sources/`, and rewrites notes so idea tags stay at the top.
