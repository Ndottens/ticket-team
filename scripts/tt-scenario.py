#!/usr/bin/env python3
"""Testscenario's bouwen en afspelen zonder dat de afspeelcode ooit in de context van een model komt.

Een scenario is een JSON-bestand in <dossier>/tests/ (formaat: testkit/SCENARIO.md). Dit script bouwt er een
zelfstandig script van (de testkit, de scenario's en de projectconfig uit <project>/testkit.json ingebed), dat in
één aanroep wordt afgespeeld: browser_run_code_unsafe met `filename` = het gebouwde .js-bestand.

Gebruik: python3 -I tt-scenario.py <commando> <dossier> [argumenten]

  build    <dossier> <id>...                tests/<id>.json → tests/<id>.js (één scenario per bestand)
  suite    <dossier> [--flows <a,b>|plan|geen] [--only <id,id>] [--remote <url>]
           alle scenario's in tests/ plus de geraakte flows (standaard: de sectie "Geraakte flows" uit plan.md)
           → tests/suite.js; zet ook een logmarkering (zie logcheck). --remote: read-only tegen een externe URL
           (nazorg): alleen stappen die niets wijzigen, scenario's met mutaties worden overgeslagen en genoemd
  flows    <dossier> <a,b>                  alleen deze happy flows → tests/flows.js
  logmark  <dossier>                        onthoud waar var/log/exception.log en system.log nu eindigen
  logcheck <dossier>                        nieuwe foutregels sinds de markering (maximaal 15)
  check    <dossier>                        testkit.json en alle scenario's controleren op vorm en verwijzingen
  coverage <dossier>                        dekkingscheck: heeft elk acceptatiecriterium een browserscenario met een
                                            echte controle, of een onderbouwde andere route in het testrapport?
                                            exit 1 bij onvoldoende dekking
  describe <dossier> [--write]             per criterium in gewone taal wát er gecontroleerd wordt, met de laatste
                                            uitslag (tijd + commit) en de trace om terug te kijken; --write zet het
                                            in WORK_DIR/test-dekking.md (voor de reviewer)

Uitvoer: kort; het pad van het gebouwde script staat op de regel SCRIPT: <pad>.
"""
import glob
import json
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), "testkit", "kit.js")
STEP_KINDS = {"goto", "login", "click", "hover", "fill", "press", "select", "check", "wait", "waitFor", "waitForUrl",
              "viewport", "expectText", "expectNoText", "expectCount", "expectVisible", "expectHidden", "expectUrl",
              "expectJs", "measure", "screenshot", "use"}
MODIFIERS = {"desc", "value", "timeout", "as", "store", "min", "max", "eq", "fullPage", "allowStatus", "element", "on"}
MUTATING = {"click", "fill", "select", "check", "press", "login", "hover"}


def fail(message, code=1):
    print(f"FOUT: {message}")
    sys.exit(code)


def load_state(dossier):
    path = os.path.join(dossier, "state.json")
    return json.load(open(path)) if os.path.exists(path) else {}


def testkit(dossier):
    path = os.path.join(os.path.dirname(os.path.abspath(dossier)), "testkit.json")
    if not os.path.exists(path):
        return {}, path
    try:
        return json.load(open(path)), path
    except ValueError as e:
        fail(f"{path} is geen geldige JSON: {e}")


def ticketmap(state):
    if state.get("workspace_mode") == "worktree" and state.get("workspace_path"):
        return state["workspace_path"]
    return state.get("repo_path")


def kind_of(step):
    keys = [k for k in step if k not in MODIFIERS]
    return keys[0] if keys else None


def expand(steps, flows, depth=0):
    out = []
    for step in steps:
        if kind_of(step) == "use":
            name = step["use"]
            if name not in flows:
                fail(f"flow '{name}' staat niet in testkit.json")
            if depth > 3:
                fail(f"flow '{name}' verwijst te diep naar andere flows")
            out += expand(flows[name].get("steps", []), flows, depth + 1)
        else:
            out.append(step)
    return out


