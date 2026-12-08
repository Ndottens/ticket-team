# ticket-team

Claude Code-plugin die een GitLab-ticket van een Magento 2-project oppakt met een team van agents:
**intake → plan → bouwen → testen → review → draft-MR**. Jij keurt op vaste momenten goed; de rest loopt vanzelf.

## Installatie

```
/plugin marketplace add Ndottens/ticket-team
/plugin install ticket-team@ticket-team
```

Vereisten: `glab` geauthenticeerd op je GitLab-host, een lokale omgeving via magebox, en Claude Code gestart vanuit de projectrepo. Bij het eerste gebruik maakt de plugin `~/.claude/ticket-work/config.json` aan (alleen `user_name`, uit git). Andere basismap: `TICKET_TEAM_HOME`.

## Gebruik

```
/ticket-team:work https://gitlab.example.com/acme/magento2/-/issues/795   # nieuw ticket: altijd de volledige URL
/ticket-team:work 795                                                    # hervatten
/ticket-team:status                                                      # alle lopende tickets
/tt [795|base]                                                           # wie heeft de lokale URL; wisselen (0 tokens)
```

## Wat het doet

1. **Intake** haalt het ticket op (beschrijving, alle comments, gelinkte issues en MR's), toetst het aan `criteria/intake-criteria.md` en bepaalt het type: bug, feature, change of research. Onduidelijk → gerichte vragen aan jou.
2. **Planner** schrijft `plan.md` (kort contract) en `analysis.md` (bewijs). Bij een bug zonder bevestigde root cause krijg je eerst een read-only bewijs-checklist om zelf te draaien.
3. **Jij keurt het plan goed** (of stuurt bij).
4. **Builder** bouwt op een feature branch, commit per stap.
5. **Tester** verifieert elk acceptatiecriterium (headless browser, phpunit, CLI) en geeft jou een checklist voor wat handmatig moet.
6. **Reviewer** toetst de diff aan de Magento2-phpcs-ruleset, `criteria/code-standards.md`, het plan en security/performance.
7. **Jij bevestigt de oplevering**: een draft-MR met `Closes`-regel en testinstructies.
8. **Retrospective**: leerpunten over de plugin zelf, niet over het ticket.

Research-tickets stoppen na een onderzoeksrapport met advies voor een vervolgticket (geen branch, geen MR). Een kleine wijziging achteraf gaat via een lichte tweak-ronde.

**Vaste regels**
- GitLab wordt alleen gelezen. De enige schrijfactie is de draft-MR, na jouw akkoord.
- Alleen lokale omgevingen. De browser breekt af op elke host die niet lokaal is; 2FA, IP-restricties en HTTP-auth worden nooit omzeild.
- Werk buiten de acceptatiecriteria wordt gemeld, niet stilzwijgend meegenomen of weggelaten. Jij beslist.
- Elke uitkomst zegt of hij gemeten, via een vervangende route gemeten of alleen beweerd is.
- Test-fix stopt na 3 rondes, review-fix na 2; daarna beslis jij.

## Hoe het werkt

**Orchestrator en agents.** `skills/work/SKILL.md` is de orchestrator: een dispatcher die per status de juiste fase laadt uit `skills/work/phases/`. Het werk doen subagents met elk een eigen context en beperkte rechten (`agents/`):

| Agent | Doet | Model |
|---|---|---|
| intake | ticket-dossier opbouwen, alleen GitLab lezen | Sonnet |
| planner | root cause / module-analyse / onderzoeksplan | standaard |
| builder | plan uitvoeren, code schrijven | standaard |
| tester | acceptatiecriteria verifiëren | Sonnet |
| reviewer | diff reviewen | Sonnet |
| researcher | onderzoek uitvoeren (code, git, read-only db) | Sonnet |
| scout | één opzoekvraag: vindplaatsen met citaten, geen conclusie | Sonnet |
| advisor | één oordeelsvraag in een verse context | Opus |

**Dossier buiten de repo.** Alle state staat in `~/.claude/ticket-work/<ticket-project>/<id>/`: `state.json`, rapporten, plan, tests en `usage.json`. Daardoor kun je dagen later in een nieuwe sessie hervatten. Per shop staan daarnaast `test-instructions.md`, `test-reference.md` en `testkit.json` (inlogflow, testaccounts, happy flows), die de eerste tester op een project aanmaakt.

**Scripts in plaats van modelbeurten** (`scripts/`). `tt.py` doet de administratie: state bijwerken, verdicts verwerken, rapporten archiveren, branch-guard, URL- en DB-claims. `tt-scenario.py` maakt van JSON-scenario's (`testkit/SCENARIO.md`) een script dat de browser in één aanroep afspeelt. `tt-flows.py` waarschuwt als de diff een happy flow raakt die het plan niet noemt. `tt-retro.py` verzamelt de signalen voor de retro, `usage-report.py` het verbruik.

**Hooks en mod** (`hooks/`):
- `title.py`: tabtitel met ticket.
- `agent-stop.py`: schrijft het rapport van een agent weg als die zelf niet in het dossier mocht schrijven, en haalt de testmarkering uit de lock.
- `usage.py`: telt na elke beurt het tokenverbruik per agent, fase en tool op in `usage.json`.
- `mod.tsx`: het `/tt`-commando, de statusregel, desktopmeldingen als een ticket op jou wacht, en harde blokkades in ticket-terminals: `magebox stop`/`restart`/kale `start`, 2FA omzeilen en schrijven in de gedeelde database.

**Browser.** Een eigen headless Playwright-MCP (`.mcp.json`, vastgezet op `@playwright/mcp@0.0.84`) met `--sandbox`, `--isolated` en `--codegen none`, zodat afgespeelde scripts en testwachtwoorden niet terug in de context komen.

**Worktrees.** Per ticket kies je *worktree* of *checkout*. Een worktree komt naast de hoofdcheckout (`magento2-<id>`) zodat tickets parallel kunnen lopen. Alle worktrees van een project delen één magebox-omgeving: URL, database, Redis, OpenSearch en `pub/media`. Code, `vendor/`, `generated/`, `var/` en `pub/static` zijn per worktree. Een lock in `~/.claude/ticket-work/env-locks/` regelt wie de URL heeft (`env-lock.py`, `url-switch.sh`). Na elke test wordt gecontroleerd of de URL niet tussendoor gewisseld is. Tickets die het databaseschema raken bouwen één tegelijk; er wordt nooit een database teruggezet. De worktree wordt na de MR opgeruimd, de branch blijft.

## Aanpassen

- `criteria/intake-criteria.md`: wanneer een ticket duidelijk genoeg is.
- `criteria/code-standards.md`: teamconventies voor de reviewer (`[BLOKKEREND]` dwingt een fix-ronde af).
- `criteria/writing-style.md`: schrijfstijl voor alle tekst richting GitLab of klant.

## Ontwikkelen

- Werk in een git-worktree van deze repo en hernoem de plugin daar tijdelijk naar `ticket-team-dev` in `.claude-plugin/plugin.json`, zodat hij niet botst met de geïnstalleerde versie. Start met `claude --plugin-dir <pad>` en herlaad met `/reload-plugins`.
- Elke commit verhoogt de versie in `plugin.json` (proceswijziging: middelste cijfer, fix: laatste cijfer). De versie komt in elk dossier en elke retro terecht.
- **Sim-modus**: `bash sim/start.sh` vanuit een wegwerp-demoshop, daarna `/ticket-team-dev:work sim:ttsim/101`. Er wordt een aparte `TICKET_TEAM_HOME` gebruikt, `glab` is een stub die faalt, en de nep-tickets staan in `sim/fixtures/`.
- Verwerkte leerpunten uit `~/.claude/ticket-work/process-learnings.md` archiveer je met `python3 -I scripts/learnings-archive.py`. De plugin past zichzelf nooit aan.
