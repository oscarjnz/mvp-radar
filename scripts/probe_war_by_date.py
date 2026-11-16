"""Sonda: averigua si la MLB Stats API expone WAR (grupo sabermetrics) y standings por fecha.
Decide si un backtest a mitad de temporada es posible. Sin llave, solo urllib.
Uso: python scripts/probe_war_by_date.py
Imprime un renglon por hecho: sabermetricsDateRange, standingsByDate, seasonsEndpoint.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://statsapi.mlb.com/api/v1"
UA = {"User-Agent": "Mozilla/5.0 (baseball-lab personal research)"}
JUDGE = 592450
SKUBAL = 669373
SEASON = 2025
EARLY = "2025-06-01"
LATE = "2025-09-28"
START = "2025-03-01"


def get(path, params):
    url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            raw = urllib.request.urlopen(req, timeout=60).read().decode("utf-8-sig", "replace")
            return url, 200, json.loads(raw)
        except urllib.error.HTTPError as exc:
            return url, exc.code, None  # error definitivo del servidor, no se reintenta
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 * (i + 1))
    return url, 0, str(last)


def war_of(payload, pid):
    """WAR del jugador pid en la respuesta de stats, o None si no aparece."""
    if not isinstance(payload, dict):
        return None
    for block in payload.get("stats", []):
        for sp in block.get("splits", []):
            if sp.get("player", {}).get("id") == pid:
                stat = sp.get("stat", {})
                if "war" in stat:
                    try:
                        return float(stat["war"])
                    except (TypeError, ValueError):
                        return None
    return None


def war_probe(label, stats, group, pid):
    """Pide WAR con startDate=START y endDate=EARLY / LATE. Devuelve (corto, largo)."""
    out = {}
    for tag, end in (("early", EARLY), ("late", LATE)):
        params = {
            "stats": stats,
            "group": group,
            "season": SEASON,
            "sportIds": 1,
            "playerPool": "all",
            "limit": 2000,
            "gameType": "R",
            "startDate": START,
            "endDate": end,
        }
        url, code, payload = get("stats", params)
        out[tag] = war_of(payload, pid)
        print(f"  [{label}] {tag} end={end} http={code} war={out[tag]}")
    return out["early"], out["late"]


def verdict(early, late):
    # estricto: 0 < WAR(corto) < WAR(largo)
    return early is not None and late is not None and 0 < early < late


def main():
    print("== WAR por rango de fechas (Judge hitting 592450, Skubal pitching 669373) ==")
    combos = [
        ("sabermetrics", "hitting", JUDGE),
        ("sabermetrics", "pitching", SKUBAL),
        ("byDateRange", "sabermetrics", JUDGE),
        ("byDateRange", "hitting", JUDGE),
        ("season", "sabermetrics", JUDGE),
    ]
    working = []
    for stats, group, pid in combos:
        e, l = war_probe(f"stats={stats} group={group}", stats, group, pid)
        if verdict(e, l):
            working.append(f"stats={stats} group={group}")
    sab_ok = bool(working)

    print("== standings por fecha ==")
    url, code, payload = get("standings", {"leagueId": "103,104", "season": SEASON, "date": EARLY})
    url2, code2, payload2 = get("standings", {"leagueId": "103,104", "season": SEASON, "date": LATE})
    standings_ok = False
    if code != 200 or code2 != 200 or not payload or not payload2:
        print(f"  FALLO de la llamada: http={code}/{code2} (no es un dato, es un error)")
    else:
        def snap(p):
            return {
                t["team"]["id"]: (t.get("wins"), t.get("losses"))
                for rec in p.get("records", [])
                for t in rec.get("teamRecords", [])
            }
        a, b = snap(payload), snap(payload2)
        if not a or not b:
            print("  SIN DATOS: la llamada respondio 200 pero sin equipos")
        else:
            gp = [(w or 0) + (l or 0) for w, l in a.values()]
            changes = a != b
            print(f"  teams={len(a)} juegos a {EARLY}: min={min(gp)} max={max(gp)}; cambia con la fecha: {changes}")
            if not changes:
                print("  IGNORA LA FECHA: devolvio datos, pero iguales en las dos fechas")
            elif max(gp) >= 100:
                print("  IGNORA LA FECHA: a mitad de temporada ya muestra mas de 100 juegos")
            standings_ok = changes and max(gp) < 100

    print("== seasons endpoint ==")
    url, code, payload = get("seasons/2026", {"sportId": 1})
    seasons_ok = False
    if code == 200 and payload and payload.get("seasons"):
        s = payload["seasons"][0]
        start, end = s.get("regularSeasonStartDate"), s.get("regularSeasonEndDate")
        seasons_ok = bool(start and end)
        print(f"  regularSeasonStartDate={start} regularSeasonEndDate={end}")
    else:
        print(f"  http={code}")

    print()
    print("RESULTADOS")
    print(f"sabermetricsDateRange: {'yes' if sab_ok else 'no'}")
    if working:
        print("  formas que funcionan:", "; ".join(working))
    print(f"standingsByDate: {'yes' if standings_ok else 'no'}")
    print(f"seasonsEndpoint: {'yes' if seasons_ok else 'no'}")


if __name__ == "__main__":
    main()
