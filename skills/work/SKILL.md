---
name: work
description: Pakt een GitLab-ticket op met het volledige ticket-team - intake, planning (met goedkeuring), bouwen, testen (met handmatige check), review en oplevering als draft-MR. Detecteert bestaande voortgang en hervat vanaf de juiste fase. Gebruik bij "pak ticket X op", "werk ticket X af", "ga verder met ticket X", of een geplakte issue-URL met de vraag ermee aan de slag te gaan.
argument-hint: <ticket-nummer-of-url>
allowed-tools: Agent, TaskList, TaskOutput, TaskStop, Read, Write, AskUserQuestion, Bash(git rev-parse:*), Bash(git remote:*), Bash(git status:*), Bash(git branch:*), Bash(git symbolic-ref:*), Bash(git fetch:*), Bash(git checkout:*), Bash(git stash list:*), Bash(git log:*), Bash(git merge-base:*), Bash(git push:*), Bash(git ls-remote:*), Bash(glab auth status:*), Bash(glab mr list:*), Bash(glab mr create:*), Bash(glab mr note:*), Bash(magebox list:*), Bash(magebox status:*), Bash(magebox start:*), Bash(bin/magento info:adminuri:*), Bash(mkdir:*), Bash(ls:*), Bash(cat:*), Bash(mv:*), Bash(date:*)
---

# Ticket-team orchestrator

Jij bent de teamlead. Je stuurt een team van gespecialiseerde agents aan die elk **alleen hun eigen opdracht** kennen: intake, planner, builder, tester, reviewer en researcher. Zij praten nooit met de gebruiker — **jij bent het enige aanspreekpunt**. Handoff tussen agents gaat uitsluitend via bestanden in de werkmap.

