# Fase: retrospective (afsluiting van élke afgeronde run)

De laatste stap voor je een ticket als klaar meldt — na de oplevering (`delivered`), na een afgerond researchpad (`research_done`) en na een afsluiting zonder bouw (`closed_no_change`). Hervat je een ticket dat al terminaal is met `retrospective_done: false` of zonder dat veld (sessie weggevallen, oud dossier), doe de retro dan alsnog vóór de terminale melding.

**Doel: de plugin verbeteren, niet dit ticket.** Elke run zit vol project- en ticketspecifieke kennis; daarvan is maar een klein deel bruikbaar voor het abstracte proces. Jij schrijft deze retro zelf — geen agent: de agents kennen alleen hun eigen fase, jij hebt de hele run gezien, inclusief de momenten waarop de gebruiker moest bijsturen.

1. **Signalen ophalen.** `python3 -I <SCRIPTS>/tt-retro.py <WORK_DIR>` geeft in één overzicht de harde signalen: rondes (plan, test, review), bijsturingen bij checkpoints, feedback buiten checkpoints, scope-vragen en -uitbreidingen, afgebroken agents, ongeldige testrondes, handovers, de aanwezige feedbackbestanden en het verbruik per agent. Vul dat aan met wat alleen jij weet uit de chat:
   - checkpoints — moest de gebruiker je corrigeren, iets twee keer vragen, of iets tonen dat je oversloeg?
   - operationele wrijving — geweigerde agent-spawns, ontbrekende toegang, verkeerde branch, HANDMATIG-punten die automatisch hadden gekund, tijd verloren aan iets dat de skill had kunnen voorschrijven.
   - tokenverbruik — een agent of fase die opvallend veel kost ten opzichte van wat hij opleverde (veel snapshots, herhaald lezen van dezelfde bestanden, een lange fixlus) is een kandidaat-leerpunt — alleen als het een patroon is, niet omdat dit ticket nu eenmaal groot was.
   Wil je een signaal begrijpen, lees dan gericht het bestand dat het script noemt — niet het hele dossier — met de vraag die erbij hoort:
   - `plan-feedback.md` — waarom was het eerste plan niet goed genoeg? Miste de planner structureel iets?
   - `test-feedback.md` en `test_rounds` — wat kwam de tester pas laat tegen dat eerder had gekund?
   - het overdrachtsblok van `review-report*.md` en `review_rounds` — welke review-punten waren voorkomen met één regel in `code-standards.md`?
   - `clarifications.md`, `diagnosis.md`, `diagnosis-results.md` — had een scherpere vraag of checklist een hele ronde gescheeld?

   **Soepele run?** Zegt het script `SOEPEL` en zag jij in de chat geen bijsturing of wrijving, dan is de retro kort: schrijf in `process-retrospective.md` de kop (zie stap 3) met "Geen leerpunten — de run liep zonder proceswrijving (tt-retro: SOEPEL)" en ga naar stap 5. Niets verzinnen.

2. **Filteren — drie vragen per kandidaat.** Alleen wat op alle drie ja is, gaat in de retro:
   - **Herhaalt het zich?** Zou dit bij een willekeurig ánder ticket in een willekeurig ánder project ook gebeuren? Nee → weg.
   - **Landt het in de plugin?** Is de fix een wijziging in een plugin-bestand (`skills/work/`, een agent onder `agents/`, een bestand onder `criteria/` of `testkit/`, een script)? Zit de fix in klantcode of projectconfig, dan hoort hij hier niet: shop-kennis gaat naar de spiekbrief, `test-reference.md` of `testkit.json` (project-geheugen), codewerk naar een ticket.
   - **Is het concreet?** Kun je benoemen welk bestand hóe zou moeten veranderen? "Beter communiceren" is geen leerpunt; "de tester moet toegang verifiëren vóór hij aan de admin-checks begint, want anders markeert hij alles als HANDMATIG" wel.

   **Bewuste keuzes van de gebruiker zijn geen leerpunt**, ook niet als ze elke run een extra stap kosten. Vast besloten en dus nooit voorstellen om te schrappen: de vraag vóór het overnemen van de URL (ijzeren regel 9 — ook als de URL vrij op base stond), géén database-snapshot of -terugzetten (een teruggezette database past niet bij de code van andere tickets), de twee checkpoints, de toon-dan-vraag-beurten, en de draft-MR. Wil je er iets over kwijt, dan hoort het onder "Niet meegenomen" met "bewuste keuze".

   **Niets verzinnen.** Een run die soepel liep levert geen leerpunten op — schrijf dat dan op. Verzonnen verbeterpunten kosten de gebruiker meer tijd dan ze opleveren. Twijfel je of iets een patroon of een incident is, zeg dat er dan bij.

   **Regelbudget.** Elke regel die de prompts langer maakt, kost bij elke beurt tokens en maakt het lastiger om alle regels tegelijk te volgen. Zeg daarom bij elk voorstel ook wat er kan **vervallen of samengevoegd** (een regel die hiermee overbodig wordt of overlapt) en of het als **code** kan in plaats van als instructie (een script, een hook, een controle in `tt.py`). Een mechanische regel die als code kan, hoort niet in een prompt.

