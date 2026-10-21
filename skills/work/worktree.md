# Worktree-modus en de gedeelde URL — naslag bij SKILL.md

Dit bestand hoort bij de orchestrator (`SKILL.md`). Lees de sectie die `SKILL.md` noemt op het moment dat
je hem nodig hebt. Begrippen:

- **SCRIPTS** — `scripts=` uit `tt-env.sh` (absoluut pad). **TT_HOME** — `tt_home=` uit `tt-env.sh`.
- **ticket-key** — `<bron-project-key>#<id>`, bv. `carnavalskleding-magento2#795`. Zo heet het ticket in de lock.
- **suffix** — maakt mapnamen uniek per ticket: `<id>`, of `<laatste deel van het bron-projectpad>-<id>`
  als het ticket in een ander GitLab-project leeft dan de repo (sudac-ticket 334 in `momabeauty/magento2` → `sudac-334`).
  Zo botsen sudac#334 en magento2#334 nooit.
- **hoofdcheckout** — de git-checkout waarin de gebruiker de terminal opende (`repo_path`).
- **ticketmap** — de map waarin dit ticket draait: `workspace_path` in worktree-modus, `repo_path` in checkout-modus.
- **omgeving** — de magebox-omgeving van het project (`env_name`). Alle worktrees van een project delen die: één
  URL, één database, één Redis, één OpenSearch, en `pub/media` (symlink naar de hoofdcheckout). Al het andere
  is per map: `vendor/` en de andere genegeerde bestanden zijn kopieën, `generated/`, `var/` (o.a. cache) en
  `pub/static` beginnen leeg. Een worktree kost daardoor ±1 GB, tijdelijk (opgeruimd na de oplevering).
- **worktrees actief** — `git worktree list` in de hoofdcheckout toont meer dan één regel.

**Scripts altijd met letterlijke paden aanroepen, één per Bash-call.** Vul `SCRIPTS`, mappen en namen zelf in vóór je
het commando schrijft: `python3 -I /home/…/scripts/env-info.py /home/…/magento2-795`. Nooit een shellvariabele of een
`cd … &&`-keten naast `git` of een script: in een worktree-sessie weigert Claude Code zulke regels.

**`env_name` ontbreekt in de state** (oud dossier, of nog niet bepaald)? Vul hem bij de eerste gelegenheid met
`python3 -I <SCRIPTS>/env-info.py <ticketmap> --quick`.

## 1. Modus kiezen (nieuw dossier, direct na het aanmaken van de state)

Vraag met AskUserQuestion (korte vraag, geen inhoud ervoor): "Wil je ticket #<id> in een eigen worktree draaien?"
- **Worktree** — "eigen map naast de checkout; andere tickets van dit project kunnen tegelijk lopen"
- **Checkout** — "in deze checkout, zoals voorheen; één ticket tegelijk per checkout"

Zet `workspace_mode` (`worktree`/`checkout`), history `workspace_mode_chosen`. Dit gebeurt vóór de check op een
bestaande remote branch (`SKILL.md` stap 2): in worktree-modus zet je bij "die branch voortzetten" alleen `git fetch`
en `branch` in de state — géén checkout in de hoofdcheckout; de worktree volgt bij de routekeuze (sectie 2 pakt een
bestaande branch vanzelf op). In beide modi draaien intake en planning in de hoofdcheckout.

## 2. Worktree aanmaken en binnengaan (routekeuze, stap 5 — in plaats van `git checkout -b`)

De sessie staat dan nog in de hoofdcheckout. Een vuile working tree is hier geen probleem: de hoofdcheckout blijft
onaangeroerd, de worktree begint schoon.

1. Schrijf eerst `branch` + history `branch_chosen` in state (zoals in checkout-modus).
2. `bash <SCRIPTS>/worktree-create.sh <hoofdcheckout> <suffix> <branch> origin/<base_branch>`. Bestaat de branch al
   (lokaal of op origin) dan pakt het script die; anders maakt het hem vanaf `origin/<base_branch>`. De laatste regel is
   `WORKTREE=<pad>`; zet dat als `workspace_path`, en `env_name` uit `python3 -I <SCRIPTS>/env-info.py <pad> --quick`.
   History `worktree_created`. Faalt het script: meld de foutregel letterlijk en stop.
3. Ga de worktree in met de tool **EnterWorktree** met `path: <workspace_path>` (dit is een worktree; de tool is
   precies hiervoor). History `worktree_entered`.
4. Status → `building`, en meld: "Ticket #<id> draait nu in `<workspace_path>`. Deze terminal is vanaf nu van dit
   ticket; voor een ander ticket van dit project open je een nieuwe terminal in `<hoofdcheckout>`."

Vanaf hier werken jij én alle agents in de worktree. Claude Code blokkeert in deze sessie Bash en Edit in de
hoofdcheckout (scripts met een pad als argument draaien wel). Wat in de hoofdcheckout moet gebeuren — de URL
terugzetten, de worktree opruimen — loopt via de scripts of na `ExitWorktree` (sectie 9).

## 3. Map-guard (worktree-modus; vervangt de branch-guard)

Vóór elke builder-, tester- of reviewer-spawn en vóór de oplevering. Bij de eerste fase-overgang na hervatten doe je
eerst de werkcheck (zoals de branch-guard, stap 0; in sim-modus zonder glab).

1. `pwd`. Is dat `workspace_path` → `git branch --show-current` moet `branch` zijn (anders stop en meld; nooit zelf
   wisselen) → klaar.
2. Staat de sessie in de **hoofdcheckout** (hervatten in een nieuwe terminal — de gebruiker start altijd daar):
   `bash <SCRIPTS>/worktree-create.sh <hoofdcheckout> <suffix> <branch> origin/<base_branch>`. Bestaat de worktree al,
   dan richt het script hem alleen opnieuw in waar iets ontbreekt (een half ingerichte worktree wordt zo hersteld);
   bestaat hij niet meer (opgeruimd na de oplevering, met de hand weggehaald, crash vóór het aanmaken), dan maakt het
   hem opnieuw vanaf de branch. Faalt het omdat de branch in de hoofdcheckout uitgecheckt staat: dat is een overstap
   (sectie 8), niet zelf wisselen. Daarna **EnterWorktree** met `path: <workspace_path>`.
3. Staat de sessie in **een andere worktree** (van een ander ticket): stop. "Deze terminal hoort bij `<map>`. Open een
   nieuwe terminal in `<hoofdcheckout>` en start daar `/<plugin_name>:work <ticket>`."

## 4. De URL claimen (beide modi — vóór elke tester en vóór checkpoint 2)

Eén URL per omgeving, en meerdere terminals willen hem. **De URL wisselt nooit weg van een ander ticket, of weg van een
map die iemand bewust neerzette, zonder expliciet ja van de gebruiker.** De lock (`env-lock.py`) is de intentie, de
serveer-check (`env-info.py`) de waarheid; je doet altijd allebei.

1. `python3 -I <SCRIPTS>/env-info.py <ticketmap>` → `served_root`, `served_branch`, `consistent`, `serves_folder`, `test_url`.
2. `python3 -I <SCRIPTS>/env-lock.py status <env_name>` → `holder`, `test`.
3. Beslis:
   - **Geen vraag nodig** — claim met `python3 -I <SCRIPTS>/env-lock.py acquire <env_name> <ticket-key> <ticketmap> <branch>`
     en, als `served_root` niet de ticketmap is, `bash <SCRIPTS>/url-switch.sh <ticketmap>` (history `url_switched`), als:
     - `serves_folder` true is en de houder leeg of dit ticket is (er wisselt niets), of
     - de houder dit ticket zelf is (ook als zijn map veranderde, bv. na een overstap naar een worktree), of
     - `served_root` null is en er geen houder is (magebox gestopt: de URL is van niemand).
   - **Anders vragen** — altijd met de tool AskUserQuestion (een keuzevraag met knoppen), nooit als vraag in je
     tekst; schrijf er geen uitleg boven. Kort: "De URL `<test_url>` wijst nu naar `<basename served_root>`
     (`<served_branch>`; volgens de lock van `<holder.ticket of "niemand">`, sinds `<tijd>`). Overnemen voor #<id>?"
     Opties: **Overnemen** ("ik zet de URL naar deze ticketmap") / **Wachten** ("ik laat de URL staan").
     Is `holder.terminal_open` false, zeg dan "de terminal van #<id> is dicht" (hard afgesloten of weg): overnemen
     raakt dan niemand. Loopt er een test van een ander ticket — alleen als `test.active` true is; het veld komt uit het dossier van dat
     ticket, het briefje alleen kan achterlopen — zeg in de optie-beschrijving dat die test dan ongeldig wordt. Noem
     ook `holder.ticket_status`: staat de houder al voorbij het testen (`manual_ok`, `ready_for_delivery`, `delivered`,
     …), zeg dat ("#103 is al door de test heen"). Staat er `stale: true` bij de houder, noem dat ("lock is ouder dan
     8 uur — waarschijnlijk een afgesloten terminal"). Deze vraag is een bewuste keuze van de gebruiker: ook als hij
     elke run terugkomt, is hij geen leerpunt.
     - **Wachten** → history `url_wait`, meld "Zeg *verder* als de URL vrij is", beëindig je beurt. Status blijft.
     - **Overnemen** → `python3 -I <SCRIPTS>/env-lock.py acquire <env_name> <ticket-key> <ticketmap> <branch> --force`,
       dan — alleen als `served_root` niet de ticketmap is — `bash <SCRIPTS>/url-switch.sh <ticketmap>`.
       History `url_switched` (`<van> → <naar>`, en wie de lock had).
   Na de eerste echte wissel in een sessie meld je de bijwerkingen in één regel: "Redis-cache van alle projecten
   geleegd, eerste paginabezoek is traag". Daarna niet meer herhalen. (Logins blijven staan: PHP-sessies in bestanden
   staan centraal, niet per map. Alleen bij een project met sessies in Redis log je uit door de flush.)
4. **Antwoordt de shop?** Ook als er niets gewisseld is: `curl -sk -o /dev/null -w '%{http_code}' <test_url>`. Een 5xx
   of time-out (bv. PHP-FPM gestopt na een herstart van de machine) los je zelf op met
   `bash <SCRIPTS>/url-switch.sh <ticketmap>` — dat draait `magebox start`, dat PHP-FPM en nginx (her)start. Zonder vraag:
   het is de URL van dit ticket. Helpt dat niet, meld dan de foutregel en de HTTP-code; niet blijven wachten.
5. Faalt `url-switch.sh` (exit 1): meld de foutregel letterlijk. Ontbrekende `env.php` of `pub/index.php` → de
   worktree is niet (volledig) ingericht: draai `worktree-create.sh` opnieuw (sectie 3, stap 2). Nooit `magebox start`
   met de hand in een map zonder `env.php` (magebox maakt dan een nieuwe crypt key).

**Meten op de base branch** (meet-modus vóór checkpoint 1): de ticketmap is dan de hoofdcheckout en de verwachte
branch de base branch. Staat de hoofdcheckout op een andere branch, meld dat (de meting zegt dan niets over base) en
vraag hoe verder; wissel niet zelf.

## 5. Tijdens en na de test

- Direct vóór de spawn: `python3 -I <SCRIPTS>/env-lock.py test <env_name> <ticket-key> start`.
- Geef de tester naast zijn gewone inputs mee: de ticketmap, `env_name` en het pad `<SCRIPTS>` ("doe de serveer-check
  bij begin en eind, zie je instructies").
- Bij de completion-notificatie, vóór je het verdict verwerkt: `python3 -I <SCRIPTS>/env-info.py <ticketmap>`.
  Is `serves_folder` false, of eindigt de tester met `VERDICT: FAILED URL …` (begin- of eindcheck), dan is de URL
  tijdens de test van de ticketmap afgeweest: **het resultaat telt niet** — geen `test_rounds`-ophoging, geen
  fixronde. History `test_invalidated` (naar welke map hij wees), geef de lock vrij, en meld het in **maximaal drie
  regels**, bijvoorbeeld: "Test #105 telt niet: de URL wees om 16:41 naar magento2-104. Lock vrijgegeven." Stel daarna
  met AskUserQuestion de keuze: *opnieuw testen* (claim de URL volgens sectie 4) / *wachten* / *stoppen*.
- Eindigt de tester met `VERDICT: FAILED omgeving …` (de shop gaf 5xx of time-outs): ook geen geldige ronde en geen
  `test_rounds`-ophoging. Repareer de omgeving (sectie 4, stap 4), meld dat in één regel en start de ronde opnieuw.
- **Geen onderzoek naar wie de URL omzette.** Agents kunnen de URL buiten de lock om niet omzetten (de mod weigert
  `magebox start` en `stop` in ticket-terminals), dus een wissel buiten de lock om komt van de gebruiker zelf: een
  gewone shell, `/tt` of magebox. Stel dat vast en ga door; geen vhost-tijden, dossiers van andere tickets of
  hypotheses over de oorzaak. Uitleg alleen als de gebruiker erom vraagt.
- Daarna altijd: `python3 -I <SCRIPTS>/env-lock.py test <env_name> <ticket-key> stop`. Bij TaskStop op een tester ook.

## 6. Loslaten — de URL is van een ticket zolang het test of jij test

`python3 -I <SCRIPTS>/env-lock.py release <env_name> <ticket-key>` — de URL zelf blijft staan waar hij staat; een
volgend ticket kan hem claimen. Doe dit:
- na het verwerken van een meetronde (meet-modus);
- na elke testronde die **niet** direct naar checkpoint 2 gaat (een gefaalde ronde, een regressie-test in
  `review_fixing` of `tweaking`, een nazorg-ronde);
- bij checkpoint 2 na elk antwoord (*werkt*, *problemen*, *plan klopt niet*, *stoppen*) — vóór *werkt* verwerkt wordt,
  eerst `env-info.py <ticketmap>`: wees de URL intussen naar een andere map, vraag "De URL wees intussen naar `<map>` —
  heb je wel #<id> getest?" (*ja, getest* / *opnieuw testen*);
- bij **elke stop**: *stoppen* bij een checkpoint, een escalatie, `build_failed` waar de gebruiker stopt, *wachten* waarna
  hij iets anders gaat doen, `closed_no_change`, archiveren/opnieuw beginnen. Bij `closed_no_change` en archiveren ook
  `env-lock.py db <env_name> <ticket-key> release`.

Bij checkpoint 2 claim je de URL vóór je de checklist toont (sectie 4) en zet je bovenaan: "De URL `<test_url>` wijst
nu naar `<ticketmap>` (#<id>)."

## 7. Database en globale staat

De database is gedeeld. Dit geldt in worktree-modus, en in checkout-modus zodra er worktrees actief zijn (anders is
er niemand om rekening mee te houden en blijft alles zoals in v0.4.0).

1. **DB-rakend ticket** (`DB-rakend: ja` bovenaan `plan.md`: `db_schema.xml`, `Setup/Patch/`, modules aan/uit). Er
   bouwt er maar één tegelijk per omgeving. Vóór de eerste bouwronde:
   `python3 -I <SCRIPTS>/env-lock.py db <env_name> <ticket-key> claim`.
   - Exit 3 → een ander ticket heeft de DB-claim: meld welk, en vraag *wachten* / *toch doorgaan* (dan `--force`, met
     de waarschuwing dat beide tickets dan tegelijk de gedeelde database wijzigen).
   - Er komt **geen snapshot** en er wordt nooit een database teruggezet (besluit van de gebruiker): een teruggezette
     database past niet meer bij de code van andere tickets die intussen `setup:upgrade` draaiden of patches
     registreerden. Wat een ticket in de database zet, blijft staan; noem dat in de MR-comment.
2. **Globale commando's** (`setup:upgrade`, `config:set`, `module:enable|disable`, `indexer:*`, `cache:enable|disable`)
   raken ook de test van een ander ticket. De builder checkt vóór zo'n commando de lock; loopt er een test van een ánder
   ticket, dan stelt hij het uit en zet hij het onder "Uitgesteld" in zijn verslag. Dan: check de lock (`status`) aan het
   begin van elke volgende beurt en bij hervatten; zodra `test` leeg is, spawn je de builder met alleen de uitgestelde
   commando's. Tot dan blijft de status `building` en meld je waarop gewacht wordt.

**Bij de oplevering van een DB-rakend ticket** (na de MR, vóór het opruimen): `env-lock.py db <env_name> <ticket-key> release`,
zodat het volgende DB-rakende ticket kan bouwen.

## 8. Overstappen tussen modi (op elk moment, tussen agents in)

De gebruiker kan het vragen ("zet #795 in een worktree", "terug naar de checkout"). Nooit tijdens een lopende agent:
rond eerst af of breek af (met de voortgangsregel uit Overige regels).

**Checkout → worktree**
- Nog geen branch (`branch` is null): alleen `workspace_mode` = `worktree`; de worktree komt bij de routekeuze.
- Wel een branch:
  1. De branch mag maar in één map uitgecheckt zijn. Staat hij in de hoofdcheckout uitgecheckt: `git status --porcelain`
     moet leeg zijn (anders de gewone vraag: committen / stash / afbreken), dan `git checkout <base_branch>`.
  2. Wees eerlijk over de URL: wees die naar de hoofdcheckout met deze branch, dan serveert hij nu de base branch.
     Laat de lock los (`release`); de volgende claim zet hem naar de worktree zonder vraag (houder is dit ticket).
  3. `bash <SCRIPTS>/worktree-create.sh <hoofdcheckout> <suffix> <branch> origin/<base_branch>` → `workspace_path`,
     dan EnterWorktree.
  4. `workspace_mode` = `worktree`, history `workspace_switched` ("checkout → worktree").

**Worktree → checkout**
1. In de worktree: `git status --porcelain` leeg (anders committen laten doen of afbreken).
2. `ExitWorktree` met `action: "keep"`, en controleer daarna met `pwd` dat de sessie in de hoofdcheckout staat. Zo
   niet (de sessie is niet via EnterWorktree binnengekomen), ruim dan niets op: "Open een nieuwe terminal in
   `<hoofdcheckout>` en vraag daar om de overstap."
3. Wees de URL naar de worktree: zet hem terug (`bash <SCRIPTS>/url-switch.sh <hoofdcheckout>` — houder is dit ticket,
   dus zonder vraag; meld de bijwerkingen) en `release`.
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
   wel). Dan `env-lock.py release`.
3. `bash <SCRIPTS>/worktree-remove.sh <workspace_path>`. History `worktree_removed`. Laat `workspace_path` in de state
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
