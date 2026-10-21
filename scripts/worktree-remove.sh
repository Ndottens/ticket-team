#!/usr/bin/env bash
# Ruimt een ticket-worktree op; de branch (met al zijn commits) blijft bestaan.
#
# Gebruik: worktree-remove.sh <worktree>
#
# Weigert als de URL nog naar de worktree wijst (zet die eerst terug met url-switch.sh) of als er
# niet-gecommitte wijzigingen zijn. Genegeerde inrichtbestanden (kopieën van vendor/ en env.php,
# media-symlink) blokkeren niet en gaan mee weg; de hoofdcheckout houdt zijn eigen bestanden.
set -euo pipefail

wt="$(cd "${1:?worktree ontbreekt}" && pwd)"
here="$(cd "$(dirname "$0")" && pwd)"

common="$(git -C "$wt" rev-parse --path-format=absolute --git-common-dir)"
main="$(dirname "$common")"
[ "$main" != "$wt" ] || { echo "FOUT: $wt is de hoofdcheckout, geen worktree" >&2; exit 1; }

served="$(python3 -I "$here/env-info.py" "$wt" --quick | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get("served_root") or "")')"
[ "$served" != "$wt" ] || { echo "FOUT: de URL wijst nog naar $wt — eerst terugzetten (url-switch.sh $main)" >&2; exit 1; }

dirty="$(git -C "$wt" status --porcelain)"
[ -z "$dirty" ] || { echo "FOUT: niet-gecommitte wijzigingen in $wt:" >&2; echo "$dirty" >&2; exit 1; }

branch="$(git -C "$wt" branch --show-current)"
git -C "$main" worktree remove "$wt"
echo "OK: $wt verwijderd; branch $branch blijft bestaan"
