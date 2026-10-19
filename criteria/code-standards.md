# elgentos code-standaarden

Deze regels gelden voor alle code die wij zelf schrijven of aanpassen (`app/code`, eigen thema's, eigen packages). Third-party en core-code beoordelen we niet op deze regels — wel de manier waarop wij erop inhaken. De reviewer toetst elke regel; regels gemarkeerd met **[BLOKKEREND]** dwingen een fix-ronde af, de rest weegt de reviewer als ADVIES.

## 1. PSR & PHP-basis

- **[BLOKKEREND]** Code voldoet aan **PSR-12** (en daarmee PSR-1): naamgeving, structuur, whitespace, één statement per regel, geen korte open tags.
- **[BLOKKEREND]** Nieuwe PHP-bestanden beginnen met `declare(strict_types=1);`.
- **[BLOKKEREND]** Korte array-syntax (`[]`), nooit `array()`.
- **[BLOKKEREND]** Geen `eval()`, geen error-suppressie met `@`, geen deprecated PHP-functies.
- Maximale regellengte 200 tekens (comments uitgezonderd).
- Klassen en methodes in camelCaps; constanten in UPPER_CASE.
- Geen nutteloze overrides (een methode die alleen `parent::` aanroept zonder iets toe te voegen), geen lege statements, geen onbereikbare of dode code.
- Houd methodes behapbaar: lage cyclomatische complexiteit en beperkte nesting-diepte — splits op zodra een methode meer dan één ding doet.

## 2. Types & moderne PHP

- **[BLOKKEREND]** **Alle parameters hebben een type hint** en **alle methodes een return type** (inclusief `void`/`?type` waar van toepassing). Uitzondering alleen waar een geërfde Magento-interface/parent dit onmogelijk maakt — dan verplicht een `@param`/`@return` docblock als vervanging.
- **[BLOKKEREND]** **Constructor property promotion** voor dependencies en simpele properties: `public function __construct(private readonly ProductRepositoryInterface $productRepository)` — geen losse property-declaratie + toewijzing in de body voor wat gepromoot kan worden.
- Gebruik `readonly` voor dependencies en waarden die na constructie niet wijzigen.
- Properties hebben een type-declaratie op de property zelf; een `@var`-docblock alleen als het type niet uitgedrukt kan worden (bv. generics zoals `array<string, ProductInterface>`).
- Docblocks voegen alleen iets toe als ze méér zeggen dan de signature al doet — geen docblock die letterlijk de types herhaalt.

## 3. Magento 2

- **[BLOKKEREND]** **Nooit `ObjectManager` direct gebruiken** (`ObjectManager::getInstance()`, `ObjectManagerInterface` injecteren om er dingen uit te halen) — alle dependencies via constructor-DI. Enige uitzonderingen: factories/proxies die Magento genereert en de plekken waar Magento het zelf afdwingt (bv. CLI-bootstrap).
- Repositories en service contracts (`Api`-interfaces) boven directe model/resource-aanroepen waar ze bestaan.
- Plugins (interceptors) boven preferences/rewrites; een preference alleen met onderbouwing waarom een plugin niet kan.
- Geen queries in loops; gebruik collecties/repositories met filters, of één query voor de hele set (N+1 vermijden).
- Nieuwe modules volgen de bestaande naamgeving en mappenstructuur van het project en hebben een `README.md` (wat, hoe, configuratie).
- Vertaalbare frontend-strings via `__()` — zie §10 voor de volledige eis.

## 4. Duplicatie & abstractie

- **Niet te veel duplicate code**: staat (bijna) dezelfde logica op twee plekken binnen de scope van je wijziging, trek hem dan samen — een gedeelde service, trait of abstracte klasse.
- **Maar maak de afweging expliciet**: abstraheren is niet gratis. Bij twee voorkomens met een goede kans op divergentie mag duplicatie de bewuste keuze zijn; vanaf drie voorkomens is samentrekken de norm. Een abstractie die maar één implementatie heeft en geen concreet tweede gebruik in zicht is te vroeg.
- De reviewer benoemt gevonden duplicatie altijd, met een oordeel: samentrekken (en hoe) of bewust laten staan (en waarom).

## 5. Hyvä & Tailwind

Van toepassing zodra de wijziging een Hyvä-thema of Hyvä Checkout raakt.

- **[BLOKKEREND]** **Gebruik in templates alleen Tailwind-classes die door de tailwind-config van het thema gedekt worden** (standaard Tailwind-utilities plus wat in `tailwind.config.js` van het thema is gedefinieerd/geëxtend). Geen zelfverzonnen classnames die nergens gedefinieerd zijn, geen inline styles als een utility bestaat, geen arbitrary values (`w-[437px]`) waar een bestaande spacing/kleur uit de config past.
- Nieuwe kleuren, spacing of andere design tokens horen in de tailwind-config van het thema, niet hardcoded in templates.
- Volg de Hyvä-conventies voor templates en componenten (Alpine.js voor interactie, geen jQuery/RequireJS-patronen uit Luma overnemen): https://docs.hyva.io/hyva-themes/
- Voor checkout-aanpassingen: volg de Hyvä Checkout-architectuur (magewire-componenten, evaluation results) zoals beschreven in https://docs.hyva.io/hyva-checkout/index.html
- Vergeet bij CSS-relevante wijzigingen niet dat Tailwind gepurged wordt: classes die alleen dynamisch worden samengesteld in PHP/JS moeten in de safelist of voluit in de template staan.

## 6. Code verwijderen

- **[BLOKKEREND]** **Een bestand verwijderen mag alleen na een gebruikscheck per declaratie.** Loop élke declaratie in het bestand afzonderlijk na op gebruik elders: klassen, methodes, constanten, interfaces, block-klassen, layout-handles, template-paden, DI-aliassen, observers, preferences, plugin-namen. Beoordeel dit **nooit** op de bestandsnaam of op het hoofddoel van het bestand — precies daar zit de restdeclaratie die nog ergens in gebruik is. Grep per naam, en bij PHP ook op de FQCN én op de korte klassenaam (`use`-statements, `di.xml`, layout-XML, templates).
- Hetzelfde geldt voor het verwijderen van een deel van een bestand: elke weggehaalde publieke methode, constante of interface-lid wordt eerst apart op gebruik gecheckt.
- Wordt een declaratie nog gebruikt terwijl het bestand weg moet: dat is een inhoudelijke bevinding, geen detail. Benoem hem expliciet in plaats van hem mee te verwijderen.

## 7. Tests

- Testcode volgt dezelfde standaarden als productiecode (PSR-12, types).
- Bestaande tests mogen niet stuk; aangepast gedrag = aangepaste test.

## 8. Ticketverwijzingen

- **[BLOKKEREND]** **Geen ticket- of incidentnummers in code**: niet in docblocks, comments, XML, templates, configuratie of module-README's — geen `#1234`, geen issue-URL's, geen `@see` naar een ticket. Ticketnummers verouderen; de koppeling tussen code en ticket hoort in de commitmessage en de MR, en daar staat hij al.
- Wat wél mag: een inhoudelijke uitleg van het *waarom* in gewone woorden ("iDEAL-orders krijgen geen bevestiging zolang de betaling pending is"), zonder nummer.

## 9. Credentials

- **[BLOKKEREND]** **Geen letterlijke credentials in de diff**: geen API-keys, tokens, wachtwoorden of secrets in code, configuratie of documentatie — ook niet als ze er al stonden en alleen verplaatst of hernoemd worden. Verplaatsen lost niets op; het verhuist het probleem mee.
- Een credential die al in de repo staat en binnen de scope van een wijziging valt, is een bevinding voor de gebruiker (roteren, naar een secret-store, of bewust laten staan), geen stap in een plan. Planner, builder en reviewer schrijven de waarde nergens uit.
- Configuratie verwijst naar een omgevingsvariabele of een secret-store; een placeholder of sleutelnaam zonder waarde is prima.

## 10. Vertalingen

- **[BLOKKEREND]** Gebruikerszichtbare tekst (frontend, e-mail, admin-labels, meldingen) heeft een Engelse bronstring via `__()` of het equivalent, en voor **elke locale die het project voert** een regel in de `i18n/<locale>.csv` van de module met **exact dezelfde bronstring**. Een ontbrekende of afwijkende CSV-regel valt stil terug op Engels op de storeview.
- De tester controleert de vertaling in de browser per storeview; de reviewer controleert de CSV per string.

## 11. Namen voluit

- **[BLOKKEREND]** **Eigen identifiers schrijf je voluit, zonder afkortingen**: variabelen, properties, methodes, constanten en testnamen. `tokenId` en niet `jti`, `quantity` en niet `qty`, `tokenLifetime` en niet `ttl`, `config` en niet `cfg`. Neemt de code een afkorting over uit een extern formaat, vertaal hem dan bij het inlezen: `$tokenId = $claims['jti']`.
- Uitzonderingen:
  - externe namen die als **stringwaarde** in de code staan: claim-, API- en veldnamen van een contract, config-paden, databasekolommen, logsleutels;
  - klassen- en methodenamen van het framework of een vendor waar je op inhaakt;
  - vaste domeintermen van het project die iedereen zo kent (`sku`, `url`, `id`).
