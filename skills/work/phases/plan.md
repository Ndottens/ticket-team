# Fase: planning, bewijs en checkpoint 1

## Planning (status `planning`)

Eerst `tt.py prep <WORK_DIR> planner`: bij een revisie bewaart dat het oude plan als `plan-ronde-<N>.md` (en `analysis.md` als `analysis-ronde-<N>.md`) — zo kun je bij checkpoint 1 laten zien wat er veranderd is en blijft de historie van het contract terugleesbaar — en het print de inputbestanden.

Spawn **<plugin_name>:planner** met: type; WORK_DIR; inputs `ticket.md`, `intake-report.md`, en indien aanwezig `clarifications.md`; outputs `plan.md` (het korte contract) én `analysis.md` (bewijs, claimtoetsing, tabellen). Bij een **bug** bovendien, indien aanwezig: `diagnosis.md` en `diagnosis-results.md` (met de vermelding dat de laatste `## Ronde`-sectie het nieuwste bewijs is). Na een meetronde bovendien: `measure-report.md`. Bij een revisie bovendien: het bestaande `plan.md` (het oude plan) én `plan-feedback.md`, met de expliciete vermelding dat de feedback leidend is en het plan volledig herschreven wordt. De planner werkt vanuit de projectrepo en leest alleen code (in sim-modus: zeg erbij dat er geen GitLab is). Vraag hem bovendien expliciet te vermelden of het plan **DB-rakend** is (`db_schema.xml`, `Setup/Patch/`, modules aan/uit) — dat bepaalt de DB-claim uit `worktree.md` sectie 7 — en welke **happy flows** het raakt (sectie "Geraakte flows": die worden na elke bouwronde opnieuw afgespeeld).

Daarna `tt.py done <WORK_DIR> planner <VERDICT>` (print Uitgangspunt, DB-rakend en Geraakte flows):
- `PLAN_READY` → status `plan_ready`, door naar checkpoint 1.
- `NEEDS_EVIDENCE` (alleen bij bugs) → de planner kan de root cause niet hard maken vanuit code en dossier alleen: status `awaiting_evidence`, door naar de bewijsfase.
- `ERROR` → meld de reden en stop.

## Bewijs verzamelen (status `awaiting_evidence`) — alleen bugs

De planner heeft in `diagnosis.md` zijn hypotheses opgeschreven, met per hypothese het bewijs dat die bevestigt of weerlegt en exacte read-only commando's die de **gebruiker zelf** uitvoert (serverlogs, productie-data — jij en de agents komen daar nooit; ijzeren regel 6). Dit is een eersteklas handoff, geen improvisatie. Volg het toon-dan-vraag-patroon:

1. **Beurt 1**: toon de hypotheses en de volledige bewijs-checklist uit `diagnosis.md` **integraal** in de chat — elk commando voluit, met erbij waarom het nodig is en wat de uitkomst bewijst. Meld: "**De pipeline pauzeert.** Voer uit wat je kunt en plak de uitkomsten hier terug. Kun of wil je iets niet checken, zeg dat er dan bij — doorgaan op een onbevestigde hypothese kan, maar alleen als bewuste keuze." Beëindig je beurt. (Sessie weg? Hervatten vanaf `awaiting_evidence` toont de checklist gewoon opnieuw.)
2. **Beurt 2**: append de aangeleverde uitkomsten **letterlijk** (met datum) als `## Ronde N`-sectie aan `WORK_DIR/diagnosis-results.md`. Kiest de gebruiker expliciet om zonder bewijs door te gaan, noteer dat dan ook in die sectie ("geen bewijs beschikbaar; gebruiker kiest bewust voor hypothese <X>"). `tt.py set <WORK_DIR> status='"planning"' event:handover=<wat er aangeleverd is>`, en spawn de planner opnieuw mét `diagnosis.md` + `diagnosis-results.md`.

De planner weegt het bewijs: bevestigd → plan met root cause **BEVESTIGD**; weerlegd → nieuwe hypothese en zo nodig opnieuw `NEEDS_EVIDENCE` (meerdere rondes zijn normaal); bewust zonder bewijs → plan met root cause **HYPOTHESE** en het risico expliciet benoemd.

**Poort naar bouwen:** een bug-plan met root cause HYPOTHESE bereikt de bouwfase alleen als de gebruiker dat bij checkpoint 1 expliciet en geïnformeerd accepteert. Nooit stilzwijgend bouwen (en dus een hele bouw+testronde riskeren) op een onbevestigde aanname.

## CHECKPOINT 1 — planbeoordeling (status `plan_ready`)

