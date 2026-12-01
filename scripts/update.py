#!/usr/bin/env python3
"""Atnaujina players.csv, schedule.csv ir meta.json iš Basketball-Reference.

Naudoja tik standartinę Python biblioteką. Jei duomenys nepraeina patikros,
failai nekeičiami ir skriptas baigiasi klaida, kad svetainėje liktų senesni,
bet teisingi skaičiai.
"""
import csv, datetime as dt, glob, io, json, os, re, sys, time, unicodedata, urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEASON_END_YEAR = int(os.environ.get("SEASON_END_YEAR", "2027"))
BASE = "https://www.basketball-reference.com/leagues/NBA_%d" % SEASON_END_YEAR
UA = "Mozilla/5.0 (compatible; nba-fantasy-updater; +https://github.com/purbelis0/nba-fantasy)"
# Pirmi 18 stulpelių turi likti šia tvarka: puslapis juos skaito pagal vietą. Nauji pridedami gale.
COLS = ["Player","Age","Team","Pos","G","GS","MP","FG","FGA","3P","FT","FTA","TRB","AST","STL","BLK","TOV","PTS","2P","2PA","3PA","ORB","DRB","PF","DD2","TD3"]
TEAMS = {
 "Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BRK","Charlotte Hornets":"CHO","Chicago Bulls":"CHI",
 "Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN","Detroit Pistons":"DET",
 "Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND","Los Angeles Clippers":"LAC",
 "Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM","Miami Heat":"MIA","Milwaukee Bucks":"MIL",
 "Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP","New York Knicks":"NYK","Oklahoma City Thunder":"OKC",
 "Orlando Magic":"ORL","Philadelphia 76ers":"PHI","Phoenix Suns":"PHO","Portland Trail Blazers":"POR",
 "Sacramento Kings":"SAC","San Antonio Spurs":"SAS","Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS",
}
MONTHS = ["october","november","december","january","february","march","april"]
MON = {m:i+1 for i,m in enumerate(["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"])}


