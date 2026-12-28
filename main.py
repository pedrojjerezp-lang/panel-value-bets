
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
            "fixture": {"id": m.get("id"), "source": "footballData", "date": m.get("utcDate"),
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

@app.get("/api/fixture-events")
async def fixture_events(request: Request, fixture: int, force: int = 0):
    require_auth(request)
    return await cached_fetch("fixture-events:v10:" + str(fixture), 120, force, "apiFootball",
        "https://v3.football.api-sports.io/fixtures/events",
        {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": fixture})

@app.get("/api/fixture-statistics")
async def fixture_statistics(request: Request, fixture: int, force: int = 0):
    require_auth(request)
    return await cached_fetch("fixture-statistics:v10:" + str(fixture), 120, force, "apiFootball",
        "https://v3.football.api-sports.io/fixtures/statistics",
        {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": fixture})

@app.get("/api/team-search")
async def team_search(request: Request, name: str, force: int = 0):
    require_auth(request)
    name = name.strip()
    if len(name) < 3 or len(name) > 60:
        raise HTTPException(status_code=400, detail="Escribe al menos 3 letras del equipo")
    return await cached_fetch("team-search:v10:" + name.lower(), 7 * 24 * 3600, force, "apiFootball",
        "https://v3.football.api-sports.io/teams",
        {"x-apisports-key": KEYS["apiFootball"]}, {"search": name})

@app.get("/api/team-last")
async def team_last(request: Request, team: int, force: int = 0):
    require_auth(request)
    if team <= 0:
        raise HTTPException(status_code=400, detail="Equipo no permitido")
    return await cached_fetch("team-last:v10:" + str(team), 6 * 3600, force, "apiFootball",
        "https://v3.football.api-sports.io/fixtures",
        {"x-apisports-key": KEYS["apiFootball"]}, {"team": team, "last": 10, "timezone": "Europe/Madrid"})

@app.get("/api/h2h")
async def h2h(request: Request, home: int, away: int, force: int = 0):
    require_auth(request)
    if home <= 0 or away <= 0 or home == away:
        raise HTTPException(status_code=400, detail="Equipos no permitidos")
    return await cached_fetch("h2h:v10:" + str(home) + "-" + str(away), 12 * 3600, force, "apiFootball",
        "https://v3.football.api-sports.io/fixtures/headtohead",
        {"x-apisports-key": KEYS["apiFootball"]}, {"h2h": str(home) + "-" + str(away), "last": 10, "timezone": "Europe/Madrid"})

@app.get("/api/odds")
async def odds(request: Request, league: str = "soccer_spain_la_liga", force: int = 0):
    require_auth(request)
    if league not in LEAGUES:
        raise HTTPException(status_code=400, detail="Liga no permitida")
    return await cached_fetch("odds:v8:" + league, 900, force, "oddsApi",
        "https://api.the-odds-api.com/v4/sports/" + league + "/odds",
        {}, {"apiKey": KEYS["oddsApi"], "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}, cost=1)


@app.get("/api/event-markets")
async def event_markets(request: Request, league: str, event: str, force: int = 0):
    require_auth(request)
    if league not in LEAGUES:
        raise HTTPException(status_code=400, detail="Liga no permitida")
    if not event or len(event) > 80 or any(not (c.isalnum() or c in "-_") for c in event):
        raise HTTPException(status_code=400, detail="Partido no permitido")
    markets = "totals,spreads,btts,alternate_totals_corners,alternate_totals_cards"
    return await cached_fetch("event-markets:v9:" + league + ":" + event, 1800, force, "oddsApi",
        "https://api.the-odds-api.com/v4/sports/" + league + "/events/" + event + "/odds",
        {}, {"apiKey": KEYS["oddsApi"], "regions": "eu", "markets": markets, "oddsFormat": "decimal"}, cost=5)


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
<title>Panel Value Bets Suite</title>
<style>
body{font-family:system-ui,sans-serif;background:#0b1220;color:#e8eefc;margin:0;padding:16px}
h1{font-size:24px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.card{background:#131c30;border:1px solid #26365c;border-radius:14px;padding:14px;margin:12px 0}
button,select,input{background:#1d2a47;color:#fff;border:1px solid #38507f;border-radius:9px;padding:9px;margin:4px}
button{cursor:pointer;background:#2563eb;border:0}.ok{color:#4ade80}.warn{color:#fbbf24}.bad{color:#f87171}.muted{color:#9fb0d0}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:7px;border-bottom:1px solid #26365c;text-align:left}details{margin-top:8px}summary{cursor:pointer;color:#93c5fd;font-weight:700}.prob{margin-top:8px;line-height:1.5}.prob .sec{margin-top:7px}
</style></head><body>
<h1>Panel Value Bets Suite</h1>
<p class="muted">Backend externo con caché y control de cuota para planes gratuitos. Versión 10 tipo suite: prepartido, explorador, directo, H2H, sistemas, alarmas y perfiles. 80 competiciones.</p>
<div class="card"><button onclick="go('prepartido')">Prepartido</button><button onclick="go('explorador')">Explorador H2H</button><button onclick="go('directo')">Directo</button><button onclick="go('sistemas')">Sistemas</button><button onclick="go('alarmas')">Alarmas</button><button onclick="go('clasificacion')">Clasificación</button><button onclick="go('calculadora')">Calculadora</button></div>
<div class="card" id="conexiones"><h2>Conexiones</h2><div id="status">Cargando…</div>
<button onclick="loadStatus(1)">Probar claves</button></div>
<div class="card" id="directo"><h2>Partidos y directo</h2>
<button onclick="loadFixtures()">Próximos partidos</button>
<button onclick="loadLive()">Directo</button>
<label><input type="checkbox" id="autoLive"> Auto directo cada 5 min</label>
<div><input id="liveSearch" placeholder="Buscar equipo o liga" oninput="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"><input id="liveMinute" type="number" placeholder="Minuto mínimo" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"><input id="liveScore" placeholder="Marcador ej. 0-0" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div id="fixtures"></div></div>
<div class="card" id="prepartido"><h2>Prepartido y escáner value</h2>
<select id="league"><optgroup label="España"><option value="soccer_spain_la_liga">LaLiga</option><option value="soccer_spain_segunda_division">Segunda</option><option value="soccer_spain_copa_del_rey">Copa del Rey</option></optgroup><optgroup label="Inglaterra"><option value="soccer_epl">Premier League</option><option value="soccer_efl_champ">Championship</option><option value="soccer_england_league1">League One</option><option value="soccer_england_league2">League Two</option><option value="soccer_fa_cup">FA Cup</option><option value="soccer_england_efl_cup">EFL Cup</option><option value="soccer_england_efl_trophy">EFL Trophy</option></optgroup><optgroup label="Italia"><option value="soccer_italy_serie_a">Serie A</option><option value="soccer_italy_serie_b">Serie B</option><option value="soccer_italy_coppa_italia">Coppa Italia</option></optgroup><optgroup label="Alemania"><option value="soccer_germany_bundesliga">Bundesliga</option><option value="soccer_germany_bundesliga2">Bundesliga 2</option><option value="soccer_germany_dfb_pokal">DFB Pokal</option><option value="soccer_germany_liga3">Liga 3 Alemania</option><option value="soccer_germany_bundesliga_women">Bundesliga femenina</option></optgroup><optgroup label="Francia"><option value="soccer_france_ligue_one">Ligue 1</option><option value="soccer_france_ligue_two">Ligue 2</option><option value="soccer_france_coupe_de_france">Copa de Francia</option></optgroup><optgroup label="Resto de Europa"><option value="soccer_netherlands_eredivisie">Eredivisie</option><option value="soccer_portugal_primeira_liga">Primeira Liga</option><option value="soccer_belgium_first_div">Bélgica</option><option value="soccer_spl">Escocia</option><option value="soccer_austria_bundesliga">Austria</option><option value="soccer_switzerland_superleague">Suiza</option><option value="soccer_turkey_super_league">Turquía</option><option value="soccer_greece_super_league">Grecia</option><option value="soccer_poland_ekstraklasa">Polonia</option><option value="soccer_denmark_superliga">Dinamarca</option><option value="soccer_norway_eliteserien">Noruega</option><option value="soccer_sweden_allsvenskan">Suecia</option><option value="soccer_sweden_superettan">Superettan Suecia</option><option value="soccer_finland_veikkausliiga">Finlandia</option><option value="soccer_league_of_ireland">Irlanda</option><option value="soccer_russia_premier_league">Rusia</option></optgroup><optgroup label="UEFA y selecciones Europa"><option value="soccer_uefa_champs_league">Champions League</option><option value="soccer_uefa_europa_league">Europa League</option><option value="soccer_uefa_europa_conference_league">Conference League</option><option value="soccer_uefa_nations_league">Nations League</option><option value="soccer_uefa_champs_league_qualification">Previa Champions</option><option value="soccer_uefa_champs_league_women">Champions femenina</option><option value="soccer_uefa_european_championship">Eurocopa</option><option value="soccer_uefa_euro_qualification">Clasificación Eurocopa</option><option value="soccer_fifa_world_cup_qualifiers_europe">Clasificación Mundial Europa</option></optgroup><optgroup label="Extra Europa (segunda fuente)"><option value="extra:chequia">Chequia extra</option><option value="extra:croacia">Croacia extra</option><option value="extra:serbia">Serbia extra</option><option value="extra:rumania">Rumanía extra</option><option value="extra:hungria">Hungría extra</option><option value="extra:eslovaquia">Eslovaquia extra</option><option value="extra:eslovenia">Eslovenia extra</option><option value="extra:bulgaria">Bulgaria extra</option><option value="extra:ucrania">Ucrania extra</option><option value="extra:israel">Israel extra</option><option value="extra:chipre">Chipre extra</option><option value="extra:islandia">Islandia extra</option><option value="extra:estonia">Estonia extra</option></optgroup><optgroup label="Resto del mundo"><option value="soccer_usa_mls">MLS</option><option value="soccer_mexico_ligamx">Liga MX</option><option value="soccer_brazil_campeonato">Brasil Serie A</option><option value="soccer_brazil_serie_b">Brasil Serie B</option><option value="soccer_argentina_primera_division">Argentina</option><option value="soccer_chile_campeonato">Chile</option><option value="soccer_conmebol_copa_libertadores">Libertadores</option><option value="soccer_conmebol_copa_sudamericana">Sudamericana</option><option value="soccer_japan_j_league">Japón</option><option value="soccer_korea_kleague1">Corea del Sur</option><option value="soccer_australia_aleague">Australia</option><option value="soccer_saudi_arabia_pro_league">Arabia Saudí</option><option value="soccer_china_superleague">China</option><option value="soccer_africa_cup_of_nations">Copa África</option><option value="soccer_fifa_world_cup">Mundial</option><option value="soccer_fifa_world_cup_qualifiers_south_america">Clasificación Mundial Sudamérica</option><option value="soccer_fifa_world_cup_womens">Mundial femenino</option><option value="soccer_fifa_club_world_cup">Mundial de Clubes</option><option value="soccer_concacaf_gold_cup">Copa Oro</option><option value="soccer_concacaf_leagues_cup">Leagues Cup</option><option value="soccer_conmebol_copa_america">Copa América</option></optgroup></select><button onclick="loadOdds()">Cargar liga</button><button onclick="loadOdds(1)">Actualizar liga</button><label><input type="checkbox" id="onlySpain" checked onchange="toggleSpain()"> Solo España/Betfair</label><label><input type="checkbox" id="showAll" onchange="toggleSpain()"> Todos los partidos</label>
<div><button onclick="scanOdds('principales')">Escanear principales (12)</button><button onclick="scanOdds('europa')">Escanear Europa (59)</button><button onclick="scanOdds('todo')">Escanear todo (80)</button></div>
<div><b>Filtros:</b> <input id="filterSearch" placeholder="Equipo o liga" oninput="toggleSpain()"><input id="filterMinEdge" type="number" step="0.5" placeholder="Edge mín %" onchange="toggleSpain()"><input id="filterMinProb" type="number" step="1" placeholder="Prob. mín %" onchange="toggleSpain()"><input id="filterMinOdds" type="number" step="0.01" placeholder="Cuota mín" onchange="toggleSpain()"><input id="filterMaxOdds" type="number" step="0.01" placeholder="Cuota máx" onchange="toggleSpain()"><select id="probMarket" onchange="toggleSpain()"><option value="">Mercado probabilidad</option><option value="home">Local</option><option value="draw">Empate</option><option value="away">Visitante</option><option value="over25">Over 2.5</option><option value="btts">Ambos marcan</option><option value="corners95">Córners Over 9.5</option><option value="cards45">Tarjetas Over 4.5</option></select><input id="probThreshold" type="number" step="1" placeholder="Prob. mercado mín %" onchange="toggleSpain()"><select id="sortBy" onchange="toggleSpain()"><option value="score">Orden: value</option><option value="time">Orden: hora</option><option value="edge">Orden: edge</option><option value="prob">Orden: probabilidad</option><option value="league">Orden: liga</option></select><button onclick="clearFilters()">Limpiar filtros</button></div>
<div><b>Perfiles rápidos:</b> <button onclick="applyProfile('value')">Value España</button><button onclick="applyProfile('goles')">Goles</button><button onclick="applyProfile('btts')">Ambos marcan</button><button onclick="applyProfile('corners')">Córners</button><button onclick="applyProfile('tarjetas')">Tarjetas</button></div>
<div><b>Presets:</b> <select id="presetSelect"></select><button onclick="loadPreset()">Cargar preset</button><button onclick="savePreset()">Guardar preset</button><button onclick="deletePreset()">Borrar preset</button></div>
<p class="muted">Cada liga principal sin caché gasta 1 llamada, pero el escaneo salta las que están fuera de temporada. La caché dura 15 minutos. Las 13 extra comparten 1 llamada de la segunda fuente y en modo gratuito pueden ir unos 15 minutos tarde: salen en ámbar, nunca en verde. Para uso diario, escanea principales. En cada partido toca <b>Probabilidades mercados</b>. Marca <b>Todos los partidos</b> para ver también los que no tienen value.</p><div id="odds"></div></div>
<div class="card" id="explorador"><h2>Explorador H2H y últimos partidos</h2>
<p class="muted">Busca dos equipos. Usa la API de estadísticas con caché: normalmente 5 llamadas la primera vez y luego sale de caché. Sirve para forma, goles, Over 2.5, ambos marcan y enfrentamientos directos.</p>
<input id="h2hHome" placeholder="Equipo local"><input id="h2hAway" placeholder="Equipo visitante"><button onclick="loadH2H()">Buscar H2H</button>
<div id="h2hOut"></div></div>
<div class="card" id="sistemas"><h2>Sistemas, registro y backtesting manual</h2>
<p class="muted">Guarda picks desde el prepartido o importa un CSV. Calcula beneficio, yield y CLV si pones cuota de cierre. Se guarda en este móvil/navegador.</p>
<div id="picksSummary"></div><div id="picksList"></div>
<button onclick="exportPicks()">Exportar CSV</button><label>Importar CSV <input type="file" accept=".csv,text/csv" onchange="importPicks(this)"></label><button onclick="clearPicks()">Borrar registro</button></div>
<div class="card" id="alarmas"><h2>Alarmas</h2>
<p class="muted">Alarmas en esta página/navegador tras escanear. Para Telegram con la app cerrada hace falta bot y servidor siempre despierto.</p>
<input id="alarmEdge" type="number" step="0.5" value="3" placeholder="Edge mín %"><input id="alarmProb" type="number" step="1" value="0" placeholder="Prob. mín %"><label><input type="checkbox" id="autoAlarms"> Comprobar tras escanear</label>
<button onclick="enableNotifications()">Activar notificaciones</button><button onclick="checkAlarms(true)">Comprobar alarmas ahora</button><div id="alarmsOut"></div></div>
<div class="card" id="clasificacion"><h2>Clasificación</h2>
<select id="code"><option>PD</option><option>PL</option><option>SA</option><option>BL1</option><option>FL1</option><option>CL</option><option>DED</option><option>PPL</option><option>ELC</option><option>BSA</option></select>
<button onclick="loadStandings()">Cargar</button><div id="standings"></div></div>
<div class="card" id="calculadora"><h2>Calculadora value</h2>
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
let lastFixtures=null;
function renderFixtures(res,el){
  lastFixtures=res;
  const errs=res.data.errors&&Object.keys(res.data.errors).length?Object.values(res.data.errors).join(' '):'';
  const notice=res.data.notice||'';
  const q=(document.getElementById('liveSearch')?.value||'').toLowerCase();
  const minMinute=parseFloat(document.getElementById('liveMinute')?.value);
  const score=(document.getElementById('liveScore')?.value||'').trim();
  const filtered=(res.data.response||[]).filter(x=>{
    const f=x.fixture||{},t=x.teams||{},g=x.goals||{},l=x.league||{};
    const text=((t.home?.name||'')+' '+(t.away?.name||'')+' '+(l.name||'')).toLowerCase();
    if(q&&!text.includes(q))return false;
    if(isFinite(minMinute)&&!(f.status?.elapsed>=minMinute))return false;
    if(score&&(g.home+'-'+g.away)!==score)return false;
    return true;
  });
  const rows=filtered.slice(0,120).map(x=>{
    const f=x.fixture||{},t=x.teams||{},g=x.goals||{},l=x.league||{};
    const when=f.date?new Date(f.date).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
    const detail=(f.id&&f.source!=='footballData')?'<button onclick="loadFixtureDetail('+f.id+')">Eventos/stats</button>':'';
    return '<tr><td>'+esc(when)+'</td><td>'+esc(l.name)+'</td><td>'+esc(t.home?.name)+' - '+esc(t.away?.name)+'</td><td>'+esc(g.home??'-')+'-'+esc(g.away??'-')+'</td><td>'+esc(f.status?.short)+' '+esc(f.status?.elapsed??'')+'</td><td>'+detail+'</td></tr>';
  }).join('');
  el.innerHTML='<p class="muted">Fuente: '+res.source+' · antigüedad '+res.age_seconds+'s · '+filtered.length+' partidos con filtros</p>'+(errs?'<p class="bad">'+esc(errs)+'</p>':'')+(notice?'<p class="muted">'+esc(notice)+'</p>':'')+'<table><tr><th>Fecha</th><th>Liga</th><th>Partido</th><th>Marcador</th><th>Estado</th><th>Detalle</th></tr>'+rows+'</table><div id="fixtureDetail"></div>';
}
async function loadFixtureDetail(id){
  const el=document.getElementById('fixtureDetail');el.textContent='Cargando eventos y estadísticas…';
  try{
    const [evRes,stRes]=await Promise.all([api('/api/fixture-events?fixture='+id),api('/api/fixture-statistics?fixture='+id)]);
    const events=(evRes.data.response||[]).map(e=>'<div>'+esc(e.time?.elapsed??'')+"' "+esc(e.team?.name)+' · '+esc(e.type)+' · '+esc(e.detail)+' · '+esc(e.player?.name||'')+'</div>').join('');
    const stats=stRes.data.response||[];
    let statsHtml='';
    if(stats.length>=2){
      const map0={},map1={};
      (stats[0].statistics||[]).forEach(x=>map0[x.type]=x.value);
      (stats[1].statistics||[]).forEach(x=>map1[x.type]=x.value);
      const types=[...new Set([...Object.keys(map0),...Object.keys(map1)])];
      statsHtml='<table><tr><th>Estadística</th><th>'+esc(stats[0].team?.name)+'</th><th>'+esc(stats[1].team?.name)+'</th></tr>'+types.map(t=>'<tr><td>'+esc(t)+'</td><td>'+esc(map0[t]??'-')+'</td><td>'+esc(map1[t]??'-')+'</td></tr>').join('')+'</table>';
    }
    el.innerHTML='<h3>Eventos</h3>'+(events||'<p class="muted">Sin eventos en la fuente.</p>')+'<h3>Estadísticas</h3>'+(statsHtml||'<p class="muted">Sin estadísticas en la fuente.</p>');
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
async function loadFixtures(){const el=document.getElementById('fixtures');el.textContent='Cargando…';try{renderFixtures(await api('/api/fixtures'),el);}catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}}
async function loadLive(){const el=document.getElementById('fixtures');el.textContent='Cargando…';try{renderFixtures(await api('/api/live'),el);}catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}}
const SCAN_GROUPS={"principales": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_epl", "soccer_italy_serie_a", "soccer_germany_bundesliga", "soccer_france_ligue_one", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_efl_champ"], "europa": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_spain_copa_del_rey", "soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2", "soccer_fa_cup", "soccer_england_efl_cup", "soccer_england_efl_trophy", "soccer_italy_serie_a", "soccer_italy_serie_b", "soccer_italy_coppa_italia", "soccer_germany_bundesliga", "soccer_germany_bundesliga2", "soccer_germany_dfb_pokal", "soccer_germany_liga3", "soccer_germany_bundesliga_women", "soccer_france_ligue_one", "soccer_france_ligue_two", "soccer_france_coupe_de_france", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_belgium_first_div", "soccer_spl", "soccer_austria_bundesliga", "soccer_switzerland_superleague", "soccer_turkey_super_league", "soccer_greece_super_league", "soccer_poland_ekstraklasa", "soccer_denmark_superliga", "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_sweden_superettan", "soccer_finland_veikkausliiga", "soccer_league_of_ireland", "soccer_russia_premier_league", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_uefa_nations_league", "soccer_uefa_champs_league_qualification", "soccer_uefa_champs_league_women", "soccer_uefa_european_championship", "soccer_uefa_euro_qualification", "soccer_fifa_world_cup_qualifiers_europe", "extra:chequia", "extra:croacia", "extra:serbia", "extra:rumania", "extra:hungria", "extra:eslovaquia", "extra:eslovenia", "extra:bulgaria", "extra:ucrania", "extra:israel", "extra:chipre", "extra:islandia", "extra:estonia"], "todo": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_spain_copa_del_rey", "soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2", "soccer_fa_cup", "soccer_england_efl_cup", "soccer_england_efl_trophy", "soccer_italy_serie_a", "soccer_italy_serie_b", "soccer_italy_coppa_italia", "soccer_germany_bundesliga", "soccer_germany_bundesliga2", "soccer_germany_dfb_pokal", "soccer_germany_liga3", "soccer_germany_bundesliga_women", "soccer_france_ligue_one", "soccer_france_ligue_two", "soccer_france_coupe_de_france", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_belgium_first_div", "soccer_spl", "soccer_austria_bundesliga", "soccer_switzerland_superleague", "soccer_turkey_super_league", "soccer_greece_super_league", "soccer_poland_ekstraklasa", "soccer_denmark_superliga", "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_sweden_superettan", "soccer_finland_veikkausliiga", "soccer_league_of_ireland", "soccer_russia_premier_league", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_uefa_nations_league", "soccer_uefa_champs_league_qualification", "soccer_uefa_champs_league_women", "soccer_uefa_european_championship", "soccer_uefa_euro_qualification", "soccer_fifa_world_cup_qualifiers_europe", "extra:chequia", "extra:croacia", "extra:serbia", "extra:rumania", "extra:hungria", "extra:eslovaquia", "extra:eslovenia", "extra:bulgaria", "extra:ucrania", "extra:israel", "extra:chipre", "extra:islandia", "extra:estonia", "soccer_usa_mls", "soccer_mexico_ligamx", "soccer_brazil_campeonato", "soccer_brazil_serie_b", "soccer_argentina_primera_division", "soccer_chile_campeonato", "soccer_conmebol_copa_libertadores", "soccer_conmebol_copa_sudamericana", "soccer_japan_j_league", "soccer_korea_kleague1", "soccer_australia_aleague", "soccer_saudi_arabia_pro_league", "soccer_china_superleague", "soccer_africa_cup_of_nations", "soccer_fifa_world_cup", "soccer_fifa_world_cup_qualifiers_south_america", "soccer_fifa_world_cup_womens", "soccer_fifa_club_world_cup", "soccer_concacaf_gold_cup", "soccer_concacaf_leagues_cup", "soccer_conmebol_copa_america"]};
let lastAnalysed=null,lastMeta='';
function leagueLabel(key){const o=document.querySelector('#league option[value="'+key+'"]');return o?o.textContent:key;}
function analyseOdds(events,league,delayed=false,leagueKey=""){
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
      return {ev,lines,ref,league,leagueKey,delayed,maxScore:Math.max(...lines.map(x=>x.score),-9)};
    }).sort((a,b)=>b.maxScore-a.maxScore);
}

const pctFmt=(p,d=0)=>p===null||p===undefined||!isFinite(p)?'—':(p*100).toFixed(d)+'%';
const fmtPoint=p=>(p>0?'+':'')+Number(p).toFixed(2).replace(/\.?0+$/,'');
const pmfCache=new Map();
function poissonPmf(lambda,max=12){
  const key=lambda.toFixed(3)+':'+max;
  if(pmfCache.has(key))return pmfCache.get(key);
  const a=[Math.exp(-lambda)];
  for(let i=1;i<=max;i++)a.push(a[i-1]*lambda/i);
  pmfCache.set(key,a);return a;
}
function poissonOver(lambda,line){
  const pmf=poissonPmf(lambda,30);let under=0;
  for(let i=0;i<=Math.floor(line);i++)under+=pmf[i]||0;
  return Math.max(0,Math.min(1,1-under));
}
function leagueGoalPrior(key){
  key=key||'';
  if(key.includes('bundesliga')&&!key.includes('women'))return 3.05;
  if(key.includes('netherlands')||key.includes('usa_mls'))return 3.0;
  if(key==='soccer_epl')return 2.85;
  if(key.includes('segunda')||key.includes('greece'))return 2.35;
  if(key.includes('serie_b')||key.includes('ligue_two'))return 2.45;
  if(key.includes('portugal'))return 2.55;
  return 2.65;
}
function fitLambdas(pH,pD,pA,prior){
  let best=null;
  const search=(hMin,hMax,aMin,aMax,step)=>{
    for(let lh=hMin;lh<=hMax+1e-9;lh+=step){
      const ph=poissonPmf(lh,12);
      for(let la=aMin;la<=aMax+1e-9;la+=step){
        const pa=poissonPmf(la,12),cum=[];let cumA=0,home=0,draw=0;
        for(let i=0;i<=12;i++){cumA+=pa[i];cum.push(cumA);}
        for(let h=0;h<=12;h++){draw+=ph[h]*pa[h];if(h>0)home+=ph[h]*cum[h-1];}
        const away=Math.max(0,1-home-draw);
        const err=(home-pH)**2+(draw-pD)**2+(away-pA)**2+0.003*((lh+la)-prior)**2;
        if(!best||err<best.err)best={lh,la,err,home,draw,away};
      }
    }
  };
  search(0.15,3.6,0.15,3.6,0.1);
  const b=best;
  search(Math.max(0.05,b.lh-0.09),b.lh+0.09,Math.max(0.05,b.la-0.09),b.la+0.09,0.02);
  return best;
}

function modelMetrics(ev,lines,leagueKey){
  const fairOf=name=>{const x=(lines||[]).find(y=>y.name===name);return x?x.fair:null;};
  const pH=fairOf(ev.home_team),pD=fairOf('Draw'),pA=fairOf(ev.away_team);
  if(pH===null||pD===null||pA===null)return null;
  const prior=leagueGoalPrior(leagueKey),fit=fitLambdas(pH,pD,pA,prior);
  const lh=fit.lh,la=fit.la,total=lh+la,diff=lh-la;
  const cornersLambda=Math.max(8.2,Math.min(12.8,10.0+0.45*(total-prior)+0.35*Math.abs(diff)));
  const cardsLambda=Math.max(3.4,Math.min(5.8,4.25+0.30*Math.abs(diff)-0.10*(total-prior)));
  return {home:pH,draw:pD,away:pA,lh,la,total,over25:poissonOver(total,2.5),btts:(1-Math.exp(-lh))*(1-Math.exp(-la)),corners95:poissonOver(cornersLambda,9.5),cards45:poissonOver(cardsLambda,4.5)};
}
function remainingGoalFraction(minute){
  minute=Math.max(0,Math.min(90,minute||0));
  const w=[0.13,0.15,0.16,0.17,0.18,0.21];let rem=0;
  for(let i=0;i<6;i++){const start=i*15,end=start+15;if(minute<end)rem+=w[i]*(end-Math.max(minute,start))/15;}
  return rem;
}
function simulateScenario(btn){
  const box=btn.closest('.prob');
  const minute=parseFloat(box.querySelector('.scenMinute').value)||0;
  const curH=parseInt(box.querySelector('.scenHome').value)||0;
  const curA=parseInt(box.querySelector('.scenAway').value)||0;
  const lh=parseFloat(btn.dataset.lh),la=parseFloat(btn.dataset.la);
  const frac=remainingGoalFraction(minute),rlh=lh*frac,rla=la*frac,rt=rlh+rla;
  const ph=poissonPmf(rlh,10),pa=poissonPmf(rla,10);
  let home=0,draw=0,away=0,btts=0;
  for(let h=0;h<=10;h++)for(let a=0;a<=10;a++){
    const p=ph[h]*pa[a],fh=curH+h,fa=curA+a;
    if(fh>fa)home+=p;else if(fh===fa)draw+=p;else away+=p;
    if(fh>0&&fa>0)btts+=p;
  }
  const noGoal=Math.exp(-rt),nextHome=rt>0?(rlh/rt)*(1-noGoal):0,nextAway=rt>0?(rla/rt)*(1-noGoal):0;
  const in15=1-Math.exp(-(lh+la)*(remainingGoalFraction(minute)-remainingGoalFraction(minute+15)));
  const in30=1-Math.exp(-(lh+la)*(remainingGoalFraction(minute)-remainingGoalFraction(minute+30)));
  box.querySelector('.scenOut').innerHTML='<div><b>Escenario min '+minute+' · '+curH+'-'+curA+':</b> final 1 '+pctFmt(home)+' · X '+pctFmt(draw)+' · 2 '+pctFmt(away)+'</div>'
    +'<div><b>Próximo gol:</b> local '+pctFmt(nextHome)+' · sin más goles '+pctFmt(noGoal)+' · visitante '+pctFmt(nextAway)+'</div>'
    +'<div><b>Gol en 15 min:</b> '+pctFmt(in15)+' · <b>en 30 min:</b> '+pctFmt(in30)+' · <b>al menos 1 más:</b> '+pctFmt(1-noGoal)+' · <b>al menos 2 más:</b> '+pctFmt(poissonOver(rt,1.5))+'</div>'
    +'<div><b>Ambos marcan final:</b> '+pctFmt(btts)+'</div>';
}
function probabilityHtml(ev,lines,ref,leagueKey,delayed){
  const fairOf=name=>{const x=(lines||[]).find(y=>y.name===name);return x?x.fair:null;};
  const pH=fairOf(ev.home_team),pD=fairOf('Draw'),pA=fairOf(ev.away_team);
  if(pH===null||pD===null||pA===null)return '<details><summary>Probabilidades mercados</summary><div class="prob muted">Sin referencia suficiente para calcularlas.</div></details>';
  const prior=leagueGoalPrior(leagueKey),fit=fitLambdas(pH,pD,pA,prior);
  const lh=fit.lh,la=fit.la,total=lh+la,diff=lh-la;
  const ph=poissonPmf(lh,10),pa=poissonPmf(la,10);
  let btts=0;const scores=[];
  for(let h=0;h<=10;h++)for(let a=0;a<=10;a++){
    const p=ph[h]*pa[a];
    if(h>0&&a>0)btts+=p;
    if(h<=5&&a<=5)scores.push({h,a,p});
  }
  scores.sort((x,y)=>y.p-x.p);
  const handicap=[-1.5,-1,-0.5,0,0.5,1,1.5].map(line=>{
    let win=0,push=0;
    for(let h=0;h<=10;h++)for(let a=0;a<=10;a++){
      const p=ph[h]*pa[a],d=h-a+line;
      if(d>0)win+=p;else if(d===0)push+=p;
    }
    return fmtPoint(line)+' <b>'+pctFmt(win)+'</b>'+(push>0.005?' (nulo '+pctFmt(push)+')':'');
  }).join(' · ');
  const cornersLambda=Math.max(8.2,Math.min(12.8,10.0+0.45*(total-prior)+0.35*Math.abs(diff)));
  const cardsLambda=Math.max(3.4,Math.min(5.8,4.25+0.30*Math.abs(diff)-0.10*(total-prior)));
  const overTxt=(lambda,arr)=>arr.map(line=>'Over '+line+' <b>'+pctFmt(poissonOver(lambda,line))+'</b>').join(' · ');
  const weights=[0.13,0.15,0.16,0.17,0.18,0.21],labels=['0-15','16-30','31-45','46-60','61-75','76-90'];
  const nextGoal=weights.map((w,i)=>labels[i]+' <b>'+pctFmt(1-Math.exp(-total*w))+'</b>').join(' · ');
  const scenario='<div class="sec"><b>Explorador de escenario:</b> minuto <input class="scenMinute" type="number" value="0" style="width:64px"> marcador <input class="scenHome" type="number" value="0" style="width:52px">-<input class="scenAway" type="number" value="0" style="width:52px"> <button onclick="simulateScenario(this)" data-lh="'+lh+'" data-la="'+la+'">Simular</button><div class="scenOut"></div></div>';
  const realButton=(!delayed&&leagueKey&&!leagueKey.startsWith('extra:')&&ev.id)
    ? '<div class="sec"><button onclick="loadRealMarkets(this)" data-league="'+esc(leagueKey)+'" data-event="'+esc(ev.id)+'">Comprobar cuotas reales mercados (hasta 5 créditos)</button><div class="realMarkets"></div></div>'
    : '<div class="sec muted">Mercados reales no disponibles en la segunda fuente.</div>';
  return '<details><summary>Probabilidades mercados</summary><div class="prob">'
    +'<div><b>1X2:</b> 1 <b>'+pctFmt(pH,1)+'</b> · X <b>'+pctFmt(pD,1)+'</b> · 2 <b>'+pctFmt(pA,1)+'</b></div>'
    +'<div><b>Doble oportunidad:</b> 1X '+pctFmt(pH+pD)+' · 12 '+pctFmt(pH+pA)+' · X2 '+pctFmt(pD+pA)+'</div>'
    +'<div><b>Goles:</b> esperados '+lh.toFixed(2)+' - '+la.toFixed(2)+' · '+overTxt(total,[0.5,1.5,2.5,3.5])+' · Under 2.5 <b>'+pctFmt(1-poissonOver(total,2.5))+'</b></div>'
    +'<div><b>Ambos marcan:</b> Sí <b>'+pctFmt(btts)+'</b> · No <b>'+pctFmt(1-btts)+'</b></div>'
    +'<div><b>Hándicap local:</b> '+handicap+'</div>'
    +'<div><b>Córners est.:</b> media '+cornersLambda.toFixed(1)+' · '+overTxt(cornersLambda,[8.5,9.5,10.5,11.5])+'</div>'
    +'<div><b>Tarjetas est.:</b> media '+cardsLambda.toFixed(1)+' · '+overTxt(cardsLambda,[2.5,3.5,4.5,5.5])+'</div>'
    +'<div><b>Marcadores:</b> '+scores.slice(0,3).map(x=>x.h+'-'+x.a+' '+pctFmt(x.p,1)).join(' · ')+'</div>'
    +'<div><b>NextGoal, gol en tramo:</b> '+nextGoal+'</div>'
    +scenario
    +'<div class="muted">1X2 justo de la referencia. Goles, ambos marcan y hándicap: modelo Poisson ajustado al 1X2. Córners y tarjetas: estimación orientativa, sin medias de equipos ni árbitro.</div>'
    +realButton+'</div></details>';
}
function renderRealMarkets(ev){
  if(!ev||!ev.bookmakers)return '<div class="warn">Sin datos de mercados para este partido.</div>';
  const pairs=new Map(),best=new Map();
  const priority=k=>k==='pinnacle'?0:k==='sbobet'?1:k==='betfair_ex_eu'?2:k==='matchbook'?3:4;
  const addPair=(key,section,labelA,labelB,priceA,priceB,book)=>{
    if(!(priceA>1&&priceB>1))return;
    const over=1/priceA+1/priceB;
    const cand={key,section,labelA,labelB,book:book.title,bookKey:book.key,over,fairA:(1/priceA)/over,fairB:(1/priceB)/over};
    const old=pairs.get(key);
    if(!old||priority(cand.bookKey)<priority(old.bookKey)||(priority(cand.bookKey)===priority(old.bookKey)&&cand.over<old.over))pairs.set(key,cand);
    [[labelA,priceA],[labelB,priceB]].forEach(([label,price])=>{
      const bk=key+'|'+label,oldBest=best.get(bk);
      if(!oldBest||price>oldBest.price)best.set(bk,{price,book:book.title});
    });
  };
  (ev.bookmakers||[]).forEach(book=>{(book.markets||[]).forEach(m=>{
    const out=m.outcomes||[];
    if(m.key==='btts'){
      const y=out.find(o=>o.name==='Yes'),n=out.find(o=>o.name==='No');
      if(y&&n)addPair('btts','Ambos marcan real','Sí','No',y.price,n.price,book);
    }else if(['totals','alternate_totals_corners','alternate_totals_cards'].includes(m.key)){
      const points=[...new Set(out.map(o=>o.point).filter(p=>p!==undefined&&p!==null))];
      points.forEach(point=>{
        const ov=out.find(o=>o.name==='Over'&&o.point===point),un=out.find(o=>o.name==='Under'&&o.point===point);
        if(!ov||!un)return;
        const section=m.key==='totals'?'Goles real':m.key==='alternate_totals_corners'?'Córners real':'Tarjetas real';
        const suffix=(m.key==='alternate_totals_cards'&&point>10)?' pts':'';
        addPair(m.key+':'+point,section,'Over '+point+suffix,'Under '+point+suffix,ov.price,un.price,book);
      });
    }else if(m.key==='spreads'){
      out.filter(o=>o.name===ev.home_team).forEach(ho=>{
        const ao=out.find(o=>o.name===ev.away_team&&Math.abs((o.point||0)+(ho.point||0))<1e-9);
        if(ao)addPair('spreads:'+ho.point,'Hándicap real',ev.home_team+' '+fmtPoint(ho.point),ev.away_team+' '+fmtPoint(ao.point),ho.price,ao.price,book);
      });
    }
  });});
  if(!pairs.size)return '<div class="warn">El feed no trae goles, hándicap, ambos marcan, córners ni tarjetas para este partido.</div>';
  let arr=[...pairs.values()].filter(x=>{
    if(x.section==='Ambos marcan real')return true;
    const point=parseFloat(x.key.split(':')[1]);
    if(x.section==='Goles real')return point>=0.5&&point<=4.5;
    if(x.section==='Hándicap real')return Math.abs(point)<=2;
    if(x.section==='Córners real')return point>=7.5&&point<=12.5;
    if(x.section==='Tarjetas real')return (point>=1.5&&point<=6.5)||(point>=15.5&&point<=55.5);
    return true;
  });
  if(!arr.length)arr=[...pairs.values()].slice(0,12);
  const fmtSide=(x,label,fair)=>{
    const b=best.get(x.key+'|'+label),edge=b?fair*b.price-1:null;
    return esc(label)+' <b>'+pctFmt(fair,1)+'</b>'+(b?' · mejor '+b.price+' ('+esc(b.book)+')'+(edge!==null?' edge '+(edge>=0?'+':'')+(edge*100).toFixed(1)+'%':''):'');
  };
  const order=['Goles real','Ambos marcan real','Hándicap real','Córners real','Tarjetas real'];
  return '<div class="sec"><b>Mercado real sin margen</b></div>'+order.map(sec=>{
    const rows=arr.filter(x=>x.section===sec).sort((a,b)=>parseFloat(a.key.split(':')[1]||0)-parseFloat(b.key.split(':')[1]||0));
    if(!rows.length)return '';
    return '<div><b>'+sec+':</b> '+rows.map(x=>fmtSide(x,x.labelA,x.fairA)+' / '+fmtSide(x,x.labelB,x.fairB)+' <span class="muted">ref. '+esc(x.book)+'</span>').join('<br>')+'</div>';
  }).join('')+'<div class="muted">Si una sección no aparece, el feed no trae ese mercado para este partido. En tarjetas, una línea tipo 35.5 pts es de puntos de amonestación, no número de tarjetas.</div>';
}
async function loadRealMarkets(btn){
  if(!confirm('Consultar mercados reales de este partido puede gastar hasta 5 créditos si no está en caché. ¿Seguir?'))return;
  const box=btn.parentElement.querySelector('.realMarkets');
  btn.disabled=true;box.textContent='Cargando mercados…';
  try{
    const res=await api('/api/event-markets?league='+encodeURIComponent(btn.dataset.league)+'&event='+encodeURIComponent(btn.dataset.event));
    box.innerHTML=renderRealMarkets(res.data);
    loadStatus(0);
  }catch(e){box.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
  finally{btn.disabled=false;}
}
function renderOdds(analysed,meta){
    const el=document.getElementById('odds');
    const fmtEdge=e=>e===null||e===undefined?'':(e>=0?'+':'')+(e*100).toFixed(1)+'%';
    const allLines=analysed.flatMap(x=>x.lines);
    const greenCount=allLines.filter(x=>x.cls==='ok').length;
    const warnCount=allLines.filter(x=>x.cls==='warn').length;
    const onlySpain=document.getElementById('onlySpain')&&document.getElementById('onlySpain').checked;
    const showAll=document.getElementById('showAll')&&document.getElementById('showAll').checked;
    const fVal=id=>document.getElementById(id)?.value||'';
    const fNum=id=>{const v=parseFloat(fVal(id));return isFinite(v)?v:null;};
    const search=fVal('filterSearch').toLowerCase(),minEdge=fNum('filterMinEdge'),minProb=fNum('filterMinProb'),minOdds=fNum('filterMinOdds'),maxOdds=fNum('filterMaxOdds');
    const probMarket=fVal('probMarket'),probThreshold=fNum('probThreshold')??0,sortBy=fVal('sortBy')||'score';
    const linePass=x=>(minEdge===null||(x.headEdge!==null&&x.headEdge>=minEdge/100))&&(minProb===null||(x.fair!==null&&x.fair>=minProb/100))&&(minOdds===null||x.head.price>=minOdds)&&(maxOdds===null||x.head.price<=maxOdds);
    const isShown=x=>(showAll||!onlySpain||(x.spainEdge!==null&&x.spainEdge>=0.03)||(x.betfairEdge!==null&&x.betfairEdge>=0.03))&&linePass(x);
    const matchPass=item=>{
      const text=(item.ev.home_team+' '+item.ev.away_team+' '+item.league).toLowerCase();
      if(search&&!text.includes(search))return false;
      if(probMarket){
        if(!item.model)item.model=modelMetrics(item.ev,item.lines,item.leagueKey);
        if(!item.model||!(item.model[probMarket]>=probThreshold/100))return false;
      }
      return true;
    };
    let ordered=analysed.filter(matchPass);
    if(sortBy==='time')ordered.sort((a,b)=>String(a.ev.commence_time||'').localeCompare(String(b.ev.commence_time||'')));
    else if(sortBy==='edge')ordered.sort((a,b)=>Math.max(...b.lines.map(x=>x.headEdge??-9))-Math.max(...a.lines.map(x=>x.headEdge??-9)));
    else if(sortBy==='prob')ordered.sort((a,b)=>Math.max(...b.lines.map(x=>x.fair??0))-Math.max(...a.lines.map(x=>x.fair??0)));
    else if(sortBy==='league')ordered.sort((a,b)=>a.league.localeCompare(b.league));
    else ordered.sort((a,b)=>b.maxScore-a.maxScore);
    const visibleCount=ordered.flatMap(x=>x.lines).filter(isShown).length;
    const rows=ordered.map(({ev,lines,ref,league,leagueKey,delayed})=>{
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
        const pickBtn=' <button onclick="savePick(this)" data-match="'+esc(ev.home_team+' - '+ev.away_team)+'" data-league="'+esc(league)+'" data-selection="'+esc(label)+'" data-odds="'+x.head.price+'" data-book="'+esc(x.head.book)+'" data-fair="'+(x.fair??'')+'" data-edge="'+(x.headEdge??'')+'" data-date="'+esc(ev.commence_time||'')+'">Guardar pick</button>';
        return '<div class="'+x.cls+'">'+esc(label)+': <b>'+x.head.price+'</b> ('+esc(x.head.book)+')'+edgeTxt+statusTxt+pickBtn+'<br><span class="muted">'+details+'</span></div>';
      }).join('');
      return '<tr><td>'+esc(when)+'<br><span class="muted">'+esc(league)+'</span><br><b>'+esc(ev.home_team)+' - '+esc(ev.away_team)+'</b>'+(ref?'<br><span class="muted">Referencia: '+esc(ref.title)+'</span>':'')+'</td><td>'+txt+probabilityHtml(ev,lines,ref,leagueKey,delayed)+'</td></tr>';
    }).filter(Boolean).join('');
    el.innerHTML='<p class="muted">'+esc(meta)+' · <b>Resumen: '+greenCount+' verdes · '+warnCount+' revisar · '+visibleCount+' filas visibles · '+ordered.length+'/'+analysed.length+' partidos</b>. Verde: edge 3-12% y otra casa española también 3% o más. Betfair sale ámbar porque el feed europeo puede no coincidir con la liquidez española. Comprueba siempre la cuota exacta en la casa .es.</p>'+(rows?'<table>'+rows+'</table>':'<p class="warn">Sin filas con los filtros actuales.</p>');
    if(document.getElementById('autoAlarms')?.checked)checkAlarms(false);
}

function go(id){document.getElementById(id)?.scrollIntoView({behavior:'smooth'});}
const FILTER_IDS=['filterSearch','filterMinEdge','filterMinProb','filterMinOdds','filterMaxOdds','probMarket','probThreshold','sortBy','onlySpain','showAll'];
function getFilterSettings(){const o={};FILTER_IDS.forEach(id=>{const el=document.getElementById(id);if(el)o[id]=el.type==='checkbox'?el.checked:el.value;});return o;}
function applyFilterSettings(o){FILTER_IDS.forEach(id=>{const el=document.getElementById(id);if(!el||!(id in o))return;if(el.type==='checkbox')el.checked=!!o[id];else el.value=o[id];});toggleSpain();}
function clearFilters(){applyFilterSettings({filterSearch:'',filterMinEdge:'',filterMinProb:'',filterMinOdds:'',filterMaxOdds:'',probMarket:'',probThreshold:'',sortBy:'score',onlySpain:true,showAll:false});}
function applyProfile(name){
  const base={filterSearch:'',filterMinEdge:'',filterMinProb:'',filterMinOdds:'',filterMaxOdds:'',probMarket:'',probThreshold:'',sortBy:'score',onlySpain:true,showAll:false};
  if(name==='value')Object.assign(base,{filterMinEdge:'3'});
  if(name==='goles')Object.assign(base,{onlySpain:false,showAll:true,probMarket:'over25',probThreshold:'55'});
  if(name==='btts')Object.assign(base,{onlySpain:false,showAll:true,probMarket:'btts',probThreshold:'55'});
  if(name==='corners')Object.assign(base,{onlySpain:false,showAll:true,probMarket:'corners95',probThreshold:'55'});
  if(name==='tarjetas')Object.assign(base,{onlySpain:false,showAll:true,probMarket:'cards45',probThreshold:'50'});
  applyFilterSettings(base);
}
function loadPresets(){try{return JSON.parse(localStorage.getItem('valuePresetsV10')||'{}');}catch(e){return {};}}
function refreshPresets(){const sel=document.getElementById('presetSelect');if(!sel)return;const p=loadPresets();sel.innerHTML=Object.keys(p).map(k=>'<option value="'+esc(k)+'">'+esc(k)+'</option>').join('')||'<option value="">Sin presets</option>';}
function savePreset(){const name=prompt('Nombre del preset');if(!name)return;const p=loadPresets();p[name]=getFilterSettings();localStorage.setItem('valuePresetsV10',JSON.stringify(p));refreshPresets();alert('Preset guardado');}
function loadPreset(){const name=document.getElementById('presetSelect').value;const p=loadPresets();if(p[name])applyFilterSettings(p[name]);}
function deletePreset(){const name=document.getElementById('presetSelect').value;const p=loadPresets();delete p[name];localStorage.setItem('valuePresetsV10',JSON.stringify(p));refreshPresets();}
function loadPicks(){try{return JSON.parse(localStorage.getItem('valuePicksV10')||'[]');}catch(e){return [];}}
function storePicks(p){localStorage.setItem('valuePicksV10',JSON.stringify(p));renderPicks();}
function savePick(btn){
  const picks=loadPicks();
  picks.unshift({date:btn.dataset.date||new Date().toISOString(),match:btn.dataset.match,league:btn.dataset.league,selection:btn.dataset.selection,odds:parseFloat(btn.dataset.odds),book:btn.dataset.book,fair:parseFloat(btn.dataset.fair),edge:parseFloat(btn.dataset.edge),stake:10,result:'pendiente',closing:''});
  storePicks(picks);alert('Pick guardado en Sistemas');
}
function updatePick(i,field,value){const p=loadPicks();if(!p[i])return;p[i][field]=(field==='stake'||field==='odds'||field==='closing')?parseFloat(value):value;storePicks(p);}
function deletePick(i){const p=loadPicks();p.splice(i,1);storePicks(p);}
function clearPicks(){if(confirm('Borrar todo el registro de picks'))storePicks([]);}
function renderPicks(){
  const list=document.getElementById('picksList'),sum=document.getElementById('picksSummary');if(!list||!sum)return;
  const picks=loadPicks();let settled=0,stakeSettled=0,profit=0,wins=0,clvSum=0,clvN=0;
  picks.forEach(p=>{
    const stake=parseFloat(p.stake)||0,odds=parseFloat(p.odds)||0;
    if(p.result==='ganada'){settled++;stakeSettled+=stake;profit+=stake*(odds-1);wins++;}
    else if(p.result==='perdida'){settled++;stakeSettled+=stake;profit-=stake;}
    else if(p.result==='nula'){settled++;}
    const closing=parseFloat(p.closing);if(closing>1&&odds>1){clvSum+=odds/closing-1;clvN++;}
  });
  const yieldPct=stakeSettled?profit/stakeSettled*100:0;
  sum.innerHTML='<b>'+picks.length+' picks</b> · cerrados '+settled+' · aciertos '+(settled?Math.round(wins/Math.max(1,settled)*100):0)+'% · beneficio '+profit.toFixed(2)+' € · yield '+yieldPct.toFixed(1)+'%'+(clvN?' · CLV medio '+(clvSum/clvN*100).toFixed(1)+'%':'');
  list.innerHTML=picks.length?'<table><tr><th>Partido</th><th>Selección</th><th>Cuota</th><th>Stake</th><th>Resultado</th><th>Cierre</th><th></th></tr>'+picks.map((p,i)=>'<tr><td>'+esc(p.match)+'<br><span class="muted">'+esc(p.league||'')+' · '+esc(p.book||'')+'</span></td><td>'+esc(p.selection)+'</td><td>'+esc(p.odds)+'</td><td><input type="number" value="'+esc(p.stake)+'" style="width:64px" onchange="updatePick('+i+',\'stake\',this.value)"></td><td><select onchange="updatePick('+i+',\'result\',this.value)">'+['pendiente','ganada','perdida','nula'].map(r=>'<option '+(p.result===r?'selected':'')+'>'+r+'</option>').join('')+'</select></td><td><input type="number" step="0.01" value="'+esc(p.closing||'')+'" style="width:72px" onchange="updatePick('+i+',\'closing\',this.value)"></td><td><button onclick="deletePick('+i+')">Borrar</button></td></tr>').join('')+'</table>':'<p class="muted">Sin picks guardados.</p>';
}
function exportPicks(){
  const rows=[['fecha','partido','liga','seleccion','cuota','casa','stake','resultado','cuota_cierre']].concat(loadPicks().map(p=>[p.date,p.match,p.league,p.selection,p.odds,p.book,p.stake,p.result,p.closing]));
  const csv=rows.map(r=>r.map(x=>'"'+String(x??'').replace(/"/g,'""')+'"').join(';')).join('\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download='picks.csv';a.click();URL.revokeObjectURL(a.href);
}
async function importPicks(input){
  const file=input.files[0];if(!file)return;
  const text=await file.text(),lines=text.split(/\r?\n/).filter(Boolean);if(!lines.length)return;
  const delim=lines[0].includes(';')?';':',';
  const start=/fecha|partido|seleccion/i.test(lines[0])?1:0;
  const imported=lines.slice(start).map(line=>{
    const c=line.split(delim).map(x=>x.trim().replace(/^"|"$/g,''));
    return {date:c[0]||'',match:c[1]||'',league:c[2]||'',selection:c[3]||'',odds:parseFloat(String(c[4]||'').replace(',','.')),book:c[5]||'',stake:parseFloat(String(c[6]||'10').replace(',','.'))||10,result:(c[7]||'pendiente').toLowerCase(),closing:parseFloat(String(c[8]||'').replace(',','.'))||''};
  }).filter(p=>p.match&&p.odds>1);
  storePicks(imported.concat(loadPicks()));alert('Importados '+imported.length+' picks');
}
async function enableNotifications(){
  if(!('Notification' in window)){alert('Este navegador no admite notificaciones');return;}
  const p=await Notification.requestPermission();alert('Notificaciones: '+p);
}
function checkAlarms(manual=true){
  const out=document.getElementById('alarmsOut');if(!out)return;
  if(!lastAnalysed){out.innerHTML='<span class="warn">Primero escanea partidos.</span>';return;}
  const minEdge=(parseFloat(document.getElementById('alarmEdge').value)||0)/100;
  const minProb=(parseFloat(document.getElementById('alarmProb').value)||0)/100;
  const hits=[];
  lastAnalysed.forEach(item=>item.lines.forEach(x=>{if(x.headEdge!==null&&x.headEdge>=minEdge&&(x.fair||0)>=minProb)hits.push({item,x});}));
  hits.sort((a,b)=>b.x.headEdge-a.x.headEdge);
  out.innerHTML=hits.length?hits.slice(0,20).map(({item,x})=>'<div class="ok">'+esc(item.league)+' · '+esc(item.ev.home_team)+' - '+esc(item.ev.away_team)+' · '+esc(x.name==='Draw'?'Empate':x.name)+' '+x.head.price+' ('+esc(x.head.book)+') edge '+(x.headEdge*100).toFixed(1)+'%</div>').join(''):'<span class="muted">Sin alarmas con esos filtros.</span>';
  const sig=hits.slice(0,5).map(({item,x})=>item.ev.home_team+x.name+x.head.price).join('|');
  if(hits.length&&'Notification' in window&&Notification.permission==='granted'&&(manual||sessionStorage.getItem('lastAlarmSig')!==sig)){
    new Notification('Value Bets: '+hits.length+' alarmas',{body:hits[0].item.ev.home_team+' - '+hits[0].item.ev.away_team+' · edge '+(hits[0].x.headEdge*100).toFixed(1)+'%'});
    sessionStorage.setItem('lastAlarmSig',sig);
  }
}
function summarizeTeam(fixtures,teamId){
  const rows=(fixtures||[]).filter(x=>x.goals&&x.goals.home!==null&&x.goals.away!==null);
  let w=0,d=0,l=0,gf=0,ga=0,over=0,btts=0,cs=0,fts=0;
  rows.forEach(x=>{
    const home=x.teams.home.id===teamId,forGoals=home?x.goals.home:x.goals.away,against=home?x.goals.away:x.goals.home;
    gf+=forGoals;ga+=against;if(forGoals>against)w++;else if(forGoals===against)d++;else l++;
    if(x.goals.home+x.goals.away>2.5)over++;if(x.goals.home>0&&x.goals.away>0)btts++;if(against===0)cs++;if(forGoals===0)fts++;
  });
  const n=rows.length||1;
  return {n:rows.length,w,d,l,gf:(gf/n).toFixed(2),ga:(ga/n).toFixed(2),over:Math.round(over/n*100),btts:Math.round(btts/n*100),cs:Math.round(cs/n*100),fts:Math.round(fts/n*100),rows};
}
async function loadH2H(){
  const out=document.getElementById('h2hOut');
  const homeName=document.getElementById('h2hHome').value.trim(),awayName=document.getElementById('h2hAway').value.trim();
  if(homeName.length<3||awayName.length<3){out.innerHTML='<span class="warn">Escribe los dos equipos.</span>';return;}
  out.textContent='Buscando equipos…';
  try{
    const [hs,as]=await Promise.all([api('/api/team-search?name='+encodeURIComponent(homeName)),api('/api/team-search?name='+encodeURIComponent(awayName))]);
    const home=hs.data.response?.[0]?.team,away=as.data.response?.[0]?.team;
    if(!home||!away){out.innerHTML='<span class="warn">No encontré uno de los equipos. Prueba el nombre en inglés.</span>';return;}
    const [hl,al,h2h]=await Promise.all([api('/api/team-last?team='+home.id),api('/api/team-last?team='+away.id),api('/api/h2h?home='+home.id+'&away='+away.id)]);
    const sh=summarizeTeam(hl.data.response,home.id),sa=summarizeTeam(al.data.response,away.id);
    const meetings=(h2h.data.response||[]).filter(x=>x.goals&&x.goals.home!==null);
    const hw=meetings.filter(x=>x.goals.home>x.goals.away).length,dr=meetings.filter(x=>x.goals.home===x.goals.away).length,aw=meetings.length-hw-dr;
    const over=meetings.filter(x=>x.goals.home+x.goals.away>2.5).length,btts=meetings.filter(x=>x.goals.home>0&&x.goals.away>0).length;
    const teamHtml=(team,s)=>'<div><b>'+esc(team.name)+'</b> últimos '+s.n+': '+s.w+'G '+s.d+'E '+s.l+'P · GF '+s.gf+' · GC '+s.ga+' · Over2.5 '+s.over+'% · Ambos marcan '+s.btts+'% · portería a cero '+s.cs+'% · sin marcar '+s.fts+'%</div>';
    out.innerHTML=teamHtml(home,sh)+teamHtml(away,sa)
      +'<div class="sec"><b>H2H:</b> '+meetings.length+' partidos · local '+hw+' · empate '+dr+' · visitante '+aw+(meetings.length?' · Over2.5 '+Math.round(over/meetings.length*100)+'% · Ambos marcan '+Math.round(btts/meetings.length*100)+'%':'')+'</div>'
      +meetings.slice(0,10).map(x=>'<div class="muted">'+esc((x.fixture.date||'').slice(0,10))+' · '+esc(x.teams.home.name)+' '+x.goals.home+'-'+x.goals.away+' '+esc(x.teams.away.name)+'</div>').join('');
    loadStatus(0);
  }catch(e){out.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function toggleSpain(){if(lastAnalysed) renderOdds(lastAnalysed,lastMeta);}
async function loadOdds(force=0){
  const el=document.getElementById('odds');el.textContent='Cargando…';
  try{
    const key=document.getElementById('league').value;
    const extra=key.startsWith('extra:');
    const path=extra?('/api/extra-odds?league='+encodeURIComponent(key)+(force?'&force=1':'')):('/api/odds?league='+key+(force?'&force=1':''));
    const res=await api(path);
    lastAnalysed=analyseOdds(res.data||[],leagueLabel(key),extra,key);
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
      analysed=analysed.concat(analyseOdds(res.data||[],leagueLabel(key),extra,key));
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
refreshPresets();renderPicks();loadStatus(0);
</script></body></html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML
