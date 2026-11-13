"""Descarga los resultados oficiales de la BBWAA (tablas de votación y boletas individuales) y los guarda como JSON.

Fuente: https://bbwaa.com/26-al-mvp/, 26-nl-mvp, 26-al-cy, 26-nl-cy (HTML estático, se lee con urllib).
Salida: data/bbwaa_results_<año>.json
Uso: python ingest_bbwaa_results.py [año]   (por defecto 2026; la URL usa los dos últimos dígitos)
"""
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
YY = str(YEAR)[2:]
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / f'bbwaa_results_{YEAR}.json'

PAGES = {
    ('mvp', 'AL'): f'https://bbwaa.com/{YY}-al-mvp/',
    ('mvp', 'NL'): f'https://bbwaa.com/{YY}-nl-mvp/',
    ('cy', 'AL'): f'https://bbwaa.com/{YY}-al-cy/',
    ('cy', 'NL'): f'https://bbwaa.com/{YY}-nl-cy/',
}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=40).read().decode('utf8', 'ignore')


def clean(s):
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).replace('\xa0', ' ').strip()


def tables(h):
    out = []
    for t in re.findall(r'(?s)<table.*?</table>', h):
        rows = []
        for r in re.findall(r'(?s)<tr.*?</tr>', t):
            cells = [clean(c) for c in re.findall(r'(?s)<t[dh][^>]*>(.*?)</t[dh]>', r)]
            if cells:
                rows.append(cells)
        out.append(rows)
    return out


def num(x):
    x = x.strip()
    return int(x) if x.isdigit() else 0


def parse_votes(rows, places):
    res = []
    for r in rows[1:]:
        if len(r) < places + 2:
            continue
        name, team = (r[0].split(',', 1) + [''])[:2]
        res.append({
            'name': name.strip(),
            'team': team.strip(),
            'places': [num(c) for c in r[1:1 + places]],
            'points': num(r[1 + places]),
        })
    return res


def parse_ballots(rows, places):
    res = []
    for r in rows[1:]:
        if len(r) < 3 + places:
            continue
        res.append({'writer': r[0], 'outlet': r[1], 'chapter': r[2], 'picks': r[3:3 + places]})
    return res


def article_text(h):
    m = re.search(r'(?s)<article.*?</article>', h) or re.search(r'(?s)<main.*?</main>', h)
    body = m.group(0) if m else h
    paras = [clean(p) for p in re.findall(r'(?s)<p[^>]*>(.*?)</p>', body)]
    return [p for p in paras if len(p) > 40]


def main():
    result = {'year': YEAR, 'source': 'BBWAA (bbwaa.com)', 'awards': {}}
    for (award, lg), url in PAGES.items():
        h = get(url)
        tb = tables(h)
        places = 10 if award == 'mvp' else 5
        votes = next((t for t in tb if t and t[0] and t[0][0] == '' and len(t[0]) >= places + 2), None)
        ballots = next((t for t in tb if t and t[0] and t[0][0] == 'Name'), None)
        if not votes:
            raise SystemExit(f'No se encontró la tabla de votos en {url}')
        v = parse_votes(votes, places)
        if not ballots:
            # El MVP publica las boletas en una página aparte; se descubre el enlace en vez de armarlo a mano.
            link = re.search(r'<a [^>]*href="([^"]+)"[^>]*>[^<]*ballots[^<]*</a>', h, re.I)
            if link:
                bt = tables(get(link.group(1)))
                ballots = next((t for t in bt if t and t[0] and t[0][0] == 'Name'), None)
        b = parse_ballots(ballots, places) if ballots else []
        title = clean(re.search(r'(?s)<title>(.*?)</title>', h).group(1)).replace(' - BBWAA', '')
        start = h.find('entry-title')
        date = re.search(r'(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}', h[start:])
        key = f'{award}_{lg}'
        result['awards'][key] = {
            'award': award,
            'league': lg,
            'url': url,
            'headline': title,
            'date': date.group(0) if date else None,
            'maxPoints': 30 * (14 if award == 'mvp' else 7),
            'places': places,
            'votes': v,
            'ballots': b,
            'notes': article_text(h)[:12],
        }
        print(key, 'candidatos:', len(v), 'boletas:', len(b), 'ganador:', v[0]['name'], v[0]['points'])
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf8')
    print('guardado', OUT)


if __name__ == '__main__':
    main()
