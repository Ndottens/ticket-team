#!/usr/bin/env python3
"""Administratie van de orchestrator in één script: state, URL-lock, guards en rapporten, zonder modelwerk.

Elke aanroep vervangt een reeks losse modelbeurten (state-update + env-info + env-lock + rapport lezen) door één
aanroep met een korte uitvoer. <dossier> is altijd het absolute pad van de werkmap (WORK_DIR).

Gebruik: python3 -I tt.py <commando> <dossier> [argumenten]

  new        <dossier> --url <ticket-url> --project <ticket-project> --repo <repo-pad>
             nieuw dossier: initiële state.json met echte tijd en pluginversie
  show       <dossier>                 compacte state (zonder volledige history); werkt bij een nieuwere
                                       pluginversie zelf plugin_version/plugin_versions bij (event plugin_updated)
  set        <dossier> <veld>=<json>... [event:<naam>=<tekst>]...   velden zetten en history-regels toevoegen
  prep       <dossier> <agent> [--mode meet]
             vóór het spawnen: archiveert het vorige rapport van die agent (<rapport>-ronde-N.md), bewaart bij
             een planrevisie plan.md/analysis.md, en print de inputbestanden voor de opdracht
  done       <dossier> <agent> <VERDICT...> [--mode meet|scenario] [--out <bestand>]
             na een agent: history-regel, statusovergang, rondetellers, testfeedback bij een gefaalde test,
             controle op de outputbestanden, en het overdrachtsblok van het rapport
  brief      <dossier> <rapport>       overdrachtsblok + secties die de gebruiker integraal moet zien
  advies     <dossier>                 alle ADVIES-punten uit alle reviewrondes
  merge-tests <dossier>                test-report-scenario-*.md samenvoegen tot test-report.md
  testprep   <dossier>                 testmap en screenshots klaarzetten; een te lang test-instructions.md
                                       woordelijk naar test-reference.md verplaatsen (spiekbrief volgt)
  guard      <dossier> [--workcheck]   branch-guard (checkout) of map-guard (worktree) in één aanroep
  claim      <dossier> [--force] [--base]   de gedeelde URL claimen voor dit ticket (--base: meten op de
                                       hoofdcheckout op de base branch); exit 3 + VRAAG als de gebruiker moet kiezen
  test-start <dossier> [--meet]        testmarkering in de lock + history-regel
  test-end   <dossier>                 serveer-check na de test: GELDIG of ONGELDIG (exit 3)
  release    <dossier> [--db]          URL (en met --db de DB-claim) van dit ticket loslaten
  db-claim   <dossier> [--force]       de DB-claim voor een DB-rakend ticket; exit 3 als een ander ticket hem heeft
  fresh      <dossier>                 is de laatste geslaagde meting van de huidige commit? VERS, of OUD (exit 3)
  overlap    <dossier>                 raken open branches van andere tickets dezelfde bestanden als plan.md? (exit 3)
  cleanup    <dossier>                 na de oplevering: traces en gebouwde scripts (met testwachtwoorden) weg
  suite-result <dossier> '<json>' [--accept]
             uitvoer van een afgespeelde suite verwerken: logcheck, GROEN/ROOD per scenario; met --accept en
             alles groen ook test-report.md schrijven en de status doorzetten (geen tester nodig)

Exitcodes: 0 gelukt · 1 fout · 2 verkeerd gebruik of ontbrekend outputbestand · 3 de gebruiker moet kiezen.
"""
import datetime
import glob
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(HERE)

# Secties die de gebruiker integraal te zien krijgt zodra een rapport ze bevat (handover-regel, scope-regel).
MUST_SHOW = (
    "Buiten scope gesignaleerd",
    "Handmatige checklist voor de gebruiker",
    "Voor de gebruiker",
    "Uitgesteld",
    "Omgevingsproblemen",
    "Blokkade",
    "Openstaande vragen",
    "Niet kunnen verifiëren",
    "Advies vervolgticket",
)

REPORTS = {
    "intake": ["ticket.md", "intake-report.md"],
    "planner": ["plan.md", "analysis.md"],
    "builder": ["build-report.md"],
    "tester": ["test-report.md"],
    "reviewer": ["review-report.md"],
    "researcher": ["research-report.md"],
}


# ---------------------------------------------------------------- basis

def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()


def plugin_version():
    return json.load(open(os.path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json")))["version"]


def fail(message, code=1):
    print(f"FOUT: {message}")
    sys.exit(code)


def state_path(dossier):
    return os.path.join(dossier, "state.json")


def load(dossier):
    path = state_path(dossier)
    if not os.path.exists(path):
        fail(f"geen state.json in {dossier}")
    return json.load(open(path))


def save(dossier, state, events=(), old_status=None):
    """Schrijft de state atomair; voegt de status_changed-regel en de opgegeven events toe."""
    stamp = now()
    version = state.get("plugin_version")
    history = state.setdefault("history", [])
    if old_status is not None and state.get("status") != old_status:
        history.append({"at": stamp, "event": "status_changed", "description": f"{old_status} → {state.get('status')}",
                        "plugin_version": version})
    for name, description in events:
        history.append({"at": stamp, "event": name, "description": description or None, "plugin_version": version})
    state["updated_at"] = stamp
    tmp = state_path(dossier) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, state_path(dossier))


def ticket_key(dossier, state):
    return f"{os.path.basename(os.path.dirname(os.path.abspath(dossier)))}#{state.get('ticket_id')}"


def ticketmap(state):
    if state.get("workspace_mode") == "worktree" and state.get("workspace_path"):
        return state["workspace_path"]
    return state.get("repo_path")


def sim():
    return os.environ.get("TICKET_TEAM_SIM") == "1"


def run(argv, cwd=None):
    return subprocess.run(argv, capture_output=True, text=True, cwd=cwd)


def run_json(argv):
    out = run(argv)
    try:
        return json.loads(out.stdout), out
    except ValueError:
        return None, out


def git(folder, *args):
    out = run(["git", "-C", folder, *args])
    return out.stdout.strip() if out.returncode == 0 else None


def head_commit(state):
    folder = ticketmap(state)
    return git(folder, "rev-parse", "HEAD") if folder else None


def coverage(dossier):
    """(ok, uitvoer) van de dekkingscheck uit tt-scenario.py."""
    out = run(["python3", "-I", os.path.join(HERE, "tt-scenario.py"), "coverage", dossier])
    return out.returncode == 0, out.stdout.strip()


def env_info(folder, quick=False):
    info, out = run_json(["python3", "-I", os.path.join(HERE, "env-info.py"), folder] + (["--quick"] if quick else []))
    if info is None:
        fail(f"env-info.py gaf geen JSON: {out.stderr.strip() or out.stdout.strip()}")
    return info


def env_lock(*args):
    lock, out = run_json(["python3", "-I", os.path.join(HERE, "env-lock.py"), *args])
    if lock is None:
        fail(f"env-lock.py: {out.stdout.strip() or out.stderr.strip()}")
    return lock, out.returncode


def url_switch(folder):
    out = run(["bash", os.path.join(HERE, "url-switch.sh"), folder])
    if out.returncode != 0:
        last = (out.stderr.strip().splitlines() or ["onbekende fout"])[-1]
        fail(f"url-switch.sh: {last}")
    return [l for l in out.stderr.splitlines() if l.startswith("WAARSCHUWING")]


def http_code(url):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=ctx))
    try:
        with opener.open(url, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError):
        return 0


