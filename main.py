
import os, json, sqlite3, time, datetime
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
import httpx

app = FastAPI(title="Panel Value Bets")
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
DB_PATH = os.getenv("DB_PATH", "data.db")
KEYS = {
    "apiFootball": os.getenv("API_FOOTBALL_KEY", ""),
    "oddsApi": os.getenv("ODDS_API_KEY", ""),
    "footballData": os.getenv("FOOTBALL_DATA_TOKEN", ""),
    "oddsPapi": os.getenv("ODDSPAPI_KEY", ""),
    "sportmonks": os.getenv("SPORTMONKS_TOKEN", ""),
    "footballOdds": os.getenv("FOOTBALL_ODDS_API_KEY", "demo"),
}
# Topes locales prudentes para planes gratuitos.
CAPS = {"apiFootball": 90, "oddsApi": 450, "footballData": 500, "oddsPapi": 220, "sportmonks": 500, "footballOdds": 400}
MONTHLY = {"oddsApi", "oddsPapi"}
LEAGUES = {
    'soccer_spain_la_liga': 'LaLiga',
    'soccer_spain_segunda_division': 'Segunda',
    'soccer_spain_copa_del_rey': 'Copa del Rey',
    'soccer_epl': 'Premier League',
    'soccer_efl_champ': 'Championship',
    'soccer_england_league1': 'League One',
    'soccer_england_league2': 'League Two',
    'soccer_fa_cup': 'FA Cup',
    'soccer_england_efl_cup': 'EFL Cup',
    'soccer_england_efl_trophy': 'EFL Trophy',
    'soccer_italy_serie_a': 'Serie A',
    'soccer_italy_serie_b': 'Serie B',
    'soccer_italy_coppa_italia': 'Coppa Italia',
    'soccer_germany_bundesliga': 'Bundesliga',
    'soccer_germany_bundesliga2': 'Bundesliga 2',
    'soccer_germany_dfb_pokal': 'DFB Pokal',
    'soccer_germany_liga3': 'Liga 3 Alemania',
    'soccer_germany_bundesliga_women': 'Bundesliga femenina',
    'soccer_france_ligue_one': 'Ligue 1',
    'soccer_france_ligue_two': 'Ligue 2',
    'soccer_france_coupe_de_france': 'Copa de Francia',
    'soccer_netherlands_eredivisie': 'Eredivisie',
    'soccer_portugal_primeira_liga': 'Primeira Liga',
    'soccer_belgium_first_div': 'Bélgica',
    'soccer_spl': 'Escocia',
    'soccer_austria_bundesliga': 'Austria',
    'soccer_switzerland_superleague': 'Suiza',
    'soccer_turkey_super_league': 'Turquía',
    'soccer_greece_super_league': 'Grecia',
    'soccer_poland_ekstraklasa': 'Polonia',
    'soccer_denmark_superliga': 'Dinamarca',
    'soccer_norway_eliteserien': 'Noruega',
    'soccer_sweden_allsvenskan': 'Suecia',
    'soccer_sweden_superettan': 'Superettan Suecia',
    'soccer_finland_veikkausliiga': 'Finlandia',
    'soccer_league_of_ireland': 'Irlanda',
    'soccer_russia_premier_league': 'Rusia',
    'soccer_uefa_champs_league': 'Champions League',
    'soccer_uefa_europa_league': 'Europa League',
    'soccer_uefa_europa_conference_league': 'Conference League',
    'soccer_uefa_nations_league': 'Nations League',
    'soccer_uefa_champs_league_qualification': 'Previa Champions',
    'soccer_uefa_champs_league_women': 'Champions femenina',
    'soccer_uefa_european_championship': 'Eurocopa',
    'soccer_uefa_euro_qualification': 'Clasificación Eurocopa',
    'soccer_fifa_world_cup_qualifiers_europe': 'Clasificación Mundial Europa',
    'soccer_usa_mls': 'MLS',
    'soccer_mexico_ligamx': 'Liga MX',
    'soccer_brazil_campeonato': 'Brasil Serie A',
    'soccer_brazil_serie_b': 'Brasil Serie B',
    'soccer_argentina_primera_division': 'Argentina',
    'soccer_chile_campeonato': 'Chile',
    'soccer_conmebol_copa_libertadores': 'Libertadores',
    'soccer_conmebol_copa_sudamericana': 'Sudamericana',
    'soccer_japan_j_league': 'Japón',
    'soccer_korea_kleague1': 'Corea del Sur',
    'soccer_australia_aleague': 'Australia',
    'soccer_saudi_arabia_pro_league': 'Arabia Saudí',
    'soccer_china_superleague': 'China',
    'soccer_africa_cup_of_nations': 'Copa África',
    'soccer_fifa_world_cup': 'Mundial',
    'soccer_fifa_world_cup_qualifiers_south_america': 'Clasificación Mundial Sudamérica',
    'soccer_fifa_world_cup_womens': 'Mundial femenino',
    'soccer_fifa_club_world_cup': 'Mundial de Clubes',
    'soccer_concacaf_gold_cup': 'Copa Oro',
    'soccer_concacaf_leagues_cup': 'Leagues Cup',
    'soccer_conmebol_copa_america': 'Copa América',
}
EXTRA_LEAGUES = {
    "extra:chequia": {"label": "Chequia extra", "countries": ["czechia", "czech republic"], "terms": ["czech", "fortuna liga", "first league"]},
    "extra:croacia": {"label": "Croacia extra", "countries": ["croatia"], "terms": ["hnl", "croatia", "croatian"]},
    "extra:serbia": {"label": "Serbia extra", "countries": ["serbia"], "terms": ["super liga", "superliga", "serbia"]},
    "extra:rumania": {"label": "Rumanía extra", "countries": ["romania"], "terms": ["liga 1", "superliga", "romania"]},
    "extra:hungria": {"label": "Hungría extra", "countries": ["hungary"], "terms": ["nb i", "otp", "hungary"]},
    "extra:eslovaquia": {"label": "Eslovaquia extra", "countries": ["slovakia"], "terms": ["super liga", "nike liga", "slovakia"]},
    "extra:eslovenia": {"label": "Eslovenia extra", "countries": ["slovenia"], "terms": ["prvaliga", "prva liga", "slovenia"]},
    "extra:bulgaria": {"label": "Bulgaria extra", "countries": ["bulgaria"], "terms": ["first league", "parva liga", "bulgaria"]},
    "extra:ucrania": {"label": "Ucrania extra", "countries": ["ukraine"], "terms": ["premier league", "ukraine"]},
    "extra:israel": {"label": "Israel extra", "countries": ["israel"], "terms": ["ligat", "premier league", "israel"]},
    "extra:chipre": {"label": "Chipre extra", "countries": ["cyprus"], "terms": ["first division", "cyprus"]},
    "extra:islandia": {"label": "Islandia extra", "countries": ["iceland"], "terms": ["besta deild", "urvalsdeild", "iceland"]},
    "extra:estonia": {"label": "Estonia extra", "countries": ["estonia"], "terms": ["meistriliiga", "estonia"]},
}
STANDINGS_CODES = {"PD", "PL", "SA", "BL1", "FL1", "CL", "DED", "PPL", "BSA", "ELC"}

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS cache (k TEXT PRIMARY KEY, payload TEXT, updated REAL)")
    conn.execute("CREATE TABLE IF NOT EXISTS usage (provider TEXT, period TEXT, count INTEGER, PRIMARY KEY(provider, period))")
    return conn