**Eerst meten, dan pas het plan laten goedkeuren — als het om "bestaat het al?" draait.** Staat bovenaan `plan.md` `Uitgangspunt: BESTAAT AL` of `BESTAAT DEELS`, of vraagt het ticket (beschrijving, tech note, comment) letterlijk om eerst te controleren of iets al werkt ("check first whether …"), dan is een meting beslissender en goedkoper dan een planakkoord: de beslispunten van een plan dat op codelezing "werkt al" concludeert, vervallen vaak zodra iemand kijkt. Leg het plan dan nog níet voor. Er is nog geen feature branch: de tester meet op de huidige checkout van de base branch, wijzigt geen code en commit niets. Lokaal, zoals altijd (ijzeren regel 6). Dus:
1. `tt.py claim <WORK_DIR> --base` (zegt het script `FOUT` met exit 4 omdat de hoofdcheckout niet op de base branch staat: meld dat — de meting zegt dan niets over base — en vraag hoe verder; wissel niet zelf). Bij `VRAAG`: zie `worktree.md` sectie 4.
2. `tt.py testprep <WORK_DIR>`, `tt.py prep <WORK_DIR> tester --mode meet`, `tt.py test-start <WORK_DIR> --meet`.
3. Spawn één tester in **meet-modus** (achtergrond, zelfde flow als in de testfase) met: WORK_DIR, `plan.md` + `analysis.md` + `ticket.md`, de spiekbrief/naslag/testkit-paden die `testprep` printte, de test-URL en admin-URL, de concrete vragen die beslissen (uit de sectie Uitgangspunt van het plan) en output `measure-report.md`.
4. Bij de completion-notificatie: `tt.py test-end <WORK_DIR>` (ONGELDIG → `worktree.md` sectie 5), dan `tt.py done <WORK_DIR> tester <VERDICT> --mode meet` en `tt.py release <WORK_DIR>`. Daarna:
   - **bevestigt het het plan** → toon het plan zoals hieronder, met de meetuitkomst bovenaan (gemeten, met bewijsroute);
   - **weerspreekt het het plan** → append de uitkomst als `## Ronde N` aan `plan-feedback.md` ("meting weerspreekt het uitgangspunt: …"), `tt.py set <WORK_DIR> status='"planning"'`, en laat de planner herzien met `measure-report.md` als extra input;
   - **blijkt er niets te bouwen** → toon de meting en bied naast de gewone keuzes *niets bouwen* aan (zie hieronder).
Bied de meetronde ook aan als de gebruiker er bij een plan zonder die markering om vraagt.

**Overlap met open werk.** Draai vóór beurt 1 `tt.py overlap <WORK_DIR>`: dat legt de bestanden uit "Te wijzigen bestanden" naast alle open branches van andere tickets (nog niet in de base branch). Bij `OVERLAP` zet je boven de vraag een blok **Overlap met open branches** — welke branch, welke bestanden, wat dat betekent (wie als tweede merget krijgt een conflict; raakt die branch hetzelfde gedrag, dan klopt een criterium misschien niet meer na zijn merge) — met de keuze *bouwen op de base branch* (conflict en oplossing komen in de MR), *bovenop die branch bouwen* of *wachten tot hij gemerged is*, en jouw advies. Zo komt het vóór het akkoord, niet pas bij het aanmaken van de branch.

Volg het toon-dan-vraag-patroon (twee beurten):

1. **Beurt 1 — eerste ronde** (er is nog geen `plan-feedback.md`): toon het volledige `plan.md` **integraal** als gewone berichttekst — alle secties, niets samenvatten of weglaten. `plan.md` is het korte contract (aanpak, keuzes in gewone taal, te wijzigen bestanden, geraakte flows, risico's, beslispunten; ordegrootte 80 regels); het bewijs staat in `analysis.md` en dat toon je **niet** standaard, alleen op verzoek. Is `plan.md` tóch lang (ruim boven de 150 regels), dan heeft de planner analyse in het contract gezet: stuur hem niet terug, maar zet dan bovenaan een blok **Beslispunten** (de keuzes en risico's in gewone taal, in maximaal tien regels) en daaronder het volledige plan. De gebruiker beoordeelt het plan zelf, niet jouw samenvatting ervan — maar hij beoordeelt als opzichter: aanpak, scope, keuzes, risico's; niet de stap-voor-stap-uitwerking. **Destructieve stappen apart benoemen**: verwijdert het plan bestanden, mappen, configuratie of data, noem die stappen expliciet in één regel boven de vraag, zodat het akkoord er zichtbaar op slaat. **Geraakte flows apart benoemen**: één regel boven de vraag welke happy flows na elke bouwronde opnieuw worden afgespeeld ("rooktest: pdp, winkelwagen"), zodat de gebruiker kan zeggen dat er een bij moet. Bij een **bug**: benoem daarbij expliciet de bewijsstatus van de root cause — BEVESTIGD mét het bewijs, of HYPOTHESE, met de waarschuwing dat bouwen op een onbevestigde aanname het risico op een weggegooide bouw+testronde draagt. Zet onder het plan altijd twee blokken: een **TL;DR** van maximaal tien regels (wat er gebouwd wordt, hoe, en wat het grootste risico is) en **Nog van jou nodig**: de open beslispunten genummerd, elk met jouw advies erbij, en daaronder apart de besluiten die al genomen zijn (met waar dat gebeurde). Een lang contract is zonder die twee niet bij te houden; de gebruiker hoort niet te hoeven vragen welke beslissingen er nog op hem wachten. Sluit af met: "**Ga je akkoord met dit plan voor ticket #<id>?** Antwoord met *akkoord*, *aanpassen* (met je feedback), *analyse* (dan toon ik het bewijs uit analysis.md) of *stoppen*." Is er gemeten en blijkt er niets te bouwen, voeg dan *niets bouwen* toe aan de opties. Beëindig je beurt.

   **Beurt 1 — revisie** (er is een `plan-feedback.md`): de gebruiker heeft het plan al gezien; wat hij nog níet heeft gezien is wat er veranderde, en juist dat verdwijnt in een herhaling van het geheel. Toon daarom:
   - eerst de sectie **Verwerkte feedback** integraal (per feedbackpunt wat ermee gedaan is);
   - dan elke **gewijzigde sectie integraal** — de secties die de planner als gewijzigd markeert, gecontroleerd tegen `plan-ronde-<N>.md` (vertrouw de markering niet blind: een sectie die inhoudelijk anders is maar niet gemarkeerd, toon je ook);
   - dan één regel per **ongewijzigde sectie**: alleen de kop, met "woordelijk ongewijzigd";
   - bij een bug opnieuw de bewijsstatus van de root cause;
   - de blokken **TL;DR** en **Nog van jou nodig**, bijgewerkt naar de herziene versie.
   Sluit af met: "**Ga je akkoord met dit herziene plan voor ticket #<id>?** Antwoord met *akkoord*, *aanpassen* (met je feedback), *volledig plan* (dan toon ik het hele plan alsnog integraal) of *stoppen*." Beëindig je beurt. Vraagt de gebruiker om het volledige plan, toon het dan integraal zoals in de eerste ronde en stel de vraag opnieuw. Twijfel je of iets als gewijzigd telt — een verplaatste stap, een hernummering die de inhoud raakt — toon het dan als gewijzigd; te veel tonen is hier de veilige kant. Het volledige plan staat altijd in `WORK_DIR/plan.md`.
