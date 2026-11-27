#!/usr/bin/env python3
"""SubagentStop-hook voor agents van deze plugin. Kost geen modeltokens: print niets, eindigt altijd met exit 0;
fouten gaan naar <tt_home>/usage-errors.log.

1. Mocht een agent niet naar WORK_DIR schrijven, dan staat zijn bestand in zijn antwoord tussen
   `=== BEGIN <naam> ===` en `=== END <naam> ===`. Deze hook schrijft dat blok letterlijk weg in het dossier, zodat
   de orchestrator het niet hoeft over te tikken (dat kostte de duurste soort tokens). Welke bestanden zo zijn
   weggeschreven, staat in <dossier>/.agent-fallback.json; `tt.py done` meldt het en ruimt het marker op.
2. Na een tester haalt hij de testmarkering uit de URL-lock (de orchestrator vergat dat in de simulatie) — behalve
   na een parallelle tester, want dan lopen er nog andere.

Een sessie zonder ticketkoppeling, of een dossier zonder state.json (nog niet aangemaakt, gearchiveerd), is geen
fout: dan doet de hook niets.
"""
import json
import os
import re
import subprocess
import sys
import traceback

BLOCK = re.compile(r"^=== BEGIN ([A-Za-z0-9._-]+\.md) ===\s*\n(.*?)\n=== END \1 ===\s*$", re.S | re.M)


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


def last_message(event):
    """De laatste tekst van de agent: uit het event, anders uit zijn transcript."""
    text = event.get("last_assistant_message")
    if isinstance(text, str) and text:
        return text
    path = event.get("agent_transcript_path")
    if not path and event.get("transcript_path") and event.get("agent_id"):
        stem = os.path.splitext(event["transcript_path"])[0]
        path = os.path.join(stem, "subagents", f"agent-{event['agent_id']}.jsonl")
    if not path or not os.path.exists(path):
        return ""
    last = ""
    for line in open(path):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        content = message.get("content")
        parts = [content] if isinstance(content, str) else [
            b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text"]
        joined = "\n".join(p for p in parts if p)
        if joined.strip():
            last = joined
    return last


def parallel(event):
    """Een parallelle tester (beschrijving met "(parallel)"): de andere testers lopen nog, dus de testmarkering blijft
    staan; de orchestrator haalt hem weg met `tt.py test-end` als ze allemaal klaar zijn."""
    if not event.get("transcript_path") or not event.get("agent_id"):
        return False
    meta = os.path.join(os.path.splitext(event["transcript_path"])[0], "subagents", f"agent-{event['agent_id']}.meta.json")
    try:
        return "(parallel)" in str(json.load(open(meta)).get("description", ""))
    except (OSError, ValueError):
        return False


def write_fallback_blocks(dossier, text):
    written = []
    for name, body in BLOCK.findall(text):
        name = os.path.basename(name)
        body = body.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
        with open(os.path.join(dossier, name), "w") as f:
            f.write(body.rstrip() + "\n")
        written.append(name)
    if written:
        marker = os.path.join(dossier, ".agent-fallback.json")
        previous = []
        if os.path.exists(marker):
            try:
                previous = json.load(open(marker)).get("files", [])
            except ValueError:
                previous = []
        json.dump({"files": previous + written}, open(marker, "w"))


def main():
    event = json.load(sys.stdin)
    agent_type = str(event.get("agent_type", ""))
    if not re.match(r"ticket-team(-dev)?:", agent_type):
        return
    link = os.path.join(tt_home(), "sessions", f"{event.get('session_id')}.json")
    if not os.path.exists(link):
        return
    dossier = json.load(open(link)).get("dossier")
    state_path = os.path.join(dossier or "", "state.json")
    if not dossier or not os.path.exists(state_path):
        return
    write_fallback_blocks(dossier, last_message(event))
    if not agent_type.endswith(":tester") or parallel(event):
        return
    state = json.load(open(state_path))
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
