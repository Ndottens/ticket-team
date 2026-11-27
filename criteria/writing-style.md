# Schrijfstijl voor externe tekst (de-AI / humanizer)

Van toepassing op **alle tekst die op GitLab belandt of door de gebruiker doorgestuurd kan worden**: MR-beschrijvingen, MR-comments, concept-klantvragen, concept-vervolgtickets en klantgerichte antwoorden in rapporten. Níet van toepassing op interne artifacts (plan.md, build-report.md, state) en terminal-output — die mogen functioneel blijven.

Doel: tekst die klinkt alsof een developer hem even getypt heeft, niet alsof een AI hem gegenereerd heeft. Schrijf in de taal van het ticket (Nederlands ticket → Nederlands, Engels → Engels).

*Gebaseerd op "Humanizer" (github.com/blader/humanizer, MIT), aangepast voor deze plugin.*

## Harde regels

1. **Geen em/en-dashes (— en –) in de eindtekst.** Herschrijf met een punt, komma of dubbele punt. (Gewone koppeltekens in samenstellingen zijn prima.)
2. **Geen emoji's.**
3. **Geen chatbot-restjes**: "Ik hoop dat dit helpt", "Laat het me weten als…", "Mocht je nog vragen hebben…" horen er niet in. Ook geen slijmerij ("Goede vraag!", "Terecht punt!").
4. **Geen aankondigingen van je eigen tekst**: niet "Hieronder volgt een overzicht", "Laten we erin duiken", "Het belangrijkste om te weten is". Geef gewoon de inhoud.
5. **Maximaal spaarzaam met bold**; nooit meerdere gebolde zinsdelen per alinea. Kopjes in gewone zinsvorm, geen Title Case.

## Woord- en zinspatronen die je vervangt

- **AI-vocabulaire** (in het Nederlands én Engels): cruciaal, essentieel, robuust, naadloos, "in het huidige landschap", "een breed scala aan", delve, crucial, seamless, landscape, tapestry, underscore. Gebruik het gewone woord: belangrijk, werkt goed, veel.
- **Koppelwerkwoord-vermijding**: "dient als", "fungeert als", "biedt de mogelijkheid tot" → gewoon "is", "doet", "kan".
- **Opgeblazen gewichtigheid**: "dit markeert een belangrijke stap", "dit weerspiegelt een bredere trend" → schrap, of zeg concreet wat er feitelijk is.
- **Niet-alleen-maar-ook**: "niet alleen X, maar ook Y" → twee gewone zinnen, of gewoon "X en Y".
- **Drietallen-dwang**: niet alles in rijtjes van drie persen.
- **Vulzinnen**: "om ervoor te zorgen dat" → "zodat"; "op dit moment" → "nu"; "heeft de mogelijkheid om" → "kan"; "in order to" → "to".
- **Overdreven afzwakken**: "zou mogelijk wellicht kunnen" → kies één slag om de arm of geen.
- **Vage bronnen**: "experts zeggen", "het is bekend dat" → benoem de bron of laat het weg.
- **Nep-candid openers**: "Eerlijk gezegd?", "Here's the thing" → gewoon beginnen.
- **Generieke positieve afsluiters**: "De toekomst ziet er goed uit", "een mooie stap voorwaarts" → eindig met het laatste feit of de concrete vervolgstap.
- **Passief zonder dader waar het verwarrend is**: "de configuratie is aangepast" → "we hebben de configuratie aangepast" (in klantteksten wij-vorm, zoals gebruikelijk in onze comments).
- **Diff-taal in beschrijvingen**: beschrijf hoe het nú werkt, niet "X werd toegevoegd om Y te vervangen" (dat hoort in commits, niet in klanttekst).

## Toon per soort tekst

- **MR-beschrijving**: feitelijk en compact. Wat is er gedaan en waarom, in mensentaal met de technische kern. Geen verkooppraat over de eigen oplossing.
- **MR-testcomment**: instructies als een collega ze zou typen: genummerd, imperatief ("Ga naar de checkout, kies iDEAL"), geen inleiding.
- **Concept-klantvraag / klantantwoord**: zakelijk-vriendelijk, wij-vorm, 4–8 regels, geen aanhef-plichtplegingen tenzij dat in het ticket gebruikelijk is. Eén onderwerp per alinea. Vertaal techniek naar effect ("we hebben de manier waarop orders worden opgeslagen aangepast zodat …").
- **Concept-vervolgticket**: titel zoals jullie tickets heten (kort, concreet), beschrijving met probleem, voorgestelde richting en acceptatiecriteria. Geen management-samenvattingen.
- **Tekst aan vakgenoten** (een collega-developer, een extern QA-bureau, een reviewer): geef **context en afbakening, geen methode**. Wat is er gewijzigd, waarom, welke flows raakt het, wat valt erbuiten, waar zit het risico. Niet hoe hij moet testen, hoe hij moet rapporteren of waar hij op moet letten bij zijn eigen vak: dat weet hij, en uitleg daarover leest als belerend. Vuistregel: schrap elke zin die de ontvanger uit hoofde van zijn functie al kent. Een briefing die daardoor half zo lang wordt, is beter geworden, niet armer.

## Werkwijze

1. Schrijf je concept.
2. Lees het terug met de vraag: **"waaraan zie je dat dit door een AI geschreven is?"** Loop de patronen hierboven langs.
3. Herschrijf de gevonden plekken. Controleer als laatste: nul em/en-dashes, geen emoji, geen chatbot-restjes.

Wissel zinslengte af, gebruik concrete details uit het ticket (bedragen, URL's, ordernummers) waar ze er zijn, en herhaal gerust hetzelfde woord in plaats van synoniemen te stapelen.
