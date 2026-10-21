# Sim-modus — naslag bij SKILL.md

De sim-modus draait de pipeline tegen een wegwerp-demoshop met nep-tickets, zonder ooit GitLab te raken. Hij
staat aan als `tt-env.sh` `sim=1` meldt (env var `TICKET_TEAM_SIM=1`, gezet door `sim/start.sh`). Alles wat
hieronder niet genoemd wordt, werkt precies als in een echte run — dat is het punt van de simulatie.

**Nooit GitLab.** In de sim-modus draai je geen enkel `glab`-commando en geef je geen agent een opdracht waarin
GitLab voorkomt. In de sim-terminal is `glab` een stub die elke aanroep logt (`<TT_HOME>/glab-calls.log`) en faalt:
zie je zo'n fout, dan is er een sim-vervanging vergeten — meld dat als bevinding. `origin` is een lokale bare repo.

| Stap (echte run) | In de sim-modus |
|---|---|
| Preflight 1: ticket-URL | Het argument is `sim:<project>/<id>` (bv. `sim:ttsim/101`). Ticket-bron = `sim/<project>`, bron-project-key = `sim-<project>`, ticket-ID = `<id>`. Bestaat `<TT_HOME>/fixtures/<project>/<id>.md` niet: meld dat en stop. |
| Preflight 3: `glab auth status` | Overslaan. |
| Preflight 4-5: repo-project vs. bron | Overslaan; de repo is de demoshop (`git rev-parse --show-toplevel`). Controleer wel dat `origin` een lokaal pad is (`git remote get-url origin` zonder host); zo niet: stop. |
| Stap 2: remote-branchcheck | `git ls-remote` tegen de lokale origin werkt gewoon. |
| Live-status | Altijd `pre-live`, zonder vraag (`project_live: false`). |
| Intake | Geef de intake het fixture-pad mee: "SIM-MODUS: lees het ticket uit `<pad naar fixture>`; geen glab." `ticket_url` wordt `sim:<project>/<id>`. |
| Planner | Voeg toe: "SIM-MODUS: geen glab; GitLab-context bestaat niet." |
| Elke werkcheck (routekeuze, en na hervatten bij branch-guard of map-guard) | `git ls-remote --heads origin "*<id>-*"` wel, `glab mr list` niet. |
| Oplevering stap 4 | `git push -u origin <branch>` naar de lokale origin. Geen `glab mr create`, geen `glab api`: schrijf `WORK_DIR/mr-dryrun.md` met de titel, de beschrijving (`mr-description.md`) en de testcomment (`mr-test-comment.md`) zoals ze naar GitLab zouden gaan, en zet `mr_url` op `sim://<project>/<branch>`. Meld "MR (dry-run) — niets naar GitLab". |
| Retrospective | Normaal, maar alleen in `<TT_HOME>` (de sim-map); de kop vermeldt "sim". |

De rest — worktrees, de URL-lock, de serveer-check, de DB-claim, de agents, de browser — draait echt, op de
demoshop. Dat is wat de simulatie test.