def base(path):
    return os.path.basename(path.rstrip("/")) if path else "—"


VALUE_OPTIONS = {"--mode", "--out", "--note", "--url", "--project", "--repo"}


def split_args(args):
    """(positionele argumenten, vlaggen); de waarde na een optie als --mode hoort niet bij de positionele."""
    flags, rest, skip = set(), [], False
    for i, a in enumerate(args):
        if skip:
            skip = False
            continue
        if a.startswith("--"):
            flags.add(a)
            skip = a in VALUE_OPTIONS
        else:
            rest.append(a)
    return rest, flags


def option(args, name):
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return None


# ---------------------------------------------------------------- markdown

def sections(text):
    """[(niveau, kop, tekst-inclusief-kop)] voor elke ##/###-sectie."""
    lines = text.splitlines(keepends=True)
    heads = [(i, len(m.group(1)), m.group(2).strip()) for i, l in enumerate(lines)
             for m in [re.match(r"^(#{2,3})\s+(.*)$", l)] if m]
    out = []
    for n, (i, level, title) in enumerate(heads):
        end = len(lines)
        for j, lvl, _ in heads[n + 1:]:
            if lvl <= level:
                end = j
                break
        out.append((level, title, "".join(lines[i:end]).rstrip() + "\n"))
    return out


def find_section(text, *names):
    for level, title, body in sections(text):
        clean = re.sub(r"<!--.*?-->", "", title).strip().lower()
        if any(clean.startswith(n.lower()) for n in names):
            return body
    return None


def brief_text(path):
    if not os.path.exists(path):
        return f"(geen {os.path.basename(path)})\n"
    text = open(path).read()
    name = os.path.basename(path)
    out = [f"── {name} ──\n"]
    head = find_section(text, "Overdracht", "Antwoord in het kort", "Oordeel")
    if head:
        out.append(head)
    else:
        first = "".join(text.splitlines(keepends=True)[:40])
        out.append(first + f"\n(geen overdrachtsblok; volledig rapport: {path})\n")
    seen = {head}
    for level, title, body in sections(text):
        clean = re.sub(r"<!--.*?-->", "", title).strip()
        if (any(clean.startswith(n) for n in MUST_SHOW) and body not in seen and not (head and body.strip() in head)
                and body.strip() != f"{'#' * level} {title}"):
            content = body.split("\n", 1)[1].strip() if "\n" in body else ""
            if content and not re.fullmatch(r"(?i)(geen|niets|n\.v\.t\.?|—|-)\.?", content):
                out.append("\n" + body)
                seen.add(body)
    return "".join(out)


def round_number(dossier, stem):
    """Volgend rondenummer voor het archief van <stem>.md."""
    taken = [int(m.group(1)) for p in glob.glob(os.path.join(dossier, f"{stem}-ronde-*.md"))
             for m in [re.search(r"-ronde-(\d+)\.md$", p)] if m]
    return max(taken, default=0) + 1


def archive(dossier, name):
    path = os.path.join(dossier, name)
    if not os.path.exists(path):
        return None
    stem = name[:-3]
    target = os.path.join(dossier, f"{stem}-ronde-{round_number(dossier, stem)}.md")
    os.replace(path, target)
    return os.path.basename(target)


# ---------------------------------------------------------------- commando's

def cmd_new(dossier, args):
    if os.path.exists(state_path(dossier)):
        fail(f"{state_path(dossier)} bestaat al — hervat met `show`", 3)
    url, project, repo = option(args, "--url"), option(args, "--project"), option(args, "--repo")
    m = re.search(r"(\d+)/?$", os.path.abspath(dossier))
    if not (url and project and repo and m):
        fail("gebruik: new <dossier> --url <ticket-url> --project <ticket-project> --repo <repo-pad>", 2)
    os.makedirs(dossier, exist_ok=True)
    version = plugin_version()
    stamp = now()
    state = {
        "ticket_id": int(m.group(1)), "ticket_url": url, "ticket_project": project, "title": None, "type": None,
        "status": "new", "repo_path": os.path.abspath(repo), "workspace_mode": None, "workspace_path": None,
        "env_name": None, "branch": None, "base_branch": None, "test_url": None, "admin_url": None,
        "stash_ref": None, "project_live": None, "review_rounds": 0, "test_rounds": 0, "mr_url": None,
        "retrospective_done": False, "tests_verified_commit": None, "tests_verified_at": None, "plugin_version": version, "plugin_versions": [version],
        "updated_at": stamp,
        "history": [{"at": stamp, "event": "created", "description": None, "plugin_version": version}],
    }
    json.dump(state, open(state_path(dossier), "w"), indent=2, ensure_ascii=False)
    print(f"OK: dossier aangemaakt ({dossier}), plugin v{version}")


def cmd_show(dossier, args):
    state = load(dossier)
    version = plugin_version()
    if state.get("plugin_version") != version:
        old = state.get("plugin_version") or "onbekend"
        state["plugin_version"] = version
        versions = state.setdefault("plugin_versions", [])
        if version not in versions:
            versions.append(version)
        save(dossier, state, [("plugin_updated", f"{old} → {version}")])
        print(f"PLUGIN BIJGEWERKT: dit dossier is gestart op v{old}; vanaf nu v{version}")
    skip = {"history", "plugin_versions", "updated_at"}
    for key, value in state.items():
        if key not in skip and value not in (None, "", [], False, 0):
            print(f"{key}: {value}")
    history = state.get("history", [])
    print(f"history: {len(history)} regels; laatste:")
    for h in history[-5:]:
        print(f"  {h.get('at', '')[:16]} {h.get('event')}" + (f" — {h['description']}" if h.get("description") else ""))
    scope = sum(1 for h in history if h.get("event") == "scope_extended")
    if scope:
        print(f"scope_extended: {scope}× (scope-teller)")
    live = live_status(dossier)
    print(f"live-status: {live or 'onbekend — vraag het (zie SKILL.md stap 2)'}")
    errors = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(dossier))), "usage-errors.log")
    created = (history[0].get("at") if history else None) or ""
    if os.path.exists(errors):
        stamp = datetime.datetime.fromtimestamp(os.path.getmtime(errors)).astimezone().isoformat()
        if stamp > created:
            print(f"LET OP: er staan hook-fouten in {errors} (laatst {stamp[:16]}); de hooks falen stil — meld het de "
                  f"gebruiker in één regel")


def live_status(dossier):
    path = os.path.join(os.path.dirname(os.path.abspath(dossier)), "test-instructions.md")
    if not os.path.exists(path):
        return None
    m = re.search(r"^Live-status:\s*(live|pre-live)\s*\(vastgesteld (\d{4}-\d{2}-\d{2})\)", open(path).read(), re.M)
    if not m:
        return None
    if m.group(1) == "pre-live":
        age = datetime.date.today() - datetime.date.fromisoformat(m.group(2))
        if age.days > 30:
            return None
    return f"{m.group(1)} (vastgesteld {m.group(2)})"


def cmd_set(dossier, args):
    state = load(dossier)
    old = state.get("status")
    events = []
    for arg in args:
        if arg.startswith("event:"):
            name, _, text = arg[6:].partition("=")
            events.append((name, text))
            continue
        key, sep, value = arg.partition("=")
        if not sep:
            fail(f"ongeldig argument {arg!r} (verwacht <veld>=<json> of event:<naam>=<tekst>)", 2)
        try:
            state[key] = json.loads(value)
        except json.JSONDecodeError:
            state[key] = value  # kale tekst mag ook
    save(dossier, state, events, old)
    print(f"OK: status {state.get('status')}")


def cmd_prep(dossier, args):
    rest, flags = split_args(args)
    if not rest:
        fail("gebruik: prep <dossier> <agent>", 2)
    agent = rest[0]
    mode = option(args, "--mode")
    done = []
    exists = lambda n: os.path.exists(os.path.join(dossier, n))
    if agent == "planner" and exists("plan.md") and exists("plan-feedback.md"):
        n = round_number(dossier, "plan")
        shutil.copy(os.path.join(dossier, "plan.md"), os.path.join(dossier, f"plan-ronde-{n}.md"))
        done.append(f"plan.md bewaard als plan-ronde-{n}.md")
        if exists("analysis.md"):
            shutil.copy(os.path.join(dossier, "analysis.md"), os.path.join(dossier, f"analysis-ronde-{n}.md"))
            done.append(f"analysis.md bewaard als analysis-ronde-{n}.md")
    elif agent == "builder":
        moved = archive(dossier, "build-report.md")
        if moved:
            done.append(f"vorig bouwverslag → {moved}")
    elif agent == "tester":
        name = "measure-report.md" if mode == "meet" else "test-report.md"
        moved = archive(dossier, name)
        if moved:
            done.append(f"vorig rapport → {moved}")
    elif agent == "reviewer":
        moved = archive(dossier, "review-report.md")
        if moved:
            done.append(f"vorig reviewrapport → {moved}")
    for line in done:
        print("OK: " + line)
    inputs = {
        "intake": ["clarifications.md"],
        "planner": ["ticket.md", "intake-report.md", "clarifications.md", "plan-feedback.md", "diagnosis.md",
                    "diagnosis-results.md", "measure-report.md", "plan.md"],
        "builder": ["plan.md", "ticket.md", "test-feedback.md", "review-report.md", "plan-feedback.md"],
        "tester": ["plan.md", "build-report.md", "ticket.md", "test-feedback.md"],
        "reviewer": ["plan.md", "build-report.md", "test-report.md", "plan-feedback.md"],
        "researcher": ["plan.md", "ticket.md"],
    }.get(agent, [])
    present = [os.path.join(dossier, n) for n in inputs if exists(n)]
    if present:
        print("INPUTS: " + " ".join(present))
    plan = os.path.join(dossier, "plan.md")
    if agent in ("builder", "tester", "reviewer") and os.path.exists(plan):
        stale = re.search(r"^Achterhaald op .*$", open(plan).read(), re.M)
        if stale:
            print("LET OP plan.md: " + stale.group(0))


def parse_overdracht_rows(text):
    """Tabelrijen uit het overdrachtsblok: lijst van celllijsten (zonder kop en scheidingsregel)."""
    block = find_section(text, "Overdracht") or ""
    rows = []
    for line in block.splitlines():
        if line.strip().startswith("|") and not re.match(r"^\|[\s:|-]+\|$", line.strip()):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append(cells)
    return rows[1:] if rows else []


def failed_feedback(dossier, report_name, archived):
    """Schrijft de gefaalde punten uit het overdrachtsblok als nieuwe ronde in test-feedback.md."""
    path = os.path.join(dossier, archived or report_name)
    text = open(path).read() if os.path.exists(path) else ""
    rows = [r for r in parse_overdracht_rows(text) if any(re.search(r"GEFAALD|FAILED", c) for c in r)]
    block = find_section(text, "Overdracht") or ""
    open_points = re.search(r"^Open( punten)?:\s*(.*)$", block, re.M | re.I)
    feedback = os.path.join(dossier, "test-feedback.md")
    previous = open(feedback).read() if os.path.exists(feedback) else ""
    n = len(re.findall(r"^## Ronde \d+", previous, re.M)) + 1
    lines = [f"## Ronde {n} — {datetime.date.today().isoformat()} (uit {os.path.basename(path)})\n"]
    for r in rows:
        lines.append("- " + " · ".join(c for c in r if c) + "\n")
    if open_points and open_points.group(2).strip():
        lines.append(f"- Open: {open_points.group(2).strip()}\n")
    if len(lines) == 1:
        lines.append(f"- Zie het rapport: {path} (geen gefaalde rijen in het overdrachtsblok gevonden)\n")
    lines.append(f"Bewijs en reproductiestappen: {path}\n")
    with open(feedback, "a") as f:
        f.write(("\n" if previous else "") + "".join(lines))
    return n


def plan_flags(dossier):
    plan = os.path.join(dossier, "plan.md")
    if not os.path.exists(plan):
        return []
    text = open(plan).read()
    out = []
    for key in ("Uitgangspunt", "DB-rakend"):
        m = re.search(rf"^{key}:\s*(.+)$", text, re.M)
        if m:
            out.append(f"{key}: {re.sub(r'<!--.*?-->', '', m.group(1)).strip()}")
    flows = find_section(text, "Geraakte flows")
    if flows:
        out.append(flows.strip())
    return out


def postponed(path):
    """Noemt het bouwverslag uitgestelde globale commando's?"""
    if not os.path.exists(path):
        return False
    text = open(path).read()
    line = re.search(r"^Uitgesteld:\s*(.+)$", find_section(text, "Overdracht") or "", re.M)
    if line:
        return not re.match(r"(?i)(niets|geen|n\.v\.t|—|-)\b", line.group(1).strip())
    section = find_section(text, "Uitgesteld")
    body = section.split("\n", 1)[1].strip() if section and "\n" in section else ""
    return bool(body) and not re.fullmatch(r"(?i)(geen|niets|n\.v\.t\.?|—|-)\.?", body)


def carry_over(dossier):
    """Een hertest test alleen de open punten; neem de rest uit het vorige rapport over, zodat test-report.md het
    volledige beeld blijft geven (checkpoint 2, reviewer en de MR-comment lezen alleen dat bestand)."""
    current = os.path.join(dossier, "test-report.md")
    previous = sorted(glob.glob(os.path.join(dossier, "test-report-ronde-*.md")),
                      key=lambda p: int(re.search(r"(\d+)\.md$", p).group(1)))
    if not os.path.exists(current) or not previous:
        return None
    text, old = open(current).read(), open(previous[-1]).read()
    label = os.path.basename(previous[-1])
    added = []
    new_rows = parse_overdracht_rows(text)
    seen = {r[0].strip().lower() for r in new_rows if r}
    carry = [r for r in parse_overdracht_rows(old) if r and r[0].strip().lower() not in seen]
    block = find_section(text, "Overdracht")
    if carry and block:
        lines = block.rstrip("\n").split("\n")
        last_row = max((i for i, l in enumerate(lines) if l.strip().startswith("|")), default=None)
        if last_row is not None:
            extra = []
            for r in carry:
                cells = list(r) + [""] * (5 - len(r))
                if "niet opnieuw getest" not in cells[2]:  # al eerder overgenomen: de vermelding staat er al
                    cells[2] = (cells[2] + f" — uit {label}, niet opnieuw getest").strip(" —")
                extra.append("| " + " | ".join(cells) + " |")
            lines[last_row + 1:last_row + 1] = extra
            text = text.replace(block.rstrip("\n"), "\n".join(lines), 1)
            added.append(f"{len(carry)} rij(en)")
    if not find_section(text, "Handmatige checklist voor de gebruiker"):
        checklist = find_section(old, "Handmatige checklist voor de gebruiker")
        if checklist:
            checklist = re.sub(r"\n\(overgenomen uit [^)]*\)", "", checklist.rstrip())
            text = text.rstrip("\n") + f"\n\n{checklist}\n(overgenomen uit {label})\n"
            added.append("de handmatige checklist")
    if not added:
        return None
    open(current, "w").write(text)
    return f"OVERGENOMEN uit {label}: " + " en ".join(added) + " (niet opnieuw getest in deze ronde)"


