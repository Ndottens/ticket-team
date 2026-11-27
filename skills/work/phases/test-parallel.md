# Parallel testen — afwegingskader (bij `phases/test.md`)

Eén ding wordt door één agent getest, altijd. Een "scenario" is een zelfstandig testbaar cluster: eigen startpunt, eigen bewijs, geen gedeelde flow met een ander scenario. Eén acceptatiecriterium wordt **nooit** over meerdere agents verdeeld, en twee checks die dezelfde flow delen (bv. twee assertions binnen dezelfde checkout) zijn één scenario. Parallel spawnen mag alleen als **alle** onderstaande punten waar zijn — anders serieel, en bij twijfel serieel:

1. Er zijn **2 of meer echt onafhankelijke scenario's** én parallel levert merkbare tijdwinst op (een scenario van een paar phpunit-runs naast een lange browserflow: ja; drie kleine checks: nee — dat doet één tester sneller dan drie opstartende agents).
2. `testkit.json` en de spiekbrief bestaan al (shop-kennis is opgebouwd).
3. Elk parallel scenario is **read-only op globale staat**: géén modules aan/uit, géén config-wijzigingen, géén cache-flush/compile, géén setup-commando's. De omgeving is gedeelde staat — parallelle testers die eraan zitten maken elkaars resultaten onbetrouwbaar of gaan elkaar corrigeren (de één zet aan wat de ander net uitzette). Scenario's die globale staat nodig hebben (bv. "gedrag met setting X aan én uit") draaien per definitie serieel, in één tester.
4. Maximaal één van de parallelle testers doet browserwerk (één gedeelde browser); de rest doet phpunit/log-checks/leesverificatie.
5. Maximaal **3 testers** tegelijk.

Besluit je parallel te gaan: **meld het vooraf transparant aan de gebruiker** ("ik splits in scenario A en B omdat …") zodat hij het kan zien en corrigeren. Spawn ze in één bericht (parallelle Agent-calls), óók `run_in_background: true`, elk met een beschrijving die eindigt op `(parallel)` (dan laat de hook de testmarkering staan tot ze allemaal klaar zijn; daarna `tt.py test-end`), elk met precies één scenario en output `test-report-scenario-<n>.md`; vertel elke parallelle tester expliciet dat er collega's tegelijk draaien en dat globale staat verboden terrein is. Beëindig daarna je beurt en wacht tot **alle** scenario-testers hun completion-notificatie hebben gegeven. Breek je er één af, dan alle, zodat je een schone toestand houdt. Daarna `tt.py merge-tests` en `done` zoals bij serieel splitsen.