class Tables(HTMLParser):
    """Surenka visas lenteles: antraštę (paskutinė thead eilutė) ir tbody eilutes."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.t, self.sec, self.row, self.cell = [], None, None, None, None
    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.t = {"id": dict(attrs).get("id", ""), "head": [], "rows": []}; self.sec = None
        elif self.t is None:
            return
        elif tag in ("thead", "tbody", "tfoot"):
            self.sec = tag
        elif tag == "tr":
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []
    def handle_endtag(self, tag):
        if self.t is None:
            return
        if tag in ("th", "td") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split())); self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.sec == "thead": self.t["head"] = self.row
            elif self.sec in (None, "tbody"): self.t["rows"].append(self.row)
            self.row = None
        elif tag in ("thead", "tbody", "tfoot"):
            self.sec = None
        elif tag == "table":
            self.tables.append(self.t); self.t = None
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)


def find_table(html, need):
    for text in (html, html.replace("<!--", "").replace("-->", "")):
        p = Tables(); p.feed(text)
        for t in p.tables:
            if all(c in t["head"] for c in need):
                return t
    raise SystemExit("Lentelė su stulpeliais %s nerasta: puslapio struktūra pasikeitė arba užklausa užblokuota." % need)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


# Vardai, kurie šaltiniuose rašomi skirtingai (po normalizavimo).
ALIASES = {"ron holland": "ronald holland"}
ESPN = ("https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/statistics/byathlete"
        "?region=us&lang=en&contentorigin=espn&isqualified=false&limit=500&page=%d&season=%d&seasontype=2"
        "&sort=general.gamesPlayed%%3Adesc")


def name_key(name):
    """Vardas be diakritikų, skyrybos ir priesagų, kad sutaptų tarp šaltinių."""
    s = unicodedata.normalize("NFD", name)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    key = " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv"))
    return ALIASES.get(key, key)


ESPN_TEAMS = {"BKN": "BRK", "CHA": "CHO", "PHX": "PHO", "GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
ESPN_FIELDS = {"G": "gamesPlayed", "MP": "avgMinutes", "PF": "avgFouls", "TRB": "avgRebounds", "DD2": "doubleDouble", "TD3": "tripleDouble",
               "PTS": "avgPoints", "FG": "avgFieldGoalsMade", "FGA": "avgFieldGoalsAttempted", "3P": "avgThreePointFieldGoalsMade",
               "3PA": "avgThreePointFieldGoalsAttempted", "FT": "avgFreeThrowsMade", "FTA": "avgFreeThrowsAttempted", "AST": "avgAssists",
               "TOV": "avgTurnovers", "STL": "avgSteals", "BLK": "avgBlocks"}


def fetch_espn(year=None):
    """Visi ESPN žaidėjai: {vardo raktas: {mūsų stulpelis: reikšmė, "name", "team", "pos"}}."""
    out, page = {}, 1
    while page <= 6:
        data = json.loads(fetch(ESPN % (page, year or SEASON_END_YEAR)))
        where = {}
        for c in data.get("categories", []):
            for i, nm in enumerate(c.get("names", [])): where[nm] = (c.get("name"), i)
        if "doubleDouble" not in where:
            raise ValueError("ESPN atsakyme nėra doubleDouble; raktai: %s" % list(data.keys())[:12])
        for a in data.get("athletes", []):
            ath = a.get("athlete") or {}
            nm = ath.get("displayName", "")
            cats = {c.get("name"): (c.get("values") or c.get("totals") or []) for c in a.get("categories", [])}
            if not nm: continue
            rec = {"name": nm, "team": ESPN_TEAMS.get(ath.get("teamShortName", ""), ath.get("teamShortName", "")),
                   "pos": (ath.get("position") or {}).get("abbreviation", "")}
            for col, field in ESPN_FIELDS.items():
                cat, i = where.get(field, (None, 0))
                try: rec[col] = float(cats[cat][i])
                except (KeyError, IndexError, TypeError, ValueError): rec[col] = None
            if rec["DD2"] is not None and rec["TD3"] is not None: out[name_key(nm)] = rec
        pages = (data.get("pagination") or {}).get("pages", 1)
        if page >= pages: break
        page += 1; time.sleep(1)
    return out


def players_from_espn(espn, old_rows):
    """Atsarginis kelias, kai Basketball-Reference neatsako: ESPN vidurkiai, o amžius, pozicija ir
    atkovotų kamuolių dalijimas į puolimą ir gynybą paimami iš ankstesnio players.csv."""
    old = {name_key(r["Player"]): r for r in old_rows}
    rows = []
    for key, e in espn.items():
        if e["team"] not in TEAMS.values() or not e["G"] or any(e[c] is None for c in ("PTS", "FG", "FGA", "TRB", "AST")): continue
        o = old.get(key, {})
        share = num(o.get("ORB")) / num(o.get("TRB")) if num(o.get("TRB")) > 0 else 0.2
        f1 = lambda v: "%.1f" % (v or 0)
        r = {"Player": o.get("Player") or e["name"], "Age": o.get("Age", ""), "Team": e["team"],
             "Pos": o.get("Pos") or {"G": "SG", "F": "SF", "C": "C"}.get(e["pos"], e["pos"] if e["pos"] in ("PG", "SG", "SF", "PF", "C") else "SF"),
             "G": "%d" % e["G"], "GS": o.get("GS", ""), "DD2": "%g" % e["DD2"], "TD3": "%g" % e["TD3"],
             "ORB": f1(e["TRB"] * share), "DRB": f1(e["TRB"] * (1 - share)),
             "2P": f1(e["FG"] - (e["3P"] or 0)), "2PA": f1(e["FGA"] - (e["3PA"] or 0))}
        for c in ("MP", "FG", "FGA", "3P", "3PA", "FT", "FTA", "TRB", "AST", "STL", "BLK", "TOV", "PF", "PTS"): r[c] = f1(e[c])
        rows.append(r)
    rows.sort(key=lambda r: -num(r["PTS"]))
    return rows


ESPN_INJ = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"


def fetch_injuries():
    """Traumų sąrašas iš ESPN. Grąžina {vardo raktas: (būsena, grįžimo data)}."""
    data = json.loads(fetch(ESPN_INJ))
    out = {}
    for team in data.get("injuries", []):
        for it in team.get("injuries", []):
            nm = (it.get("athlete") or {}).get("displayName", "")
            st = str(it.get("status", "")).strip()
            ret = str((it.get("details") or {}).get("returnDate", ""))[:10]
            if nm and st: out[name_key(nm)] = (st, ret if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ret) else "")
    if not out:
        raise ValueError("ESPN traumų atsakyme nieko nerasta; raktai: %s" % list(data.keys())[:10])
    return out


HIST_COLS = ["Player","G","MP","FG","FGA","3P","FT","FTA","ORB","DRB","TRB","AST","STL","BLK","TOV","PF","PTS","2P","DD2","TD3"]
RECENT_STATS = [c for c in HIST_COLS if c not in ("Player", "G")]


def recent_form(hist_dir, today, now):
    """Paskutinių 7 ir 14 dienų vidurkiai: šiandienos sezono sumos minus senesnė kopija."""
    files = sorted(glob.glob(os.path.join(hist_dir, "*.csv")))
    out = []
    for window in (7, 14):
        limit = (today - dt.timedelta(days=window)).isoformat()
        older = [f for f in files if os.path.basename(f)[:10] <= limit]
        if not older: continue
        base_file = older[-1]
        if (today - dt.date.fromisoformat(os.path.basename(base_file)[:10])).days > window + 6: continue
        old = {r["Player"]: r for r in csv.DictReader(open(base_file, encoding="utf-8"))}
        for name, cur in now.items():
            prev = old.get(name)
            if not prev: continue
            g = num(cur["G"]) - num(prev["G"])
            if g < 1: continue
            vals = [(num(cur[c]) - num(prev[c])) / g for c in RECENT_STATS if c not in ("DD2", "TD3")]
            if any(v < -0.01 for v in vals): continue      # sumos sumažėjo: žaidėjas iškeistas ar duomenys pataisyti
            out.append([name, window, "%g" % g] + ["%.2f" % v for v in vals]
                       + ["%g" % max(0, num(cur["DD2"]) - num(prev["DD2"])), "%g" % max(0, num(cur["TD3"]) - num(prev["TD3"]))])
    return out


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0


PREV_DIR = os.path.join(ROOT, "history", "prev")
PREV_COLS = ["Season","Player","Age","G","MP","FG","FGA","3P","FT","FTA","TRB","AST","STL","BLK","TOV","PTS","2P","ORB","DRB","PF","DD2","TD3"]


def _have(path, col, want, least):
    if not os.path.exists(path) or os.environ.get("FORCE_PREV"): return False
    n = {}
    for r in csv.DictReader(open(path, encoding="utf-8")): n[r.get(col, "")] = n.get(r.get(col, ""), 0) + 1
    return all(n.get(str(y), 0) >= least for y in want)


def update_prev():
    """Dviejų ankstesnių sezonų vidurkiai ilgalaikiam vertinimui. Jie nebesikeičia, todėl siunčiami tik kartą."""
    path, want = os.path.join(PREV_DIR, "seasons.csv"), [SEASON_END_YEAR - 1, SEASON_END_YEAR - 2]
    if _have(path, "Season", want, 350): return
    out = []
    for y in want:
        time.sleep(4)
        rows = parse_players(fetch("https://www.basketball-reference.com/leagues/NBA_%d_per_game.html" % y))
        if len(rows) < 350 or max(num(r["PTS"]) for r in rows) < 20 or max(num(r["G"]) for r in rows) > 82:
            raise ValueError("%d sezono lentelė atrodo neteisinga (%d eilučių)" % (y, len(rows)))
        try:
            dd = fetch_espn(y)
        except Exception as e:   # noqa: BLE001
            print("ESPN %d sezono dublių gauti nepavyko: %s" % (y, e)); dd = {}
        regular = [r for r in rows if num(r["G"]) >= 20]
        hit = sum(1 for r in regular if name_key(r["Player"]) in dd)
        use = bool(dd) and hit >= 0.8 * len(regular)
        print("Sezonas %d: %d žaidėjų, dubliai sutapo %d iš %d (%s)" % (y, len(rows), hit, len(regular), "naudojami" if use else "nenaudojami"))
        for r in rows:
            d = dd.get(name_key(r["Player"])) if use else None
            r["DD2"], r["TD3"] = (("%g" % d["DD2"], "%g" % d["TD3"]) if d else (("0", "0") if use else ("", "")))
            out.append([y] + [r.get(c, "") for c in PREV_COLS[1:]])
    os.makedirs(PREV_DIR, exist_ok=True)
    write_csv(path, PREV_COLS, out)


def update_draft():
    """Paskutinių dviejų šaukimų vietos: naujokų perspektyvai vertinti."""
    path, want = os.path.join(PREV_DIR, "draft.csv"), [SEASON_END_YEAR - 1, SEASON_END_YEAR - 2]
    if _have(path, "Year", want, 40): return
    out = []
    for y in want:
        time.sleep(4)
        t = find_table(fetch("https://www.basketball-reference.com/draft/NBA_%d.html" % y), ["Pk", "Player"])
        ip, il = t["head"].index("Pk"), t["head"].index("Player")
        got = [[y, r[ip], r[il]] for r in t["rows"] if len(r) > max(ip, il) and r[ip].isdigit() and r[il] and r[il] != "Player"]
        if len(got) < 40: raise ValueError("%d šaukimo lentelėje tik %d eilučių" % (y, len(got)))
        print("Šaukimas %d: %d žaidėjų, pirmi: %s" % (y, len(got), [g[2] for g in got[:3]]))
        out += got
    os.makedirs(PREV_DIR, exist_ok=True)
    write_csv(path, ["Year", "Pk", "Player"], out)


def parse_players(html):
    t = find_table(html, ["Player", "Team", "Pos", "G", "FGA", "TRB", "PTS"])
    idx = {c: t["head"].index(c) for c in COLS if c in t["head"]}
    out, order = {}, []
    for r in t["rows"]:
        if len(r) < len(t["head"]) or r[idx["Player"]] in ("Player", "League Average", ""):
            continue
        rec = {c: r[idx[c]] for c in idx}
        name = rec["Player"]
        if name not in out:
            out[name] = rec; order.append(name)      # pirma eilutė: sezono suma (iškeistiems žaidėjams "2TM")
        elif re.fullmatch(r"\d?TM|TOT", out[name]["Team"]) or out[name].get("_multi"):
            out[name]["Team"] = rec["Team"]; out[name]["_multi"] = True   # paskutinė eilutė: dabartinė komanda
    rows = []
    for n in order:
        rec = out[n]; rec.pop("_multi", None)
        if rec["Team"] in TEAMS.values() and num(rec["G"]) >= 1:
            rows.append(rec)
    rows.sort(key=lambda r: -num(r["PTS"]))
    return rows


def validate_players(rows, old_count):
    errs = []
    if len(rows) < 250: errs.append("per mažai žaidėjų: %d" % len(rows))
    if old_count and len(rows) < 0.8 * old_count: errs.append("žaidėjų sumažėjo nuo %d iki %d" % (old_count, len(rows)))
    if len({r["Team"] for r in rows}) != 30: errs.append("komandų ne 30")
    if len({r["Player"] for r in rows}) != len(rows): errs.append("pasikartojantys vardai")
    bad = [r["Player"] for r in rows if abs(2*num(r["FG"]) + num(r["3P"]) + num(r["FT"]) - num(r["PTS"])) > 0.3]
    if len(bad) > 0.03 * len(rows): errs.append("taškai nesutampa su metimais %d eilutėse, pvz. %s" % (len(bad), bad[:3]))
    if max(num(r["PTS"]) for r in rows) < 20 or max(num(r["G"]) for r in rows) > 82: errs.append("neįtikėtinos reikšmės")
    return errs


def parse_schedule(html):
    t = find_table(html, ["Date", "Visitor/Neutral", "Home/Neutral"])
    d, v, h = (t["head"].index(c) for c in ("Date", "Visitor/Neutral", "Home/Neutral"))
    games, results = {}, []
    for r in t["rows"]:
        if len(r) <= max(d, v, h) + 1: continue
        m = re.search(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", r[d])
        if not m or r[v] not in TEAMS or r[h] not in TEAMS: continue
        iso = "%04d-%02d-%02d" % (int(m.group(3)), MON[m.group(1)], int(m.group(2)))
        games.setdefault(iso, []).append(TEAMS[r[v]] + "@" + TEAMS[r[h]])
        if r[v + 1].isdigit() and r[h + 1].isdigit() and r[v + 1] != r[h + 1]:   # sužaistos rungtynės: (laimėtojas, pralaimėtojas)
            a, b = TEAMS[r[v]], TEAMS[r[h]]
            results.append((a, b) if int(r[v + 1]) > int(r[h + 1]) else (b, a))
    return games, results


def write_csv(path, header, rows):
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(header); w.writerows(rows)
    with open(path, "w", encoding="utf-8", newline="") as f: f.write(buf.getvalue())


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    ppath, spath, mpath = (os.path.join(ROOT, f) for f in ("players.csv", "schedule.csv", "meta.json"))
    old_count = max(0, sum(1 for _ in open(ppath, encoding="utf-8")) - 1) if os.path.exists(ppath) else 0

    try:
        espn = fetch_espn()
    except Exception as e:   # noqa: BLE001
        print("ESPN duomenų gauti nepavyko: %s" % e); espn = {}
    source, errs = "Basketball-Reference", []
    try:
        if os.environ.get("STATS_SOURCE") == "espn": raise RuntimeError("priverstinis atsarginis šaltinis")
        rows = parse_players(fetch(BASE + "_per_game.html"))
        errs = validate_players(rows, old_count)
        if errs: raise RuntimeError("; ".join(errs))
    except (Exception, SystemExit) as e:   # noqa: BLE001
        print("Basketball-Reference nepavyko (%s), bandomas ESPN." % e)
        old_rows = list(csv.DictReader(open(ppath, encoding="utf-8"))) if os.path.exists(ppath) else []
        rows = players_from_espn(espn, old_rows)
        errs = validate_players(rows, old_count) if rows else ["ESPN duomenų nėra"]
        if errs:
            raise SystemExit("Statistika nepraėjo patikros nė iš vieno šaltinio, failai nekeičiami: " + "; ".join(errs))
        source = "ESPN"
    print("Statistikos šaltinis: %s, %d žaidėjai" % (source, len(rows)))

    # Tvarkaraštis: visas sezonas (praėję mėnesiai reikalingi komandų pergalėms, būsimi atkrintamosioms).
    # Jei nepavyksta, paliekami seni failai.
    sched, results, sched_ok = {}, [], True
    for name in MONTHS:
        time.sleep(4)   # Basketball-Reference riboja užklausų dažnį
        try:
            g, res = parse_schedule(fetch("%s_games-%s.html" % (BASE, name)))
            sched.update(g); results += res
        except Exception as e:   # noqa: BLE001
            print("Tvarkaraščio mėnuo %s nepavyko: %s" % (name, e)); sched_ok = False
    wins, losses = {}, {}
    for w, l in results:
        wins[w] = wins.get(w, 0) + 1; losses[l] = losses.get(l, 0) + 1
    teams_ok = sched_ok and len(set(wins) | set(losses)) == 30 and len(results) >= 30
    if teams_ok:
        write_csv(os.path.join(ROOT, "teams.csv"), ["Team", "W", "L"],
                  [[t, wins.get(t, 0), losses.get(t, 0)] for t in sorted(TEAMS.values())])
        print("Komandų rezultatai: %d rungtynių" % len(results))
    else:
        print("Komandų rezultatai neatnaujinti.")
    cutoff = (today - dt.timedelta(days=8)).isoformat()
    days = sorted(d for d in sched if d >= cutoff)
    if sched_ok and len(days) >= 14:
        full, cur, end = [], dt.date.fromisoformat(days[0]), dt.date.fromisoformat(days[-1])
        while cur <= end:
            iso = cur.isoformat(); full.append([iso, " ".join(sched.get(iso, []))]); cur += dt.timedelta(days=1)
        write_csv(spath, ["date", "games"], full)
        through = days[-1]
    else:
        print("Tvarkaraštis neatnaujintas, paliekamas senas.")
        through = json.load(open(mpath, encoding="utf-8")).get("scheduleThrough", "") if os.path.exists(mpath) else ""

    # Dubliai iš ESPN. Jei nepavyksta, stulpeliai lieka tušti, o meta.json tai pažymi.
    doubles_ok = False
    try:
        dd = {k: (v["DD2"], v["TD3"]) for k, v in espn.items()}
        if not dd: raise ValueError("ESPN duomenų nėra")
        regular = [r for r in rows if num(r["G"]) >= 5]
        hit = sum(1 for r in regular if name_key(r["Player"]) in dd)
        print("ESPN dubliai: %d žaidėjų, sutapo %d iš %d" % (len(dd), hit, len(regular)))
        miss = [r["Player"] for r in regular if name_key(r["Player"]) not in dd][:12]
        if miss: print("Nesutapo, pvz.:", miss)
        if hit >= 0.85 * len(regular) and all(v[0] <= 82 and v[1] <= v[0] for v in dd.values()):
            doubles_ok = True
        else:
            print("ESPN dubliai nepraėjo patikros, nenaudojami.")
    except Exception as e:   # noqa: BLE001
        print("ESPN dublių gauti nepavyko: %s" % e)
    for r in rows:
        d = dd.get(name_key(r["Player"])) if doubles_ok else None
        r["DD2"], r["TD3"] = (("%g" % d[0], "%g" % d[1]) if d else (("0", "0") if doubles_ok else ("", "")))
    if doubles_ok:
        top = sorted(rows, key=lambda r: -num(r["DD2"]))[:5]
        print("Daugiausia dvigubų dublių:", [(r["Player"], r["DD2"], r["TD3"]) for r in top])

    write_csv(ppath, COLS, [[r.get(c, "") for c in COLS] for r in rows])

    # Traumos. Nepavykus failas ištuštinamas, kad svetainė nerodytų pasenusių.
    injuries_ok = False
    inj_rows = []
    try:
        inj = fetch_injuries()
        inj_rows = [[r["Player"], inj[name_key(r["Player"])][0], inj[name_key(r["Player"])][1]] for r in rows if name_key(r["Player"]) in inj]
        injuries_ok = 3 <= len(inj_rows) <= 300
        print("ESPN traumos: %d įrašų, sutapo %d; būsenos: %s" % (len(inj), len(inj_rows), sorted({x[1] for x in inj_rows})))
    except Exception as e:   # noqa: BLE001
        print("ESPN traumų gauti nepavyko: %s" % e)
    injpath, logpath = os.path.join(ROOT, "injuries.csv"), os.path.join(ROOT, "injury_log.csv")
    old_inj = {r["Player"]: r["Status"] for r in csv.DictReader(open(injpath, encoding="utf-8"))} if os.path.exists(injpath) else {}
    if injuries_ok and old_inj:
        new_inj = {r[0]: r[1] for r in inj_rows}
        keep = (today - dt.timedelta(days=7)).isoformat()
        log = [r for r in csv.reader(open(logpath, encoding="utf-8"))][1:] if os.path.exists(logpath) else []
        log = [r for r in log if len(r) == 4 and r[0] >= keep]
        changes = [[today.isoformat(), n, old_inj.get(n, ""), new_inj.get(n, "")] for n in sorted(set(old_inj) | set(new_inj)) if old_inj.get(n, "") != new_inj.get(n, "")]
        write_csv(logpath, ["Date", "Player", "From", "To"], log + changes)
        print("Traumų pokyčiai: %d nauji" % len(changes))
    write_csv(injpath, ["Player", "Status", "Return"], inj_rows if injuries_ok else [])

    # Sezono sumų kopija formai skaičiuoti. Iš jų vėliau gaunami paskutinių 7 ir 14 dienų vidurkiai.
    recent_ok = False
    hist_dir = os.path.join(ROOT, "history")
    try:
        time.sleep(4)
        if source != "Basketball-Reference": raise RuntimeError("pagrindinis šaltinis neatsako")
        tot = parse_players(fetch(BASE + "_totals.html"))
        if len(tot) < 0.9 * len(rows) or max(num(r["PTS"]) for r in tot) < 100:
            raise ValueError("sumų lentelė atrodo neteisinga (%d eilučių)" % len(tot))
        ddmap = {r["Player"]: (r["DD2"], r["TD3"]) for r in rows}
        now = {}
        for r in tot:
            r["DD2"], r["TD3"] = ddmap.get(r["Player"], ("", ""))
            now[r["Player"]] = r
        os.makedirs(hist_dir, exist_ok=True)
        write_csv(os.path.join(hist_dir, today.isoformat() + ".csv"), HIST_COLS, [[r.get(c, "") for c in HIST_COLS] for r in tot])
        for f in glob.glob(os.path.join(hist_dir, "*.csv")):
            if os.path.basename(f)[:10] < (today - dt.timedelta(days=40)).isoformat(): os.remove(f)
        rec = recent_form(hist_dir, today, now)
        write_csv(os.path.join(ROOT, "recent.csv"), ["Player", "Window", "G"] + RECENT_STATS, rec)
        recent_ok = bool(rec)
        print("Sumų kopija įrašyta (%d žaidėjų); formos eilučių: %d" % (len(tot), len(rec)))
    except Exception as e:   # noqa: BLE001
        print("Sumų kopijos įrašyti nepavyko: %s" % e)
    # Ankstesni sezonai ir šaukimai ilgalaikiam vertinimui. Nepavykus lieka tai, kas buvo.
    for label, fn in (("Ankstesnių sezonų", update_prev), ("Šaukimų", update_draft)):
        try:
            fn()
        except (Exception, SystemExit) as e:   # noqa: BLE001
            print("%s duomenų gauti nepavyko: %s" % (label, e))
    prev_ok = _have(os.path.join(PREV_DIR, "seasons.csv"), "Season", [SEASON_END_YEAR - 1], 350) or os.path.exists(os.path.join(PREV_DIR, "seasons.csv"))
    draft_ok = os.path.exists(os.path.join(PREV_DIR, "draft.csv"))
    meta = {"season": "%d-%02d" % (SEASON_END_YEAR - 1, SEASON_END_YEAR % 100),
            "statsAsOf": (today - dt.timedelta(days=1)).isoformat(), "scheduleThrough": through,
            "source": source, "sourceUrl": BASE + "_per_game.html" if source != "ESPN" else "https://www.espn.com/nba/stats/player", "note": "", "doubles": doubles_ok, "teamRecords": teams_ok, "injuries": injuries_ok, "recent": recent_ok, "prevSeasons": prev_ok, "draft": draft_ok,
            "historyFrom": min([os.path.basename(f)[:10] for f in glob.glob(os.path.join(hist_dir, "*.csv"))] or [""])}
    with open(mpath, "w", encoding="utf-8") as f: f.write(json.dumps(meta, ensure_ascii=False) + "\n")
    print("Atnaujinta: %d žaidėjai, tvarkaraštis iki %s" % (len(rows), through))


if __name__ == "__main__":
    main()
