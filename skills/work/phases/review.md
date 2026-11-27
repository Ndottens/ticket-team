# Fase: review en review-fixronde

## Review (status `manual_ok`)

`tt.py guard <WORK_DIR>` eerst, dan `tt.py prep <WORK_DIR> reviewer` en `python3 -I <SCRIPTS>/tt-scenario.py describe <WORK_DIR> --write` (zet `test-dekking.md` klaar: de reviewer keurt ook of elk scenario zijn criterium echt toetst). Spawn **<plugin_name>:reviewer** met: ticket-ID; branch + base branch; WORK_DIR; inputs `plan.md`, `build-report.md`, `test-report.md`, `test-dekking.md`, de map `WORK_DIR/tests/` (en `plan-feedback.md` als die bestaat) en `${CLAUDE_PLUGIN_ROOT}/criteria/code-standards.md`; output `review-report.md`. Bij een herreview: de vorige bevindingen staan in `review-report-ronde-<N>.md`.

Daarna `tt.py done <WORK_DIR> reviewer <VERDICT>`:
- `APPROVED` → status `ready_for_delivery`, door naar `phases/delivery.md`. **ADVIES-punten verdwijnen nooit stilletjes in het rapport**: ze gaan mee naar de oplevering, waar de gebruiker ze integraal te zien krijgt en zelf kiest wat ermee gebeurt (`tt.py advies` haalt ze als hele blokken uit het laatste rapport; de reviewer herhaalt daar de open punten van eerdere rondes).
- `CHANGES_NEEDED` → `done` heeft `review_rounds` verhoogd. Is `review_rounds` ≤ 2: status `review_fixing`, volg de fixronde hieronder. Zegt `done` `ESCALEREN` (> 2): toon-dan-vraag — toon de openstaande BLOKKEREND-punten integraal, sluit af met de keuze *accepteren zoals het is* (→ `tt.py set … status='"ready_for_delivery"'`) / *zelf fixen* (stop) / *nóg een ronde forceren* (→ `tt.py set … status='"review_fixing"'`, dan de fixronde hieronder) en beëindig je beurt.

## Review-fixronde (status `review_fixing`)

Deze status bestaat om na een crash niet in het verkeerde pad te hervatten: hier betekent BUILT **niet** "naar checkpoint 2" maar "regressie-herteest en terug naar review".

0. **Lees de BLOKKEREND-punten eerst zelf** (het overdrachtsblok van `review-report.md`). Een reviewopmerking van een paar woorden zonder werkwoord of duidelijke richting ("ticketverwijzing", "naamgeving", "deze guard") is een aanwijzing, geen opdracht: hij kan "voeg toe" betekenen of precies het omgekeerde. Vul dat **niet** zelf in en zoek er geen bevestigend precedent bij. Leg zo'n punt aan de gebruiker voor met de twee lezingen naast elkaar en vraag welke bedoeld is; pas daarna gaat het naar de builder. Uitbreiden naar bestanden die de reviewer niet noemde doe je nooit vóór de lezing bevestigd is — een verkeerde lezing wordt anders drie keer zo groot voordat iemand hem ziet.
**Testdekkingspunten gaan naar een tester, niet naar de builder.** Begint een BLOKKEREND-punt met "testdekking:" (een scenario toetst zijn criterium niet, of te slap), dan is er niets aan de code te bouwen: spawn een tester in herteest-modus met alleen die punten ("scherp deze scenario's aan zodat ze het criterium letterlijk toetsen, en speel ze af"). Faalt het aangescherpte scenario, dan is het alsnog een codeprobleem: gewone fixronde. Daarna terug naar review.

1. `tt.py guard`, `tt.py prep <WORK_DIR> builder`. Spawn **<plugin_name>:builder** met als extra input `review-report.md` ("los uitsluitend de BLOKKEREND-punten uit dit rapport op") en de vaste `git log`-instructie. Daarna `tt.py done <WORK_DIR> builder <VERDICT>`.
2. Bij `BUILT`: de code is ná de handmatige goedkeuring nog gewijzigd — aantonen dat er niets brak. `tt.py claim`, dan:
   - **Er is een suite** (`WORK_DIR/tests/*.json`): speel hem af zoals in `phases/test.md` stap 2, met `suite-result … --accept` (review-fixes voegen geen gedrag toe, dus er is geen open punt zonder scenario). `GROEN` → status `manual_ok` → automatisch door naar review (nieuwe reviewronde). `ROOD` → spawn één tester in **regressie-modus** met de rode scenario's.
   - **Geen suite**, of er zijn eerder GESLAAGDE checks die de suite niet dekt (phpunit, CLI): spawn één tester in **regressie-modus**: "de code is na de handmatige goedkeuring nog gewijzigd voor review-punten — draai uitsluitend de eerder GESLAAGDE geautomatiseerde checks uit het testrapport opnieuw; geen nieuwe testgevallen". `tt.py done … tester <VERDICT>`: bij `PASSED` zet `done` de status op `manual_ok` → door naar review.
   - Bij `FAILED`: de review-fix brak iets — `done` zette de punten in `test-feedback.md`; blijf in `review_fixing` en laat de builder het herstellen (telt mee in `test_rounds`, zelfde escalatiegrens). Geef de URL vrij (`tt.py release`).
3. Bij builder-`FAILED`: zelfde afhandeling als in de bouwfase.
