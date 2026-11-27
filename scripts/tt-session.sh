#!/usr/bin/env bash
# Start Claude Code voor ticketwerk met alle andere plugins uit, zodat hun skills en agents niet bij elke beurt
# van de orchestrator in de context staan. Alleen voor deze sessie; je gewone settings blijven ongewijzigd.
#
# Gebruik: bash tt-session.sh [extra argumenten voor claude]
#   bv. een alias:  alias ctt='bash ~/workspace/prive/ai-work/scripts/tt-session.sh'
#
# Controleer na de start met /context dat de andere plugins echt weg zijn: of --settings enabledPlugins
# overschrijft, hangt af van de versie van Claude Code.
set -euo pipefail

settings="$HOME/.claude/settings.json"
overrides="$(python3 -I - "$settings" <<'EOF'
import json, os, sys
path = sys.argv[1]
enabled = json.load(open(path)).get("enabledPlugins", {}) if os.path.exists(path) else {}
off = {name: False for name, on in enabled.items() if on and not name.startswith("ticket-team")}
print(json.dumps({"enabledPlugins": off}))
EOF
)"
exec claude --settings "$overrides" "$@"
