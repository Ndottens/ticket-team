#!/usr/bin/env bash
# Toont de omgeving van ticket-team als key=value-regels:
#   tt_home         basismap voor dossiers en locks (TICKET_TEAM_HOME, standaard ~/.claude/ticket-work)
#   sim             1 als de sim-modus aan staat (TICKET_TEAM_SIM=1), anders 0
#   plugin_name     naam uit .claude-plugin/plugin.json (prefix voor subagent_type en slash-commando's)
#   plugin_version  versie uit .claude-plugin/plugin.json
#   scripts         absoluut pad van deze scripts-map
#   magebox_version versie van magebox (leeg als onbekend)
#   now             de huidige tijd (ISO) — voor de eerste state; daarna zet state-update.py de tijden
#   user_name       hoe de gebruiker aangesproken wordt (uit <tt_home>/config.json; leeg = geen naam)
#
# <tt_home>/config.json wordt bij het eerste gebruik automatisch aangemaakt (voornaam uit
# `git config user.name`) en daarna nooit meer overschreven. Het staat buiten elke repo.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
manifest="$root/.claude-plugin/plugin.json"
tt_home="${TICKET_TEAM_HOME:-$HOME/.claude/ticket-work}"
config="$tt_home/config.json"

if [ ! -f "$config" ]; then
  mkdir -p "$tt_home"
  first_name="$(git config --global user.name 2>/dev/null | awk '{print $1}' || true)"
  python3 -I -c 'import json,sys; json.dump({"user_name": sys.argv[2]}, open(sys.argv[1], "w"), indent=2); open(sys.argv[1], "a").write("\n")' "$config" "$first_name"
fi

echo "tt_home=$tt_home"
echo "user_name=$(python3 -I -c 'import json,sys
try: print(json.load(open(sys.argv[1])).get("user_name") or "")
except Exception: print("")' "$config")"
echo "sim=$([ "${TICKET_TEAM_SIM:-0}" = "1" ] && echo 1 || echo 0)"
echo "plugin_name=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$manifest")"
echo "plugin_version=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$manifest")"
echo "scripts=$root/scripts"
echo "now=$(date -Iseconds)"
echo "magebox_version=$(magebox --version 2>/dev/null | grep -o 'v[0-9][0-9.]*' | head -1 || true)"
