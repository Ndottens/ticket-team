# ticket-team

Claude Code-plugin die een GitLab-ticket van een Magento 2-project oppakt met een team van agents: intake, plan, bouwen, testen, review en een draft-MR. Jij keurt op vaste momenten goed, de rest loopt vanzelf.

## Installatie

```
/plugin marketplace add Ndottens/ticket-team
/plugin install ticket-team@ticket-team
```

Je hebt nodig: `glab`, ingelogd op je GitLab-host, een lokale omgeving via magebox, en Claude Code gestart vanuit de projectrepo. Bij het eerste gebruik maakt de plugin `~/.claude/ticket-work/config.json` aan, met alleen `user_name` uit je git-config. Een andere basismap stel je in met `TICKET_TEAM_HOME`.

## Gebruik

```
/ticket-team:work https://gitlab.example.com/acme/magento2/-/issues/795   # nieuw ticket: altijd de volledige URL
/ticket-team:work 795                                                    # hervatten
/ticket-team:status                                                      # alle lopende tickets
/tt [795|base]                                                           # wie heeft de lokale URL; wisselen (0 tokens)
```

## Wat het doet

1. Intake haalt het ticket op met beschrijving, alle comments en gelinkte issues en MR's. Het toetst het ticket aan `criteria/intake-criteria.md` en bepaalt het type: bug, feature, change of research. Is het ticket onduidelijk, dan krijg je gerichte vragen.
2. De planner schrijft `plan.md` (een kort contract) en `analysis.md` (het bewijs). Heeft een bug nog geen bevestigde root cause, dan krijg je eerst een read-only checklist om zelf te draaien.
3. Jij keurt het plan goed of stuurt bij.
4. De builder bouwt op een feature branch en commit per stap.
5. De tester controleert elk acceptatiecriterium met de headless browser, phpunit of de CLI. Wat niet automatisch kan, komt als checklist bij jou.
6. De reviewer legt de diff naast de Magento2-phpcs-ruleset, `criteria/code-standards.md` en het plan, en kijkt naar security en performance.
7. Jij bevestigt de oplevering: een draft-MR met `Closes`-regel en testinstructies.
8. De retrospective levert leerpunten over de plugin zelf op, niet over het ticket.

Een research-ticket eindigt met een onderzoeksrapport en advies voor een vervolgticket, zonder branch of MR. Een kleine wijziging achteraf gaat via een lichte tweak-ronde.

### Vaste regels

- De pipeline leest GitLab alleen. De enige schrijfactie is de draft-MR, na jouw akkoord.
- Alleen lokale omgevingen. De browser breekt af op elke host die niet lokaal is. 2FA, IP-restricties en HTTP-auth omzeilt de plugin nooit.
- Agents melden werk buiten de acceptatiecriteria. Ze nemen het niet stilzwijgend mee en laten het ook niet stilzwijgend weg. Jij beslist.
- Bij elke uitkomst staat of hij echt gemeten is, via een vervangende route gemeten, of alleen beweerd.
- Na 3 test-fixrondes of 2 review-fixrondes stopt de loop en beslis jij.

## Hoe het werkt

### Orchestrator en agents

`skills/work/SKILL.md` is de orchestrator. Die leest de status van het dossier en laadt de bijbehorende fase uit `skills/work/phases/`. Het werk doen subagents uit `agents/`, elk met een eigen context en beperkte rechten:

| Agent | Doet | Model |
|---|---|---|
| intake | ticket-dossier opbouwen, alleen GitLab lezen | Sonnet |
| planner | root cause, module-analyse of onderzoeksplan | standaard |
| builder | plan uitvoeren, code schrijven | standaard |
| tester | acceptatiecriteria controleren | Sonnet |
| reviewer | diff reviewen | Sonnet |
| researcher | onderzoek in code, git en (read-only) database | Sonnet |
| scout | één opzoekvraag: vindplaatsen met citaten, geen conclusie | Sonnet |
| advisor | één oordeelsvraag in een verse context | Opus |

### Dossier buiten de repo