def period_for(provider):
    now = datetime.datetime.now(ZoneInfo("Europe/Madrid"))
    return now.strftime("%Y-%m") if provider in MONTHLY else now.strftime("%Y-%m-%d")

def usage_count(provider):
    conn = db()
    row = conn.execute("SELECT count FROM usage WHERE provider=? AND period=?", (provider, period_for(provider))).fetchone()
    conn.close()
    return row[0] if row else 0

def add_usage(provider, cost):
    if cost <= 0:
        return
    conn = db()
    conn.execute("INSERT INTO usage(provider, period, count) VALUES(?,?,?) ON CONFLICT(provider, period) DO UPDATE SET count=count+excluded.count", (provider, period_for(provider), cost))
    conn.commit(); conn.close()

def cache_get(key, ttl):
    conn = db()
    row = conn.execute("SELECT payload, updated FROM cache WHERE k=?", (key,)).fetchone()
    conn.close()
    if not row:
        return None
    age = time.time() - row[1]
    if age > ttl:
        return None
    return {"source": "cache", "age_seconds": int(age), "data": json.loads(row[0])}

def cache_set(key, payload):
    conn = db()
    conn.execute("INSERT INTO cache(k, payload, updated) VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET payload=excluded.payload, updated=excluded.updated", (key, json.dumps(payload), time.time()))
    conn.commit(); conn.close()

def require_auth(request):
    if APP_PASSWORD and request.headers.get("x-app-password", "") != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="Contraseña de la app incorrecta")

async def fetch_json(provider, url, headers=None, params=None, cost=1):
    if not KEYS.get(provider):
        raise HTTPException(status_code=400, detail="Falta la clave de " + provider + " en variables de entorno")
    if cost > 0 and usage_count(provider) + cost > CAPS[provider]:
        raise HTTPException(status_code=429, detail="Tope local de cuota gratuita alcanzado para " + provider)
    add_usage(provider, cost)
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            r = await client.get(url, headers=headers or {}, params=params or {})
    except Exception as e:
        raise HTTPException(status_code=502, detail="No se pudo conectar con " + provider + ": " + type(e).__name__)
    if r.status_code >= 400:
        raise HTTPException(status_code=502, detail=provider + " respondió HTTP " + str(r.status_code) + ": " + r.text[:300])
    return r.json()

async def cached_fetch(cache_key, ttl, force, provider, url, headers=None, params=None, cost=1):
    if not force:
        hit = cache_get(cache_key, ttl)
        if hit:
            return hit
    data = await fetch_json(provider, url, headers, params, cost)
    cache_set(cache_key, data)
    return {"source": "api", "age_seconds": 0, "data": data}


def api_errors(data):
    if isinstance(data, dict):
        errs = data.get("errors")
        if isinstance(errs, dict) and errs:
            return "; ".join(str(k) + ": " + str(v) for k, v in errs.items())
        if isinstance(errs, list) and errs:
            return "; ".join(str(e) for e in errs)
    return ""

def normalize_football_data(data, notice=""):
    rows = []
    for m in (data.get("matches") or []):
        score = ((m.get("score") or {}).get("fullTime") or {})
        rows.append({
            "fixture": {"id": m.get("id"), "date": m.get("utcDate"),
                        "status": {"short": m.get("status"), "elapsed": m.get("minute")}},
            "league": {"name": (m.get("competition") or {}).get("name")},
            "teams": {"home": {"name": (m.get("homeTeam") or {}).get("name")},
                      "away": {"name": (m.get("awayTeam") or {}).get("name")}},
            "goals": {"home": score.get("home"), "away": score.get("away")},
        })
    return {"response": rows, "notice": notice, "errors": {}}

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/api/status")
async def status(request: Request, test: int = 0):
    require_auth(request)
    out = {}
    tests = {
        "apiFootball": ("https://v3.football.api-sports.io/status", {"x-apisports-key": KEYS["apiFootball"]}, {}, 0),
        "oddsApi": ("https://api.the-odds-api.com/v4/sports", {}, {"apiKey": KEYS["oddsApi"]}, 0),
        "footballData": ("https://api.football-data.org/v4/competitions", {"X-Auth-Token": KEYS["footballData"]}, {}, 1),
        "oddsPapi": ("https://api.oddspapi.io/v4/sports", {}, {"apiKey": KEYS["oddsPapi"]}, 1),
        "sportmonks": ("https://api.sportmonks.com/v3/football/leagues", {}, {"api_token": KEYS["sportmonks"]}, 1),
        "footballOdds": ("https://footballoddsapi.com/v1/leagues", {"X-Api-Key": KEYS["footballOdds"]}, {}, 1),
    }
    for provider in KEYS:
        item = {"configured": bool(KEYS[provider]), "usage": usage_count(provider), "cap": CAPS[provider], "period": period_for(provider)}
        if test and KEYS[provider]:
            url, headers, params, cost = tests[provider]
            try:
                data = await fetch_json(provider, url, headers, params, cost)
                item["test"] = api_errors(data) or "ok"
                item["usage"] = usage_count(provider)
            except HTTPException as e:
                item["test"] = e.detail
        out[provider] = item
    return out

@app.get("/api/fixtures")
async def fixtures(request: Request, date: str = "", force: int = 0):
    require_auth(request)
    start = datetime.date.fromisoformat(date) if date else datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()
    end = start + datetime.timedelta(days=6)
    cache_key = "fixtures:v3:" + start.isoformat()
    if not force:
        hit = cache_get(cache_key, 6 * 3600)
        if hit:
            return hit
    if KEYS["footballData"]:
        try:
            data = await fetch_json("footballData", "https://api.football-data.org/v4/matches",
                {"X-Auth-Token": KEYS["footballData"]}, {"dateFrom": start.isoformat(), "dateTo": end.isoformat()})
            out = normalize_football_data(data, "Partidos de los próximos 7 días en las ligas gratuitas.")
            cache_set(cache_key, out)
            return {"source": "api", "age_seconds": 0, "data": out}
        except HTTPException:
            pass
    if KEYS["apiFootball"]:
        data = await fetch_json("apiFootball", "https://v3.football.api-sports.io/fixtures",
            {"x-apisports-key": KEYS["apiFootball"]}, {"date": start.isoformat(), "timezone": "Europe/Madrid"})
        if not api_errors(data):
            cache_set(cache_key, data)
            return {"source": "api", "age_seconds": 0, "data": data}
        out = {"response": [], "notice": api_errors(data), "errors": {}}
        return {"source": "api", "age_seconds": 0, "data": out}
    out = {"response": [], "errors": {"plan": "Falta una clave para partidos actuales."}}
    return {"source": "api", "age_seconds": 0, "data": out}

@app.get("/api/live")
async def live(request: Request, force: int = 0):
    require_auth(request)
    cache_key = "live:v3"
    if not force:
        hit = cache_get(cache_key, 300)
        if hit:
            return hit
    if KEYS["footballData"]:
        try:
            data = await fetch_json("footballData", "https://api.football-data.org/v4/matches",
                {"X-Auth-Token": KEYS["footballData"]}, {"status": "LIVE"})
            out = normalize_football_data(data, "Directo de la fuente gratuita. Puede ir con algo de retraso.")
            if out["response"]:
                cache_set(cache_key, out)
                return {"source": "api", "age_seconds": 0, "data": out}
        except HTTPException:
            pass
    if KEYS["apiFootball"]:
        data = await fetch_json("apiFootball", "https://v3.football.api-sports.io/fixtures",
            {"x-apisports-key": KEYS["apiFootball"]}, {"live": "all", "timezone": "Europe/Madrid"})
        if not api_errors(data):
            cache_set(cache_key, data)
            return {"source": "api", "age_seconds": 0, "data": data}
        out = {"response": [], "notice": api_errors(data), "errors": {}}
        return {"source": "api", "age_seconds": 0, "data": out}
    out = {"response": [], "response_note": "", "notice": "Ahora mismo no hay partidos en directo en las ligas gratuitas.", "errors": {}}
    return {"source": "api", "age_seconds": 0, "data": out}

