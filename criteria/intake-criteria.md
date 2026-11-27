# Intake-criteria: wanneer is een ticket duidelijk genoeg om op te pakken?

**Hardste regel, boven alles:** er wordt **nooit** zelfstandig op een ticket gereageerd, niets geplaatst, niets aangepast. Onduidelijkheden en conceptvragen worden altijd eerst aan de gebruiker voorgelegd — die communiceert zelf met de klant. Ontbrekende informatie kan óók door de gebruiker zelf aangevuld worden (`clarifications`); een ticket hoeft dus niet per se via de klant compleet te worden.

De kernvraag bij elk criterium: **weet je na het lezen van het dossier in grote lijnen wat je moet doen?** Toets streng maar redelijk — informatie die uit de comments, gelinkte tickets of het dossier af te leiden is, telt als aanwezig.

## Algemeen (elk ticket)

- Is duidelijk **wat** het probleem of de wens is, en **voor wie** (bezoeker, klant, beheerder)?
- Is duidelijk **waarom** — het doel achter de vraag (bij bugs: wat is de impact; bij features: welk probleem lost dit op)?
- Is de **scope afgebakend**: kun je zeggen wat er wél en níet bij dit ticket hoort?
- Geldt de wijziging voor **alle storeviews/talen** of specifieke (bij multi-store projecten)?
- Zijn er **afhankelijkheden van derden** in beeld (third-party module, PSP, ERP, externe koppeling)? Zo ja: is er toegang tot documentatie/omgeving, of moet daar iets voor geregeld worden?

Ontbrekende content of data (teksten, vertalingen, afbeeldingen) maakt een ticket **niet** onduidelijk — benoem het hooguit als aandachtspunt in het rapport, zodat het niet aan het eind verrast.

## Bug

- Is duidelijk **wat er precies misgaat** (verwacht gedrag vs. werkelijk gedrag)?
- Zijn er **reproductiestappen**, of is op zijn minst duidelijk waar en wanneer het optreedt (welke pagina/flow, welke actie)?
- Op welke **omgeving** speelt het (productie/staging/lokaal) en is er context: sinds wanneer, altijd of soms, welk apparaat/browser indien relevant?
- Is er **voorbeelddata** waar dat nodig is (order-, product- of klantnummer, foutmelding, screenshot)?

## Feature / maatwerk

- Zijn er **acceptatiecriteria** — of is het gewenste eindgedrag zó beschreven dat je er toetsbare criteria uit kunt afleiden (leid ze dan expliciet af in het rapport)? Bij feature requests en maatwerk is dit zwaarwegend: zonder acceptatiecriteria is het ticket in principe ONDUIDELIJK.
- Is het **gewenste eindgedrag** concreet (wat ziet/doet de gebruiker straks), niet alleen de gekozen oplossing?

## Wijziging bestaand gedrag (change)

- Is duidelijk wat het **huidige** gedrag is én wat het **gewenste** gedrag wordt (het verschil is de opdracht)?
- Is duidelijk of bestaand gedrag ergens **behouden** moet blijven (uitzonderingen, andere flows die hetzelfde mechanisme gebruiken)?

## Design-aanpassingen (elk ticket met visuele impact)

- Ligt er een **ontwerp**: een aangeleverd bestand (afbeelding/PDF) of een **Figma-link**? Zonder ontwerp is een visueel ticket in principe ONDUIDELIJK — tenzij het expliciet "naar eigen inzicht conform bestaand thema" is.
- Dekt het ontwerp de relevante situaties (mobiel/desktop waar dat uitmaakt)?

## Onderzoek (research)

- Is de **onderzoeksvraag** helder: wat moet er precies uitgezocht worden, en waarom?
- Is duidelijk wat een **bruikbaar antwoord** is (weten waarom het zo werkt / weten wat er mogelijk is / een advies met opties)?
