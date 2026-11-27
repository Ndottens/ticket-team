#!/usr/bin/env python3
"""Werkt state.json van een ticket bij: velden zetten en history-regels toevoegen, in één atomaire schrijfactie.

Gebruik: python3 -I state-update.py <state.json> [set:<veld>=<json-waarde>]... [event:<naam>=<toelichting>]...

  set:status="building"           een veld zetten (waarde is JSON: "tekst", 3, true, null, [...])
  set:workspace_path="/abs/pad"
  event:worktree_created=/abs/pad   history-regel; toelichting is vrije tekst (leeg = null)

Elke history-regel krijgt automatisch `at` (nu) en `plugin_version` (uit de state). `updated_at` wordt altijd
gezet. Een gewijzigde `status` krijgt vanzelf een `status_changed`-regel (<oud> → <nieuw>), vóór de opgegeven events.
Bestaat bedoeld zodat de orchestrator de state ook vanuit een worktree-sessie kan bijwerken (inline Python met een
heredoc weigert Claude Code daar).
"""
import datetime
import json
import os
import sys


def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()


def main():
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    path = sys.argv[1]
    state = json.load(open(path))
    old_status = state.get("status")
    events = []

    for arg in sys.argv[2:]:
        kind, _, rest = arg.partition(":")
        key, sep, value = rest.partition("=")
        if not sep or not key:
            sys.exit(f"FOUT: ongeldig argument {arg!r} (verwacht set:<veld>=<json> of event:<naam>=<tekst>)")
        if kind == "set":
            try:
                state[key] = json.loads(value)
            except json.JSONDecodeError:
                sys.exit(f"FOUT: waarde van {key} is geen geldige JSON: {value!r} (tekst tussen dubbele quotes)")
        elif kind == "event":
            events.append((key, value or None))
        else:
            sys.exit(f"FOUT: onbekend soort argument {kind!r}")

    stamp = now()
    version = state.get("plugin_version")
    history = state.setdefault("history", [])
    if state.get("status") != old_status:
        history.append({"at": stamp, "event": "status_changed", "description": f"{old_status} → {state.get('status')}",
                        "plugin_version": version})
    for name, description in events:
        history.append({"at": stamp, "event": name, "description": description, "plugin_version": version})
    state["updated_at"] = stamp

    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)
    print(f"OK: status {state.get('status')}, {len(events) + (state.get('status') != old_status)} history-regel(s)")


if __name__ == "__main__":
    main()