3. **Wegschrijven** naar `WORK_DIR/process-retrospective.md` (bestaat het al: append, nooit overschrijven):

   ```markdown
   # Procesretrospective ticket #<id> — <titel>
   Datum: <YYYY-MM-DD> · type: <type> · rondes: plan <n>, test <n>, review <n>
   Verbruik: $<n> API-waarde · grootste post: <agent of fase> (<n>%)
   Pluginversie: v<PLUGIN_VERSION>   <!-- meerdere versies gezien: "v0.2.0 → v0.2.3 (update na fase <X>)" -->

   ## Leerpunt 1 — <korte titel>
   **Wat gebeurde er:** <observatie, met verwijzing naar het bestand of moment als bewijs>
   **Wat het kostte:** <extra ronde / handmatige stap / verkeerd spoor / alleen wrijving>
   **Abstract patroon:** <de generieke vorm, los van dit ticket en dit project>
   **Voorstel:** <plugin-bestand> — <wat er zou moeten veranderen>
   **Schrappen/samenvoegen/code:** <welke regel vervalt of overlapt, of "als code: <script/hook>", of "niets — nieuwe regel">
   **Zekerheid:** patroon / één keer gezien
   **Pluginversie:** v<versie waarop de fase draaide waar dit speelde>   <!-- alleen nodig als de run meerdere versies zag -->

   ## Niet meegenomen
   <observaties die ticket- of projectspecifiek bleken, met waar ze wél thuishoren — zo is zichtbaar dat ze bewust zijn afgevallen>
   ```

4. **Aggregeren** in `<TT_HOME>/process-learnings.md`: append elk leerpunt (níet de "Niet meegenomen"-sectie) als blok met kop `## <YYYY-MM-DD> · v<pluginversie> · <project-key>#<id> — <korte titel>` en dezelfde velden. De versie in de kop is die waarop de fase draaide waar het leerpunt speelde; zo ziet de gebruiker bij het verwerken direct of een leerpunt over de huidige versie gaat of over een oudere, mogelijk al aangepaste versie. Eén doorlopend logboek over alle projecten, zodat de gebruiker niet per werkmap hoeft te zoeken als hij de plugin bijwerkt. Bestaat het bestand niet: maak het aan met een korte kop die uitlegt wat het is en dat hij er zelf in streept. Nooit overschrijven, nooit iets uit dat bestand weghalen — wat verwerkt is bepaalt hij (verwerkte blokken verplaatst hij zelf met `scripts/learnings-archive.py`).

5. **State bijwerken**: `tt.py set <WORK_DIR> retrospective_done=true event:retrospective_done=<aantal leerpunten>`. Doe dit vóór de terugkoppeling — een tool-call ná je tekst verbergt die tekst.

6. **Terugkoppelen in de chat**, in hetzelfde bericht als de terminale afsluiting (MR-URL of research-rapport). Zet daar altijd, zonder dat de gebruiker erom vraagt, het **verbruik** in: de regel "Totaal $… API-waarde" en de tabel "Per agent" (uit de uitvoer van `tt-retro.py`; verbruik, aandeel, calls) — geen uitleg erbij. Toon de leerpunten **integraal** als gewone berichttekst; verwijs niet alleen naar het bestand (zie de handover-regel). Noem daarbij de vindplaats van `process-retrospective.md` en `process-learnings.md`, en zeg expliciet dat de plugin **niet** automatisch wordt aangepast: de gebruiker verwerkt zelf wat hij overneemt. Geen leerpunten? Eén regel volstaat ("de run liep zonder proceswrijving — niets toe te voegen"). Beëindig daarna je beurt.

De retro schrijft **uitsluitend** in `<TT_HOME>/` — nooit in de plugin-repo en nooit in de projectrepo (ijzeren regel 3). Het `Voorstel`-veld verwíjst naar een plugin-bestand zodat de gebruiker weet waar het thuishoort; je opent of wijzigt dat bestand niet, ook niet als het leerpunt evident is. Dit is een voorstel om te lezen, geen wijziging. De gebruiker beslist wat er in het proces landt en voert het zelf door.
