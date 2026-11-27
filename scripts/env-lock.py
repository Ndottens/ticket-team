#!/usr/bin/env python3
"""URL-lock per magebox-omgeving: wie heeft de URL, loopt er een test, welk ticket raakt de DB.

De lock is intentie, de serveer-check (env-info.py) is de waarheid. Bestand:
<tt_home>/env-locks/<env_name>.json, beschermd met flock tegen gelijktijdige sessies.

Gebruik: python3 -I env-lock.py <commando> <env_name> [argumenten]

  status   <env>                                  toon de lock (JSON)
  acquire  <env> <ticket> <map> <branch> [--force]
           URL-houder worden. Vrij of al van <ticket>: gelukt (exit 0).
           Van een ander ticket: exit 3 met de huidige houder, tenzij --force
           (alleen na een expliciet ja van de gebruiker).
  release  <env> <ticket>                         URL-houderschap en test van <ticket> loslaten
  test     <env> <ticket> start|stop              markeer dat de tester van <ticket> loopt
  db       <env> <ticket> claim|release
           het ene DB-rakende ticket per omgeving; claim door een ander ticket: exit 3

<ticket> is "<project-key>#<id>", bv. "globex-magento2#795".
Alle tijden zijn lokale ISO-tijden; een lock ouder dan 8 uur wordt in de uitvoer als "stale" gemarkeerd.
De uitvoer is aangevuld uit de dossiers en terminals: `ticket_status` en `terminal_open` (leeft de terminal van dat
ticket nog — heartbeat van de mod, max. 30 s oud) bij elke regel, en bij `test` het veld `active`: loopt er volgens
het dossier echt een test, in een terminal die nog open is (een vergeten `test stop` of een hard afgesloten terminal
laat het briefje achter, het dossier en de heartbeat niet).
"""
import datetime
import fcntl
import json
import os
import re
import sys

STALE_HOURS = 8


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


def now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def is_stale(since):
    try:
        age = datetime.datetime.now() - datetime.datetime.fromisoformat(since)
    except (TypeError, ValueError):
        return False
    return age.total_seconds() > STALE_HOURS * 3600


TEST_EVENTS = {"test_started_bg", "measure_started_bg"}
END_EVENTS = {"agent_stopped", "test_invalidated", "status_changed", "suite_replayed"}


def ends_test(entry):
    """Sluit deze history-regel een lopende test af? Een andere agent (scout, advisor) die klaar is, doet dat niet."""
    event = entry.get("event")
    if event == "agent_finished":
        return str(entry.get("description") or "").startswith("tester")
    return event in END_EVENTS


def dossier_state(ticket):
    """state.json van het ticket achter een ticket-key (<project-key>#<id>), of None."""
    project, _, ticket_id = ticket.rpartition("#")
    path = os.path.join(tt_home(), project, ticket_id, "state.json")
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def test_running(state):
    """Loopt er volgens het dossier echt een test? De laatste test-start moet na de laatste afronding komen."""
    last = None
    for h in state.get("history", []):
        if h.get("event") in TEST_EVENTS:
            last = "test"
        elif ends_test(h) and last == "test":
            last = "done"
    return last == "test"


HEARTBEAT_SECONDS = 30


def alive_tickets():
    """Tickets met een terminal die nog leeft: de mod schrijft elke 5 s <tt_home>/heartbeats/<sessie>.json."""
    folder = os.path.join(tt_home(), "heartbeats")
    alive = set()
    now = datetime.datetime.now().timestamp()
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        path = os.path.join(folder, name)
        try:
            if now - os.path.getmtime(path) <= HEARTBEAT_SECONDS:
                alive.add(json.load(open(path)).get("ticket"))
        except (OSError, ValueError):
            continue
    return alive


def annotate(lock):
    """Vult de lock aan met wat de dossiers en terminals zeggen: het briefje kan achterlopen.

    `ticket_status` komt uit het dossier; `terminal_open` zegt of de terminal van dat ticket nog leeft (heartbeat);
    `test.active` is alleen waar als het dossier een lopende test toont én die terminal nog open is.
    """
    alive = alive_tickets()
    for key in ("holder", "test", "db"):
        entry = lock.get(key)
        if not entry:
            continue
        entry["stale"] = is_stale(entry.get("since"))
        state = dossier_state(entry.get("ticket", ""))
        entry["ticket_status"] = state.get("status") if state else None
        entry["terminal_open"] = entry.get("ticket") in alive
        if key == "test":
            entry["active"] = bool(state) and test_running(state) and entry["terminal_open"]
    return lock


def main():
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    cmd, env = sys.argv[1], sys.argv[2]
    rest = [a for a in sys.argv[3:] if a != "--force"]
    force = "--force" in sys.argv
    if not re.fullmatch(r"[A-Za-z0-9._-]+", env):
        sys.exit(f"FOUT: {env!r} is geen omgevingsnaam. Geef env_name (bv. 'globex.magento2', uit "
                 f"env-info.py), geen pad.")
    expected = {"status": 0, "acquire": 3, "release": 1, "test": 2, "db": 2}
    if cmd in expected and len(rest) < expected[cmd]:
        sys.exit(f"FOUT: {cmd} verwacht {expected[cmd]} argument(en) na de omgevingsnaam; zie het gebruik bovenaan.")

    folder = os.path.join(tt_home(), "env-locks")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{env}.json")

    with open(path + ".flock", "w") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        lock = json.load(open(path)) if os.path.exists(path) else {}
        lock.setdefault("env_name", env)
        lock.setdefault("holder", None)
        lock.setdefault("test", None)
        lock.setdefault("db", None)
        code = 0

        if cmd == "status":
            pass
        elif cmd == "acquire":
            ticket, target, branch = rest[0], rest[1], rest[2]
            holder = lock["holder"]
            if holder and holder["ticket"] != ticket and not force:
                code = 3
            else:
                if holder and holder["ticket"] != ticket and lock["test"]:
                    lock["test"] = None  # de gebruiker koos ervoor de lopende test te onderbreken
                lock["holder"] = {"ticket": ticket, "folder": target, "branch": branch, "since": now()}
        elif cmd == "release":
            ticket = rest[0]
            if lock["holder"] and lock["holder"]["ticket"] == ticket:
                lock["holder"] = None
            if lock["test"] and lock["test"]["ticket"] == ticket:
                lock["test"] = None
        elif cmd == "test":
            ticket, action = rest[0], rest[1]
            if action == "start":
                lock["test"] = {"ticket": ticket, "since": now()}
            elif lock["test"] and lock["test"]["ticket"] == ticket:
                lock["test"] = None
        elif cmd == "db":
            ticket, action = rest[0], rest[1]
            current = lock["db"]
            if action == "claim":
                if current and current["ticket"] != ticket and not force:
                    code = 3
                else:
                    lock["db"] = {"ticket": ticket, "since": now()}
            elif current and current["ticket"] == ticket:
                lock["db"] = None
        else:
            print(f"onbekend commando: {cmd}", file=sys.stderr)
            sys.exit(2)

        if code == 0 and cmd != "status":
            lock["updated_at"] = now()
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(lock, f, indent=2)
            os.replace(tmp, path)

    print(json.dumps(annotate(lock), indent=2))
    sys.exit(code)


if __name__ == "__main__":
    main()
