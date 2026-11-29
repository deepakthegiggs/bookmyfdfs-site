#!/bin/sh
# Save only the public refresh output, independently of the dirty private overlay.
set -eu
: "${GITHUB_RUN_ID:?GitHub run required}"
[ "${GITHUB_REF_NAME:-}" = site-src ] || {
  echo 'Refusing to retain refresh data outside site-src' >&2
  exit 1
}
source_tree=$(git rev-parse --show-toplevel)
scratch=$(mktemp -d)
worktree="$scratch/retention"
cleanup() {
  git -C "$source_tree" worktree remove --force "$worktree" 2>/dev/null || :
  rmdir "$scratch"
}
trap cleanup EXIT
git -C "$source_tree" worktree add -q --detach "$worktree" HEAD

for f in data/offers.json data/offers.source.txt data/spotted.json data/discover-spend.json data/carry-state.json; do
  [ ! -L "$source_tree/$f" ] && [ ! -L "$worktree/$f" ] || {
    echo "Refusing symlink in refresh data: $f" >&2
    exit 1
  }
  [ -f "$source_tree/$f" ] || continue
  mkdir -p "$worktree/data"
  cp "$source_tree/$f" "$worktree/$f"
  git -C "$worktree" add -- "$f"
done
if git -C "$worktree" diff --cached --quiet; then
  echo "No refresh data changed."
  exit 0
fi
git -C "$worktree" commit -q -m "Data kept from run ${GITHUB_RUN_ID}: the build failed, nothing was published"
git -C "$worktree" fetch -q origin refs/heads/site-src
# Replay just the retention commit. If concurrent changes conflict, fail closed.
git -C "$worktree" rebase -q --onto FETCH_HEAD HEAD^
git -C "$worktree" push origin HEAD:refs/heads/site-src
