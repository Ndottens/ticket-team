#!/usr/bin/env python3
"""SubagentStop-hook: haalt de testmarkering uit de URL-lock zodra een tester van dit ticket klaar is.

De orchestrator hoort `env-lock.py test … stop` zelf te doen, maar vergat het in de simulatie (S2), waarna een andere
terminal een "lopende test" zag die al lang klaar was. Deze hook doet het deterministisch. Kost geen modeltokens:
print niets, eindigt altijd met exit 0; fouten gaan naar <tt_home>/usage-errors.log.
"""
import json
import os
import subprocess
import sys
import traceback


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


def main():
    event = json.load(sys.stdin)
    if not str(event.get("agent_type", "")).endswith(":tester"):
        return
    link = os.path.join(tt_home(), "sessions", f"{event.get('session_id')}.json")
    if not os.path.exists(link):
        return
    dossier = json.load(open(link))["dossier"]
    state = json.load(open(os.path.join(dossier, "state.json")))
    env_name = state.get("env_name")
    if not env_name:
        return
    ticket_key = f"{os.path.basename(os.path.dirname(dossier))}#{state.get('ticket_id')}"
    lock = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "env-lock.py")
    subprocess.run(["python3", "-I", lock, "test", env_name, ticket_key, "stop"], capture_output=True, timeout=20)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        try:
            with open(os.path.join(tt_home(), "usage-errors.log"), "a") as log:
                log.write("agent-stop.py\n" + traceback.format_exc() + "\n")
        except OSError:
            pass
    sys.exit(0)
