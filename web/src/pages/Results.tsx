import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useResults } from '../lib/data'
import { AWARDS, useAward } from '../lib/award'
import { leagueName, avatar, teamLogo } from '../lib/format'
import type { ResultBallot, ResultLeague, ResultRow, ResultsData } from '../lib/types'
import { DataTable, ErrorBox, Face, Loading, NameLink, Section, Tabs } from '../components/ui'
import { P } from '../components/Term'

type LG = 'AL' | 'NL'
const KINDS: { id: 'mvp' | 'cy'; label: string }[] = [
  { id: 'mvp', label: 'MVP' },
  { id: 'cy', label: 'Cy Young' },
]

const dayEs = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString('es', { day: 'numeric', month: 'long' })

function statText(r: ResultRow) {
  const s = r.stat
  if (!s) return null
  if (s.kind === 'pit') return `${s.era} ERA · ${s.so} K · ${s.ip} IP · ${s.fwar} fWAR`
  return `${s.avg}/${s.obp}/${s.slg} · ${s.hr} HR · ${s.wrcPlus} wRC+ · ${s.fwar} fWAR`
}

function WinnerCard({ award, lg, a }: { award: 'mvp' | 'cy'; lg: LG; a: ResultLeague }) {
  const w = a.rows[0]
  const first = w.places[0]
  return (
    <div className="card" style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
      <Face id={w.id} name={w.name} width={84} color="var(--s1)" />
      <div style={{ minWidth: 0 }}>
        <div className="eyebrow" style={{ marginBottom: 4 }}>{AWARDS[award].full} {lg === 'AL' ? 'Liga Americana' : 'Liga Nacional'}</div>
        <h3 style={{ margin: 0 }}><NameLink id={w.id} name={w.name} /></h3>
        <div className="small muted" style={{ margin: '2px 0 8px' }}>{w.team}</div>
        <span className="chip good">{first} de {a.ballots.length || 30} primeros lugares</span>
        <div className="statline"><span><b>{w.points}</b> de {a.maxPoints} puntos</span></div>
        {statText(w) ? <div className="small muted" style={{ marginTop: 6 }}>{statText(w)}</div> : null}
      </div>
    </div>
  )
}

function PointsBar({ pct, rank }: { pct: number; rank: number }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 120 }}>
      <div style={{ flex: 1, height: 8, background: 'var(--surface-2)', borderRadius: 4, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: rank === 1 ? 'var(--s1)' : 'var(--s3)' }} />
      </div>
      <span className="small" style={{ fontVariantNumeric: 'tabular-nums', width: 44, textAlign: 'right' }}>{pct}%</span>
    </div>
  )
}

function PlayerCell({ r }: { r: ResultRow }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
      {r.id ? <img className="avatar" src={avatar(r.id, 28)} alt="" width={28} height={28} loading="lazy" /> : null}
      <b><NameLink id={r.id} name={r.name} /></b>
    </span>
  )
}

function VoteTable({ a, top }: { a: ResultLeague; top: number }) {
  const [all, setAll] = useState(false)
  const rows = all ? a.rows : a.rows.slice(0, top)
  return (
    <>
      <DataTable
        caption="Votación completa"
        left={[1, 2]}
        head={['Puesto', 'Jugador', 'Equipo', '1.º', '2.º', '3.º', 'Puntos', 'Del máximo', 'Boletas']}
        rows={rows.map((r) => [
          r.rank,
          <PlayerCell key="p" r={r} />,
          <span key="t" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>{r.teamId ? <img src={teamLogo(r.teamId)} alt="" width={16} height={16} /> : null}{r.team}</span>,
          r.places[0] || '',
          r.places[1] || '',
          r.places[2] || '',
          <b key="pts">{r.points}</b>,
          <PointsBar key="b" pct={r.pct} rank={r.rank} />,
          `${r.named}/30`,
        ])}
      />
      {a.rows.length > top ? (
        <p style={{ marginTop: 8 }}><button className="btn" onClick={() => setAll(!all)}>{all ? 'Ver menos' : `Ver los ${a.rows.length} jugadores con votos`}</button></p>
      ) : null}
    </>
  )
}

