---
name: status
description: Toont een overzicht van alle lopende ticket-team tickets - per project de status, fase en volgende stap. Gebruik bij "waar was ik gebleven", "welke tickets lopen er", "ticket status".
argument-hint: "[project-key of leeg voor alles]"
allowed-tools: Read, Bash(ls:*), Bash(cat:*), Bash(git remote:*), Bash(git rev-parse:*)
---

# Ticket-team status

Geef een overzicht van de lopende pipeline-tickets uit `~/.claude/ticket-work/`.

## Werkwijze

0. Lees de pluginversie: `cat ${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`, veld `version`. Open het overzicht met één regel: "ticket-team plugin v<versie>".
1. Bepaal, als je in een git-repo staat, het repo-projectpad van het huidige project: `git remote get-url origin` → strip protocol/host/gebruiker en `.git`. De werkmappen zijn gesleuteld aan het **ticket-project** (het GitLab-project waar het ticket leeft), niet aan de repo. Als "huidig project" markeer je daarom élke project-key die óf gelijk is aan het repo-projectpad (met `/` → `-`), óf in `~/.claude/ticket-work/repo-map.json` naar dit repo-projectpad verwijst (bv. `momabeauty/sudac` → `momabeauty/magento2`). Buiten een repo: geen huidig project.
2. Lijst de werkmappen: `ls ~/.claude/ticket-work/` → per project-key de ticketmappen (sla `*-archive-*`-mappen over, tel ze alleen; het bestand `repo-map.json` is géén werkmap — negeer het). Is er een argument meegegeven, beperk je tot die project-key.
3. Lees per ticket `state.json` en toon per project een compact overzicht:

```
## <project-key>   ← huidig project (indien van toepassing)
#795  Checkout crash bij iDEAL     bug      building        bijgewerkt 2026-07-13
#801  Wishlist delen               feature  waiting_for_context  bijgewerkt 2026-07-10
```

4. Geef per niet-terminale status de **volgende stap** in gewone taal:
   - `new`/`planning`/`building`/`built`/`manual_ok`/`review_fixing`/`ready_for_delivery`/`tweaking` → "draait verder met `/ticket-team:work <id>`"
   - `waiting_for_context` → "wacht op antwoord van de klant — hervat met `/ticket-team:work <id>` zodra er antwoord is"
   - `awaiting_evidence` → "wacht op bewijs van jou — voer de checklist uit `diagnosis.md` uit en hervat met `/ticket-team:work <id>` met de uitkomsten"
   - `plan_ready` → "plan wacht op jouw beoordeling"
   - `tested` → "wacht op jouw handmatige test"
   - `build_failed` → "bouw geblokkeerd — zie build-report.md"
   - `delivered` → toon de MR-URL; `research_done` → verwijs naar research-report.md; `closed_no_change` → "afgesloten zonder bouw — concepttekst voor het ticket in ticket-comment.md"

   Vermeld extra signalen uit state.json waar relevant: `stash_ref` gevuld → "⚠ er staat nog een stash van jou klaar in deze repo"; `review_rounds` of `test_rounds` > 0 → aantal fix-rondes tonen; terminale status met `retrospective_done` op `false` of ontbrekend → "procesretrospective staat nog open — `/ticket-team:work <id>` maakt hem af"; `plugin_version` afwijkend van de draaiende versie (of ontbrekend) bij een niet-terminale status → "gestart op plugin v<oud> (nu v<nieuw>) — bij hervatten schakelt het dossier over".
5. Bestaat `~/.claude/ticket-work/` niet of is hij leeg: meld dat er nog geen tickets zijn opgepakt en dat `/ticket-team:work <ticket>` de pipeline start.
6. Bestaat `~/.claude/ticket-work/process-learnings.md`, meld dan onderaan hoeveel leerpunt-blokken (`## `-koppen) erin staan, hoeveel daarvan nog geen `**Verwerkt:**`-regel hebben (dat zijn de open punten), en waar het bestand staat — dat is het logboek met procesverbeteringen die nog in de plugin verwerkt kunnen worden.

Houd het compact: dit is een leesoverzicht, start zelf géén agents en wijzig géén state.
