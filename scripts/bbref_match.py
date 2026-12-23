"""Cruza filas de temporada de Baseball Reference con los jugadores de la MLB Stats API.

Baseball Reference publica varias filas para quien cambio de equipo: una de total (equipo '2TM', '3TM'...)
y otra por cada equipo. Aqui se agrupan por jugador y solo se devuelve la fila de la temporada completa.
Si un jugador tiene varios tramos y falta el total, no se devuelve nada: un dato vacio es mejor que uno parcial.
"""
import re

from common import norm

# Baseball Reference -> abreviatura de la MLB Stats API
TEAM_MAP = {"KCR": "KC", "TBR": "TB", "SDP": "SD", "SFG": "SF", "CHW": "CWS", "WSN": "WSH", "ARI": "AZ", "OAK": "ATH"}
TOTAL = re.compile(r"^(\d+TM|TOT)$")


def slug_of(href):
    """'/players/s/skubata01.shtml' -> 'skubata01'"""
    m = re.search(r"/players/\w/([^/.]+)\.shtml", href or "")
    return m.group(1) if m else None


class SeasonIndex:
    def __init__(self, rows, name, team, href):
        """name, team y href son las claves de cada fila con el nombre, el equipo y el enlace del jugador."""
        groups = {}
        for r in rows:
            key = slug_of(r.get(href)) or norm(r[name])
            groups.setdefault(key, []).append(r)
        self.by_name = {}
        for rs in groups.values():
            totals = [r for r in rs if TOTAL.match(r.get(team) or "")]
            stints = [r for r in rs if r not in totals]
            teams = {TEAM_MAP.get(r.get(team), r.get(team)) for r in stints}
            if totals:
                row = totals[0]
            else:
                row = stints[0] if len(stints) == 1 else None
            self.by_name.setdefault(norm(rs[0][name]), []).append((teams, row))

    def find(self, name, team):
        """Fila de temporada completa del jugador, o None si no hay una coincidencia unica."""
        hits = [(teams, row) for teams, row in self.by_name.get(norm(name), []) if team in teams or not teams]
        return hits[0][1] if len(hits) == 1 else None