function RadarCompare({ a }: { a: ResultLeague }) {
  const top = a.rows.slice(0, 5)
  return (
    <>
      <DataTable
        caption="Radar contra la votación"
        left={[1]}
        head={['Votación', 'Jugador', 'Radar antes de la votación', 'Diferencia']}
        rows={top.map((r) => {
          const d = r.radarRank ? r.radarRank - r.rank : null
          return [
            r.rank,
            <PlayerCell key="p" r={r} />,
            r.radarRank ? `${r.radarRank}.º` : 'Fuera del top 5',
            d === null ? <span key="d" className="chip bad">No estaba</span> : d === 0 ? <span key="d" className="chip good">Exacto</span> : <span key="d" className="chip">{d > 0 ? `Radar lo puso ${d} ${d === 1 ? 'puesto' : 'puestos'} más abajo` : `Radar lo puso ${-d} ${-d === 1 ? 'puesto' : 'puestos'} más arriba`}</span>,
          ]
        })}
      />
      <p className="small muted" style={{ marginTop: 8 }}>Top 5 del Radar presente en el top 5 oficial: <b>{a.radar.top5Hit}/5</b>. Orden exacto: <b>{a.radar.exact}/5</b>.</p>
    </>
  )
}

function Ballots({ a }: { a: ResultLeague }) {
  const [q, setQ] = useState('')
  const [focus, setFocus] = useState('')
  const rows = a.rows.slice(0, 10)
  const list = useMemo(() => {
    const t = q.trim().toLowerCase()
    return a.ballots.filter((b) => !t || `${b.writer} ${b.outlet} ${b.chapter}`.toLowerCase().includes(t))
  }, [a, q])
  const place = (b: ResultBallot) => {
    if (!focus) return null
    const i = b.picks.findIndex((p) => p.name === focus)
    return i < 0 ? 'Sin voto' : `${i + 1}.º`
  }
  if (!a.ballots.length) return <P>La BBWAA todavía no publicó las boletas individuales de esta liga.</P>
  return (
    <>
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 10 }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar votante, medio o ciudad" aria-label="Buscar votante" style={{ flex: '1 1 220px', padding: '8px 12px', borderRadius: 10, border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--ink)', font: 'inherit' }} />
        <select value={focus} onChange={(e) => setFocus(e.target.value)} aria-label="Ver el puesto de un jugador" style={{ flex: '1 1 200px', padding: '8px 12px', borderRadius: 10, border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--ink)', font: 'inherit' }}>
          <option value="">Ver el puesto de un jugador</option>
          {rows.map((r) => <option key={r.name} value={r.name}>{r.name}</option>)}
        </select>
      </div>
      <DataTable
        caption="Boletas individuales"
        left={[1, 2, focus ? 4 : 3]}
        head={['Votante', 'Medio', 'Ciudad', ...(focus ? ['Puesto'] : []), 'Boleta']}
        rows={list.map((b) => [
          b.writer,
          b.outlet,
          b.chapter,
          ...(focus ? [<b key="f">{place(b)}</b>] : []),
          <span key="pk" className="small">{b.picks.map((p, i) => <span key={i} style={{ marginRight: 8, whiteSpace: 'nowrap', fontWeight: p.name === focus ? 800 : 400 }}>{i + 1}. {p.raw}</span>)}</span>,
        ])}
      />
      <p className="small muted" style={{ marginTop: 8 }}>{list.length} de {a.ballots.length} boletas. Cada ciudad de la liga tiene dos votantes.</p>
    </>
  )
}