@app.get("/api/predictions")
async def predictions(request: Request, fixture: int, force: int = 0):
    require_auth(request)
    return await cached_fetch("predictions:" + str(fixture), 12 * 3600, force, "apiFootball",
        "https://v3.football.api-sports.io/predictions",
        {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": fixture})

@app.get("/api/odds")
async def odds(request: Request, league: str = "soccer_spain_la_liga", force: int = 0):
    require_auth(request)
    if league not in LEAGUES:
        raise HTTPException(status_code=400, detail="Liga no permitida")
    return await cached_fetch("odds:v8:" + league, 900, force, "oddsApi",
        "https://api.the-odds-api.com/v4/sports/" + league + "/odds",
        {}, {"apiKey": KEYS["oddsApi"], "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}, cost=1)


@app.get("/api/odds-sports")
async def odds_sports(request: Request, force: int = 0):
    require_auth(request)
    return await cached_fetch("odds-sports:v8", 6 * 3600, force, "oddsApi",
        "https://api.the-odds-api.com/v4/sports", {}, {"apiKey": KEYS["oddsApi"]}, cost=0)

FEED_TITLES = {
    "bet365": "Bet365 (feed extra)", "kambi": "Kambi (feed extra)",
    "betsson": "Betsson (feed extra)", "altenar": "Altenar (feed extra)",
    "betby": "BETBY (feed extra)", "delasport": "Delasport (feed extra)",
    "betconstruct": "BetConstruct (feed extra)", "entain": "Entain (feed extra)",
    "flutter": "Flutter (feed extra)", "1xbet": "1xBet (feed extra)",
    "fonbet": "Fonbet (feed extra)", "williamhill": "William Hill (feed extra)",
    "draftkings": "DraftKings (feed extra)", "mansion": "M88 (feed extra)",
    "sbobet": "SBOBET (feed extra)", "bovada": "Bovada (feed extra)",
    "betway": "Betway (feed extra)", "betclic": "Betclic (feed extra)",
    "sportradar": "Sportradar (feed extra)", "coolbet": "Coolbet (feed extra)",
    "voibet": "Voi.Bet (feed extra)", "sx": "SX Bet (feed extra)",
    "polymarket": "Polymarket (feed extra)", "novig": "Novig (feed extra)",
}

def _iso_ms(value):
    try:
        return datetime.datetime.fromtimestamp(float(value) / 1000, datetime.timezone.utc).isoformat()
    except Exception:
        return None

def normalize_extra_event(f):
    if (f.get("status") or "prematch") != "prematch":
        return None
    home, away = f.get("home"), f.get("away")
    if not home or not away:
        return None
    books = []
    for feed, odds in (f.get("odds") or {}).items():
        if not isinstance(odds, dict):
            continue
        prices = odds.get("1x2")
        if not isinstance(prices, list) or len(prices) != 3:
            continue
        if any((not isinstance(p, (int, float))) or p <= 1 for p in prices):
            continue
        key = "betclic_es" if feed == "betclic" else feed
        books.append({
            "key": key,
            "title": FEED_TITLES.get(feed, feed + " (feed extra)"),
            "last_update": _iso_ms(odds.get("updated")),
            "markets": [{"key": "h2h", "outcomes": [
                {"name": home, "price": prices[0]},
                {"name": "Draw", "price": prices[1]},
                {"name": away, "price": prices[2]},
            ]}],
        })
    if not books:
        return None
    return {"home_team": home, "away_team": away,
            "commence_time": _iso_ms(f.get("kickoff")), "bookmakers": books}

@app.get("/api/extra-odds")
async def extra_odds(request: Request, league: str, force: int = 0):
    require_auth(request)
    cfg = EXTRA_LEAGUES.get(league)
    if not cfg:
        raise HTTPException(status_code=400, detail="Liga extra no permitida")
    cache_key = "footballodds:odds:v8"
    res = None if force else cache_get(cache_key, 900)
    if not res:
        data = await fetch_json("footballOdds", "https://footballoddsapi.com/v1/odds",
            {"X-Api-Key": KEYS["footballOdds"]}, {}, cost=1)
        cache_set(cache_key, data)
        res = {"source": "api", "age_seconds": 0, "data": data}
    banned = ["women", "femen", "u17", "u19", "u20", "u21", "u23", "reserve", "cup", "copa", "second", "liga 2", "2. liga", "division 2"]
    out = []
    for f in ((res.get("data") or {}).get("fixtures") or []):
        country = str(f.get("country") or "").strip().lower()
        name = str(f.get("league") or "").strip().lower()
        if country not in cfg["countries"]:
            continue
        if any(b in name for b in banned):
            continue
        if not any(t in name for t in cfg["terms"]):
            continue
        ev = normalize_extra_event(f)
        if ev:
            out.append(ev)
    return {"source": res.get("source", "api"), "age_seconds": res.get("age_seconds", 0), "data": out}

@app.get("/api/standings")
async def standings(request: Request, code: str = "PD", force: int = 0):
    require_auth(request)
    if code not in STANDINGS_CODES:
        raise HTTPException(status_code=400, detail="Competición no permitida")
    return await cached_fetch("standings:" + code, 12 * 3600, force, "footballData",
        "https://api.football-data.org/v4/competitions/" + code + "/standings",
        {"X-Auth-Token": KEYS["footballData"]}, {})

@app.get("/api/oddspapi/tournaments")
async def oddspapi_tournaments(request: Request, force: int = 0):
    require_auth(request)
    return await cached_fetch("oddspapi:tournaments", 24 * 3600, force, "oddsPapi",
        "https://api.oddspapi.io/v4/tournaments", {}, {"apiKey": KEYS["oddsPapi"]})

@app.get("/api/oddspapi/fixtures")
async def oddspapi_fixtures(request: Request, tournamentId: str, force: int = 0):
    require_auth(request)
    return await cached_fetch("oddspapi:fixtures:" + tournamentId, 6 * 3600, force, "oddsPapi",
        "https://api.oddspapi.io/v4/fixtures", {}, {"apiKey": KEYS["oddsPapi"], "tournamentId": tournamentId})

@app.get("/api/oddspapi/odds")
async def oddspapi_odds(request: Request, fixtureId: str, force: int = 0):
    require_auth(request)
    return await cached_fetch("oddspapi:odds:" + fixtureId, 3600, force, "oddsPapi",
        "https://api.oddspapi.io/v4/odds", {}, {"apiKey": KEYS["oddsPapi"], "fixtureId": fixtureId})

@app.get("/api/sportmonks/fixtures")
async def sportmonks_fixtures(request: Request, date: str = "", force: int = 0):
    require_auth(request)
    if not date:
        date = datetime.datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d")
    return await cached_fetch("sportmonks:" + date, 6 * 3600, force, "sportmonks",
        "https://api.sportmonks.com/v3/football/fixtures/date/" + date,
        {}, {"api_token": KEYS["sportmonks"], "include": "participants;scores;state;league"})

HTML = r"""
<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Panel Value Bets</title>
<style>
body{font-family:system-ui,sans-serif;background:#0b1220;color:#e8eefc;margin:0;padding:16px}
h1{font-size:24px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.card{background:#131c30;border:1px solid #26365c;border-radius:14px;padding:14px;margin:12px 0}
button,select,input{background:#1d2a47;color:#fff;border:1px solid #38507f;border-radius:9px;padding:9px;margin:4px}
button{cursor:pointer;background:#2563eb;border:0}.ok{color:#4ade80}.warn{color:#fbbf24}.bad{color:#f87171}.muted{color:#9fb0d0}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:7px;border-bottom:1px solid #26365c;text-align:left}
</style></head><body>
<h1>Panel Value Bets</h1>
<p class="muted">Backend externo con caché y control de cuota para planes gratuitos. Versión 8: 80 competiciones, 67 de la fuente principal y 13 extra de Europa. Filtro España limpio.</p>
<div class="card"><h2>Conexiones</h2><div id="status">Cargando…</div>
<button onclick="loadStatus(1)">Probar claves</button></div>
<div class="card"><h2>Partidos y directo</h2>
<button onclick="loadFixtures()">Próximos partidos</button>
<button onclick="loadLive()">Directo</button>
<label><input type="checkbox" id="autoLive"> Auto directo cada 5 min</label>
<div id="fixtures"></div></div>
<div class="card"><h2>Cuotas</h2>
<select id="league"><optgroup label="España"><option value="soccer_spain_la_liga">LaLiga</option><option value="soccer_spain_segunda_division">Segunda</option><option value="soccer_spain_copa_del_rey">Copa del Rey</option></optgroup><optgroup label="Inglaterra"><option value="soccer_epl">Premier League</option><option value="soccer_efl_champ">Championship</option><option value="soccer_england_league1">League One</option><option value="soccer_england_league2">League Two</option><option value="soccer_fa_cup">FA Cup</option><option value="soccer_england_efl_cup">EFL Cup</option><option value="soccer_england_efl_trophy">EFL Trophy</option></optgroup><optgroup label="Italia"><option value="soccer_italy_serie_a">Serie A</option><option value="soccer_italy_serie_b">Serie B</option><option value="soccer_italy_coppa_italia">Coppa Italia</option></optgroup><optgroup label="Alemania"><option value="soccer_germany_bundesliga">Bundesliga</option><option value="soccer_germany_bundesliga2">Bundesliga 2</option><option value="soccer_germany_dfb_pokal">DFB Pokal</option><option value="soccer_germany_liga3">Liga 3 Alemania</option><option value="soccer_germany_bundesliga_women">Bundesliga femenina</option></optgroup><optgroup label="Francia"><option value="soccer_france_ligue_one">Ligue 1</option><option value="soccer_france_ligue_two">Ligue 2</option><option value="soccer_france_coupe_de_france">Copa de Francia</option></optgroup><optgroup label="Resto de Europa"><option value="soccer_netherlands_eredivisie">Eredivisie</option><option value="soccer_portugal_primeira_liga">Primeira Liga</option><option value="soccer_belgium_first_div">Bélgica</option><option value="soccer_spl">Escocia</option><option value="soccer_austria_bundesliga">Austria</option><option value="soccer_switzerland_superleague">Suiza</option><option value="soccer_turkey_super_league">Turquía</option><option value="soccer_greece_super_league">Grecia</option><option value="soccer_poland_ekstraklasa">Polonia</option><option value="soccer_denmark_superliga">Dinamarca</option><option value="soccer_norway_eliteserien">Noruega</option><option value="soccer_sweden_allsvenskan">Suecia</option><option value="soccer_sweden_superettan">Superettan Suecia</option><option value="soccer_finland_veikkausliiga">Finlandia</option><option value="soccer_league_of_ireland">Irlanda</option><option value="soccer_russia_premier_league">Rusia</option></optgroup><optgroup label="UEFA y selecciones Europa"><option value="soccer_uefa_champs_league">Champions League</option><option value="soccer_uefa_europa_league">Europa League</option><option value="soccer_uefa_europa_conference_league">Conference League</option><option value="soccer_uefa_nations_league">Nations League</option><option value="soccer_uefa_champs_league_qualification">Previa Champions</option><option value="soccer_uefa_champs_league_women">Champions femenina</option><option value="soccer_uefa_european_championship">Eurocopa</option><option value="soccer_uefa_euro_qualification">Clasificación Eurocopa</option><option value="soccer_fifa_world_cup_qualifiers_europe">Clasificación Mundial Europa</option></optgroup><optgroup label="Extra Europa (segunda fuente)"><option value="extra:chequia">Chequia extra</option><option value="extra:croacia">Croacia extra</option><option value="extra:serbia">Serbia extra</option><option value="extra:rumania">Rumanía extra</option><option value="extra:hungria">Hungría extra</option><option value="extra:eslovaquia">Eslovaquia extra</option><option value="extra:eslovenia">Eslovenia extra</option><option value="extra:bulgaria">Bulgaria extra</option><option value="extra:ucrania">Ucrania extra</option><option value="extra:israel">Israel extra</option><option value="extra:chipre">Chipre extra</option><option value="extra:islandia">Islandia extra</option><option value="extra:estonia">Estonia extra</option></optgroup><optgroup label="Resto del mundo"><option value="soccer_usa_mls">MLS</option><option value="soccer_mexico_ligamx">Liga MX</option><option value="soccer_brazil_campeonato">Brasil Serie A</option><option value="soccer_brazil_serie_b">Brasil Serie B</option><option value="soccer_argentina_primera_division">Argentina</option><option value="soccer_chile_campeonato">Chile</option><option value="soccer_conmebol_copa_libertadores">Libertadores</option><option value="soccer_conmebol_copa_sudamericana">Sudamericana</option><option value="soccer_japan_j_league">Japón</option><option value="soccer_korea_kleague1">Corea del Sur</option><option value="soccer_australia_aleague">Australia</option><option value="soccer_saudi_arabia_pro_league">Arabia Saudí</option><option value="soccer_china_superleague">China</option><option value="soccer_africa_cup_of_nations">Copa África</option><option value="soccer_fifa_world_cup">Mundial</option><option value="soccer_fifa_world_cup_qualifiers_south_america">Clasificación Mundial Sudamérica</option><option value="soccer_fifa_world_cup_womens">Mundial femenino</option><option value="soccer_fifa_club_world_cup">Mundial de Clubes</option><option value="soccer_concacaf_gold_cup">Copa Oro</option><option value="soccer_concacaf_leagues_cup">Leagues Cup</option><option value="soccer_conmebol_copa_america">Copa América</option></optgroup></select><button onclick="loadOdds()">Cargar liga</button><button onclick="loadOdds(1)">Actualizar liga</button><label><input type="checkbox" id="onlySpain" checked onchange="toggleSpain()"> Solo España/Betfair</label>
<div><button onclick="scanOdds('principales')">Escanear principales (12)</button><button onclick="scanOdds('europa')">Escanear Europa (59)</button><button onclick="scanOdds('todo')">Escanear todo (80)</button></div>
<p class="muted">Cada liga principal sin caché gasta 1 llamada, pero el escaneo salta las que están fuera de temporada. La caché dura 15 minutos. Las 13 extra comparten 1 llamada de la segunda fuente y en modo gratuito pueden ir unos 15 minutos tarde: salen en ámbar, nunca en verde. Para uso diario, escanea principales.</p><div id="odds"></div></div>
<div class="card"><h2>Clasificación</h2>
<select id="code"><option>PD</option><option>PL</option><option>SA</option><option>BL1</option><option>FL1</option><option>CL</option><option>DED</option><option>PPL</option><option>ELC</option><option>BSA</option></select>
<button onclick="loadStandings()">Cargar</button><div id="standings"></div></div>
<div class="card"><h2>Calculadora value</h2>
<input id="prob" type="number" step="0.1" placeholder="Prob. modelo %">
<input id="price" type="number" step="0.01" placeholder="Cuota">
<input id="bank" type="number" step="1" placeholder="Bank">
<button onclick="calc()">Calcular</button><div id="calcOut"></div></div>
<script>
let timer=null;
async function api(path){
  let headers={};
  const pw=sessionStorage.getItem('appPassword')||'';
  if(pw) headers['x-app-password']=pw;
  let r=await fetch(path,{headers});
  if(r.status===401){
    const p=prompt('Contraseña de la app');
    if(p){sessionStorage.setItem('appPassword',p);return api(path);}
  }
  const data=await r.json();
  if(!r.ok) throw new Error(data.detail||('HTTP '+r.status));
  return data;
}
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
async function loadStatus(test=0){
  const el=document.getElementById('status');
  try{
    const s=await api('/api/status?test='+test);
    el.innerHTML=Object.entries(s).map(([k,v])=>'<div>'+esc(k)+': '+(v.configured?'<span class="ok">configurada</span>':'<span class="bad">sin clave</span>')+' · uso '+v.usage+'/'+v.cap+(v.test?' · prueba: '+esc(v.test):'')+'</div>').join('');
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function renderFixtures(res,el){
  const errs=res.data.errors&&Object.keys(res.data.errors).length?Object.values(res.data.errors).join(' '):'';
  const notice=res.data.notice||'';
  const rows=(res.data.response||[]).slice(0,120).map(x=>{
    const f=x.fixture||{},t=x.teams||{},g=x.goals||{},l=x.league||{};
    const when=f.date?new Date(f.date).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
    return '<tr><td>'+esc(when)+'</td><td>'+esc(l.name)+'</td><td>'+esc(t.home?.name)+' - '+esc(t.away?.name)+'</td><td>'+esc(g.home??'-')+'-'+esc(g.away??'-')+'</td><td>'+esc(f.status?.short)+' '+esc(f.status?.elapsed??'')+'</td><td>'+esc(f.id)+'</td></tr>';
  }).join('');
  el.innerHTML='<p class="muted">Fuente: '+res.source+' · antigüedad '+res.age_seconds+'s</p>'+(errs?'<p class="bad">'+esc(errs)+'</p>':'')+(notice?'<p class="muted">'+esc(notice)+'</p>':'')+'<table><tr><th>Fecha</th><th>Liga</th><th>Partido</th><th>Marcador</th><th>Estado</th><th>ID</th></tr>'+rows+'</table>';
}
async function loadFixtures(){const el=document.getElementById('fixtures');el.textContent='Cargando…';try{renderFixtures(await api('/api/fixtures'),el);}catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}}
async function loadLive(){const el=document.getElementById('fixtures');el.textContent='Cargando…';try{renderFixtures(await api('/api/live'),el);}catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}}
const SCAN_GROUPS={"principales": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_epl", "soccer_italy_serie_a", "soccer_germany_bundesliga", "soccer_france_ligue_one", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_efl_champ"], "europa": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_spain_copa_del_rey", "soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2", "soccer_fa_cup", "soccer_england_efl_cup", "soccer_england_efl_trophy", "soccer_italy_serie_a", "soccer_italy_serie_b", "soccer_italy_coppa_italia", "soccer_germany_bundesliga", "soccer_germany_bundesliga2", "soccer_germany_dfb_pokal", "soccer_germany_liga3", "soccer_germany_bundesliga_women", "soccer_france_ligue_one", "soccer_france_ligue_two", "soccer_france_coupe_de_france", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_belgium_first_div", "soccer_spl", "soccer_austria_bundesliga", "soccer_switzerland_superleague", "soccer_turkey_super_league", "soccer_greece_super_league", "soccer_poland_ekstraklasa", "soccer_denmark_superliga", "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_sweden_superettan", "soccer_finland_veikkausliiga", "soccer_league_of_ireland", "soccer_russia_premier_league", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_uefa_nations_league", "soccer_uefa_champs_league_qualification", "soccer_uefa_champs_league_women", "soccer_uefa_european_championship", "soccer_uefa_euro_qualification", "soccer_fifa_world_cup_qualifiers_europe", "extra:chequia", "extra:croacia", "extra:serbia", "extra:rumania", "extra:hungria", "extra:eslovaquia", "extra:eslovenia", "extra:bulgaria", "extra:ucrania", "extra:israel", "extra:chipre", "extra:islandia", "extra:estonia"], "todo": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_spain_copa_del_rey", "soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2", "soccer_fa_cup", "soccer_england_efl_cup", "soccer_england_efl_trophy", "soccer_italy_serie_a", "soccer_italy_serie_b", "soccer_italy_coppa_italia", "soccer_germany_bundesliga", "soccer_germany_bundesliga2", "soccer_germany_dfb_pokal", "soccer_germany_liga3", "soccer_germany_bundesliga_women", "soccer_france_ligue_one", "soccer_france_ligue_two", "soccer_france_coupe_de_france", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_belgium_first_div", "soccer_spl", "soccer_austria_bundesliga", "soccer_switzerland_superleague", "soccer_turkey_super_league", "soccer_greece_super_league", "soccer_poland_ekstraklasa", "soccer_denmark_superliga", "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_sweden_superettan", "soccer_finland_veikkausliiga", "soccer_league_of_ireland", "soccer_russia_premier_league", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_uefa_nations_league", "soccer_uefa_champs_league_qualification", "soccer_uefa_champs_league_women", "soccer_uefa_european_championship", "soccer_uefa_euro_qualification", "soccer_fifa_world_cup_qualifiers_europe", "extra:chequia", "extra:croacia", "extra:serbia", "extra:rumania", "extra:hungria", "extra:eslovaquia", "extra:eslovenia", "extra:bulgaria", "extra:ucrania", "extra:israel", "extra:chipre", "extra:islandia", "extra:estonia", "soccer_usa_mls", "soccer_mexico_ligamx", "soccer_brazil_campeonato", "soccer_brazil_serie_b", "soccer_argentina_primera_division", "soccer_chile_campeonato", "soccer_conmebol_copa_libertadores", "soccer_conmebol_copa_sudamericana", "soccer_japan_j_league", "soccer_korea_kleague1", "soccer_australia_aleague", "soccer_saudi_arabia_pro_league", "soccer_china_superleague", "soccer_africa_cup_of_nations", "soccer_fifa_world_cup", "soccer_fifa_world_cup_qualifiers_south_america", "soccer_fifa_world_cup_womens", "soccer_fifa_club_world_cup", "soccer_concacaf_gold_cup", "soccer_concacaf_leagues_cup", "soccer_conmebol_copa_america"]};
let lastAnalysed=null,lastMeta='';
function leagueLabel(key){const o=document.querySelector('#league option[value="'+key+'"]');return o?o.textContent:key;}
function analyseOdds(events,league,delayed=false){
    const spainLikely=new Set(['sport888','betsson','williamhill','winamax_es','betclic_es']);
    const groupOf=k=>k.startsWith('unibet')?'unibet':(k.startsWith('winamax')?'winamax':(k.startsWith('sport888')?'sport888':(k.startsWith('betclic')?'betclic':k)));
    return (events||[]).map(ev=>{
      const offers={}; const books=[];
      (ev.bookmakers||[]).forEach(b=>{
        const m=(b.markets||[]).find(x=>x.key==='h2h');
        if(!m||!m.outcomes||m.outcomes.length<2) return;
        const prices={};
        const updated=b.last_update?Date.parse(b.last_update):null;
        m.outcomes.forEach(o=>{
          prices[o.name]=o.price;
          const exchange=(b.key==='betfair_ex_eu'||b.key==='matchbook');
          const effective=exchange?1+(o.price-1)*0.98:o.price;
          if(!offers[o.name]) offers[o.name]=[];
          offers[o.name].push({price:o.price,effective,book:b.title,key:b.key,group:groupOf(b.key),exchange,updated});
        });
        const over=Object.values(prices).reduce((a,p)=>a+1/p,0);
        books.push({key:b.key,title:b.title,prices,over,updated});
      });
      Object.values(offers).forEach(list=>list.sort((a,b)=>{
        const d=b.effective-a.effective;
        if(Math.abs(d)>1e-9) return d;
        const pa=spainLikely.has(a.key)?0:(a.key==='betfair_ex_eu'?1:2);
        const pb=spainLikely.has(b.key)?0:(b.key==='betfair_ex_eu'?1:2);
        return pa-pb;
      }));
      const ref=books.find(b=>b.key==='pinnacle')||books.find(b=>b.key==='sbobet')||books.find(b=>b.key==='betfair_ex_eu')||books.find(b=>b.key==='matchbook')||books.slice().sort((a,b)=>a.over-b.over)[0];
      const newest=Math.max(...books.map(b=>b.updated||0),0);
      const staleFor=o=>!!(o&&o.updated&&((newest&&newest-o.updated>3*3600*1000)||Date.now()-o.updated>3*3600*1000));
      const lines=Object.entries(offers).map(([name,list])=>{
        const v=list[0], second=list.find(o=>o.group!==v.group)||null;
        const bestSpain=list.find(o=>spainLikely.has(o.key))||null;
        const secondSpain=bestSpain?list.find(o=>spainLikely.has(o.key)&&o.group!==bestSpain.group)||null:null;
        const betfair=list.find(o=>o.key==='betfair_ex_eu')||null;
        let fair=null,edge=null,secondEdge=null,spainEdge=null,secondSpainEdge=null,betfairEdge=null,refPrice=null;
        if(ref&&ref.prices[name]){
          refPrice=ref.prices[name];
          fair=(1/refPrice)/ref.over;
          edge=fair*v.effective-1;
          if(second) secondEdge=fair*second.effective-1;
          if(bestSpain) spainEdge=fair*bestSpain.effective-1;
          if(secondSpain) secondSpainEdge=fair*secondSpain.effective-1;
          if(betfair) betfairEdge=fair*betfair.effective-1;
        }
        let head=v,headEdge=edge,status='',reason='',cls='muted',score=Math.max(edge??-9,spainEdge??-9,betfairEdge??-9);
        if(bestSpain&&(spainEdge===null||spainEdge>=0.015||!(betfairEdge>=0.03))){head=bestSpain;headEdge=spainEdge;}
        else if(betfair&&betfairEdge>=0.03){head=betfair;headEdge=betfairEdge;}
        else if(bestSpain){head=bestSpain;headEdge=spainEdge;}
        if(!delayed&&spainEdge!==null&&spainEdge>=0.03&&spainEdge<=0.12&&secondSpainEdge!==null&&secondSpainEdge>=0.03&&!staleFor(bestSpain)){
          head=bestSpain;headEdge=spainEdge;status='VALUE probable España';cls='ok';score=10+spainEdge;
        }else if(spainEdge!==null&&spainEdge>=0.03){
          head=bestSpain;headEdge=spainEdge;status='REVISAR';cls='warn';score=5+Math.min(spainEdge,0.12);
          reason=delayed?'fuente extra con posible retraso, comprobar cuota actual':(spainEdge>0.12?'edge demasiado alto':(staleFor(bestSpain)?'cuota antigua':'sin confirmación española'));
        }else if(betfairEdge!==null&&betfairEdge>=0.03){
          head=betfair;headEdge=betfairEdge;status='REVISAR';cls='warn';score=4+Math.min(betfairEdge,0.12);
          reason=betfairEdge>0.12?'edge demasiado alto':(staleFor(betfair)?'cuota antigua':'comprobar cuota y liquidez en Betfair.es');
        }else if(edge!==null&&edge>=0.03){
          status='REVISAR';cls='warn';score=3+Math.min(edge,0.12);
          reason=edge>0.12?'edge demasiado alto':'value solo en casa no española';
        }else if(headEdge!==null&&headEdge>=0.015){cls='';}
        return {name,v,second,bestSpain,secondSpain,betfair,head,headEdge,fair,edge,secondEdge,spainEdge,secondSpainEdge,betfairEdge,refPrice,status,reason,cls,score};
      }).sort((a,b)=>b.score-a.score);
      return {ev,lines,ref,league,maxScore:Math.max(...lines.map(x=>x.score),-9)};
    }).sort((a,b)=>b.maxScore-a.maxScore);
}
function renderOdds(analysed,meta){
    const el=document.getElementById('odds');
    const fmtEdge=e=>e===null||e===undefined?'':(e>=0?'+':'')+(e*100).toFixed(1)+'%';
    const allLines=analysed.flatMap(x=>x.lines);
    const greenCount=allLines.filter(x=>x.cls==='ok').length;
    const warnCount=allLines.filter(x=>x.cls==='warn').length;
    const onlySpain=document.getElementById('onlySpain')&&document.getElementById('onlySpain').checked;
    const isShown=x=>!onlySpain||(x.spainEdge!==null&&x.spainEdge>=0.03)||(x.betfairEdge!==null&&x.betfairEdge>=0.03);
    const visibleCount=allLines.filter(isShown).length;
    const rows=analysed.map(({ev,lines,ref,league})=>{
      const shown=lines.filter(isShown);
      if(!shown.length) return '';
      const when=ev.commence_time?new Date(ev.commence_time).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
      const txt=shown.map(x=>{
        const label=x.name==='Draw'?'Empate':x.name;
        const edgeTxt=x.fair===null?'':' · justa '+(x.fair*100).toFixed(1)+'% · edge '+fmtEdge(x.headEdge);
        const statusTxt=x.status?' · '+x.status+(x.reason?': '+x.reason:''):'';
        let generalTxt='';
        if(!onlySpain){
          generalTxt=x.v===x.head
            ?(x.second?'2ª general: '+x.second.price+' ('+esc(x.second.book)+') · edge '+fmtEdge(x.secondEdge):'Sin segunda casa')
            :'Mejor general: '+x.v.price+' ('+esc(x.v.book)+') · edge '+fmtEdge(x.edge)+(x.second?' · 2ª: '+x.second.price+' ('+esc(x.second.book)+') · edge '+fmtEdge(x.secondEdge):'');
        }
        let spainTxt='';
        if(!x.bestSpain) spainTxt='Sin casa española en el feed';
        else if(x.head===x.bestSpain) spainTxt=x.secondSpain?'Confirmación España: '+x.secondSpain.price+' ('+esc(x.secondSpain.book)+') · edge '+fmtEdge(x.secondSpainEdge):'Sin segunda casa española en el feed';
        else spainTxt='Mejor española: '+x.bestSpain.price+' ('+esc(x.bestSpain.book)+') · edge '+fmtEdge(x.spainEdge)+(x.secondSpain?' · 2ª española: '+x.secondSpain.price+' ('+esc(x.secondSpain.book)+') · edge '+fmtEdge(x.secondSpainEdge):'');
        const betfairTxt=(x.betfair&&x.head!==x.betfair)?'Betfair EU: '+x.betfair.price+' · edge '+fmtEdge(x.betfairEdge)+' (comprobar .es)':'';
        const refTxt=x.refPrice?'referencia: '+x.refPrice:'';
        const commissionTxt=x.head.exchange?'edge tras comisión 2% aprox.':'';
        const ageTxt=x.head.updated?'cuota hace '+Math.max(0,Math.round((Date.now()-x.head.updated)/60000))+' min':'';
        const details=[generalTxt,spainTxt,betfairTxt,[refTxt,commissionTxt,ageTxt].filter(Boolean).join(' · ')].filter(Boolean).join('<br>');
        return '<div class="'+x.cls+'">'+esc(label)+': <b>'+x.head.price+'</b> ('+esc(x.head.book)+')'+edgeTxt+statusTxt+'<br><span class="muted">'+details+'</span></div>';
      }).join('');
      return '<tr><td>'+esc(when)+'<br><span class="muted">'+esc(league)+'</span><br><b>'+esc(ev.home_team)+' - '+esc(ev.away_team)+'</b>'+(ref?'<br><span class="muted">Referencia: '+esc(ref.title)+'</span>':'')+'</td><td>'+txt+'</td></tr>';
    }).filter(Boolean).join('');
    el.innerHTML='<p class="muted">'+esc(meta)+' · <b>Resumen: '+greenCount+' verdes · '+warnCount+' revisar · '+visibleCount+' filas visibles · '+analysed.length+' partidos</b>. Verde: edge 3-12% y otra casa española también 3% o más. Betfair sale ámbar porque el feed europeo puede no coincidir con la liquidez española. Comprueba siempre la cuota exacta en la casa .es.</p>'+(rows?'<table>'+rows+'</table>':'<p class="warn">Sin filas accionables España/Betfair con edge 3% o más.</p>');
}
function toggleSpain(){if(lastAnalysed) renderOdds(lastAnalysed,lastMeta);}
async function loadOdds(force=0){
  const el=document.getElementById('odds');el.textContent='Cargando…';
  try{
    const key=document.getElementById('league').value;
    const extra=key.startsWith('extra:');
    const path=extra?('/api/extra-odds?league='+encodeURIComponent(key)+(force?'&force=1':'')):('/api/odds?league='+key+(force?'&force=1':''));
    const res=await api(path);
    lastAnalysed=analyseOdds(res.data||[],leagueLabel(key),extra);
    lastMeta='Fuente: '+res.source+' · antigüedad '+res.age_seconds+'s · '+leagueLabel(key)+(extra?' · segunda fuente, posible retraso':'');
    renderOdds(lastAnalysed,lastMeta);
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
async function scanOdds(group){
  const keys=SCAN_GROUPS[group]||[];
  if(!confirm('Escanear '+keys.length+' competiciones puede gastar hasta '+keys.filter(k=>!k.startsWith('extra:')).length+' llamadas de la fuente principal si están en temporada y sin caché. Las extra comparten 1 llamada. ¿Seguir?')) return;
  const el=document.getElementById('odds');
  let active=null;
  try{
    const sports=await api('/api/odds-sports');
    active=new Set((sports.data||[]).filter(x=>x&&x.active!==false).map(x=>x.key));
    if(!active.size) active=null;
  }catch(e){active=null;}
  const todo=keys.filter(k=>k.startsWith('extra:')||!active||active.has(k));
  const skipped=keys.length-todo.length;
  let analysed=[],errors=0,fromCache=0,fromApi=0,extraDone=false;
  for(let i=0;i<todo.length;i++){
    const key=todo[i], extra=key.startsWith('extra:');
    el.innerHTML='<p class="muted">Escaneando '+(i+1)+'/'+todo.length+': '+esc(leagueLabel(key))+'…</p>';
    try{
      const res=await api(extra?('/api/extra-odds?league='+encodeURIComponent(key)):('/api/odds?league='+key));
      if(res.source==='cache') fromCache++; else if(extra){ if(!extraDone){fromApi++; extraDone=true;} } else fromApi++;
      analysed=analysed.concat(analyseOdds(res.data||[],leagueLabel(key),extra));
    }catch(e){errors++;}
  }
  analysed.sort((a,b)=>b.maxScore-a.maxScore);
  lastAnalysed=analysed;
  lastMeta='Escaneo '+group+': '+todo.length+' competiciones'+(skipped?' · '+skipped+' fuera de temporada saltadas':'')+' · '+fromApi+' llamadas nuevas · '+fromCache+' desde caché'+(errors?' · '+errors+' sin datos':'');
  renderOdds(lastAnalysed,lastMeta);
  loadStatus(0);
}
async function loadStandings(){
  const el=document.getElementById('standings');el.textContent='Cargando…';
  try{
    const res=await api('/api/standings?code='+document.getElementById('code').value);
    const table=res.data.standings?.[0]?.table||[];
    el.innerHTML='<table>'+table.map(r=>'<tr><td>'+r.position+'</td><td>'+esc(r.team?.name)+'</td><td>'+r.points+'</td><td>'+r.won+'-'+r.draw+'-'+r.lost+'</td></tr>').join('')+'</table>';
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function calc(){
  const p=parseFloat(document.getElementById('prob').value)/100;
  const o=parseFloat(document.getElementById('price').value);
  const bank=parseFloat(document.getElementById('bank').value)||0;
  const edge=p*o-1;
  const kelly=o>1?Math.max(0,(p*o-1)/(o-1)):0;
  document.getElementById('calcOut').innerHTML='Edge: <b>'+(edge*100).toFixed(2)+'%</b> · Kelly completo: '+(kelly*100).toFixed(2)+'% · Kelly 1/4: '+(bank*kelly/4).toFixed(2)+' €';
}
document.getElementById('autoLive').addEventListener('change',e=>{
  if(timer) clearInterval(timer);
  if(e.target.checked){loadLive();timer=setInterval(loadLive,300000);}
});
loadStatus(0);
</script></body></html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML
