# ticket-team

Claude Code plugin die GitLab-tickets oppakt met een team van agents die elk alleen hun eigen context kennen: **intake → plan (jij keurt goed) → bouwen → testen (jij klikt zelf na) → review → draft-MR**.

- De pipeline **leest alleen** van GitLab — er wordt nooit een comment of label op het ticket geplaatst. De enige schrijfactie is de draft-MR aan het eind, na jouw bevestiging.
- Alle voortgang staat **buiten de projectrepo**, in `~/.claude/ticket-work/<ticket-project-key>/<ticket-id>/` (gesleuteld aan het GitLab-project waar het ticket leeft) — hervatten kan dagen later in een verse sessie.
- Bij een onduidelijk ticket stopt de pipeline met gerichte vragen; moet de klant antwoorden, dan pauzeert hij (`waiting_for_context`) tot jij hem opnieuw start.
- De intake herkent vier tickettypes: **bug**, **feature**, **change** en **research**. Research-tickets volgen een eigen pad: onderzoeksplan (jij keurt goed) → onderzoeksrapport + advies voor een vervolgticket — géén branch of MR.
- **Het plan is een kort contract, het bewijs staat ernaast.** De planner schrijft `plan.md` (aanpak, keuzes in gewone taal met advies, te wijzigen bestanden, risico's; ordegrootte 80 regels) en `analysis.md` (code-traces, claimtoetsing van beweringen in het ticket, varianten, handover-materiaal). Bij checkpoint 1 zie je het contract integraal en vraag je de analyse op als je die wilt. Bij een revisie zie je alleen wat er veranderde.
- **Nooit een niet-lokale omgeving aanraken, ook niet via de browser.** Een lokale shop serveert absolute productie-URL's in zoekresultaten en content; de tester controleert daarom na elke navigatie de host en breekt af zodra die niet lokaal is. Veiligheidsmaatregelen op een omgeving (2FA, IP-restricties, HTTP-auth) worden nooit omzeild om te kunnen testen; dat komt als vraag bij jou.
- **Gemeten, vervangend gemeten of beweerd.** Elke melding, ook tussentijds, zegt of iets in de echte omgeving is waargenomen, via een vervangende route (CLI-bootstrap, script, simulatie) of alleen gesteld. Vertalingen worden per storeview in de browser gecontroleerd: Engels op een Nederlandse store is een gefaalde test.
- **De scope is het ticket, en alleen jij verruimt hem.** Werk buiten de acceptatiecriteria (een tweede bug, een verbetering die "makkelijk meekan", een eis die pas tijdens de bouw meetbaar wordt) wordt nooit stilzwijgend meegenomen en nooit stilzwijgend weggelaten: agents melden het onder "Buiten scope gesignaleerd", de orchestrator legt het voor, en jij kiest *meenemen*, *apart ticket* of *laten liggen*. Bij herhaalde uitbreiding krijg je een tussenstand vóór er verder gebouwd wordt.
- **Elke afgeronde run eindigt met een procesretrospective**: geen samenvatting van het ticket, maar wat er structureel beter kan aan de plugin zelf — en alleen wat losstaat van dit ticket en dit project.
- **Eerst meten als het al zou kunnen bestaan.** Concludeert de planner dat het gevraagde gedrag al (deels) bestaat, of vraagt het ticket om eerst te controleren, dan meet een tester dat lokaal vóór je het plan te zien krijgt. Blijkt er niets te bouwen, dan sluit je het ticket af zonder bouw (`closed_no_change`) met een concepttekst voor het ticket die je zelf plaatst.
- **Elk plan eindigt met een TL;DR en "Nog van jou nodig"**, en elke beslisvraag begint met wat er voor wie verandert en of het nodig is voor het ticket. De planner toetst het plan per acceptatiecriterium op de letterlijke tekst; elke afwijking wordt een beslispunt.
- **Live of nog niet live** staat per project in `test-instructions.md` (één keer gevraagd). Bij een project dat nog niet live is, krijg je geen productie-checks voorgelegd.
- **Bugs krijgen een diagnose vóór het plan.** De planner maakt expliciet onderscheid tussen een *bevestigde* root cause (met bewijs) en een *hypothese*. Kan hij de oorzaak niet hard maken vanuit code en dossier, dan pauzeert de pipeline (`awaiting_evidence`) met een read-only bewijs-checklist die jij zelf op de server draait en terugplakt — er wordt nooit gebouwd op een onbevestigde aanname, tenzij jij daar expliciet voor kiest.

## Installatie (globaal, eenmalig)

```
/plugin marketplace add Ndottens/ticket-team
/plugin install ticket-team@ticket-team
```

Daarna is de plugin in élke repo beschikbaar. Werk je aan de plugin zelf, voeg dan je lokale checkout toe als marketplace (`/plugin marketplace add /pad/naar/ticket-team`) of start met `claude --plugin-dir /pad/naar/ticket-team` en itereer met `/reload-plugins`.

Vereisten: `glab` CLI geauthenticeerd op je GitLab-host (`glab auth login --hostname <jouw-gitlab-host>`), draaien vanuit de projectrepo, lokale omgeving via magebox.

## Configuratie (automatisch, eenmalig)

Je hoeft niets in te stellen. Bij het eerste gebruik maakt de plugin `~/.claude/ticket-work/config.json` aan:

```json
{
  "user_name": "<je voornaam, uit git config user.name>"
}
```

- `user_name` — hoe de pipeline je aanspreekt. Leeg laten mag; dan wordt het gewoon "je".

Het bestand staat buiten deze repo (naast je dossiers), dus het komt nooit in git terecht en blijft bestaan als de plugin wordt bijgewerkt. Aanpassen kan altijd met de hand; de plugin overschrijft het niet. Een andere basismap kies je met de omgevingsvariabele `TICKET_TEAM_HOME`.

## Eerst invullen: jouw criteria

Twee bestanden bevatten placeholders die je zelf moet invullen (de agents waarschuwen zolang de PLACEHOLDER-marker erin staat):

- `criteria/intake-criteria.md` — wanneer is een ticket duidelijk genoeg om op te pakken?
- `criteria/code-standards.md` — je eigen teamconventies en no-go's voor de reviewer (aanvullend op de Magento2 phpcs-ruleset).

Daarnaast is er `criteria/writing-style.md` (al ingevuld, aanpasbaar): de schrijfstijlgids die AI-patronen weert uit alle tekst richting GitLab of de klant — MR-beschrijvingen, MR-comments, concept-klantvragen en concept-vervolgtickets. Gebaseerd op de MIT-gelicenseerde "Humanizer", vertaald naar onze context; volledig in de plugin opgenomen, geen externe afhankelijkheid.

Heb je de marketplace als lokale map toegevoegd (type *directory*), dan laadt Claude Code de plugin uit de **live bestanden**: een commit is in de eerstvolgende sessie actief (of direct na `/reload-plugins`). Bij installatie vanaf GitHub haal je updates op met `/plugin marketplace update ticket-team`.

## Versiebeheer

De plugin heeft een versienummer in `.claude-plugin/plugin.json`. Dat nummer is de enige manier om achteraf te zien met welke versie van het proces een run gedraaid heeft, dus:

- **Elke commit verhoogt het versienummer**, in dezelfde commit. Een verwerkte retrospective of andere proceswijziging verhoogt het middelste cijfer (`0.2.0` → `0.3.0`); een tekstcorrectie of kleine fix het laatste (`0.2.0` → `0.2.1`). Zet een git-tag `v<versie>` op de commit.
- **De orchestrator leest de versie bij elke start en hervatting** en meldt hem in de chat ("Ticket #<id> wordt opgepakt (plugin v0.2.0)"). Hij schrijft hem in `state.json` (`plugin_version`, plus `plugin_versions` voor alle versies die het dossier heeft gezien) en logt een `plugin_updated`-regel als een dossier na een update wordt hervat.
- **Retrospectives en het logboek dragen de versie**: de kop van elke `process-retrospective.md` en elk blok in `process-learnings.md` vermeldt op welke versie het leerpunt speelde. Zo zie je bij het verwerken direct of feedback over de huidige versie gaat of over een oudere die inmiddels is aangepast.
- `/ticket-team:status` opent met de draaiende versie en waarschuwt bij dossiers die op een oudere versie zijn gestart.

## Gebruik

```
/ticket-team:work https://gitlab.example.com/klant/magento2/-/issues/795   # altijd de volledige URL
/ticket-team:work 795            # kaal nummer = hervatten (mag alleen als het één bestaand dossier raakt)
/ticket-team:status              # waar was ik gebleven, over alle projecten
/tt [795|base]                    # direct (0 tokens): wie heeft de lokale URL, welke tickets lopen; en wisselen
```

Geef bij een **nieuw** ticket altijd de volledige issue-URL — dan staat ondubbelzinnig vast in welk GitLab-project het leeft (ticketnummers bestaan in élk project). Een kaal nummer werkt alleen om te hervatten en alleen als het exact één bestaand dossier raakt.

**Store met een eigen GitLab-project.** Sommige codebases bedienen meerdere webshops die elk hun eigen GitLab-project voor tickets hebben (bv. de `outlet`-store binnen `acme/magento2`). Sta je in zo'n repo en pak je een ticket uit dat aparte project op, dan vraagt de preflight één keer of dat ticket in dít project thuishoort. Zeg je ja, dan onthoudt hij dat in `~/.claude/ticket-work/repo-map.json` en vraagt het daarna nooit meer — je maakt dat bestand dus nooit zelf aan. Heeft de applicatie juist een eigen losse repo (bv. `globex/globex-statusapplicatie` naast `globex/magento2`), dan zeg je nee en wissel je naar die checkout. Het dossier hangt altijd aan het **ticket-project**, niet aan de repo, dus tickets met hetzelfde nummer uit verschillende projecten botsen nooit.

Checkpoints waar jij aan zet bent (steeds in twee beurten: eerst de volledige inhoud in de chat, dan pas de vraag — je antwoordt gewoon in vrije tekst):
1. **Bewijs-checklist** (alleen bugs zonder bevestigde root cause) — jij draait de read-only commando's en plakt de uitkomsten terug.
2. **Plan-goedkeuring** — akkoord, aanpassen (met feedback, onbeperkt) of stoppen. Bij bugs zie je expliciet of de root cause bevestigd is of een hypothese.
3. **Handmatige test** — de tester levert een checklist met precies de punten die niet automatisch te testen waren (je ziet ook de verhouding automatisch geverifieerd vs. handmatig). Blijkt hier het plán fout in plaats van de bouw, dan kun je direct terug naar de planner.
4. **Oplevering** — je ziet de MR-beschrijving én de niet-blokkerende ADVIES-punten van de reviewer: alsnog meenemen, of opleveren met die punten als aandachtspunten in de MR-comment (zo struikelt een collega er niet ná oplevering over).

Vangrails: de test-fix-loop stopt na 3 rondes en de review-fix-loop na 2 — daarna beslis jij. Na review-fixes draait altijd een regressie-herteest (jouw goedgekeurde gedrag mag niet meer stiekem veranderen). De oplevering is altijd een **draft-MR** met een `Closes`-regel in de beschrijving (cross-project — bv. `Closes acme/outlet#334` — als het ticket in een ander project dan de repo leeft) en een comment met testinstructies.

**Nog een kleine wijziging ná goedkeuring of oplevering?** Vraag het gewoon: de tweak-fase bouwt alleen dát, doet een snelle regressiecheck in plaats van de volle testronde, pusht naar de bestaande MR en vraagt jou of het een herreview verdient. Grote wijzigingen gaan alsnog door de volledige machinerie.

Testen gaat automatisch: de pipeline detecteert de test-URL uit `.magebox.yaml` (`scripts/env-info.py`), claimt de gedeelde URL (zie hieronder), leidt de admin-URL af via `bin/magento info:adminuri` en maakt lokaal een admin-testaccount aan als dat er nog niet is. De plugin levert een **eigen headless browser** mee (aparte Playwright-server — je ziet dus geen venster verschijnen) en de tester bouwt per project een spiekbrief, naslag en `testkit.json` op (inlogflow, testaccounts, valkuilen, happy flows) — één keer uitvogelen, elk volgend ticket profiteert. Zie "Testkit, suite en rooktest" hieronder. Bij meerdere onafhankelijke scenario's draaien er **parallelle testers** (browserwerk bij één tester, phpunit/CLI-scenario's parallel ernaast).

