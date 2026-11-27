# State-referentie (`state.json`)

`tt.py new` schrijft de initiële state; daarna loopt alles via `tt.py set`/`done`/`claim`/… (die zetten `at`, `plugin_version` en `updated_at` zelf, en een gewijzigde `status` krijgt vanzelf een `status_changed`-regel). Nooit een tijd verzinnen — de tokenanalyse deelt het verbruik per fase in op die tijden. Geen inline Python met heredoc: in een worktree-sessie weigert Claude Code die.

```json
{
  "ticket_id": 795,
  "ticket_url": null,
  "ticket_project": null,
  "title": null,
  "type": null,
  "status": "new",
  "repo_path": "/abs/pad/naar/repo",
  "workspace_mode": "worktree",
  "workspace_path": null,
  "env_name": null,
  "branch": null,
  "base_branch": null,
  "test_url": null,
  "admin_url": null,
  "stash_ref": null,
  "project_live": null,
  "review_rounds": 0,
  "test_rounds": 0,
  "mr_url": null,
  "retrospective_done": false,
  "tests_verified_commit": null,
  "tests_verified_at": null,
  "plugin_version": "<PLUGIN_VERSION>",
  "plugin_versions": [ "<PLUGIN_VERSION>" ],
  "updated_at": "<ISO-datum>",
  "history": [ { "at": "<ISO>", "event": "created", "description": null, "plugin_version": "<PLUGIN_VERSION>" } ]
}
```

`workspace_mode` is `worktree` of `checkout` (`worktree.md` sectie 1); `workspace_path` is de map van de worktree (null in checkout-modus en vóór de branch); `env_name` is de magebox-naam van het project (uit `env-info.py`, gezet door `tt.py claim`), de sleutel van de URL-lock. De **ticketmap** is `workspace_path` in worktree-modus en `repo_path` in checkout-modus.

`tests_verified_commit`/`tests_verified_at`: de commit en tijd van de laatste geslaagde meting (tester of suite); `tt.py fresh` vergelijkt ze met de huidige commit.

`plugin_version` is de versie waarop het dossier nú draait; `plugin_versions` is de lijst van alle versies die het dossier heeft gezien, in volgorde (`tt.py show` werkt beide bij en schrijft `plugin_updated`). Elke history-regel krijgt ook `plugin_version`.

**History-regels: `event` is wat er gebeurde, `description` is je toelichting.** `event` is altijd één vaste naam uit de lijst hieronder, zonder extra tekst — zo blijft de history te tellen en te filteren (de scope-herijking telt bijvoorbeeld `scope_extended`-regels). Alles wat je erbij wilt zeggen (verdict, aantallen, de keuze van de gebruiker, een bijzonderheid) gaat in `description`, in één of twee zinnen; `null` als er niets toe te voegen is. Met `tt.py set`: `event:<naam>=<toelichting>`.

| event | wanneer | description bevat | wie schrijft hem |
|---|---|---|---|
| `created` | dossier aangemaakt | — | `tt.py new` |
| `plugin_updated` | hervat op een andere pluginversie | `<oud of "onbekend"> → <nieuw>` | `tt.py show` |
| `live_status_set` | live-status van het project vastgesteld | `live` / `pre-live`, en of de gebruiker het net bevestigde | jij |
| `status_changed` | elke statuswijziging | `<oud> → <nieuw>` | vanzelf |
| `agent_finished` | een agent is klaar | agentnaam + VERDICT, en bijzonderheden (fallback-schrijven) | `tt.py done` |
| `agent_stopped` | jij brak een agent af (TaskStop) | welke agent, waarom, hoe ver hij was | jij |
| `test_started_bg` | tester(s) of suite gestart | ronde/modus | `tt.py test-start` |
| `measure_started_bg` | meetronde vóór checkpoint 1 gestart | wat er gemeten wordt | `tt.py test-start --meet` |
| `suite_replayed` | suite afgespeeld en verwerkt | aantal groen/rood, logs | `tt.py suite-result` |
| `coverage_failed` | tester meldde PASSED, maar de dekkingscheck faalde | wat er ontbrak | `tt.py done` |
| `checkpoint_answered` | antwoord van de gebruiker op een checkpoint | welk checkpoint + de keuze in een paar woorden | jij |
| `branch_chosen` | branchnaam vastgelegd | branchnaam + uitkomst werkcheck | jij |
| `scope_question` | scope- of beslisvraag voorgelegd | waar het over ging | jij |
| `scope_extended` | gebruiker koos *meenemen* | wat erbij kwam, in één zin | jij |
| `scope_declined` | *apart ticket*, *laten liggen* of geen antwoord | wat, en welke keuze | jij |
| `user_feedback` | feedback buiten een checkpoint (correctie, koerswijziging) | de kern van de feedback | jij |
| `handover` | werk voor de gebruiker voorgelegd of aangeleverd | wat er van hem gevraagd werd | jij |
| `retrospective_done` | retro weggeschreven | aantal leerpunten | jij |
| `workspace_mode_chosen` | modus gekozen bij een nieuw dossier | `worktree` / `checkout` | jij |
| `workspace_mode_offered` | overstapaanbod voor een oud dossier gedaan | de keuze | jij |
| `workspace_switched` | overgestapt tussen modi | `checkout → worktree` of omgekeerd | jij |
| `worktree_created` | worktree aangemaakt (of opnieuw) | pad + extra schijfruimte | jij / `tt.py guard` |
| `worktree_entered` | sessie de worktree in (EnterWorktree) | pad | jij |
| `worktree_removed` | worktree opgeruimd | pad | jij |
| `url_switched` | URL naar een andere map gezet | `<van> → <naar>`, wie de lock had | `tt.py claim` |
| `url_wait` | gebruiker koos wachten op de URL | wie hem had | jij |
| `test_invalidated` | URL tijdens de test gewisseld; resultaat telt niet | naar welke map hij wees | `tt.py test-end` |

Past een gebeurtenis echt nergens in, gebruik dan een nieuwe naam in dezelfde stijl (snake_case, werkwoord in de voltooide tijd) en geen zin. Oude dossiers met tekst in `event` laat je zoals ze zijn; nieuwe regels schrijf je in dit formaat.

Statussen: `new`, `waiting_for_context`, `planning`, `awaiting_evidence`, `plan_ready`, `plan_approved`, `building`, `build_failed`, `built`, `tested`, `manual_ok`, `review_fixing`, `ready_for_delivery`, `tweaking`, `delivered`, `research_done`, `closed_no_change`.

**Dossierbestanden.** Rapporten (`build-report.md`, `test-report.md`, `review-report.md`, `measure-report.md`) beschrijven de huidige ronde en beginnen met een overdrachtsblok; vorige rondes staan als `<rapport>-ronde-<N>.md`. Feedbackbestanden worden per `## Ronde N` ge-append. `tests/` bevat de scenario's (de suite) en `.last-suite.json` (de laatste suite-uitslag); `screenshots/` het bewijs. Per project (één map hoger): `test-instructions.md` (spiekbrief, met de live-status), `test-reference.md` (naslag) en `testkit.json`.
