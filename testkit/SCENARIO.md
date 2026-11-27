# Testkit — scenario's en testkit.json

Een scenario is een JSON-bestand met stappen. `scripts/tt-scenario.py` bouwt er een script van dat je in één
aanroep afspeelt; de afspeelcode zelf zie je nooit. Elk scenario draait in een **verse browsercontext** (geen
login, geen winkelwagen van een vorig scenario) en een navigatie naar een host die niet lokaal is, wordt
afgebroken voordat het verzoek vertrekt (resultaat: `NIET LOKAAL`).

## Afspelen

```
python3 -I <SCRIPTS>/tt-scenario.py build <WORK_DIR> ac1-nl          # één scenario → tests/ac1-nl.js
python3 -I <SCRIPTS>/tt-scenario.py suite <WORK_DIR>                 # alles in tests/ + de geraakte flows uit plan.md
python3 -I <SCRIPTS>/tt-scenario.py flows <WORK_DIR> pdp,winkelwagen # alleen deze happy flows
python3 -I <SCRIPTS>/tt-scenario.py logcheck <WORK_DIR>              # nieuwe foutregels in exception.log/system.log
python3 -I <SCRIPTS>/tt-scenario.py check <WORK_DIR>                 # vorm en verwijzingen controleren
```

Daarna `browser_run_code_unsafe` van de `browser`-server van deze plugin met **alleen** `filename` = het pad op de
regel `SCRIPT:` (geen `code`). De uitvoer is compact JSON:

```json
{"ok": false, "passed": 1, "failed": 1, "results": [
  {"scenario": "ac1-nl", "ok": true, "steps": 5, "screenshots": [".../screenshots/ac1-nl.png"]},
  {"scenario": "ac2-en", "ok": false, "steps": 4, "failed": {"step": 4, "what": "expectText Add to cart",
   "error": "tekst niet gevonden: \"Add to cart\"", "url": "https://…", "screenshot": ".../FAIL-ac2-en.png"}}]}
```

## Scenario (`WORK_DIR/tests/<id>.json`)

```json
{
  "id": "ac2-en",
  "ac": "AC2",
  "desc": "Knoptekst is vertaald op de Engelse storeview",
  "store": "en",
  "viewport": [1440, 900],
  "steps": [
    {"login": "klant"},
    {"goto": "/some-product.html"},
    {"expectText": "Add to cart"},
    {"expectCount": {"css": ".product-slider .product-item"}, "min": 1, "as": "slider-items"},
    {"screenshot": "ac2-en", "element": {"css": ".product-slider"}}
  ]
}
```

`id` = bestandsnaam zonder `.json`. `ac` is **verplicht**: het criterium dat dit scenario bewijst (`"AC2"`, of een
lijst), genummerd in de volgorde van `ticket.md`. Elk scenario heeft minstens één controle (`expect…`) op wat dat
criterium letterlijk belooft. `tt-scenario.py coverage` controleert beide; `describe` maakt er de leesbare regels van
die de gebruiker bij checkpoint 2 ziet. Eén scenario per acceptatiecriterium per storeview/viewport waar dat verschil
maakt. Begin elk scenario vanaf nul (eigen `goto`, eigen `login`): scenario's mogen niet op elkaar leunen. Per
scenario neemt de kit een trace op (`WORK_DIR/traces/<id>.zip`) waarmee de gebruiker stap voor stap kan terugkijken.

### Stappen

| stap | betekenis |
|---|---|
| `{"goto": "/pad"}` | navigeren; relatief t.o.v. de store van het scenario (of `"store": "nl"` in de stap). HTTP ≥ 400 = fout, tenzij `"allowStatus": [404]` |
| `{"login": "<account>"}` | inloggen met een account uit testkit.json (klant of admin); de kit kent het wachtwoord, jij niet |
| `{"click": L}` · `{"hover": L}` · `{"check": L}` | klikken, hoveren, aanvinken |
| `{"fill": L, "value": "…"}` · `{"select": L, "value": "…"}` | invullen, kiezen |
| `{"press": "Enter"}` of `{"press": "Enter", "on": L}` | toets |
| `{"wait": 500}` · `{"waitFor": L}` · `{"waitForUrl": "/checkout/onepage/success"}` | wachten (gebruik liever `waitFor` dan een vaste tijd) |
| `{"viewport": [375, 812]}` | viewport wisselen binnen het scenario |
| `{"expectText": "…"}` · `{"expectNoText": "…"}` | zichtbare tekst in de pagina (of `{"text": "…", "within": "css"}`) |
| `{"expectCount": L, "min": 1, "max": 9, "eq": 4, "as": "naam"}` | **aantal items** — de assertie op inhoud, niet op het omhulsel |
| `{"expectVisible": L}` · `{"expectHidden": L}` · `{"expectUrl": "…"}` | zichtbaarheid, URL |
| `{"expectJs": "<expressie in de pagina>"}` | eigen controle, bv. posities of z-index: `"getComputedStyle(document.querySelector('.x')).zIndex === '20'"` |
| `{"measure": "<expressie>", "as": "naam"}` | waarde vastleggen zonder assertie (afmetingen, posities) — komt terug onder `measures` |
| `{"screenshot": "naam"}` (+ `"element": L`, `"fullPage": true`) | bewijs in `WORK_DIR/screenshots/naam.png`; bij een fout maakt de kit zelf `FAIL-<id>.png` |
| `{"use": "<flow>"}` | de stappen van een happy flow uit testkit.json invoegen |

