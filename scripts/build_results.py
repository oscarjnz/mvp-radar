"""Cruza la votación oficial de la BBWAA con el pool de 2026 y con el top 5 del Radar.

Entrada: data/bbwaa_results_<año>.json (ingest_bbwaa_results.py), data/pool_2026.json, web/public/data/candidates*.json
Salida: web/public/data/results_<año>.json
Todo lo numérico sale de los datos. Los datos históricos (primera vez, récords) vienen de las notas que publica la BBWAA
en cada artículo y están copiados en FACTS con su fuente.
"""
import json
import sys
from datetime import datetime
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import norm  # noqa: E402

YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / 'data' / f'bbwaa_results_{YEAR}.json'
POOL = ROOT / 'data' / 'pool_2026.json'
WEB = ROOT / 'web' / 'public' / 'data'
OUT = WEB / f'results_{YEAR}.json'

ALIAS = {'pca': 'pete crow-armstrong'}

# Notas históricas de los artículos de la BBWAA (bbwaa.com/26-*), traducidas. Una afirmación por línea.
FACTS = {
    'all': [
        'Es la primera vez desde que existe el Cy Young (1956) que los dos MVP y los dos Cy Young salen por unanimidad en la misma temporada.',
        'Solo es la tercera vez que los MVP de ambas ligas son unánimes el mismo año (2023, 2024 y ahora 2026).',
        'Solo es la tercera vez que los Cy Young de ambas ligas son unánimes el mismo año (1968, 2022 y 2026).',
    ],
    'mvp_AL': [
        'Es el segundo MVP de los Astros en la Liga Americana y el tercero de la franquicia. José Altuve ganó en 2017 y Jeff Bagwell en 1994, en la Nacional.',
        'Es la unanimidad número 14 en la Liga Americana. Ohtani es el único con más de una (cuatro, dos en cada liga).',
        'Es apenas el segundo designado honrado con el premio. Ohtani fue sobre todo designado en sus cuatro temporadas ganadoras.',
        'Junior Caminero logró el mejor puesto de un jugador de los Rays en la historia de la votación. Tampa Bay nunca ha tenido un MVP en sus 29 temporadas.',
        'Alvarez, Caminero y Bobby Witt Jr. fueron los únicos nombrados en las 30 boletas.',
    ],
    'mvp_NL': [
        'Es la cuarta temporada seguida con un MVP unánime en la Liga Nacional (Acuña 2023, Ohtani 2024 y 2025, y Crow-Armstrong). Antes de 2023 nunca había pasado en la Nacional.',
        'Es el primer cachorro elegido por unanimidad y el noveno MVP de la historia de los Cubs, el primero en 10 años (Kris Bryant, 2016).',
        'Es el séptimo jardinero central en ganar el premio en la Nacional, después de Willie Mays, Dale Murphy, Willie McGee y Andrew McCutchen.',
        'Ohtani, segundo con 264 puntos, vio terminar su racha de MVP consecutivos en la Nacional (2024 y 2025).',
    ],
    'cy_AL': [
        'Es la unanimidad número 14 de un lanzador de la Liga Americana y la tercera de los Yankees, junto a Gerrit Cole (2023) y Ron Guidry (1978).',
        'Es el séptimo Cy Young de un lanzador de los Yankees, después de Turley, Ford, Lyle, Guidry, Clemens y Cole.',
        'Dylan Cease terminó segundo por segunda vez en su carrera (también en 2022 con los White Sox).',
        'Schlittler, Cease, Parker Messick y Drew Rasmussen fueron nombrados en las 30 boletas.',
    ],
    'cy_NL': [
        'Es la unanimidad número 17 de un lanzador de la Liga Nacional y la segunda seguida, después de Paul Skenes en 2025.',
        'Es el segundo lanzador de los Cerveceros que gana el Cy Young en la Nacional, después de Corbin Burnes (2021).',
        'Cristopher Sánchez fue segundo por segundo año consecutivo. Es apenas el quinto lanzador con dos subcampeonatos seguidos.',
        'Misiorowski, Sánchez y Chris Sale fueron nombrados en las 30 boletas.',
    ],
}


def iso(d):
    return datetime.strptime(d, '%B %d, %Y').strftime('%Y-%m-%d') if d else None


def find_player(pool, lg, name):
    n = norm(name)
    for L in (lg, 'AL' if lg == 'NL' else 'NL'):
        for role in ('hitters', 'pitchers'):
            for p in pool[L][role]:
                if norm(p['name']) == n:
                    return p, role
    return None, None


_cache = {}


