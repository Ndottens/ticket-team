#!/usr/bin/env python3
"""Verplaatst verwerkte leerpunten uit process-learnings.md naar process-learnings-archive.md.

Alleen voor de gebruiker: de orchestrator draait dit nooit. Een blok telt als verwerkt als het een regel
`**Verwerkt:** …` heeft (zo streept de gebruiker af, met datum en plugin-commit). Er verdwijnt niets: elk blok gaat
woordelijk naar het archief, in dezelfde volgorde. Open blokken blijven staan.

Gebruik: python3 -I learnings-archive.py [--dry-run]
"""
import os
import re
import sys


def main():
    home = os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")
    path = os.path.join(home, "process-learnings.md")
    archive = os.path.join(home, "process-learnings-archive.md")
    if not os.path.exists(path):
        print(f"Geen {path}")
        return
    text = open(path).read()
    parts = re.split(r"(?m)^(?=## )", text)
    head, blocks = parts[0], parts[1:]
    done = [b for b in blocks if re.search(r"(?m)^\*\*Verwerkt:\*\*", b)]
    open_blocks = [b for b in blocks if b not in done]
    print(f"{len(done)} verwerkt, {len(open_blocks)} open")
    if "--dry-run" in sys.argv or not done:
        return
    exists = os.path.exists(archive)
    with open(archive, "a") as f:
        if not exists:
            f.write("# Archief: verwerkte proces-leerpunten\n\nVerplaatst uit process-learnings.md door "
                    "learnings-archive.py; woordelijk, in de oorspronkelijke volgorde.\n\n")
        f.write("".join(b if b.endswith("\n") else b + "\n" for b in done))
    tmp = path + ".tmp"
    open(tmp, "w").write(head + "".join(open_blocks))
    os.replace(tmp, path)
    print(f"Verplaatst naar {archive}")


if __name__ == "__main__":
    main()