def fallback_note(dossier):
    marker = os.path.join(dossier, ".agent-fallback.json")
    if not os.path.exists(marker):
        return None
    try:
        written = json.load(open(marker)).get("files", [])
    except ValueError:
        written = []
    os.remove(marker)
    return ", ".join(written) + " uit het antwoord weggeschreven (Write geweigerd)" if written else None


def cmd_done(dossier, args):
    rest, flags = split_args(args)
    if len(rest) < 2:
        fail("gebruik: done <dossier> <agent> <VERDICT...>", 2)
    agent, verdict = rest[0], " ".join(rest[1:]).replace("VERDICT:", "").strip()
    mode = option(args, "--mode")
    out_name = option(args, "--out")
    state = load(dossier)
    old = state.get("status")
    word = verdict.split()[0] if verdict else ""
    notes, events, report, invalid = [], [], None, False
    note = fallback_note(dossier)
    events.append(("agent_finished", f"{agent} {verdict}" + (f"; {note}" if note else "")))
    if note:
        notes.append(note)

    if agent == "intake":
        report = "intake-report.md"
        if word == "CLEAR":
            ticket = os.path.join(dossier, "ticket.md")
            text = open(ticket).read() if os.path.exists(ticket) else ""
            title = re.search(r"^# Ticket #\d+:\s*(.+)$", text, re.M)
            url = re.search(r"(https?://\S+?/-/(?:issues|work_items)/\d+|sim:\S+?/\d+)", text)
            state["type"] = verdict.split()[1] if len(verdict.split()) > 1 else state.get("type")
            if title:
                state["title"] = title.group(1).strip()
            if url and not state.get("ticket_url"):
                state["ticket_url"] = url.group(1)
            state["status"] = "planning"
    elif agent == "planner":
        report = "plan.md"
        if word == "PLAN_READY":
            state["status"] = "plan_ready"
        elif word == "NEEDS_EVIDENCE":
            state["status"] = "awaiting_evidence"
            report = "diagnosis.md"
        notes += plan_flags(dossier) if word == "PLAN_READY" else []
    elif agent == "builder":
        report = "build-report.md"
        if word == "BUILT" and old in ("building", "build_failed"):
            if postponed(os.path.join(dossier, "build-report.md")):
                notes.append("UITGESTELD: globale commando's wachten op de test van een ander ticket — status blijft "
                             "building tot ze gedraaid zijn (worktree.md sectie 7)")
            else:
                state["status"] = "built"
        elif word == "FAILED":
            if old in ("building", "build_failed"):
                state["status"] = "build_failed"
            if "verkeerde branch" in verdict:
                notes.append("verkeerde branch: herstel met `guard` en spawn opnieuw")
    elif agent == "tester":
        report = out_name or ("measure-report.md" if mode == "meet" else "test-report.md")
        invalid = bool(re.match(r"FAILED\s+(URL|omgeving|verkeerde branch)", verdict))
        if invalid:
            notes.append("ONGELDIGE RONDE: geen testuitkomst, test_rounds niet opgehoogd (zie worktree.md sectie 5; "
                         "bij verkeerde branch: `guard` en opnieuw)")
        elif mode in ("meet", "scenario", "nazorg"):
            pass
        else:
            carried = carry_over(dossier)
            if carried:
                notes.append(carried)
            covered, cov_text = coverage(dossier) if word == "PASSED" else (True, "")
            if word == "PASSED" and not covered:
                notes.append("DEKKING ONVOLDOENDE — dit telt nog niet als geslaagd; status blijft staan. Spawn de tester "
                             "opnieuw voor alleen de ontbrekende dekking (geef deze uitvoer mee):\n" + cov_text)
                events.append(("coverage_failed", cov_text.splitlines()[-1][:200] if cov_text else None))
            elif word == "PASSED":
                if cov_text:
                    notes.append(cov_text)
                state["tests_verified_commit"] = head_commit(state)
                state["tests_verified_at"] = now()
                if old == "built" or old == "tested":
                    state["status"] = "tested"
                elif old == "review_fixing":
                    state["status"] = "manual_ok"
            elif word == "FAILED":
                state["test_rounds"] = int(state.get("test_rounds") or 0) + 1
                archived = archive(dossier, "test-report.md")
                n = failed_feedback(dossier, "test-report.md", archived)
                notes.append(f"test_rounds={state['test_rounds']} (grens 3); gefaalde punten als Ronde {n} in "
                             f"test-feedback.md; rapport gearchiveerd als {archived}")
                report = archived
                if state["test_rounds"] > 3:
                    notes.append("ESCALEREN: test_rounds > 3 — toon-dan-vraag (nóg een ronde / zelf ingrijpen / stoppen); "
                                 "kiest de gebruiker nóg een ronde: `set status=\"building\"` (of laat review_fixing/tweaking staan)")
                elif old in ("built", "tested"):
                    state["status"] = "building"
    elif agent == "reviewer":
        report = "review-report.md"
        if old == "tweaking":
            notes.append("herreview binnen een tweak: status blijft tweaking — handel het verdict af volgens phases/tweak.md")
        elif word == "APPROVED":
            state["status"] = "ready_for_delivery"
        elif word == "CHANGES_NEEDED":
            state["review_rounds"] = int(state.get("review_rounds") or 0) + 1
            if state["review_rounds"] > 2:
                notes.append("ESCALEREN: review_rounds > 2 — toon-dan-vraag (accepteren / zelf fixen / nóg een ronde); "
                             "kiest de gebruiker nóg een ronde: `set status=\"review_fixing\"`")
            else:
                state["status"] = "review_fixing"
            notes.append(f"review_rounds={state['review_rounds']} (grens 2)")
    elif agent == "researcher":
        report = "research-report.md"
        if word == "RESEARCH_DONE":
            state["status"] = "research_done"

    save(dossier, state, events, old)
    print(f"OK: {agent} {verdict} · status {old} → {state.get('status')}")
    if word == "ERROR" or (agent == "builder" and "verkeerde branch" in verdict) or invalid:
        expected = []
    elif agent == "tester":
        expected = [report]
    elif agent == "planner" and word == "NEEDS_EVIDENCE":
        expected = ["diagnosis.md"]
    else:
        expected = list(REPORTS.get(agent, []))
    missing = [e for e in expected if e and not os.path.exists(os.path.join(dossier, e))]
    for line in notes:
        print(line)
    if missing:
        print("ONTBREEKT: " + ", ".join(missing) + " — behandel als fout (geen bestand en geen BEGIN/END-blok)")
        sys.exit(2)
    if report and agent != "planner":
        print(brief_text(os.path.join(dossier, report)), end="")


