import { PageLayout, SharedLayout } from "./quartz/cfg"
import * as Component from "./quartz/components"

// components shared across all pages
export const sharedPageComponents: SharedLayout = {
  head: Component.Head(),
  header: [],
  afterBody: [],
  footer: Component.Footer({ links: {} }),
}

// ---- idea-centred navigation (see pipeline/restructure.py) ----
// Ideas are the primary structure: a top-level "Ideas" section (idea hubs, biggest first) that starts open.
// Everything else (the folders the notes came from) is collapsed and renamed. People and source hubs are not
// in the content index, so they never appear here. NB: explorer functions are serialised into the page, so
// they must be self-contained (no references to anything outside the function body).
const explorer = Component.Explorer({
  title: "Explore",
  folderDefaultState: "collapsed",
  folderClickBehavior: "link",
  openFolders: ["Ideas"],
  order: ["filter", "map", "sort"],
  filterFn: (node) => {
    if (node.slugSegment === "tags" || node.slugSegment === "attachments") return false
    const d: any = node.data
    // small idea hubs stay reachable from Ideas > "All ideas", but do not crowd the sidebar
    if (d && d.hubClass === "idea" && !node.isFolder && (d.count ?? 0) < 4) return false
    return true
  },
  mapFn: (node) => {
    const d: any = node.data
    if (d && d.hubClass === "idea" && !node.isFolder) {
      node.displayName = d.title + " (" + d.count + ")"
    } else if (node.isFolder && node.slug === "Ideas/index") {
      node.displayName = "Ideas"
    } else if (node.isFolder && node.slug === "01-Main/index") {
      node.displayName = "Notes by origin"
    } else if (node.isFolder && node.slug === "01-Main/Ideas/index") {
      node.displayName = "Loose idea notes"
    }
  },
  sortFn: (a, b) => {
    if (a.slug === "Ideas/index") return -1
    if (b.slug === "Ideas/index") return 1
    const da: any = a.data
    const db: any = b.data
    const ia = !a.isFolder && da && da.hubClass === "idea"
    const ib = !b.isFolder && db && db.hubClass === "idea"
    if (ia && ib && da.count !== db.count) return db.count - da.count
    if (a.isFolder !== b.isFolder) return a.isFolder ? -1 : 1
    return a.displayName.localeCompare(b.displayName, undefined, { numeric: true, sensitivity: "base" })
  },
})

// Graph: the global graph shows idea hubs only (sized by note count); local graph on a note shows the note and
// its ideas; on an idea page it shows neighbouring ideas. Person/source links are not in the graph data.
const graph = Component.Graph({
  localGraph: { depth: 1, showTags: false, scale: 1.1, repelForce: 0.6, linkDistance: 35, fontSize: 0.65 },
  globalGraph: {
    showTags: false,
    scale: 0.8,
    repelForce: 1.4,
    centerForce: 0.12,
    linkDistance: 55,
    fontSize: 0.7,
    enableRadial: false,
    focusOnHover: true,
  },
})

// components for pages that display a single page (e.g. a single note)
export const defaultContentPageLayout: PageLayout = {
  beforeBody: [
    // no breadcrumbs on notes: where a note was filed (book, folder) is not how the site is organised
    Component.ArticleTitle(),
    Component.ContentMeta(),
    Component.TagList(),
  ],
  left: [
    Component.PageTitle(),
    Component.MobileOnly(Component.Spacer()),
    Component.Flex({
      components: [
        {
          Component: Component.Search(),
          grow: true,
        },
        { Component: Component.Darkmode() },
        { Component: Component.ReaderMode() },
      ],
    }),
    explorer,
  ],
  right: [
    graph,
    Component.DesktopOnly(Component.TableOfContents()),
    Component.Backlinks(),
  ],
}

// components for pages that display lists of pages  (e.g. tags or folders)
export const defaultListPageLayout: PageLayout = {
  beforeBody: [Component.Breadcrumbs(), Component.ArticleTitle(), Component.ContentMeta()],
  left: [
    Component.PageTitle(),
    Component.MobileOnly(Component.Spacer()),
    Component.Flex({
      components: [
        {
          Component: Component.Search(),
          grow: true,
        },
        { Component: Component.Darkmode() },
      ],
    }),
    explorer,
  ],
  right: [],
}
