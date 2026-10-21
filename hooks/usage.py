#!/usr/bin/env python3
"""Legt het tokenverbruik van een ticket-team-sessie vast in het dossier: <dossier>/usage.json.

Klassieke command-hook op Stop (na elke beurt van de hoofdsessie). Kost geen modeltokens: het script draait
buiten het model, print niets (dus niets komt in de context) en eindigt altijd met exit 0. Fouten gaan naar
<tt_home>/usage-errors.log.

- Welke sessie bij welk ticket hoort, staat in <tt_home>/sessions/<session_id>.json (gezet door title.py).
- Het rekent elke keer alles opnieuw uit uit het sessielogboek (transcript + subagents/), nooit optellen bij
  een vorige stand: twee keer draaien geeft hetzelfde. Is geen enkel logboek veranderd sinds de vorige keer,
  dan doet het niets.
- Per sessie: de orchestrator (hoofdsessie) per fase (de status in state.json op het moment van het bericht),
  en elke agent afzonderlijk (type, beschrijving, model). Overal: input, output, cache gelezen, cache
  geschreven, aantal API-calls, het aantal aanroepen per tool, en `usd`: de API-waarde. Die komt uit Claude
  Code's eigen `cost-state` in het logboek (wat /usage toont), verdeeld naar rato van de gewogen tokens. Op een
  abonnement betaal je dit bedrag niet, maar het is de maat waarmee ook de abonnementslimiet volloopt. Een ticket dat over meerdere sessies loopt
  (hervatten), heeft meerdere sessies in usage.json; `totals` telt ze op.
"""
import bisect
import glob
import json
import os
import sys
import traceback
from collections import Counter

FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
SHORT = {"input_tokens": "input", "output_tokens": "output",
         "cache_read_input_tokens": "cache_read", "cache_creation_input_tokens": "cache_write"}


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


# Relatieve prijs per tokensoort (Anthropic: cache lezen 0,1×, cache schrijven 1,25×, output 5× de inputprijs).
# Alleen de verhouding telt: het bedrag zelf komt uit Claude Code's eigen `cost-state` in het sessielogboek.
WEIGHT = {"input": 1.0, "cache_write": 1.25, "cache_read": 0.1, "output": 5.0}


def empty():
    return {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "api_calls": 0, "tools": {},
            "weighted": {}, "usd": None}


def weight(usage):
    return sum(WEIGHT[SHORT[field]] * (usage.get(field, 0) or 0) for field in FIELDS)


def add(bucket, usage, tools, model):
    for field in FIELDS:
        bucket[SHORT[field]] += usage.get(field, 0) or 0
    bucket["api_calls"] += 1
    counter = Counter(bucket["tools"])
    counter.update(tools)
    bucket["tools"] = dict(counter)
    bucket["weighted"][model] = bucket["weighted"].get(model, 0) + weight(usage)


def merge(into, other):
    for key in ("input", "output", "cache_read", "cache_write", "api_calls"):
        into[key] += other.get(key, 0)
    counter = Counter(into["tools"])
    counter.update(other.get("tools", {}))
    into["tools"] = dict(counter)
    if other.get("usd") is not None:
        into["usd"] = (into.get("usd") or 0) + other["usd"]


def session_cost(path):
    """De laatste `cost-state` van Claude Code in het logboek: totaalbedrag en bedrag per model (USD), of None."""
    last = None
    with open(path) as f:
        for line in f:
            if '"cost-state"' in line:
                try:
                    last = json.loads(line)
                except ValueError:
                    continue
    if not last:
        return None
    return {"total": last.get("totalCostUSD"),
            "models": {m: u.get("costUSD", 0) for m, u in (last.get("modelUsage") or {}).items()}}


def rate_per_model(buckets, cost):
    """USD per gewogen token, per model: het bedrag van Claude Code gedeeld door alle gewogen tokens van de sessie."""
    total_weight = Counter()
    for b in buckets:
        total_weight.update(b["weighted"])
    return {m: cost["models"][m] / w for m, w in total_weight.items() if w and m in cost["models"]}


def price(bucket, rate):
    bucket["usd"] = round(sum(rate.get(m, 0) * w for m, w in bucket["weighted"].items()), 4)


def assistant_messages(path):
    """Unieke assistant-berichten (een bericht kan meerdere regels beslaan) met timestamp, usage, model en tools."""
    seen = {}
    with open(path) as f:
        for line in f:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            msg = row.get("message")
            if row.get("type") != "assistant" or not isinstance(msg, dict) or not msg.get("usage"):
                continue
            key = msg.get("id") or row.get("requestId") or row.get("uuid")
            entry = seen.setdefault(key, {"at": row.get("timestamp", ""), "usage": msg["usage"],
                                          "model": msg.get("model"), "tools": Counter()})
            entry["usage"] = msg["usage"]  # de laatste regel van een bericht heeft de definitieve telling
            for block in msg.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    entry["tools"][block.get("name")] += 1
    return list(seen.values())


def phase_timeline(state):
    """[(tijdstip, status)] uit de history: de status geldt vanaf dat moment."""
    points = [("", "new")]
    for h in state.get("history", []):
        if h.get("event") == "status_changed" and "→" in (h.get("description") or ""):
            points.append((h.get("at", ""), h["description"].split("→")[-1].strip()))
    return points


def to_utc_key(stamp):
    # Transcripts gebruiken UTC met Z, state.json soms een lokale offset: vergelijk op UTC.
    from datetime import datetime, timezone
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    except (ValueError, AttributeError):
        return stamp or ""


def main():
    event = json.load(sys.stdin)
    session = event.get("session_id")
    transcript = event.get("transcript_path")
    home = tt_home()
    link = os.path.join(home, "sessions", f"{session}.json")
    if not session or not transcript or not os.path.exists(link) or not os.path.exists(transcript):
        return
    dossier = json.load(open(link))["dossier"]
    state_path = os.path.join(dossier, "state.json")
    if not os.path.exists(state_path):
        return

    sub_dir = transcript[: -len(".jsonl")] + "/subagents"
    files = [transcript] + sorted(glob.glob(os.path.join(sub_dir, "*.jsonl")))
    stamp = {f: os.path.getmtime(f) for f in files}

    out_path = os.path.join(dossier, "usage.json")
    usage = json.load(open(out_path)) if os.path.exists(out_path) else {"sessions": {}}
    previous = usage["sessions"].get(session, {})
    if previous.get("_mtimes") == {os.path.basename(f): t for f, t in stamp.items()}:
        return  # niets veranderd

    state = json.load(open(state_path))
    timeline = [(to_utc_key(at), status) for at, status in phase_timeline(state)]
    keys = [k for k, _ in timeline]

    orchestrator = {"total": empty(), "phases": {}, "models": Counter()}
    for m in assistant_messages(transcript):
        idx = max(bisect.bisect_right(keys, to_utc_key(m["at"])) - 1, 0)
        phase = timeline[idx][1]
        add(orchestrator["total"], m["usage"], m["tools"], m["model"])
        add(orchestrator["phases"].setdefault(phase, empty()), m["usage"], m["tools"], m["model"])
        orchestrator["models"][m["model"]] += 1
    orchestrator["models"] = dict(orchestrator["models"])

    agents = []
    for f in files[1:]:
        meta_path = f[: -len(".jsonl")] + ".meta.json"
        meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
        bucket, models, first = empty(), Counter(), None
        for m in assistant_messages(f):
            add(bucket, m["usage"], m["tools"], m["model"])
            models[m["model"]] += 1
            first = first or m["at"]
        agents.append({"agent_type": meta.get("agentType", "?"), "description": meta.get("description"),
                       "started": first, "models": dict(models), **bucket})

    # API-waarde: het bedrag dat Claude Code zelf berekende (cost-state), verdeeld naar rato van de gewogen tokens.
    # Op een abonnement betaal je dit niet; het is de maat waarmee ook de abonnementslimiet volloopt.
    cost = session_cost(transcript)
    if cost:
        rate = rate_per_model([orchestrator["total"], *agents], cost)
        for bucket in [orchestrator["total"], *agents, *orchestrator["phases"].values()]:
            price(bucket, rate)

    usage["sessions"][session] = {
        "_mtimes": {os.path.basename(f): t for f, t in stamp.items()},
        "session_usd": cost["total"] if cost else None,
        "orchestrator": orchestrator,
        "agents": agents,
    }

    totals = {"all": empty(), "orchestrator": empty(), "by_agent_type": {}, "by_phase": {}}
    for s in usage["sessions"].values():
        merge(totals["orchestrator"], s["orchestrator"]["total"])
        merge(totals["all"], s["orchestrator"]["total"])
        for phase, b in s["orchestrator"]["phases"].items():
            merge(totals["by_phase"].setdefault(phase, empty()), b)
        for a in s["agents"]:
            merge(totals["by_agent_type"].setdefault(a["agent_type"], empty()), a)
            merge(totals["all"], a)
    usage["totals"] = totals
    usage["ticket"] = {k: state.get(k) for k in ("ticket_id", "ticket_project", "type", "status", "workspace_mode",
                                                   "test_rounds", "review_rounds", "plugin_version")}

    tmp = out_path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(usage, f, indent=1)
    os.replace(tmp, out_path)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        try:
            with open(os.path.join(tt_home(), "usage-errors.log"), "a") as log:
                log.write(traceback.format_exc() + "\n")
        except OSError:
            pass
    sys.exit(0)