def cmd_brief(dossier, args):
    if not args:
        fail("gebruik: brief <dossier> <rapport>", 2)
    print(brief_text(os.path.join(dossier, args[0])), end="")


def cmd_advies(dossier, args):
    """ADVIES-bevindingen uit het laatste reviewrapport, als hele blokken (de reviewer herhaalt bij een herreview
    de open ADVIES-punten uit eerdere rondes)."""
    path = os.path.join(dossier, "review-report.md")
    if not os.path.exists(path):
        print("Geen review-report.md.")
        return
    blocks, current = [], None
    for line in open(path):
        if re.match(r"^\s*\d+\.\s", line) or line.startswith("#"):
            if current:
                blocks.append(current)
            current = line if ("[ADVIES]" in line or re.match(r"^\s*\d+\.\s*ADVIES", line)) else None
        elif current is not None:
            current += line
    if current:
        blocks.append(current)
    print("".join(b.rstrip() + "\n" for b in blocks) if blocks else "Geen ADVIES-punten.")


def cmd_merge_tests(dossier, args):
    parts = sorted(glob.glob(os.path.join(dossier, "test-report-scenario-*.md")),
                   key=lambda p: int(re.search(r"(\d+)\.md$", p).group(1)))
    if not parts:
        fail("geen test-report-scenario-*.md", 2)
    table, verdicts, bodies = [], [], []
    for path in parts:
        text = open(path).read()
        block = find_section(text, "Overdracht") or ""
        verdict = re.search(r"^Verdict:\s*(.+)$", block, re.M)
        verdicts.append(verdict.group(1).strip() if verdict else "onbekend")
        lines = [l for l in block.splitlines() if l.strip().startswith("|")]
        if not table:
            table = lines
        else:
            table += [l for l in lines[2:]]  # kop en scheidingsregel staan er al
        number = re.search(r"(\d+)\.md$", path).group(1)
        bodies.append(f"\n## Scenario {number} ({os.path.basename(path)})\n\n"
                      + re.sub(r"^## Overdracht", f"### Overdracht scenario {number}", text, count=1, flags=re.M))
    overall = "FAILED" if any(v.upper().startswith("FAILED") for v in verdicts) else "PASSED"
    out = [f"## Overdracht\nVerdict: {overall} (samengevoegd uit {len(parts)} scenario-rapporten)\n\n",
           "\n".join(table) + "\n"] + bodies
    open(os.path.join(dossier, "test-report.md"), "w").write("".join(out))
    for path in parts:
        os.replace(path, os.path.join(dossier, "tests", os.path.basename(path)) if os.path.isdir(os.path.join(dossier, "tests")) else path)
    print(f"OK: test-report.md samengevoegd uit {len(parts)} scenario-rapporten · verdict {overall}")


def cmd_testprep(dossier, args):
    project = os.path.dirname(os.path.abspath(dossier))
    os.makedirs(os.path.join(dossier, "screenshots"), exist_ok=True)
    os.makedirs(os.path.join(dossier, "tests"), exist_ok=True)
    instr = os.path.join(project, "test-instructions.md")
    ref = os.path.join(project, "test-reference.md")
    kit = os.path.join(project, "testkit.json")
    if os.path.exists(instr) and not os.path.exists(ref):
        text = open(instr).read()
        if len(text.splitlines()) > 80:
            os.replace(instr, ref)
            live = re.search(r"^Live-status:.*$", text, re.M)
            open(instr, "w").write(
                "# Test-instructies (spiekbrief)\n\n" + (live.group(0) + "\n\n" if live else "")
                + "<!-- SPIEKBRIEF NOG LEEG: de tester vult dit (maximaal ~60 regels) uit test-reference.md. -->\n")
            print(f"OK: test-instructions.md ({len(text.splitlines())} regels) woordelijk verplaatst naar "
                  f"test-reference.md; spiekbrief nog te schrijven door de tester")
    if os.path.exists(instr) and "SPIEKBRIEF NOG LEEG" in open(instr).read():
        print("SPIEKBRIEF: nog leeg — geef de tester mee dat hij hem schrijft")
    state = load(dossier)
    config_php = os.path.join(ticketmap(state) or "", "app", "etc", "config.php")
    if os.path.exists(config_php) and re.search(r"'Magento_TwoFactorAuth'\s*=>\s*1", open(config_php).read()):
        print("2FA: aan (Magento_TwoFactorAuth) — raakt het ticket de admin, vraag dan vóór de testerspawn of de gebruiker "
              "toegang regelt of de admin-checks zelf doet; een tester omzeilt 2FA nooit")
    if os.path.exists(kit):
        try:
            cfg = json.load(open(kit))
            print(f"TESTKIT: aanwezig · flows: {', '.join(sorted(cfg.get('flows', {}))) or 'geen'}")
            data = cfg.get("testdata") or {}
            if data:
                seed = data.get("seed")
                seed_path = os.path.join(project, seed) if seed else None
                print(f"TESTDATA: {data.get('desc', 'vaste set')}" + (
                    f" · seed {seed_path}" + ("" if os.path.exists(seed_path) else " (ONTBREEKT)") if seed_path else ""))
            else:
                print("TESTDATA: nog geen vaste set in testkit.json — de tester legt hem vast (testkit/SCENARIO.md)")
        except ValueError as e:
            print(f"TESTKIT: ongeldige JSON ({e}) — laat de tester hem herstellen")
    else:
        print("TESTKIT: ontbreekt — de tester richt testkit.json in (eerste tester op dit project, solo)")
    print(f"PADEN: instructies {instr} · naslag {ref if os.path.exists(ref) else '—'} · testkit {kit}")


def repo_project(folder):
    url = git(folder, "remote", "get-url", "origin") or ""
    m = re.search(r"[:/]([^:/]+/[^/]+?)(?:\.git)?$", url)
    return m.group(1) if m else None


