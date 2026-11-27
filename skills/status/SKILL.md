---
name: status
description: Toont een overzicht van alle lopende ticket-team tickets - per project de status, fase en volgende stap. Gebruik bij "waar was ik gebleven", "welke tickets lopen er", "ticket status".
argument-hint: "[project-key of leeg voor alles]"
allowed-tools: Read, Bash(ls:*), Bash(cat:*), Bash(git remote:*), Bash(git rev-parse:*), Bash(bash:*), Bash(python3 -I:*), Bash(pwd)
---

# Ticket-team status

Geef een overzicht van de lopende pipeline-tickets uit `<TT_HOME>/`.

## Werkwijze

0. `bash ${CLAUDE_PLUGIN_ROOT}/scripts/tt-env.sh` (pad letterlijk invullen) → `tt_home` (hieronder `<TT_HOME>`), `plugin_name`, `plugin_version`, `scripts`, `sim`. Open het overzicht met één regel: "<plugin_name> v<versie>" (plus "· sim-modus" bij `sim=1`). Gebruik overal letterlijke paden.
1. Bepaal, als je in een git-repo staat, het repo-projectpad van het huidige project: `git remote get-url origin` → strip protocol/host/gebruiker en `.git`. De werkmappen zijn gesleuteld aan het **ticket-project** (het GitLab-project waar het ticket leeft), niet aan de repo. Als "huidig project" markeer je daarom élke project-key die óf gelijk is aan het repo-projectpad (met `/` → `-`), óf in `<TT_HOME>/repo-map.json` naar dit repo-projectpad verwijst (bv. `acme/outlet` → `acme/magento2`). Buiten een repo: geen huidig project.
2. Lijst de werkmappen: `ls <TT_HOME>/` → per project-key de ticketmappen (sla `*-archive-*`-mappen over, tel ze alleen; `repo-map.json`, `process-learnings.md`, `process-learnings-archive.md`, `usage-errors.log`, `glab-calls.log` en de mappen `env-locks`, `sessions`, `heartbeats` en `fixtures` zijn géén werkmappen — negeer ze; binnen een project-key zijn `test-instructions.md`, `test-reference.md`, `testkit.json` en de map `flows` projectbestanden, geen tickets). Is er een argument meegegeven, beperk je tot die project-key.
3. Lees per ticket `state.json` en toon per project een compact overzicht. Draait een ticket in een worktree (`workspace_mode: worktree` met `workspace_path`), zet dan de mapnaam erachter:

```
## <project-key>   ← huidig project (indien van toepassing)
URL: https://globex.magento2.localhost → magento2-795 (#795, fix/795-ideal-crash) · test loopt
#795  Checkout crash bij iDEAL     bug      built           magento2-795   bijgewerkt 2026-07-13
#801  Wishlist delen               feature  waiting_for_context            bijgewerkt 2026-07-10
```

   De **URL-regel** per project (alleen als je in een git-repo van dat project staat, of als een ticket van dat project een `repo_path` heeft): `python3 -I <scripts>/env-info.py <repo_path of huidige map> --quick` en `python3 -I <scripts>/env-lock.py status <env_name>`. Toon waar de URL naar wijst (mapnaam), van welk ticket volgens de lock, of er een test loopt en wie de DB-claim heeft. Spreken lock en vhost elkaar tegen, zet er "⚠ lock klopt niet met de URL" bij. Een `stale` lock (ouder dan 8 uur) markeer je ook.

4. Geef per niet-terminale status de **volgende stap** in gewone taal:
   - `new`/`planning`/`building`/`built`/`manual_ok`/`review_fixing`/`ready_for_delivery`/`tweaking` → "draait verder met `/<plugin_name>:work <id>`"
   - `waiting_for_context` → "wacht op antwoord van de klant — hervat met `/<plugin_name>:work <id>` zodra er antwoord is"
   - `awaiting_evidence` → "wacht op bewijs van jou — voer de checklist uit `diagnosis.md` uit en hervat met `/<plugin_name>:work <id>` met de uitkomsten"
   - `plan_ready` → "plan wacht op jouw beoordeling"
   - `tested` → "wacht op jouw handmatige test"
   - `build_failed` → "bouw geblokkeerd — zie build-report.md"
   - `delivered` → toon de MR-URL; `research_done` → verwijs naar research-report.md; `closed_no_change` → "afgesloten zonder bouw — concepttekst voor het ticket in ticket-comment.md"

   In worktree-modus hoort bij "draait verder" de plek: "open een terminal in `<repo_path>` en typ `/<plugin_name>:work <id>` — de plugin gaat zelf naar `<workspace_path>`".

   **Verbruik**: heeft het dossier een `usage.json` (bijgehouden door de Stop-hook, kost geen modeltokens), zet dan achter het ticket één korte vermelding uit `totals.all.usd`: `$<n> API-waarde` (ontbreekt `usd`: laat het weg). Lees alleen dat ene veld, niet het hele bestand in de chat. Vraagt de gebruiker om meer: `python3 -I <scripts>/usage-report.py <dossier>` voor één ticket of `--all` voor alles.

   Vermeld extra signalen uit state.json waar relevant: `stash_ref` gevuld → "⚠ er staat nog een stash van jou klaar in deze repo"; `review_rounds` of `test_rounds` > 0 → aantal fix-rondes tonen; terminale status met `retrospective_done` op `false` of ontbrekend → "procesretrospective staat nog open — `/<plugin_name>:work <id>` maakt hem af"; `plugin_version` afwijkend van de draaiende versie (of ontbrekend) bij een niet-terminale status → "gestart op plugin v<oud> (nu v<nieuw>) — bij hervatten schakelt het dossier over".
5. Bestaat `<TT_HOME>/` niet of is hij leeg: meld dat er nog geen tickets zijn opgepakt en dat `/<plugin_name>:work <ticket>` de pipeline start.
6. Bestaat `<TT_HOME>/usage-errors.log` en is het gewijzigd sinds de laatste keer dat je het noemde (of de laatste dag), meld dan in één regel dat de plugin-hooks fouten logden (ze falen stil) met het pad, en de laatste foutregel.
7. Bestaat `<TT_HOME>/process-learnings.md`, meld dan onderaan hoeveel leerpunt-blokken (`## `-koppen) erin staan, hoeveel daarvan nog geen `**Verwerkt:**`-regel hebben (dat zijn de open punten), en waar het bestand staat — dat is het logboek met procesverbeteringen die nog in de plugin verwerkt kunnen worden. Zijn er verwerkte blokken, noem dan in één regel dat de gebruiker ze zelf kan verplaatsen naar het archief met `python3 -I <SCRIPTS>/learnings-archive.py` (draai dat nooit zelf).

Houd het compact: dit is een leesoverzicht, start zelf géén agents en wijzig géén state.
