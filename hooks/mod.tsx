import type { Register } from 'claude-code'

// De ticket-team-mod. Vier dingen, alle zonder modelbeurt:
// 1. Balk boven de prompt, alleen in terminals die aan een ticket gekoppeld zijn, in gekleurde labels: waar deze
//    terminal werkt en waar de gedeelde URL nu naar wijst (vhost = waarheid, lock = intentie; spreken ze elkaar
//    tegen, dan wordt het label rood), plus test en DB-claim.
// 2. Harde regels op Bash, alleen in terminals die aan een ticket gekoppeld zijn (sessions/<id>.json):
//    geen magebox stop/restart, geen kale magebox start (alleen via url-switch.sh), geen glab in de sim-modus.
// 3. /tt — overzicht en URL-wissel via scripts/tt-cmd.py: direct, ook terwijl Claude bezig is, 0 tokens.
// 4. Een melding als een ticket-terminal op de gebruiker wacht (checkpoint of vraag).

const EVERY_MS = 5000

type EnvInfo = {
  folder: string
  main: string
  env_name: string | null
  hosts: string[]
  served_root: string | null
  served_branch: string | null
}
type LockEntry = {
  ticket: string
  folder?: string
  branch?: string
  since?: string
  active?: boolean
  terminal_open?: boolean
} | null
type Lock = { holder: LockEntry; test: LockEntry; db: LockEntry }

const WAITING: Record<string, string> = {
  plan_ready: 'plan wacht op je beoordeling',
  awaiting_evidence: 'wacht op bewijs van jou',
  tested: 'handmatige test (checkpoint 2)',
  ready_for_delivery: 'oplevering bevestigen',
  build_failed: 'bouw geblokkeerd — jouw keuze nodig',
  waiting_for_context: 'gepauzeerd: wacht op de klant',
  delivered: 'klaar — opgeleverd',
  research_done: 'klaar — onderzoek af',
  closed_no_change: 'klaar — afgesloten zonder bouw',
}

const base = (path: string | null | undefined) => (path ? path.split('/').pop() : '?')
const ticketId = (key: string) => '#' + key.split('#').pop()
const clock = (iso?: string) => (iso ? iso.slice(11, 16) : '?')

let lastNotified = ''