def cmd_guard(dossier, args):
    _, flags = split_args(args)
    state = load(dossier)
    branch = state.get("branch")
    if not branch:
        fail("nog geen branch in de state", 2)
    cwd = os.path.realpath(os.getcwd())
    lines = []
    if "--workcheck" in flags:
        repo = state.get("repo_path")
        tid = str(state["ticket_id"])
        acked = set(state.get("workcheck_ack") or [])
        heads = run(["git", "-C", repo, "ls-remote", "--heads", "origin", f"*{tid}-*"]).stdout.split()
        others = [h.replace("refs/heads/", "") for h in heads if h.startswith("refs/heads/")]
        others = [h for h in others if h != branch and re.search(rf"(^|/){tid}-", h) and h not in acked]
        if others:
            lines.append("WERKCHECK remote branches: " + ", ".join(others))
        if not sim():
            project = repo_project(repo)
            mrs = run(["glab", "mr", "list", "--search", tid, "--repo", project]).stdout.strip()
            mine = [l.strip() for l in mrs.splitlines()
                    if l.strip() and branch not in l and not l.startswith("Showing")
                    and re.search(rf"(#{tid}\b|(^|[/\s(]){tid}-)", l) and l.strip() not in acked]
            if mine:
                lines.append("WERKCHECK open MR's: " + " | ".join(mine[:5]))
            others += mine
        if lines:
            print("\n".join(lines))
            print("TREFFERS: " + json.dumps(others, ensure_ascii=False))
            print("VRAAG: werk van een ander gevonden — leg voor (doorgaan met eigen branch / overnemen / stoppen). "
                  "Kiest de gebruiker doorgaan: `set workcheck_ack=<JSON-lijst van deze treffers>`, dan vraagt de "
                  "werkcheck er niet opnieuw naar")
            sys.exit(3)
        print("OK: werkcheck schoon")
    if state.get("workspace_mode") == "worktree":
        ws = state.get("workspace_path")
        if ws and cwd == os.path.realpath(ws):
            current = git(ws, "branch", "--show-current")
            if current != branch:
                fail(f"worktree staat op {current}, verwacht {branch} — niet zelf wisselen; meld het", 1)
            print(f"OK: in de worktree {ws} op {branch}")
            return
        main = os.path.realpath(state.get("repo_path") or "")
        if cwd == main:
            suffix = str(state["ticket_id"])
            prefix = os.path.basename(state["repo_path"].rstrip("/")) + "-"
            if ws and os.path.basename(ws.rstrip("/")).startswith(prefix):
                suffix = os.path.basename(ws.rstrip("/"))[len(prefix):]  # zelfde map als bij het aanmaken
            else:
                source, here = state.get("ticket_project"), repo_project(state["repo_path"])
                if source and here and source != here:
                    suffix = f"{source.split('/')[-1]}-{state['ticket_id']}"
            out = run(["bash", os.path.join(HERE, "worktree-create.sh"), state["repo_path"], suffix, branch,
                       f"origin/{state.get('base_branch')}"])
            m = re.search(r"^WORKTREE=(.+)$", out.stdout, re.M)
            if out.returncode != 0 or not m:
                last = (out.stderr.strip() or out.stdout.strip()).splitlines()[-1:] or ["onbekende fout"]
                fail(f"worktree-create.sh: {last[0]} (staat de branch in de hoofdcheckout uitgecheckt? dan is het "
                     f"een overstap, worktree.md sectie 8)")
            path = m.group(1).strip()
            if path != ws:
                state["workspace_path"] = path
                save(dossier, state, [("worktree_created", path)])
            print(f"ENTER: {path} — gebruik nu EnterWorktree met dit pad")
            sys.exit(3)
        fail(f"deze terminal staat in {cwd}, een andere map dan dit ticket — open een nieuwe terminal in "
             f"{state.get('repo_path')} en start daar /<plugin>:work {state['ticket_id']}")
    repo = state.get("repo_path")
    current = git(repo, "branch", "--show-current")
    if current == branch:
        print(f"OK: op {branch}")
        return
    dirty = git(repo, "status", "--porcelain")
    if dirty:
        print("VUIL: " + "; ".join(dirty.splitlines()[:10]))
        print(f"VRAAG: working tree is vuil op {current} — zelf committen / stash / afbreken (branch-guard stap 2)")
        sys.exit(3)
    out = run(["git", "-C", repo, "checkout", branch])
    if out.returncode != 0:
        fail(f"git checkout {branch}: {out.stderr.strip().splitlines()[-1] if out.stderr.strip() else 'mislukt'}")
    print(f"GEWISSELD: {current} → {branch}")


def cmd_claim(dossier, args):
    _, flags = split_args(args)
    state = load(dossier)
    key = ticket_key(dossier, state)
    folder = state.get("repo_path") if "--base" in flags else ticketmap(state)
    if not folder:
        fail("geen ticketmap bekend (repo_path/workspace_path)")
    folder = os.path.realpath(folder)
    branch = state.get("branch")
    if "--base" in flags:
        base_branch = state.get("base_branch")
        if not base_branch:
            ref = git(folder, "symbolic-ref", "refs/remotes/origin/HEAD", "--short") or ""
            base_branch = ref.replace("origin/", "") or None
        current = git(folder, "branch", "--show-current")
        if base_branch and current != base_branch:
            fail(f"de hoofdcheckout staat op {current}, niet op de base branch {base_branch} — een meting zegt dan niets "
                 f"over base; vraag de gebruiker hoe verder (niet zelf wisselen)", 4)
        branch = current
    branch = branch or git(folder, "branch", "--show-current")
    info = env_info(folder)
    env = info.get("env_name")
    if not env:
        fail(info.get("error") or "geen env_name")
    lock, _ = env_lock("status", env)
    holder = lock.get("holder")
    mine = bool(holder) and holder.get("ticket") == key
    served = info.get("served_root")
    free = (info.get("serves_folder") and (not holder or mine)) or mine or (served is None and not holder)
    if not free and "--force" not in flags:
        who = holder.get("ticket") if holder else "niemand"
        since = (holder.get("since") or "")[11:16] if holder else ""
        q = (f"De URL `{info.get('test_url')}` wijst nu naar `{base(served)}` (`{info.get('served_branch') or '?'}`; "
             f"volgens de lock van `{who}`" + (f", sinds {since}" if since else "") + f"). Overnemen voor #{state['ticket_id']}?")
        print("VRAAG: " + q)
        extra = []
        if holder and not holder.get("terminal_open"):
            extra.append(f"de terminal van {who} is dicht — overnemen raakt niemand")
        test = lock.get("test")
        if test and test.get("active") and test.get("ticket") != key:
            extra.append(f"er loopt een test van {test.get('ticket')}: die wordt ongeldig")
        if holder and holder.get("ticket_status") in ("manual_ok", "review_fixing", "ready_for_delivery", "delivered",
                                                         "tweaking", "closed_no_change", "research_done"):
            extra.append(f"{who} is al door de test heen ({holder.get('ticket_status')})")
        if holder and holder.get("stale"):
            extra.append("lock is ouder dan 8 uur — waarschijnlijk een afgesloten terminal")
        print("OPTIE Overnemen: ik zet de URL naar deze ticketmap" + (" (" + "; ".join(extra) + ")" if extra else ""))
        print("OPTIE Wachten: ik laat de URL staan")
        print("(bewuste keuze van de gebruiker — vraag altijd met AskUserQuestion; daarna `claim --force` of `set … event:url_wait=…`)")
        sys.exit(3)
    acquire = ["acquire", env, key, folder, branch or "?"] + (["--force"] if holder and not mine else [])
    _, code = env_lock(*acquire)
    if code != 0:
        fail("acquire mislukte onverwacht")
    events, notes = [], []
    if served != folder:
        warnings = url_switch(folder)
        desc = f"{base(served) if served else 'gestopt'} → {base(folder)}" + (f" (lock was van {holder['ticket']})" if holder and not mine else "")
        events.append(("url_switched", desc))
        notes.append("GEWISSELD: " + desc)
        notes.append("BIJWERKING (één keer per sessie melden): Redis-cache van alle projecten geleegd, eerste paginabezoek is traag")
        notes += warnings
    code_http = http_code(info.get("test_url"))
    if code_http == 0 or code_http >= 500:
        url_switch(folder)
        repaired = http_code(info.get("test_url"))
        if repaired == 0 or repaired >= 500:
            fail(f"de shop antwoordt niet ({info.get('test_url')} → HTTP {repaired or 'time-out'}), ook niet na "
                 f"url-switch.sh — meld de HTTP-code en de foutregel")
        notes.append(f"HERSTELD: shop gaf HTTP {code_http or 'time-out'}, na magebox start HTTP {repaired}")
        code_http = repaired
    if not state.get("test_url"):
        state["test_url"] = info.get("test_url")
    if not state.get("env_name"):
        state["env_name"] = env
    save(dossier, state, events)
    print(f"GECLAIMD: {info.get('test_url')} → {base(folder)} ({branch}) · HTTP {code_http}")
    hosts = info.get("hosts") or []
    if len(hosts) > 1:
        print("HOSTS: " + ", ".join(hosts))
    for line in notes:
        print(line)