## Parallel werken met worktrees (vanaf v0.5.0)

Bij elk nieuw ticket vraagt de plugin: **worktree** of **checkout**. Kies je worktree, dan krijgt het ticket bij het begin van de bouw een eigen map naast de checkout (`~/workspace/<klant>/magento2-<id>`), en kun je andere tickets van hetzelfde project tegelijk laten lopen.

- **Eén terminal per ticket, altijd geopend in `magento2/`.** Typ `/ticket-team:work <ticket>`; de plugin verplaatst die terminal zelf naar de worktree. Hervatten gaat net zo.
- **De tabtitel** toont `<klant>/<map> [#<id> <titel>]`; **de regel onder de prompt** toont in elke terminal welke map de lokale URL nu serveert, van welk ticket, of er een test loopt en wie de DB-claim heeft.
- **Eén URL, gedeeld.** Alle worktrees van een project delen één magebox-omgeving (URL, database, Redis, OpenSearch). Een ticket claimt de URL vóór het testen en vóór jouw handmatige test; is hij van een ander ticket, dan **vraagt de plugin eerst** (*overnemen* / *wachten*). Hij controleert na elke test of de URL niet tussendoor gewisseld is (bv. door een `magebox start` in een andere terminal) — dan telt de test niet.
- **Zelf kijken en wisselen:** `/tt` (overzicht), `/tt 795`, `/tt base`. Een direct commando van de mod: het draait meteen, ook terwijl Claude bezig is, en kost geen tokens. Loopt er een test van een ander ticket, dan wisselt het pas met `--force`.
- **Harde regels in de mod** (alleen in ticket-terminals): `magebox stop`/`restart` en een kale `magebox start` worden geweigerd (wisselen gaat via `url-switch.sh`), en in de sim-modus elke `glab`-aanroep. Vanaf v0.6.0 ook: 2FA omzeilen (`security:tfa:google:set-secret`, de 2FA-module of -config uitzetten), en met de hand in de gedeelde database schrijven (`db:query` met iets anders dan SELECT/SHOW/DESCRIBE/EXPLAIN, `mysql -e` met een schrijvend statement, `magebox db drop/reset/import/create`). Lezen gaat via `n98-magerun2 db:query "SELECT …"`. Klaar een tester, dan haalt een hook zelf de testmarkering uit de lock.
- **Meldingen:** wacht een ticket-terminal op jou (plan, handmatige test, oplevering, een vraag), dan krijg je een desktopmelding — handig met meerdere terminals.
- **Wat gedeeld is en wat niet:** gedeeld zijn de database en `pub/media` (symlink: alle afbeeldingen en uploads op één plek). Per worktree apart: de code, een eigen kopie van `vendor/` en de andere genegeerde bestanden (composer, builds en debugwerk raken de checkout dus niet), en lege `generated/`, `var/` (o.a. de cache) en `pub/static`. Logins blijven bij een wissel staan (PHP-sessies staan centraal), behalve bij projecten met sessies in Redis. Grote losse bestanden in de projectroot (archieven, dumps > 100 MB) gaan niet mee. Een worktree kost ±1 GB en wordt na de draft-MR opgeruimd; de branch blijft.
- **Database:** een ticket met `db_schema.xml`, data-patches of module-toggles is *DB-rakend*: de plugin laat er maar één tegelijk bouwen. Er wordt geen snapshot gemaakt en nooit een database teruggezet: een teruggezette database past niet meer bij de code van andere tickets die intussen `setup:upgrade` draaiden.
- **Overstappen** kan op elk moment: "zet #795 in een worktree" of "terug naar de checkout". Tickets van vóór v0.5.0 krijgen bij hervatten één keer het aanbod.
- Nooit `magebox stop`/`restart` zolang er worktrees zijn: `stop` haalt de vhost van het hele project weg.

