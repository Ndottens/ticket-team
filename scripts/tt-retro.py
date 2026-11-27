#!/usr/bin/env python3
"""Harde signalen voor de procesretrospective, in één overzicht (vervangt het langslopen van bestanden en history).

De orchestrator schrijft de retro zelf: alleen hij zag in de chat waar de gebruiker bijstuurde. Dit script geeft
hem de rest — rondes, history-gebeurtenissen, feedbackbestanden en verbruik — zodat hij daar geen losse beurten aan
kwijt is. Zijn er geen signalen, dan zegt het script SOEPEL; dan volstaat een korte retro (tenzij de orchestrator
in de chat iets zag dat niet in de bestanden staat).

Gebruik: python3 -I tt-retro.py <dossier>
"""
import collections
import glob
import json
import os
import subprocess
import sys

SIGNAL_EVENTS = {
    "user_feedback": "feedback van de gebruiker buiten een checkpoint",
    "scope_question": "scope-/beslisvragen",
    "scope_extended": "scope-uitbreidingen",
    "agent_stopped": "afgebroken agents",
    "test_invalidated": "ongeldige testrondes (URL gewisseld)",
    "handover": "handovers naar de gebruiker",
    "url_wait": "wachten op de URL",
}
FEEDBACK_FILES = {
    "plan-feedback.md": "planrevisies (waarom was het plan niet goed genoeg?)",
    "test-feedback.md": "test-fixrondes (wat kwam de tester laat tegen?)",
    "clarifications.md": "vragen bij de intake",
    "diagnosis.md": "bewijsronde(s) voor een bug",
}


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    dossier = os.path.abspath(sys.argv[1])
    state = json.load(open(os.path.join(dossier, "state.json")))
    history = state.get("history", [])
    counts = collections.Counter(h.get("event") for h in history)
    plan_rounds = len(glob.glob(os.path.join(dossier, "plan-ronde-*.md"))) + 1
    test_rounds, review_rounds = state.get("test_rounds") or 0, state.get("review_rounds") or 0
    checkpoints = [h.get("description") or "" for h in history if h.get("event") == "checkpoint_answered"]
    corrections = [c for c in checkpoints if any(w in c.lower() for w in ("aanpassen", "problemen", "plan klopt niet"))]
    versions = state.get("plugin_versions") or [state.get("plugin_version")]

    print(f"Ticket #{state.get('ticket_id')} · type {state.get('type')} · versie(s) {' → '.join(v for v in versions if v)}")
    print(f"Rondes: plan {plan_rounds}, test {test_rounds}, review {review_rounds}")
    signals = []
    if plan_rounds > 1:
        signals.append(f"{plan_rounds - 1} planrevisie(s)")
    if test_rounds:
        signals.append(f"{test_rounds} gefaalde testronde(s)")
    if review_rounds:
        signals.append(f"{review_rounds} reviewronde(s) met wijzigingen")
    if corrections:
        signals.append(f"{len(corrections)} bijsturing(en) bij een checkpoint: " + " | ".join(corrections[:3]))
    for event, label in SIGNAL_EVENTS.items():
        if counts.get(event):
            signals.append(f"{counts[event]}× {label}")
    for name, label in FEEDBACK_FILES.items():
        if os.path.exists(os.path.join(dossier, name)) and not (name == "plan-feedback.md" and plan_rounds > 1):
            signals.append(f"{name} aanwezig: {label}")
    usage = subprocess.run(["python3", "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "usage-report.py"),
                            dossier], capture_output=True, text=True).stdout.strip()
    print("Signalen:" if signals else "SOEPEL: geen harde signalen in state en dossier.")
    for s in signals:
        print(f"  - {s}")
    if usage:
        print("Verbruik:")
        for line in usage.splitlines()[:16]:
            print("  " + line)


if __name__ == "__main__":
    main()
