# Cloudflare Pages settings

The live Jacks Library site is deployed to Cloudflare Pages and locked behind Cloudflare Access (Zero Trust, free tier, email one-time PIN). It started as a direct upload with Wrangler, because the first deploy happened before this code lived on GitHub. The production branch is `main`. Custom domains were not used; the default `pages.dev` hostname is fine.

Account IDs, Access policy IDs, login emails and API tokens are deliberately not in this repository. Keep the API token in an environment variable (`CLOUDFLARE_API_TOKEN`) and never write it to a file here.

## Build

| Setting | Value |
| --- | --- |
| Project name | `jacks-library` |
| Framework | none (Quartz 4) |
| Node version | 22 (`v22.16.0` in `.node-version`) |
| Build command | `NODE_OPTIONS=--max-old-space-size=8192 npx quartz build` |
| Output directory | `public` |
| Per-page Open Graph images | disabled (`Plugin.CustomOgImages` is commented out in `quartz.config.ts`) |

Open Graph images were turned off because a vault of this size would emit one image per page and go over Cloudflare Pages' 20,000-file deployment limit (also 25 MB per file).

## Deploy from a filtered build

After `pipeline/build_and_deploy.sh --in <filtered-content> --site <quartz-dir>` has produced `public/`:

```bash
export CLOUDFLARE_API_TOKEN=...   # set in the environment only
wrangler pages deploy public --project-name=jacks-library --branch=main --commit-dirty=true
```

Or pass `--deploy` to the same script. Then check that an unauthenticated request is still redirected to Access:

```bash
bash pipeline/verify_access.sh https://<project>.pages.dev/ https://<project>.pages.dev/Ideas/
```

That should return 302 (or 401/403), not 200. Do not delete the Access application before a deploy unless you intend to make the site public.

## Access

The Access application covers the production hostname and `*.<project>.pages.dev`, so preview and per-deployment URLs are locked too. The identity provider is email one-time PIN, restricted to the owner's address. To make the site public later, delete or edit that Access application in the Zero Trust dashboard. To share it with someone else, add their email to the policy instead.

Before making the site public, re-review the privacy filter. The filter drops notes that name people the owner knows; it is not a full review of every remaining note.