def ensure_env(dossier, state):
    """env_name uit de state, of afgeleid uit .magebox.yaml van de ticketmap (en dan opgeslagen)."""
    if state.get("env_name"):
        return state["env_name"]
    folder = ticketmap(state)
    env = env_info(folder, quick=True).get("env_name") if folder else None
    if not env:
        fail("env_name niet te bepalen (geen .magebox.yaml in de ticketmap?)")
    state["env_name"] = env
    save(dossier, state)
    return env


def cmd_fresh(dossier, args):
    """Is de laatste geslaagde meting nog van de huidige code? Zo niet: eerst de suite opnieuw."""
    state = load(dossier)
    head, tested = head_commit(state), state.get("tests_verified_commit")
    if not tested:
        print("OUD: er is nog geen geslaagde meting vastgelegd — speel de suite af (phases/test.md stap 2)")
        sys.exit(3)
    if head != tested:
        ahead = git(ticketmap(state), "log", "--oneline", f"{tested}..{head}") or ""
        print(f"OUD: gemeten op {tested[:7]} ({(state.get('tests_verified_at') or '?')[11:16]}), de branch staat nu op "
              f"{(head or '?')[:7]} ({len(ahead.splitlines())} commit(s) later) — speel de suite opnieuw af vóór je "
              f"iets als gemeten toont")
        sys.exit(3)
    print(f"VERS: gemeten op de huidige commit {head[:7]} om {(state.get('tests_verified_at') or '?')[11:16]}")


OVERLAP_DAYS = 45  # alleen branches met recente commits tellen als "open werk"


def plan_files(dossier):
    """Paden uit de sectie "Te wijzigen bestanden" van plan.md."""
    path = os.path.join(dossier, "plan.md")
    text = open(path).read() if os.path.exists(path) else ""
    section = find_section(text, "Te wijzigen bestanden") or ""
    return {p.strip().lstrip("./") for p in re.findall(r"`([^`\s]+/[^`\s]+)`", section)}


def cmd_overlap(dossier, args):
    """Raken open branches van andere tickets dezelfde bestanden als dit plan? (vóór checkpoint 1)"""
    state = load(dossier)
    repo = state.get("repo_path")
    base = state.get("base_branch")
    if not base:
        ref = git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "--short") or ""
        base = ref.replace("origin/", "")
        if not base:
            sym = run(["git", "-C", repo, "ls-remote", "--symref", "origin", "HEAD"]).stdout
            m = re.search(r"ref: refs/heads/(\S+)", sym)
            base = m.group(1) if m else "main"
    run(["git", "-C", repo, "fetch", "-q", "origin"])
    mine = plan_files(dossier)
    if not mine:
        print("OVERLAP: geen bestanden gevonden in de sectie 'Te wijzigen bestanden' van plan.md — niets te vergelijken")
        return
    tid = str(state["ticket_id"])
    hits = []
    recent = datetime.datetime.now().timestamp() - OVERLAP_DAYS * 86400
    refs = (git(repo, "for-each-ref", "refs/remotes/origin", "--format=%(refname:short) %(committerdate:unix)") or "")
    for line in refs.splitlines():
        ref, _, stamp = line.rpartition(" ")
        if ref in ("origin/HEAD", "origin", f"origin/{base}") or re.search(rf"(^|/){tid}-", ref):
            continue
        if stamp.isdigit() and int(stamp) < recent:
            continue  # oude, verlaten branches geven alleen ruis
        if run(["git", "-C", repo, "merge-base", "--is-ancestor", ref, f"origin/{base}"]).returncode == 0:
            continue  # al in de base branch
        files = set((git(repo, "diff", "--name-only", f"origin/{base}...{ref}") or "").splitlines())
        shared = sorted(f for f in files if f in mine or any(f.endswith("/" + m) or m.endswith("/" + f) for m in mine))
        if shared:
            who = git(repo, "log", "-1", "--format=%an, %cr", ref) or ""
            hits.append(f"{ref.replace('origin/', '')} ({who}): {', '.join(shared)}")
    if not hits:
        print(f"OVERLAP: geen open branches die dezelfde bestanden raken ({len(mine)} bestand(en) uit het plan vergeleken)")
        return
    print("OVERLAP met open branches (nog niet in " + base + "):")
    for h in hits:
        print("  " + h)
    print("VRAAG: zet bij checkpoint 1 een blok 'Overlap met open branches' met de keuze: bouwen op " + base +
          " (conflict en oplossing in de MR beschrijven) / bovenop die branch(es) bouwen / wachten tot ze gemerged zijn")
    sys.exit(3)


def cmd_cleanup(dossier, args):
    """Na de oplevering: traces en gebouwde scripts weg. De scenario's (tests/*.json), screenshots en rapporten blijven."""
    removed, size = [], 0
    traces = os.path.join(dossier, "traces")
    for path in glob.glob(os.path.join(traces, "*.zip")):
        size += os.path.getsize(path)
        os.remove(path)
        removed.append(os.path.basename(path))
    if os.path.isdir(traces) and not os.listdir(traces):
        os.rmdir(traces)
    scripts = glob.glob(os.path.join(dossier, "tests", "*.js")) + glob.glob(os.path.join(dossier, "tests", "meet", "*.js"))
    for path in scripts:  # bevatten de wachtwoorden van de lokale testaccounts uit testkit.json
        size += os.path.getsize(path)
        os.remove(path)
    print(f"OK: {len(removed)} trace(s) en {len(scripts)} gebouwd(e) script(s) verwijderd ({size // 1024} KB); "
          f"scenario's, screenshots en rapporten blijven staan")


def cmd_test_start(dossier, args):
    _, flags = split_args(args)
    state = load(dossier)
    env = ensure_env(dossier, state)
    env_lock("test", env, ticket_key(dossier, state), "start")
    event = "measure_started_bg" if "--meet" in flags else "test_started_bg"
    save(dossier, state, [(event, option(args, "--note"))])
    print(f"OK: testmarkering gezet ({event})")