def config_for(dossier, kit, scenarios, remote=None):
    state = load_state(dossier)
    used = {s["login"] if isinstance(s["login"], str) else s["login"].get("account")
            for sc in scenarios for s in sc["steps"] if kind_of(s) == "login"}
    accounts = {k: v for k, v in (kit.get("accounts") or {}).items() if k in used}
    missing = used - set(accounts)
    if missing:
        fail(f"account(s) {', '.join(sorted(missing))} ontbreken in testkit.json")
    config = {
        "baseUrl": kit.get("base_url") or state.get("test_url"),
        "stores": kit.get("stores") or {},
        "adminUrl": kit.get("admin_url") or state.get("admin_url"),
        "hosts": kit.get("hosts") or [],
        "viewport": kit.get("viewport") or [1440, 900],
        "accounts": accounts,
        "login": kit.get("login") or {},
        "timeout": kit.get("timeout") or 15000,
        "screenshotDir": os.path.join(dossier, "screenshots"),
        "traceDir": os.path.join(dossier, "traces"),
    }
    if remote:
        host = urllib.parse.urlparse(remote).hostname
        config.update({"readonly": True, "remoteHosts": [host], "baseUrl": remote.rstrip("/"), "stores": {}})
    os.makedirs(config["screenshotDir"], exist_ok=True)
    os.makedirs(config["traceDir"], exist_ok=True)
    return config


def read_scenario(path, flows):
    try:
        scenario = json.load(open(path))
    except ValueError as e:
        fail(f"{path} is geen geldige JSON: {e}")
    scenario.setdefault("id", os.path.splitext(os.path.basename(path))[0])
    if not isinstance(scenario.get("steps"), list) or not scenario["steps"]:
        fail(f"{path}: 'steps' ontbreekt of is leeg")
    scenario["steps"] = expand(scenario["steps"], flows)
    return scenario


def write_script(target, scenarios, config):
    kit = open(KIT).read()
    body = ("async (page) => {\n"
            f"const SCENARIOS = {json.dumps(scenarios, ensure_ascii=False)};\n"
            f"const CONFIG = {json.dumps(config, ensure_ascii=False)};\n"
            f"{kit}\n"
            "return await runAll(page, SCENARIOS, CONFIG);\n}\n")
    with open(target, "w") as f:
        f.write(body)
    os.chmod(target, 0o600)  # bevat de wachtwoorden van lokale testaccounts
    return target


def flow_scenarios(kit, names):
    flows = kit.get("flows") or {}
    out, unknown = [], []
    for name in names:
        if name not in flows:
            unknown.append(name)
            continue
        flow = flows[name]
        scenario = {"id": f"flow-{name}", "desc": flow.get("desc", name), "steps": expand(flow.get("steps", []), flows)}
        for key in ("store", "viewport"):
            if key in flow:
                scenario[key] = flow[key]
        out.append(scenario)
    return out, unknown


