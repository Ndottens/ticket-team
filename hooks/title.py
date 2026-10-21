#!/usr/bin/env python3
"""Zet de tabtitel van een ticket-team-terminal: "<klant>/<map> [#<id> <korte titel>]".

Klassieke command-hook voor UserPromptSubmit en SessionStart (hooks.json). Een mod-hook op deze
events kan door andere plugins worden overgeslagen; een command-hook niet.

- Een prompt "/<plugin>:work <ticket>" koppelt deze sessie aan dat ticket in
  <tt_home>/sessions/<session_id>.json.
- Elke volgende prompt (en een hervatte sessie) zet de titel uit die koppeling: de map komt uit de
  cwd van de hook (die volgt EnterWorktree), de titel uit state.json van het ticket.
- Geen koppeling of geen ticket: geen uitvoer, de titel blijft wat hij was.
"""
import glob
import json
import os
import re
import sys

TITLE_LEN = 40


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


def find_dossier(arg):
    """Zoekt het dossier bij een /work-argument: URL, sim:<project>/<id>, of kaal nummer."""
    home = tt_home()
    m = re.search(r"https?://[^/]+/(.+?)/-/(?:issues|work_items)/(\d+)", arg)
    if m:
        return os.path.join(home, m.group(1).replace("/", "-"), m.group(2))
    m = re.match(r"sim:(.+)/(\d+)$", arg)
    if m:
        return os.path.join(home, "sim-" + m.group(1).replace("/", "-"), m.group(2))
    m = re.match(r"#?(\d+)$", arg)
    if m:
        hits = [os.path.dirname(p) for p in glob.glob(os.path.join(home, "*", m.group(1), "state.json"))]
        if len(hits) == 1:
            return hits[0]
        return os.path.join(home, "?", m.group(1))
    return None


def main():
    event = json.load(sys.stdin)
    session = event.get("session_id")
    if not session:
        return
    links = os.path.join(tt_home(), "sessions")
    link = os.path.join(links, f"{session}.json")

    prompt = event.get("prompt") or ""
    m = re.match(r"\s*/ticket-team(?:-dev)?:work\s+(\S+)", prompt)
    if m:
        dossier = find_dossier(m.group(1))
        if dossier:
            os.makedirs(links, exist_ok=True)
            ticket_id = os.path.basename(dossier)
            json.dump({"dossier": dossier, "ticket_id": ticket_id}, open(link, "w"))

    if not os.path.exists(link):
        return
    linked = json.load(open(link))
    state = {}
    state_path = os.path.join(linked["dossier"], "state.json")
    if os.path.exists(state_path):
        state = json.load(open(state_path))
    title = state.get("title") or ""
    if len(title) > TITLE_LEN:
        title = title[: TITLE_LEN - 1].rstrip() + "…"

    # De map komt uit het dossier: de cwd die de hook meekrijgt, volgt EnterWorktree niet altijd.
    folder = state.get("workspace_path") if state.get("workspace_mode") == "worktree" else None
    if not folder or not os.path.isdir(folder):
        folder = event.get("cwd") or os.getcwd()
    parts = folder.rstrip("/").split("/")
    label = f"#{linked['ticket_id']} {title}".strip()
    session_title = f"{'/'.join(parts[-2:])} [{label}]"

    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": event.get("hook_event_name", "UserPromptSubmit"),
        "sessionTitle": session_title,
    }}))


if __name__ == "__main__":
    main()
