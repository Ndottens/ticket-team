#!/usr/bin/env bash
# Toont de omgeving van ticket-team als key=value-regels:
#   tt_home         basismap voor dossiers en locks (TICKET_TEAM_HOME, standaard ~/.claude/ticket-work)
#   sim             1 als de sim-modus aan staat (TICKET_TEAM_SIM=1), anders 0
#   plugin_name     naam uit .claude-plugin/plugin.json (prefix voor subagent_type en slash-commando's)
#   plugin_version  versie uit .claude-plugin/plugin.json
#   scripts         absoluut pad van deze scripts-map
#   magebox_version versie van magebox (leeg als onbekend)
#   now             de huidige tijd (ISO) — voor de eerste state; daarna zet state-update.py de tijden
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
manifest="$root/.claude-plugin/plugin.json"

echo "tt_home=${TICKET_TEAM_HOME:-$HOME/.claude/ticket-work}"
echo "sim=$([ "${TICKET_TEAM_SIM:-0}" = "1" ] && echo 1 || echo 0)"
echo "plugin_name=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$manifest")"
echo "plugin_version=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$manifest")"
echo "scripts=$root/scripts"
echo "now=$(date -Iseconds)"
echo "magebox_version=$(magebox --version 2>/dev/null | grep -o 'v[0-9][0-9.]*' | head -1 || true)"
