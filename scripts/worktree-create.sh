#!/usr/bin/env bash
# Maakt de worktree van een ticket aan naast de hoofdcheckout en richt hem in. Idempotent.
#
# Gebruik: worktree-create.sh <hoofdcheckout> <suffix> <branch> <base-ref>
#
#   <suffix>    maakt de map uniek: "<id>", of "<bron-project>-<id>" als het ticket in een ander
#               GitLab-project leeft dan de repo (bv. "outlet-334"). Map: <ouder>/<naam hoofdcheckout>-<suffix>.
#   <branch>    bestaat hij lokaal → die; staat hij alleen op origin → tracking-branch; anders nieuw
#               vanaf <base-ref> (bv. origin/develop). Hij mag nergens anders uitgecheckt staan.
#
# Bestaat de map al als worktree van <branch>, dan wordt hij alleen (opnieuw) ingericht.
# Laatste regel van de uitvoer: WORKTREE=<pad>.
set -euo pipefail

main="$(cd "${1:?hoofdcheckout ontbreekt}" && pwd)"
suffix="${2:?suffix ontbreekt}"
branch="${3:?branch ontbreekt}"
base="${4:?base-ref ontbreekt}"
here="$(cd "$(dirname "$0")" && pwd)"
wt="$(dirname "$main")/$(basename "$main")-$suffix"

if [ -e "$wt" ]; then
  current="$(git -C "$wt" branch --show-current 2>/dev/null || true)"
  [ "$current" = "$branch" ] || { echo "FOUT: $wt bestaat al, maar staat niet op $branch (wel: ${current:-geen worktree})" >&2; exit 1; }
  echo "Bestaat al op $branch — alleen inrichten"
else
  git -C "$main" worktree prune
  if git -C "$main" rev-parse --verify --quiet "refs/heads/$branch" > /dev/null; then
    git -C "$main" worktree add -q "$wt" "$branch"
  elif git -C "$main" rev-parse --verify --quiet "refs/remotes/origin/$branch" > /dev/null; then
    git -C "$main" worktree add -q --track -b "$branch" "$wt" "origin/$branch"
  else
    git -C "$main" worktree add -q -b "$branch" "$wt" "$base"
  fi
fi

python3 -I "$here/worktree-setup.py" "$main" "$wt" "$suffix"
echo "WORKTREE=$wt"