def cmd_test_end(dossier, args):
    state = load(dossier)
    key = ticket_key(dossier, state)
    env = ensure_env(dossier, state)
    folder = os.path.realpath(ticketmap(state))
    env_lock("test", env, key, "stop")
    info = env_info(folder)
    if not info.get("serves_folder"):
        env_lock("release", env, key)
        save(dossier, state, [("test_invalidated", f"URL wees naar {info.get('served_root') or 'niets (gestopt)'}")])
        print(f"ONGELDIG: de URL wees bij de eindcheck naar {base(info.get('served_root'))} — het resultaat telt niet; "
              f"lock vrijgegeven. Kies met AskUserQuestion: opnieuw testen / wachten / stoppen")
        sys.exit(3)
    print(f"GELDIG: de URL wees de hele test naar {base(folder)}")


def cmd_release(dossier, args):
    _, flags = split_args(args)
    state = load(dossier)
    env = state.get("env_name")
    if not env:
        print("OK: geen env_name — niets vrij te geven")
        return
    key = ticket_key(dossier, state)
    env_lock("release", env, key)
    if "--db" in flags:
        env_lock("db", env, key, "release")
    print("OK: URL" + (" en DB-claim" if "--db" in flags else "") + f" van {key} vrijgegeven")


def cmd_db_claim(dossier, args):
    _, flags = split_args(args)
    state = load(dossier)
    env = ensure_env(dossier, state)
    key = ticket_key(dossier, state)
    lock, code = env_lock("db", env, key, "claim", *(["--force"] if "--force" in flags else []))
    if code == 3:
        print(f"VRAAG: {lock['db']['ticket']} heeft de DB-claim (sinds {lock['db'].get('since', '')[11:16]}) — "
              f"wachten / toch doorgaan (dan wijzigen beide tickets tegelijk de gedeelde database)")
        sys.exit(3)
    print(f"OK: DB-claim voor {key}")


def cmd_suite_result(dossier, args):
    """Verwerkt de uitvoer van een afgespeelde suite (de JSON van browser_run_code_unsafe)."""
    rest, flags = split_args(args)
    if not rest:
        fail("gebruik: suite-result <dossier> '<json>' [--accept]", 2)
    raw = " ".join(rest).strip()
    if os.path.exists(raw):
        raw = open(raw).read()
    start = raw.find("{")
    try:
        data = json.loads(raw[start:raw.rfind("}") + 1]) if start >= 0 else None
    except ValueError:
        data = None
    if not isinstance(data, dict) or "results" not in data:
        fail("geen geldige suite-uitvoer (verwacht de JSON met 'results')", 2)
    tests = os.path.join(dossier, "tests")
    os.makedirs(tests, exist_ok=True)
    state = load(dossier)
    data["_meta"] = {"at": now(), "commit": head_commit(state)}
    json.dump(data, open(os.path.join(tests, ".last-suite.json"), "w"), indent=1, ensure_ascii=False)
    logs = run(["python3", "-I", os.path.join(HERE, "tt-scenario.py"), "logcheck", dossier]).stdout.strip()
    logs_clean = logs.startswith("LOGS: geen")
    red = [r for r in data["results"] if not r.get("ok")]
    green = [r for r in data["results"] if r.get("ok")]
    print(("GROEN" if not red and logs_clean else "ROOD") + f": {len(green)} groen, {len(red)} rood")
    for r in red:
        f = r.get("failed") or {}
        print(f"  ✗ {r.get('scenario')}: stap {f.get('step')} ({f.get('what')}) — {f.get('error')}"
              + (f" · {f.get('screenshot')}" if f.get("screenshot") else ""))
    print(logs)
    if red or not logs_clean:
        save(dossier, state, [("suite_replayed", f"{len(green)} groen, {len(red)} rood"
                               + ("" if logs_clean else "; nieuwe foutregels in de logs"))])
        print("VOLGENDE: spawn een tester met de rode scenario's (en de foutregels) — de suite zegt waar, niet waarom")
        return
    event = ("suite_replayed", f"{len(green)} groen, geen nieuwe foutregels")
    state["tests_verified_commit"] = data["_meta"]["commit"]
    state["tests_verified_at"] = data["_meta"]["at"]
    print(f"VERS: gemeten om {data['_meta']['at'][11:16]} op commit {(data['_meta']['commit'] or '?')[:7]}")
    if "--accept" not in flags:
        save(dossier, state, [event])
        return
    previous = sorted(glob.glob(os.path.join(dossier, "test-report-ronde-*.md")),
                      key=lambda p: int(re.search(r"(\d+)\.md$", p).group(1)))
    current = os.path.join(dossier, "test-report.md")
    source = current if os.path.exists(current) else (previous[-1] if previous else None)
    checklist = ""
    if source:
        checklist = find_section(open(source).read(), "Handmatige checklist voor de gebruiker") or ""
    moved = archive(dossier, "test-report.md")
    if moved:
        previous.append(os.path.join(dossier, moved))
    def proof(r):
        ident = r.get("scenario") or ""
        return f"testkit.json flow {ident[5:]}" if ident.startswith("flow-") else f"tests/{ident}.json"
    rows = "\n".join(f"| {r.get('ac') or ('flow ' + r['scenario'][5:] if str(r.get('scenario')).startswith('flow-') else r.get('scenario'))}"
                      f" | GESLAAGD | gemeten (suite opnieuw afgespeeld, browser) | {proof(r)} | {r.get('scenario')} |"
                      for r in green)
    report = (f"## Overdracht\nVerdict: PASSED (suite opnieuw afgespeeld; geen tester nodig)\n"
              f"| AC | uitslag | soort meting | bewijs | scenario |\n|---|---|---|---|---|\n{rows}\n"
              f"Automatisch: {len(green)} van {len(green)} · handmatig: zie checklist uit de vorige ronde\n"
              f"Open punten: geen\nLogs: geen nieuwe foutregels\n\n## Bewijs\n\n### Gedraaide tests en commando's\n"
              f"Suite: {len(green)} scenario's (tests/.last-suite.json). {logs}\n"
              + (f"Vorige ronde met het volledige bewijs: {os.path.basename(previous[-1])}\n\n" if previous else "\n")
              + (checklist.replace("### ", "### ", 1) if checklist else
                 "### Handmatige checklist voor de gebruiker\nGeen nieuwe punten.\n"))
    open(os.path.join(dossier, "test-report.md"), "w").write(report)
    old = state.get("status")
    if old == "built":
        state["status"] = "tested"
    elif old == "review_fixing":
        state["status"] = "manual_ok"
    save(dossier, state, [event], old)
    print(f"OK: test-report.md geschreven uit de suite · status {old} → {state.get('status')}")


COMMANDS = {
    "new": cmd_new, "show": cmd_show, "set": cmd_set, "prep": cmd_prep, "done": cmd_done, "brief": cmd_brief,
    "advies": cmd_advies, "merge-tests": cmd_merge_tests, "testprep": cmd_testprep, "guard": cmd_guard,
    "claim": cmd_claim, "test-start": cmd_test_start, "test-end": cmd_test_end, "release": cmd_release,
    "db-claim": cmd_db_claim, "suite-result": cmd_suite_result, "fresh": cmd_fresh,
    "overlap": cmd_overlap, "cleanup": cmd_cleanup,
}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    dossier = os.path.abspath(os.path.expanduser(sys.argv[2]))
    COMMANDS[sys.argv[1]](dossier, sys.argv[3:])


if __name__ == "__main__":
    main()
