#!/usr/bin/env python3
"""Het directe commando /tt van de ticket-team-mod: overzicht en URL-wissel zonder modelbeurt (0 tokens).

Gebruik: python3 -I tt-cmd.py <map> [<doel> [--force]]

  zonder doel   overzicht: waar de URL naar wijst, de lock, en de tickets van dit project met hun map en status
  <doel>        de URL omzetten: een ticket-ID (zijn worktree), of base/main/master/develop/<naam hoofdcheckout>
  --force       ook als er volgens het dossier van een ander ticket nog een test loopt

Dat de gebruiker het commando typt, is het ja voor de wissel (ijzeren regel 9). Alleen een lopende test van een
ander ticket vraagt een expliciete --force, want die test wordt dan ongeldig.
Uitvoer: platte tekst, kort.
"""
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


def run_json(*argv):
    out = subprocess.run(list(argv), capture_output=True, text=True)
    try:
        return json.loads(out.stdout), out
    except ValueError:
        return None, out


def tickets_of(main):
    found = []
    for path in glob.glob(os.path.join(tt_home(), "*", "*", "state.json")):
        try:
            s = json.load(open(path))
        except (OSError, ValueError):
            continue
        if s.get("repo_path") != main:
            continue
        key = f"{os.path.basename(os.path.dirname(os.path.dirname(path)))}#{s.get('ticket_id')}"
        ws = s.get("workspace_path") if s.get("workspace_mode") == "worktree" else None
        found.append({"key": key, "id": str(s.get("ticket_id")), "title": s.get("title") or "",
                      "status": s.get("status"), "branch": s.get("branch"),
                      "folder": ws if ws and os.path.isdir(ws) else None,
                      "label": "(checkout)" if s.get("workspace_mode") != "worktree"
                               else ("(nog geen)" if not ws else "(opgeruimd)")})
    return sorted(found, key=lambda t: t["id"])


def overview(info, lock, tickets):
    base = lambda p: os.path.basename(p) if p else "—"
    lines = [f"URL {info['test_url']} → {base(info['served_root'])} ({info.get('served_branch') or '?'})"]
    holder, test, db = lock.get("holder"), lock.get("test"), lock.get("db")
    lines.append("Lock: " + (f"{holder['ticket']} sinds {holder['since'][11:16]}" + (" (oud)" if holder.get("stale") else "")
                             if holder else "vrij")
                 + (f" · test loopt ({test['ticket']})" if test and test.get("active") else "")
                 + (f" · DB: {db['ticket']}" if db else ""))
    if info.get("consistent") is False:
        lines.append(f"⚠ marker zegt {info.get('marker')}: lock/vhost kloppen niet met wat de URL serveert")
    lines.append("")
    if not tickets:
        lines.append("Geen tickets van dit project.")
    for t in tickets:
        here = " ← URL" if t["folder"] and t["folder"] == info["served_root"] else ""
        lines.append(f"#{t['id']:<5} {t['status']:<18} {base(t['folder']) if t['folder'] else t['label']:<18} {t['title'][:45]}{here}")
    lines.append("")
    lines.append("Wisselen: /tt <ticket-id> · /tt base")
    return "\n".join(lines)


def main():
    args = [a for a in sys.argv[1:] if a != "--force"]
    force = "--force" in sys.argv
    if not args:
        print("gebruik: tt-cmd.py <map> [<doel> [--force]]")
        sys.exit(2)
    info, out = run_json("python3", "-I", os.path.join(HERE, "env-info.py"), args[0])
    if not info or info.get("error"):
        print((info or {}).get("error") or out.stderr.strip() or "Geen magebox-project in deze map.")
        return
    lock, _ = run_json("python3", "-I", os.path.join(HERE, "env-lock.py"), "status", info["env_name"])
    lock = lock or {}
    tickets = tickets_of(info["main"])

    if len(args) == 1:
        print(overview(info, lock, tickets))
        return

    target_arg = args[1].lstrip("#")
    main_name = os.path.basename(info["main"])
    if target_arg in ("base", "main", "master", "develop", main_name, "hoofdcheckout"):
        target, ticket = info["main"], None
    else:
        ticket = next((t for t in tickets if t["id"] == target_arg), None)
        if not ticket or not ticket["folder"]:
            print(f"Geen worktree voor #{target_arg}. Wel: " +
                  (", ".join(f"#{t['id']}" for t in tickets if t["folder"]) or "geen") + ", of base.")
            return
        target = ticket["folder"]

    if info["served_root"] == target and info.get("consistent") is not False:
        print(f"De URL wijst al naar {os.path.basename(target)}.")
        return
    test = lock.get("test")
    if test and test.get("active") and (not ticket or test["ticket"] != ticket["key"]) and not force:
        print(f"Er loopt een test van {test['ticket']} (sinds {test['since'][11:16]}); die wordt ongeldig als je wisselt.\n"
              f"Toch wisselen: /tt {args[1]} --force")
        return

    env = info["env_name"]
    holder = lock.get("holder")
    if ticket:
        subprocess.run(["python3", "-I", os.path.join(HERE, "env-lock.py"), "acquire", env, ticket["key"],
                        target, ticket["branch"] or "?", "--force"], capture_output=True)
    elif holder:
        subprocess.run(["python3", "-I", os.path.join(HERE, "env-lock.py"), "release", env, holder["ticket"]],
                       capture_output=True)
    sw = subprocess.run(["bash", os.path.join(HERE, "url-switch.sh"), target], capture_output=True, text=True)
    if sw.returncode != 0:
        print("Wisselen mislukt: " + (sw.stderr.strip().splitlines() or ["onbekende fout"])[-1])
        return
    warn = [l for l in sw.stderr.splitlines() if l.startswith("WAARSCHUWING")]
    print(f"URL {info['test_url']} → {os.path.basename(target)}"
          + (f" (#{ticket['id']})" if ticket else " (base)")
          + ". Redis-cache van alle projecten geleegd; eerste paginabezoek traag."
          + ("\n" + "\n".join(warn) if warn else ""))


if __name__ == "__main__":
    main()