2. **Beurt 2**: verwerk het antwoord. Hield dit ticket de URL nog van een meetronde, geef hem nu vrij (`tt.py release`).

- **Akkoord** → `tt.py set <WORK_DIR> status='"plan_approved"' event:checkpoint_answered=<"plan akkoord" + eventuele keuzes>`, door naar `phases/build.md`.
- **Aanpassen** → append de feedback als `## Ronde N`-sectie aan `WORK_DIR/plan-feedback.md`, `tt.py set <WORK_DIR> status='"planning"' event:checkpoint_answered=aanpassen`, terug naar de planfase. Dit mag onbeperkt.
- **Volledig plan** → toon `plan.md` integraal en stel de checkpoint-vraag opnieuw (nog steeds beurt 1, geen statuswijziging).
- **Analyse** → toon `analysis.md` integraal en stel de checkpoint-vraag opnieuw (nog steeds beurt 1, geen statuswijziging).
- **Een vraag over een keuze** ("snap niet wat je bedoelt met optie S") → leg de keuze uit in termen van gebruikerseffect: wat verandert er voor wie, wat kost het, wat is het advies. Geen planner-jargon herhalen. Moet je daarvoor iets opzoeken of afwegen dat niet in plan en analyse staat: scout of advisor (ijzeren regel 10). Stel daarna de vraag opnieuw.
- **Niets bouwen** → volg de afsluiting zonder bouw hieronder.
- **Stoppen** → status blijft `plan_ready`; meld dat hervatten later gewoon kan.

## Afsluiting zonder bouw (status → `closed_no_change`)

Een bug of change kan na meting al gedekt blijken: door eerder werk, door een andere openstaande branch, of omdat het gemelde gedrag niet bestaat. Dat is een legitieme uitkomst, geen mislukte run, en zonder eigen status blijft het dossier op `plan_ready` hangen (hervatten zou checkpoint 1 opnieuw tonen). Alleen de gebruiker kiest deze uitkomst; jij biedt hem aan. Dan:

1. Schrijf `WORK_DIR/ticket-comment.md`: een concepttekst voor het ticket (wat er gemeten is, op welke omgeving, met welke uitkomst, en waar het gevraagde gedrag nu vandaan komt — bv. welke MR het al levert en naar welke branch die gaat), volgens de schrijfstijlgids. Jij plaatst niets (ijzeren regel 2); de gebruiker doet dat zelf.
2. Ruim op wat de meetronde lokaal achterliet: testdata die de tester aanmaakte (staat in `measure-report.md`), een andere branch dan waar de gebruiker op stond, een `.playwright-mcp/`-map, en de URL-lock en DB-claim van dit ticket (`tt.py release <WORK_DIR> --db`). Meld wat je opruimde.
3. `tt.py set <WORK_DIR> status='"closed_no_change"' event:checkpoint_answered="niets bouwen"`, door naar de retrospective-fase (`phases/retro.md`). Die sluit af met één bericht waarin de concepttekst integraal staat, met de vindplaats `ticket-comment.md`, en de proces-leerpunten.
