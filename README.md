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
/plugin marketplace add /home/elgentos/workspace/prive/ai-work
/plugin install ticket-team@ticket-team
```

Daarna is de plugin in élke repo beschikbaar. Tijdens ontwikkeling aan de plugin zelf: `claude --plugin-dir /home/elgentos/workspace/prive/ai-work` en itereren met `/reload-plugins`.

Vereisten: `glab` CLI geauthenticeerd op gitlab.elgentos.nl (`glab auth login --hostname gitlab.elgentos.nl`), draaien vanuit de projectrepo, lokale omgeving via magebox.

## Eerst invullen: jouw criteria

Twee bestanden bevatten placeholders die je zelf moet invullen (de agents waarschuwen zolang de PLACEHOLDER-marker erin staat):

- `criteria/intake-criteria.md` — wanneer is een ticket duidelijk genoeg om op te pakken?
- `criteria/code-standards.md` — elgentos-conventies en no-go's voor de reviewer (aanvullend op de Magento2 phpcs-ruleset).

Daarnaast is er `criteria/writing-style.md` (al ingevuld, aanpasbaar): de schrijfstijlgids die AI-patronen weert uit alle tekst richting GitLab of de klant — MR-beschrijvingen, MR-comments, concept-klantvragen en concept-vervolgtickets. Gebaseerd op de MIT-gelicenseerde "Humanizer", vertaald naar onze context; volledig in de plugin opgenomen, geen externe afhankelijkheid.

De marketplace is van het type *directory* en wijst rechtstreeks naar deze repo-map. Claude Code laadt de plugin daardoor uit de **live bestanden**: een commit hier is in de eerstvolgende sessie actief (of direct na `/reload-plugins`). `/plugin marketplace update ticket-team` kan geen kwaad, maar is voor een directory-bron geen voorwaarde. De map `~/.claude/plugins/cache/ticket-team/` is een oude installatiekopie die niet gebruikt wordt.

## Versiebeheer

De plugin heeft een versienummer in `.claude-plugin/plugin.json`. Dat nummer is de enige manier om achteraf te zien met welke versie van het proces een run gedraaid heeft, dus:

- **Elke commit verhoogt het versienummer**, in dezelfde commit. Een verwerkte retrospective of andere proceswijziging verhoogt het middelste cijfer (`0.2.0` → `0.3.0`); een tekstcorrectie of kleine fix het laatste (`0.2.0` → `0.2.1`). Zet een git-tag `v<versie>` op de commit.
- **De orchestrator leest de versie bij elke start en hervatting** en meldt hem in de chat ("Ticket #<id> wordt opgepakt (plugin v0.2.0)"). Hij schrijft hem in `state.json` (`plugin_version`, plus `plugin_versions` voor alle versies die het dossier heeft gezien) en logt een `plugin_updated`-regel als een dossier na een update wordt hervat.
- **Retrospectives en het logboek dragen de versie**: de kop van elke `process-retrospective.md` en elk blok in `process-learnings.md` vermeldt op welke versie het leerpunt speelde. Zo zie je bij het verwerken direct of feedback over de huidige versie gaat of over een oudere die inmiddels is aangepast.
- `/ticket-team:status` opent met de draaiende versie en waarschuwt bij dossiers die op een oudere versie zijn gestart.

## Gebruik

```
/ticket-team:work https://gitlab.elgentos.nl/klant/magento2/-/issues/795   # altijd de volledige URL
/ticket-team:work 795            # kaal nummer = hervatten (mag alleen als het één bestaand dossier raakt)
/ticket-team:status              # waar was ik gebleven, over alle projecten
```

Geef bij een **nieuw** ticket altijd de volledige issue-URL — dan staat ondubbelzinnig vast in welk GitLab-project het leeft (ticketnummers bestaan in élk project). Een kaal nummer werkt alleen om te hervatten en alleen als het exact één bestaand dossier raakt.

**Store met een eigen GitLab-project.** Sommige codebases bedienen meerdere webshops die elk hun eigen GitLab-project voor tickets hebben (bv. de `sudac`-store binnen `momabeauty/magento2`). Sta je in zo'n repo en pak je een ticket uit dat aparte project op, dan vraagt de preflight één keer of dat ticket in dít project thuishoort. Zeg je ja, dan onthoudt hij dat in `~/.claude/ticket-work/repo-map.json` en vraagt het daarna nooit meer — je maakt dat bestand dus nooit zelf aan. Heeft de applicatie juist een eigen losse repo (bv. `carnavalskleding/carnavalskleding-statusapplicatie` naast `carnavalskleding/magento2`), dan zeg je nee en wissel je naar die checkout. Het dossier hangt altijd aan het **ticket-project**, niet aan de repo, dus tickets met hetzelfde nummer uit verschillende projecten botsen nooit.

Checkpoints waar jij aan zet bent (steeds in twee beurten: eerst de volledige inhoud in de chat, dan pas de vraag — je antwoordt gewoon in vrije tekst):
1. **Bewijs-checklist** (alleen bugs zonder bevestigde root cause) — jij draait de read-only commando's en plakt de uitkomsten terug.
2. **Plan-goedkeuring** — akkoord, aanpassen (met feedback, onbeperkt) of stoppen. Bij bugs zie je expliciet of de root cause bevestigd is of een hypothese.
3. **Handmatige test** — de tester levert een checklist met precies de punten die niet automatisch te testen waren (je ziet ook de verhouding automatisch geverifieerd vs. handmatig). Blijkt hier het plán fout in plaats van de bouw, dan kun je direct terug naar de planner.
4. **Oplevering** — je ziet de MR-beschrijving én de niet-blokkerende ADVIES-punten van de reviewer: alsnog meenemen, of opleveren met die punten als aandachtspunten in de MR-comment (zo struikelt een collega er niet ná oplevering over).

Vangrails: de test-fix-loop stopt na 3 rondes en de review-fix-loop na 2 — daarna beslis jij. Na review-fixes draait altijd een regressie-herteest (jouw goedgekeurde gedrag mag niet meer stiekem veranderen). De oplevering is altijd een **draft-MR** met een `Closes`-regel in de beschrijving (cross-project — bv. `Closes momabeauty/sudac#334` — als het ticket in een ander project dan de repo leeft) en een comment met testinstructies.

**Nog een kleine wijziging ná goedkeuring of oplevering?** Vraag het gewoon: de tweak-fase bouwt alleen dát, doet een snelle regressiecheck in plaats van de volle testronde, pusht naar de bestaande MR en vraagt jou of het een herreview verdient. Grote wijzigingen gaan alsnog door de volledige machinerie.

Testen gaat automatisch: de pipeline detecteert de test-URL via `magebox list`, start de omgeving zo nodig (`magebox start`), leidt de admin-URL af via `bin/magento info:adminuri` en maakt lokaal een admin-testaccount aan als dat er nog niet is. De plugin levert een **eigen headless browser** mee (aparte Playwright-server — je ziet dus geen venster verschijnen) en de tester bouwt per project een `test-instructions.md` op (inlogflow, testaccounts, valkuilen) — één keer uitvogelen, elk volgend ticket profiteert. Bij meerdere onafhankelijke scenario's draaien er **parallelle testers** (browserwerk bij één tester, phpunit/CLI-scenario's parallel ernaast).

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

## Resetten / archiveren

Opnieuw beginnen aan een ticket: de orchestrator biedt dit zelf aan bij een afgerond ticket (werkmap wordt hernoemd naar `<id>-archive-<datum>`). Handmatig kan ook: verwijder of hernoem `~/.claude/ticket-work/<ticket-project-key>/<ticket-id>/`. Let op: de oude feature branch en een eventuele MR blijven op GitLab bestaan — een nieuwe run krijgt automatisch een `-2`-branchnaam.