De mechaniek zit in scripts (`scripts/`): `worktree-create.sh` (met `worktree-setup.py`), `worktree-remove.sh`, `url-switch.sh`, `env-info.py` (de serveer-check) en `env-lock.py` (de lock, in `~/.claude/ticket-work/env-locks/`); de orchestrator roept ze aan via `tt.py`.

## Efficiënter zonder kwaliteitsverlies (vanaf v0.6.0)

Een meting over vier tickets liet zien dat de orchestrator bijna de helft van het verbruik nam, vooral doordat elke beurt zijn hele (groeiende) context opnieuw leest. v0.6.0 haalt daarom werk weg bij het model dat geen oordeel vraagt:

- **Administratie in scripts.** `scripts/tt.py` doet in één aanroep wat eerder drie tot vijf modelbeurten kostte: state bijwerken (`new`, `show`, `set`), na elke agent het verdict verwerken (`done`: statusovergang, rondetellers, testfeedback, controle op de outputbestanden, overdrachtsblok), vóór een agent het vorige rapport archiveren (`prep`), de branch- of map-guard (`guard`), en de gedeelde URL (`claim`, `test-start`, `test-end`, `release`, `db-claim`). De URL-vraag aan jou blijft precies zoals hij was — het script formuleert hem alleen.
- **Schrijf-fallback in een hook.** Mag een agent niet naar het dossier schrijven, dan schrijft de SubagentStop-hook zijn `BEGIN/END`-blok weg; de orchestrator hoeft hele plannen niet meer over te tikken.
- **De orchestrator onderzoekt niet zelf.** Vaste feiten → script; opzoeken → `scout` (levert bewijs, geen conclusie); oordelen → `advisor` (Opus, verse context). Goedkope modellen zoeken, alleen Opus concludeert.
- **Kleinere vaste basis.** `skills/work/SKILL.md` is een dispatcher (ijzeren regels, preflight, administratie); elke fase staat in `skills/work/phases/` en wordt pas gelezen als het dossier die status bereikt. `scripts/tt-session.sh` start een ticketsessie met je andere plugins uit (optioneel; controleer met `/context`).
- **Rapporten in twee lagen.** Elk agentrapport begint met een overdrachtsblok (~30 regels: uitslag, soort meting en bewijsverwijzing per punt, open punten); het bewijs staat eronder. Een rapport beschrijft de huidige ronde; vorige rondes staan als `<rapport>-ronde-N.md`.
- **Goedkopere retro.** `scripts/tt-retro.py` verzamelt de harde signalen; een soepele run krijgt een korte retro. Elk leerpunt zegt wat er kan vervallen of code kan worden (regelbudget). Verwerkte leerpunten verplaats je zelf met `python3 -I scripts/learnings-archive.py` naar `process-learnings-archive.md`.

