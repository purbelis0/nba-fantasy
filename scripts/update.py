#!/usr/bin/env python3
"""Atnaujina players.csv, schedule.csv ir meta.json iš Basketball-Reference.

Naudoja tik standartinę Python biblioteką. Jei duomenys nepraeina patikros,
failai nekeičiami ir skriptas baigiasi klaida, kad svetainėje liktų senesni,
bet teisingi skaičiai.
"""
import csv, datetime as dt, io, json, os, re, sys, time, urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEASON_END_YEAR = int(os.environ.get("SEASON_END_YEAR", "2027"))
BASE = "https://www.basketball-reference.com/leagues/NBA_%d" % SEASON_END_YEAR
UA = "Mozilla/5.0 (compatible; nba-fantasy-updater; +https://github.com/purbelis0/nba-fantasy)"
# Pirmi 18 stulpelių turi likti šia tvarka: puslapis juos skaito pagal vietą. Nauji pridedami gale.
COLS = ["Player","Age","Team","Pos","G","GS","MP","FG","FGA","3P","FT","FTA","TRB","AST","STL","BLK","TOV","PTS","2P","2PA","3PA","ORB","DRB","PF"]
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


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0


def parse_players(html):
    t = find_table(html, ["Player", "Team", "Pos", "G", "FGA", "TRB", "PTS"])
    idx = {c: t["head"].index(c) for c in COLS}
    out, order = {}, []
    for r in t["rows"]:
        if len(r) < len(t["head"]) or r[idx["Player"]] in ("Player", "League Average", ""):
            continue
        rec = {c: r[idx[c]] for c in COLS}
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
    games = {}
    for r in t["rows"]:
        if len(r) <= max(d, v, h): continue
        m = re.search(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", r[d])
        if not m or r[v] not in TEAMS or r[h] not in TEAMS: continue
        iso = "%04d-%02d-%02d" % (int(m.group(3)), MON[m.group(1)], int(m.group(2)))
        games.setdefault(iso, []).append(TEAMS[r[v]] + "@" + TEAMS[r[h]])
    return games


def write_csv(path, header, rows):
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(header); w.writerows(rows)
    with open(path, "w", encoding="utf-8", newline="") as f: f.write(buf.getvalue())


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    ppath, spath, mpath = (os.path.join(ROOT, f) for f in ("players.csv", "schedule.csv", "meta.json"))
    old_count = max(0, sum(1 for _ in open(ppath, encoding="utf-8")) - 1) if os.path.exists(ppath) else 0

    rows = parse_players(fetch(BASE + "_per_game.html"))
    errs = validate_players(rows, old_count)
    if errs:
        raise SystemExit("Statistika nepraėjo patikros, failai nekeičiami: " + "; ".join(errs))

    # Tvarkaraštis: šis ir du kiti mėnesiai. Jei nepavyksta, paliekamas senas.
    sched, sched_ok = {}, True
    start = today.replace(day=1)
    wanted = []
    for k in range(3):
        y, mth = start.year + (start.month - 1 + k) // 12, (start.month - 1 + k) % 12 + 1
        name = dt.date(y, mth, 1).strftime("%B").lower()
        if name in MONTHS: wanted.append(name)
    for name in wanted:
        time.sleep(4)   # Basketball-Reference riboja užklausų dažnį
        try:
            sched.update(parse_schedule(fetch("%s_games-%s.html" % (BASE, name))))
        except Exception as e:   # noqa: BLE001
            print("Tvarkaraščio mėnuo %s nepavyko: %s" % (name, e)); sched_ok = False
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

    write_csv(ppath, COLS, [[r[c] for c in COLS] for r in rows])
    meta = {"season": "%d-%02d" % (SEASON_END_YEAR - 1, SEASON_END_YEAR % 100),
            "statsAsOf": (today - dt.timedelta(days=1)).isoformat(), "scheduleThrough": through,
            "source": "Basketball-Reference", "sourceUrl": BASE + "_per_game.html", "note": ""}
    with open(mpath, "w", encoding="utf-8") as f: f.write(json.dumps(meta, ensure_ascii=False) + "\n")
    print("Atnaujinta: %d žaidėjai, tvarkaraštis iki %s" % (len(rows), through))


if __name__ == "__main__":
    main()