Elke stap mag `"desc"` (leesbare naam in de uitvoer) en `"timeout"` (ms) hebben.

**L (locator)** — in volgorde van voorkeur: `{"role": "button", "name": "In winkelwagen"}`, `{"label": "E-mail"}`,
`{"placeholder": "Zoeken"}`, `{"text": "Bestelling plaatsen"}`, `{"testid": "…"}`, en pas als laatste
`{"css": "…"}`. Extra: `"exact": true`, `"nth": 2`, `"within": "<css van de container>"`. Een kale string is `{"text": …}`.

## `testkit.json` (per project, naast `test-instructions.md`)

```json
{
  "version": 1,
  "base_url": "https://klant.magento2.localhost",
  "stores": {"nl": "https://klant.magento2.localhost", "en": "https://klant.magento2.localhost/en"},
  "admin_url": "https://klant.magento2.localhost/admin",
  "hosts": ["klant.magento2.localhost"],
  "viewport": [1440, 900],
  "accounts": {
    "klant": {"type": "customer", "email": "ticket-team@example.com", "password": "…", "store": "nl"},
    "admin": {"type": "admin", "username": "ticket-team", "password": "…"}
  },
  "login": {"customer": {"url": "/customer/account/login/", "user": {"css": "#email"}, "pass": {"css": "#pass"},
            "submit": {"role": "button", "name": "Inloggen"}}},
  "flows": {
    "pdp": {"desc": "productpagina toont prijs en knop", "steps": [
      {"goto": "/een-vast-product.html"}, {"expectVisible": {"css": ".price-box"}},
      {"expectVisible": {"role": "button", "name": "In winkelwagen"}}]}
  }
}
```

- **Alleen lokale testaccounts** (dit is een lokale dev-omgeving); nooit gegevens van een echte klant of omgeving.
  Het wachtwoord staat hier zodat het nergens anders hoeft: niet in je rapport, niet in een scenario.
- `login` is alleen nodig als de shop afwijkt van de Magento-standaard (`login[username]`/`login[password]`,
  admin `#username`/`#login`). Een 2FA-scherm na de admin-login is een veiligheidsmaatregel: niet omzeilen.
- **Vaste testdata** (`testdata`): de producten, categorieën en klanten waarop scenario's en flows leunen, zodat niet
  elk ticket nieuwe data in de gedeelde database zet. Voorbeeld:
  `"testdata": {"desc": "categorie 'TT Test' met product TT-001 (op voorraad); klant uit accounts.klant",
  "seed": "seed-testdata.php"}`. Het seed-script staat naast `testkit.json`, is idempotent (maakt alleen aan wat
  ontbreekt) en gebruikt Magento zelf (repositories, `bin/magento`, `n98-magerun2`), nooit losse SQL. Draai het met
  `php <pad> <ticketmap>` of zoals het script zelf aangeeft.
- **Happy flows** heten altijd `catalogus`, `zoeken`, `pdp`, `winkelwagen`, `bestellen`, `account` en `admin`
  (alleen wat het project heeft). Elke flow eindigt met een assertie op inhoud: een categorie toont minimaal één
  product (`expectCount`), zoeken op een vast woord geeft resultaten, `bestellen` eindigt op de bedankpagina met een
  ordernummer (met een lokale betaalmethode; de order blijft in de lokale database staan — noem dat in je rapport).
  Kies vaste, stabiele startpunten (een product dat er altijd is), geen toevallige.