### Testkit, suite en rooktest

Het doel van testen blijft: elk acceptatiecriterium aantoonbaar werkend, en niets gesloopt daarbuiten.

- **Testkit** (`testkit/`). De tester schrijft elk browsercriterium als scenario (JSON, formaat in `testkit/SCENARIO.md`) in `WORK_DIR/tests/`. `scripts/tt-scenario.py` bouwt daar een script van dat de headless browser in één aanroep afspeelt (`browser_run_code_unsafe` met `filename`); de afspeelcode komt nooit in de context van een model. Elk scenario draait in een verse browsercontext, en een navigatie naar een host die niet lokaal is wordt afgebroken vóór het verzoek vertrekt.
- **Per shop** staan naast het dossier: `test-instructions.md` (korte spiekbrief, met de live-status), `test-reference.md` (de naslag — het oude, lange bestand woordelijk, door `tt.py testprep` verplaatst) en `testkit.json` (URL's per storeview, lokale testaccounts, een afwijkende inlogflow, en de happy flows van díe shop). De eerste tester op een project richt ze in.
- **Rooktest.** De planner noemt in `plan.md` welke happy flows het ticket raakt (`catalogus`, `zoeken`, `pdp`, `winkelwagen`, `bestellen`, `account`, `admin`); jij keurt dat mee goed. Na de bouw legt `scripts/tt-flows.py` de diff naast een kaart en waarschuwt als het plan een geraakte flow mist.
- **Suite.** Scenario's plus geraakte flows vormen de suite van het ticket. Na elke volgende bouwronde (fixronde, review-fix, tweak) speelt de orchestrator de hele suite opnieuw af — exact dezelfde stappen — plus een check op nieuwe foutregels in `exception.log`/`system.log`. Alles groen en niets nieuws te testen → geen tester nodig. Rood, of nieuw gedrag → een tester, alleen daarvoor.
- **Korte testers.** Bij vier of meer browsercriteria verdeelt de orchestrator ze over testers van maximaal drie, na elkaar.

De browserserver (`.mcp.json`, vastgezet op `@playwright/mcp@0.0.84` omdat de testkit op de `filename`-parameter van `browser_run_code_unsafe` leunt; test een nieuwe versie eerst in de sim) draait daarvoor met `--sandbox` (Playwright start Chromium anders zonder sandbox; een pagina die de browser misbruikt, draait dan direct als jouw gebruiker — ook lokale shops laden scripts van derden), `--ignore-https-errors` (lokale certificaten), `--allow-unrestricted-file-access` (de scripts staan in het dossier, buiten de projectmap) en `--codegen none` (anders echoot de server elk afgespeeld script — de testkit plus de testaccounts — en bij elke klik gegenereerde code terug in de context).

## Tokenverbruik bijhouden

Na elke beurt telt een hook (`hooks/usage.py`, Stop) het verbruik van de terminal op voor het ticket dat erin draait en schrijft het naar `usage.json` in het dossier: per agent (type, model), per fase van de orchestrator en per tool. Het script draait buiten het model en print niets — het kost dus geen tokens, en het rekent elke keer opnieuw uit (geen optellen, geen loops; ongewijzigd logboek = niets doen). Fouten gaan stil naar `usage-errors.log`.

```
python3 -I scripts/usage-report.py ~/.claude/ticket-work/<project>/<id>   # één ticket
python3 -I scripts/usage-report.py --all                                  # alle tickets: per agent, fase, tickettype, tools
```

`/ticket-team:status` toont per ticket het verbruik in API-waarde (wat het via de API had gekost — op een abonnement betaal je dit niet, maar je limiet loopt ermee vol), en elk eindbericht toont de verdeling per agent in dollars en procenten. Na een flink aantal tickets laat `--all` zien waar het systeem het meeste kost — de basis om te optimaliseren zonder kwaliteit in te leveren.

## Ontwikkelen en simuleren

De plugin draait live uit deze map. **Wissel hier nooit van branch en ontwikkel hier niet direct**: maak een worktree van deze repo (`git worktree add ../ai-work-worktrees -b feature/<naam>`), hernoem de plugin daar tijdelijk naar `ticket-team-dev` in `.claude-plugin/plugin.json` (dan botsen commando's en agents niet met de geïnstalleerde versie) en test in een aparte terminal.

**Sim-modus** — de hele pipeline tegen een wegwerp-demoshop, zonder GitLab:

```
cd ~/workspace/ttsim/magento2 && bash ~/workspace/prive/ai-work-worktrees/sim/start.sh
/ticket-team-dev:work sim:ttsim/101
```

`sim/start.sh` zet `TICKET_TEAM_HOME=~/.claude/ticket-work-sim` (echte dossiers blijven onaangeroerd) en `TICKET_TEAM_SIM=1`, zet een `glab`-stub vooraan in `PATH` (elke aanroep wordt gelogd en faalt) en weigert te starten als `origin` een echte remote is. Nep-tickets staan in `sim/fixtures/ttsim/` (bij de start gekopieerd naar `~/.claude/ticket-work-sim/fixtures/`). De demoshop: `magebox new` (MageOS + sample data), met een lokale bare repo als origin en een module `Ttsim_Base` waar de nep-tickets aan werken.

Scenario's voor een nieuwe versie: één ticket in een worktree (101), twee terminals die de URL willen (101 + 102), een handmatige `magebox start` midden in een test, een gekilde terminal met lock, een oud dossier dat overstapt, een frontend-ticket met eigen build (103), een DB-rakend ticket (104) en de checkout-modus als regressie (105).

## Procesretrospective

Aan het eind van elke run — na de draft-MR of na een afgerond onderzoek — kijkt de orchestrator terug op het *proces*. Niet op de code: op de plekken waar de pipeline schuurde. Extra planrondes, review-punten die een standaard had moeten afdekken, handmatige checks die automatisch konden, een checkpoint waar jij moest bijsturen.

De filter is streng, want elke run zit vol kennis die alleen over dít ticket of dít project gaat. Een leerpunt haalt de retro alleen als het (1) bij een willekeurig ander ticket in een ander project net zo goed zou spelen, (2) op te lossen is in een plugin-bestand (`skills/`, `agents/`, `criteria/`) en niet in klantcode of shop-kennis, en (3) concreet genoeg is om te benoemen welk bestand hoe zou moeten veranderen. Shop-specifieke kennis gaat naar `test-instructions.md`, codewerk naar een ticket. Liep een run soepel, dan is "geen leerpunten" het antwoord — er wordt niets bij verzonnen.

Je krijgt de leerpunten integraal in de chat, en ze staan op twee plekken:

- `~/.claude/ticket-work/<project-key>/<ticket-id>/process-retrospective.md` — per ticket, inclusief de observaties die bewust zijn afgevallen en waarom.
- `~/.claude/ticket-work/process-learnings.md` — één doorlopend logboek over alle projecten en tickets, zodat je bij het bijwerken van de plugin niet per werkmap hoeft te zoeken. `/ticket-team:status` meldt hoeveel leerpunten erin staan.

**De plugin wordt nooit automatisch aangepast.** De retro levert voorstellen; jij bepaalt wat je overneemt en verwerkt dat zelf in de plugin (en streept zelf af in het logboek).

## Het team

| Agent | Doet | Mag |
|---|---|---|
| intake | ticket-dossier: beschrijving, álle comments, gelinkte tickets/MR's, vergelijkbare issues | GitLab lezen |
| planner | root cause (bug), module-analyse (feature/change), onderzoeksplan (research) | code lezen |
| builder | plan uitvoeren, commit per stap, module-README bij nieuwe features | code schrijven, bin/magento, composer, db lezen |
| tester | per acceptatiecriterium: Playwright, phpunit, CLI-checks; handmatige checklist | testen, testbestanden schrijven |
| reviewer | phpcs Magento2, eigen standaarden, scope vs. plan, security/performance | code lezen |
| researcher | onderzoeksplan uitvoeren, rapport + advies vervolgticket | code + db lezen |
| scout | één opzoekvraag van de orchestrator: vindplaatsen met letterlijke citaten, géén conclusie (Sonnet) | code, git, CI-logs, db lezen |
| advisor | één oordeelsvraag van de orchestrator, in een verse context, feiten gemarkeerd als gemeten/vervangend/beweerd (Opus) | code lezen |

## Resetten / archiveren

Opnieuw beginnen aan een ticket: de orchestrator biedt dit zelf aan bij een afgerond ticket (werkmap wordt hernoemd naar `<id>-archive-<datum>`). Handmatig kan ook: verwijder of hernoem `~/.claude/ticket-work/<ticket-project-key>/<ticket-id>/`. Let op: de oude feature branch en een eventuele MR blijven op GitLab bestaan — een nieuwe run krijgt automatisch een `-2`-branchnaam.