Alle state staat in `~/.claude/ticket-work/<ticket-project>/<id>/`: `state.json`, rapporten, plan, tests en `usage.json`. Zo kun je dagen later in een nieuwe sessie verder. Per shop staan er ook `test-instructions.md`, `test-reference.md` en `testkit.json` met de inlogflow, testaccounts en happy flows. Die maakt de eerste tester op een project aan.

### Scripts in plaats van modelbeurten

`tt.py` doet de administratie: state bijwerken, verdicts verwerken, rapporten archiveren, de branch-guard en de claims op URL en database. `tt-scenario.py` zet JSON-scenario's (formaat in `testkit/SCENARIO.md`) om in een script dat de browser in één aanroep afspeelt. `tt-flows.py` waarschuwt als de diff een happy flow raakt die niet in het plan staat. `tt-retro.py` verzamelt de signalen voor de retro en `usage-report.py` toont het verbruik.

### Hooks en mod

- `title.py` zet het ticket in de tabtitel.
- `agent-stop.py` schrijft het rapport van een agent weg als die zelf niet in het dossier mocht schrijven, en haalt de testmarkering uit de lock.
- `usage.py` telt na elke beurt het tokenverbruik per agent, fase en tool op in `usage.json`.
- `mod.tsx` levert het `/tt`-commando, de statusregel en een desktopmelding als een ticket op jou wacht. In ticket-terminals blokkeert hij `magebox stop`, `restart` en een kale `start`, het omzeilen van 2FA en schrijven in de gedeelde database.

### Browser

De plugin heeft een eigen headless Playwright-MCP in `.mcp.json`, vastgezet op `@playwright/mcp@0.0.84`. Hij draait met `--sandbox` en `--isolated`. Met `--codegen none` komen afgespeelde scripts en testwachtwoorden niet terug in de context.

### Worktrees

Per ticket kies je tussen een worktree en de gewone checkout. Een worktree komt naast de hoofdcheckout (`magento2-<id>`), zodat tickets tegelijk kunnen lopen. Alle worktrees van een project delen één magebox-omgeving: URL, database, Redis, OpenSearch en `pub/media`. Code, `vendor/`, `generated/`, `var/` en `pub/static` heeft elke worktree apart.

Een lock in `~/.claude/ticket-work/env-locks/` houdt bij welk ticket de URL heeft (`env-lock.py`, `url-switch.sh`). Na elke test controleert de plugin of de URL tussendoor niet gewisseld is. Tickets die het databaseschema raken, bouwen één voor één, en de plugin zet nooit een database terug. Na de MR ruimt de plugin de worktree op. De branch blijft staan.

## Aanpassen

- `criteria/intake-criteria.md`: wanneer een ticket duidelijk genoeg is.
- `criteria/code-standards.md`: teamconventies voor de reviewer. Een regel met `[BLOKKEREND]` dwingt een fixronde af.
- `criteria/writing-style.md`: schrijfstijl voor alle tekst richting GitLab of klant.

## Ontwikkelen

- Werk in een git-worktree van deze repo en hernoem de plugin daar tijdelijk naar `ticket-team-dev` in `.claude-plugin/plugin.json`, zodat hij niet botst met de geïnstalleerde versie. Start met `claude --plugin-dir <pad>` en herlaad met `/reload-plugins`.
- Elke commit verhoogt de versie in `plugin.json`: het middelste cijfer bij een proceswijziging, het laatste bij een fix. Elk dossier en elke retro legt vast op welke versie hij liep.
- Sim-modus: draai `bash sim/start.sh` vanuit een wegwerp-demoshop en daarna `/ticket-team-dev:work sim:ttsim/101`. Het script zet een aparte `TICKET_TEAM_HOME` en vervangt `glab` door een stub die altijd faalt. De nep-tickets staan in `sim/fixtures/`.
- Verwerkte leerpunten uit `~/.claude/ticket-work/process-learnings.md` archiveer je met `python3 -I scripts/learnings-archive.py`. De plugin past zichzelf nooit aan.
