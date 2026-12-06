#!/usr/bin/env bash
# Unauthenticated check that a site is still locked behind Cloudflare Access.
# Usage: verify_access.sh <url> [more urls...]
# Exits 1 if any URL returns 200 (or anything other than 302/303/401/403).
set -euo pipefail
if [ $# -eq 0 ]; then
  echo "usage: verify_access.sh <url> [more urls...]" >&2
  exit 2
fi
rc=0
for u in "$@"; do
  out=""
  code="000"
  for try in 1 2 3 4 5 6; do
    out=$(curl -s -o /dev/null -m 20 -w '%{http_code} %{redirect_url}' "$u")
    code=${out%% *}
    [ "$code" != 000 ] && break
    sleep 5
  done
  loc=${out#* }
  loc=$(printf '%s' "$loc" | sed -E 's/\?.*//')
  case "$code" in
    302|303|401|403) echo "OK   $code $u -> ${loc:-<none>}";;
    *) echo "FAIL $code $u -> $loc"; rc=1;;
  esac
done
exit $rc