function Body({ d }: { d: ResultsData }) {
  const { award, setAward } = useAward()
  const [lg, setLg] = useState<LG>('AL')
  const lgs: LG[] = ['AL', 'NL']
  const all = [
    ['mvp', 'AL'], ['mvp', 'NL'], ['cy', 'AL'], ['cy', 'NL'],
  ] as const
  const hit = all.reduce((s, [k, l]) => s + d.awards[k][l].radar.top5Hit, 0)
  const exact = all.reduce((s, [k, l]) => s + d.awards[k][l].radar.exact, 0)
  const winnersRadar = all.filter(([k, l]) => d.awards[k][l].radar.winnerRadarRank === 1).length
  const cur = d.awards[award]
  return (
    <div className="wrap">
      <header className="hero">
        <div className="eyebrow">Resultado oficial · BBWAA · {dayEs(d.announced.cy)} y {dayEs(d.announced.mvp)} de {d.year}</div>
        <h1>Los cuatro premios fueron <span>unánimes</span></h1>
        <P className="lede">Yordan Alvarez y Pete Crow-Armstrong ganaron el MVP, y Cam Schlittler y Jacob Misiorowski el Cy Young, con los 30 votos de primer lugar cada uno. Desde que existe el Cy Young, en 1956, nunca habían salido los cuatro premios por unanimidad en la misma temporada.</P>
        <div className="grid g2" style={{ marginTop: 18 }}>
          {all.map(([k, l]) => <WinnerCard key={k + l} award={k} lg={l} a={d.awards[k][l]} />)}
        </div>
        <div className="stat-tiles">
          <div className="tile"><div className="v">4/4</div><div className="l">premios con los 30 votos de primer lugar</div></div>
          <div className="tile"><div className="v">{winnersRadar}/4</div><div className="l">ganadores que el Radar tenía en el puesto 1</div></div>
          <div className="tile"><div className="v">{hit}/20</div><div className="l">nombres del top 5 del Radar que entraron al top 5 oficial</div></div>
          <div className="tile"><div className="v">{exact}/20</div><div className="l">puestos exactos del top 5 acertados por el Radar</div></div>
        </div>
      </header>

      <Section title="Cómo lo lograron" eyebrow="Lo que dicen los números del premio">
        <div className="grid g2" style={{ gap: 16 }}>
          <div className="card">
            <h3>Los cuatro a la vez</h3>
            <ul className="plain">{d.facts.map((f) => <li key={f}>{f}</li>)}</ul>
          </div>
          {all.map(([k, l]) => {
            const a = d.awards[k][l]
            return (
              <div className="card" key={k + l}>
                <h3>{AWARDS[k].full} {l === 'AL' ? 'Liga Americana' : 'Liga Nacional'}, {a.rows[0].name}</h3>
                <ul className="plain">{a.facts.map((f) => <li key={f}>{f}</li>)}</ul>
              </div>
            )
          })}
        </div>
      </Section>

      <Section title="La votación completa" eyebrow="Boletas de la BBWAA, enviadas antes de la postemporada" lede={`Dos votantes por ciudad de cada liga. El MVP reparte 14 puntos al primer lugar y baja hasta 1 en el décimo. El Cy Young reparte 7, 4, 3, 2 y 1 a los cinco primeros.`}>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center', marginBottom: 14 }}>
          <Tabs value={award} onChange={(v) => setAward(v)} options={KINDS} />
          <Tabs value={lg} onChange={setLg} options={lgs.map((x) => ({ id: x, label: leagueName(x) }))} />
          <a className="small" href={cur[lg].url} target="_blank" rel="noreferrer">Fuente: BBWAA</a>
        </div>
        <VoteTable a={cur[lg]} top={award === 'mvp' ? 10 : 5} />
      </Section>

      <Section title="El Radar contra la votación" eyebrow="¿Qué tan bien se veía venir?" lede="El top 5 del Radar se publicó antes del cierre de la votación y se armó con WAR, rendimiento y contexto, sin conocer las boletas. Esta es la comparación puesto por puesto.">
        <div className="grid g2">
          {lgs.map((x) => (
            <div key={x}>
              <h3 style={{ marginBottom: 10 }}>{AWARDS[award].full}, {leagueName(x)}</h3>
              <RadarCompare a={cur[x]} />
            </div>
          ))}
        </div>
        {(() => {
          const out = lgs.flatMap((x) => cur[x].rows.slice(0, 5).filter((r) => !r.radarRank).map((r) => `${r.name} (${r.rank}.º en la votación de la ${leagueName(x)})`))
          return out.length ? <P style={{ marginTop: 14 }}>Entraron al top 5 oficial sin estar en el top 5 del Radar: {out.join(', ')}.</P> : <P style={{ marginTop: 14 }}>Los cinco finalistas de cada liga ya estaban en el top 5 del Radar.</P>
        })()}
      </Section>

      <Section title="Las boletas, una por una" eyebrow="Quién votó y cómo" lede="Cada votante ordena a sus favoritos. Aquí puedes ver cómo ordenó cada uno y dónde puso a un jugador en particular.">
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 14 }}>
          <Tabs value={award} onChange={(v) => setAward(v)} options={KINDS} />
          <Tabs value={lg} onChange={setLg} options={lgs.map((x) => ({ id: x, label: leagueName(x) }))} />
        </div>
        <Ballots key={`${award}${lg}`} a={cur[lg]} />
      </Section>

      <Section>
        <p className="small muted">Fuente de los resultados: <a href="https://bbwaa.com" target="_blank" rel="noreferrer">Baseball Writers' Association of America</a>. Las notas históricas son traducción propia de los artículos oficiales de cada premio. <Link to="/metodologia">Cómo se arma este portal</Link>.</p>
      </Section>
    </div>
  )
}

export default function Results() {
  const r = useResults()
  if (r.error) return <div className="wrap"><ErrorBox msg={r.error} /></div>
  if (!r.data) return <div className="wrap"><Loading h={400} /></div>
  return <Body d={r.data} />
}
