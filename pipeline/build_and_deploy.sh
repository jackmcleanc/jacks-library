#!/usr/bin/env bash
# Rebuild the idea-centred site from a filtered vault and (optionally) redeploy
# it behind Cloudflare Access.
#
#   pipeline/build_and_deploy.sh --in DIR --site DIR [--deploy]
#
#   --in DIR      filtered vault content
#   --site DIR    Quartz project directory (contains quartz.config.ts)
#   --deploy      after a PASSing check, run wrangler pages deploy, then verify Access (302)
#   --skip-build  reuse an existing public/ folder (only useful with --deploy)
#
# The Cloudflare Access application protecting the Pages project must already
# exist (see docs/cloudflare-pages.md). CLOUDFLARE_API_TOKEN must be set in the
# environment if you use --deploy, and must never be written to a file in this
# repository.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IN=""
SITE=""
DEPLOY=0
BUILD=1
PROJECT_NAME="${CLOUDFLARE_PAGES_PROJECT:-jacks-library}"
while [ $# -gt 0 ]; do
  case "$1" in
    --in) IN="$2"; shift 2;;
    --site) SITE="$2"; shift 2;;
    --deploy) DEPLOY=1; shift;;
    --skip-build) BUILD=0; shift;;
    --project) PROJECT_NAME="$2"; shift 2;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
IN="${IN:-$ROOT/content}"
SITE="${SITE:-$ROOT}"
cd "$SITE"

if [ "$BUILD" = 1 ]; then
  echo "== 1/4 restructure ($IN)"
  python3 "$ROOT/pipeline/restructure.py" --in "$IN" --site "$SITE"
  echo "== 2/4 quartz build"
  NODE_OPTIONS=--max-old-space-size=8192 npx quartz build
fi
echo "== 3/4 checks"
python3 "$ROOT/pipeline/check_site.py" --site "$SITE"

if [ "$DEPLOY" = 1 ]; then
  [ -n "${CLOUDFLARE_API_TOKEN:-}" ] || { echo "CLOUDFLARE_API_TOKEN not set"; exit 1; }
  echo "== 4/4 deploy"
  mkdir -p "$ROOT/pipeline"
  CI=1 wrangler pages deploy "$SITE/public" --project-name="$PROJECT_NAME" --branch=main --commit-dirty=true
  echo "If this is a private site, run: bash $ROOT/pipeline/verify_access.sh <deployment-url>"
fi