def plan_flows(dossier, kit):
    plan = os.path.join(dossier, "plan.md")
    if not os.path.exists(plan):
        return []
    text = open(plan).read()
    m = re.search(r"^##\s+Geraakte flows.*?\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if not m:
        return []
    known = list((kit.get("flows") or {}).keys())
    found = []
    for line in m.group(1).splitlines():
        if re.search(r"(?i)niet geraakt|niet van toepassing|n\.v\.t|^\s*[-*]?\s*geen\b", line):
            continue  # "admin: niet geraakt" sluit de flow juist uit
        found += [n for n in known if n not in found and re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", line)]
    return found


def log_files(dossier):
    folder = ticketmap(load_state(dossier))
    if not folder:
        return {}
    return {name: os.path.join(folder, "var", "log", name) for name in ("exception.log", "system.log")}


def cmd_logmark(dossier, args, quiet=False):
    marks = {name: (os.path.getsize(p) if os.path.exists(p) else 0) for name, p in log_files(dossier).items()}
    os.makedirs(os.path.join(dossier, "tests"), exist_ok=True)
    json.dump(marks, open(os.path.join(dossier, "tests", ".logmark.json"), "w"))
    if not quiet:
        print("OK: logmarkering gezet")


def cmd_logcheck(dossier, args):
    mark_path = os.path.join(dossier, "tests", ".logmark.json")
    marks = json.load(open(mark_path)) if os.path.exists(mark_path) else {}
    lines = []
    for name, path in log_files(dossier).items():
        if not os.path.exists(path):
            continue
        start = marks.get(name, 0)
        if os.path.getsize(path) < start:
            start = 0  # log is geroteerd
        with open(path, errors="replace") as f:
            f.seek(start)
            for line in f:
                if name == "system.log" and not re.search(r"\.(ERROR|CRITICAL|ALERT|EMERGENCY):", line):
                    continue
                if name == "exception.log" and not line.startswith("["):
                    continue
                lines.append(f"{name}: {line.strip()[:300]}")
    if not lines:
        print("LOGS: geen nieuwe foutregels")
        return
    print(f"LOGS: {len(lines)} nieuwe foutregel(s)" + (" (eerste 15)" if len(lines) > 15 else ""))
    for line in lines[:15]:
        print("  " + line)


def cmd_build(dossier, args):
    if not args:
        fail("gebruik: build <dossier> <id>...", 2)
    kit, _ = testkit(dossier)
    flows = kit.get("flows") or {}
    for ident in args:
        path = ident if ident.endswith(".json") else os.path.join(dossier, "tests", f"{ident}.json")
        if not os.path.exists(path):
            fail(f"{path} bestaat niet")
        scenario = read_scenario(path, flows)
        target = os.path.splitext(path)[0] + ".js"
        write_script(target, [scenario], config_for(dossier, kit, [scenario]))
        print(f"SCRIPT: {target}")


def cmd_suite(dossier, args):
    kit, kit_path = testkit(dossier)
    flows = kit.get("flows") or {}
    only = (opt(args, "--only") or "").split(",") if opt(args, "--only") else None
    remote = opt(args, "--remote")
    scenarios = []
    for path in sorted(glob.glob(os.path.join(dossier, "tests", "*.json"))):
        if os.path.basename(path).startswith("."):
            continue
        ident = os.path.splitext(os.path.basename(path))[0]
        if only and ident not in only:
            continue
        scenarios.append(read_scenario(path, flows))
    choice = opt(args, "--flows") or "plan"
    names = [] if choice == "geen" else plan_flows(dossier, kit) if choice == "plan" else choice.split(",")
    extra, unknown = flow_scenarios(kit, names)
    scenarios += extra
    skipped = []
    if remote:
        keep = []
        for sc in scenarios:
            (skipped if any(kind_of(s) in MUTATING for s in sc["steps"]) else keep).append(sc)
        scenarios = keep
    if not scenarios:
        fail("geen scenario's om af te spelen (tests/ is leeg en er zijn geen flows)", 2)
    target = os.path.join(dossier, "tests", "suite.js")
    write_script(target, scenarios, config_for(dossier, kit, scenarios, remote))
    if not remote:
        cmd_logmark(dossier, [], quiet=True)
    print(f"SCRIPT: {target}")
    print(f"INHOUD: {len(scenarios)} scenario('s): " + ", ".join(s["id"] for s in scenarios))
    if unknown:
        print(f"LET OP: flow(s) {', '.join(unknown)} staan niet in {kit_path} — de tester legt ze vast")
    if skipped:
        print("OVERGESLAGEN (muteert, niet read-only): " + ", ".join(s["id"] for s in skipped))
    print("AFSPELEN: browser_run_code_unsafe met filename = het script hierboven" + (
        "; daarna `logcheck`" if not remote else ""))


def cmd_flows(dossier, args):
    if not args:
        fail("gebruik: flows <dossier> <a,b>", 2)
    kit, kit_path = testkit(dossier)
    scenarios, unknown = flow_scenarios(kit, args[0].split(","))
    if unknown:
        fail(f"flow(s) {', '.join(unknown)} staan niet in {kit_path}")
    target = os.path.join(dossier, "tests", "flows.js")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    write_script(target, scenarios, config_for(dossier, kit, scenarios))
    cmd_logmark(dossier, [], quiet=True)
    print(f"SCRIPT: {target}")


def check_steps(where, steps, problems, flows, accounts):
    for i, step in enumerate(steps, 1):
        if not isinstance(step, dict):
            problems.append(f"{where} stap {i}: geen object")
            continue
        kind = kind_of(step)
        if kind not in STEP_KINDS:
            problems.append(f"{where} stap {i}: onbekend soort stap {kind!r}")
        elif kind == "use" and step["use"] not in flows:
            problems.append(f"{where} stap {i}: flow {step['use']!r} bestaat niet")
        elif kind == "login":
            name = step["login"] if isinstance(step["login"], str) else step["login"].get("account")
            if name not in accounts:
                problems.append(f"{where} stap {i}: account {name!r} staat niet in testkit.json")


def cmd_check(dossier, args):
    kit, kit_path = testkit(dossier)
    problems = []
    flows = kit.get("flows") or {}
    accounts = kit.get("accounts") or {}
    if not kit:
        problems.append(f"{kit_path} ontbreekt")
    else:
        if not kit.get("base_url"):
            problems.append("testkit.json: base_url ontbreekt")
        for name, account in accounts.items():
            if account.get("type") not in ("customer", "admin"):
                problems.append(f"account {name}: type moet customer of admin zijn")
        for name, flow in flows.items():
            check_steps(f"flow {name}", flow.get("steps", []), problems, flows, accounts)
    for path in sorted(glob.glob(os.path.join(dossier, "tests", "*.json"))):
        if os.path.basename(path).startswith("."):
            continue
        try:
            scenario = json.load(open(path))
        except ValueError as e:
            problems.append(f"{os.path.basename(path)}: geen geldige JSON ({e})")
            continue
        check_steps(os.path.basename(path), scenario.get("steps") or [], problems, flows, accounts)
    if problems:
        print("PROBLEMEN:\n  " + "\n  ".join(problems))
        sys.exit(1)
    count = len([p for p in glob.glob(os.path.join(dossier, 'tests', '*.json')) if not os.path.basename(p).startswith('.')])
    print(f"OK: testkit en {count} scenario('s) in orde · flows: {', '.join(sorted(flows)) or 'geen'}")


ASSERTIONS = {"expectText", "expectNoText", "expectCount", "expectVisible", "expectHidden", "expectUrl", "expectJs"}


def acceptance_criteria(dossier):
    """De acceptatiecriteria, genummerd AC1..n: uit ticket.md, anders uit het intake-rapport (afgeleide criteria)."""
    for name, heading in (("ticket.md", r"Acceptatiecriteria"), ("intake-report.md", r"Toetsing acceptatiecriteria")):
        path = os.path.join(dossier, name)
        if not os.path.exists(path):
            continue
        m = re.search(rf"^##\s+{heading}.*?\n(.*?)(?=^##\s|\Z)", open(path).read(), re.S | re.M)
        if not m:
            continue
        items = [re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", l).strip() for l in m.group(1).splitlines()
                 if re.match(r"^\s*(?:[-*]|\d+[.)])\s+\S", l)]
        if items:
            return items
    return []


def ac_labels(value):
    """Labels van een scenario: AC<n> voor een criterium, SCOPE<n> voor meegenomen scope."""
    values = value if isinstance(value, list) else re.split(r"[,;/ ]+", str(value or ""))
    return {v.strip().upper().replace(" ", "") for v in values if re.match(r"(?i)^\s*(AC|SCOPE)\s*\d+\s*$", str(v))}


def scenarios_on_disk(dossier):
    out = []
    for path in sorted(glob.glob(os.path.join(dossier, "tests", "*.json"))):
        if os.path.basename(path).startswith("."):
            continue
        try:
            out.append(json.load(open(path)) | {"_file": os.path.basename(path)})
        except ValueError:
            continue
    return out


def report_rows(dossier):
    path = os.path.join(dossier, "test-report.md")
    if not os.path.exists(path):
        return []
    m = re.search(r"^##\s+Overdracht.*?\n(.*?)(?=^##\s|\Z)", open(path).read(), re.S | re.M)
    rows = []
    for line in (m.group(1).splitlines() if m else []):
        if line.strip().startswith("|") and not re.match(r"^\|[\s:|-]+\|$", line.strip()):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:]


def cmd_coverage(dossier, args):
    criteria = acceptance_criteria(dossier)
    if not criteria:
        print("DEKKING: geen acceptatiecriteria gevonden in ticket.md of intake-report.md — kan niet toetsen")
        sys.exit(1)
    scenarios = scenarios_on_disk(dossier)
    rows = report_rows(dossier)
    problems, lines = [], []
    for sc in scenarios:
        kinds = {kind_of(st) for st in sc.get("steps", [])}
        if not kinds & ASSERTIONS:
            problems.append(f"scenario {sc.get('id', sc['_file'])} controleert niets (alleen {', '.join(sorted(k for k in kinds if k)) or 'geen stappen'})")
        if not ac_labels(sc.get("ac")):
            problems.append(f"scenario {sc.get('id', sc['_file'])} hoort bij geen criterium (veld \"ac\" ontbreekt)")
    for n, text in enumerate(criteria, 1):
        label = f"AC{n}"
        mine = [sc for sc in scenarios if label in ac_labels(sc.get("ac"))
                and {kind_of(st) for st in sc.get("steps", [])} & ASSERTIONS]
        if mine:
            lines.append(f"  {label} ✓ {len(mine)} browserscenario('s): {', '.join(sc.get('id', sc['_file']) for sc in mine)}")
            continue
        route = [r for r in rows if r and re.match(rf"(?i)^{label}\b", r[0])]
        other = [r for r in route if len(r) > 2 and r[2] and "browser" not in r[2].lower()]
        if other:
            r = other[0]
            lines.append(f"  {label} ~ geen browserscenario; andere route volgens het rapport: {r[1]} — {r[2]}")
        else:
            lines.append(f"  {label} ✗ geen browserscenario en geen onderbouwde andere route")
            problems.append(f"{label} is niet gedekt: \"{text[:80]}\"")
    print(f"DEKKING: {len(criteria)} criteria, {len(scenarios)} scenario('s)")
    print("\n".join(lines))
    if problems:
        print("ONVOLDOENDE:\n  " + "\n  ".join(problems))
        sys.exit(1)
    print("OK: elk criterium heeft een browserscenario met een controle, of een andere route die in het rapport staat "
          "(die beoordeelt de reviewer)")


def plain(step):
    kind = kind_of(step)
    val = step.get(kind)
    loc = lambda v: (v if isinstance(v, str) else v.get("name") or v.get("text") or v.get("label") or v.get("css")
                     or v.get("placeholder") or v.get("testid") or json.dumps(v, ensure_ascii=False))
    if kind == "expectText":
        return f'tekst "{val if isinstance(val, str) else val.get("text")}" staat op de pagina'
    if kind == "expectNoText":
        return f'tekst "{val if isinstance(val, str) else val.get("text")}" staat er níet'
    if kind == "expectCount":
        bounds = " ".join(f"{k} {step[k]}" for k in ("eq", "min", "max") if k in step)
        return f"aantal {loc(val)}: {bounds}"
    if kind == "expectVisible":
        return f"zichtbaar: {loc(val)}"
    if kind == "expectHidden":
        return f"niet zichtbaar: {loc(val)}"
    if kind == "expectUrl":
        return f"URL bevat {val}"
    if kind == "expectJs":
        return step.get("desc") or f"eigen controle: {str(val)[:70]}"
    return None


def summarize(checks):
    """Gelijke controles samenvoegen: "x (4×)" in plaats van vier keer dezelfde regel."""
    counts = {}
    for c in checks:
        counts[c] = counts.get(c, 0) + 1
    return "; ".join(c + (f" ({n}×)" if n > 1 else "") for c, n in counts.items())


def cmd_describe(dossier, args):
    if "--write" in args:
        import contextlib
        import io
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            cmd_describe(dossier, [a for a in args if a != "--write"])
        path = os.path.join(dossier, "test-dekking.md")
        open(path, "w").write("# Testdekking per criterium\n\n" + buffer.getvalue())
        print(f"OK: {path}")
        return
    criteria = acceptance_criteria(dossier)
    scenarios = scenarios_on_disk(dossier)
    last_path = os.path.join(dossier, "tests", ".last-suite.json")
    last = json.load(open(last_path)) if os.path.exists(last_path) else {}
    results = {r.get("scenario"): r for r in last.get("results", [])}
    meta = last.get("_meta", {})
    stamp = f" om {meta.get('at', '?')[11:16]} op commit {meta.get('commit', '?')[:7]}" if meta else ""
    for n, text in enumerate(criteria or ["(geen criteria gevonden)"], 1):
        label = f"AC{n}"
        print(f"{label} — {text}")
        mine = [sc for sc in scenarios if label in ac_labels(sc.get("ac"))]
        if not mine:
            print("   (geen browserscenario)")
        for sc in mine:
            steps = sc.get("steps", [])
            pages = [st["goto"] for st in steps if kind_of(st) == "goto"]
            who = [st["login"] if isinstance(st["login"], str) else st["login"].get("account")
                   for st in steps if kind_of(st) == "login"]
            checks = [c for c in (plain(st) for st in steps) if c]
            where = ", ".join(dict.fromkeys(pages)) or "—"
            extra = (f" · ingelogd als {who[0]}" if who else "") + (f" · store {sc['store']}" if sc.get("store") else "") \
                + (f" · viewport {sc['viewport'][0]}×{sc['viewport'][1]}" if sc.get("viewport") else "")
            r = results.get(sc.get("id"))
            outcome = ("✓ gemeten in de browser" + stamp) if r and r.get("ok") else \
                      ("✗ rood bij de laatste run" + stamp) if r else "nog niet via de suite afgespeeld"
            print(f"   {sc.get('id')}: {where}{extra}")
            print(f"      controleert: {summarize(checks) or 'NIETS'}")
            trace = os.path.join(dossier, "traces", f"{sc.get('id')}.zip")
            print(f"      {outcome}" + (f" · terugkijken: {trace}" if os.path.exists(trace) else ""))
    known = {f"AC{n}" for n in range(1, len(criteria) + 1)}
    extra = [sc for sc in scenarios if ac_labels(sc.get("ac")) and not ac_labels(sc.get("ac")) & known]
    if extra:
        print("Meegenomen scope (geen criterium in het ticket; door de gebruiker meegenomen):")
        for sc in extra:
            r = results.get(sc.get("id"))
            checks = [c for c in (plain(st) for st in sc.get("steps", [])) if c]
            print(f"   {sc.get('id')} ({', '.join(sorted(ac_labels(sc.get('ac'))))}): controleert: {summarize(checks) or 'NIETS'}")
            print("      " + (("✓ gemeten in de browser" + stamp) if r and r.get("ok") else ("✗ rood" + stamp) if r else
                             "nog niet via de suite afgespeeld"))
    flows = [r for r in last.get("results", []) if str(r.get("scenario", "")).startswith("flow-")]
    if flows:
        print("Rooktest: " + ", ".join(f"{r['scenario'][5:]} {'✓' if r.get('ok') else '✗'}" for r in flows) + stamp)
    print("(trace openen: sleep het .zip-bestand op https://trace.playwright.dev — het blijft in je browser — of "
          "draai `npx playwright show-trace <pad>`)")


def opt(args, name):
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) else None
    return None


COMMANDS = {"build": cmd_build, "suite": cmd_suite, "flows": cmd_flows, "logmark": cmd_logmark,
            "logcheck": cmd_logcheck, "check": cmd_check, "coverage": cmd_coverage, "describe": cmd_describe}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    COMMANDS[sys.argv[1]](os.path.abspath(os.path.expanduser(sys.argv[2])), sys.argv[3:])


if __name__ == "__main__":
    main()