// Schrijft dit commando met de hand in de gedeelde database? Geeft een korte reden terug, of null.
// Leesqueries (SELECT, SHOW, DESCRIBE, EXPLAIN, WITH) mogen; elk statement na een ";" wordt apart bekeken.
function databaseWrite(command: string): string | null {
  if (/\bmagebox\s+db\s+(drop|reset|import|create)\b/.test(command)) return 'magebox db drop/reset/import/create'
  const query = command.match(/\bdb:query\s+(?:-\S+\s+)*(["'])([\s\S]*?)\1/)
  if (query) {
    const statements = query[2].split(';').map((s) => s.trim()).filter(Boolean)
    const bad = statements.find((s) => !/^(select|show|describe|desc|explain|with)\b/i.test(s))
    return bad ? `db:query met "${bad.slice(0, 40)}"` : null
  }
  if (/\bmysql\b[\s\S]*\s-e\s/.test(command) &&
      /\b(insert|update|delete|drop|truncate|alter|create|replace|grant|rename)\b/i.test(command)) {
    return 'mysql -e met een schrijvend statement'
  }
  return null
}

// Wat de balk toont; de timer werkt het bij, de ui.render-hook tekent het.
type Tone = 'here' | 'other' | 'free' | 'wrong'
type Band = { folder: string; url: string; tone: Tone; test: string | null; db: string | null }
let band: Band | null = null

// Gezet als de URL wegging terwijl het ticket van deze terminal test: de map waar hij nu naar wijst.
// Zolang dit staat, weigert de mod elke tool-call van subagents (de tester), zodat die direct stopt.
let urlLostDuringTest: string | null = null

async function home($: any): Promise<string> {
  return (await $.env.get('TICKET_TEAM_HOME')) ?? `${await $.env.get('HOME')}/.claude/ticket-work`
}

// Het dossier van het ticket dat in deze terminal draait, of null (dan is dit geen ticket-terminal).
async function linkedState($: any): Promise<{ id: string; key: string; status: string } | null> {
  try {
    const link = JSON.parse(await $.fs.read(`${await home($)}/sessions/${await $.session.id()}.json`))
    const state = JSON.parse(await $.fs.read(`${link.dossier}/state.json`))
    const project = String(link.dossier).split('/').slice(-2, -1)[0]
    return { id: String(state.ticket_id), key: `${project}#${state.ticket_id}`, status: String(state.status) }
  } catch {
    return null
  }
}

// "Deze terminal leeft nog": de lock gebruikt dit om een hard afgesloten terminal te herkennen.
async function heartbeat($: any, key: string): Promise<void> {
  await $.fs.write(`${await home($)}/heartbeats/${await $.session.id()}.json`, JSON.stringify({ ticket: key }))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'tt',
      description: 'ticket-team: wie heeft de lokale URL, welke tickets lopen — en wisselen (/tt 795, /tt base)',
      argumentHint: '[<ticket-id> | base] [--force]',
      immediate: true,
    })

    const tick = async () => {
      try {
        const mine = await linkedState($)
        let next_: Band | null = null
        // Geen ticket in deze sessie: geen balk, ook niet in een magebox-project (dan is het ruis)
        let info: EnvInfo | null = null
        if (mine) {
          await heartbeat($, mine.key)
          const run = await $.process.run(
            ['python3', '-I', `${$.plugin.root}/scripts/env-info.py`, await $.session.cwd(), '--quick'],
            { timeoutMs: 4000 },
          )
          info = JSON.parse(run.stdout) as EnvInfo
        }
        if (mine && info && info.env_name && info.hosts.length) {
          let lock: Lock = { holder: null, test: null, db: null }
          try {
            // via het script: aangevuld met dossierstatus, lopende test en of de terminal van de houder nog leeft
            const status = await $.process.run(
              ['python3', '-I', `${$.plugin.root}/scripts/env-lock.py`, 'status', info.env_name],
              { timeoutMs: 4000 },
            )
            lock = JSON.parse(status.stdout) as Lock
          } catch {
            // geen lock leesbaar: niemand heeft de URL geclaimd
          }
          const served = info.served_root
          const holder = lock.holder
          let url: string
          let tone: Tone
          if (!served) {
            url = 'URL · magebox gestopt'
            tone = 'wrong'
          } else if (holder && holder.folder !== served) {
            url = `URL ${base(served)} ≠ lock ${ticketId(holder.ticket)}`
            tone = 'wrong'
          } else if (served === info.folder && (!holder || !mine || holder.ticket === mine.key)) {
            // 👁 = de browser toont nu de code van deze terminal
            url = `URL → ${base(served)} 👁${holder ? ' · ' + ticketId(holder.ticket) : ''}`
            tone = 'here'
          } else if (holder) {
            const closed = holder.terminal_open === false ? ' · terminal dicht' : ''
            url = `URL → ${base(served)} · ${ticketId(holder.ticket)} · ${clock(holder.since)}${closed}`
            tone = 'other'
          } else if (served === info.main) {
            url = `URL → ${base(served)} · vrij`
            tone = 'free'
          } else {
            url = `URL → ${base(served)} · vrij`
            tone = 'other'
          }
          next_ = {
            folder: base(info.folder) ?? '?',
            url,
            tone,
            test: lock.test && lock.test.active ? ticketId(lock.test.ticket) : null,
            // de DB-claim alleen in de terminal van het ticket dat hem heeft; elders meldt de orchestrator het
            // pas als hij zelf een DB-rakend ticket wil bouwen
            db: lock.db && mine && lock.db.ticket === mine.key ? ticketId(lock.db.ticket) : null,
          }

          // Test van dít ticket loopt, maar de URL wijst niet (meer) naar deze map → tester stoppen.
          const testingHere = mine && lock.test && ticketId(lock.test.ticket) === `#${mine.id}`
          const lost = testingHere && served !== info.folder ? base(served) ?? '?' : null
          if (lost && !urlLostDuringTest) {
            void $.ui.notify(`URL wees ineens naar ${lost} — de test stopt en telt niet`, {
              title: `Ticket #${mine!.id}: test onderbroken`,
            })
          }
          urlLostDuringTest = lost
        } else {
          urlLostDuringTest = null
        }
        if (JSON.stringify(next_) !== JSON.stringify(band)) {
          band = next_
          $.ui.invalidate('ui.render')
        }
      } catch {
        // tekenen is een gemak, geen voorwaarde: bij een fout blijft de vorige stand staan
      }
    }
    void tick()
    $.clock.every(EVERY_MS, () => void tick())
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (!band || e.props.hasSurvey) return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const url: Record<Tone, { backgroundColor?: string; color?: string; bold?: boolean }> = {
      here: { backgroundColor: 'success', color: 'inverseText', bold: true },
      other: { backgroundColor: 'warning', color: 'inverseText', bold: true },
      free: { color: 'subtle' },
      wrong: { backgroundColor: 'error', color: 'inverseText', bold: true },
    }
    return (
      <Box>
        <Text color="claude" bold>
          {' '}
          {band.folder}{' '}
        </Text>
        <Text> </Text>
        <Text {...url[band.tone]}> {band.url} </Text>
        {band.test && <Text> </Text>}
        {band.test && (
          <Text backgroundColor="permission" color="inverseText" bold>
            {' '}TEST {band.test}{' '}
          </Text>
        )}
        {band.db && <Text color="merged">{'  '}DB {band.db}</Text>}
      </Box>
    )
  })

  on('command.run', { command: 'tt' }, async ($, e) => {
    const args = e.args.trim().split(/\s+/).filter(Boolean)
    const run = await $.process.run(
      ['python3', '-I', `${$.plugin.root}/scripts/tt-cmd.py`, await $.session.cwd(), ...args],
      { timeoutMs: 120000 },
    )
    return { text: (run.stdout || run.stderr || 'Geen uitvoer.').trimEnd() }
  })

  // De URL ging weg tijdens de test van dit ticket: elke verdere stap van de tester meet andermans code.
  on('tool.call', async ($, e, next) => {
    if (!urlLostDuringTest || !(e as any).agentId) return next(e)
    return {
      deny:
        `ticket-team: STOP — de gedeelde URL wijst niet meer naar de ticketmap maar naar ${urlLostDuringTest}. ` +
        'Elke verdere meting test andermans code. Doe niets meer; eindig direct met ' +
        `"VERDICT: FAILED URL tijdens test gewisseld (${urlLostDuringTest})".`,
    }
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const command = String((e as any).command ?? '')
    // Een veiligheidsmaatregel (2FA) wegnemen of omzeilen, ook "slim" met een eigen secret, is nooit aan een agent.
    const securityBypass =
      /tfa:google:set-secret|security:tfa:(google|duo|u2f|authy)|module:disable[^;&|]*TwoFactorAuth|config:set[^;&|]*twofactorauth/i
    // Tekst in een heredoc (een rapport of retro dat het commando noemt) is geen uitvoering.
    const executed = command.replace(/<<-?\s*['"]?(\w+)['"]?[\s\S]*?\n\s*\1\b/g, '')
    const dbWrite = databaseWrite(executed)
    if (!/\b(magebox|glab)\b/.test(command) && !securityBypass.test(executed) && !dbWrite) return next(e)
    if (!(await linkedState($))) return next(e)

    if (dbWrite) {
      return {
        deny:
          `ticket-team: de database is gedeeld en agents lezen hem alleen (${dbWrite}). Gebruik ` +
          'n98-magerun2 db:query "SELECT …" (of SHOW, DESCRIBE, EXPLAIN). Data hoort in een data patch, testdata via ' +
          'n98-magerun2/bin/magento of de admin; moet er echt iets met de hand in de database, leg het dan aan de gebruiker voor.',
      }
    }

    if (securityBypass.test(executed)) {
      return {
        deny:
          'ticket-team: tweefactorauthenticatie is een veiligheidsmaatregel — niet uitzetten, niet omzeilen, ook niet met ' +
          'een eigen secret voor een testaccount. Markeer de admin-checks als HANDMATIG met de reden; de gebruiker regelt ' +
          'toegang of test zelf.',
      }
    }

    if (/\bmagebox\s+(stop|restart)\b/.test(command)) {
      return {
        deny:
          'ticket-team: magebox stop/restart is niet toegestaan in een ticket-terminal — stop haalt de vhost van het hele ' +
          'project weg, uit welke map ook (ijzeren regel 9). Start of herstel via url-switch.sh <map>.',
      }
    }
    if (/\bmagebox\s+start\b/.test(command)) {
      return {
        deny:
          'ticket-team: een kale magebox start verlegt de gedeelde URL zonder lock en zonder check. Gebruik ' +
          'bash <SCRIPTS>/url-switch.sh <map>, en alleen na een ja van de gebruiker als de URL van een ander ticket is.',
      }
    }
    if ((await $.env.get('TICKET_TEAM_SIM')) === '1' && /(^|[\s;&|(`])glab(\s|$)/.test(command)) {
      return { deny: 'ticket-team (sim-modus): glab is uitgeschakeld — er gaat nooit iets naar GitLab. Zie sim.md.' }
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    const ticket = await linkedState($)
    if (ticket) {
      const question = String((e as any).questions?.[0]?.question ?? 'er is een vraag voor je')
      void $.ui.notify(question.slice(0, 120), { title: `Ticket #${ticket.id} wacht op jou` })
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('turn.complete', async ($, e, next) => {
    const done = await next(e)
    if (e.agentId) return done
    const ticket = await linkedState($)
    if (ticket && WAITING[ticket.status] && lastNotified !== `${ticket.id}:${ticket.status}`) {
      lastNotified = `${ticket.id}:${ticket.status}`
      void $.ui.notify(WAITING[ticket.status], { title: `Ticket #${ticket.id}` })
    }
    return done
  }).catch(($, e, next) => next(e))
}