def api_id(name):
    if name in _cache:
        return _cache[name]
    try:
        url = 'https://statsapi.mlb.com/api/v1/people/search?names=' + urllib.parse.quote(name)
        d = json.load(urllib.request.urlopen(url, timeout=20))
        pid = d['people'][0]['id'] if d.get('people') else None
    except Exception:
        pid = None
    _cache[name] = pid
    return pid


def stat_of(p, role, award):
    if p is None:
        return None
    if role == 'pitchers':
        return {'kind': 'pit', 'era': p['era'], 'ip': p['ip'], 'so': p['so'], 'w': p['w'], 'l': p['l'], 'fwar': p['fwar'], 'bwar': p['bwar']}
    return {'kind': 'hit', 'avg': p['avg'], 'obp': p['obp'], 'slg': p['slg'], 'hr': p['hr'], 'rbi': p['rbi'], 'sb': p['sb'],
            'wrcPlus': p['wrcPlus'], 'fwar': p['fwar'], 'bwar': p['bwar'], 'pos': p['pos']}


def match_pick(raw, rows):
    """Resuelve el apellido o apodo de una boleta (p. ej. 'Witt Jr.', 'PCA') al candidato de la votación."""
    r = ALIAS.get(norm(raw), norm(raw))
    hits = [x for x in rows if norm(x['name']) == r]
    if not hits:
        hits = [x for x in rows if norm(x['name']).endswith(' ' + r)]
    if not hits:
        last = r.split()[-1]
        hits = [x for x in rows if norm(x['name']).split()[-1] == last or norm(x['name']).endswith(last)]
    return hits[0] if len(hits) == 1 else None


def radar_ranks(award, lg):
    f = WEB / ('candidates.json' if award == 'mvp' else 'candidates_cy.json')
    c = json.load(open(f, encoding='utf8'))['leagues'][lg]
    return {norm(p['name']): p['rank'] for p in c['top5']}, {norm(p['name']): p['id'] for p in c['top5'] + c.get('bubble', [])}


def main():
    raw = json.load(open(RES, encoding='utf8'))
    pool = json.load(open(POOL, encoding='utf8'))
    out = {'year': YEAR, 'source': raw['source'], 'awards': {'mvp': {}, 'cy': {}}, 'facts': FACTS['all'], 'announced': {}}
    for key, a in raw['awards'].items():
        award, lg = a['award'], a['league']
        ranks, ids = radar_ranks(award, lg)
        rows = []
        for i, v in enumerate(a['votes']):
            p, role = find_player(pool, lg, v['name'])
            pid = p['id'] if p else ids.get(norm(v['name'])) or api_id(v['name'])
            pl = v['places']
            nz = [k + 1 for k, c in enumerate(pl) if c]
            rows.append({
                'rank': i + 1, 'id': pid, 'name': v['name'], 'team': v['team'], 'teamId': p['teamId'] if p else None,
                'places': pl, 'points': v['points'], 'pct': round(100 * v['points'] / a['maxPoints'], 1),
                'named': sum(pl), 'best': min(nz) if nz else None, 'worst': max(nz) if nz else None,
                'radarRank': ranks.get(norm(v['name'])), 'stat': stat_of(p, role, award),
            })
        ballots, bad = [], 0
        for b in a['ballots']:
            picks = []
            for s in b['picks']:
                m = match_pick(s, rows)
                bad += m is None
                picks.append({'raw': s, 'id': m['id'] if m else None, 'name': m['name'] if m else s})
            ballots.append({'writer': b['writer'], 'outlet': b['outlet'], 'chapter': b['chapter'], 'picks': picks})
        # Comparación con el top 5 que el Radar tenía antes de la votación
        top5 = [r for r in rows if r['rank'] <= 5]
        radar_in_top5 = [r for r in top5 if r['radarRank']]
        exact = sum(1 for r in top5 if r['radarRank'] == r['rank'])
        out['awards'][award][lg] = {
            'url': a['url'], 'date': iso(a['date']), 'headline': a['headline'], 'maxPoints': a['maxPoints'], 'places': a['places'],
            'winner': rows[0]['id'], 'unanimous': rows[0]['places'][0] == 30, 'rows': rows, 'ballots': ballots,
            'radar': {'top5Hit': len(radar_in_top5), 'exact': exact, 'winnerRadarRank': rows[0]['radarRank']},
            'facts': FACTS.get(key, []),
        }
        out['announced'][award] = iso(a['date'])
        print(f"{key}: filas {len(rows)}, boletas {len(ballots)}, picks sin resolver {bad}, radar top5 {len(radar_in_top5)}/5, orden exacto {exact}/5, sin id {[r['name'] for r in rows if not r['id']]}")
    OUT.write_text(json.dumps(out, ensure_ascii=False), encoding='utf8')
    print('guardado', OUT, round(OUT.stat().st_size / 1024), 'KB')


if __name__ == '__main__':
    main()
