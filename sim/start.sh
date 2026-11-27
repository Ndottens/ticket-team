#!/usr/bin/env bash
# Start een sim-terminal voor ticket-team-dev: eigen state-map, nep-tickets, glab uitgeschakeld.
#
# Gebruik (vanuit de hoofdcheckout van de demoshop, net als bij echt werk):
#   cd ~/workspace/ttsim/magento2 && bash ~/workspace/prive/ai-work-worktrees/sim/start.sh
#
# Daarna: /ticket-team-dev:work sim:ttsim/<id>   (tickets staan in <sim-home>/fixtures/ttsim/)
set -euo pipefail

plugin="$(cd "$(dirname "$0")/.." && pwd)"
export TICKET_TEAM_HOME="${TICKET_TEAM_HOME:-$HOME/.claude/ticket-work-sim}"
export TICKET_TEAM_SIM=1
export PATH="$plugin/sim/bin:$PATH"

mkdir -p "$TICKET_TEAM_HOME/fixtures"
cp -rn "$plugin/sim/fixtures/." "$TICKET_TEAM_HOME/fixtures/"

remote="$(git remote get-url origin 2>/dev/null || true)"
case "$remote" in
  *gitlab*|*github*|*@*) echo "STOP: origin ($remote) is een echte remote. De sim draait alleen tegen een lokale origin." >&2; exit 1 ;;
esac

# Een verse lokale origin heeft lokaal geen origin/HEAD; zonder die verwijzing valt de base-branchdetectie terug op vragen.
git remote set-head origin --auto >/dev/null 2>&1 || true

echo "Sim-modus: state in $TICKET_TEAM_HOME, glab uitgeschakeld, origin = ${remote:-geen}"
exec claude --plugin-dir "$plugin" "$@"
