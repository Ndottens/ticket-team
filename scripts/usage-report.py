#!/usr/bin/env python3
"""Verbruik over tickets heen, voor analyse en optimalisatie (leest alle <tt_home>/*/*/usage.json).

Gebruik: python3 -I usage-report.py [<ticket-map> | --all] [--top N]

  <ticket-map>   één dossier: verdeling per agent, per fase en de meest gebruikte tools
  --all          alle dossiers: totaal, gemiddelde per ticket, per agent, per fase, per tickettype, tools

"Verbruik" is de API-waarde in dollars: het bedrag dat Claude Code zelf berekent (/usage), verdeeld over agents en
fases. Op een abonnement betaal je dit niet, maar je limiet loopt er wel mee vol — het is dus de eerlijke maat om
onderdelen te vergelijken. "Aandeel" is het deel van het totaal. Ontbreekt de API-waarde (oude sessie), dan is het
aandeel berekend op gewogen tokens. De uitvoer is kort, zodat hij in een sessie weinig kost.
"""
import glob
import json
import os
import sys
from collections import Counter

WEIGHT = {"input": 1.0, "cache_write": 1.25, "cache_read": 0.1, "output": 5.0}


def tt_home():
    return os.environ.get("TICKET_TEAM_HOME") or os.path.expanduser("~/.claude/ticket-work")


def add(into, b):
    for key in ("input", "output", "cache_read", "cache_write", "api_calls"):
        into[key] = into.get(key, 0) + b.get(key, 0)
    into["weight"] = into.get("weight", 0) + sum(WEIGHT[k] * b.get(k, 0) for k in WEIGHT)
    if b.get("usd") is not None:
        into["usd"] = into.get("usd", 0) + b["usd"]
    into.setdefault("tools", Counter()).update(b.get("tools", {}))


def k(n):
    return f"{n / 1_000_000:.1f}M" if n >= 1_000_000 else f"{n / 1000:.0f}k"


def table(title, buckets, total):
    use_usd = all(b.get("usd") is not None for b in buckets.values()) and total.get("usd")
    measure = (lambda b: b["usd"]) if use_usd else (lambda b: b["weight"])
    whole = measure(total) or 1
    lines = [f"\n**{title}**\n", "| | verbruik | aandeel | calls |", "|---|---|---|---|"]
    for name, b in sorted(buckets.items(), key=lambda kv: -measure(kv[1])):
        value = f"${b['usd']:.2f}" if use_usd else "—"
        lines.append(f"| {name} | {value} | {100 * measure(b) / whole:.0f}% | {b['api_calls']} |")
    return lines


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    top = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 8
    if args and not sys.argv[1].startswith("--"):
        files = [os.path.join(args[0], "usage.json")]
    else:
        files = glob.glob(os.path.join(tt_home(), "*", "*", "usage.json"))
    files = [f for f in files if os.path.exists(f)]
    if not files:
        print("Nog geen usage.json gevonden (wordt per beurt bijgehouden door de Stop-hook).")
        return

    total, by_agent, by_phase, by_type, tools = {}, {}, {}, {}, Counter()
    for f in files:
        u = json.load(open(f))
        t = u.get("totals", {})
        add(total, t.get("all", {}))
        add(by_agent.setdefault("orchestrator", {}), t.get("orchestrator", {}))
        for name, b in t.get("by_agent_type", {}).items():
            add(by_agent.setdefault(name.split(":")[-1], {}), b)
        for name, b in t.get("by_phase", {}).items():
            add(by_phase.setdefault(name, {}), b)
        add(by_type.setdefault(u.get("ticket", {}).get("type") or "?", {}), t.get("all", {}))
        tools.update(t.get("all", {}).get("tools", {}))

    n = len(files)
    usd = total.get("usd")
    head = f"## Verbruik — {n} ticket(s)\n\n"
    head += (f"Totaal ${usd:.2f} API-waarde" + (f", gemiddeld ${usd / n:.2f} per ticket" if n > 1 else "")
             if usd else "Totaal: geen API-waarde beschikbaar (oude sessies); aandelen op gewogen tokens")
    head += f" · {total['api_calls']} calls · output {k(total['output'])}, cache {k(total['cache_read'])}"
    out = [head, "", "_API-waarde = wat het via de API had gekost; op een abonnement betaal je dit niet, maar je limiet "
                     "loopt er wel mee vol._"]
    out += table("Per agent", by_agent, total)
    out += table("Orchestrator per fase", by_phase, total)
    if n > 1:
        out += table("Per tickettype", by_type, total)
    out += ["", "**Meest gebruikte tools** (aanroepen): "
            + ", ".join(f"{name.replace('mcp__plugin_ticket-team-dev_browser__', '').replace('mcp__plugin_ticket-team_browser__', '')} {c}"
                        for name, c in tools.most_common(top))]
    print("\n".join(out))


if __name__ == "__main__":
    main()
