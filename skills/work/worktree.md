# Worktree-modus en de gedeelde URL — naslag bij SKILL.md

Dit bestand hoort bij de orchestrator (`SKILL.md`). Lees de sectie die `SKILL.md` noemt op het moment dat
je hem nodig hebt. Begrippen:

- **SCRIPTS** — `scripts=` uit `tt-env.sh` (absoluut pad). **TT_HOME** — `tt_home=` uit `tt-env.sh`.
- **ticket-key** — `<bron-project-key>#<id>`, bv. `globex-magento2#795`. Zo heet het ticket in de lock.
- **suffix** — maakt mapnamen uniek per ticket: `<id>`, of `<laatste deel van het bron-projectpad>-<id>`
  als het ticket in een ander GitLab-project leeft dan de repo (outlet-ticket 334 in `acme/magento2` → `outlet-334`).
  Zo botsen outlet#334 en magento2#334 nooit.
- **hoofdcheckout** — de git-checkout waarin de gebruiker de terminal opende (`repo_path`).
- **ticketmap** — de map waarin dit ticket draait: `workspace_path` in worktree-modus, `repo_path` in checkout-modus.
- **omgeving** — de magebox-omgeving van het project (`env_name`). Alle worktrees van een project delen die: één
  URL, één database, één Redis, één OpenSearch, en `pub/media` (symlink naar de hoofdcheckout). Al het andere
  is per map: `vendor/` en de andere genegeerde bestanden zijn kopieën, `generated/`, `var/` (o.a. cache) en
  `pub/static` beginnen leeg. Een worktree kost daardoor ±1 GB, tijdelijk (opgeruimd na de oplevering).
- **worktrees actief** — `git worktree list` in de hoofdcheckout toont meer dan één regel.

**Scripts altijd met letterlijke paden aanroepen, één per Bash-call.** Vul `SCRIPTS`, mappen en namen zelf in vóór je
het commando schrijft: `python3 -I /pad/naar/scripts/env-info.py /pad/naar/magento2-795`. Nooit een shellvariabele of een
`cd … &&`-keten naast `git` of een script: in een worktree-sessie weigert Claude Code zulke regels.

**`env_name` ontbreekt in de state** (oud dossier, of nog niet bepaald)? `tt.py claim` vult hem bij de eerste claim.

## 1. Modus kiezen (nieuw dossier, direct na het aanmaken van de state)

Vraag met AskUserQuestion (korte vraag, geen inhoud ervoor): "Wil je ticket #<id> in een eigen worktree draaien?"
- **Worktree** — "eigen map naast de checkout; andere tickets van dit project kunnen tegelijk lopen"
- **Checkout** — "in deze checkout, zoals voorheen; één ticket tegelijk per checkout"

Zet `workspace_mode` (`worktree`/`checkout`) met history `workspace_mode_chosen` (`tt.py set`). Dit gebeurt vóór de check op een
bestaande remote branch (`SKILL.md` stap 2): in worktree-modus zet je bij "die branch voortzetten" alleen `git fetch`
en `branch` in de state — géén checkout in de hoofdcheckout; de worktree volgt bij de routekeuze (sectie 2 pakt een
bestaande branch vanzelf op). In beide modi draaien intake en planning in de hoofdcheckout.

## 2. Worktree aanmaken en binnengaan (routekeuze, stap 5 — in plaats van `git checkout -b`)

De sessie staat dan nog in de hoofdcheckout. Een vuile working tree is hier geen probleem: de hoofdcheckout blijft
onaangeroerd, de worktree begint schoon.

1. Schrijf eerst `branch` + history `branch_chosen` in state (`tt.py set`, zoals in checkout-modus).
2. `bash <SCRIPTS>/worktree-create.sh <hoofdcheckout> <suffix> <branch> origin/<base_branch>`. Bestaat de branch al
   (lokaal of op origin) dan pakt het script die; anders maakt het hem vanaf `origin/<base_branch>`. De laatste regel is
   `WORKTREE=<pad>`; zet dat als `workspace_path` (`tt.py set <WORK_DIR> workspace_path='"<pad>"' event:worktree_created=<pad>`);
   `env_name` vult `tt.py claim` later zelf. Faalt het script: meld de foutregel letterlijk en stop.
3. Ga de worktree in met de tool **EnterWorktree** met `path: <workspace_path>` (dit is een worktree; de tool is
   precies hiervoor). History `worktree_entered`.
4. Status → `building`, en meld: "Ticket #<id> draait nu in `<workspace_path>`. Deze terminal is vanaf nu van dit
   ticket; voor een ander ticket van dit project open je een nieuwe terminal in `<hoofdcheckout>`."

Vanaf hier werken jij én alle agents in de worktree. Claude Code blokkeert in deze sessie Bash en Edit in de
hoofdcheckout (scripts met een pad als argument draaien wel). Wat in de hoofdcheckout moet gebeuren — de URL
terugzetten, de worktree opruimen — loopt via de scripts of na `ExitWorktree` (sectie 9).

## 3. Map-guard (worktree-modus; vervangt de branch-guard)

`tt.py guard <WORK_DIR>` (met `--workcheck` bij de eerste fase-overgang na hervatten; in sim-modus zonder glab). Het
script doet wat hier vroeger stap voor stap stond:
- staat de sessie in `workspace_path` op de goede branch → `OK`; op een andere branch → `FOUT` (nooit zelf wisselen);
- staat de sessie in de **hoofdcheckout** (hervatten in een nieuwe terminal — de gebruiker start altijd daar) → het
  draait `worktree-create.sh` (bestaat de worktree al, dan richt het hem alleen opnieuw in waar iets ontbreekt; bestaat
  hij niet meer, dan maakt het hem opnieuw vanaf de branch) en geeft `ENTER: <pad>` → **EnterWorktree** met dat pad.
  Faalt het omdat de branch in de hoofdcheckout uitgecheckt staat: dat is een overstap (sectie 8), niet zelf wisselen;
- staat de sessie in **een andere worktree** (van een ander ticket) → `FOUT`: "Deze terminal hoort bij `<map>`. Open een
  nieuwe terminal in `<hoofdcheckout>` en start daar `/<plugin_name>:work <ticket>`."

## 4. De URL claimen (beide modi — vóór elke tester, elke suite en checkpoint 2)

Eén URL per omgeving, en meerdere terminals willen hem. **De URL wisselt nooit weg van een ander ticket, of weg van een
map die iemand bewust neerzette, zonder expliciet ja van de gebruiker.** De lock (`env-lock.py`) is de intentie, de
serveer-check (`env-info.py`) de waarheid; `tt.py claim <WORK_DIR>` doet altijd allebei.

**Zonder vraag** claimt het script (en wisselt het alleen als `served_root` niet de ticketmap is, met history
`url_switched`) als: de URL al naar de ticketmap wijst en de houder leeg of dit ticket is; of de houder dit ticket zelf is
(ook als zijn map veranderde, bv. na een overstap naar een worktree); of magebox gestopt is en er geen houder is (de URL is
van niemand). Daarna controleert het dat de shop antwoordt; een 5xx of time-out (bv. PHP-FPM gestopt na een herstart van
de machine) herstelt het zelf met `url-switch.sh` — dat draait `magebox start`, dat PHP-FPM en nginx (her)start. Helpt
dat niet, dan `FOUT` met de HTTP-code: meld die, niet blijven wachten.

**Anders `VRAAG` (exit 3)** — stel hem altijd met de tool AskUserQuestion (een keuzevraag met knoppen), nooit als vraag in
je tekst; schrijf er geen uitleg boven. Neem de vraagtekst en de twee opties (*Overnemen* / *Wachten*) over zoals het
script ze geeft: het noemt zelf of de terminal van de houder dicht is, of er een test van een ander ticket loopt (die
wordt dan ongeldig), of de houder al voorbij het testen is en of de lock oud is. Deze vraag is een bewuste keuze van de
gebruiker: ook als hij elke run terugkomt, is hij geen leerpunt.
- **Wachten** → `tt.py set <WORK_DIR> event:url_wait=<wie hem had>`, meld "Zeg *verder* als de URL vrij is", beëindig
  je beurt. Status blijft. Zegt de gebruiker daarna *verder*, dan claim je opnieuw. *Verder* is **geen ja op
  overnemen**: geeft `claim` opnieuw een `VRAAG` (bv. omdat de URL nog naar een andere map wijst, ook zonder houder),
  stel die vraag dan opnieuw met AskUserQuestion. Alleen *Overnemen* is een ja.
- **Overnemen** → `tt.py claim <WORK_DIR> --force`.

Na de eerste echte wissel in een sessie meld je de bijwerking die het script noemt in één regel ("Redis-cache van alle
projecten geleegd, eerste paginabezoek is traag"). Daarna niet meer herhalen. (Logins blijven staan: PHP-sessies in
bestanden staan centraal, niet per map. Alleen bij een project met sessies in Redis log je uit door de flush.)

Een `FOUT` van `url-switch.sh` meld je letterlijk. Ontbrekende `env.php` of `pub/index.php` → de worktree is niet
(volledig) ingericht: draai `tt.py guard` vanuit de hoofdcheckout (of `worktree-create.sh`) opnieuw. Nooit `magebox start`
met de hand in een map zonder `env.php` (magebox maakt dan een nieuwe crypt key).

**Meten op de base branch** (meet-modus vóór checkpoint 1): `tt.py claim <WORK_DIR> --base` — de ticketmap is dan de
hoofdcheckout en de verwachte branch de base branch. Staat de hoofdcheckout op een andere branch, dan stopt het script
(exit 4): meld dat (de meting zegt dan niets over base) en vraag hoe verder; wissel niet zelf.

## 5. Tijdens en na de test

- Direct vóór de spawn (of de suite): `tt.py test-start <WORK_DIR>`. Geef de tester naast zijn gewone inputs mee: de
  ticketmap, `env_name` en het pad `<SCRIPTS>` ("doe de serveer-check bij begin en eind, zie je instructies").
- Bij de completion-notificatie, vóór je het verdict verwerkt: `tt.py test-end <WORK_DIR>`. Zegt het `ONGELDIG`, of
  eindigt de tester met `VERDICT: FAILED URL …` (begin- of eindcheck), dan is de URL tijdens de test van de ticketmap
  afgeweest: **het resultaat telt niet** — geen `test_rounds`-ophoging, geen fixronde. Het script heeft de history-regel
  `test_invalidated` geschreven en de lock vrijgegeven; meld het in **maximaal drie regels**, bijvoorbeeld: "Test #105 telt
  niet: de URL wees naar magento2-104. Lock vrijgegeven." Stel daarna met AskUserQuestion de keuze: *opnieuw testen*
  (claim opnieuw) / *wachten* / *stoppen*.
- Eindigt de tester met `VERDICT: FAILED omgeving …` (de shop gaf 5xx of time-outs): ook geen geldige ronde en geen
  `test_rounds`-ophoging. `tt.py claim` herstelt de shop; meld dat in één regel en start de ronde opnieuw.
- **Geen onderzoek naar wie de URL omzette.** Agents kunnen de URL buiten de lock om niet omzetten (de mod weigert
  `magebox start` en `stop` in ticket-terminals), dus een wissel buiten de lock om komt van de gebruiker zelf: een
  gewone shell, `/tt` of magebox. Stel dat vast en ga door; geen vhost-tijden, dossiers van andere tickets of
  hypotheses over de oorzaak. Uitleg alleen als de gebruiker erom vraagt.
- De testmarkering gaat er na een tester vanzelf af (`test-end`, en de SubagentStop-hook als vangnet). Bij een TaskStop op
  een tester: `tt.py release <WORK_DIR>`.

## 6. Loslaten — de URL is van een ticket zolang het test of jij test

`tt.py release <WORK_DIR>` — de URL zelf blijft staan waar hij staat; een volgend ticket kan hem claimen. Wanneer: zie
"De URL loslaten" in `SKILL.md` (na een meetronde, na elke testronde of suite die niet direct naar checkpoint 2 gaat, na
elk antwoord bij checkpoint 2, bij elke stop). Bij `closed_no_change` en archiveren met `--db`.

## 7. Database en globale staat

De database is gedeeld. Dit geldt in worktree-modus, en in checkout-modus zodra er worktrees actief zijn (anders is
er niemand om rekening mee te houden en blijft alles zoals in v0.4.0).

1. **DB-rakend ticket** (`DB-rakend: ja` bovenaan `plan.md`: `db_schema.xml`, `Setup/Patch/`, modules aan/uit). Er
   bouwt er maar één tegelijk per omgeving. Vóór de eerste bouwronde: `tt.py db-claim <WORK_DIR>`.
   - `VRAAG` (exit 3) → een ander ticket heeft de DB-claim: meld welk, en vraag *wachten* / *toch doorgaan* (dan
     `--force`, met de waarschuwing dat beide tickets dan tegelijk de gedeelde database wijzigen).
   - Er komt **geen snapshot** en er wordt nooit een database teruggezet (besluit van de gebruiker): een teruggezette
     database past niet meer bij de code van andere tickets die intussen `setup:upgrade` draaiden of patches
     registreerden. Wat een ticket in de database zet, blijft staan; noem dat in de MR-comment.
2. **Globale commando's** (`setup:upgrade`, `config:set`, `module:enable|disable`, `indexer:*`, `cache:enable|disable`)
   raken ook de test van een ander ticket. De builder checkt vóór zo'n commando de lock; loopt er een test van een ánder
   ticket, dan stelt hij het uit en zet hij het onder "Uitgesteld" in zijn verslag. Dan: check de lock
   (`python3 -I <SCRIPTS>/env-lock.py status <env_name>`) aan het begin van elke volgende beurt en bij hervatten; zodra
   `test` leeg is, spawn je de builder met alleen de uitgestelde commando's. Tot dan blijft de status `building` en meld
   je waarop gewacht wordt.

**Bij de oplevering van een DB-rakend ticket** (na de MR, vóór het opruimen): `tt.py release <WORK_DIR> --db`, zodat het
volgende DB-rakende ticket kan bouwen.

## 8. Overstappen tussen modi (op elk moment, tussen agents in)

De gebruiker kan het vragen ("zet #795 in een worktree", "terug naar de checkout"). Nooit tijdens een lopende agent:
rond eerst af of breek af (met de voortgangsregel uit Overige regels).

**Checkout → worktree**
- Nog geen branch (`branch` is null): alleen `workspace_mode` = `worktree`; de worktree komt bij de routekeuze.
- Wel een branch:
  1. De branch mag maar in één map uitgecheckt zijn. Staat hij in de hoofdcheckout uitgecheckt: `git status --porcelain`
     moet leeg zijn (anders de gewone vraag: committen / stash / afbreken), dan `git checkout <base_branch>`.
  2. Wees eerlijk over de URL: wees die naar de hoofdcheckout met deze branch, dan serveert hij nu de base branch.
     Laat de lock los (`tt.py release`); de volgende claim zet hem naar de worktree zonder vraag (houder is dit ticket).
  3. `bash <SCRIPTS>/worktree-create.sh <hoofdcheckout> <suffix> <branch> origin/<base_branch>` → `workspace_path`,
     dan EnterWorktree.
  4. `workspace_mode` = `worktree`, history `workspace_switched` ("checkout → worktree").

**Worktree → checkout**
1. In de worktree: `git status --porcelain` leeg (anders committen laten doen of afbreken).
2. `ExitWorktree` met `action: "keep"`, en controleer daarna met `pwd` dat de sessie in de hoofdcheckout staat. Zo
   niet (de sessie is niet via EnterWorktree binnengekomen), ruim dan niets op: "Open een nieuwe terminal in
   `<hoofdcheckout>` en vraag daar om de overstap."
3. Wees de URL naar de worktree: zet hem terug (`bash <SCRIPTS>/url-switch.sh <hoofdcheckout>` — houder is dit ticket,
   dus zonder vraag; meld de bijwerkingen) en `tt.py release`.
4. `bash <SCRIPTS>/worktree-remove.sh <workspace_path>`.
5. De gewone branch-guard in de hoofdcheckout (vuile tree → vraag; dan `git checkout <branch>`).
6. `workspace_mode` = `checkout`, `workspace_path` = null, history `workspace_switched` ("worktree → checkout").

**Dossiers van vóór v0.5.0** (`workspace_mode` ontbreekt): zet `checkout` en vul `env_name`. Hervat je zo'n dossier met
een status vanaf `plan_approved` en vóór `delivered`, bied dan één keer aan (AskUserQuestion): "Dit ticket loopt in de
checkout. Overstappen naar een eigen worktree, zodat andere tickets van dit project parallel kunnen?" (*overstappen* /
*in de checkout laten*). Noteer de keuze (`workspace_mode_offered`) en vraag het daarna niet opnieuw.

## 9. Opruimen na de oplevering (worktree-modus)

Na `delivered` (de MR staat, of in sim-modus de dry-run), en opnieuw na een tweak die terugkeert naar `delivered`:
1. `ExitWorktree` met `action: "keep"`, dan `pwd`. Staat de sessie niet in de hoofdcheckout (ExitWorktree deed niets,
   bv. omdat deze terminal de worktree niet via EnterWorktree binnenkwam): ruim **niets** op en meld "Open een nieuwe
   terminal in `<hoofdcheckout>` en typ `/<plugin_name>:work <id>` — dan ruim ik de worktree daar op." (Bij hervatten
   van een `delivered`-dossier waarvan `workspace_path` nog bestaat, doe je deze sectie.)
2. `python3 -I <SCRIPTS>/env-info.py <workspace_path> --quick`: wijst de URL naar de worktree, zet hem terug met
   `bash <SCRIPTS>/url-switch.sh <hoofdcheckout>` (dit hoort bij de oplevering die de gebruiker al bevestigde; meld het
   wel). Dan `tt.py release <WORK_DIR>`.
3. `bash <SCRIPTS>/worktree-remove.sh <workspace_path>`. History `worktree_removed` (`tt.py set`). Laat `workspace_path` in de state
   staan: bij een tweak maakt de map-guard hem opnieuw aan.
4. Meld: "De worktree is opgeruimd; de branch en de MR blijven bestaan. Deze terminal staat weer in `<hoofdcheckout>`."

**Archiveren/opnieuw beginnen** met een worktree: ruim hem eerst op volgens deze sectie (de nieuwe run krijgt een
`-2`-branch en zou anders botsen op de bestaande map).

## 10. Wat de gebruiker ziet

- **Tabtitel** `<klant>/<map> [#<id> <titel>]`: gezet door de plugin-hook bij elk bericht, op basis van het
  `/…:work`-commando in deze terminal en de cwd.
- **Regel onder de prompt**: welke map de URL nu serveert, van welk ticket (lock), of er een test loopt en wie de
  DB-claim heeft. Een ⚠ betekent dat lock en werkelijkheid elkaar tegenspreken — dan klopt de lock niet; de vhost wint.
- **`/tt`** (direct commando van de mod, 0 tokens): overzicht en zelf wisselen (`/tt 795`, `/tt base`), met dezelfde lock.
- **Desktopmelding** als deze terminal op de gebruiker wacht (checkpoint of vraag).