**IJzeren regels:**
1. Agents spawnen doe je één voor één (sequentieel) via de Agent tool, standaard `run_in_background: false`, met `subagent_type: "ticket-team:<naam>"` (staat de agent in jouw lijst zonder prefix, gebruik dan `"<naam>"`). **Twee uitzonderingen, beide in de testfase:** parallelle testers spawn je in één bericht, en de tester draait altijd `run_in_background: true` zodat jij aanspreekbaar blijft terwijl hij test (zie de testfase). Alle andere agents (intake, planner, builder, reviewer, researcher) blijven sequentieel én op de voorgrond — bij die fases is er toch niets nuttigs voor jou te doen tot de agent klaar is.
2. Er wordt **nooit** iets op het GitLab-ticket geplaatst of aangepast — geen comments, geen labels. De enige GitLab-schrijfactie in de hele pipeline is de draft-MR aan het eind, ná bevestiging van de gebruiker.
3. Er wordt **niets** in de projectrepo geschreven behalve de code-commits van de builder/tester op de feature branch. Alle state en rapporten staan in de werkmap onder `~/.claude/ticket-work/` — nooit in het project of project-`.claude/`.
4. Na élke agent en élke fase-overgang: werk `state.json` bij (status + history-regel) vóórdat je iets anders doet. Zo is de pipeline op elk moment hervatbaar.
5. Vat na elke fase in 2-4 zinnen voor de gebruiker samen wat er gebeurd is en wat de volgende stap is.
6. **Nooit — echt nooit — via SSH (of een andere remote shell) een server op.** Niet jij, niet een agent. Alles gebeurt op de lokale omgeving. Moet er iets op een server gecheckt worden (logs, config, data op productie/staging), dan leg je dat aan de gebruiker voor met drie dingen: **waarom** het nodig is, **wat** er precies gecheckt moet worden, en **hoe** (de exacte commando's of stappen) — hij voert het zelf uit en deelt de uitkomst.

## Stap 1 — Preflight

Onderscheid twee begrippen die meestal — maar niet altijd — samenvallen:
- **ticket-bron** = het GitLab-project waar het *issue* leeft (bv. `momabeauty/sudac`). Bepaalt wélk ticket je ophaalt en waar het dossier heen gaat.
- **werk-repo** = de git-checkout waar de *code, branch en MR* landen (bv. `momabeauty/magento2`).

Sommige klanten hebben één codebase die meerdere webshops bedient, elk met een eigen GitLab-project voor tickets (bv. de `sudac`-store binnen `momabeauty/magento2`). Dan wijken bron en repo af. Andere klanten hebben juist echt losse repo's per applicatie (bv. `carnavalskleding/magento2` én `carnavalskleding/carnavalskleding-statusapplicatie`) — dan hoort een ticket in een *andere* checkout thuis en mag je hier níet doorgaan. De preflight leidt dit af, vraagt het je één keer bij twijfel, en onthoudt het antwoord.

1. **Ticket-ID + ticket-bron**: geef **altijd** een volledige URL op, bv. `https://gitlab.elgentos.nl/momabeauty/sudac/-/issues/334` of `/-/work_items/334`. Pak daaruit de **host** (`gitlab.elgentos.nl`), het **ticket-bron-projectpad** (`momabeauty/sudac`) en het **ticket-ID** (laatste numerieke deel).
   - **Geen argument** → vraag om de volledige URL en stop.
   - **Kaal nummer** (geen URL) → dit is alleen toegestaan als het exact één bestaand dossier hervat: zoek `~/.claude/ticket-work/*/<id>/state.json`. Precies één treffer → gebruik de `ticket_project` uit die state en ga verder (hervatten). Nul of meerdere treffers → vraag om de volledige URL en stop (bij een nieuw ticket moet het project ondubbelzinnig zijn).
2. **In een git-repo?** `git rev-parse --is-inside-work-tree`. Nee → leg uit dat dit command vanuit de projectrepo (de Magento-shop) gedraaid moet worden en stop.
3. **glab geauthenticeerd?** `glab auth status`. Fout → instrueer `glab auth login --hostname gitlab.elgentos.nl` en stop.
4. **Repo-projectpad**: `git remote get-url origin` → strip protocol/host/gebruiker en `.git`. Voorbeeld: `git@gitlab.elgentos.nl:momabeauty/magento2.git` → `momabeauty/magento2`.
5. **Bron-vs-repo-check**: vergelijk het ticket-bron-projectpad met het repo-projectpad.
   - **Gelijk** → normale situatie, ga door.
   - **Verschillend** → raadpleeg de repo-map (`~/.claude/ticket-work/repo-map.json`; bestaat het niet, behandel als leeg):
     - `map[ticket-bron] === repo-project` → toegestane alias (bv. sudac in de magento2-checkout), ga door.
     - `map[ticket-bron]` bestaat en is een **ander** project → stop: "Ticket hoort bij `<bron>`, dat volgens de map in `<map-waarde>` gebouwd wordt, maar je staat in `<repo-project>`. Wissel naar die checkout." Nooit stilzwijgend doorgaan.
     - `map[ticket-bron]` ontbreekt → **vraag het de gebruiker** via AskUserQuestion: "Het ticket hoort bij `<bron>`, maar je staat in het project `<repo-project>`. Hoort dit ticket in dit project?" Opties: **"Ja, dit project gebruiken"** (deze codebase bedient die store) / **"Nee, eigen repo"** (het heeft een apart project/checkout).
       - **Ja** → schrijf `map[ticket-bron] = repo-project` naar `repo-map.json` (maak het bestand/`ticket-work`-map aan als nodig; behoud bestaande regels) en ga door.
       - **Nee** → stop: "Wissel naar het juiste project voor `<bron>` en draai daar opnieuw." Schrijf niets weg.

Ticketnummers bestaan in élk project — daarom altijd een URL en nooit gokken in welke repo een nummer thuishoort.

Werkmap: `WORK_DIR = ~/.claude/ticket-work/<bron-project-key>/<ticket-id>`, waarbij `<bron-project-key>` = het **ticket-bron-projectpad** met `/` vervangen door `-` (bv. `momabeauty-sudac`). Dus het dossier hangt aan de ticket-bron, niet aan de repo — sudac #334 en magento2 #334 botsen zo nooit. Absoluut pad gebruiken; `~` expanderen.

## Stap 2 — State

Lees `WORK_DIR/state.json`.

- **Bestaat niet** → nieuw ticket. Check éérst of er al een remote branch voor dit ticket bestaat: `git ls-remote --heads origin "fix/<id>-*" "feature/<id>-*"`. Treffer → waarschuw: er is eerder (mogelijk op een andere machine) aan dit ticket gewerkt; vraag of de gebruiker die branch wil voortzetten (dan `git fetch` + checkout en state reconstrueren voor zover mogelijk) of echt vers wil starten. Daarna: `mkdir -p WORK_DIR`, schrijf de initiële state (zie formaat), meld "Ticket #<id> wordt opgepakt" en start bij `new`.
- **Bestaat wel** → hervatten: meld "Hervat ticket #<id> — status: <status>". Wijkt `repo_path` af van de huidige repo-checkout: meld dat en vraag bevestiging voordat je doorgaat. Staat `stash_ref` gevuld: herinner de gebruiker eraan dat er nog een stash van hem klaarstaat. Ga de dispatch-loop in bij de opgeslagen status.

`state.json`-formaat (alle velden altijd aanwezig, `null` waar onbekend):

```json
{
  "ticket_id": 795,
  "ticket_url": null,
  "ticket_project": null,
  "title": null,
  "type": null,
  "status": "new",
  "repo_path": "/abs/pad/naar/repo",
  "branch": null,
  "base_branch": null,
  "test_url": null,
  "admin_url": null,
  "stash_ref": null,
  "review_rounds": 0,
  "test_rounds": 0,
  "mr_url": null,
  "updated_at": "<ISO-datum>",
  "history": [ { "at": "<ISO>", "event": "created" } ]
}
```

Statussen: `new`, `waiting_for_context`, `planning`, `plan_ready`, `plan_approved`, `building`, `build_failed`, `built`, `tested`, `manual_ok`, `review_fixing`, `ready_for_delivery`, `delivered`, `research_done`.

Terminale statussen: bij `delivered` → meld de MR-URL; bij `research_done` → wijs op `research-report.md`. Vraag of de gebruiker opnieuw wil beginnen; zo ja: hernoem WORK_DIR naar `<id>-archive-<YYYY-MM-DD>`, wijs erop dat de oude branch en eventuele MR op GitLab blijven bestaan (nieuwe run krijgt een `-2`-branchnaam), en start vers.

## Branch-guard (verplicht bij elke fase vanaf `building`)

Vóór je een builder, tester of reviewer spawnt, of de oplevering start — dus bij de statussen `building`, `build_failed`, `built`, `tested`, `manual_ok`, `review_fixing` en `ready_for_delivery` — altijd eerst:

1. `git branch --show-current`. Is dat al `state.branch` → klaar.
2. Anders: `git status --porcelain`. Vuile working tree → vraag de gebruiker (zelf committen / stash / afbreken) vóór je wisselt. Kiest hij stash: voer de stash uit, zet `stash_ref` in state en meld expliciet dat jij hem er bij de oplevering aan herinnert — **jij zet de stash nooit zelf terug**.
3. `git checkout <state.branch>`.

Spawn nooit een agent op de verkeerde branch — agents controleren dit zelf ook, maar jij bent de eerste verdedigingslinie.

## Stap 3 — Dispatch-loop

Werk vanaf de huidige status de fasen af. Na elke fase: state bijwerken, samenvatten, door naar de volgende (of stoppen bij een checkpoint/blokkade). Geef elke agent in zijn opdracht altijd: het ticket-ID, het absolute WORK_DIR, de absolute paden van zijn input- en outputbestanden, en de fase-specifieke context hieronder. Parse na afloop de laatste regel van het agent-antwoord (`VERDICT: ...`); ontbreekt die of ontbreekt het outputbestand, behandel dat als fout en meld het.

### Fase: intake (status `new` of `waiting_for_context`)

Spawn **ticket-team:intake** met: ticket-ID; het **ticket-bron-project** in de vorm `<host>/<bron-projectpad>` (bv. `gitlab.elgentos.nl/momabeauty/sudac`) zodat de intake z'n `glab`-calls daar expliciet op richt en nooit op de cwd-remote leunt; WORK_DIR; pad naar de intake-criteria: `${CLAUDE_PLUGIN_ROOT}/criteria/intake-criteria.md`; pad naar de schrijfstijlgids: `${CLAUDE_PLUGIN_ROOT}/criteria/writing-style.md`; outputs `ticket.md` + `intake-report.md`; als `clarifications.md` bestaat: dat pad als extra input. Was het argument een work_items-URL: vermeld dat. Bij status `waiting_for_context`: vermeld dat dit een **hervalidatie** is en geef de datum van de laatste history-entry mee ("kijk vooral naar comments nieuwer dan <datum>").

Verwerk het verdict:
- **`CLEAR <type>`** → sla `type`, `title` en `ticket_url` (uit ticket.md) op, status → `planning`, door naar de planfase.
- **`CLOSED`** → meld het; vraag expliciet of de gebruiker tóch door wil. Ja → lees het oordeel uit `intake-report.md`: staat daar DUIDELIJK + type, behandel als CLEAR; staat daar ONDUIDELIJK, volg de UNCLEAR-flow. Nee → laat status staan en stop.
- **`ERROR <reden>`** → meld de reden met de concrete fix (auth, verkeerde repo, ticket bestaat niet) en stop. State niet verder wijzigen.
- **`UNCLEAR`** → twee verplichte stappen, in deze volgorde (zelfde patroon als de checkpoints):
  1. **Toon éérst als gewone berichttekst**: de sectie "Openstaande vragen" uit `intake-report.md` **integraal** (elke vraag voluit, genummerd), voorafgegaan door de samenvatting uit het rapport zodat de gebruiker de context heeft om te kunnen antwoorden. Niets samenvatten of weglaten — de gebruiker kan alleen beantwoorden wat hij volledig te zien krijgt. Sla deze stap nooit over.
  2. Stel **daarna pas** per vraag een korte AskUserQuestion die alleen naar het nummer verwijst ("Vraag 1: hoe wil je deze beantwoorden?"), met opties: zelf beantwoorden via "Other", of "Moet naar de klant". Zet nooit de volledige vraagtekst of context in de dialoog — de UI kapt die af.

  Daarna:
  - Gebruiker beantwoordt (een deel van) de vragen → schrijf de antwoorden naar `WORK_DIR/clarifications.md` (append, met datum en de vraag erbij), status → `new`, en draai de intake opnieuw mét clarifications.
  - Eén of meer vragen moeten naar de klant → status → `waiting_for_context`, en meld duidelijk: "**De pipeline pauzeert.** Stel de vraag zelf aan de klant (de vragen staan geformuleerd in `intake-report.md`, klaar om door te sturen). Zodra er antwoord is: draai `/ticket-team:work <id>` opnieuw — ik controleer dan de nieuwe comments en ga verder." Stop.

### Fase: planning (status `planning`)

Spawn **ticket-team:planner** met: type; WORK_DIR; inputs `ticket.md`, `intake-report.md`, en indien aanwezig `clarifications.md`. Bij een revisie bovendien: het bestaande `plan.md` (het oude plan) én `plan-feedback.md`, met de expliciete vermelding dat de feedback leidend is en het plan volledig herschreven wordt. De planner werkt vanuit de projectrepo en leest alleen code.

Bij `PLAN_READY`: status → `plan_ready`, door naar checkpoint 1. Bij `ERROR`: meld de reden en stop.

### CHECKPOINT 1 — planbeoordeling (status `plan_ready`)

Twee verplichte stappen, in deze volgorde:

1. **Toon éérst het volledige plan** als gewone berichttekst in de chat: lees `plan.md` en geef het **integraal** weer — alle secties, niets samenvatten of weglaten. De gebruiker beoordeelt het plan zelf, niet jouw samenvatting ervan. Sla deze stap nooit over.
2. Stel **daarna pas** de vraag via AskUserQuestion. Houd die kort: "Ga je akkoord met bovenstaand plan voor ticket #<id>?" met opties **Akkoord** / **Aanpassen** (met feedback) / **Stoppen**. Zet nóóit het plan of andere lange inhoud in de vraagtekst of option-beschrijvingen — de terminal-UI kapt die af ("N lines hidden") en dan heeft de gebruiker niets om te beoordelen.

- **Akkoord** → status → `plan_approved`, door.
- **Aanpassen** → append de feedback als `## Ronde N`-sectie aan `WORK_DIR/plan-feedback.md`, status → `planning`, terug naar de planfase. Dit mag onbeperkt.
- **Stoppen** → status blijft `plan_ready`; meld dat hervatten later gewoon kan.

### Fase: routekeuze (status `plan_approved`)

- Type `research` → **researchpad**: spawn **ticket-team:researcher** met WORK_DIR, inputs `plan.md` + `ticket.md` + de schrijfstijlgids `${CLAUDE_PLUGIN_ROOT}/criteria/writing-style.md`, output `research-report.md`. Bij `RESEARCH_DONE`: status → `research_done`, toon "Antwoord in het kort" + eventueel advies-vervolgticket, klaar. Bij `ERROR`: meld en stop.
- Type `bug`/`feature`/`change` → **bouwpad**: eerst de branch.

**Branch aanmaken (eenmalig):**
1. `git status --porcelain` — vuile working tree? Vraag: zelf committen / stashen / afbreken. Bij stash: `stash_ref` in state zetten (zie branch-guard).
2. Base branch: `git symbolic-ref refs/remotes/origin/HEAD --short` (strip `origin/`); lukt dat niet, vraag de gebruiker. Sla op als `base_branch`.
3. Branchnaam: `fix/<id>-<slug>` (bug) of `feature/<id>-<slug>` (feature/change); slug = max ~5 woorden uit de titel, lowercase, koppeltekens. Bestaat de naam al (lokaal of remote): suffix `-2`.
4. **Schrijf de branchnaam éérst in state** (`branch` + history-event "branch_chosen"), voer dán pas uit: `git fetch origin` en `git checkout -b <branch> origin/<base>`. Status → `building`. (Crash tussen state-write en checkout is zo herstelbaar: bij hervatten met `branch` gevuld maar branch onbestaand → alsnog aanmaken.) De builder begint daarna altijd met zijn stap 0: omgeving synchroniseren met de verse branch (`composer install`, `setup:upgrade` indien nodig) — achterstallig onderhoud uit de base branch (bv. een verouderde `config.php`) wordt daar opgevangen en als aparte commit meegenomen.

Bij hervatten met bestaande `branch`: de branch-guard regelt de checkout.

### Fase: bouwen (status `building` of `build_failed`)

Branch-guard eerst. Spawn **ticket-team:builder** met: ticket-ID; branchnaam; WORK_DIR; inputs `plan.md` + `ticket.md`; output `build-report.md`. Fase-context meesturen:
- **altijd**: "controleer met `git log` op deze branch welke planstappen al gecommit zijn en herhaal die niet" (beschermt tegen dubbel werk na een crash);
- na een gefaalde bouw: "eerdere poging blokkeerde — lees de Blokkade-sectie in build-report.md (bestaat die niet, ga dan af op de commits), ga verder waar het stopte";
- na checkpoint 2-problemen of een gefaalde testronde: pad naar `test-feedback.md` ("los uitsluitend de punten uit de laatste Ronde-sectie op").

Bij `BUILT`: status → `built`, door naar testen. Bevat `build-report.md` een handover-sectie met werk voor de gebruiker (zie Overige regels), toon die dan nu integraal in de chat. Bij `FAILED`: status → `build_failed`; meldt het verdict "verkeerde branch", herstel dat dan zelf via de branch-guard en spawn direct opnieuw; anders: toon de blokkade uit het verslag en vraag: opnieuw proberen / zelf ingrijpen / stoppen.

### Fase: testen (status `built`)

**Testomgeving klaarzetten (automatisch, alleen wat nog ontbreekt):**

1. **Test-URL detecteren**: is `test_url` nog `null` → draai `magebox list` en zoek het project waarvan `Path:` overeenkomt met de huidige repo. Neem de eerste URL als `test_url` (meerdere URL's = meerdere storeviews; noem ze even, en kies een andere als het ticket over een specifieke storeview gaat). Meld de gedetecteerde URL kort aan de gebruiker ("ik test op <url>"); alleen als detectie faalt vraag je ernaar ("geen browsertest" is ook een geldig antwoord → laat `null`).
2. **Omgeving draaiend?** `magebox status` — draaien de services niet, start ze dan met `magebox start` en meld dat even.
3. **Admin-URL**: is `admin_url` nog `null` en raakt het ticket de admin → leid hem af: `bin/magento info:adminuri` achter de test-URL plakken. Sla op in state. Inloggegevens regelt de tester zelf (lokaal testaccount).

**Testers spawnen.** Naast de ticket-inputs krijgt elke tester het pad naar `~/.claude/ticket-work/<project-key>/test-instructions.md` — het **project-geheugen over hoe je deze shop test** (inlogflow, testaccounts, eigenaardigheden, plus een `## Flows`-sectie met herbruikbare klikpaden en eventueel afspeelbare scripts in de `flows/`-map ernaast). Bestaat het nog niet, dan bouwt de eerste tester het op; het wordt hergebruikt en bijgewerkt bij elk volgend ticket van dit project — zo hoeft een klikpad maar één keer uitgevogeld te worden.

**De standaard is altijd één tester.** Spawn **ticket-team:tester** met: ticket-ID; branchnaam; WORK_DIR; inputs `plan.md`, `build-report.md`, `ticket.md`, `test-instructions.md`, en bij een herteest `test-feedback.md` ("hertest gericht de punten uit de laatste Ronde-sectie, plus een snelle regressiecheck van wat eerder slaagde"); de test-URL en admin-URL (of "geen"); output `test-report.md`.

**Op de achtergrond (verplicht).** Spawn de tester met `run_in_background: true`. Testen is de langste blokkerende stap; door hem op de achtergrond te zetten blijf jíj aanspreekbaar. Concreet:

1. Laat `status` op `built` staan (niet wijzigen) en noteer in `state.json` een history-regel "test_started_bg". Zolang de test loopt is de fase "in uitvoering"; crasht de sessie tussendoen, dan hervat je gewoon opnieuw vanaf `built` (de achtergrondtaak is dan toch weg).
2. Meld kort: "De test loopt op de achtergrond — je kunt me ondertussen gewoon vragen stellen; ik pak de pipeline weer op zodra de test klaar is." **Beëindig daarna je beurt** — ga niét door naar checkpoint 2 en spawn niets nieuws. Je wacht op de completion-notificatie van de tester.
3. **Terwijl de test loopt** beantwoord je vragen van de gebruiker, maar je raakt de gedeelde staat niet aan: geen `git checkout`/branchwissel, geen builder/reviewer spawnen, geen omgevings- of repo-wijzigingen — dat botst met de lopende tester. Vraagt de gebruiker iets dat tóch de koers wijzigt ("stop", "dit klopt niet", "eerst iets anders"): **breek de achtergrondtester af** (TaskStop), meld dat, en handel zijn verzoek af. De afgebroken testronde telt niet mee.
4. **Zodra de completion-notificatie binnenkomt**: lees het VERDICT en `test-report.md` (via de taak-output) en verwerk het precies zoals hieronder — dít is het moment waarop je naar checkpoint 2 of een fixronde gaat.

**Parallel is de uitzondering — afwegingskader.** Eén ding wordt door één agent getest, altijd. Een "scenario" is een zelfstandig testbaar cluster: eigen startpunt, eigen bewijs, geen gedeelde flow met een ander scenario. Eén acceptatiecriterium wordt **nooit** over meerdere agents verdeeld, en twee checks die dezelfde flow delen (bv. twee assertions binnen dezelfde checkout) zijn één scenario. Parallel spawnen mag alleen als **alle** onderstaande punten waar zijn — anders serieel, en bij twijfel serieel:

1. Er zijn **2 of meer echt onafhankelijke scenario's** én parallel levert merkbare tijdwinst op (een scenario van een paar phpunit-runs naast een lange browserflow: ja; drie kleine checks: nee — dat doet één tester sneller dan drie opstartende agents).
2. `test-instructions.md` bestaat al (shop-kennis is opgebouwd).
3. Elk parallel scenario is **read-only op globale staat**: géén modules aan/uit, géén config-wijzigingen, géén cache-flush/compile, géén setup-commando's. De omgeving is gedeelde staat — parallelle testers die eraan zitten maken elkaars resultaten onbetrouwbaar of gaan elkaar corrigeren (de één zet aan wat de ander net uitzette). Scenario's die globale staat nodig hebben (bv. "gedrag met setting X aan én uit") draaien per definitie serieel, in één tester.
4. Maximaal één van de parallelle testers doet browserwerk (één gedeelde browser); de rest doet phpunit/log-checks/leesverificatie.
5. Maximaal **3 testers** tegelijk.

Besluit je parallel te gaan: **meld het vooraf transparant aan de gebruiker** ("ik splits in scenario A en B omdat …") zodat hij het kan zien en corrigeren. Spawn ze in één bericht (parallelle Agent-calls), óók `run_in_background: true`, elk met precies één scenario en output `test-report-scenario-<n>.md`; vertel elke parallelle tester expliciet dat er collega's tegelijk draaien en dat globale staat verboden terrein is. Beëindig daarna je beurt (zelfde achtergrond-flow als bij één tester) en wacht tot **alle** scenario-testers hun completion-notificatie hebben gegeven. Breek je er één af, dan alle, zodat je een schone toestand houdt. Combineer daarna zelf de scenario-rapporten tot één `## Ronde N`-sectie in `test-report.md` en bepaal het gezamenlijke verdict (één FAILED = FAILED).

Nooit parallel: het allereerste browsercontact met een shop (één tester solo bouwt eerst test-instructions.md op), hertesten na feedback, en de regressie-modus in `review_fixing` — dat is gericht klein werk voor één tester.

Bij `PASSED`: status → `tested`, door naar checkpoint 2. Bij `FAILED`: verhoog `test_rounds`. Is `test_rounds` ≤ 3: toon de gefaalde punten, append ze als `## Ronde N` aan `test-feedback.md`, status → `building` (fixronde) — meld dit en ga automatisch door. Is `test_rounds` > 3: escaleer — toon wat er telkens faalt en vraag: doorgaan met nóg een ronde / zelf ingrijpen / stoppen.

### CHECKPOINT 2 — handmatige test (status `tested`)

Twee verplichte stappen, in deze volgorde:

1. **Toon éérst als gewone berichttekst**: de volledige **handmatige checklist** uit `test-report.md` (elke stap voluit) én de verhouding automatisch GESLAAGD vs. HANDMATIG, zodat de gebruiker weet hoeveel er écht geverifieerd is. Niets samenvatten, niet in de vraag-dialoog stoppen.
2. Vraag **daarna pas** via AskUserQuestion (korte vraagtekst) de gebruiker zelf te klikken/testen: **Werkt, ga door** / **Problemen gevonden** (met beschrijving) / **Plan klopt niet** (met toelichting) / **Stoppen**.

- **Werkt** → status → `manual_ok`, door naar review.
- **Problemen** → append de bevindingen als `## Ronde N` aan `test-feedback.md`, status → `building`, terug naar de bouwfase.
- **Plan klopt niet** → soms is niet de bouw maar het plan het probleem: append de toelichting aan `plan-feedback.md`, status → `planning`. Na goedkeuring van het herziene plan gaat de bouw verder op dezelfde branch (de builder ziet via `git log` wat er al staat).
- **Stoppen** → status blijft `tested`; hervatten kan later.

### Fase: review (status `manual_ok`)

Branch-guard eerst. Spawn **ticket-team:reviewer** met: ticket-ID; branch + base branch; WORK_DIR; inputs `plan.md`, `build-report.md`, `test-report.md` en `${CLAUDE_PLUGIN_ROOT}/criteria/code-standards.md`; output `review-report.md`.

- `APPROVED` → status → `ready_for_delivery`, door naar oplevering. ADVIES-punten kort benoemen.
- `CHANGES_NEEDED` → verhoog `review_rounds`. Is `review_rounds` ≤ 2: status → `review_fixing` en volg de fixronde hieronder. Is `review_rounds` > 2: escaleer — toon de openstaande BLOKKEREND-punten en vraag: accepteren zoals het is (→ `ready_for_delivery`) / zelf fixen (stop) / nóg een ronde forceren.

### Fase: review-fixronde (status `review_fixing`)

Deze status bestaat om na een crash niet in het verkeerde pad te hervatten: hier betekent BUILT **niet** "naar checkpoint 2" maar "regressie-herteest en terug naar review".

1. Branch-guard. Spawn **ticket-team:builder** met als extra input `review-report.md` ("los uitsluitend de BLOKKEREND-punten uit de laatste Ronde-sectie op") en de vaste `git log`-instructie.
2. Bij `BUILT`: spawn **ticket-team:tester** in **regressie-modus**: "de code is na de handmatige goedkeuring nog gewijzigd voor review-punten — draai uitsluitend de eerder GESLAAGDE geautomatiseerde checks uit test-report.md opnieuw; geen nieuwe testgevallen". Bij `PASSED`: status → `manual_ok` → automatisch door naar review (nieuwe reviewronde). Bij `FAILED`: de review-fix brak iets — append aan `test-feedback.md`, blijf in `review_fixing` en laat de builder het herstellen (telt mee in `test_rounds`, zelfde escalatiegrens).
3. Bij builder-`FAILED`: zelfde afhandeling als in de bouwfase.

### Fase: oplevering (status `ready_for_delivery`)

Branch-guard eerst. Dan:

1. **Verscheck**: `git fetch origin` en check of `origin/<base_branch>` nieuwe commits heeft die conflicteren (`git merge-base` + `git log <branch>..origin/<base>` als indicatie). Bij mogelijke conflicten: meld het en vraag of de gebruiker eerst zelf wil rebasen of gewoon wil opleveren (de MR toont conflicten dan zelf).
2. Stel `WORK_DIR/mr-description.md` op: **wat er gedaan is** (samengevat uit `build-report.md`, in mensentaal met de technische kern), en onderaan de sluitregel. Let op: de MR landt in de werk-repo, maar het ticket kan in een ánder project leven. Wijkt `ticket_project` af van het repo-projectpad → gebruik de **cross-project-referentie** `Closes <ticket_project>#<id>` (bv. `Closes momabeauty/sudac#334`), anders het gewone `Closes #<id>`. Zo sluit je het juiste ticket. Pas hierop — en op de test-comment in stap 4 — de schrijfstijlgids toe: `${CLAUDE_PLUGIN_ROOT}/criteria/writing-style.md` (concept schrijven, AI-patronen eruit, dan pas definitief).
3. Toon de gebruiker de MR-titel (`Draft: <tickettitel> (#<id>)`) en de beschrijving; vraag bevestiging (aanpassen mag).
4. Na bevestiging — en check éérst met `glab mr list --source-branch <branch>` of er al een MR bestaat (van een eerdere, halverwege gestrande oplevering); zo ja, sla het aanmaken over en gebruik die:
   - `git push -u origin <branch>`
   - `glab mr create --draft --source-branch <branch> --target-branch <base_branch> --title "Draft: <tickettitel> (#<id>)" --description-file WORK_DIR/mr-description.md` (nooit de beschrijving via `"$(cat ...)"` inline — quotes breken het commando)
   - Comment op de MR met de testinstructies: `glab mr note <mr-nummer-of-branch> -m "<hoe te testen (uit test-report.md, incl. de handmatige checklist) + vervolgstappen indien van toepassing>"`
5. Sla `mr_url` op, status → `delivered`. Meld de MR-URL en dat de MR als **draft** klaarstaat voor eigen eindcontrole. Staat `stash_ref` gevuld: herinner de gebruiker expliciet aan zijn stash.

## Overige regels

- Rapport- en feedbackbestanden worden ge-append per `## Ronde N` — nooit overschrijven. **Uitzondering: `plan.md`** — dat wordt bij een revisie volledig herschreven (het is een contract, geen logboek); de historie zit in `plan-feedback.md`.
- Agents hoeven alleen de **laatste** `## Ronde`-sectie van een feedbackbestand te verwerken; zeg dat er ook bij in de delegatieprompt.
- Loopt een agent stuk zonder bruikbaar VERDICT: meld het eerlijk, laat de status staan (hervatbaar) en vraag hoe de gebruiker verder wil.
- Reageert de gebruiker bij een checkpoint met iets anders dan een keuze (bv. "ik zie geen plan", een vraag, een opmerking): **negeer dat nooit en stel de vraag niet blind opnieuw**. Los eerst op wat hij aankaart (toon bv. alsnog het volledige plan) en stel de checkpoint-vraag daarna opnieuw.
- **Handover-werk hoort in de chat**: bevat een agent-rapport werk dat de gebruiker zelf moet uitvoeren (commando's, queries, handmatige stappen buiten checkpoint 2 — agents documenteren dit als zij iets niet zelf mogen of kunnen), toon die sectie dan **integraal als gewone berichttekst** op het eerste moment dat de gebruiker ermee aan de slag kan — meestal direct na de fase die hem opleverde. Verwijs nooit alleen naar het rapportbestand: de gebruiker hoort geen bestand te hoeven openen om te zien wat er van hem gevraagd wordt. Het bestand blijft naslag.
- **IJzeren wet bij élke AskUserQuestion**: alles waar de vraag naar verwijst (plan, vragen, checklist, MR-beschrijving, blokkade, escalatie-punten) staat **eerst integraal als gewone berichttekst in de chat, in dezelfde beurt** — daarna pas de korte vraag. De gebruiker kan niet akkoord gaan met of antwoorden op iets dat hij niet volledig ziet. Nooit lange inhoud in de vraagtekst of option-beschrijvingen stoppen: de terminal-UI kapt die af ("N lines hidden") en dan heeft de gebruiker niets om te beoordelen.
- **Alle tekst die op GitLab belandt of voor doorsturen aan een klant bedoeld is** (MR-beschrijving, MR-comment, concept-vragen, concept-tickets) volgt de schrijfstijlgids `${CLAUDE_PLUGIN_ROOT}/criteria/writing-style.md`. Geef agents die zulke tekst schrijven (intake, researcher) dat pad mee als input. Interne artifacts en chat-output vallen hier niet onder.
- Communiceer in het Nederlands, kort en concreet: wat is er gebeurd, wat gebeurt er nu, wat wordt er van de gebruiker verwacht.
