
import os, json, sqlite3, time, datetime, csv, io, re, unicodedata, difflib, html, base64, hashlib, hmac, secrets, asyncio, math
from urllib.parse import urlencode, urlparse, quote
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
import httpx

app = FastAPI(title="Panel Value Bets")
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
DB_PATH = os.getenv("DB_PATH", "data.db")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
CRON_SECRET = os.getenv("CRON_SECRET", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "")
STATSHUB_MCP_URL = os.getenv("STATSHUB_MCP_URL", "https://www.statshub.com/mcp").rstrip("/")
STATSHUB_OAUTH_REDIRECT_URI = os.getenv("STATSHUB_OAUTH_REDIRECT_URI", "")
STATSHUB_MCP_ACCESS_TOKEN = os.getenv("STATSHUB_MCP_ACCESS_TOKEN", "")
STATSHUB_MCP_REFRESH_TOKEN = os.getenv("STATSHUB_MCP_REFRESH_TOKEN", "")
STATSHUB_OAUTH_CLIENT_ID = os.getenv("STATSHUB_OAUTH_CLIENT_ID", "")
STATSHUB_OAUTH_CLIENT_SECRET = os.getenv("STATSHUB_OAUTH_CLIENT_SECRET", "")
STATSHUB_TOKEN_ENCRYPTION_KEY = os.getenv("STATSHUB_TOKEN_ENCRYPTION_KEY", "")
STATSHUB_TOKEN_BLOB = os.getenv("STATSHUB_TOKEN_BLOB", "")
KEYS = {
    "apiFootball": os.getenv("API_FOOTBALL_KEY", ""),
    "oddsApi": os.getenv("ODDS_API_KEY", ""),
    "footballData": os.getenv("FOOTBALL_DATA_TOKEN", ""),
    "oddsPapi": os.getenv("ODDSPAPI_KEY", ""),
    "sportmonks": os.getenv("SPORTMONKS_TOKEN", ""),
    "footballOdds": os.getenv("FOOTBALL_ODDS_API_KEY", "demo"),
    "oddsDirect": os.getenv("ODDS_DIRECT_KEY", "") or os.getenv("ODDSDIRECT_KEY", ""),
    "oddsApiIo": os.getenv("ODDS_API_IO_KEY", "") or os.getenv("ODDS_API_IO_API_KEY", ""),
}
# Opcional: casas exactas ya seleccionadas en Odds-API.io, separadas por comas.
# Si queda vacío, la app lee /bookmakers/selected y no pide casas no seleccionadas.
ODDS_API_IO_BOOKMAKERS = [x.strip() for x in os.getenv("ODDS_API_IO_BOOKMAKERS", "").split(",") if x.strip()]
# Topes locales prudentes para planes gratuitos; si pagas un plan, sube el tope
# con variables de entorno sin tocar código (ej. CAP_ODDS_API=20000).
def _cap_env(name, default):
    try:
        return max(0, int(os.getenv(name, "") or default))
    except Exception:
        return default
CAPS = {"apiFootball": _cap_env("CAP_API_FOOTBALL", 90), "oddsApi": _cap_env("CAP_ODDS_API", 450),
        "footballData": _cap_env("CAP_FOOTBALL_DATA", 500), "oddsPapi": _cap_env("CAP_ODDSPAPI", 240),
        "sportmonks": _cap_env("CAP_SPORTMONKS", 500), "footballOdds": _cap_env("CAP_FOOTBALL_ODDS", 400),
        "statshubMcp": _cap_env("CAP_STATSHUB", 280), "oddsDirect": _cap_env("CAP_ODDS_DIRECT", 450),
        "oddsApiIo": _cap_env("CAP_ODDS_API_IO", 4500)}
MONTHLY = {"oddsApi", "oddsPapi", "oddsDirect", "oddsApiIo"}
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
    conn.execute("CREATE TABLE IF NOT EXISTS oauth_tokens (provider TEXT PRIMARY KEY, payload TEXT, updated REAL)")
    conn.execute("CREATE TABLE IF NOT EXISTS scheduler_settings (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT, updated REAL)")
    conn.execute("""CREATE TABLE IF NOT EXISTS scan_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, slot_key TEXT UNIQUE, trigger_name TEXT, status TEXT,
        started_at TEXT, finished_at TEXT, group_name TEXT, leagues INTEGER DEFAULT 0,
        events INTEGER DEFAULT 0, candidates INTEGER DEFAULT 0, checked INTEGER DEFAULT 0,
        alerts_new INTEGER DEFAULT 0, alerts_seen INTEGER DEFAULT 0, errors INTEGER DEFAULT 0,
        message TEXT, payload TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT, created_at TEXT, last_seen_at TEXT,
        read_at TEXT, scan_id INTEGER, event_id TEXT, kickoff TEXT, league TEXT, league_key TEXT,
        match_name TEXT, market TEXT, selection TEXT, book TEXT, book_key TEXT, price REAL,
        min_price REAL, fair REAL, model_prob REAL, calibrated_prob REAL, edge REAL,
        calibrated_edge REAL, status TEXT, reason TEXT, payload TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_alerts_fingerprint ON alerts(fingerprint, created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_alerts_unread ON alerts(read_at, id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS live_signals (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT UNIQUE, created_at TEXT,
        fixture_id TEXT, kickoff_ms INTEGER, league TEXT, match_name TEXT, market TEXT,
        line REAL, side TEXT, selection TEXT, feed TEXT, book TEXT, odds REAL,
        fair REAL, edge REAL, demo INTEGER, result TEXT DEFAULT 'pendiente',
        profit REAL, home_goals INTEGER, away_goals INTEGER, payload TEXT)""")
    conn.commit()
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

def cache_get_any(key):
    conn = db()
    row = conn.execute("SELECT payload, updated FROM cache WHERE k=?", (key,)).fetchone()
    conn.close()
    if not row:
        return None
    return {"source": "cache", "age_seconds": int(time.time() - row[1]), "data": json.loads(row[0])}

def cache_set(key, payload):
    conn = db()
    conn.execute("INSERT INTO cache(k, payload, updated) VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET payload=excluded.payload, updated=excluded.updated", (key, json.dumps(payload), time.time()))
    conn.commit(); conn.close()

def require_auth(request):
    if APP_PASSWORD and request.headers.get("x-app-password", "") != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="Contraseña de la app incorrecta")

def _store_quota(provider, headers):
    try:
        remaining = headers.get("x-requests-remaining") or headers.get("x-ratelimit-remaining")
        used = headers.get("x-requests-used")
        if remaining is None and used is None:
            return
        cache_set("quota:" + provider, {
            "remaining": int(float(remaining)) if remaining is not None else None,
            "used": int(float(used)) if used is not None else None,
            "at": time.time()})
    except Exception:
        pass

def _quota_real(provider):
    try:
        hit = cache_get_any("quota:" + provider)
        return (hit or {}).get("data") or {}
    except Exception:
        return {}

_USAGE_LOCK = asyncio.Lock()
_ODDSDIRECT_LOCK = asyncio.Lock()
_API_FOOTBALL_SUSPENDED_UNTIL = 0.0
async def _fetch_json_inner(provider, url, headers=None, params=None, cost=1, timeout=25):
    global _API_FOOTBALL_SUSPENDED_UNTIL
    if provider == "apiFootball" and time.time() < _API_FOOTBALL_SUSPENDED_UNTIL:
        raise HTTPException(status_code=503, detail="API-Football suspendida: se ignora y se usa Football-Data/StatsHub")
    if not KEYS.get(provider):
        raise HTTPException(status_code=400, detail="Falta la clave de " + provider + " en variables de entorno")
    async with _USAGE_LOCK:
        if cost > 0 and usage_count(provider) + cost > CAPS[provider]:
            raise HTTPException(status_code=429, detail="Tope local de cuota gratuita alcanzado para " + provider)
        add_usage(provider, cost)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10)) as client:
            r = await client.get(url, headers=headers or {}, params=params or {})
    except Exception as e:
        raise HTTPException(status_code=502, detail="No se pudo conectar con " + provider + ": " + type(e).__name__)
    _store_quota(provider, r.headers)
    if r.status_code >= 400:
        if provider == "apiFootball" and "suspended" in r.text.lower():
            _API_FOOTBALL_SUSPENDED_UNTIL = time.time() + 6 * 3600
        detail = provider + " respondió HTTP " + str(r.status_code) + ": " + r.text[:300]
        if provider == "oddsApiIo":
            try:
                err = r.json()
                msg = err.get("error") or err.get("message") or err.get("detail") if isinstance(err, dict) else None
                if isinstance(msg, dict):
                    msg = msg.get("message") or msg.get("detail") or str(msg)
                if msg:
                    detail = "Odds-API.io HTTP " + str(r.status_code) + ": " + str(msg)
                    retry_after = r.headers.get("retry-after")
                    if retry_after:
                        detail += " Retry-After=" + str(retry_after)
            except Exception:
                pass
        if provider == "oddsDirect":
            try:
                err = (r.json().get("error") or {})
                if err.get("message"):
                    detail = "OddsDirect HTTP " + str(r.status_code) + " " + str(err.get("code") or "") + ": " + str(err.get("message"))
                    retry_after = r.headers.get("retry-after")
                    if retry_after:
                        detail += " Retry-After=" + str(retry_after)
            except Exception:
                pass
        raise HTTPException(status_code=502, detail=detail)
    data = r.json()
    if provider == "apiFootball" and "suspended" in json.dumps(data).lower():
        _API_FOOTBALL_SUSPENDED_UNTIL = time.time() + 6 * 3600
    return data


async def fetch_json(provider, url, headers=None, params=None, cost=1, timeout=25):
    if provider != "oddsDirect":
        return await _fetch_json_inner(provider, url, headers, params, cost, timeout)
    # Una sola peticion a la vez y reintento si la beta devuelve 429.
    async with _ODDSDIRECT_LOCK:
        attempt = 0
        while True:
            try:
                return await _fetch_json_inner(provider, url, headers, params,
                                               cost if attempt == 0 else 0, timeout)
            except HTTPException as e:
                if "HTTP 429" not in str(e.detail) or attempt >= 2:
                    raise
                m = re.search(r"Retry-After=(\d+)", str(e.detail))
                wait = min(max(int(m.group(1)), 3), 20) if m else (3 if attempt == 0 else 8)
                attempt += 1
                await asyncio.sleep(wait)

_CACHE_LOCKS = {}
async def cached_fetch(cache_key, ttl, force, provider, url, headers=None, params=None, cost=1, timeout=25):
    if not force:
        hit = cache_get(cache_key, ttl)
        if hit:
            return hit
    # Evita pagar dos veces si coinciden picks del día y escaneo programado.
    lock = _CACHE_LOCKS.setdefault(cache_key, asyncio.Lock())
    async with lock:
        if not force:
            hit = cache_get(cache_key, ttl)
            if hit:
                return hit
        data = await fetch_json(provider, url, headers, params, cost, timeout)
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
    return {"ok": True, "version": 37, "scanRunning": bool(_SCAN_STATE.get("running"))}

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
        "oddsDirect": ("https://oddsdirect.dev/api/football/competitions", {"X-API-Key": KEYS["oddsDirect"]}, {}, 1),
        "oddsApiIo": ("https://api.odds-api.io/v3/outrights", {}, {"apiKey": KEYS["oddsApiIo"], "sport": "football", "league": "spain-laliga", "kind": "season", "status": "pending,live"}, 1),
    }
    for provider in KEYS:
        item = {"configured": bool(KEYS[provider]), "usage": usage_count(provider), "cap": CAPS[provider], "period": period_for(provider),
                "demo": provider == "footballOdds" and KEYS[provider] == "demo",
                "suspended": provider == "apiFootball" and time.time() < _API_FOOTBALL_SUSPENDED_UNTIL}
        if test and KEYS[provider]:
            url, headers, params, cost = tests[provider]
            try:
                data = await fetch_json(provider, url, headers, params, cost)
                item["test"] = api_errors(data) or "ok"
                item["usage"] = usage_count(provider)
            except HTTPException as e:
                item["test"] = e.detail
            if provider == "apiFootball" and time.time() < _API_FOOTBALL_SUSPENDED_UNTIL:
                item["suspended"] = True
                item["test"] = "cuenta suspendida: se ignora 6 h y se usa Football-Data/StatsHub"
        if provider == "oddsApiIo":
            item["env"] = "ODDS_API_IO_KEY"
            item["addon"] = "outrights"
            item["bookmakersEnv"] = len(ODDS_API_IO_BOOKMAKERS)
        quota = _quota_real(provider)
        if quota:
            item["remainingReal"] = quota.get("remaining")
            item["usedReal"] = quota.get("used")
        out[provider] = item
    try:
        out["statshubMcp"] = await statshub_mcp_status(test)
    except Exception as e:
        out["statshubMcp"] = {"configured": False, "connected": False, "source": "none",
                              "usage": usage_count("statshubMcp"), "cap": CAPS["statshubMcp"],
                              "period": period_for("statshubMcp"), "hasRefreshToken": False,
                              "expiresAt": None, "test": str(e)[:220] if test else None}
    out["scoremer"] = {"configured": True, "usage": 0, "cap": 0, "period": "sin clave",
                       "test": "importador por URL match_live; puede bloquear la IP del servidor"}
    return out

# --- OddsDirect (Bet365 .com) V39: todos los mercados, sin 1X2, listado visible ---
# Alimenta picks diarios y alertas. La cuota se confirma siempre en bet365.es.
_ODDSDIRECT_BASE = "https://oddsdirect.dev/api"

def _oddsdirect_headers():
    return {"X-API-Key": KEYS.get("oddsDirect", "")}

async def _oddsdirect_get(path, params, cache_key, ttl, force=0, timeout=40, label=""):
    if force:
        fresh = cache_get(cache_key, 120)
        if fresh:
            return fresh.get("data") or {}
    try:
        hit = await cached_fetch(cache_key, ttl, force, "oddsDirect",
                                 _ODDSDIRECT_BASE + path, _oddsdirect_headers(), params,
                                 cost=1, timeout=timeout)
    except HTTPException as e:
        if label:
            raise HTTPException(status_code=e.status_code,
                                detail="paso " + label + ": " + str(e.detail))
        raise
    return hit.get("data") or {}

def _od_rows(envelope):
    data = (envelope or {}).get("data")
    return data if isinstance(data, list) else []

def _od_name(value):
    if isinstance(value, dict):
        return str(value.get("name") or "")
    return str(value or "")

def _od_clean_rows(rows):
    out = []
    for r in rows or []:
        if not isinstance(r, dict) or r.get("suspended"):
            continue
        if str(r.get("period") or "ft").lower() not in ("ft", "", "full_time", "match"):
            continue
        odds = _num(r.get("odds"))
        if not odds or odds <= 1.01:
            continue
        out.append({"market_key": str(r.get("market_key") or ""), "market": str(r.get("market") or ""),
                    "name": str(r.get("name") or ""), "line": _num(r.get("line")),
                    "odds": odds, "team": r.get("team"), "player": r.get("player")})
    return out

def _od_pick(rows, keys=None, contains=None, line=None):
    out = []
    for r in rows:
        if r.get("player"):
            continue
        key = r["market_key"].lower(); market = r["market"].lower()
        if keys and key not in keys:
            continue
        if contains and not any(c in key or c in market for c in contains):
            continue
        if line is not None and (r["line"] is None or abs(r["line"] - line) > 0.001):
            continue
        out.append(r)
    return out

def _od_pair(rows, contains, target_line, exclude=()):
    groups = {}
    for r in rows:
        if r.get("player") or r.get("team"):
            continue
        text = (r["market_key"] + " " + r["market"]).lower()
        if not any(c in text for c in contains):
            continue
        if any(x in text for x in exclude):
            continue
        if r["line"] is None:
            continue
        groups.setdefault((r["market"], r["line"]), []).append(r)
    best = None
    for (market, line), sel in groups.items():
        names = " ".join(x["name"].lower() for x in sel)
        has_over = ("over" in names or "más" in names or "mas de" in names)
        has_under = ("under" in names or "menos" in names)
        if not (has_over and has_under):
            continue
        score = abs(line - target_line) + (0.25 if "asian" in market.lower() else 0)
        if best is None or score < best[0]:
            ordered = sorted(sel, key=lambda x: 0 if ("over" in x["name"].lower() or "más" in x["name"].lower()) else 1)
            best = (score, {"market": market, "line": line,
                            "selections": [{"name": x["name"], "odds": x["odds"]} for x in ordered[:2]]})
    return best[1] if best else None

def _od_simple(sel):
    return [{"name": x["name"], "line": x["line"], "odds": x["odds"]} for x in sel]

@app.get("/api/oddsdirect/sample")
async def oddsdirect_sample(request: Request, force: int = 0):
    require_auth(request)
    if not KEYS.get("oddsDirect"):
        return {"configured": False,
                "message": "Falta ODDS_DIRECT_KEY en Render. Crea la cuenta gratis en oddsdirect.dev, crea una API key y ponla como variable ODDS_DIRECT_KEY. No la mandes por chat."}
    steps = []
    started = time.time()
    try:
        comp_env = await _oddsdirect_get("/football/competitions", {},
                                         "oddsdirect:competitions:v35", 6 * 3600, force,
                                         timeout=30, label="competiciones")
        competitions = _od_rows(comp_env)
        steps.append("competiciones ok: " + str(len(competitions)))
        pref_tokens = ["la-liga", "primera-division", "premier-league", "champions-league",
                       "segunda-division", "serie-a", "bundesliga", "ligue-1", "eredivisie"]
        pref_comp = None
        for token in pref_tokens:
            for comp in competitions:
                if not isinstance(comp, dict):
                    continue
                if token in str(comp.get("slug") or "").lower() and comp.get("id"):
                    pref_comp = comp
                    break
            if pref_comp:
                break
        attempts = [
            ("partidos 30 completos", {"limit": 30, "status": "scheduled", "strict": 1},
             "oddsdirect:fixtures:v35:a"),
            ("partidos 15 sin strict", {"limit": 15, "status": "scheduled"},
             "oddsdirect:fixtures:v35:b"),
        ]
        if pref_comp:
            attempts.append(("partidos " + str(pref_comp.get("slug") or "liga"),
                             {"limit": 15, "status": "scheduled", "strict": 1,
                              "competition_id": pref_comp.get("id")},
                             "oddsdirect:fixtures:v35:c"))
        env = None
        errors = []
        for label, params, cache_key in attempts:
            try:
                env = await _oddsdirect_get("/football/fixtures", params, cache_key,
                                            20 * 60, force, timeout=40, label=label)
                steps.append(label + " ok")
                break
            except HTTPException as e:
                errors.append(str(e.detail))
                steps.append(label + " fallo")
                if "HTTP 401" in str(e.detail) or "HTTP 403" in str(e.detail):
                    raise
        if env is None:
            raise HTTPException(status_code=502, detail=" | ".join(errors))
        fixtures = _od_rows(env)
        meta = env.get("meta") or {}
        now = datetime.datetime.now(datetime.timezone.utc)
        upcoming = []
        for f in fixtures:
            if not isinstance(f, dict):
                continue
            kickoff = _parse_dt(f.get("kickoff"))
            if not kickoff:
                continue
            hours = (kickoff - now).total_seconds() / 3600.0
            if hours < 0.2 or hours > 96:
                continue
            comp = f.get("competition") or {}
            slug = str(comp.get("slug") or "").lower() if isinstance(comp, dict) else ""
            upcoming.append((kickoff, slug, f))
        preferred = ["la-liga", "primera-division", "premier-league", "champions-league",
                     "segunda-division", "serie-a", "bundesliga", "ligue-1", "eredivisie",
                     "primeira", "championship", "europa-league", "liga-portugal"]
        def rank(item):
            kickoff, slug, _f = item
            pref = next((i for i, p in enumerate(preferred) if p in slug), 99)
            return (0 if pref < 99 else 1, pref, kickoff)
        upcoming.sort(key=rank)
        chosen, seen_comp = [], set()
        for kickoff, slug, f in upcoming:
            if slug and slug in seen_comp and len(chosen) < 3:
                continue
            chosen.append((kickoff, slug, f)); seen_comp.add(slug)
            if len(chosen) >= 3:
                break
        if len(chosen) < 3:
            for item in upcoming:
                if item not in chosen:
                    chosen.append(item)
                if len(chosen) >= 3:
                    break
        samples = []
        odds_errors = []
        for kickoff, slug, f in chosen:
            fid = str(f.get("fixture_id") or f.get("id") or "")
            if not fid:
                continue
            match_label = _od_name(f.get("home_team")) + " - " + _od_name(f.get("away_team"))
            try:
                odds_env = await _oddsdirect_get("/football/fixtures/" + quote(fid) + "/odds",
                                                 {"available": 1},
                                                 "oddsdirect:odds:v35:" + fid, 10 * 60, force,
                                                 timeout=45, label="cuotas " + match_label)
            except HTTPException as e:
                odds_errors.append(str(e.detail))
                steps.append("cuotas " + match_label + " fallo")
                continue
            steps.append("cuotas " + match_label + " ok")
            rows = _od_clean_rows(_od_rows(odds_env))
            key_counts = {}
            for r in rows:
                k = r["market_key"] or r["market"]
                key_counts[k] = key_counts.get(k, 0) + 1
            market_keys = [k + ":" + str(n) for k, n in
                           sorted(key_counts.items(), key=lambda kv: -kv[1])[:40]]
            result = _od_pick(rows, keys={"match_result"})
            goals = _od_pick(rows, keys={"over_under"}, line=2.5)
            if not goals:
                goals = [r for r in _od_pick(rows, contains=["over_under", "total goals", "goals over"],
                                             line=2.5) if not r.get("team")]
            btts = _od_pick(rows, keys={"both_teams_to_score"})
            if not btts:
                btts = _od_pick(rows, contains=["both_teams", "both teams"])
            samples.append({
                "fixtureId": fid,
                "match": _od_name(f.get("home_team")) + " - " + _od_name(f.get("away_team")),
                "competition": _od_name(f.get("competition")),
                "slug": slug,
                "kickoff": kickoff.isoformat(),
                "selections": len(rows),
                "marketKeysCount": len(key_counts),
                "marketKeys": market_keys,
                "result": _od_simple(result[:3]),
                "goals25": _od_simple(goals[:2]),
                "btts": _od_simple(btts[:2]),
                "corners": _od_pair(rows, ["corner"], 9.5,
                                    exclude=["race", "handicap", "first", "second", "half", "team"]),
                "cards": _od_pair(rows, ["card", "booking"], 4.5,
                                  exclude=["race", "handicap", "first", "second", "half", "team", "player"]),
            })
        quota = _quota_real("oddsDirect")
        if not samples and odds_errors:
            return {"configured": True, "error": " | ".join(odds_errors), "steps": steps,
                    "usage": usage_count("oddsDirect"), "cap": CAPS["oddsDirect"]}
        return {"configured": True, "fixturesTotal": meta.get("count"),
                "competitions": len(competitions),
                "upcoming72h": len(upcoming), "samples": samples, "steps": steps,
                "elapsedSeconds": round(time.time() - started, 1),
                "usage": usage_count("oddsDirect"), "cap": CAPS["oddsDirect"],
                "remainingReal": quota.get("remaining"),
                "note": "V40: todos los mercados OddsDirect alimentan picks diarios y alertas, sin 1X2. El listado de mercados revisados se ve en Inicio y Prepartido. Confirma siempre la cuota exacta en bet365.es."}
    except HTTPException as e:
        return {"configured": True, "error": e.detail, "steps": steps,
                "usage": usage_count("oddsDirect"), "cap": CAPS["oddsDirect"]}


# --- V39: OddsDirect todos los mercados -> picks diarios/alertas (sin 1X2) ---
_OD_MARKET_LABELS = {
    "both_teams_to_score": "Ambos marcan", "both_teams_cards": "Ambos equipos tarjeta",
    "double_chance": "Doble oportunidad", "draw_no_bet": "Empate no válido",
    "handicap_2way": "Hándicap asiático", "handicap_result": "Hándicap europeo",
    "correct_score": "Marcador exacto", "winning_margin": "Margen de victoria",
    "goals_range": "Rango de goles", "team_goals_range": "Rango goles equipo",
    "result_goals_range": "Resultado y rango goles",
    "double_chance_goals_range": "Doble oportunidad y rango goles",
    "team_score_either": "Equipo marca en alguna mitad",
    "team_match_bet": "Especial equipo", "team_special": "Especial equipo",
    "player_either": "Especial jugador", "player_score_or_assist": "Jugador gol o asistencia",
    "player_shot_type": "Tipo tiro jugador",
}
_OD_METRIC_LABELS = {
    "goals": "Goles", "corners": "Córners", "cards": "Tarjetas",
    "yellow_cards": "Amarillas", "red_cards": "Rojas", "shots": "Tiros",
    "shots_on_target": "Tiros a puerta", "fouls": "Faltas", "fouled": "Faltas recibidas",
    "tackles": "Entradas", "offsides": "Fueras de juego", "passes": "Pases",
    "crosses": "Centros", "saves": "Paradas", "throw_ins": "Saques de banda",
    "goal_kicks": "Saques de meta", "free_kicks": "Tiros libres",
    "clearances": "Despejes", "interceptions": "Intercepciones",
    "assists": "Asistencias",
}
_OD_DISPERSION = {"goals": 999, "corners": 28, "cards": 10, "yellow_cards": 10,
                  "red_cards": 3, "shots": 18, "shots_on_target": 12, "fouls": 22,
                  "fouled": 18, "tackles": 28, "offsides": 8, "passes": 90,
                  "crosses": 22, "saves": 11, "throw_ins": 38, "goal_kicks": 20,
                  "free_kicks": 28, "clearances": 38, "interceptions": 22, "assists": 4}

def _od_entity_name(value):
    if isinstance(value, dict):
        return str(value.get("name") or value.get("title") or value.get("player") or value.get("team") or "")
    return str(value or "")

def _od_norm_text(value):
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()

def _od_metric_for_row(row):
    key = str(row.get("market_key") or "").lower()
    text = key + " " + _od_norm_text(row.get("market"))
    checks = [
        ("shots_on_target", ["shots_on_target", "shots on target", "shot on target"]),
        ("throw_ins", ["throw_ins", "throw ins", "throw in"]),
        ("goal_kicks", ["goal_kicks", "goal kicks", "goal kick"]),
        ("free_kicks", ["free_kicks", "free kicks", "free kick"]),
        ("yellow_cards", ["yellow_cards", "yellow cards", "yellow card"]),
        ("red_cards", ["red_cards", "red cards", "red card"]),
        ("fouled", ["player_fouled", "fouled", "fouls won", "fouls drawn"]),
        ("shots", ["shots", "shot"]),
        ("corners", ["corners", "corner"]),
        ("cards", ["cards", "card", "bookings", "booking"]),
        ("tackles", ["tackles", "tackle"]),
        ("offsides", ["offsides", "offside"]),
        ("passes", ["passes", "pass"]),
        ("crosses", ["crosses", "cross"]),
        ("saves", ["saves", "save"]),
        ("clearances", ["clearances", "clearance"]),
        ("interceptions", ["interceptions", "interception"]),
        ("fouls", ["fouls", "foul"]),
        ("assists", ["assists", "assist"]),
        ("goals", ["goals", "goal", "score"]),
    ]
    for metric, needles in checks:
        if any(n in text for n in needles):
            return metric
    return None

def _od_market_label(row):
    key = str(row.get("market_key") or "").lower()
    if key in _OD_MARKET_LABELS:
        return _OD_MARKET_LABELS[key]
    metric = _od_metric_for_row(row)
    if metric:
        base = _OD_METRIC_LABELS.get(metric, metric)
        if row.get("player"):
            return base + " jugador"
        if row.get("team"):
            return base + " equipo"
        return base
    raw = str(row.get("market") or key or "Mercado").strip()
    return raw[:60]

def _od_selection_kind(row):
    name = _od_norm_text(row.get("name"))
    if re.match(r"^(over|mas de|more than)\b", name) or name.startswith("+"):
        return "over"
    if re.match(r"^(under|menos de|less than)\b", name):
        return "under"
    if re.match(r"^(exactly|exacto|exact)\b", name):
        return "exact"
    if name in {"yes", "si"}:
        return "yes"
    if name == "no":
        return "no"
    line = row.get("line")
    if line is not None and abs(line - round(line)) < 1e-9 and name == str(int(round(line))):
        return "exact"
    return "other"

def _od_is_1x2(row):
    key = str(row.get("market_key") or "").lower()
    label_norm = _od_norm_text(row.get("market"))
    return key in {"match_result", "1x2", "moneyline", "match_winner"} or label_norm in {"match result", "1x2", "full time result"}

def _od_group_rows(rows):
    groups = {}
    no_line_keys = {"double_chance", "draw_no_bet", "handicap_2way", "handicap_result",
                    "winning_margin", "correct_score", "goals_range", "team_goals_range",
                    "result_goals_range", "double_chance_goals_range", "team_match_bet",
                    "team_special", "player_either"}
    for row in rows or []:
        key = str(row.get("market_key") or "").lower()
        label_norm = _od_norm_text(row.get("market"))
        # Regla del usuario: el 1X2 queda fuera siempre.
        if _od_is_1x2(row):
            continue
        kind = _od_selection_kind(row)
        line_key = None if key in no_line_keys else row.get("line")
        if kind in {"yes", "no"} and key not in {"both_teams_to_score", "both_teams_cards", "team_score_either"}:
            line_key = row.get("line")
        group_key = (key or label_norm, label_norm, _od_norm_text(_od_entity_name(row.get("team"))),
                     _od_norm_text(_od_entity_name(row.get("player"))), line_key)
        groups.setdefault(group_key, []).append(row)
    out = []
    for group_key, items in groups.items():
        dedup = {}
        for row in items:
            sel_key = (_od_norm_text(row.get("name")), row.get("line"))
            if sel_key not in dedup or row["odds"] > dedup[sel_key]["odds"]:
                dedup[sel_key] = row
        out.append((group_key, list(dedup.values())))
    return out

def _od_team_side(name, ctx):
    if not name:
        return None
    if _team_match_score(ctx.get("home") or "", name) >= 0.62:
        return "home"
    if _team_match_score(ctx.get("away") or "", name) >= 0.62:
        return "away"
    return None

def _od_metric_values(stats, metric):
    return (((stats or {}).get("statshub") or {}).get("metrics") or {}).get(metric) or {}

def _od_lambda(ctx, metric, team_name=None, player_name=None):
    if not metric:
        return None
    if player_name:
        item = (ctx.get("player_stats") or {}).get(_od_norm_text(player_name) + "|" + metric)
        return _num((item or {}).get("average")) if item else None
    home_v = _od_metric_values(ctx.get("home_stats"), metric)
    away_v = _od_metric_values(ctx.get("away_stats"), metric)
    side = _od_team_side(team_name, ctx) if team_name else None
    if side:
        own = home_v if side == "home" else away_v
        opp = away_v if side == "home" else home_v
        if _num(own.get("for")) is not None and _num(opp.get("against")) is not None:
            return (own["for"] + opp["against"]) / 2
        return _num(own.get("for"))
    combined = ((ctx.get("combined") or {}).get(metric) or {})
    if _num(combined.get("total")) is not None:
        return combined["total"]
    vals = [home_v.get("for"), away_v.get("against"), away_v.get("for"), home_v.get("against")]
    if all(_num(v) is not None for v in vals):
        return sum(vals) / 2
    if _num(home_v.get("for")) is not None and _num(away_v.get("for")) is not None:
        return home_v["for"] + away_v["for"]
    totals = [v for v in (home_v.get("total"), away_v.get("total")) if _num(v) is not None]
    return sum(totals) / len(totals) if totals else None

def _od_over_prob(lam, line, metric):
    if lam is None or line is None or lam <= 0:
        return None
    r = _OD_DISPERSION.get(metric, 20)
    return _poisson_over(lam, line) if r >= 900 else _nb_over(lam, line, r)

def _od_parse_range(text):
    raw = _od_norm_text(text)
    m = re.search(r"\b(\d+)\s+(?:or more|mas|plus)\b", raw) or re.search(r"\b(\d+)\s*\+", str(text or ""))
    if m:
        return int(m.group(1)), None
    m = re.search(r"\b(\d+)\s*(?:-|to|a)\s*(\d+)\b", str(text or ""))
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"\b(?:exactly|exacto|exact)?\s*(\d+)\b", raw)
    if m and ("range" in raw or "exact" in raw or re.fullmatch(r"\d+", raw)):
        value = int(m.group(1))
        return value, value
    return None

def _od_range_prob(lam, bounds, metric="goals"):
    if lam is None or not bounds:
        return None
    lo, hi = bounds
    p_lo = _od_over_prob(lam, lo - 0.5, metric) if lo > 0 else 1.0
    p_hi = _od_over_prob(lam, hi + 0.5, metric) if hi is not None else 0.0
    return _clamp(p_lo - p_hi, 0, 1)

def _od_matrix_prob(ctx, predicate):
    matrix = ctx.get("matrix")
    if not matrix:
        return None
    return _clamp(sum(matrix[h][a] for h in range(11) for a in range(11) if predicate(h, a)), 0, 1)

def _od_side_from_text(text, ctx):
    raw = _od_norm_text(text)
    if raw in {"1x", "home or draw"} or (_od_norm_text(ctx.get("home")) in raw and "draw" in raw):
        return "home_draw"
    if raw in {"x2", "away or draw"} or (_od_norm_text(ctx.get("away")) in raw and "draw" in raw):
        return "away_draw"
    if raw in {"12", "home or away"} or (_od_norm_text(ctx.get("home")) in raw and _od_norm_text(ctx.get("away")) in raw):
        return "home_away"
    if raw in {"x", "draw", "empate", "tie"}:
        return "draw"
    home_norm, away_norm = _od_norm_text(ctx.get("home")), _od_norm_text(ctx.get("away"))
    if home_norm and home_norm in raw:
        return "home"
    if away_norm and away_norm in raw:
        return "away"
    if "home" in raw or raw == "1":
        return "home"
    if "away" in raw or raw == "2":
        return "away"
    if "draw" in raw or "empate" in raw:
        return "draw"
    return None

def _od_signed_line(row):
    m = re.search(r"([+-]\d+(?:[.,]\d+)?)", str(row.get("name") or ""))
    if m:
        return float(m.group(1).replace(",", "."))
    return row.get("line")

def _od_yes_prob(row, ctx):
    key = str(row.get("market_key") or "").lower()
    team_name = _od_entity_name(row.get("team"))
    player_name = _od_entity_name(row.get("player"))
    if key == "both_teams_to_score":
        return _od_matrix_prob(ctx, lambda h, a: h > 0 and a > 0)
    if key == "both_teams_cards":
        lh = _od_lambda(ctx, "cards", ctx.get("home"))
        la = _od_lambda(ctx, "cards", ctx.get("away"))
        if lh is None or la is None:
            return None
        return (1 - math.exp(-lh)) * (1 - math.exp(-la))
    if key == "team_score_either":
        side = _od_team_side(team_name or row.get("name"), ctx)
        lam = ctx.get("lh") if side == "home" else ctx.get("la") if side == "away" else None
        if lam is None:
            return None
        p_half = 1 - math.exp(-lam / 2)
        return 1 - (1 - p_half) ** 2
    metric = _od_metric_for_row(row)
    lam = _od_lambda(ctx, metric, team_name or None, player_name or None)
    line = row.get("line")
    if line is None:
        line = 0.5
    return _od_over_prob(lam, line, metric)

def _od_model_prob(row, ctx):
    key = str(row.get("market_key") or "").lower()
    name = str(row.get("name") or "")
    raw = _od_norm_text(name + " " + str(row.get("market") or ""))
    team_name = _od_entity_name(row.get("team"))
    player_name = _od_entity_name(row.get("player"))
    kind = _od_selection_kind(row)
    if kind == "yes":
        return _od_yes_prob(row, ctx)
    if kind == "no":
        p = _od_yes_prob(row, ctx)
        return 1 - p if p is not None else None
    if key == "double_chance":
        side = _od_side_from_text(name, ctx)
        return {"home_draw": _od_matrix_prob(ctx, lambda h, a: h >= a),
                "away_draw": _od_matrix_prob(ctx, lambda h, a: a >= h),
                "home_away": _od_matrix_prob(ctx, lambda h, a: h != a)}.get(side)
    if key == "draw_no_bet":
        side = _od_team_side(team_name or name, ctx) or _od_side_from_text(name, ctx)
        win = _od_matrix_prob(ctx, lambda h, a: h > a) if side == "home" else _od_matrix_prob(ctx, lambda h, a: a > h) if side == "away" else None
        draw = _od_matrix_prob(ctx, lambda h, a: h == a)
        return win / (win + (1 - win - draw)) if win is not None and draw is not None and win + (1 - win - draw) > 0 else None
    if key in {"handicap_2way", "handicap_result"}:
        side = _od_team_side(team_name or name, ctx) or _od_side_from_text(name, ctx)
        line = _od_signed_line(row)
        if line is None:
            return None
        if side == "draw":
            return _od_matrix_prob(ctx, lambda h, a: abs((h - a) + line) < 1e-9)
        if side == "home":
            return _od_matrix_prob(ctx, lambda h, a: (h - a) + line > 0.25) if key == "handicap_2way" else _od_matrix_prob(ctx, lambda h, a: (h - a) + line > 0)
        if side == "away":
            return _od_matrix_prob(ctx, lambda h, a: (a - h) + line > 0.25) if key == "handicap_2way" else _od_matrix_prob(ctx, lambda h, a: (a - h) + line > 0)
        return None
    if key == "correct_score":
        m = re.search(r"\b(\d+)\s*[-:]\s*(\d+)\b", name)
        if not m or not ctx.get("matrix"):
            return None
        h, a = int(m.group(1)), int(m.group(2))
        return ctx["matrix"][h][a] if h < 11 and a < 11 else None
    if key == "winning_margin":
        side = _od_team_side(team_name or name, ctx) or _od_side_from_text(name, ctx)
        if side == "draw" or "draw" in raw:
            return _od_matrix_prob(ctx, lambda h, a: h == a)
        bounds = _od_parse_range(name)
        if not bounds or side not in {"home", "away"}:
            return None
        lo, hi = bounds
        if side == "home":
            return _od_matrix_prob(ctx, lambda h, a: h - a >= lo and (hi is None or h - a <= hi))
        return _od_matrix_prob(ctx, lambda h, a: a - h >= lo and (hi is None or a - h <= hi))
    if key in {"goals_range", "team_goals_range", "result_goals_range", "double_chance_goals_range"}:
        bounds = _od_parse_range(name)
        if not bounds:
            return None
        lo, hi = bounds
        if key == "goals_range":
            return _od_range_prob((ctx.get("lh") or 0) + (ctx.get("la") or 0) if ctx.get("lh") is not None else None, bounds)
        if key == "team_goals_range":
            side = _od_team_side(team_name or name, ctx)
            lam = ctx.get("lh") if side == "home" else ctx.get("la") if side == "away" else None
            return _od_range_prob(lam, bounds)
        side = _od_side_from_text(name, ctx)
        if key == "double_chance_goals_range":
            pred = {"home_draw": lambda h, a: h >= a, "away_draw": lambda h, a: a >= h,
                    "home_away": lambda h, a: h != a}.get(side)
        else:
            pred = {"home": lambda h, a: h > a, "away": lambda h, a: a > h,
                    "draw": lambda h, a: h == a}.get(side)
        if not pred:
            return None
        return _od_matrix_prob(ctx, lambda h, a: pred(h, a) and h + a >= lo and (hi is None or h + a <= hi))
    if key == "player_score_or_assist" or ("score or assist" in raw and player_name):
        goals = _od_lambda(ctx, "goals", None, player_name)
        assists = _od_lambda(ctx, "assists", None, player_name)
        if goals is None and assists is None:
            return None
        return 1 - math.exp(-((goals or 0) + (assists or 0)))
    if key in {"team_match_bet", "team_special", "player_either", "player_shot_type", "player_fouls_cards"}:
        side = _od_team_side(team_name or name, ctx)
        lam_team = ctx.get("lh") if side == "home" else ctx.get("la") if side == "away" else None
        lam_opp = ctx.get("la") if side == "home" else ctx.get("lh") if side == "away" else None
        if "clean sheet" in raw and lam_opp is not None:
            return math.exp(-lam_opp)
        if "score first" in raw and lam_team is not None and lam_opp is not None:
            return lam_team / (lam_team + lam_opp) * (1 - math.exp(-(lam_team + lam_opp)))
        if ("win either half" in raw or "win a half" in raw) and ctx.get("lh") is not None:
            half = _score_matrix(ctx["lh"] / 2, ctx["la"] / 2)
            p = sum(half[h][a] for h in range(11) for a in range(11) if (h > a if side == "home" else a > h))
            return 1 - (1 - p) ** 2
        if "win both halves" in raw and ctx.get("lh") is not None:
            half = _score_matrix(ctx["lh"] / 2, ctx["la"] / 2)
            p = sum(half[h][a] for h in range(11) for a in range(11) if (h > a if side == "home" else a > h))
            return p ** 2
        metric = _od_metric_for_row(row)
        lam = _od_lambda(ctx, metric, team_name or None, player_name or None)
        line = row.get("line") if row.get("line") is not None else 0.5
        return _od_over_prob(lam, line, metric)
    return None

def _od_build_context(fixture, home_stats, away_stats, player_stats=None):
    home = _od_name(fixture.get("home_team"))
    away = _od_name(fixture.get("away_team"))
    home_out = _merge_statshub_team({}, home_stats) if home_stats else {}
    away_out = _merge_statshub_team({}, away_stats) if away_stats else {}
    combined = _combined_statshub(home_out, away_out)
    ctx = {"home": home, "away": away, "home_stats": home_out, "away_stats": away_out,
           "combined": combined, "player_stats": player_stats or {}}
    home_goals = _od_metric_values(home_out, "goals")
    away_goals = _od_metric_values(away_out, "goals")
    lh = la = None
    if _num(home_goals.get("for")) is not None and _num(away_goals.get("against")) is not None:
        lh = (home_goals["for"] + away_goals["against"]) / 2
    if _num(away_goals.get("for")) is not None and _num(home_goals.get("against")) is not None:
        la = (away_goals["for"] + home_goals["against"]) / 2
    home_xg = _od_metric_values(home_out, "xg")
    away_xg = _od_metric_values(away_out, "xg")
    if lh is not None and _num(home_xg.get("for")) is not None and _num(away_xg.get("against")) is not None:
        lh = 0.7 * lh + 0.3 * ((home_xg["for"] + away_xg["against"]) / 2)
    if la is not None and _num(away_xg.get("for")) is not None and _num(home_xg.get("against")) is not None:
        la = 0.7 * la + 0.3 * ((away_xg["for"] + home_xg["against"]) / 2)
    ctx["lh"] = _clamp(lh, 0.15, 3.8) if lh is not None else None
    ctx["la"] = _clamp(la, 0.15, 3.8) if la is not None else None
    ctx["matrix"] = _score_matrix(ctx["lh"], ctx["la"]) if ctx["lh"] is not None and ctx["la"] is not None else None
    metrics_count = len(((home_out.get("statshub") or {}).get("metrics") or {})) + len(((away_out.get("statshub") or {}).get("metrics") or {}))
    source = str(((home_out.get("statshub") or {}).get("source") or (away_out.get("statshub") or {}).get("source") or ""))
    ctx["quality"] = _clamp(0.35 + min(metrics_count, 24) / 60 + (0.12 if "MCP" in source else 0.05 if source else 0), 0.3, 0.92)
    ctx["source"] = source or "StatsHub"
    return ctx

def _od_analyse_fixture(fixture, rows, ctx):
    fid = str(fixture.get("fixture_id") or fixture.get("id") or "")
    comp = fixture.get("competition") or {}
    league = _od_name(comp)
    slug = str(comp.get("slug") or "").lower() if isinstance(comp, dict) else ""
    kickoff = _parse_dt(fixture.get("kickoff"))
    picks, modelled_groups, modelled_keys, modelled_by_key = [], 0, set(), {}
    now_ms = int(time.time() * 1000)
    for _group_key, items in _od_group_rows(rows):
        if not items:
            continue
        kinds = [_od_selection_kind(r) for r in items]
        selections = []
        if "over" in kinds and "under" in kinds:
            over = next(r for r in items if _od_selection_kind(r) == "over")
            under = next(r for r in items if _od_selection_kind(r) == "under")
            exact = next((r for r in items if _od_selection_kind(r) == "exact"), None)
            line = over.get("line") if over.get("line") is not None else under.get("line")
            if line is None:
                continue
            if abs(line - round(line)) < 1e-9 and not exact:
                continue
            metric = _od_metric_for_row(over)
            lam = _od_lambda(ctx, metric, _od_entity_name(over.get("team")) or None,
                             _od_entity_name(over.get("player")) or None)
            p_over = _od_over_prob(lam, line, metric)
            if p_over is None:
                continue
            if exact:
                p_exact = _clamp((_od_over_prob(lam, line - 0.5, metric) or 0) - (_od_over_prob(lam, line + 0.5, metric) or 0), 0, 1)
                selections = [(over, p_over, lam), (exact, p_exact, lam), (under, _clamp(1 - p_over - p_exact, 0, 1), lam)]
            else:
                selections = [(over, p_over, lam), (under, 1 - p_over, lam)]
        elif "yes" in kinds and "no" in kinds:
            yes = next(r for r in items if _od_selection_kind(r) == "yes")
            no = next(r for r in items if _od_selection_kind(r) == "no")
            p_yes = _od_yes_prob(yes, ctx)
            if p_yes is None:
                continue
            metric = _od_metric_for_row(yes)
            lam = _od_lambda(ctx, metric, _od_entity_name(yes.get("team")) or None,
                             _od_entity_name(yes.get("player")) or None)
            selections = [(yes, p_yes, lam), (no, 1 - p_yes, lam)]
        else:
            if len(items) < 2 or len(items) > 40:
                continue
            modelled = []
            for row in items:
                prob = _od_model_prob(row, ctx)
                if prob is None:
                    modelled = None
                    break
                modelled.append((row, prob, None))
            if not modelled:
                continue
            total_model = sum(p for _r, p, _l in modelled)
            if not (0.8 <= total_model <= 1.2):
                continue
            selections = [(r, p / total_model, lam) for r, p, lam in modelled]
        if len(selections) < 2:
            continue
        overround = sum(1 / r["odds"] for r, _p, _l in selections)
        if overround < 0.98 or overround > 1.35:
            continue
        modelled_groups += 1
        modelled_key = str(items[0].get("market_key") or items[0].get("market") or "")
        modelled_keys.add(modelled_key)
        modelled_by_key[modelled_key] = modelled_by_key.get(modelled_key, 0) + 1
        for index, (row, model_prob, lam) in enumerate(selections):
            fair = (1 / row["odds"]) / overround
            quality = ctx.get("quality", 0.5)
            if row.get("player"):
                quality = min(quality, 0.68)
            calibrated = _calibrate_prob_server(fair, model_prob, _od_market_label(row), quality)
            calibrated_edge = calibrated * row["odds"] - 1
            if calibrated < 0.55 and calibrated_edge < 0.015:
                continue
            margin = overround - 1
            passes = (calibrated >= 0.65 and calibrated <= 0.92 and fair >= 0.58 and
                      0.03 <= calibrated_edge <= 0.12 and 1.10 <= row["odds"] <= 2.10 and overround <= 1.16)
            status = "MODELO" if passes else "CERCA" if calibrated >= 0.60 and calibrated_edge >= 0.015 else "SIN VALUE"
            cls = "warn" if status in {"MODELO", "CERCA"} else "muted"
            market_label = _od_market_label(row)
            entity = _od_entity_name(row.get("player")) or _od_entity_name(row.get("team"))
            selection_name = str(row.get("name") or "").strip()
            if row.get("line") is not None and _od_selection_kind(row) in {"over", "under", "exact"} and str(row["line"]) not in selection_name:
                selection_name += " " + ("%g" % row["line"])
            selection = market_label + (": " + entity if entity and _od_norm_text(entity) not in _od_norm_text(selection_name) else "") + " " + selection_name
            metric = _od_metric_for_row(row)
            correlation = metric or ("goles" if any(x in str(row.get("market_key") or "") for x in ["goal", "score", "handicap", "double", "margin"]) else str(row.get("market_key") or market_label))
            score = (72 if status == "MODELO" else 48 if status == "CERCA" else 10)
            score += min(max(calibrated_edge, 0), 0.12) * 220 + calibrated * 10 + quality * 5
            score -= max(0, margin - 0.06) * 90
            if row.get("player"):
                score -= 4
            notes = ["OddsDirect todos los mercados, sin 1X2", "StatsHub " + str(ctx.get("source") or "")]
            if lam is not None:
                notes.append("media modelo %.2f" % lam)
            if ctx.get("lh") is not None:
                notes.append("goles esperados %.2f - %.2f" % (ctx["lh"], ctx["la"]))
            notes.append("margen mercado %.1f%%" % (margin * 100))
            picks.append({
                "id": "od:%s|%s|%s|%s" % (fid, row.get("market_key"), _od_norm_text(entity), _od_norm_text(selection_name)),
                "eventId": "od:" + fid, "match": ctx["home"] + " - " + ctx["away"],
                "home": ctx["home"], "away": ctx["away"], "league": league,
                "leagueKey": "oddsdirect:" + slug, "date": kickoff.isoformat() if kickoff else "",
                "market": market_label, "marketKey": str(row.get("market_key") or ""),
                "point": row.get("line"), "side": "A" if index == 0 else "B",
                "selection": selection, "label": selection_name, "fair": fair,
                "modelProb": model_prob, "calibratedProb": calibrated,
                "calibratedEdge": calibrated_edge, "ownEdge": model_prob * row["odds"] - 1,
                "modelQuality": quality, "price": row["odds"], "effectivePrice": row["odds"],
                "book": "Bet365 (OddsDirect .com, confirmar .es)", "bookKey": "bet365_es",
                "updated": now_ms, "edge": fair * row["odds"] - 1,
                "spainEdge": fair * row["odds"] - 1, "secondSpainEdge": None,
                "betfairEdge": None, "generalEdge": fair * row["odds"] - 1,
                "status": status, "reason": "Todos los mercados OddsDirect con StatsHub; confirma cuota exacta en bet365.es",
                "cls": cls, "score": score, "fairPrice": 1 / calibrated if calibrated else None,
                "minPrice": _ceil_cent(1.02 / calibrated) if calibrated else None,
                "refBook": "Bet365.com sin margen", "confidence": 0.68 if row.get("player") else 0.8,
                "correlationGroup": correlation, "source": "oddsDirect",
                "overround": overround, "margin": margin, "lambda": lam,
                "strongModel": {"lh": ctx.get("lh"), "la": ctx.get("la"),
                                "total": (ctx.get("lh") or 0) + (ctx.get("la") or 0) if ctx.get("lh") is not None else None,
                                "quality": quality, "notes": notes},
                "offersSummary": [{"key": "bet365_es", "book": "Bet365", "price": row["odds"],
                                   "effective": row["odds"], "updated": now_ms}],
            })
    picks.sort(key=lambda p: p.get("score") or 0, reverse=True)
    return picks, {"modelledGroups": modelled_groups, "modelledMarketKeys": sorted(modelled_keys), "modelledGroupsByKey": modelled_by_key}

def _od_player_candidates(rows, limit=4):
    out, seen = [], set()
    for _key, items in _od_group_rows(rows):
        kinds = [_od_selection_kind(r) for r in items]
        if not (("over" in kinds and "under" in kinds) or ("yes" in kinds and "no" in kinds)):
            continue
        overround = sum(1 / r["odds"] for r in items if _od_selection_kind(r) in {"over", "under", "exact", "yes", "no"})
        if overround <= 0 or overround > 1.2:
            continue
        for row in items:
            player = _od_entity_name(row.get("player"))
            metric = _od_metric_for_row(row)
            if not player or not metric:
                continue
            fair = (1 / row["odds"]) / overround
            if fair < 0.50 or not (1.10 <= row["odds"] <= 2.40):
                continue
            key = _od_norm_text(player) + "|" + metric
            if key in seen:
                continue
            seen.add(key)
            out.append((fair, player, metric))
    out.sort(reverse=True)
    return [(player, metric) for _fair, player, metric in out[:limit]]

async def _oddsdirect_daily_picks(force=0, limit=6):
    if not KEYS.get("oddsDirect"):
        return {"configured": False, "picks": [], "fixturesChecked": 0,
                "message": "Falta ODDS_DIRECT_KEY en Render"}
    limit = max(1, min(int(limit or 6), 8))
    quota = _quota_real("oddsDirect")
    remaining = quota.get("remaining")
    if remaining is not None and remaining <= 12 and not force:
        return {"configured": True, "picks": [], "fixturesChecked": 0, "remainingReal": remaining,
                "message": "OddsDirect con pocos créditos: se reserva la cuota"}
    attempts = [({"limit": 50, "status": "scheduled", "strict": 1}, "oddsdirect:fixtures:v38:a"),
                ({"limit": 30, "status": "scheduled"}, "oddsdirect:fixtures:v38:b")]
    env, errors = None, []
    for params, cache_key in attempts:
        try:
            env = await _oddsdirect_get("/football/fixtures", params, cache_key, 20 * 60, force,
                                        timeout=40, label="partidos picks")
            break
        except HTTPException as e:
            errors.append(str(e.detail))
            if "HTTP 401" in str(e.detail) or "HTTP 403" in str(e.detail):
                break
    if env is None:
        return {"configured": True, "picks": [], "fixturesChecked": 0,
                "message": " | ".join(errors)[:300], "remainingReal": remaining}
    now = datetime.datetime.now(datetime.timezone.utc)
    upcoming = []
    for fixture in _od_rows(env):
        if not isinstance(fixture, dict):
            continue
        kickoff = _parse_dt(fixture.get("kickoff"))
        if not kickoff:
            continue
        hours = (kickoff - now).total_seconds() / 3600
        if hours < 0.2 or hours > 48:
            continue
        comp = fixture.get("competition") or {}
        slug = str(comp.get("slug") or "").lower() if isinstance(comp, dict) else ""
        upcoming.append((kickoff, slug, fixture))
    preferred = ["la-liga", "primera-division", "premier-league", "champions-league",
                 "segunda-division", "serie-a", "bundesliga", "ligue-1", "eredivisie",
                 "primeira", "championship", "europa-league", "liga-portugal"]
    def rank(item):
        kickoff, slug, _fixture = item
        pref = next((i for i, token in enumerate(preferred) if token in slug), 99)
        return (0 if pref < 99 else 1, pref, kickoff)
    upcoming.sort(key=rank)
    chosen, seen_comp = [], set()
    for item in upcoming:
        if item[1] and item[1] in seen_comp:
            continue
        chosen.append(item); seen_comp.add(item[1])
        if len(chosen) >= limit:
            break
    if len(chosen) < limit:
        for item in upcoming:
            if item not in chosen:
                chosen.append(item)
            if len(chosen) >= limit:
                break
    all_picks, checked, selections_seen, selections_seen_total, modelled_groups = [], 0, 0, 0, 0
    markets_reviewed, markets_by_fixture = {}, []
    fixture_errors = []
    for _kickoff, slug, fixture in chosen:
        fid = str(fixture.get("fixture_id") or fixture.get("id") or "")
        if not fid:
            continue
        home, away = _od_name(fixture.get("home_team")), _od_name(fixture.get("away_team"))
        try:
            odds_env = await _oddsdirect_get("/football/fixtures/" + quote(fid) + "/odds",
                                             {"available": 1}, "oddsdirect:odds:v38:" + fid,
                                             10 * 60, force, timeout=45, label="cuotas picks " + home)
        except HTTPException as e:
            fixture_errors.append(str(e.detail)[:180])
            continue
        rows = _od_clean_rows(_od_rows(odds_env))
        selections_seen_total += len(rows)
        selections_seen += sum(1 for r in rows if not _od_is_1x2(r))
        fixture_markets = {}
        for row in rows:
            market_key = str(row.get("market_key") or row.get("market") or "")
            if not market_key:
                continue
            excluded = _od_is_1x2(row)
            label = "1X2" if excluded else _od_market_label(row)
            aggregate = markets_reviewed.setdefault(market_key, {
                "key": market_key, "label": label, "selections": 0,
                "fixtureIds": set(), "modelledFixtureIds": set(),
                "modelledGroups": 0, "candidatePicks": 0, "excluded": excluded})
            aggregate["selections"] += 1
            aggregate["fixtureIds"].add(fid)
            fixture_item = fixture_markets.setdefault(market_key, {
                "key": market_key, "label": label, "selections": 0,
                "modelledGroups": 0, "candidatePicks": 0, "excluded": excluded})
            fixture_item["selections"] += 1
        league_label = _od_name(fixture.get("competition")) or slug
        try:
            home_stats = await statshub_team_stats(home, "home", league_label)
        except Exception:
            home_stats = None
        try:
            away_stats = await statshub_team_stats(away, "away", league_label)
        except Exception:
            away_stats = None
        player_stats = {}
        for player, metric in _od_player_candidates(rows, limit=4):
            try:
                found = await statshub_mcp_player_stats(player, metric)
            except Exception:
                found = None
            if found:
                player_stats[_od_norm_text(player) + "|" + metric] = found
        ctx = _od_build_context(fixture, home_stats, away_stats, player_stats)
        picks, info = _od_analyse_fixture(fixture, rows, ctx)
        all_picks.extend(picks)
        modelled_groups += info.get("modelledGroups") or 0
        for market_key, groups in (info.get("modelledGroupsByKey") or {}).items():
            if market_key in markets_reviewed:
                markets_reviewed[market_key]["modelledGroups"] += groups
                markets_reviewed[market_key]["modelledFixtureIds"].add(fid)
            if market_key in fixture_markets:
                fixture_markets[market_key]["modelledGroups"] += groups
        for pick in picks:
            market_key = str(pick.get("marketKey") or "")
            if market_key in markets_reviewed:
                markets_reviewed[market_key]["candidatePicks"] += 1
            if market_key in fixture_markets:
                fixture_markets[market_key]["candidatePicks"] += 1
        fixture_market_list = sorted(
            fixture_markets.values(),
            key=lambda x: (x["excluded"], -(x["modelledGroups"] or 0), -(x["selections"] or 0), x["label"]))
        markets_by_fixture.append({
            "fixtureId": fid, "match": home + " - " + away, "league": league_label,
            "kickoff": fixture.get("kickoff") or "",
            "selections": sum(1 for r in rows if not _od_is_1x2(r)),
            "selectionsTotal": len(rows), "markets": fixture_market_list})
        checked += 1
    all_picks.sort(key=lambda p: p.get("score") or 0, reverse=True)
    markets_reviewed_list = []
    for item in markets_reviewed.values():
        markets_reviewed_list.append({
            "key": item["key"], "label": item["label"], "selections": item["selections"],
            "fixtures": len(item["fixtureIds"]), "modelledFixtures": len(item["modelledFixtureIds"]),
            "modelledGroups": item["modelledGroups"], "candidatePicks": item["candidatePicks"],
            "excluded": item["excluded"]})
    markets_reviewed_list.sort(key=lambda x: (x["excluded"], -(x["modelledGroups"] or 0),
                                              -(x["selections"] or 0), x["label"]))
    quota = _quota_real("oddsDirect")
    return {"configured": True, "picks": all_picks[:80], "fixturesChecked": checked,
            "fixturesSeen": len(upcoming), "selectionsSeen": selections_seen,
            "selectionsSeenTotal": selections_seen_total,
            "marketKeysSeen": sum(1 for x in markets_reviewed_list if not x["excluded"]),
            "marketsReviewed": markets_reviewed_list,
            "marketsByFixture": markets_by_fixture,
            "modelledGroups": modelled_groups, "errors": fixture_errors[:3],
            "usage": usage_count("oddsDirect"), "cap": CAPS["oddsDirect"],
            "remainingReal": quota.get("remaining"),
            "message": "OddsDirect: todos los mercados revisados, sin 1X2"}

@app.get("/api/oddsdirect/daily-picks")
async def oddsdirect_daily_picks(request: Request, force: int = 0, limit: int = 6):
    require_auth(request)
    return {"source": "oddsDirect", "age_seconds": 0,
            "data": await _oddsdirect_daily_picks(force=force, limit=limit)}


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
        hit = cache_get(cache_key, 60)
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


def _scoremer_match_id(value):
    text = str(value or "").strip()
    patterns = [
        r"match[_-]?live/(\d+)",
        r"live[_-]?match/(\d+)",
        r"[?&](?:match_?id|id|mid)=(\d+)",
        r"scoremer\.com/[^\s]*?/(\d{4,})(?:[/?#\s]|$)",
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            return m.group(1)
    m = re.fullmatch(r"(\d{4,})", text)
    return m.group(1) if m else None

def _scoremer_lines(raw):
    text = re.sub(r"(?is)<(script|style|noscript).*?</\1>", "\n", raw or "")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?s)<[^>]+>", "\n", text)
    text = html.unescape(text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return [line for line in lines if line]

def _scoremer_pair(line):
    m = re.fullmatch(r"(\d+)\s+(\d+)", line or "") or re.fullmatch(r"(\d+)\s*:\s*(\d+)", line or "")
    return (int(m.group(1)), int(m.group(2))) if m else None

def _parse_scoremer_live(raw, url):
    lines = _scoremer_lines(raw)
    home = away = ""
    for line in lines[:100]:
        m = re.search(r"(?:Live (?:data|scores) of|Datos en vivo de|Resultados en directo de|Marcadores en vivo de|Puntuaciones en vivo de) (.+?) vs (.+?)(?: on \d{4}/| el \d{4}/| - Scoremer|$)", line, re.I)
        if m:
            home, away = m.group(1).strip(), m.group(2).strip()
            break
    if not home:
        m = re.search(r"(?:Live (?:data|scores) of|Datos en vivo de|Resultados en directo de|Marcadores en vivo de|Puntuaciones en vivo de) (.+?) vs (.+?)(?: on \d{4}/| el \d{4}/| - Scoremer)", " ".join(lines[:30]), re.I)
        if m:
            home, away = m.group(1).strip(), m.group(2).strip()

    status = ""
    home_goals = away_goals = None
    yellow = corners = reds = None
    for i in range(max(0, len(lines) - 3)):
        if not re.fullmatch(r"\d+", lines[i]):
            continue
        st = lines[i + 1]
        if not re.fullmatch(r"(FT|HT|Full Time|Half Time|Live|Final|Descanso|En vivo|\d+(?:\+\d+)?'?)", st, re.I):
            continue
        pairs = []
        j = i + 2
        while j < len(lines) and len(pairs) < 3:
            pair = _scoremer_pair(lines[j])
            if not pair:
                break
            pairs.append(pair)
            j += 1
        if pairs and j < len(lines) and re.fullmatch(r"\d+", lines[j]):
            home_goals = int(lines[i])
            status = st
            away_goals = int(lines[j])
            if len(pairs) >= 3:
                yellow, corners, reds = pairs[:3]
            elif len(pairs) == 2:
                yellow, corners = pairs
            else:
                corners = pairs[0]
            break

    counts = {
        "Goal": {"home": 0, "away": 0},
        "Corner": {"home": 0, "away": 0},
        "Yellow Card": {"home": 0, "away": 0},
        "Red Card": {"home": 0, "away": 0},
    }
    max_minute_value = -1
    max_minute_label = ""
    for line in lines:
        m = re.search(r"(\d+(?:\+\d+)?)'\s*[-~]\s*(?:\d+(?:st|nd|rd|th|º|°)\s+)?(Corner|Yellow Card|Red Card|Goal|Córner|Corner|Tarjeta amarilla|Tarjeta roja|Gol)\b(.*)$", line, re.I)
        if not m:
            continue
        minute_label = m.group(1)
        kind_raw = m.group(2).lower()
        kind = {"córner": "Corner", "corner": "Corner", "tarjeta amarilla": "Yellow Card",
                "tarjeta roja": "Red Card", "gol": "Goal"}.get(kind_raw, " ".join(w.capitalize() for w in m.group(2).split()))
        rest = m.group(3) or ""
        team_match = re.search(r"\(([^)]+)\)", rest)
        team = (team_match.group(1) if team_match else re.sub(r"^\s*[-~]+\s*", "", rest)).strip(" -~()")
        if not team:
            continue
        minute_value = sum(int(x) for x in minute_label.split("+"))
        if minute_value > max_minute_value:
            max_minute_value = minute_value
            max_minute_label = minute_label
        if home and away:
            side = "home" if _team_match_score(home, team) >= _team_match_score(away, team) else "away"
            counts[kind][side] += 1

    if home_goals is None:
        home_goals = counts["Goal"]["home"]
        away_goals = counts["Goal"]["away"]
    if yellow is None:
        yellow = (counts["Yellow Card"]["home"], counts["Yellow Card"]["away"])
    if corners is None:
        corners = (counts["Corner"]["home"], counts["Corner"]["away"])
    if reds is None:
        reds = (counts["Red Card"]["home"], counts["Red Card"]["away"])

    joined = " ".join(lines)
    def stat_pair(label, aliases=None):
        def num(v):
            f = float(str(v).replace("%", ""))
            return int(f) if f.is_integer() else f
        patterns = [label] + [re.escape(x).replace(r"\ ", r"\s+") for x in (aliases or [])]
        for pattern in patterns:
            for line in lines:
                m = re.fullmatch(r"(\d+(?:\.\d+)?)%?\s+" + pattern + r"\s+(\d+(?:\.\d+)?)%?", line.strip(), re.I)
                if m:
                    return (num(m.group(1)), num(m.group(2)))
        labels = [re.sub(r"\\s+", " ", x).lower() for x in ([label] + list(aliases or []))]
        for idx, line in enumerate(lines[:-2]):
            if line.strip().lower() not in labels:
                continue
            a, b = lines[idx + 1].strip(), lines[idx + 2].strip()
            if re.fullmatch(r"\d+(?:\.\d+)?%?", a) and re.fullmatch(r"\d+(?:\.\d+)?%?", b):
                return (num(a), num(b))
        for pattern in patterns:
            m = re.search(r"(\d+(?:\.\d+)?)%?\s+" + pattern + r"\s+(\d+(?:\.\d+)?)%?", joined, re.I)
            if m:
                return (num(m.group(1)), num(m.group(2)))
        return (None, None)

    dangerous = stat_pair(r"Dangerous\s+Attacks", ["Dangerous Attacks", "Ataques peligrosos"])
    attacks = stat_pair("Attacks", ["Attacks", "Ataques"])
    possession = stat_pair("Possession", ["Possession", "Posesión", "Posesion"])
    on_target = stat_pair(r"On\s+Target", ["On Target", "A puerta", "Tiros a puerta", "Remates a puerta"])
    off_target = stat_pair(r"Off\s+Target", ["Off Target", "Fuera", "Tiros fuera", "Remates fuera"])
    xg = stat_pair(r"Expected\s+Goals", ["Expected Goals", "Goles esperados"])
    if xg[0] is None:
        xg = stat_pair("xG", ["xG"])

    if re.fullmatch(r"\d+(?:\+\d+)?'?", status or ""):
        minute = status.rstrip("'")
    elif status.upper() == "HT" or status.lower() in ("half time", "descanso"):
        minute = "45"
    elif status.upper() == "FT" or status.lower() in ("full time", "final"):
        minute = max_minute_label or "90"
        status = "FT"
    else:
        minute = max_minute_label
        if not status and minute:
            status = minute + "'"

    found = bool(home and away and (status or max_minute_label or home_goals is not None or dangerous[0] is not None or attacks[0] is not None))
    return {
        "found": found, "source": "Scoremer", "url": url,
        "home": home, "away": away, "status": status, "minute": minute,
        "homeGoals": home_goals, "awayGoals": away_goals,
        "homeCorners": corners[0], "awayCorners": corners[1],
        "homeYellow": yellow[0], "awayYellow": yellow[1],
        "homeReds": reds[0], "awayReds": reds[1],
        "homeCards": yellow[0] + reds[0], "awayCards": yellow[1] + reds[1],
        "homeShotsOnTarget": on_target[0], "awayShotsOnTarget": on_target[1],
        "shotsOnTarget": (on_target[0] or 0) + (on_target[1] or 0) if on_target[0] is not None or on_target[1] is not None else None,
        "homeShotsOffTarget": off_target[0], "awayShotsOffTarget": off_target[1],
        "dangerousAttacksHome": dangerous[0], "dangerousAttacksAway": dangerous[1],
        "attacksHome": attacks[0], "attacksAway": attacks[1],
        "possessionHome": possession[0], "possessionAway": possession[1],
        "xgHome": xg[0], "xgAway": xg[1],
    }

@app.get("/api/scoremer-live")
async def scoremer_live(request: Request, url: str = "", force: int = 0):
    require_auth(request)
    match_id = _scoremer_match_id(url)
    if not match_id:
        raise HTTPException(status_code=400, detail="No veo el número del partido en ese enlace. Abre el partido en Scoremer, copia la dirección completa de arriba y pégala aquí.")
    cache_key = "scoremer-live:v42:" + match_id
    if not force:
        hit = cache_get(cache_key, 45)
        if hit:
            return hit
    pasted = str(url or "").strip()
    candidates = []
    if re.match(r"https?://([^/]+\.)?scoremer\.com/", pasted, re.I):
        candidates.append(pasted.split()[0])
    candidates += [
        "https://www.scoremer.com/es/match_live/" + match_id,
        "https://www.scoremer.com/match_live/" + match_id,
        "https://scoremer.com/es/match_live/" + match_id,
        "https://scoremer.com/match_live/" + match_id,
        "https://lv.scoremer.com/es/match_live/" + match_id,
        "https://lv.scoremer.com/match_live/" + match_id,
        "https://r.jina.ai/http://www.scoremer.com/match_live/" + match_id,
        "https://r.jina.ai/http://www.scoremer.com/es/match_live/" + match_id,
    ]
    candidates = list(dict.fromkeys(candidates))
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Referer": "https://lv.scoremer.com/",
    }
    errors = []
    parsed = None
    canonical = candidates[0]
    try:
        async with httpx.AsyncClient(timeout=18, follow_redirects=True, headers=headers) as client:
            for candidate in candidates:
                try:
                    r = await client.get(candidate)
                except Exception as e:
                    errors.append(type(e).__name__)
                    continue
                text = r.text or ""
                if "Your IP" in text and "is blocked" in text:
                    errors.append("IP bloqueada")
                    continue
                if r.status_code >= 400:
                    errors.append("HTTP " + str(r.status_code))
                    continue
                candidate_parsed = _parse_scoremer_live(text, candidate)
                if candidate_parsed.get("found"):
                    parsed = candidate_parsed
                    canonical = candidate
                    break
                errors.append("ficha no leída")
    except Exception as e:
        errors.append(type(e).__name__)
    if not parsed:
        detail = "Scoremer no ha dejado leer ese partido desde el servidor"
        if errors:
            detail += " (" + ", ".join(dict.fromkeys(errors)) + ")"
        detail += ". Usa el cajón de abajo: abre el partido en Scoremer, pulsa Ctrl+A, Ctrl+C y pega el texto en la app."
        raise HTTPException(status_code=502, detail=detail)
    out = {"source": "scoremer", "age_seconds": 0, "data": parsed}
    cache_set(cache_key, out)
    return out

@app.post("/api/scoremer-parse")
async def scoremer_parse(request: Request):
    require_auth(request)
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    text = str((payload or {}).get("text") or "")
    url = str((payload or {}).get("url") or "")
    if len(text.strip()) < 80:
        raise HTTPException(status_code=400, detail="Pega el texto completo de la ficha de Scoremer: en el partido pulsa Ctrl+A y Ctrl+C.")
    parsed = _parse_scoremer_live(text[:300000], url)
    if not parsed.get("found"):
        raise HTTPException(status_code=400, detail="No he podido leer ese texto. Asegúrate de copiar toda la página del partido, no solo el enlace.")
    return {"source": "scoremer-text", "age_seconds": 0, "data": parsed}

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

def _valid_soccer_league_key(league):
    league = str(league or "")
    if league in LEAGUES:
        return True
    return bool(re.fullmatch(r"soccer_[a-z0-9_]{3,70}", league)) and not league.endswith("_winner")

async def _odds_events_window(league, hours=48):
    """Preflight gratuito: /events no consume créditos en The Odds API."""
    try:
        res = await cached_fetch("odds-events:v30:" + league, 12 * 3600, 0, "oddsApi",
            "https://api.the-odds-api.com/v4/sports/" + league + "/events",
            {}, {"apiKey": KEYS["oddsApi"], "dateFormat": "iso"}, cost=0)
        now = datetime.datetime.now(datetime.timezone.utc)
        out = []
        for ev in res.get("data") or []:
            try:
                kickoff = datetime.datetime.fromisoformat(str(ev.get("commence_time") or "").replace("Z", "+00:00"))
            except Exception:
                continue
            if now - datetime.timedelta(minutes=10) <= kickoff <= now + datetime.timedelta(hours=hours):
                out.append(ev)
        return out
    except Exception:
        return None

async def _odds_events_next36(league):
    return await _odds_events_window(league, 48)


@app.get("/api/odds")
async def odds(request: Request, league: str = "soccer_spain_la_liga", force: int = 0, window: int = 0):
    require_auth(request)
    if not _valid_soccer_league_key(league):
        raise HTTPException(status_code=400, detail="Liga no permitida")
    if window and not force and not cache_get("odds:v30:" + league, 7200):
        events = await _odds_events_window(league, 48)
        if events is not None and not events:
            return {"source": "preflight", "age_seconds": 0, "data": []}
    return await cached_fetch("odds:v30:" + league, 7200, force, "oddsApi",
        "https://api.the-odds-api.com/v4/sports/" + league + "/odds",
        {}, {"apiKey": KEYS["oddsApi"], "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}, cost=1)


@app.get("/api/event-markets")
async def event_markets(request: Request, league: str, event: str, force: int = 0, fresh: int = 0, full: int = 0):
    require_auth(request)
    if not _valid_soccer_league_key(league):
        raise HTTPException(status_code=400, detail="Liga no permitida")
    if not event or len(event) > 80 or any(not (c.isalnum() or c in "-_") for c in event):
        raise HTTPException(status_code=400, detail="Partido no permitido")
    # V29 modo gratis: si FootballOdds es demo, el radar de pago no existe; se piden
    # los 5 mercados a The Odds API (5 créditos). Con clave de pago se ahorra y se
    # piden solo BTTS/córners/tarjetas (3), porque goles/hándicap vienen del radar.
    use_full = bool(full) or KEYS.get("footballOdds") == "demo"
    markets = ("totals,spreads,btts,alternate_totals_corners,alternate_totals_cards" if use_full
               else "btts,alternate_totals_corners,alternate_totals_cards")
    cache_key = ("event-markets-closing:v30:" if fresh else "event-markets:v30:") + ("full:" if use_full else "") + league + ":" + event
    return await cached_fetch(cache_key, 300 if fresh else 1800, force, "oddsApi",
        "https://api.the-odds-api.com/v4/sports/" + league + "/events/" + event + "/odds",
        {}, {"apiKey": KEYS["oddsApi"], "regions": "eu", "markets": markets, "oddsFormat": "decimal"},
        cost=5 if use_full else 3)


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
    if KEYS.get("footballOdds") == "demo":
        return {"source": "disabled-demo", "age_seconds": 0, "data": []}
    cache_key = "footballodds:odds:v8"
    res = None if force else cache_get(cache_key, 2700)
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

AUTO_STATS_LEAGUES = {
    "soccer_spain_la_liga": {"footballData": "PD", "csv": "SP1"},
    "soccer_spain_segunda_division": {"csv": "SP2"},
    "soccer_epl": {"footballData": "PL", "csv": "E0"},
    "soccer_efl_champ": {"footballData": "ELC", "csv": "E1"},
    "soccer_england_league1": {"csv": "E2"},
    "soccer_england_league2": {"csv": "E3"},
    "soccer_italy_serie_a": {"footballData": "SA", "csv": "I1"},
    "soccer_italy_serie_b": {"csv": "I2"},
    "soccer_germany_bundesliga": {"footballData": "BL1", "csv": "D1"},
    "soccer_germany_bundesliga2": {"csv": "D2"},
    "soccer_france_ligue_one": {"footballData": "FL1", "csv": "F1"},
    "soccer_france_ligue_two": {"csv": "F2"},
    "soccer_netherlands_eredivisie": {"footballData": "DED", "csv": "N1"},
    "soccer_portugal_primeira_liga": {"footballData": "PPL", "csv": "P1"},
    "soccer_belgium_first_div": {"csv": "B1"},
    "soccer_spl": {"csv": "SC0"},
    "soccer_turkey_super_league": {"csv": "T1"},
    "soccer_greece_super_league": {"csv": "G1"},
    "soccer_uefa_champs_league": {"footballData": "CL"},
    "soccer_brazil_campeonato": {"footballData": "BSA", "extraCsv": "BRA"},
    "soccer_austria_bundesliga": {"extraCsv": "AUT"},
    "soccer_switzerland_superleague": {"extraCsv": "SWZ"},
    "soccer_poland_ekstraklasa": {"extraCsv": "POL"},
    "soccer_denmark_superliga": {"extraCsv": "DNK"},
    "soccer_norway_eliteserien": {"extraCsv": "NOR"},
    "soccer_sweden_allsvenskan": {"extraCsv": "SWE"},
    "soccer_finland_veikkausliiga": {"extraCsv": "FIN"},
    "soccer_league_of_ireland": {"extraCsv": "IRL"},
    "soccer_russia_premier_league": {"extraCsv": "RUS"},
    "soccer_usa_mls": {"extraCsv": "USA"},
    "soccer_mexico_ligamx": {"extraCsv": "MEX"},
    "soccer_argentina_primera_division": {"extraCsv": "ARG"},
    "soccer_japan_j_league": {"extraCsv": "JPN"},
    "soccer_china_superleague": {"extraCsv": "CHN"},
    "extra:rumania": {"extraCsv": "ROU"},
    "extra:chequia": {"extraCsv": "CZE"},
    "extra:croacia": {"extraCsv": "HRV"},
    "extra:serbia": {"extraCsv": "SRB"},
    "soccer_korea_kleague1": {"extraCsv": "KOR"},
    "extra:hungria": {"extraCsv": "HUN"},
    "extra:eslovaquia": {"extraCsv": "SVK"},
    "extra:eslovenia": {"extraCsv": "SVN"},
    "extra:bulgaria": {"extraCsv": "BGR"},
    "extra:ucrania": {"extraCsv": "UKR"},
    "extra:israel": {"extraCsv": "ISR"},
    "extra:chipre": {"extraCsv": "CYP"},
    "extra:islandia": {"extraCsv": "ISL"},
    "extra:estonia": {"extraCsv": "EST"},
}
TEAM_ALIASES = {
    "manchester city": "man city", "manchester united": "man united",
    "wolverhampton wanderers": "wolves", "brighton and hove albion": "brighton",
    "tottenham hotspur": "tottenham", "west ham united": "west ham",
    "newcastle united": "newcastle", "nottingham forest": "nottm forest",
    "athletic club": "athletic bilbao", "athletic bilbao": "ath bilbao",
    "atletico madrid": "ath madrid", "real sociedad": "sociedad",
    "rayo vallecano": "vallecano", "celta vigo": "celta",
    "deportivo alaves": "alaves", "real betis": "betis",
    "inter milan": "inter", "ac milan": "milan", "as roma": "roma",
    "ss lazio": "lazio", "ssc napoli": "napoli",
    "borussia dortmund": "dortmund", "borussia monchengladbach": "mgladbach",
    "eintracht frankfurt": "ein frankfurt", "bayer leverkusen": "leverkusen",
    "paris saint germain": "paris sg", "olympique marseille": "marseille",
    "olympique lyon": "lyon", "sporting cp": "sp lisbon",
    "sporting lisbon": "sp lisbon",
    "internazionale": "inter", "inter milan": "inter",
    "bayern munich": "bayern", "bayern munchen": "bayern",
    "rb leipzig": "leipzig", "rasenballsport leipzig": "leipzig",
    "real betis": "betis", "sevilla fc": "sevilla",
    "olympique de marseille": "marseille", "olympique lyonnais": "lyon",
    "psv eindhoven": "psv", "ajax amsterdam": "ajax",
    "sporting braga": "braga", "fc porto": "porto",
}

def norm_team(name):
    text = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    words = [w for w in text.split() if w not in {"fc", "cf", "sc", "ac", "as", "ss", "us", "rcd", "ca", "cd", "ud", "sd", "club", "de", "the"}]
    text = " ".join(words).strip()
    return TEAM_ALIASES.get(text, text)

def best_team_name(target, names):
    wanted = norm_team(target)
    best, best_score = None, 0
    for name in names:
        cand = norm_team(name)
        if not cand:
            continue
        if cand == wanted:
            return name
        wt, ct = set(wanted.split()), set(cand.split())
        overlap = len(wt & ct) / max(1, min(len(wt), len(ct)))
        score = max(overlap, difflib.SequenceMatcher(None, wanted, cand).ratio())
        if wanted in cand or cand in wanted:
            score = max(score, 0.9)
        if score > best_score:
            best, best_score = name, score
    return best if best_score >= 0.55 else None

def _avg(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None

def _pct(values):
    values = [v for v in values if v is not None]
    return round(sum(1 for v in values if v) / len(values), 3) if values else None

def _weighted_avg(values, decay=0.88):
    total, weights = 0.0, 0.0
    for i, value in enumerate(values or []):
        if value is None:
            continue
        w = decay ** i
        total += float(value) * w
        weights += w
    return round(total / weights, 3) if weights else None

def _csv_num(row, key):
    try:
        return float((row or {}).get(key))
    except Exception:
        return None

def _xg_proxy(shots, shots_on_target):
    if shots is None or shots_on_target is None:
        return None
    return round(0.04 * max(0.0, shots - shots_on_target) + 0.24 * shots_on_target, 3)

def summarize_results(rows):
    # rows: dicts con gf, ga y fecha; ya vienen de más reciente a más antiguo.
    rows = rows[:10]
    if not rows:
        return None
    form = "".join("G" if r["gf"] > r["ga"] else "E" if r["gf"] == r["ga"] else "P" for r in rows[:5])
    return {
        "n": len(rows), "form": form,
        "gf": _avg([r["gf"] for r in rows]), "ga": _avg([r["ga"] for r in rows]),
        "gf_weighted": _weighted_avg([r["gf"] for r in rows]),
        "ga_weighted": _weighted_avg([r["ga"] for r in rows]),
        "goals": _avg([r["gf"] + r["ga"] for r in rows]),
        "over25": _pct([r["gf"] + r["ga"] > 2.5 for r in rows]),
        "btts": _pct([r["gf"] > 0 and r["ga"] > 0 for r in rows]),
        "clean": _pct([r["ga"] == 0 for r in rows]),
        "failed": _pct([r["gf"] == 0 for r in rows]),
    }

def fd_team_rows(matches, team, venue):
    rows = []
    for m in matches or []:
        home = (m.get("homeTeam") or {}).get("name")
        away = (m.get("awayTeam") or {}).get("name")
        score = ((m.get("score") or {}).get("fullTime") or {})
        hg, ag = score.get("home"), score.get("away")
        if hg is None or ag is None:
            continue
        if venue == "home" and home == team:
            rows.append({"date": m.get("utcDate") or "", "gf": hg, "ga": ag})
        elif venue == "away" and away == team:
            rows.append({"date": m.get("utcDate") or "", "gf": ag, "ga": hg})
    return sorted(rows, key=lambda x: x["date"], reverse=True)

def csv_team_stats(rows, team, venue):
    picked = []
    for r in rows or []:
        hg, ag = _csv_num(r, "FTHG"), _csv_num(r, "FTAG")
        if hg is None or ag is None:
            continue
        hy, ay, hr, ar = _csv_num(r, "HY"), _csv_num(r, "AY"), _csv_num(r, "HR"), _csv_num(r, "AR")
        card_values = [hy, ay, hr, ar]
        cards = sum(v for v in card_values if v is not None) if any(v is not None for v in card_values) else None
        home_cards = (hy or 0) + (hr or 0) if hy is not None or hr is not None else None
        away_cards = (ay or 0) + (ar or 0) if ay is not None or ar is not None else None
        if venue == "home" and r.get("HomeTeam") == team:
            picked.append({"date": r.get("Date") or "", "gf": hg, "ga": ag,
                           "corners_for": _csv_num(r, "HC"), "corners_against": _csv_num(r, "AC"),
                           "cards": cards, "cards_for": home_cards, "cards_against": away_cards,
                           "shots_for": _csv_num(r, "HS"), "shots_against": _csv_num(r, "AS"),
                           "sot_for": _csv_num(r, "HST"), "sot_against": _csv_num(r, "AST"),
                           "fouls_for": _csv_num(r, "HF"), "fouls_against": _csv_num(r, "AF")})
        elif venue == "away" and r.get("AwayTeam") == team:
            picked.append({"date": r.get("Date") or "", "gf": ag, "ga": hg,
                           "corners_for": _csv_num(r, "AC"), "corners_against": _csv_num(r, "HC"),
                           "cards": cards, "cards_for": away_cards, "cards_against": home_cards,
                           "shots_for": _csv_num(r, "AS"), "shots_against": _csv_num(r, "HS"),
                           "sot_for": _csv_num(r, "AST"), "sot_against": _csv_num(r, "HST"),
                           "fouls_for": _csv_num(r, "AF"), "fouls_against": _csv_num(r, "HF")})
    picked = picked[-10:][::-1]
    if not picked:
        return None, None
    base = summarize_results(picked)
    xg_for = [_xg_proxy(r["shots_for"], r["sot_for"]) for r in picked]
    xg_against = [_xg_proxy(r["shots_against"], r["sot_against"]) for r in picked]
    extra = {
        "corners_for": _weighted_avg([r["corners_for"] for r in picked]),
        "corners_against": _weighted_avg([r["corners_against"] for r in picked]),
        "corners": _weighted_avg([(r["corners_for"] or 0) + (r["corners_against"] or 0) if r["corners_for"] is not None and r["corners_against"] is not None else None for r in picked]),
        "corners_over95": _pct([(r["corners_for"] or 0) + (r["corners_against"] or 0) > 9.5 if r["corners_for"] is not None and r["corners_against"] is not None else None for r in picked]),
        "cards": _weighted_avg([r["cards"] for r in picked]),
        "cards_for": _weighted_avg([r["cards_for"] for r in picked]),
        "cards_against": _weighted_avg([r["cards_against"] for r in picked]),
        "cards_over45": _pct([r["cards"] > 4.5 if r["cards"] is not None else None for r in picked]),
        "shots": _weighted_avg([r["shots_for"] for r in picked]),
        "shots_for": _weighted_avg([r["shots_for"] for r in picked]),
        "shots_against": _weighted_avg([r["shots_against"] for r in picked]),
        "sot_for": _weighted_avg([r["sot_for"] for r in picked]),
        "sot_against": _weighted_avg([r["sot_against"] for r in picked]),
        "fouls_for": _weighted_avg([r["fouls_for"] for r in picked]),
        "fouls_against": _weighted_avg([r["fouls_against"] for r in picked]),
        "xg_for": _weighted_avg(xg_for),
        "xg_against": _weighted_avg(xg_against),
        "xg_source": "proxy tiros" if any(v is not None for v in xg_for + xg_against) else None,
    }
    return base, extra

def csv_league_averages(rows):
    goals, corners, cards, fouls, xg = [], [], [], [], []
    for r in rows or []:
        hg, ag = _csv_num(r, "FTHG"), _csv_num(r, "FTAG")
        if hg is None or ag is None:
            continue
        goals.append(hg + ag)
        hc, ac = _csv_num(r, "HC"), _csv_num(r, "AC")
        if hc is not None and ac is not None:
            corners.append(hc + ac)
        card_values = [_csv_num(r, k) for k in ("HY", "AY", "HR", "AR")]
        if any(v is not None for v in card_values):
            cards.append(sum(v for v in card_values if v is not None))
        hf, af = _csv_num(r, "HF"), _csv_num(r, "AF")
        if hf is not None and af is not None:
            fouls.append(hf + af)
        xh = _xg_proxy(_csv_num(r, "HS"), _csv_num(r, "HST"))
        xa = _xg_proxy(_csv_num(r, "AS"), _csv_num(r, "AST"))
        if xh is not None and xa is not None:
            xg.append(xh + xa)
    return {"goals": _avg(goals), "corners": _avg(corners), "cards": _avg(cards),
            "fouls": _avg(fouls), "xg": _avg(xg), "matches": len(goals)}

def referee_profile(rows, referee):
    if not referee:
        return None
    wanted = norm_team(referee)
    wanted_parts = [p for p in wanted.split() if len(p) > 2]
    picked = []
    for r in rows or []:
        name = norm_team(r.get("Referee") or "")
        if not name:
            continue
        if name == wanted or (wanted_parts and wanted_parts[-1] in name.split()):
            picked.append(r)
    if len(picked) < 3:
        return None
    cards, fouls, reds = [], [], []
    for r in picked:
        values = [_csv_num(r, k) for k in ("HY", "AY", "HR", "AR")]
        if any(v is not None for v in values):
            cards.append(sum(v for v in values if v is not None))
        hf, af = _csv_num(r, "HF"), _csv_num(r, "AF")
        if hf is not None and af is not None:
            fouls.append(hf + af)
        red_values = [_csv_num(r, "HR"), _csv_num(r, "AR")]
        if any(v is not None for v in red_values):
            reds.append(sum(v for v in red_values if v is not None))
    return {"name": referee, "n": len(picked), "cards": _avg(cards), "fouls": _avg(fouls),
            "reds": _avg(reds), "cards_over45": _pct([c > 4.5 for c in cards])}


_CSV_KEEP = {"Date", "HomeTeam", "AwayTeam", "Referee", "FTHG", "FTAG", "HTHG", "HTAG",
             "HS", "AS", "HST", "AST", "HF", "AF", "HC", "AC", "HY", "AY", "HR", "AR",
             "B365H", "B365D", "B365A", "BFEH", "BFED", "BFEA", "AvgH", "AvgD", "AvgA",
             "B365>2.5", "B365<2.5", "BFE>2.5", "BFE<2.5", "Avg>2.5", "Avg<2.5",
             "PSH", "PSD", "PSA", "P>2.5", "P<2.5"}

async def _get_csv_season(code, start_year, force=False):
    season = str(start_year % 100).zfill(2) + str((start_year + 1) % 100).zfill(2)
    cache_key = "auto-csv:v36:" + season + ":" + code
    hit = cache_get(cache_key, 12 * 3600)
    if hit and not force:
        return hit["data"]
    any_hit = cache_get_any(cache_key)
    url = "https://www.football-data.co.uk/mmz4281/" + season + "/" + code + ".csv"
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "ValueStudio personal app"})
        if r.status_code >= 400:
            return any_hit["data"] if any_hit else []
        rows = list(csv.DictReader(io.StringIO(r.text)))
        rows = [{k: v for k, v in row.items() if k in _CSV_KEEP} for row in rows]
        cache_set(cache_key, rows)
        return rows
    except Exception:
        return any_hit["data"] if any_hit else []

async def get_csv_rows(code, force=False, seasons=1):
    # seasons=1: temporada actual (V35). seasons>1: añade anteriores, de más
    # antigua a más reciente, cada fila con _season_index (0 = actual).
    seasons = max(1, min(6, int(seasons or 1)))
    now = datetime.datetime.now(ZoneInfo("Europe/Madrid"))
    start_year = now.year if now.month >= 7 else now.year - 1
    out = []
    for offset in range(seasons - 1, -1, -1):
        rows = await _get_csv_season(code, start_year - offset, force=force)
        for row in rows or []:
            tagged = dict(row)
            tagged["_season_index"] = offset
            out.append(tagged)
    return out

async def get_extra_csv_rows(code, force=False, seasons=1):
    seasons = max(1, min(6, int(seasons or 1)))
    cache_key = "auto-extra-csv:v36:" + code
    hit = cache_get(cache_key, 12 * 3600)
    raw = hit["data"] if hit and not force else None
    any_hit = cache_get_any(cache_key)
    if raw is None:
        url = "https://www.football-data.co.uk/new/" + code + ".csv"
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
                r = await client.get(url, headers={"User-Agent": "ValueStudio personal app"})
            if r.status_code >= 400:
                raw = any_hit["data"] if any_hit else []
            else:
                raw = list(csv.DictReader(io.StringIO(r.text)))
                keep = {"Season", "Date", "Home", "Away", "HG", "AG", "HTHG", "HTAG"}
                raw = [{k: v for k, v in row.items() if k in keep} for row in raw]
                cache_set(cache_key, raw)
        except Exception:
            raw = any_hit["data"] if any_hit else []
    season_values = sorted({str(x.get("Season") or "") for x in raw or [] if x.get("Season")})
    wanted = season_values[-seasons:] if season_values else []
    index_of = {value: len(wanted) - 1 - i for i, value in enumerate(wanted)}
    rows = []
    for row in raw or []:
        season_value = str(row.get("Season") or "")
        if wanted and season_value not in index_of:
            continue
        if not row.get("Home") or not row.get("Away"):
            continue
        rows.append({"Date": row.get("Date") or "", "HomeTeam": row.get("Home"), "AwayTeam": row.get("Away"),
                     "FTHG": row.get("HG"), "FTAG": row.get("AG"),
                     "HTHG": row.get("HTHG"), "HTAG": row.get("HTAG"),
                     "_season_index": index_of.get(season_value, 0)})
    return rows

UNDERSTAT_LEAGUES = {
    "soccer_spain_la_liga": "La_liga",
    "soccer_epl": "EPL",
    "soccer_germany_bundesliga": "Bundesliga",
    "soccer_italy_serie_a": "Serie_A",
    "soccer_france_ligue_one": "Ligue_1",
}

async def get_understat_teams(league):
    code = UNDERSTAT_LEAGUES.get(league)
    if not code:
        return None
    now = datetime.datetime.now(ZoneInfo("Europe/Madrid"))
    season = now.year if now.month >= 7 else now.year - 1
    cache_key = "understat:v19:" + code + ":" + str(season)
    hit = cache_get(cache_key, 12 * 3600)
    if hit:
        return hit["data"]
    any_hit = cache_get_any(cache_key)
    try:
        headers = {"User-Agent": "Mozilla/5.0 ValueStudio personal app"}
        async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=headers) as client:
            await client.get("https://understat.com/league/" + code + "/" + str(season))
            r = await client.get("https://understat.com/getLeagueData/" + code + "/" + str(season),
                                 headers={"X-Requested-With": "XMLHttpRequest", "Referer": "https://understat.com/league/" + code + "/" + str(season)})
        if r.status_code >= 400:
            return any_hit["data"] if any_hit else None
        data = r.json()
        teams = data.get("teams") or {}
        if not teams:
            return any_hit["data"] if any_hit else None
        cache_set(cache_key, teams)
        return teams
    except Exception:
        return any_hit["data"] if any_hit else None

def understat_team_summary(teams, target, venue):
    if not teams:
        return None
    titles = []
    by_title = {}
    for team in teams.values():
        title = team.get("title") or team.get("name")
        if title:
            titles.append(title)
            by_title[title] = team
    matched = best_team_name(target, titles)
    if not matched:
        return None
    history = (by_title.get(matched) or {}).get("history") or []
    rows = []
    for match in history:
        if venue == "home" and match.get("h_a") != "h":
            continue
        if venue == "away" and match.get("h_a") != "a":
            continue
        try:
            rows.append({"date": match.get("date") or "", "xg": float(match.get("xG")),
                         "xga": float(match.get("xGA")),
                         "npxg": float(match.get("npxG")) if match.get("npxG") is not None else None,
                         "npxga": float(match.get("npxGA")) if match.get("npxGA") is not None else None})
        except Exception:
            continue
    rows = sorted(rows, key=lambda x: x["date"], reverse=True)[:10]
    if len(rows) < 3:
        return None
    return {"xg_for": _weighted_avg([r["xg"] for r in rows]),
            "xg_against": _weighted_avg([r["xga"] for r in rows]),
            "npxg_for": _weighted_avg([r["npxg"] for r in rows]),
            "npxg_against": _weighted_avg([r["npxga"] for r in rows]),
            "xg_n": len(rows), "xg_source": "Understat"}


# --- Suite tipo BetPractice V36: muestras, cuota real, PPP, rachas, backtesting ---
BP_VENUE_MODES = {"casaFuera", "todos", "localCasaVisitanteTodos", "localTodosVisitanteFuera"}
BP_SAMPLES = {"8", "1", "2", "3", "5"}

def _bp_venue(mode, side):
    if mode == "todos":
        return "all"
    if mode == "localCasaVisitanteTodos":
        return "home" if side == "home" else "all"
    if mode == "localTodosVisitanteFuera":
        return "all" if side == "home" else "away"
    return side

def _bp_sample_spec(value, default="1"):
    value = str(value or default)
    return value if value in BP_SAMPLES else default

def _bp_seasons_needed(specs):
    needed = 1
    for spec in specs:
        if spec == "8":
            needed = max(needed, 2)
        else:
            needed = max(needed, int(spec))
    return needed

def _bp_filter_sample(rows_recent, spec):
    rows = list(rows_recent or [])
    if spec == "8":
        return rows[:8]
    seasons = int(spec)
    return [r for r in rows if int(r.get("_season_index") or 0) < seasons]

def csv_team_rows(rows, team, venue):
    picked = []
    for r in rows or []:
        hg, ag = _csv_num(r, "FTHG"), _csv_num(r, "FTAG")
        if hg is None or ag is None:
            continue
        htg, atg = _csv_num(r, "HTHG"), _csv_num(r, "HTAG")
        hy, ay, hr, ar = _csv_num(r, "HY"), _csv_num(r, "AY"), _csv_num(r, "HR"), _csv_num(r, "AR")
        card_values = [hy, ay, hr, ar]
        cards = sum(v for v in card_values if v is not None) if any(v is not None for v in card_values) else None
        home_cards = (hy or 0) + (hr or 0) if hy is not None or hr is not None else None
        away_cards = (ay or 0) + (ar or 0) if ay is not None or ar is not None else None
        base = {"date": r.get("Date") or "", "_season_index": int(r.get("_season_index") or 0), "cards": cards}
        if r.get("HomeTeam") == team and venue in ("home", "all"):
            picked.append({**base, "side": "home", "opponent": r.get("AwayTeam") or "", "gf": hg, "ga": ag,
                           "ht_gf": htg, "ht_ga": atg,
                           "corners_for": _csv_num(r, "HC"), "corners_against": _csv_num(r, "AC"),
                           "cards_for": home_cards, "cards_against": away_cards,
                           "yellow_for": hy, "red_for": hr,
                           "shots_for": _csv_num(r, "HS"), "shots_against": _csv_num(r, "AS"),
                           "sot_for": _csv_num(r, "HST"), "sot_against": _csv_num(r, "AST"),
                           "fouls_for": _csv_num(r, "HF"), "fouls_against": _csv_num(r, "AF")})
        elif r.get("AwayTeam") == team and venue in ("away", "all"):
            picked.append({**base, "side": "away", "opponent": r.get("HomeTeam") or "", "gf": ag, "ga": hg,
                           "ht_gf": atg, "ht_ga": htg,
                           "corners_for": _csv_num(r, "AC"), "corners_against": _csv_num(r, "HC"),
                           "cards_for": away_cards, "cards_against": home_cards,
                           "yellow_for": ay, "red_for": ar,
                           "shots_for": _csv_num(r, "AS"), "shots_against": _csv_num(r, "HS"),
                           "sot_for": _csv_num(r, "AST"), "sot_against": _csv_num(r, "HST"),
                           "fouls_for": _csv_num(r, "AF"), "fouls_against": _csv_num(r, "HF")})
    return picked[::-1]

def fd_team_rows_all(matches, team, venue):
    rows = []
    for m in matches or []:
        home = (m.get("homeTeam") or {}).get("name")
        away = (m.get("awayTeam") or {}).get("name")
        score = (m.get("score") or {})
        ft = score.get("fullTime") or {}
        ht = score.get("halfTime") or {}
        hg, ag = ft.get("home"), ft.get("away")
        if hg is None or ag is None:
            continue
        base = {"date": m.get("utcDate") or "", "_season_index": int(m.get("_season_index") or 0), "cards": None,
                "corners_for": None, "corners_against": None, "cards_for": None, "cards_against": None,
                "yellow_for": None, "red_for": None, "shots_for": None, "shots_against": None,
                "sot_for": None, "sot_against": None, "fouls_for": None, "fouls_against": None}
        if home == team and venue in ("home", "all"):
            rows.append({**base, "side": "home", "opponent": away or "", "gf": hg, "ga": ag,
                         "ht_gf": ht.get("home"), "ht_ga": ht.get("away")})
        elif away == team and venue in ("away", "all"):
            rows.append({**base, "side": "away", "opponent": home or "", "gf": ag, "ga": hg,
                         "ht_gf": ht.get("away"), "ht_ga": ht.get("home")})
    return sorted(rows, key=lambda x: x["date"], reverse=True)

def _bp_freq(rows, cond):
    vals = []
    for r in rows or []:
        try:
            v = cond(r)
        except Exception:
            v = None
        if v is not None:
            vals.append(1 if v else 0)
    if not vals:
        return None
    k, n = sum(vals), len(vals)
    p = (k + 1) / (n + 2)
    return {"p": round(p, 4), "odds": round(1 / p, 3), "n": n, "k": k, "raw": round(k / n, 4)}

def _bp_total(r, key_for, key_against):
    a, b = r.get(key_for), r.get(key_against)
    return a + b if a is not None and b is not None else None

def _bp_team_cuota(rows):
    def ht_total(r):
        return r["ht_gf"] + r["ht_ga"] if r.get("ht_gf") is not None and r.get("ht_ga") is not None else None
    conds = {
        "win": lambda r: r["gf"] > r["ga"], "draw": lambda r: r["gf"] == r["ga"], "lose": lambda r: r["gf"] < r["ga"],
        "bttsYes": lambda r: r["gf"] > 0 and r["ga"] > 0, "bttsNo": lambda r: not (r["gf"] > 0 and r["ga"] > 0),
        "scores": lambda r: r["gf"] > 0, "fails": lambda r: r["gf"] == 0,
        "clean": lambda r: r["ga"] == 0, "concedes": lambda r: r["ga"] > 0,
        "htWin": lambda r: None if r.get("ht_gf") is None else r["ht_gf"] > r["ht_ga"],
        "htDraw": lambda r: None if r.get("ht_gf") is None else r["ht_gf"] == r["ht_ga"],
        "htLose": lambda r: None if r.get("ht_gf") is None else r["ht_gf"] < r["ht_ga"],
    }
    for line in (0.5, 1.5, 2.5, 3.5, 4.5):
        key = str(line).replace(".", "")
        conds["over" + key] = (lambda line: lambda r: r["gf"] + r["ga"] > line)(line)
        conds["under" + key] = (lambda line: lambda r: r["gf"] + r["ga"] < line)(line)
    for line in (0.5, 1.5, 2.5):
        key = str(line).replace(".", "")
        conds["htOver" + key] = (lambda line: lambda r: None if ht_total(r) is None else ht_total(r) > line)(line)
        conds["htUnder" + key] = (lambda line: lambda r: None if ht_total(r) is None else ht_total(r) < line)(line)
    for line in (8.5, 9.5, 10.5):
        key = str(line).replace(".", "")
        conds["cornersOver" + key] = (lambda line: lambda r: None if _bp_total(r, "corners_for", "corners_against") is None else _bp_total(r, "corners_for", "corners_against") > line)(line)
        conds["cornersUnder" + key] = (lambda line: lambda r: None if _bp_total(r, "corners_for", "corners_against") is None else _bp_total(r, "corners_for", "corners_against") < line)(line)
    for line in (3.5, 4.5, 5.5):
        key = str(line).replace(".", "")
        conds["cardsOver" + key] = (lambda line: lambda r: None if r.get("cards") is None else r["cards"] > line)(line)
        conds["cardsUnder" + key] = (lambda line: lambda r: None if r.get("cards") is None else r["cards"] < line)(line)
    return {key: value for key, value in ((k, _bp_freq(rows, c)) for k, c in conds.items()) if value}

def _bp_combine_pair(a, b):
    vals = [x for x in (a, b) if x]
    if not vals:
        return None
    p = sum(x["p"] for x in vals) / len(vals)
    return {"p": round(p, 4), "odds": round(1 / p, 3) if p else None,
            "n": min(x["n"] for x in vals), "k": None, "raw": round(sum(x["raw"] for x in vals) / len(vals), 4)}

def _bp_normalize(items):
    total = sum(x["p"] for x in items.values() if x)
    if not total:
        return items
    for x in items.values():
        if x:
            x["p"] = round(x["p"] / total, 4)
            x["odds"] = round(1 / x["p"], 3) if x["p"] else None
    return items

def _bp_combined_cuota(home_rows, away_rows):
    h, a = _bp_team_cuota(home_rows), _bp_team_cuota(away_rows)
    out = {}
    trio = _bp_normalize({"home": _bp_combine_pair(h.get("win"), a.get("lose")),
                          "draw": _bp_combine_pair(h.get("draw"), a.get("draw")),
                          "away": _bp_combine_pair(a.get("win"), h.get("lose"))})
    out.update({k: v for k, v in trio.items() if v})
    if len(trio) == 3 and all(trio.values()):
        for key, p in (("dc1x", trio["home"]["p"] + trio["draw"]["p"]),
                       ("dcx2", trio["draw"]["p"] + trio["away"]["p"]),
                       ("dc12", trio["home"]["p"] + trio["away"]["p"])):
            out[key] = {"p": round(p, 4), "odds": round(1 / p, 3), "n": min(x["n"] for x in trio.values())}
    ht = _bp_normalize({"htHome": _bp_combine_pair(h.get("htWin"), a.get("htLose")),
                        "htDraw": _bp_combine_pair(h.get("htDraw"), a.get("htDraw")),
                        "htAway": _bp_combine_pair(a.get("htWin"), h.get("htLose"))})
    out.update({k: v for k, v in ht.items() if v})
    pairs = []
    for line in ("05", "15", "25", "35", "45"):
        pairs.append(("over" + line, "under" + line))
    for line in ("05", "15", "25"):
        pairs.append(("htOver" + line, "htUnder" + line))
    for line in ("85", "95", "105"):
        pairs.append(("cornersOver" + line, "cornersUnder" + line))
    for line in ("35", "45", "55"):
        pairs.append(("cardsOver" + line, "cardsUnder" + line))
    pairs.append(("bttsYes", "bttsNo"))
    for yes, no in pairs:
        pair = _bp_normalize({yes: _bp_combine_pair(h.get(yes), a.get(yes)),
                              no: _bp_combine_pair(h.get(no), a.get(no))})
        out.update({k: v for k, v in pair.items() if v})
    singles = {"homeScores": _bp_combine_pair(h.get("scores"), a.get("concedes")),
               "awayScores": _bp_combine_pair(a.get("scores"), h.get("concedes")),
               "homeClean": _bp_combine_pair(h.get("clean"), a.get("fails")),
               "awayClean": _bp_combine_pair(a.get("clean"), h.get("fails"))}
    out.update({k: v for k, v in singles.items() if v})
    return out

def _bp_ppp(rows):
    if not rows:
        return None
    w = sum(1 for r in rows if r["gf"] > r["ga"])
    d = sum(1 for r in rows if r["gf"] == r["ga"])
    l = len(rows) - w - d
    return {"ppp": round((3 * w + d) / len(rows), 3), "n": len(rows), "w": w, "d": d, "l": l}

def _bp_streaks(rows_recent):
    rows = list(rows_recent or [])
    def ht_total(r):
        return r["ht_gf"] + r["ht_ga"] if r.get("ht_gf") is not None and r.get("ht_ga") is not None else None
    conds = {
        "win": lambda r: r["gf"] > r["ga"], "draw": lambda r: r["gf"] == r["ga"], "lose": lambda r: r["gf"] < r["ga"],
        "noWin": lambda r: r["gf"] <= r["ga"], "noLose": lambda r: r["gf"] >= r["ga"], "noDraw": lambda r: r["gf"] != r["ga"],
        "bttsYes": lambda r: r["gf"] > 0 and r["ga"] > 0, "bttsNo": lambda r: not (r["gf"] > 0 and r["ga"] > 0),
        "scores": lambda r: r["gf"] > 0, "fts": lambda r: r["gf"] == 0,
        "ltn": lambda r: r["gf"] == 0 and r["ga"] > 0,
        "csYes": lambda r: r["ga"] == 0, "csNo": lambda r: r["ga"] > 0,
        "wtnYes": lambda r: r["gf"] > r["ga"] and r["ga"] == 0,
        "wtnNo": lambda r: r["gf"] > r["ga"] and r["ga"] > 0,
        "htWin": lambda r: None if r.get("ht_gf") is None else r["ht_gf"] > r["ht_ga"],
        "htDraw": lambda r: None if r.get("ht_gf") is None else r["ht_gf"] == r["ht_ga"],
        "htLose": lambda r: None if r.get("ht_gf") is None else r["ht_gf"] < r["ht_ga"],
        "comeback": lambda r: None if r.get("ht_gf") is None else (r["ht_gf"] < r["ht_ga"] and r["gf"] >= r["ga"]),
    }
    for line in (0.5, 1.5, 2.5, 3.5, 4.5):
        key = str(line).replace(".", "")
        conds["over" + key] = (lambda line: lambda r: r["gf"] + r["ga"] > line)(line)
        conds["under" + key] = (lambda line: lambda r: r["gf"] + r["ga"] < line)(line)
    for line in (0.5, 1.5, 2.5):
        key = str(line).replace(".", "")
        conds["htOver" + key] = (lambda line: lambda r: None if ht_total(r) is None else ht_total(r) > line)(line)
        conds["htUnder" + key] = (lambda line: lambda r: None if ht_total(r) is None else ht_total(r) < line)(line)
    for score in ("0-0", "1-1", "2-2", "1-0", "2-0", "2-1", "0-1", "0-2", "1-2"):
        gf, ga = (int(x) for x in score.split("-"))
        conds["htScore" + score.replace("-", "")] = (lambda gf, ga: lambda r: None if r.get("ht_gf") is None else (r["ht_gf"] == gf and r["ht_ga"] == ga))(gf, ga)
    out = {}
    for key, cond in conds.items():
        count, seen = 0, False
        for r in rows:
            try:
                v = cond(r)
            except Exception:
                v = None
            if v is None:
                continue
            seen = True
            if v:
                count += 1
            else:
                break
        if seen:
            out[key] = count
    return out

def _bp_stats_extra(rows_recent):
    rows = list(rows_recent or [])[:60]
    if not rows:
        return {}
    xg_for = [_xg_proxy(r.get("shots_for"), r.get("sot_for")) for r in rows]
    xg_against = [_xg_proxy(r.get("shots_against"), r.get("sot_against")) for r in rows]
    extra = {
        "corners_for": _weighted_avg([r.get("corners_for") for r in rows]),
        "corners_against": _weighted_avg([r.get("corners_against") for r in rows]),
        "corners": _weighted_avg([_bp_total(r, "corners_for", "corners_against") for r in rows]),
        "corners_over95": _pct([None if _bp_total(r, "corners_for", "corners_against") is None else _bp_total(r, "corners_for", "corners_against") > 9.5 for r in rows]),
        "cards": _weighted_avg([r.get("cards") for r in rows]),
        "cards_for": _weighted_avg([r.get("cards_for") for r in rows]),
        "cards_against": _weighted_avg([r.get("cards_against") for r in rows]),
        "cards_over45": _pct([None if r.get("cards") is None else r["cards"] > 4.5 for r in rows]),
        "yellow_for": _weighted_avg([r.get("yellow_for") for r in rows]),
        "red_for": _weighted_avg([r.get("red_for") for r in rows]),
        "shots": _weighted_avg([r.get("shots_for") for r in rows]),
        "shots_for": _weighted_avg([r.get("shots_for") for r in rows]),
        "shots_against": _weighted_avg([r.get("shots_against") for r in rows]),
        "sot_for": _weighted_avg([r.get("sot_for") for r in rows]),
        "sot_against": _weighted_avg([r.get("sot_against") for r in rows]),
        "fouls_for": _weighted_avg([r.get("fouls_for") for r in rows]),
        "fouls_against": _weighted_avg([r.get("fouls_against") for r in rows]),
        "xg_for": _weighted_avg(xg_for),
        "xg_against": _weighted_avg(xg_against),
        "xg_source": "proxy tiros" if any(v is not None for v in xg_for + xg_against) else None,
        "stats_n": len(rows),
    }
    return {k: v for k, v in extra.items() if v is not None}

def _bp_history(rows_recent, limit=20):
    return [{"date": r.get("date") or "", "opponent": r.get("opponent") or "", "side": r.get("side"),
             "gf": r.get("gf"), "ga": r.get("ga"), "ht_gf": r.get("ht_gf"), "ht_ga": r.get("ht_ga")}
            for r in list(rows_recent or [])[:limit]]

# --- Backtesting ---
BP_BACKTEST_MARKETS = {
    "home": {"label": "1X2 · Ganador local", "odds": {"bet365": "B365H", "betfair": "BFEH", "avg": "AvgH"}, "real": "home", "opp": ["draw", "away"], "hit": lambda r: r["FTHG"] > r["FTAG"]},
    "draw": {"label": "1X2 · Empate", "odds": {"bet365": "B365D", "betfair": "BFED", "avg": "AvgD"}, "real": "draw", "opp": ["home", "away"], "hit": lambda r: r["FTHG"] == r["FTAG"]},
    "away": {"label": "1X2 · Ganador visitante", "odds": {"bet365": "B365A", "betfair": "BFEA", "avg": "AvgA"}, "real": "away", "opp": ["home", "draw"], "hit": lambda r: r["FTHG"] < r["FTAG"]},
    "over15": {"label": "Over 1.5 FT", "odds": {}, "real": "over15", "opp": ["under15"], "hit": lambda r: r["FTHG"] + r["FTAG"] > 1.5},
    "under15": {"label": "Under 1.5 FT", "odds": {}, "real": "under15", "opp": ["over15"], "hit": lambda r: r["FTHG"] + r["FTAG"] < 1.5},
    "over25": {"label": "Over 2.5 FT", "odds": {"bet365": "B365>2.5", "betfair": "BFE>2.5", "avg": "Avg>2.5"}, "real": "over25", "opp": ["under25"], "hit": lambda r: r["FTHG"] + r["FTAG"] > 2.5},
    "under25": {"label": "Under 2.5 FT", "odds": {"bet365": "B365<2.5", "betfair": "BFE<2.5", "avg": "Avg<2.5"}, "real": "under25", "opp": ["over25"], "hit": lambda r: r["FTHG"] + r["FTAG"] < 2.5},
    "over35": {"label": "Over 3.5 FT", "odds": {}, "real": "over35", "opp": ["under35"], "hit": lambda r: r["FTHG"] + r["FTAG"] > 3.5},
    "under35": {"label": "Under 3.5 FT", "odds": {}, "real": "under35", "opp": ["over35"], "hit": lambda r: r["FTHG"] + r["FTAG"] < 3.5},
    "bttsYes": {"label": "Ambos marcan Sí", "odds": {}, "real": "bttsYes", "opp": ["bttsNo"], "hit": lambda r: r["FTHG"] > 0 and r["FTAG"] > 0},
    "bttsNo": {"label": "Ambos marcan No", "odds": {}, "real": "bttsNo", "opp": ["bttsYes"], "hit": lambda r: not (r["FTHG"] > 0 and r["FTAG"] > 0)},
    "htHome": {"label": "1X2 HT · Local", "odds": {}, "real": "htHome", "opp": ["htDraw", "htAway"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] > r["HTAG"]},
    "htDraw": {"label": "1X2 HT · Empate", "odds": {}, "real": "htDraw", "opp": ["htHome", "htAway"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] == r["HTAG"]},
    "htAway": {"label": "1X2 HT · Visitante", "odds": {}, "real": "htAway", "opp": ["htHome", "htDraw"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] < r["HTAG"]},
    "htOver05": {"label": "Over 0.5 HT", "odds": {}, "real": "htOver05", "opp": ["htUnder05"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] + r["HTAG"] > 0.5},
    "htUnder05": {"label": "Under 0.5 HT", "odds": {}, "real": "htUnder05", "opp": ["htOver05"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] + r["HTAG"] < 0.5},
    "htOver15": {"label": "Over 1.5 HT", "odds": {}, "real": "htOver15", "opp": ["htUnder15"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] + r["HTAG"] > 1.5},
    "htUnder15": {"label": "Under 1.5 HT", "odds": {}, "real": "htUnder15", "opp": ["htOver15"], "hit": lambda r: None if r.get("HTHG") is None else r["HTHG"] + r["HTAG"] < 1.5},
}

def _bp_parse_date(value):
    text = str(value or "").strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(text[:10], fmt).date()
        except Exception:
            pass
    return None

def _bp_num_or_none(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except Exception:
        return None


def _bp_excluded_map(raw):
    out = {}
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        league = str(item.get("league") or "")
        team = norm_team(item.get("team") or "")
        venue = str(item.get("venue") or "both")
        if not league or not team or venue not in ("home", "away", "both"):
            continue
        venues = out.setdefault((league, team), set())
        if venue == "both":
            venues.update(("home", "away"))
        else:
            venues.add(venue)
    return out

def _bp_is_excluded(excluded, league, home, away):
    return ("home" in excluded.get((league, norm_team(home)), set())
            or "away" in excluded.get((league, norm_team(away)), set()))

def _bp_empty_team_stat():
    return {"bets": 0, "pricedBets": 0, "hits": 0, "profit": 0.0, "priceSum": 0.0}

def _bp_add_team_stat(stats, league, team, venue, hit, price, unit):
    row = stats.setdefault((league, team), {"home": _bp_empty_team_stat(), "away": _bp_empty_team_stat()})
    item = row[venue]
    item["bets"] += 1
    item["hits"] += 1 if hit else 0
    if price:
        item["pricedBets"] += 1
        item["priceSum"] += price
        item["profit"] += (price - 1) * unit if hit else -unit

def _bp_final_team_stat(item, unit):
    bets = item["bets"]
    priced = item["pricedBets"]
    return {"bets": bets, "pricedBets": priced, "hits": item["hits"],
            "hitRate": round(item["hits"] / bets, 4) if bets else None,
            "avgPrice": round(item["priceSum"] / priced, 3) if priced else None,
            "profit": round(item["profit"], 2) if priced else None,
            "yield": round(item["profit"] / (priced * unit), 4) if priced else None}

def _bp_current_price(ev, market_key, book):
    spec = {
        "home": ("h2h", ev.get("home_team"), None), "draw": ("h2h", "Draw", None),
        "away": ("h2h", ev.get("away_team"), None),
        "over15": ("totals", "Over", 1.5), "under15": ("totals", "Under", 1.5),
        "over25": ("totals", "Over", 2.5), "under25": ("totals", "Under", 2.5),
        "over35": ("totals", "Over", 3.5), "under35": ("totals", "Under", 3.5),
        "bttsYes": ("btts", "Yes", None), "bttsNo": ("btts", "No", None),
    }.get(market_key)
    if not spec:
        return None, None
    market_name, outcome_name, point = spec
    prices = []
    chosen = None
    for bookmaker in ev.get("bookmakers") or []:
        market = next((m for m in (bookmaker.get("markets") or []) if m.get("key") == market_name), None)
        if not market:
            continue
        outcome = next((o for o in (market.get("outcomes") or [])
                        if o.get("name") == outcome_name
                        and (point is None or _bp_num_or_none(o.get("point")) == point)), None)
        price = _bp_num_or_none((outcome or {}).get("price"))
        if not price or price <= 1:
            continue
        prices.append(price)
        key = str(bookmaker.get("key") or "").lower()
        if (book == "bet365" and key == "bet365") or (book == "betfair" and key in ("betfair_ex_eu", "betfair")):
            chosen = price
    avg_price = sum(prices) / len(prices) if prices else None
    if book == "avg":
        chosen = avg_price
    return chosen, avg_price

def _bp_current_markets_needed(keys):
    needed = set()
    for key in keys:
        if key in ("home", "draw", "away"):
            needed.add("h2h")
        elif key in ("over15", "under15", "over25", "under25", "over35", "under35"):
            needed.add("totals")
        elif key in ("bttsYes", "bttsNo"):
            needed.add("btts")
    return sorted(needed)

@app.post("/api/backtest")
async def backtest(request: Request):
    require_auth(request)
    body = await request.json()
    leagues = [x for x in (body.get("leagues") or []) if x in AUTO_STATS_LEAGUES and AUTO_STATS_LEAGUES[x].get("csv")][:12]
    if not leagues:
        leagues = ["soccer_spain_la_liga", "soccer_epl", "soccer_italy_serie_a", "soccer_germany_bundesliga", "soccer_france_ligue_one"]
    seasons = int(body.get("seasons") or 3)
    seasons = seasons if seasons in (1, 2, 3, 5) else 3
    market_key = body.get("market") if body.get("market") in BP_BACKTEST_MARKETS else "over25"
    market = BP_BACKTEST_MARKETS[market_key]
    second_key = body.get("secondMarket") if body.get("secondMarket") in BP_BACKTEST_MARKETS else None
    book = body.get("book") if body.get("book") in ("bet365", "betfair", "avg") else "bet365"
    unit = max(0.1, min(1000.0, _bp_num_or_none(body.get("unit")) or 1.0))
    sample = _bp_sample_spec(body.get("sample"), "2")
    venue_mode = body.get("venue") if body.get("venue") in BP_VENUE_MODES else "casaFuera"
    f = body.get("filters") or {}
    def fnum(key):
        return _bp_num_or_none(f.get(key))
    days = set(int(x) for x in (f.get("days") or []) if str(x).isdigit())
    months = set(int(x) for x in (f.get("months") or []) if str(x).isdigit())
    include_team = norm_team(f.get("includeTeam") or "")
    exclude_team = norm_team(f.get("excludeTeam") or "")
    excluded = _bp_excluded_map(body.get("excludedTeams"))
    picks, bankroll, running = [], [], 0.0
    checked = 0
    team_stats = {}
    team_universe = {}
    league_context = {}
    for league in leagues:
        code = AUTO_STATS_LEAGUES[league]["csv"]
        rows = await get_csv_rows(code, seasons=max(seasons, _bp_seasons_needed([sample])))
        team_rows = {}
        season_counts = {}
        for raw in rows:
            hg, ag = _csv_num(raw, "FTHG"), _csv_num(raw, "FTAG")
            home, away = raw.get("HomeTeam"), raw.get("AwayTeam")
            if hg is None or ag is None or not home or not away:
                continue
            season_index = int(raw.get("_season_index") or 0)
            evaluate = season_index < seasons
            date = _bp_parse_date(raw.get("Date"))
            match = {"FTHG": hg, "FTAG": ag, "HTHG": _csv_num(raw, "HTHG"), "HTAG": _csv_num(raw, "HTAG")}
            def prior(team, side):
                venue = _bp_venue(venue_mode, side)
                candidates = [r for r in team_rows.get(team, []) if venue == "all" or r["side"] == venue]
                if sample == "8":
                    return candidates[-8:][::-1]
                span = int(sample)
                return [r for r in candidates if season_index <= int(r.get("_season_index") or 0) <= season_index + span - 1][::-1]
            home_prior, away_prior = prior(home, "home"), prior(away, "away")
            checked += 1 if evaluate else 0
            if evaluate:
                team_universe[(league, home)] = True
                team_universe[(league, away)] = True
            real = _bp_combined_cuota(home_prior, away_prior) if len(home_prior) >= 3 and len(away_prior) >= 3 else {}
            real_item = real.get(market["real"]) or {}
            real_odds, real_p = real_item.get("odds"), real_item.get("p")
            odds_col = (market.get("odds") or {}).get(book)
            price = _csv_num(raw, odds_col) if odds_col else None
            avg_col = (market.get("odds") or {}).get("avg")
            avg_price = _csv_num(raw, avg_col) if avg_col else None
            value = (price / real_odds - 1) if price and real_odds else None
            jornada_key = (season_index, home)
            season_counts[jornada_key] = season_counts.get(jornada_key, 0) + 1
            jornada = season_counts[jornada_key]
            ok = evaluate
            def between(value, lo_key, hi_key):
                lo, hi = fnum(lo_key), fnum(hi_key)
                if lo is None and hi is None:
                    return True
                if value is None:
                    return False
                return (lo is None or value >= lo) and (hi is None or value <= hi)
            ok = ok and between(price, "bookMin", "bookMax")
            ok = ok and between(real_odds, "realMin", "realMax")
            ok = ok and between(value * 100 if value is not None else None, "valueMin", "valueMax")
            ok = ok and between(jornada, "roundMin", "roundMax")
            if days and (not date or date.weekday() not in days):
                ok = False
            if months and (not date or date.month not in months):
                ok = False
            if include_team and include_team not in norm_team(home + " " + away):
                ok = False
            if f.get("optimal"):
                opp_prices = []
                for opp_key in market["opp"]:
                    opp_col = (BP_BACKTEST_MARKETS[opp_key].get("odds") or {}).get(book)
                    opp_price = _csv_num(raw, opp_col) if opp_col else None
                    if opp_price:
                        opp_prices.append(opp_price)
                if not price or (opp_prices and price > min(opp_prices)):
                    ok = False
            if f.get("contrary"):
                opp_real = [real[k]["p"] for k in market["opp"] if real.get(k)]
                opp_book = []
                for opp_key in market["opp"]:
                    opp_col = (BP_BACKTEST_MARKETS[opp_key].get("odds") or {}).get(book)
                    opp_price = _csv_num(raw, opp_col) if opp_col else None
                    if opp_price:
                        opp_book.append(1 / opp_price)
                if real_p is None or not price or not opp_real or not opp_book:
                    ok = False
                elif not ((real_p > max(opp_real)) != ((1 / price) > max(opp_book))):
                    ok = False
            diff_lo, diff_hi = fnum("bookDiffMin"), fnum("bookDiffMax")
            if diff_lo is not None or diff_hi is not None:
                if not price or not avg_price:
                    ok = False
                else:
                    diff = abs(price / avg_price - 1) * 100
                    if (diff_lo is not None and diff < diff_lo) or (diff_hi is not None and diff > diff_hi):
                        ok = False
            margin = fnum("margin")
            if margin is not None:
                opp_real = [real[k]["p"] for k in market["opp"] if real.get(k)]
                if real_p is None or not opp_real or (real_p - max(opp_real)) * 100 < margin:
                    ok = False
            if second_key:
                second = BP_BACKTEST_MARKETS[second_key]
                second_real = (real.get(second["real"]) or {}).get("odds")
                second_col = (second.get("odds") or {}).get(book)
                second_price = _csv_num(raw, second_col) if second_col else None
                ok = ok and between(second_real, "secondRealMin", "secondRealMax")
                ok = ok and between(second_price, "secondBookMin", "secondBookMax")
            stat_min = fnum("statGoalsMin")
            if stat_min is not None:
                goals = [_avg([r["gf"] + r["ga"] for r in home_prior]), _avg([r["gf"] + r["ga"] for r in away_prior])]
                combined_goals = _avg([x for x in goals if x is not None])
                if combined_goals is None or combined_goals < stat_min:
                    ok = False
            sample_min = fnum("sampleMin")
            if sample_min is not None and min(len(home_prior), len(away_prior)) < sample_min:
                ok = False
            hit = market["hit"](match)
            if ok and hit is not None:
                # Rentabilidad por equipo antes de aplicar exclusiones manuales:
                # así puedes ver si conviene quitarlo y volver a ponerlo.
                _bp_add_team_stat(team_stats, league, home, "home", bool(hit), price, unit)
                _bp_add_team_stat(team_stats, league, away, "away", bool(hit), price, unit)
                manually_excluded = _bp_is_excluded(excluded, league, home, away)
                legacy_excluded = bool(exclude_team and exclude_team in norm_team(home + " " + away))
                if not manually_excluded and not legacy_excluded:
                    profit = (price - 1) * unit if hit and price else (-unit if price else 0.0)
                    running += profit
                    bankroll.append(round(running, 2))
                    picks.append({"date": raw.get("Date") or "", "league": LEAGUES.get(league, league),
                                  "leagueKey": league, "home": home, "away": away,
                                  "match": home + " - " + away, "score": "%d-%d" % (hg, ag),
                                  "ht": ("%d-%d" % (match["HTHG"], match["HTAG"])) if match["HTHG"] is not None else "",
                                  "price": price, "realOdds": real_odds, "value": round(value, 4) if value is not None else None,
                                  "hit": bool(hit), "profit": round(profit, 2), "jornada": jornada})
            # Añadir el partido al histórico solo después de evaluarlo: sin mirar el futuro.
            for team, side, gf, ga, htg, atg, opp in (
                    (home, "home", hg, ag, match["HTHG"], match["HTAG"], away),
                    (away, "away", ag, hg, match["HTAG"], match["HTHG"], home)):
                team_rows.setdefault(team, []).append(
                    {"date": raw.get("Date") or "", "_season_index": season_index, "side": side,
                     "opponent": opp, "gf": gf, "ga": ga, "ht_gf": htg, "ht_ga": atg, "cards": None,
                     "corners_for": None, "corners_against": None})
        league_context[league] = {"teamRows": team_rows, "seasonCounts": season_counts}
    picks.sort(key=lambda p: (_bp_parse_date(p.get("date")) or datetime.date.min, p.get("league") or "", p.get("match") or ""))
    running, bankroll = 0.0, []
    for p in picks:
        if p["price"]:
            running += p["profit"]
            bankroll.append(round(running, 2))
    priced = [p for p in picks if p["price"]]
    hits = sum(1 for p in picks if p["hit"])
    profit = sum(p["profit"] for p in priced)
    staked = len(priced) * unit
    max_losing, current_losing = 0, 0
    for p in picks:
        current_losing = current_losing + 1 if not p["hit"] else 0
        max_losing = max(max_losing, current_losing)
    # Próximos 5 días con los mismos parámetros del sistema.
    upcoming, upcoming_checked, upcoming_notes = [], 0, []
    needed_keys = [market_key] + list(market.get("opp") or []) + ([second_key] if second_key else [])
    needed_markets = _bp_current_markets_needed(needed_keys)
    for league in leagues:
        events = await _odds_events_window(league, 120)
        if events is None:
            upcoming_notes.append(LEAGUES.get(league, league) + ": sin partidos próximos de la fuente de cuotas")
            continue
        odds_by_id = {}
        if events and needed_markets:
            try:
                odds_res = await cached_fetch(
                    "backtest-odds:v43:" + league + ":" + ",".join(needed_markets), 7200, 0, "oddsApi",
                    "https://api.the-odds-api.com/v4/sports/" + league + "/odds", {},
                    {"apiKey": KEYS["oddsApi"], "regions": "eu", "markets": ",".join(needed_markets),
                     "oddsFormat": "decimal"}, cost=len(needed_markets))
                odds_by_id = {str(ev.get("id")): ev for ev in (odds_res.get("data") or []) if isinstance(ev, dict)}
            except Exception as e:
                upcoming_notes.append(LEAGUES.get(league, league) + ": cuota actual no disponible (" + str(getattr(e, "detail", type(e).__name__))[:90] + ")")
        context = league_context.get(league) or {}
        team_rows = context.get("teamRows") or {}
        season_counts = context.get("seasonCounts") or {}
        names = list(team_rows.keys())
        def upcoming_prior(team, side):
            venue = _bp_venue(venue_mode, side)
            candidates = [r for r in team_rows.get(team, []) if venue == "all" or r["side"] == venue]
            if sample == "8":
                return candidates[-8:][::-1]
            span = int(sample)
            return [r for r in candidates if int(r.get("_season_index") or 0) < span][::-1]
        for ev in events:
            kickoff = _parse_dt(ev.get("commence_time"))
            home_event, away_event = ev.get("home_team") or "", ev.get("away_team") or ""
            if not kickoff or not home_event or not away_event:
                continue
            upcoming_checked += 1
            home = best_team_name(home_event, names) or home_event
            away = best_team_name(away_event, names) or away_event
            home_prior, away_prior = upcoming_prior(home, "home"), upcoming_prior(away, "away")
            real = _bp_combined_cuota(home_prior, away_prior) if len(home_prior) >= 3 and len(away_prior) >= 3 else {}
            real_item = real.get(market["real"]) or {}
            real_odds, real_p = real_item.get("odds"), real_item.get("p")
            odds_ev = odds_by_id.get(str(ev.get("id"))) or ev
            price, avg_price = _bp_current_price(odds_ev, market_key, book)
            value = (price / real_odds - 1) if price and real_odds else None
            jornada = int(season_counts.get((0, home)) or 0) + 1
            local_kickoff = kickoff.astimezone(ZoneInfo("Europe/Madrid"))
            ok = True
            def between_up(value, lo_key, hi_key):
                lo, hi = fnum(lo_key), fnum(hi_key)
                if lo is None and hi is None:
                    return True
                if value is None:
                    return False
                return (lo is None or value >= lo) and (hi is None or value <= hi)
            ok = ok and between_up(price, "bookMin", "bookMax")
            ok = ok and between_up(real_odds, "realMin", "realMax")
            ok = ok and between_up(value * 100 if value is not None else None, "valueMin", "valueMax")
            ok = ok and between_up(jornada, "roundMin", "roundMax")
            if days and local_kickoff.weekday() not in days:
                ok = False
            if months and local_kickoff.month not in months:
                ok = False
            if include_team and include_team not in norm_team(home_event + " " + away_event):
                ok = False
            if exclude_team and exclude_team in norm_team(home_event + " " + away_event):
                ok = False
            if _bp_is_excluded(excluded, league, home, away):
                ok = False
            if f.get("optimal"):
                opp_prices = []
                for opp_key in market["opp"]:
                    opp_price, _ = _bp_current_price(odds_ev, opp_key, book)
                    if opp_price:
                        opp_prices.append(opp_price)
                if not price or (opp_prices and price > min(opp_prices)):
                    ok = False
            if f.get("contrary"):
                opp_real = [real[k]["p"] for k in market["opp"] if real.get(k)]
                opp_book = []
                for opp_key in market["opp"]:
                    opp_price, _ = _bp_current_price(odds_ev, opp_key, book)
                    if opp_price:
                        opp_book.append(1 / opp_price)
                if real_p is None or not price or not opp_real or not opp_book:
                    ok = False
                elif not ((real_p > max(opp_real)) != ((1 / price) > max(opp_book))):
                    ok = False
            diff_lo, diff_hi = fnum("bookDiffMin"), fnum("bookDiffMax")
            if diff_lo is not None or diff_hi is not None:
                if not price or not avg_price:
                    ok = False
                else:
                    diff = abs(price / avg_price - 1) * 100
                    if (diff_lo is not None and diff < diff_lo) or (diff_hi is not None and diff > diff_hi):
                        ok = False
            margin = fnum("margin")
            if margin is not None:
                opp_real = [real[k]["p"] for k in market["opp"] if real.get(k)]
                if real_p is None or not opp_real or (real_p - max(opp_real)) * 100 < margin:
                    ok = False
            if second_key:
                second = BP_BACKTEST_MARKETS[second_key]
                second_real = (real.get(second["real"]) or {}).get("odds")
                second_price, _ = _bp_current_price(odds_ev, second_key, book)
                ok = ok and between_up(second_real, "secondRealMin", "secondRealMax")
                ok = ok and between_up(second_price, "secondBookMin", "secondBookMax")
            stat_min = fnum("statGoalsMin")
            if stat_min is not None:
                goals = [_avg([r["gf"] + r["ga"] for r in home_prior]), _avg([r["gf"] + r["ga"] for r in away_prior])]
                combined_goals = _avg([x for x in goals if x is not None])
                if combined_goals is None or combined_goals < stat_min:
                    ok = False
            sample_min = fnum("sampleMin")
            if sample_min is not None and min(len(home_prior), len(away_prior)) < sample_min:
                ok = False
            if ok:
                upcoming.append({
                    "kickoff": kickoff.isoformat(), "date": local_kickoff.strftime("%d/%m %H:%M"),
                    "league": LEAGUES.get(league, league), "leagueKey": league,
                    "home": home_event, "away": away_event, "match": home_event + " - " + away_event,
                    "market": market["label"], "price": round(price, 3) if price else None,
                    "realOdds": real_odds, "value": round(value, 4) if value is not None else None,
                    "jornada": jornada, "sampleHome": len(home_prior), "sampleAway": len(away_prior)})
    upcoming.sort(key=lambda x: x.get("kickoff") or "")

    team_profitability = []
    for league, team in sorted(team_universe, key=lambda x: (LEAGUES.get(x[0], x[0]), x[1])):
        raw = team_stats.get((league, team)) or {"home": _bp_empty_team_stat(), "away": _bp_empty_team_stat()}
        both_raw = _bp_empty_team_stat()
        for venue in ("home", "away"):
            for key in both_raw:
                both_raw[key] += raw[venue][key]
        team_profitability.append({
            "league": LEAGUES.get(league, league), "leagueKey": league, "team": team,
            "home": _bp_final_team_stat(raw["home"], unit),
            "away": _bp_final_team_stat(raw["away"], unit),
            "both": _bp_final_team_stat(both_raw, unit),
            "excludedVenues": sorted(excluded.get((league, norm_team(team)), set())),
        })

    return {"source": "api", "data": {
        "market": market["label"], "book": book, "checked": checked, "bets": len(picks),
        "pricedBets": len(priced), "hits": hits,
        "hitRate": round(hits / len(picks), 4) if picks else None,
        "avgPrice": _avg([p["price"] for p in priced]),
        "avgRealOdds": _avg([p["realOdds"] for p in picks if p["realOdds"]]),
        "profit": round(profit, 2), "yield": round(profit / staked, 4) if staked else None,
        "maxLosingStreak": max_losing, "bankroll": bankroll[-300:],
        "picks": picks[-200:][::-1],
        "upcoming": upcoming, "upcomingChecked": upcoming_checked,
        "upcomingNote": " · ".join(upcoming_notes) if upcoming_notes else None,
        "teamProfitability": team_profitability,
        "note": None if priced else "Este mercado no tiene cuota histórica en la fuente gratuita: se muestra acierto y cuota real, sin yield inventado."}}

@app.get("/api/auto-stats")
async def auto_stats(request: Request, league: str, home: str, away: str,
                     cr_sample: str = "1", cr_venue: str = "casaFuera", ppp_venue: str = "casaFuera",
                     st_sample: str = "1", st_venue: str = "casaFuera",
                     rk_sample: str = "1", rk_venue: str = "casaFuera", custom_sample: str = ""):
    require_auth(request)
    cfg = AUTO_STATS_LEAGUES.get(league) or {}
    home_stats = away_stats = None
    home_extra = away_extra = None
    league_avg = None
    sources = []
    cr_sample = _bp_sample_spec(cr_sample, "1")
    st_sample = _bp_sample_spec(st_sample, "1")
    rk_sample = _bp_sample_spec(rk_sample, "1")
    custom_sample = _bp_sample_spec(custom_sample, "") if custom_sample else ""
    cr_venue = cr_venue if cr_venue in BP_VENUE_MODES else "casaFuera"
    ppp_venue = ppp_venue if ppp_venue in BP_VENUE_MODES else "casaFuera"
    st_venue = st_venue if st_venue in BP_VENUE_MODES else "casaFuera"
    rk_venue = rk_venue if rk_venue in BP_VENUE_MODES else "casaFuera"
    bp_seasons = _bp_seasons_needed([cr_sample, st_sample, rk_sample, custom_sample or "1"])
    bp_csv_rows = []
    bp_fd_matches = []
    bp_home_name = bp_away_name = None

    if cfg.get("footballData") and KEYS.get("footballData"):
        try:
            now_fd = datetime.datetime.now(ZoneInfo("Europe/Madrid"))
            fd_start_year = now_fd.year if now_fd.month >= 7 else now_fd.year - 1
            matches = []
            for offset in range(bp_seasons - 1, -1, -1):
                params = {"status": "FINISHED"}
                cache_key = "auto-fd:" + cfg["footballData"]
                if offset:
                    params["season"] = fd_start_year - offset
                    cache_key += ":" + str(fd_start_year - offset)
                res = await cached_fetch(cache_key, 12 * 3600, 0, "footballData",
                    "https://api.football-data.org/v4/competitions/" + cfg["footballData"] + "/matches",
                    {"X-Auth-Token": KEYS["footballData"]}, params)
                for m in (res.get("data") or {}).get("matches") or []:
                    tagged = dict(m)
                    tagged["_season_index"] = offset
                    matches.append(tagged)
            bp_fd_matches = matches
            names = []
            for m in matches:
                for side in ("homeTeam", "awayTeam"):
                    name = (m.get(side) or {}).get("name")
                    if name and name not in names:
                        names.append(name)
            home_name = best_team_name(home, names)
            away_name = best_team_name(away, names)
            bp_home_name, bp_away_name = home_name, away_name
            if home_name:
                home_stats = summarize_results(fd_team_rows(matches, home_name, "home"))
            if away_name:
                away_stats = summarize_results(fd_team_rows(matches, away_name, "away"))
            if home_stats or away_stats:
                sources.append("resultados automáticos")
        except Exception:
            pass

    if cfg.get("csv") or cfg.get("extraCsv"):
        rows = await get_csv_rows(cfg["csv"], seasons=bp_seasons) if cfg.get("csv") else await get_extra_csv_rows(cfg["extraCsv"], seasons=bp_seasons)
        if rows:
            bp_csv_rows = rows
            names = []
            for r in rows:
                for key in ("HomeTeam", "AwayTeam"):
                    if r.get(key) and r[key] not in names:
                        names.append(r[key])
            home_name = best_team_name(home, names)
            away_name = best_team_name(away, names)
            if home_name:
                bp_home_name = home_name
            if away_name:
                bp_away_name = away_name
            csv_home, home_extra = csv_team_stats(rows, home_name, "home") if home_name else (None, None)
            csv_away, away_extra = csv_team_stats(rows, away_name, "away") if away_name else (None, None)
            home_stats = home_stats or csv_home
            away_stats = away_stats or csv_away
            if cfg.get("csv"):
                league_avg = csv_league_averages([r for r in rows if int(r.get("_season_index") or 0) == 0])
            if home_extra or away_extra:
                sources.append("córners y tarjetas automáticos" if cfg.get("csv") else "forma automática")

    # --- Suite V36: cuota real, PPP, estadísticas y rachas según perfil ---
    bp_cuota = bp_cuota_year = bp_cuota_custom = bp_cuota_h2h = {}
    def _bp_rows(side, venue_mode):
        team = bp_home_name if side == "home" else bp_away_name
        if not team:
            return []
        venue = _bp_venue(venue_mode, side)
        if bp_csv_rows:
            return csv_team_rows(bp_csv_rows, team, venue)
        if bp_fd_matches:
            return fd_team_rows_all(bp_fd_matches, team, venue)
        return []
    try:
        home_cuota_rows = _bp_filter_sample(_bp_rows("home", cr_venue), cr_sample)
        away_cuota_rows = _bp_filter_sample(_bp_rows("away", cr_venue), cr_sample)
        if home_cuota_rows or away_cuota_rows:
            bp_cuota = _bp_combined_cuota(home_cuota_rows, away_cuota_rows)
            bp_cuota_year = _bp_combined_cuota(
                _bp_filter_sample(_bp_rows("home", "casaFuera"), "1"),
                _bp_filter_sample(_bp_rows("away", "casaFuera"), "1"))
            if custom_sample:
                bp_cuota_custom = _bp_combined_cuota(
                    _bp_filter_sample(_bp_rows("home", cr_venue), custom_sample),
                    _bp_filter_sample(_bp_rows("away", cr_venue), custom_sample))
            h2h_spec = custom_sample or cr_sample
            meetings = []
            if bp_home_name and bp_away_name and bp_csv_rows:
                for r in bp_csv_rows:
                    if r.get("HomeTeam") == bp_home_name and r.get("AwayTeam") == bp_away_name:
                        hg, ag = _csv_num(r, "FTHG"), _csv_num(r, "FTAG")
                        if hg is None or ag is None:
                            continue
                        hy, ay, hr, ar = _csv_num(r, "HY"), _csv_num(r, "AY"), _csv_num(r, "HR"), _csv_num(r, "AR")
                        card_values = [hy, ay, hr, ar]
                        meetings.append({"date": r.get("Date") or "", "_season_index": int(r.get("_season_index") or 0),
                                         "side": "home", "opponent": bp_away_name, "gf": hg, "ga": ag,
                                         "ht_gf": _csv_num(r, "HTHG"), "ht_ga": _csv_num(r, "HTAG"),
                                         "corners_for": _csv_num(r, "HC"), "corners_against": _csv_num(r, "AC"),
                                         "cards": sum(v for v in card_values if v is not None) if any(v is not None for v in card_values) else None})
                meetings = meetings[::-1]
            elif bp_home_name and bp_away_name and bp_fd_matches:
                meetings = [r for r in fd_team_rows_all(bp_fd_matches, bp_home_name, "home")
                            if r.get("opponent") == bp_away_name]
            meetings = _bp_filter_sample(meetings, h2h_spec)
            if meetings:
                team_h2h = _bp_team_cuota(meetings)
                rename = {"win": "home", "draw": "draw", "lose": "away",
                          "htWin": "htHome", "htDraw": "htDraw", "htLose": "htAway"}
                bp_cuota_h2h = {rename.get(k, k): v for k, v in team_h2h.items()}
                trio = {k: bp_cuota_h2h[k] for k in ("home", "draw", "away") if k in bp_cuota_h2h}
                if len(trio) == 3:
                    for key, p in (("dc1x", trio["home"]["p"] + trio["draw"]["p"]),
                                   ("dcx2", trio["draw"]["p"] + trio["away"]["p"]),
                                   ("dc12", trio["home"]["p"] + trio["away"]["p"])):
                        bp_cuota_h2h[key] = {"p": round(p, 4), "odds": round(1 / p, 3), "n": len(meetings)}
            sources.append("cuota real del perfil")
        for side, cuota_rows in (("home", home_cuota_rows), ("away", away_cuota_rows)):
            stats_rows = _bp_filter_sample(_bp_rows(side, st_venue), st_sample)
            streak_rows = _bp_filter_sample(_bp_rows(side, rk_venue), rk_sample)
            ppp_rows = [r for r in _bp_rows(side, ppp_venue) if int(r.get("_season_index") or 0) == 0]
            extra = dict((home_extra if side == "home" else away_extra) or {})
            extra.update(_bp_stats_extra(stats_rows))
            if cuota_rows:
                extra["cuotaRealTeam"] = _bp_team_cuota(cuota_rows)
                extra["history"] = _bp_history(cuota_rows, 20)
            ppp = _bp_ppp(ppp_rows)
            if ppp:
                extra["ppp"] = ppp
            if streak_rows:
                extra["streaks"] = _bp_streaks(streak_rows)
            extra["sample"] = {"cuotaRealN": len(cuota_rows), "statsN": len(stats_rows),
                               "streaksN": len(streak_rows), "pppN": len(ppp_rows)}
            if side == "home":
                home_extra = extra or home_extra
                if not home_stats and cuota_rows:
                    home_stats = summarize_results(cuota_rows)
            else:
                away_extra = extra or away_extra
                if not away_stats and cuota_rows:
                    away_stats = summarize_results(cuota_rows)
    except Exception:
        pass
    def merge(base, extra):
        out = dict(base or {})
        if extra:
            out.update(extra)
        return out
    home_out, away_out = merge(home_stats, home_extra), merge(away_stats, away_extra)
    try:
        understat_teams = await get_understat_teams(league)
        home_xg = understat_team_summary(understat_teams, home, "home")
        away_xg = understat_team_summary(understat_teams, away, "away")
        if home_xg:
            home_out.update(home_xg)
        if away_xg:
            away_out.update(away_xg)
        if home_xg or away_xg:
            sources.append("xG Understat")
        elif home_out.get("xg_source") or away_out.get("xg_source"):
            sources.append("xG estimado por tiros")
    except Exception:
        pass
    try:
        league_label = LEAGUES.get(league, league)
        home_statshub = await statshub_team_stats(home, "home", league_label)
        away_statshub = await statshub_team_stats(away, "away", league_label)
        if home_statshub:
            home_out = _merge_statshub_team(home_out, home_statshub)
        if away_statshub:
            away_out = _merge_statshub_team(away_out, away_statshub)
        if home_statshub or away_statshub:
            sources.append("estadísticas StatsHub MCP" if "MCP" in str((home_statshub or {}).get("source") or (away_statshub or {}).get("source") or "") else "estadísticas StatsHub")
    except Exception:
        pass
    if not home_out and not away_out:
        reason = ("Sin muestra en esta liga con las fuentes gratuitas (copas y Europa no tienen histórico CSV)"
                  if not cfg else "No se han podido emparejar los equipos con el histórico de la liga")
        return {"source": "none", "data": {"supported": False, "reason": reason, "note": reason}}
    combined = {
        "over25": _avg([home_out.get("over25"), away_out.get("over25")]),
        "btts": _avg([home_out.get("btts"), away_out.get("btts")]),
        "goals": _avg([home_out.get("goals"), away_out.get("goals")]),
        "corners": _avg([home_out.get("corners"), away_out.get("corners")]),
        "corners_over95": _avg([home_out.get("corners_over95"), away_out.get("corners_over95")]),
        "cards": _avg([home_out.get("cards"), away_out.get("cards")]),
        "cards_over45": _avg([home_out.get("cards_over45"), away_out.get("cards_over45")]),
        "shots": _avg([home_out.get("shots_total") if home_out.get("shots_total") is not None else home_out.get("shots_for"), away_out.get("shots_total") if away_out.get("shots_total") is not None else away_out.get("shots_for")]),
        "shots_on_target": _avg([home_out.get("sot_total") if home_out.get("sot_total") is not None else home_out.get("sot_for"), away_out.get("sot_total") if away_out.get("sot_total") is not None else away_out.get("sot_for")]),
        "fouls": _avg([home_out.get("fouls_total") if home_out.get("fouls_total") is not None else home_out.get("fouls_for"), away_out.get("fouls_total") if away_out.get("fouls_total") is not None else away_out.get("fouls_for")]),
        "tackles": _avg([home_out.get("tackles_total"), away_out.get("tackles_total")]),
        "offsides": _avg([home_out.get("offsides_total"), away_out.get("offsides_total")]),
        "throw_ins": _avg([home_out.get("throw_ins_total"), away_out.get("throw_ins_total")]),
        "goal_kicks": _avg([home_out.get("goal_kicks_total"), away_out.get("goal_kicks_total")]),
        "free_kicks": _avg([home_out.get("free_kicks_total"), away_out.get("free_kicks_total")]),
        "statshub": _combined_statshub(home_out, away_out),
    }
    return {"source": "api", "data": {"supported": True, "sources": sources,
            "home": home_out, "away": away_out, "combined": combined, "leagueAvg": league_avg,
            "cuotaReal": bp_cuota, "cuotaRealYear": bp_cuota_year,
            "cuotaRealCustom": bp_cuota_custom, "cuotaH2H": bp_cuota_h2h,
            "profile": {"cr_sample": cr_sample, "cr_venue": cr_venue, "ppp_venue": ppp_venue,
                        "st_sample": st_sample, "st_venue": st_venue,
                        "rk_sample": rk_sample, "rk_venue": rk_venue,
                        "custom_sample": custom_sample}}}

def _league_key_from_label(value):
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw in LEAGUES:
        return raw
    wanted = norm_team(raw)
    aliases = {
        "laliga": "soccer_spain_la_liga", "la liga": "soccer_spain_la_liga",
        "segunda": "soccer_spain_segunda_division", "segunda division": "soccer_spain_segunda_division",
        "premier": "soccer_epl", "premier league": "soccer_epl",
        "bundesliga": "soccer_germany_bundesliga", "serie a": "soccer_italy_serie_a",
        "ligue 1": "soccer_france_ligue_one", "champions": "soccer_uefa_champs_league",
        "champions league": "soccer_uefa_champs_league", "europa league": "soccer_uefa_europa_league",
        "eredivisie": "soccer_netherlands_eredivisie", "primeira liga": "soccer_portugal_primeira_liga",
        "liga portugal": "soccer_portugal_primeira_liga",
    }
    if wanted in aliases:
        return aliases[wanted]
    for key, label in LEAGUES.items():
        if norm_team(label) == wanted:
            return key
    return None

def _live_stats_summary(stats):
    stats = stats or {}
    keys = ["n", "gf", "ga", "gf_weighted", "ga_weighted", "xg_for", "xg_against", "xg_source",
            "corners_for", "corners_against", "corners", "cards_for", "cards", "fouls_for",
            "over25", "btts", "goals", "sot_for", "sot_against"]
    return {key: stats.get(key) for key in keys if stats.get(key) is not None}

def _live_prior_from_stats(home, away, combined, sources):
    home, away, combined = home or {}, away or {}, combined or {}
    def pair_avg(a, b):
        a, b = _num(a), _num(b)
        return (a + b) / 2 if a is not None and b is not None else None
    form_home = pair_avg(home.get("gf_weighted", home.get("gf")), away.get("ga_weighted", away.get("ga")))
    form_away = pair_avg(away.get("gf_weighted", away.get("gf")), home.get("ga_weighted", home.get("ga")))
    xg_home = pair_avg(home.get("xg_for"), away.get("xg_against"))
    xg_away = pair_avg(away.get("xg_for"), home.get("xg_against"))
    lh = _geo_blend([(1.42, 0.34), (form_home, 0.40), (xg_home, 0.26)]) or 1.42
    la = _geo_blend([(1.18, 0.34), (form_away, 0.40), (xg_away, 0.26)]) or 1.18
    lh, la = _clamp(lh, 0.25, 3.4), _clamp(la, 0.20, 3.2)

    team_corners = None
    if all(_num(x) is not None for x in (home.get("corners_for"), away.get("corners_against"),
                                          away.get("corners_for"), home.get("corners_against"))):
        team_corners = (home["corners_for"] + away["corners_against"] +
                        away["corners_for"] + home["corners_against"]) / 2
    corners = _arith_blend([(10.0, 0.30), (team_corners, 0.50),
                            (_num(combined.get("corners")), 0.20)]) or 10.0
    corners = _clamp(corners, 6.5, 15.5)

    team_cards = (home["cards_for"] + away["cards_for"]
                  if _num(home.get("cards_for")) is not None and _num(away.get("cards_for")) is not None else None)
    fouls = (home["fouls_for"] + away["fouls_for"]
             if _num(home.get("fouls_for")) is not None and _num(away.get("fouls_for")) is not None else None)
    cards = _arith_blend([(4.2, 0.30), (team_cards, 0.45), (_num(combined.get("cards")), 0.15),
                          (fouls * 0.185 if fouls is not None else None, 0.10)]) or 4.2
    cards = _clamp(cards, 2.2, 8.5)

    confidence = 0.35
    if home.get("n") or away.get("n"):
        confidence += 0.12
    if form_home is not None and form_away is not None:
        confidence += 0.10
    if xg_home is not None and xg_away is not None:
        confidence += 0.10
    if team_corners is not None:
        confidence += 0.08
    if team_cards is not None:
        confidence += 0.07
    if sources:
        confidence += 0.05
    confidence = _clamp(confidence, 0.35, 0.82)

    notes = []
    if form_home is not None and form_away is not None:
        notes.append("forma %.2f - %.2f" % (form_home, form_away))
    if xg_home is not None and xg_away is not None:
        notes.append("xG histórico %.2f - %.2f" % (xg_home, xg_away))
    if team_corners is not None:
        notes.append("córners equipos %.1f" % team_corners)
    if team_cards is not None:
        notes.append("tarjetas equipos %.1f" % team_cards)
    return {
        "expectedGoals": round(lh + la, 3), "expectedCorners": round(corners, 3),
        "expectedCards": round(cards, 3), "homeGoalShare": round(lh / (lh + la), 4) if lh + la else 0.54,
        "lh": round(lh, 3), "la": round(la, 3), "confidence": round(confidence, 3),
        "formHome": form_home, "formAway": form_away, "xgHome": xg_home, "xgAway": xg_away,
        "teamCorners": team_corners, "teamCards": team_cards, "notes": notes,
    }

@app.get("/api/live-context")
async def live_context(request: Request, home: str = "", away: str = "", league: str = ""):
    require_auth(request)
    home, away, league = home.strip(), away.strip(), league.strip()
    if not home or not away:
        raise HTTPException(status_code=400, detail="Pon equipo local y visitante para cargar el histórico")
    league_key = _league_key_from_label(league)
    home_out, away_out, combined, sources = {}, {}, {}, []
    if league_key:
        try:
            res = await auto_stats(request, league_key, home, away)
            data = res.get("data") or {}
            if data.get("supported"):
                home_out = data.get("home") or {}
                away_out = data.get("away") or {}
                combined = data.get("combined") or {}
                sources = list(data.get("sources") or [])
        except Exception:
            pass
    if not home_out and not away_out:
        try:
            league_label = LEAGUES.get(league_key, league) if league_key else (league or None)
            home_statshub = await statshub_team_stats(home, "home", league_label)
            away_statshub = await statshub_team_stats(away, "away", league_label)
            if home_statshub:
                home_out = _merge_statshub_team(home_out, home_statshub)
            if away_statshub:
                away_out = _merge_statshub_team(away_out, away_statshub)
            if home_statshub or away_statshub:
                sources.append("estadísticas StatsHub MCP" if "MCP" in str((home_statshub or {}).get("source") or (away_statshub or {}).get("source") or "") else "estadísticas StatsHub")
        except Exception:
            pass
    if not combined:
        combined = {
            "goals": _avg([home_out.get("goals"), away_out.get("goals")]),
            "corners": _avg([home_out.get("corners"), away_out.get("corners")]),
            "cards": _avg([home_out.get("cards"), away_out.get("cards")]),
            "over25": _avg([home_out.get("over25"), away_out.get("over25")]),
            "btts": _avg([home_out.get("btts"), away_out.get("btts")]),
        }
    priors = _live_prior_from_stats(home_out, away_out, combined, sources)
    supported = bool(home_out or away_out)
    if not supported:
        priors["confidence"] = 0.35
        priors["notes"] = ["sin histórico emparejado: se usa un partido medio"]
    return {"source": "live-context", "data": {
        "supported": supported, "home": home, "away": away,
        "league": league_key or league, "sources": sources,
        "homeStats": _live_stats_summary(home_out), "awayStats": _live_stats_summary(away_out),
        **priors,
    }}


def _formation_attack_score(formation):
    try:
        parts = [int(x) for x in str(formation or "").split("-") if x.strip().isdigit()]
    except Exception:
        return None
    if len(parts) < 3:
        return None
    defenders, forwards = parts[0], parts[-1]
    return round(max(0.0, min(1.0, 0.5 + (forwards - 2) * 0.16 - (defenders - 4) * 0.13)), 3)

def _pct_value(value):
    try:
        return round(float(str(value).replace("%", "")) / 100.0, 4)
    except Exception:
        return None


PUBLIC_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ValueStudio personal app)",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

async def _cached_public(cache_key, ttl, url, want_json=True, referer=None):
    hit = cache_get(cache_key, ttl)
    if hit:
        data = hit.get("data")
        if isinstance(data, dict) and data.get("__error"):
            if hit.get("age_seconds", 0) < 900:
                return None
        else:
            return data
    headers = dict(PUBLIC_HEADERS)
    headers["Accept"] = "application/json,text/plain,*/*" if want_json else "text/html,application/xhtml+xml,*/*"
    if referer:
        headers["Referer"] = referer
    try:
        async with httpx.AsyncClient(timeout=18, follow_redirects=True, headers=headers) as client:
            r = await client.get(url)
    except Exception:
        cache_set(cache_key, {"__error": "network"})
        return None
    if r.status_code >= 400:
        cache_set(cache_key, {"__error": r.status_code})
        return None
    if want_json:
        try:
            data = r.json()
        except Exception:
            cache_set(cache_key, {"__error": "json"})
            return None
    else:
        data = (r.text or "")[:2500000]
    cache_set(cache_key, data)
    return data

def _missing_detail(item, source):
    if not isinstance(item, dict):
        return None
    player = item.get("player") if isinstance(item.get("player"), dict) else item
    name = player.get("name") or player.get("shortName") or item.get("name") or item.get("playerName")
    if not name:
        return None
    reason = item.get("reason") or item.get("type") or item.get("status") or item.get("cause") or player.get("reason") or ""
    if isinstance(reason, dict):
        reason = reason.get("name") or reason.get("type") or ""
    text = " ".join(str(item.get(k) or "") for k in ("reason", "type", "status", "cause")).lower()
    doubtful = "doubt" in text or "duda" in text or item.get("doubtful") is True
    return {"name": str(name), "reason": str(reason or ""), "doubtful": doubtful, "source": source}

def _empty_injuries():
    return {"home": 0, "away": 0, "homeDoubtful": 0, "awayDoubtful": 0,
            "homeNames": [], "awayNames": [], "homeDetails": [], "awayDetails": []}

def _injuries_from_details(home_details, away_details):
    out = _empty_injuries()
    for side, details in (("home", home_details or []), ("away", away_details or [])):
        seen = set()
        for detail in details:
            if not detail or not detail.get("name"):
                continue
            key = norm_team(detail["name"])
            if key in seen:
                continue
            seen.add(key)
            out[side + "Details"].append(detail)
            if detail.get("doubtful"):
                out[side + "Doubtful"] += 1
            else:
                out[side] += 1
                if len(out[side + "Names"]) < 8:
                    out[side + "Names"].append(detail["name"])
    return out

def _merge_injuries(out, new):
    if not new:
        return
    current = out.get("injuries") or _empty_injuries()
    merged = {}
    for side in ("home", "away"):
        details = list(current.get(side + "Details") or []) + list(new.get(side + "Details") or [])
        # Compatibilidad con fuentes que solo traen nombres.
        known = {norm_team(d.get("name")) for d in details if isinstance(d, dict)}
        for name in (current.get(side + "Names") or []) + (new.get(side + "Names") or []):
            if norm_team(name) not in known:
                details.append({"name": name, "reason": "", "doubtful": False, "source": ""})
                known.add(norm_team(name))
        merged[side] = details
    result = _injuries_from_details(merged["home"], merged["away"])
    for side in ("home", "away"):
        result[side] = max(result[side], int(current.get(side) or 0), int(new.get(side) or 0))
        result[side + "Doubtful"] = max(result[side + "Doubtful"], int(current.get(side + "Doubtful") or 0), int(new.get(side + "Doubtful") or 0))
    out["injuries"] = result

def _merge_lineups(out, new):
    if not new or not (new.get("home") or new.get("away")):
        return
    current = out.get("lineups") or {}
    if new.get("confirmed") or not (current.get("home") or current.get("away")):
        out["lineups"] = new
    elif new.get("predicted") and not current.get("predicted") and not current.get("confirmed"):
        out["lineups"] = new

def _add_source(out, source):
    if source and source not in out["sources"]:
        out["sources"].append(source)

async def _sofascore_json(path, cache_key, ttl):
    for host in ("https://www.sofascore.com", "https://api.sofascore.com"):
        data = await _cached_public(cache_key + ":" + host.split("//")[1], ttl, host + path, True, "https://www.sofascore.com/")
        if data is not None:
            return data
    return None

async def sofascore_context(home, away, day):
    try:
        base_day = datetime.date.fromisoformat(str(day)[:10])
    except Exception:
        base_day = datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()
    event = None
    for offset in (0, -1, 1):
        event_day = (base_day + datetime.timedelta(days=offset)).isoformat()
        data = await _sofascore_json("/api/v1/sport/football/scheduled-events/" + event_day,
                                     "sofascore-events:v22:" + event_day, 6 * 3600)
        rows = (data or {}).get("events") or []
        best, best_score = None, 0.0
        for row in rows:
            home_name = (row.get("homeTeam") or {}).get("name") or (row.get("homeTeam") or {}).get("shortName") or ""
            away_name = (row.get("awayTeam") or {}).get("name") or (row.get("awayTeam") or {}).get("shortName") or ""
            hs, aws = _team_match_score(home, home_name), _team_match_score(away, away_name)
            if hs >= 0.62 and aws >= 0.62 and (hs + aws) / 2 > best_score:
                best, best_score = row, (hs + aws) / 2
        if best:
            event = best
            break
    if not event or not event.get("id"):
        return None
    event_id = event["id"]
    start_ts = event.get("startTimestamp")
    ttl = 1800
    try:
        if start_ts and int(start_ts) <= int(time.time()) + 3 * 3600:
            ttl = 600
    except Exception:
        pass
    data = await _sofascore_json("/api/v1/event/" + str(event_id) + "/lineups",
                                 "sofascore-lineups:v22:" + str(event_id), ttl)
    referee = event.get("referee") or {}
    result = {"eventId": event_id, "referee": referee.get("name") if isinstance(referee, dict) else None,
              "lineups": None, "injuries": None, "sources": []}
    if not isinstance(data, dict):
        return result if result["referee"] else None
    confirmed = bool(data.get("confirmed"))
    parsed = {"confirmed": confirmed, "predicted": False, "home": None, "away": None, "source": "Sofascore"}
    details = {"home": [], "away": []}
    for side in ("home", "away"):
        side_data = data.get(side) or {}
        players = side_data.get("players") or []
        starters = [p for p in players if isinstance(p, dict) and not p.get("substitute")]
        substitutes = [p for p in players if isinstance(p, dict) and p.get("substitute")]
        formation = side_data.get("formation")
        if formation or starters:
            parsed[side] = {"formation": formation, "starters": len(starters),
                            "substitutes": len(substitutes),
                            "attackScore": _formation_attack_score(formation),
                            "source": "Sofascore", "predicted": not confirmed}
        for item in side_data.get("missingPlayers") or []:
            detail = _missing_detail(item, "Sofascore")
            if detail:
                details[side].append(detail)
    if parsed["home"] or parsed["away"]:
        parsed["predicted"] = not confirmed
        parsed["confirmed"] = bool(confirmed and parsed["home"] and parsed["away"] and
                                   parsed["home"]["starters"] >= 11 and parsed["away"]["starters"] >= 11)
        result["lineups"] = parsed
        result["sources"].append("alineaciones Sofascore" if parsed["confirmed"] else "alineación prevista Sofascore")
    if details["home"] or details["away"]:
        result["injuries"] = _injuries_from_details(details["home"], details["away"])
        result["sources"].append("bajas Sofascore")
    return result

def _slugify(text):
    value = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")

def _statshub_slug_variants(team):
    aliases = {
        "man city": "manchester-city", "man united": "manchester-united", "wolves": "wolverhampton-wanderers",
        "brighton": "brighton-and-hove-albion", "tottenham": "tottenham-hotspur", "west ham": "west-ham-united",
        "newcastle": "newcastle-united", "nottm forest": "nottingham-forest", "athletic bilbao": "athletic-club",
        "ath bilbao": "athletic-club", "ath madrid": "atletico-madrid", "sociedad": "real-sociedad",
        "vallecano": "rayo-vallecano", "celta": "celta-vigo", "alaves": "deportivo-alaves", "betis": "real-betis",
        "inter": "inter", "milan": "ac-milan", "roma": "as-roma", "lazio": "ss-lazio", "napoli": "ssc-napoli",
        "dortmund": "borussia-dortmund", "mgladbach": "borussia-monchengladbach", "bayern": "bayern-munich",
        "paris sg": "paris-saint-germain", "sp lisbon": "sporting-cp", "porto": "fc-porto", "braga": "sporting-braga",
        "psv": "psv-eindhoven", "ajax": "ajax",
    }
    variants = []
    for value in (aliases.get(norm_team(team)), _slugify(team), _slugify(norm_team(team))):
        if value and value not in variants:
            variants.append(value)
    return variants[:5]

def _statshub_fixture_link(text, home, away):
    home_tokens = set(norm_team(home).split())
    away_tokens = set(norm_team(away).split())
    best, best_key = None, None
    for slug, fixture_id in re.findall(r"/fixture/([a-z0-9\-]+)/(\d+)", text or ""):
        words = set(slug.split("-"))
        home_score = len(home_tokens & words) / max(1, len(home_tokens))
        away_score = len(away_tokens & words) / max(1, len(away_tokens))
        if home_score < 0.5 or away_score < 0.5:
            continue
        key = (home_score + away_score, int(fixture_id))
        if best_key is None or key > best_key:
            best, best_key = "https://www.statshub.com/fixture/" + slug + "/" + fixture_id, key
    return best

def _statshub_json_blobs(text):
    blobs = []
    for match in re.finditer(r'<script[^>]+type="application/json"[^>]*>(.*?)</script>', text or "", re.S | re.I):
        try:
            blobs.append(json.loads(html.unescape(match.group(1))))
        except Exception:
            pass
    match = re.search(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', text or "", re.S | re.I)
    if match:
        try:
            blobs.append(json.loads(html.unescape(match.group(1))))
        except Exception:
            pass
    return blobs


# Registro extensible de métricas StatsHub: añadir un mercado futuro empieza por
# declarar aquí su métrica y luego consumirla en el modelo JS.
STATSHUB_METRICS = {
    "goals": {"label": "Goles", "aliases": ["goals", "goal", "goals scored", "goals for", "gf"], "max": 6, "total_max": 9},
    "xg": {"label": "xG", "aliases": ["xg", "expected goals", "expectedgoals", "npxg"], "max": 6, "total_max": 9},
    "corners": {"label": "Córners", "aliases": ["corners", "corner kicks", "cornerkicks", "corners won"], "max": 14, "total_max": 24},
    "cards": {"label": "Tarjetas", "aliases": ["cards", "total cards", "booking cards", "bookings"], "max": 8, "total_max": 14},
    "yellow_cards": {"label": "Amarillas", "aliases": ["yellow cards", "yellowcards", "yellows"], "max": 8, "total_max": 14},
    "red_cards": {"label": "Rojas", "aliases": ["red cards", "redcards", "reds"], "max": 2, "total_max": 4},
    "shots": {"label": "Tiros", "aliases": ["shots", "total shots", "shots total", "attempts"], "max": 35, "total_max": 60},
    "shots_on_target": {"label": "Tiros a puerta", "aliases": ["shots on target", "shots on goal", "shotsontarget", "sot"], "max": 18, "total_max": 32},
    "fouls": {"label": "Faltas", "aliases": ["fouls", "fouls committed"], "max": 30, "total_max": 55},
    "tackles": {"label": "Tackles", "aliases": ["tackles", "tackles won", "total tackles"], "max": 40, "total_max": 70},
    "offsides": {"label": "Fueras de juego", "aliases": ["offsides", "offside"], "max": 10, "total_max": 18},
    "possession": {"label": "Posesión", "aliases": ["possession", "ball possession", "possession percentage"], "max": 100, "total_max": 100},
    "passes": {"label": "Pases", "aliases": ["passes", "total passes", "passes completed"], "max": 1000, "total_max": 1800},
    "pass_accuracy": {"label": "Precisión pase", "aliases": ["pass accuracy", "passing accuracy", "pass completion"], "max": 100, "total_max": 100},
    "crosses": {"label": "Centros", "aliases": ["crosses", "total crosses"], "max": 40, "total_max": 70},
    "saves": {"label": "Paradas", "aliases": ["saves", "goalkeeper saves", "keeper saves"], "max": 15, "total_max": 28},
    "throw_ins": {"label": "Saques de banda", "aliases": ["throw ins", "throwins", "throw-ins"], "max": 45, "total_max": 80},
    "goal_kicks": {"label": "Saques de meta", "aliases": ["goal kicks", "goalkicks"], "max": 25, "total_max": 45},
    "free_kicks": {"label": "Tiros libres", "aliases": ["free kicks", "freekicks"], "max": 30, "total_max": 55},
    "clearances": {"label": "Despejes", "aliases": ["clearances", "total clearance", "total clearances"], "max": 60, "total_max": 110},
    "interceptions": {"label": "Intercepciones", "aliases": ["interceptions", "interception won", "interceptions won"], "max": 35, "total_max": 65},
    "touches_opp_box": {"label": "Toques área rival", "aliases": ["touches in opp box", "touches in opposition box", "touches opp box"], "max": 70, "total_max": 130},
    "big_chances": {"label": "Ocasiones claras", "aliases": ["big chances", "big chance created", "big chances created"], "max": 12, "total_max": 22},
    "penalties": {"label": "Penaltis", "aliases": ["penalties", "penalties won", "penalty kicks"], "max": 2, "total_max": 4},
    "fouled": {"label": "Faltas recibidas", "aliases": ["fouled", "fouls won", "fouls drawn", "times fouled"], "max": 12, "total_max": 24},
    "assists": {"label": "Asistencias", "aliases": ["assists", "assist"], "max": 3, "total_max": 6},
}

def _norm_stat_key(value):
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", text)

_STATSHUB_ALIASES = {}
for _metric, _cfg in STATSHUB_METRICS.items():
    _STATSHUB_ALIASES[_norm_stat_key(_metric)] = _metric
    for _alias in _cfg["aliases"]:
        _STATSHUB_ALIASES[_norm_stat_key(_alias)] = _metric

def _statshub_metric_from_key(key):
    nkey = _norm_stat_key(key)
    if nkey in _STATSHUB_ALIASES:
        return _STATSHUB_ALIASES[nkey], "for"
    suffixes = [
        ("againstpergame", "against"), ("concededpergame", "against"),
        ("againstaverage", "against"), ("opponentaverage", "against"),
        ("against", "against"), ("conceded", "against"), ("allowed", "against"),
        ("pergame", "for"), ("average", "for"), ("avg", "for"), ("mean", "for"),
        ("for", "for"), ("scored", "for"), ("won", "for"),
        ("total", "total"), ("overall", "total"),
    ]
    # Dos pasadas: cornersAgainstPerGame -> cornersAgainst -> corners.
    current, field = nkey, "for"
    for _ in range(3):
        matched = False
        for suffix, suffix_field in suffixes:
            if current.endswith(suffix) and len(current) > len(suffix):
                base = current[:-len(suffix)]
                if suffix_field in {"against", "total"}:
                    field = suffix_field
                if base in _STATSHUB_ALIASES:
                    return _STATSHUB_ALIASES[base], field
                current, matched = base, True
                break
        if not matched:
            break
    for prefix in ("avg", "average", "total"):
        if nkey.startswith(prefix) and nkey[len(prefix):] in _STATSHUB_ALIASES:
            return _STATSHUB_ALIASES[nkey[len(prefix):]], "total" if prefix == "total" else "for"
    return None, None

def _statshub_parse_team_stats(text, team, venue, url=None, source="StatsHub"):
    raw = html.unescape(text or "").replace("\\/", "/").replace("\\u0026", "&").replace("&quot;", '"')
    blobs = _statshub_json_blobs(raw)
    matches = None
    match = re.search(r"\bM\s*(\d{1,2})\s*,\s*W\s*\d+\s*,\s*D\s*\d+\s*,\s*L\s*\d+", raw)
    if match:
        matches = int(match.group(1))
    if matches is None:
        match = re.search(r"\b(?:matches(?: played)?|played|games(?: played)?)\D{0,12}(\d{1,2})\b", raw, re.I)
        if match:
            matches = int(match.group(1))

    def find_matches(node, path=""):
        nonlocal matches
        if isinstance(node, dict):
            for key, value in node.items():
                nkey = _norm_stat_key(key)
                new_path = path + "/" + str(key).lower()
                if nkey in {"matches", "matchesplayed", "played", "gamesplayed", "appearances"} and "player" not in new_path:
                    try:
                        value = int(float(value))
                        if 1 <= value <= 70 and (matches is None or value > matches):
                            matches = value
                    except Exception:
                        pass
                find_matches(value, new_path)
        elif isinstance(node, list):
            for value in node:
                find_matches(value, path)
    for blob in blobs:
        find_matches(blob)

    best = {}

    def add(metric, field, value, score):
        if metric not in STATSHUB_METRICS or value is None or isinstance(value, bool):
            return
        try:
            value = float(str(value).replace("%", "").replace(",", "."))
        except Exception:
            return
        if field in {"over25", "btts", "clean", "failed", "over95", "over45"}:
            if value > 1:
                value = value / 100.0
            if not 0 <= value <= 1:
                return
        else:
            cfg = STATSHUB_METRICS[metric]
            limit = cfg["total_max"] if field == "total" else cfg["max"]
            if metric in {"possession", "pass_accuracy"} and 0 < value <= 1:
                value *= 100
            if value < 0:
                return
            if value > limit and matches and matches >= 3 and value / matches <= limit:
                value = value / matches
                score -= 0.2
            if value > limit:
                return
        key = (metric, field)
        if key not in best or score > best[key][0]:
            best[key] = (score, round(value, 3))

    def venue_score(path):
        parts = set(re.split(r"[^a-z]+", str(path).lower()))
        opposite = "away" if venue == "home" else "home"
        if venue in parts:
            return 3.0
        if opposite in parts:
            return 0.0
        if parts & {"overall", "all", "season", "total"}:
            return 2.0
        return 1.0

    def add_metric_dict(metric, node, score):
        if not isinstance(node, dict):
            add(metric, "for", node, score)
            return
        for key, value in node.items():
            nkey = _norm_stat_key(key)
            if nkey in {"for", "scored", "won", "value", "average", "avg", "pergame", "mean", "forpergame", "averagefor"}:
                add(metric, "for", value, score + (0.4 if "pergame" in nkey or "average" in nkey or nkey == "mean" else 0))
            elif nkey in {"against", "conceded", "allowed", "againstpergame", "againstaverage", "opponentaverage", "concededpergame"}:
                add(metric, "against", value, score + (0.4 if "pergame" in nkey or "average" in nkey else 0))
            elif nkey in {"total", "overall"}:
                add(metric, "total", value, score)
            elif nkey == venue:
                add(metric, "for", value, score + 1)
            elif nkey in {"over25", "over2_5", "over"}:
                add(metric, "over25", value, score)
            elif nkey in {"btts", "bothteamsscore", "bothteamstoscore"}:
                add(metric, "btts", value, score)
            elif nkey in {"over95", "over9_5"}:
                add(metric, "over95", value, score)
            elif nkey in {"over45", "over4_5"}:
                add(metric, "over45", value, score)
            elif nkey in {"cleansheets", "clean", "cleansheet"}:
                add(metric, "clean", value, score)
            elif nkey in {"failedtoscore", "failed", "blank"}:
                add(metric, "failed", value, score)

    def walk(node, path=""):
        if isinstance(node, dict):
            score = venue_score(path)
            if score <= 0:
                return
            label = None
            for key in ("name", "type", "stat", "label", "metric", "title", "key"):
                if isinstance(node.get(key), str):
                    label = _STATSHUB_ALIASES.get(_norm_stat_key(node[key]))
                    if label:
                        break
            if label:
                add_metric_dict(label, node, score + 0.5)
            for key, value in node.items():
                nkey = _norm_stat_key(key)
                new_path = path + "/" + str(key).lower()
                metric, field = _statshub_metric_from_key(key)
                if metric and isinstance(value, (int, float, str)):
                    add(metric, field, value, venue_score(new_path))
                elif metric and isinstance(value, dict):
                    add_metric_dict(metric, value, venue_score(new_path))
                elif nkey in {"over25", "over2_5"}:
                    add("goals", "over25", value, score)
                elif nkey in {"btts", "bothteamsscore", "bothteamstoscore"}:
                    add("goals", "btts", value, score)
                elif nkey in {"cornersover95", "over95corners"}:
                    add("corners", "over95", value, score)
                elif nkey in {"cardsover45", "over45cards"}:
                    add("cards", "over45", value, score)
                walk(value, new_path)
        elif isinstance(node, list):
            for value in node:
                walk(value, path)

    for blob in blobs:
        walk(blob)

    plain = re.sub(r"<[^>]+>", " ", raw)
    plain = re.sub(r"\s+", " ", html.unescape(plain))
    goals_match = re.search(r"Overall\s*(\d+(?:\.\d+)?)\s*,\s*For\s*(\d+(?:\.\d+)?)\s*,\s*Against\s*(\d+(?:\.\d+)?)", plain, re.I)
    if goals_match:
        add("goals", "total", goals_match.group(1), 1.5)
        add("goals", "for", goals_match.group(2), 1.5)
        add("goals", "against", goals_match.group(3), 1.5)
    for metric, cfg in STATSHUB_METRICS.items():
        for alias in cfg["aliases"]:
            pattern = re.escape(alias) + r"(?:\s+per\s+(?:game|match))?\s*(?:for\s*)?[:\-]?\s*(\d+(?:\.\d+)?)(?:\s*(?:against|conceded)\s*[:\-]?\s*(\d+(?:\.\d+)?))?"
            found = re.search(pattern, plain, re.I)
            if found:
                add(metric, "for", found.group(1), 0.5)
                if found.group(2):
                    add(metric, "against", found.group(2), 0.5)
                break

    metrics = {}
    for (metric, field), (_score, value) in best.items():
        metrics.setdefault(metric, {})[field] = value
    if "cards" not in metrics and "yellow_cards" in metrics:
        yellow = metrics["yellow_cards"]
        red = metrics.get("red_cards") or {}
        cards = {}
        for field in ("for", "against", "total"):
            if yellow.get(field) is not None:
                cards[field] = round(yellow[field] + (red.get(field) or 0), 3)
        if cards:
            metrics["cards"] = cards
    for metric, values in metrics.items():
        if metric not in {"possession", "pass_accuracy"} and values.get("for") is not None and values.get("against") is not None:
            values["total"] = round(values["for"] + values["against"], 3)
    if not metrics:
        return None
    return {"source": source, "url": url, "team": team, "venue": venue, "n": matches,
            "metrics": metrics, "available": sorted(metrics.keys())}

async def _statshub_team_page(team):
    for slug in _statshub_slug_variants(team):
        url = "https://www.statshub.com/team/" + slug
        text = await _cached_public("statshub-team:v22:" + slug, 6 * 3600, url, False, "https://www.statshub.com/")
        if text:
            return url, text, slug
    return None, None, None

async def statshub_team_stats(team, venue, league=None):
    mcp = None
    try:
        mcp = await statshub_mcp_team_stats(team, venue, league)
    except Exception:
        mcp = None
    if mcp and len(mcp.get("metrics") or {}) >= 5:
        return mcp
    url, text, _slug = await _statshub_team_page(team)
    web = _statshub_parse_team_stats(text, team, venue, url, source="StatsHub web") if text else None
    return _merge_statshub_objects(mcp, web)

def _blend_stat(out, key, value, weight=0.35):
    if value is None:
        return
    if out.get(key) is None:
        out[key] = value
    else:
        try:
            out[key] = round((1 - weight) * float(out[key]) + weight * float(value), 3)
        except Exception:
            pass

def _merge_statshub_team(out, statshub):
    result = dict(out or {})
    if not statshub:
        return result
    result["statshub"] = statshub
    result["statshub_n"] = statshub.get("n")
    if not result.get("n") and statshub.get("n"):
        result["n"] = statshub["n"]
    metrics = statshub.get("metrics") or {}
    mapping = {
        "goals": [("for", "gf"), ("against", "ga"), ("total", "goals"), ("over25", "over25"), ("btts", "btts"), ("clean", "clean"), ("failed", "failed")],
        "corners": [("for", "corners_for"), ("against", "corners_against"), ("total", "corners"), ("over95", "corners_over95")],
        "cards": [("for", "cards_for"), ("against", "cards_against"), ("total", "cards"), ("over45", "cards_over45")],
        "yellow_cards": [("for", "yellow_for"), ("against", "yellow_against"), ("total", "yellow_cards")],
        "red_cards": [("for", "red_for"), ("against", "red_against"), ("total", "red_cards")],
        "shots": [("for", "shots_for"), ("against", "shots_against"), ("total", "shots_total")],
        "shots_on_target": [("for", "sot_for"), ("against", "sot_against"), ("total", "sot_total")],
        "fouls": [("for", "fouls_for"), ("against", "fouls_against"), ("total", "fouls_total")],
        "tackles": [("for", "tackles_for"), ("against", "tackles_against"), ("total", "tackles_total")],
        "offsides": [("for", "offsides_for"), ("against", "offsides_against"), ("total", "offsides_total")],
        "possession": [("for", "possession")],
        "passes": [("for", "passes_for"), ("against", "passes_against"), ("total", "passes_total")],
        "pass_accuracy": [("for", "pass_accuracy")],
        "crosses": [("for", "crosses_for"), ("against", "crosses_against"), ("total", "crosses_total")],
        "saves": [("for", "saves_for"), ("against", "saves_against"), ("total", "saves_total")],
        "throw_ins": [("for", "throw_ins_for"), ("against", "throw_ins_against"), ("total", "throw_ins_total")],
        "goal_kicks": [("for", "goal_kicks_for"), ("against", "goal_kicks_against"), ("total", "goal_kicks_total")],
        "free_kicks": [("for", "free_kicks_for"), ("against", "free_kicks_against"), ("total", "free_kicks_total")],
        "clearances": [("for", "clearances_for"), ("against", "clearances_against"), ("total", "clearances_total")],
        "interceptions": [("for", "interceptions_for"), ("against", "interceptions_against"), ("total", "interceptions_total")],
        "touches_opp_box": [("for", "touches_opp_box_for"), ("against", "touches_opp_box_against"), ("total", "touches_opp_box_total")],
        "big_chances": [("for", "big_chances_for"), ("against", "big_chances_against"), ("total", "big_chances_total")],
        "penalties": [("for", "penalties_for"), ("against", "penalties_against"), ("total", "penalties_total")],
        "fouled": [("for", "fouled_for"), ("against", "fouled_against"), ("total", "fouled_total")],
        "assists": [("for", "assists_for"), ("against", "assists_against"), ("total", "assists_total")],
    }
    weight = 0.55 if "MCP" in str(statshub.get("source") or "") else 0.35
    for metric, fields in mapping.items():
        values = metrics.get(metric) or {}
        for field, key in fields:
            _blend_stat(result, key, values.get(field), weight)
    goals = metrics.get("goals") or {}
    _blend_stat(result, "gf_weighted", goals.get("for"), weight)
    _blend_stat(result, "ga_weighted", goals.get("against"), weight)
    xg = metrics.get("xg") or {}
    if xg and (result.get("xg_for") is None or result.get("xg_source") not in {"Understat", "StatsHub", "StatsHub MCP"}):
        if xg.get("for") is not None:
            result["xg_for"] = xg["for"]
        if xg.get("against") is not None:
            result["xg_against"] = xg["against"]
        result["xg_source"] = statshub.get("source") or "StatsHub"
        result["xg_n"] = statshub.get("n")
    return result

def _combined_statshub(home_out, away_out):
    home_metrics = ((home_out or {}).get("statshub") or {}).get("metrics") or {}
    away_metrics = ((away_out or {}).get("statshub") or {}).get("metrics") or {}
    combined = {}
    for metric in sorted(set(home_metrics) | set(away_metrics)):
        home_values = home_metrics.get(metric) or {}
        away_values = away_metrics.get(metric) or {}
        item = {}
        totals = [v for v in (home_values.get("total"), away_values.get("total")) if v is not None]
        if totals:
            item["total"] = round(sum(totals) / len(totals), 3)
        elif all(home_values.get(k) is not None and away_values.get(k) is not None for k in ("for", "against")):
            item["total"] = round((home_values["for"] + away_values["against"] + away_values["for"] + home_values["against"]) / 2, 3)
        elif metric not in {"possession", "pass_accuracy"} and home_values.get("for") is not None and away_values.get("for") is not None:
            item["total"] = round(home_values["for"] + away_values["for"], 3)
        for rate in ("over25", "btts", "over95", "over45", "clean", "failed"):
            values = [v for v in (home_values.get(rate), away_values.get(rate)) if v is not None]
            if values:
                item[rate] = round(sum(values) / len(values), 3)
        if item:
            combined[metric] = item
    return combined


# --- StatsHub MCP OAuth + cliente MCP (fuente principal si está conectado) ---
import asyncio

_STATSHUB_MCP_STATE = {"era": None, "session_id": None, "protocol": None, "expires": 0}
_STATSHUB_MCP_LOCK = asyncio.Lock()

class StatsHubMCPError(Exception):
    def __init__(self, message, status=None, code=None):
        super().__init__(message)
        self.status = status
        self.code = code

def _cache_delete(key):
    conn = db()
    conn.execute("DELETE FROM cache WHERE k=?", (key,))
    conn.commit(); conn.close()

def _secret_key():
    raw = STATSHUB_TOKEN_ENCRYPTION_KEY or APP_PASSWORD
    if not raw:
        return None
    return hashlib.sha256(("value-studio-statshub:" + raw).encode()).digest()

def _encrypt_payload(payload):
    key = _secret_key()
    if not key:
        return {"plain": payload}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    nonce = secrets.token_bytes(16)
    stream = b""
    counter = 0
    while len(stream) < len(raw):
        stream += hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    cipher = bytes(a ^ b for a, b in zip(raw, stream))
    mac = hmac.new(key, b"v1" + nonce + cipher, hashlib.sha256).hexdigest()
    return {"enc": "v1", "nonce": base64.b64encode(nonce).decode(),
            "data": base64.b64encode(cipher).decode(), "mac": mac}

def _decrypt_payload(payload):
    try:
        if not isinstance(payload, dict):
            return None
        if "plain" in payload:
            return payload.get("plain")
        key = _secret_key()
        if not key or payload.get("enc") != "v1":
            return None
        nonce = base64.b64decode(payload.get("nonce") or "")
        cipher = base64.b64decode(payload.get("data") or "")
        mac = hmac.new(key, b"v1" + nonce + cipher, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac, str(payload.get("mac") or "")):
            return None
        stream = b""
        counter = 0
        while len(stream) < len(cipher):
            stream += hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
            counter += 1
        raw = bytes(a ^ b for a, b in zip(cipher, stream))
        return json.loads(raw.decode())
    except Exception:
        return None

def _oauth_store(provider, payload):
    conn = db()
    conn.execute(
        "INSERT INTO oauth_tokens(provider, payload, updated) VALUES(?,?,?) "
        "ON CONFLICT(provider) DO UPDATE SET payload=excluded.payload, updated=excluded.updated",
        (provider, json.dumps(_encrypt_payload(payload)), time.time()))
    conn.commit(); conn.close()

def _oauth_load(provider):
    try:
        conn = db()
        row = conn.execute("SELECT payload FROM oauth_tokens WHERE provider=?", (provider,)).fetchone()
        conn.close()
        if row:
            return _decrypt_payload(json.loads(row[0]))
    except Exception:
        pass
    # V30: copia permanente cifrada en variable de entorno de Render.
    # La base de datos de Render gratis se borra en cada despliegue; el blob no.
    if provider == "statshub" and STATSHUB_TOKEN_BLOB:
        try:
            raw = STATSHUB_TOKEN_BLOB.strip()
            try:
                payload = json.loads(base64.b64decode(raw).decode())
            except Exception:
                payload = json.loads(raw)
            out = _decrypt_payload(payload)
            if isinstance(out, dict):
                out["_source"] = "env-blob"
                return out
        except Exception:
            return None
    return None

def _oauth_delete(provider):
    conn = db()
    conn.execute("DELETE FROM oauth_tokens WHERE provider=?", (provider,))
    conn.commit(); conn.close()

def _public_base_url(request=None):
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL
    if request is not None:
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
        host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc or "").split(",")[0].strip()
        if host:
            return proto + "://" + host
    return ""

def _statshub_redirect_uri(request=None):
    if STATSHUB_OAUTH_REDIRECT_URI:
        return STATSHUB_OAUTH_REDIRECT_URI
    base = _public_base_url(request)
    return base + "/oauth/statshub/callback" if base else ""

async def _http_raw(method, url, headers=None, json_body=None, data=None, timeout=20):
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            if method == "POST":
                r = await client.post(url, headers=headers or {}, json=json_body, data=data)
            else:
                r = await client.get(url, headers=headers or {})
    except Exception as e:
        raise StatsHubMCPError("No se pudo conectar con StatsHub: " + type(e).__name__)
    return r.status_code, {str(k).lower(): v for k, v in r.headers.items()}, r.text or ""

async def _http_json(method, url, headers=None, json_body=None, data=None, timeout=20):
    status, response_headers, text = await _http_raw(method, url, headers, json_body, data, timeout)
    try:
        parsed = json.loads(text) if text else None
    except Exception:
        parsed = None
    return status, response_headers, parsed, text

def _origin_of(url):
    parsed = urlparse(str(url or ""))
    return parsed.scheme + "://" + parsed.netloc if parsed.scheme and parsed.netloc else ""

def _well_known_urls(issuer, kind):
    issuer = str(issuer or "").rstrip("/")
    origin = _origin_of(issuer)
    path = urlparse(issuer).path.rstrip("/")
    urls = []
    if origin and path:
        urls.append(origin + "/.well-known/" + kind + path)
    if issuer:
        urls.append(issuer + "/.well-known/" + kind)
    if origin:
        urls.append(origin + "/.well-known/" + kind)
    return list(dict.fromkeys(urls))

async def _statshub_discovery(force=False):
    if not force:
        hit = cache_get("statshub-oauth-discovery:v22", 24 * 3600)
        if hit and isinstance(hit.get("data"), dict) and hit["data"].get("authorization_endpoint"):
            return hit["data"]
    resource = STATSHUB_MCP_URL
    origin = _origin_of(resource)
    prm = None
    prm_urls = []
    www_scope = ""
    # Una llamada sin token suele devolver WWW-Authenticate con la URL exacta
    # de Protected Resource Metadata y el scope requerido.
    try:
        payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {"_meta": {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": {"name": "Value Studio", "version": "22"},
            "io.modelcontextprotocol/clientCapabilities": {}}}}
        _status, headers, _text = await _http_raw("POST", resource, {
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/list"}, json_body=payload, timeout=15)
        www = headers.get("www-authenticate") or ""
        match = re.search(r'resource_metadata="([^"]+)"', www)
        if match:
            prm_urls.append(match.group(1))
        match = re.search(r'scope="([^"]+)"', www)
        if match:
            www_scope = match.group(1)
    except Exception:
        pass
    prm_urls += [origin + "/.well-known/oauth-protected-resource/mcp",
                 origin + "/.well-known/oauth-protected-resource"]
    for url in list(dict.fromkeys(prm_urls)):
        try:
            status, _headers, parsed, _text = await _http_json("GET", url, {"Accept": "application/json"}, timeout=15)
            if status < 400 and isinstance(parsed, dict) and (parsed.get("authorization_servers") or parsed.get("resource")):
                prm = parsed
                break
        except Exception:
            continue
    issuer = ""
    if prm and isinstance(prm.get("authorization_servers"), list) and prm["authorization_servers"]:
        issuer = str(prm["authorization_servers"][0]).rstrip("/")
    if not issuer:
        issuer = origin
    as_meta = None
    for kind in ("oauth-authorization-server", "openid-configuration"):
        for url in _well_known_urls(issuer, kind):
            try:
                status, _headers, parsed, _text = await _http_json("GET", url, {"Accept": "application/json"}, timeout=15)
                if status < 400 and isinstance(parsed, dict) and parsed.get("authorization_endpoint") and parsed.get("token_endpoint"):
                    as_meta = parsed
                    break
            except Exception:
                continue
        if as_meta:
            break
    if not as_meta:
        raise StatsHubMCPError("StatsHub no ha publicado metadatos OAuth reconocibles para su MCP")
    discovery = {
        "resource": (prm or {}).get("resource") or resource,
        "issuer": as_meta.get("issuer") or issuer,
        "authorization_endpoint": as_meta.get("authorization_endpoint"),
        "token_endpoint": as_meta.get("token_endpoint"),
        "registration_endpoint": as_meta.get("registration_endpoint"),
        "scopes_supported": (prm or {}).get("scopes_supported") or ([www_scope] if www_scope else as_meta.get("scopes_supported") or []),
        "as_scopes_supported": as_meta.get("scopes_supported") or [],
        "code_challenge_methods_supported": as_meta.get("code_challenge_methods_supported") or [],
        "token_endpoint_auth_methods_supported": as_meta.get("token_endpoint_auth_methods_supported") or [],
        "grant_types_supported": as_meta.get("grant_types_supported") or [],
        "client_id_metadata_document_supported": bool(as_meta.get("client_id_metadata_document_supported")),
    }
    cache_set("statshub-oauth-discovery:v22", discovery)
    return discovery

def _statshub_scopes(discovery):
    available = [str(s) for s in (discovery.get("scopes_supported") or []) if s]
    selected = []
    if available:
        bad = ("write", "admin", "delete", "save", "follow", "bookmaker", "manage", "update", "create")
        safe = [s for s in available if not any(word in s.lower() for word in bad)]
        selected = safe or available
        focused = [s for s in selected if any(word in s.lower() for word in ("mcp", "statshub", "read", "offline", "stats", "football"))]
        if focused:
            selected = focused
    as_scopes = [str(s) for s in (discovery.get("as_scopes_supported") or [])]
    offline_rejected = cache_get("statshub-offline-scope-rejected:v22", 30 * 24 * 3600)
    if "offline_access" in as_scopes and "offline_access" not in selected and not offline_rejected:
        selected.append("offline_access")
    return " ".join(dict.fromkeys(selected))

async def _statshub_client(request, discovery, redirect_uri):
    if STATSHUB_OAUTH_CLIENT_ID:
        return {"client_id": STATSHUB_OAUTH_CLIENT_ID, "client_secret": STATSHUB_OAUTH_CLIENT_SECRET,
                "token_endpoint_auth_method": "client_secret_post" if STATSHUB_OAUTH_CLIENT_SECRET else "none",
                "redirect_uri": redirect_uri, "source": "env"}
    stored = _oauth_load("statshub_client")
    if stored and stored.get("client_id") and stored.get("redirect_uri") == redirect_uri:
        return stored
    methods = discovery.get("token_endpoint_auth_methods_supported") or []
    if not methods or "none" in methods:
        auth_method = "none"
    elif "client_secret_post" in methods:
        auth_method = "client_secret_post"
    elif "client_secret_basic" in methods:
        auth_method = "client_secret_basic"
    else:
        auth_method = methods[0]
    registration = discovery.get("registration_endpoint")
    last_error = ""
    if registration:
        full = {"client_name": "Value Studio", "redirect_uris": [redirect_uri],
                "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                "token_endpoint_auth_method": auth_method, "application_type": "web",
                "scope": _statshub_scopes(discovery)}
        minimal = {"client_name": "Value Studio", "redirect_uris": [redirect_uri],
                   "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                   "token_endpoint_auth_method": auth_method}
        for payload in (full, minimal):
            if not payload.get("scope"):
                payload.pop("scope", None)
            status, _headers, parsed, text = await _http_json(
                "POST", registration, {"Content-Type": "application/json", "Accept": "application/json"},
                json_body=payload, timeout=20)
            if status < 400 and isinstance(parsed, dict) and parsed.get("client_id"):
                client = {"client_id": parsed["client_id"], "client_secret": parsed.get("client_secret") or "",
                          "token_endpoint_auth_method": parsed.get("token_endpoint_auth_method") or auth_method,
                          "redirect_uri": redirect_uri, "source": "dynamic"}
                _oauth_store("statshub_client", client)
                return client
            last_error = str((parsed or {}).get("error_description") or (parsed or {}).get("error") or text or status)[:220]
    base = _public_base_url(request)
    if discovery.get("client_id_metadata_document_supported") and base:
        client = {"client_id": base + "/oauth/statshub/client-metadata.json", "client_secret": "",
                  "token_endpoint_auth_method": "none", "redirect_uri": redirect_uri, "source": "cimd"}
        _oauth_store("statshub_client", client)
        return client
    raise StatsHubMCPError("StatsHub no ha permitido registrar esta app automáticamente" + (": " + last_error if last_error else ""))

@app.get("/oauth/statshub/client-metadata.json")
def statshub_client_metadata(request: Request):
    base = _public_base_url(request)
    return {"client_id": base + "/oauth/statshub/client-metadata.json", "client_name": "Value Studio",
            "redirect_uris": [_statshub_redirect_uri(request)],
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
            "token_endpoint_auth_method": "none", "application_type": "web"}

async def _statshub_token_request(discovery, client, data):
    payload = dict(data or {})
    payload.setdefault("resource", discovery.get("resource") or STATSHUB_MCP_URL)
    headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
    auth_method = client.get("token_endpoint_auth_method") or "none"
    if auth_method == "client_secret_basic" and client.get("client_secret"):
        raw = quote(str(client.get("client_id") or ""), safe="") + ":" + quote(str(client.get("client_secret") or ""), safe="")
        headers["Authorization"] = "Basic " + base64.b64encode(raw.encode()).decode()
    else:
        payload["client_id"] = client.get("client_id") or ""
        if auth_method == "client_secret_post" and client.get("client_secret"):
            payload["client_secret"] = client["client_secret"]
    status, _headers, parsed, text = await _http_json(
        "POST", discovery["token_endpoint"], headers, data=payload, timeout=20)
    if status >= 400 or not isinstance(parsed, dict) or not parsed.get("access_token"):
        detail = ""
        if isinstance(parsed, dict):
            detail = str(parsed.get("error_description") or parsed.get("error") or "")
        raise StatsHubMCPError("StatsHub OAuth respondió HTTP " + str(status) + (": " + detail[:220] if detail else ""), status=status)
    return parsed

def _store_statshub_tokens(token, client, discovery, previous=None):
    previous = previous or {}
    try:
        expires_in = int(token.get("expires_in") or 3600)
    except Exception:
        expires_in = 3600
    payload = {
        "access_token": token.get("access_token") or "",
        "refresh_token": token.get("refresh_token") or previous.get("refresh_token") or "",
        "expires_at": time.time() + max(60, expires_in),
        "scope": token.get("scope") or previous.get("scope") or "",
        "token_type": token.get("token_type") or "Bearer",
        "client_id": client.get("client_id") or previous.get("client_id") or "",
        "client_secret": client.get("client_secret") or previous.get("client_secret") or "",
        "token_endpoint_auth_method": client.get("token_endpoint_auth_method") or previous.get("token_endpoint_auth_method") or "none",
        "redirect_uri": client.get("redirect_uri") or previous.get("redirect_uri") or "",
        "token_endpoint": discovery.get("token_endpoint") or previous.get("token_endpoint") or "",
        "resource": discovery.get("resource") or previous.get("resource") or STATSHUB_MCP_URL,
        "issuer": discovery.get("issuer") or previous.get("issuer") or "",
        "obtained_at": time.time(),
    }
    _oauth_store("statshub", payload)
    return payload

def _statshub_tokens():
    stored = _oauth_load("statshub")
    if stored and (stored.get("access_token") or stored.get("refresh_token")):
        stored["source"] = stored.get("_source") or "oauth"
        return stored
    if STATSHUB_MCP_ACCESS_TOKEN or STATSHUB_MCP_REFRESH_TOKEN:
        return {"access_token": STATSHUB_MCP_ACCESS_TOKEN, "refresh_token": STATSHUB_MCP_REFRESH_TOKEN,
                "expires_at": 0, "client_id": STATSHUB_OAUTH_CLIENT_ID,
                "client_secret": STATSHUB_OAUTH_CLIENT_SECRET,
                "token_endpoint_auth_method": "client_secret_post" if STATSHUB_OAUTH_CLIENT_SECRET else "none",
                "resource": STATSHUB_MCP_URL, "source": "env"}
    return None

def _statshub_connected():
    tokens = _statshub_tokens()
    return bool(tokens and (tokens.get("access_token") or tokens.get("refresh_token")))

async def _statshub_access_token(force_refresh=False):
    tokens = _statshub_tokens()
    if not tokens:
        raise StatsHubMCPError("StatsHub MCP no está conectado")
    access = tokens.get("access_token") or ""
    refresh = tokens.get("refresh_token") or ""
    expires_at = float(tokens.get("expires_at") or 0)
    if access and not force_refresh and (expires_at > time.time() + 60 or (tokens.get("source") == "env" and not refresh)):
        return access
    if refresh:
        try:
            discovery = await _statshub_discovery()
        except Exception:
            if not tokens.get("token_endpoint"):
                raise
            discovery = {"token_endpoint": tokens.get("token_endpoint"), "resource": tokens.get("resource") or STATSHUB_MCP_URL,
                         "issuer": tokens.get("issuer") or ""}
        client = {"client_id": tokens.get("client_id") or STATSHUB_OAUTH_CLIENT_ID,
                  "client_secret": tokens.get("client_secret") or STATSHUB_OAUTH_CLIENT_SECRET,
                  "token_endpoint_auth_method": tokens.get("token_endpoint_auth_method") or "none",
                  "redirect_uri": tokens.get("redirect_uri") or ""}
        if not client["client_id"]:
            stored_client = _oauth_load("statshub_client") or {}
            client.update({k: stored_client.get(k) or client.get(k) for k in client})
        if not client["client_id"]:
            raise StatsHubMCPError("Falta el client_id OAuth de StatsHub; vuelve a conectar StatsHub")
        try:
            token = await _statshub_token_request(discovery, client, {
                "grant_type": "refresh_token", "refresh_token": refresh})
        except StatsHubMCPError as e:
            if e.status in {400, 401} and tokens.get("source") == "oauth":
                _oauth_delete("statshub")
            raise StatsHubMCPError("La sesión StatsHub ha caducado o ha sido revocada; vuelve a conectar StatsHub", status=e.status)
        stored = _store_statshub_tokens(token, client, discovery, tokens)
        return stored["access_token"]
    if access and not force_refresh:
        return access
    raise StatsHubMCPError("La sesión StatsHub ha caducado; vuelve a conectar StatsHub")

def _require_statshub_oauth_ready(request):
    require_auth(request)
    if not APP_PASSWORD:
        raise HTTPException(status_code=400, detail="Configura APP_PASSWORD en Render antes de conectar StatsHub, para proteger el token y tu cupo MCP")

@app.get("/api/statshub/oauth/start")
async def statshub_oauth_start(request: Request):
    _require_statshub_oauth_ready(request)
    redirect_uri = _statshub_redirect_uri(request)
    parsed = urlparse(redirect_uri)
    if not redirect_uri or not (parsed.scheme == "https" or parsed.hostname in {"localhost", "127.0.0.1"}):
        raise HTTPException(status_code=400, detail="La URL pública debe ser HTTPS. Configura PUBLIC_BASE_URL con tu URL de Render")
    try:
        discovery = await _statshub_discovery()
        client = await _statshub_client(request, discovery, redirect_uri)
    except StatsHubMCPError as e:
        raise HTTPException(status_code=502, detail=str(e))
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    pending = {"verifier": verifier, "redirect_uri": redirect_uri, "client": client,
               "discovery": discovery, "expires": time.time() + 600}
    _oauth_store("statshub_pending:" + hashlib.sha256(state.encode()).hexdigest(), pending)
    params = {"response_type": "code", "client_id": client["client_id"], "redirect_uri": redirect_uri,
              "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
              "resource": discovery.get("resource") or STATSHUB_MCP_URL}
    scope = _statshub_scopes(discovery)
    if scope:
        params["scope"] = scope
    return {"authorizationUrl": discovery["authorization_endpoint"] + "?" + urlencode(params),
            "redirectUri": redirect_uri}

@app.get("/oauth/statshub/callback")
async def statshub_oauth_callback(request: Request, code: str = "", state: str = "", error: str = "", error_description: str = ""):
    if error:
        detail = (error + " " + error_description).lower()
        if "invalid_scope" in detail or "offline_access" in detail:
            cache_set("statshub-offline-scope-rejected:v22", True)
            return RedirectResponse(url="/?statshub=scope", status_code=302)
        if "invalid_client" in detail:
            _oauth_delete("statshub_client")
            return RedirectResponse(url="/?statshub=client", status_code=302)
        return RedirectResponse(url="/?statshub=error", status_code=302)
    if not code or not state:
        return RedirectResponse(url="/?statshub=error", status_code=302)
    key = "statshub_pending:" + hashlib.sha256(state.encode()).hexdigest()
    pending = _oauth_load(key)
    _oauth_delete(key)
    if not pending or float(pending.get("expires") or 0) < time.time():
        return RedirectResponse(url="/?statshub=error", status_code=302)
    try:
        discovery = pending.get("discovery") or await _statshub_discovery()
        client = pending.get("client") or {}
        token = await _statshub_token_request(discovery, client, {
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": pending.get("redirect_uri") or _statshub_redirect_uri(request),
            "code_verifier": pending.get("verifier") or ""})
        _store_statshub_tokens(token, client, discovery)
        _cache_delete("statshub-mcp-tools:v22")
        _STATSHUB_MCP_STATE.update({"era": None, "session_id": None, "protocol": None, "expires": 0})
        return RedirectResponse(url="/?statshub=connected", status_code=302)
    except Exception:
        return RedirectResponse(url="/?statshub=error", status_code=302)

@app.get("/api/statshub/token-blob")
def statshub_token_blob(request: Request):
    require_auth(request)
    if not (STATSHUB_TOKEN_ENCRYPTION_KEY or APP_PASSWORD):
        raise HTTPException(status_code=400, detail="Falta APP_PASSWORD en Render para cifrar el guardado permanente")
    stored = _oauth_load("statshub")
    if not stored or not (stored.get("access_token") or stored.get("refresh_token")):
        raise HTTPException(status_code=404, detail="StatsHub no está conectado")
    stored = {k: v for k, v in stored.items() if not k.startswith("_")}
    blob = base64.b64encode(json.dumps(_encrypt_payload(stored)).encode()).decode()
    return {"env": "STATSHUB_TOKEN_BLOB", "blob": blob}

@app.get("/api/statshub/oauth/disconnect")
def statshub_oauth_disconnect(request: Request):
    _require_statshub_oauth_ready(request)
    _oauth_delete("statshub")
    _cache_delete("statshub-mcp-tools:v22")
    _STATSHUB_MCP_STATE.update({"era": None, "session_id": None, "protocol": None, "expires": 0})
    return {"ok": True, "connected": _statshub_connected(),
            "note": "Si pusiste tokens en variables de entorno de Render, hay que borrarlos allí también"}

def _mcp_parse_response(text, request_id=None):
    raw = str(text or "").strip()
    if not raw:
        return None
    candidates = []
    try:
        parsed = json.loads(raw)
        candidates = parsed if isinstance(parsed, list) else [parsed]
    except Exception:
        event_lines = []
        for line in raw.splitlines() + [""]:
            if line.startswith("data:"):
                event_lines.append(line[5:].strip())
            elif not line.strip() and event_lines:
                try:
                    candidates.append(json.loads("\n".join(event_lines)))
                except Exception:
                    pass
                event_lines = []
    dicts = [c for c in candidates if isinstance(c, dict)]
    for candidate in dicts:
        if request_id is not None and candidate.get("id") == request_id and ("result" in candidate or "error" in candidate):
            return candidate
    for candidate in reversed(dicts):
        if "result" in candidate or "error" in candidate:
            return candidate
    return dicts[-1] if dicts else None

def _mcp_error(message, status, text):
    detail = ""
    code = None
    if isinstance(message, dict) and isinstance(message.get("error"), dict):
        detail = str(message["error"].get("message") or "")
        code = message["error"].get("code")
    if not detail:
        detail = re.sub(r"\s+", " ", str(text or ""))[:220]
    return StatsHubMCPError("StatsHub MCP HTTP " + str(status) + (": " + detail if detail else ""), status=status, code=code)

async def _mcp_raw(payload, token, era, session_id=None, protocol=None, tool_name=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "Authorization": "Bearer " + token}
    if era == "modern":
        headers["MCP-Protocol-Version"] = "2026-07-28"
        headers["Mcp-Method"] = str(payload.get("method") or "")
        params = payload.get("params") or {}
        name = tool_name or params.get("name") or params.get("uri")
        if name:
            headers["Mcp-Name"] = str(name)
    else:
        headers["MCP-Protocol-Version"] = protocol or "2025-06-18"
        if session_id:
            headers["Mcp-Session-Id"] = session_id
    status, response_headers, text = await _http_raw("POST", STATSHUB_MCP_URL, headers, json_body=payload, timeout=30)
    return status, response_headers, _mcp_parse_response(text, payload.get("id")), text

async def _mcp_legacy_rpc(method, params, token, tool_name=None, retry_session=True):
    state = _STATSHUB_MCP_STATE
    if not state.get("session_id") or float(state.get("expires") or 0) < time.time():
        initialized = None
        last_error = None
        for version in ("2025-11-25", "2025-06-18", "2025-03-26"):
            request_id = secrets.randbelow(1000000000) + 1
            payload = {"jsonrpc": "2.0", "id": request_id, "method": "initialize", "params": {
                "protocolVersion": version, "capabilities": {},
                "clientInfo": {"name": "Value Studio", "version": "22"}}}
            status, headers, message, text = await _mcp_raw(payload, token, "legacy", protocol=version)
            if status == 401:
                raise _mcp_error(message, status, text)
            if isinstance(message, dict) and isinstance(message.get("result"), dict):
                negotiated = message["result"].get("protocolVersion") or version
                state.update({"era": "legacy", "session_id": headers.get("mcp-session-id") or "",
                              "protocol": negotiated, "expires": time.time() + 1800})
                initialized = message
                break
            last_error = _mcp_error(message, status, text)
            if status not in {400, 404, 405} and (not isinstance(message, dict) or not isinstance(message.get("error"), dict)):
                break
        if not initialized:
            raise last_error or StatsHubMCPError("StatsHub MCP no aceptó initialize")
        await _mcp_raw({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                       token, "legacy", state.get("session_id"), state.get("protocol"))
    request_id = secrets.randbelow(1000000000) + 1
    payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}
    status, _headers, message, text = await _mcp_raw(
        payload, token, "legacy", state.get("session_id"), state.get("protocol"), tool_name)
    if status == 404 and state.get("session_id") and retry_session:
        state.update({"session_id": None, "expires": 0})
        return await _mcp_legacy_rpc(method, params, token, tool_name, retry_session=False)
    if status >= 400 or not isinstance(message, dict) or "error" in message:
        raise _mcp_error(message, status, text)
    state["expires"] = time.time() + 1800
    return message.get("result") or {}

async def _statshub_mcp_rpc_inner(method, params=None, tool_name=None):
    params = dict(params or {})
    for attempt in range(2):
        token = await _statshub_access_token(force_refresh=(attempt == 1))
        try:
            if _STATSHUB_MCP_STATE.get("era") == "legacy":
                return await _mcp_legacy_rpc(method, params, token, tool_name)
            modern_params = dict(params)
            modern_params["_meta"] = {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientInfo": {"name": "Value Studio", "version": "22"},
                "io.modelcontextprotocol/clientCapabilities": {}}
            request_id = secrets.randbelow(1000000000) + 1
            payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": modern_params}
            status, _headers, message, text = await _mcp_raw(payload, token, "modern", tool_name=tool_name)
            if status == 401:
                raise _mcp_error(message, status, text)
            if status < 400 and isinstance(message, dict) and "result" in message:
                _STATSHUB_MCP_STATE["era"] = "modern"
                return message.get("result") or {}
            error = _mcp_error(message, status, text)
            if status in {400, 404, 405} or error.code in {-32601, -32022, -32020}:
                _STATSHUB_MCP_STATE["era"] = "legacy"
                return await _mcp_legacy_rpc(method, params, token, tool_name)
            raise error
        except StatsHubMCPError as e:
            tokens = _statshub_tokens() or {}
            if e.status == 401 and attempt == 0 and tokens.get("refresh_token"):
                _STATSHUB_MCP_STATE.update({"session_id": None, "expires": 0})
                continue
            raise
    raise StatsHubMCPError("StatsHub MCP no respondió")

async def _statshub_mcp_rpc(method, params=None, tool_name=None):
    async with _STATSHUB_MCP_LOCK:
        return await _statshub_mcp_rpc_inner(method, params, tool_name)

async def _statshub_tools(force=False):
    if not _statshub_connected():
        return []
    if not force:
        hit = cache_get("statshub-mcp-tools:v22", 12 * 3600)
        if hit and isinstance(hit.get("data"), list) and hit["data"]:
            return hit["data"]
    result = await _statshub_mcp_rpc("tools/list", {})
    tools = result.get("tools") if isinstance(result, dict) else []
    tools = [t for t in (tools or []) if isinstance(t, dict) and t.get("name")]
    if tools:
        cache_set("statshub-mcp-tools:v22", tools)
    return tools

def _tool_blob(tool):
    text = " ".join(str(tool.get(k) or "") for k in ("name", "title", "description"))
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()

def _find_statshub_tool(tools, purpose):
    specs = {
        "search": (["search"], ["team", "player", "fixture", "competition"], ["trend", "screener", "ranking", "odds", "prop"]),
        "season_stats": (["season statistics", "season stats", "team season", "season figures"], ["team", "shots", "pass accuracy"], ["player", "league", "referee", "ranking"]),
        "recent_form": (["recent form", "team form", "recent games", "last games", "form"], ["team", "home", "away", "goals"], ["player", "trend", "screener"]),
        "team_trends": (["team trends", "team trend", "trends"], ["team", "goals", "corners", "cards"], ["player", "prop"]),
        "player_trends": (["player trends", "player trend", "player props", "player prop"], ["player", "shots", "tackles", "fouls"], ["team", "screener"]),
        "player_stats": (["player statistics", "player stats", "player season", "player form"], ["player", "shots", "passes"], ["team", "ranking"]),
        "lineups": (["lineups", "lineup"], ["predicted", "confirmed", "fixture", "formation"], ["player rankings"]),
        "team_news": (["team news", "injuries", "suspensions", "team injuries"], ["team", "expected returns"], ["player rankings"]),
        "fixtures": (["fixtures by date", "fixtures", "fixture"], ["date", "team", "referee"], ["odds", "trend", "screener"]),
        "match_details": (["match details", "fixture details", "match detail"], ["team stats", "cards", "scorers"], ["odds", "head to head"]),
        "allowance": (["allowance", "usage", "limits", "remaining calls"], ["daily", "calls", "account"], ["save", "follow", "bookmaker"]),
    }
    phrases, bonus, exclude = specs.get(purpose, ([], [], []))
    best, best_score = None, 3
    for tool in tools or []:
        blob = _tool_blob(tool)
        name_blob = _tool_blob({"name": tool.get("name")})
        if purpose == "search" and "search" not in blob:
            continue
        score = 0
        for phrase in phrases:
            if phrase in name_blob:
                score += 9
            elif phrase in blob:
                score += 5
        for word in bonus:
            if word in blob:
                score += 1
        for word in exclude:
            if word in name_blob:
                score -= 9
            elif word in blob:
                score -= 4
        if score > best_score:
            best, best_score = tool, score
    return best

def _enum_choice(values, desired):
    if not isinstance(values, list) or not values:
        return desired
    wanted = str(desired or "").lower()
    for value in values:
        if str(value).lower() == wanted:
            return value
    for value in values:
        text = str(value).lower()
        if wanted and (wanted in text or text in wanted):
            return value
    return None

def _statshub_tool_args(tool, context):
    schema = tool.get("inputSchema") or tool.get("input_schema") or {}
    props = schema.get("properties") or {}
    required = schema.get("required") or []
    args = {}
    for prop, prop_schema in props.items():
        if not isinstance(prop_schema, dict):
            prop_schema = {}
        nkey = _norm_stat_key(prop)
        desired = None
        if nkey in {"playerid", "player_id"}:
            desired = context.get("player_id")
        elif nkey in {"player", "playername", "player_name"}:
            desired = context.get("player_id") if prop_schema.get("type") in {"integer", "number"} and context.get("player_id") is not None else context.get("player")
        elif nkey in {"teamid", "team_id"}:
            desired = context.get("team_id")
        elif nkey in {"fixtureid", "matchid", "eventid"}:
            desired = context.get("fixture_id")
        elif nkey == "id":
            desired = context.get("id")
        elif "hometeam" in nkey:
            desired = context.get("home")
        elif "awayteam" in nkey:
            desired = context.get("away")
        elif nkey in {"team", "teamname", "club"}:
            desired = context.get("team_id") if prop_schema.get("type") in {"integer", "number"} and context.get("team_id") is not None else context.get("team")
        elif nkey in {"fixture", "match", "event"}:
            desired = context.get("fixture_id") if prop_schema.get("type") in {"integer", "number"} and context.get("fixture_id") is not None else context.get("query")
        elif nkey in {"query", "search", "name", "term", "keyword"}:
            desired = context.get("query") or context.get("team")
        elif nkey in {"venue", "homeaway", "split", "location", "side"}:
            desired = context.get("venue")
        elif nkey in {"competition", "league", "tournament", "competitionname", "leaguename"}:
            desired = context.get("league")
        elif nkey in {"competitionid", "leagueid", "tournamentid"}:
            desired = context.get("league_id")
        elif nkey == "season":
            desired = context.get("season")
        elif nkey in {"date", "day", "matchdate"}:
            desired = context.get("date")
        elif nkey in {"limit", "last", "games", "count", "matches", "n", "window"}:
            desired = context.get("limit") or 10
        elif nkey in {"market", "stat", "metric", "statistic"}:
            desired = context.get("market")
        elif nkey in {"type", "entitytype", "kind", "category"}:
            desired = context.get("entity_type")
        elif nkey in {"opponent", "opponentteam"}:
            desired = context.get("opponent")
        if desired is None or desired == "":
            continue
        if isinstance(prop_schema.get("enum"), list):
            choice = _enum_choice(prop_schema["enum"], desired)
            if choice is None:
                if prop not in required:
                    continue
                choice = prop_schema["enum"][0]
            desired = choice
        ptype = prop_schema.get("type")
        try:
            if ptype == "integer":
                desired = int(float(desired))
            elif ptype == "number":
                desired = float(desired)
            elif ptype == "boolean":
                desired = bool(desired)
            elif ptype == "string":
                desired = str(desired)
        except Exception:
            if prop not in required:
                continue
        args[prop] = desired
    for prop in required:
        if prop in args:
            continue
        prop_schema = props.get(prop) or {}
        if isinstance(prop_schema.get("enum"), list) and prop_schema["enum"]:
            args[prop] = prop_schema["enum"][0]
        elif prop_schema.get("type") in {"integer", "number"}:
            args[prop] = context.get("limit") or 10
        elif prop_schema.get("type") == "boolean":
            args[prop] = False
        elif prop_schema.get("type") == "array":
            args[prop] = []
        elif prop_schema.get("type") == "object":
            args[prop] = {}
        else:
            args[prop] = str(context.get("query") or context.get("player") or context.get("team") or context.get("date") or context.get("league") or "")
    return args

def _mcp_result_text(result):
    parts = []
    if isinstance(result, dict):
        if result.get("structuredContent") is not None:
            parts.append(json.dumps(result.get("structuredContent"), ensure_ascii=False))
        for block in result.get("content") or []:
            if isinstance(block, dict):
                if block.get("text"):
                    parts.append(str(block["text"]))
                elif isinstance(block.get("resource"), dict) and block["resource"].get("text"):
                    parts.append(str(block["resource"]["text"]))
        if not parts:
            parts.append(json.dumps(result, ensure_ascii=False))
    elif result is not None:
        parts.append(str(result))
    return "\n".join(parts)

async def _statshub_call_tool(tool, context, ttl=6 * 3600):
    if not tool:
        raise StatsHubMCPError("Herramienta StatsHub no encontrada")
    args = _statshub_tool_args(tool, context or {})
    cache_key = "statshub-mcp-call:v22:" + hashlib.sha256(
        json.dumps({"tool": tool.get("name"), "args": args}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if ttl:
        hit = cache_get(cache_key, ttl)
        if hit and isinstance(hit.get("data"), dict):
            return hit["data"]
    if usage_count("statshubMcp") >= CAPS["statshubMcp"]:
        raise StatsHubMCPError("Tope local StatsHub MCP alcanzado hoy")
    await _statshub_access_token()
    add_usage("statshubMcp", 1)
    result = await _statshub_mcp_rpc("tools/call", {"name": tool["name"], "arguments": args}, tool_name=tool["name"])
    if isinstance(result, dict) and result.get("isError"):
        raise StatsHubMCPError("StatsHub MCP: " + re.sub(r"\s+", " ", _mcp_result_text(result))[:260])
    if ttl and isinstance(result, dict):
        cache_set(cache_key, result)
    return result

async def statshub_mcp_status(test=0):
    tokens = _statshub_tokens() or {}
    connected = bool(tokens.get("access_token") or tokens.get("refresh_token"))
    expires_at = float(tokens.get("expires_at") or 0)
    item = {"configured": connected, "connected": connected,
            "source": tokens.get("source") or "none",
            "usage": usage_count("statshubMcp"), "cap": CAPS["statshubMcp"],
            "period": period_for("statshubMcp"),
            "hasRefreshToken": bool(tokens.get("refresh_token")),
            "expiresAt": datetime.datetime.fromtimestamp(expires_at, ZoneInfo("Europe/Madrid")).isoformat() if expires_at else None,
            "test": None}
    if test:
        if not connected:
            item["test"] = "sin conectar; pulsa Conectar StatsHub"
        else:
            try:
                tools = await _statshub_tools(force=True)
                item["tools"] = len(tools)
                text = "ok · " + str(len(tools)) + " herramientas"
                allowance = _find_statshub_tool(tools, "allowance")
                if allowance:
                    result = await _statshub_call_tool(allowance, {}, ttl=0)
                    summary = re.sub(r"\s+", " ", _mcp_result_text(result)).strip()[:220]
                    if summary:
                        text += " · " + summary
                item["test"] = text
                item["usage"] = usage_count("statshubMcp")
            except Exception as e:
                item["test"] = str(e)[:260]
    return item

def _extract_search_candidate(result, team, kind="team"):
    best, best_score = None, 0.61
    def walk(node):
        nonlocal best, best_score
        if isinstance(node, dict):
            name = node.get("name") or node.get("title") or node.get("teamName") or node.get("team_name")
            if isinstance(name, str):
                score = _team_match_score(team, name)
                typ = str(node.get("type") or node.get("entityType") or node.get("entity_type") or "").lower()
                url = node.get("url") or node.get("href") or node.get("link")
                if kind in typ:
                    score += 0.08
                if isinstance(url, str) and ("/" + kind + "/") in url:
                    score += 0.05
                if score > best_score:
                    best_score = score
                    best = {"name": name,
                            "id": node.get("playerId") or node.get("player_id") or node.get("teamId") or node.get("team_id") or node.get("entityId") or node.get("id") or node.get("slug"),
                            "url": url if isinstance(url, str) else None}
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(result)
    text = _mcp_result_text(result)
    try:
        walk(json.loads(text))
    except Exception:
        pass
    return best

def _extract_fixture_candidate(result, home, away, day):
    best, best_score = None, 1.23
    def walk(node):
        nonlocal best, best_score
        if isinstance(node, dict):
            home_name = node.get("homeTeam") or node.get("home_team") or node.get("home")
            away_name = node.get("awayTeam") or node.get("away_team") or node.get("away")
            if isinstance(home_name, dict):
                home_name = home_name.get("name") or home_name.get("title")
            if isinstance(away_name, dict):
                away_name = away_name.get("name") or away_name.get("title")
            if isinstance(home_name, str) and isinstance(away_name, str):
                score = _team_match_score(home, home_name) + _team_match_score(away, away_name)
                date_text = str(node.get("date") or node.get("kickoff") or node.get("startTime") or "")
                if day and day in date_text:
                    score += 0.1
                if score > best_score:
                    best_score = score
                    url = node.get("url") or node.get("href") or node.get("link")
                    best = {"id": node.get("fixtureId") or node.get("fixture_id") or node.get("matchId") or node.get("id"),
                            "url": url if isinstance(url, str) else None}
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(result)
    try:
        walk(json.loads(_mcp_result_text(result)))
    except Exception:
        pass
    if best and not best.get("url"):
        match = re.search(r"https://www\.statshub\.com/fixture/[^\s\"')]+", _mcp_result_text(result))
        if match:
            best["url"] = match.group(0)
    return best

def _row_name(value):
    if isinstance(value, dict):
        return value.get("name") or value.get("title") or value.get("shortName")
    return value if isinstance(value, str) else None

def _row_number(row, keys):
    for key in keys:
        if key in row:
            try:
                return float(str(row[key]).replace("%", ""))
            except Exception:
                pass
    return None

def _statshub_recent_metrics(result, team, venue):
    rows = []
    stat_keys = {
        "corners": (["homeCorners", "cornersHome", "home_corners"], ["awayCorners", "cornersAway", "away_corners"]),
        "cards": (["homeCards", "cardsHome", "home_cards", "homeYellowCards"], ["awayCards", "cardsAway", "away_cards", "awayYellowCards"]),
        "shots": (["homeShots", "shotsHome", "home_shots"], ["awayShots", "shotsAway", "away_shots"]),
        "shots_on_target": (["homeShotsOnTarget", "homeSot", "home_shots_on_target"], ["awayShotsOnTarget", "awaySot", "away_shots_on_target"]),
        "fouls": (["homeFouls", "foulsHome", "home_fouls"], ["awayFouls", "foulsAway", "away_fouls"]),
        "tackles": (["homeTackles", "tacklesHome"], ["awayTackles", "tacklesAway"]),
        "offsides": (["homeOffsides", "offsidesHome"], ["awayOffsides", "offsidesAway"]),
    }
    def walk(node):
        if isinstance(node, dict):
            home_name = _row_name(node.get("homeTeam") or node.get("home_team") or node.get("home"))
            away_name = _row_name(node.get("awayTeam") or node.get("away_team") or node.get("away"))
            home_goals = _row_number(node, ["homeGoals", "home_goals", "homeScore", "scoreHome", "goalsHome"])
            away_goals = _row_number(node, ["awayGoals", "away_goals", "awayScore", "scoreAway", "goalsAway"])
            if home_goals is None or away_goals is None:
                score = str(node.get("score") or node.get("result") or "")
                match = re.search(r"\b(\d{1,2})\s*[-:]\s*(\d{1,2})\b", score)
                if match:
                    home_goals, away_goals = float(match.group(1)), float(match.group(2))
            if home_name and away_name and home_goals is not None and away_goals is not None:
                row = {"home": home_name, "away": away_name, "home_goals": home_goals,
                       "away_goals": away_goals, "date": str(node.get("date") or node.get("kickoff") or "")}
                for metric, (home_keys, away_keys) in stat_keys.items():
                    row[metric + "_home"] = _row_number(node, home_keys)
                    row[metric + "_away"] = _row_number(node, away_keys)
                rows.append(row)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(result)
    try:
        walk(json.loads(_mcp_result_text(result)))
    except Exception:
        pass
    unique = {}
    for row in rows:
        unique[(row["date"], norm_team(row["home"]), norm_team(row["away"]), row["home_goals"], row["away_goals"])] = row
    selected = []
    for row in unique.values():
        home_score = _team_match_score(team, row["home"])
        away_score = _team_match_score(team, row["away"])
        if venue == "home" and home_score >= 0.62:
            selected.append((row, "home"))
        elif venue == "away" and away_score >= 0.62:
            selected.append((row, "away"))
        elif venue not in {"home", "away"} and max(home_score, away_score) >= 0.62:
            selected.append((row, "home" if home_score >= away_score else "away"))
    selected.sort(key=lambda item: item[0]["date"], reverse=True)
    selected = selected[:10]
    if len(selected) < 3:
        return None
    def avg(values):
        values = [v for v in values if v is not None]
        return round(sum(values) / len(values), 3) if values else None
    gf = [row["home_goals"] if side == "home" else row["away_goals"] for row, side in selected]
    ga = [row["away_goals"] if side == "home" else row["home_goals"] for row, side in selected]
    metrics = {"goals": {"for": avg(gf), "against": avg(ga),
                         "over25": round(sum(1 for a, b in zip(gf, ga) if a + b > 2.5) / len(selected), 3),
                         "btts": round(sum(1 for a, b in zip(gf, ga) if a > 0 and b > 0) / len(selected), 3)}}
    metrics["goals"]["total"] = round(metrics["goals"]["for"] + metrics["goals"]["against"], 3)
    for metric in stat_keys:
        values_for = [row.get(metric + "_" + side) for row, side in selected]
        values_against = [row.get(metric + "_" + ("away" if side == "home" else "home")) for row, side in selected]
        if sum(v is not None for v in values_for) >= max(2, len(selected) // 2):
            metrics[metric] = {"for": avg(values_for), "against": avg(values_against)}
            if metrics[metric]["for"] is not None and metrics[metric]["against"] is not None:
                metrics[metric]["total"] = round(metrics[metric]["for"] + metrics[metric]["against"], 3)
    return {"n": len(selected), "metrics": metrics}

def _merge_statshub_objects(primary, secondary):
    if not primary:
        return secondary
    if not secondary:
        return primary
    result = dict(primary)
    metrics = {metric: dict(values or {}) for metric, values in (primary.get("metrics") or {}).items()}
    for metric, values in (secondary.get("metrics") or {}).items():
        target = metrics.setdefault(metric, {})
        for field, value in (values or {}).items():
            target.setdefault(field, value)
    result["metrics"] = metrics
    result["available"] = sorted(metrics.keys())
    result["url"] = primary.get("url") or secondary.get("url")
    result["n"] = primary.get("n") or secondary.get("n")
    tools = list(primary.get("tools") or [])
    for tool in secondary.get("tools") or []:
        if tool not in tools:
            tools.append(tool)
    if tools:
        result["tools"] = tools
    return result

def _overlay_recent_goals(primary, recent):
    if not primary:
        return recent
    if not recent:
        return primary
    result = _merge_statshub_objects(primary, recent)
    primary_goals = (primary.get("metrics") or {}).get("goals") or {}
    recent_goals = (recent.get("metrics") or {}).get("goals") or {}
    goals = dict((result.get("metrics") or {}).get("goals") or {})
    for field in ("for", "against", "over25", "btts", "clean", "failed"):
        if primary_goals.get(field) is not None and recent_goals.get(field) is not None:
            goals[field] = round(0.35 * float(primary_goals[field]) + 0.65 * float(recent_goals[field]), 3)
        elif recent_goals.get(field) is not None:
            goals[field] = recent_goals[field]
    if goals.get("for") is not None and goals.get("against") is not None:
        goals["total"] = round(goals["for"] + goals["against"], 3)
    result.setdefault("metrics", {})["goals"] = goals
    result["available"] = sorted(result["metrics"].keys())
    return result

def _parse_mcp_team_result(result, team, venue, url=None):
    text = _mcp_result_text(result)
    wrapped = '<script type="application/json">' + json.dumps(result, ensure_ascii=False) + "</script>" + text
    parsed = _statshub_parse_team_stats(wrapped, team, venue, url, source="StatsHub MCP")
    recent = _statshub_recent_metrics(result, team, venue)
    if recent:
        recent_obj = {"source": "StatsHub MCP", "url": url, "team": team, "venue": venue,
                      "n": recent["n"], "metrics": recent["metrics"],
                      "available": sorted(recent["metrics"].keys())}
        parsed = _overlay_recent_goals(parsed, recent_obj) if parsed else recent_obj
    return parsed

def _tool_needs_id(tool, kinds):
    schema = tool.get("inputSchema") or tool.get("input_schema") or {}
    required = schema.get("required") or []
    return any(_norm_stat_key(prop) in kinds for prop in required)

async def statshub_mcp_team_stats(team, venue, league=None):
    if not _statshub_connected():
        return None
    cache_key = "statshub-mcp-team:v22:" + norm_team(team) + ":" + venue + ":" + norm_team(league or "")
    hit = cache_get(cache_key, 6 * 3600)
    if hit and isinstance(hit.get("data"), dict) and hit["data"].get("metrics"):
        return hit["data"]
    tools = await _statshub_tools()
    if not tools:
        return None
    season_tool = _find_statshub_tool(tools, "season_stats")
    form_tool = _find_statshub_tool(tools, "recent_form")
    trends_tool = _find_statshub_tool(tools, "team_trends")
    search_tool = _find_statshub_tool(tools, "search")
    team_id, team_url = None, None
    needs_id = any(_tool_needs_id(tool, {"teamid", "id"}) for tool in (season_tool, form_tool, trends_tool) if tool)
    if search_tool and (needs_id or not season_tool):
        try:
            found = await _statshub_call_tool(search_tool, {
                "team": team, "query": team, "entity_type": "team", "limit": 5}, ttl=30 * 24 * 3600)
            candidate = _extract_search_candidate(found, team)
            if candidate:
                team_id, team_url = candidate.get("id"), candidate.get("url")
        except Exception:
            pass
    context = {"team": team, "query": team, "team_id": team_id, "id": team_id,
               "venue": venue, "league": league, "limit": 10, "entity_type": "team"}
    parsed, used = None, []
    if season_tool:
        try:
            result = await _statshub_call_tool(season_tool, context, ttl=6 * 3600)
            parsed = _parse_mcp_team_result(result, team, venue, team_url)
            if parsed:
                used.append(season_tool["name"])
        except Exception:
            pass
    if form_tool:
        try:
            result = await _statshub_call_tool(form_tool, context, ttl=6 * 3600)
            form_parsed = _parse_mcp_team_result(result, team, venue, team_url)
            if form_parsed:
                parsed = _overlay_recent_goals(parsed, form_parsed) if parsed else form_parsed
                used.append(form_tool["name"])
        except Exception:
            pass
    if trends_tool and (not parsed or len(parsed.get("metrics") or {}) < 4):
        try:
            result = await _statshub_call_tool(trends_tool, context, ttl=6 * 3600)
            trends_parsed = _parse_mcp_team_result(result, team, venue, team_url)
            if trends_parsed:
                parsed = _merge_statshub_objects(parsed, trends_parsed) if parsed else trends_parsed
                used.append(trends_tool["name"])
        except Exception:
            pass
    if parsed and parsed.get("metrics"):
        parsed["source"] = "StatsHub MCP"
        parsed["url"] = parsed.get("url") or team_url
        parsed["tools"] = used
        cache_set(cache_key, parsed)
        return parsed
    return None


def _parse_statshub_player_metric(result, player, metric):
    cfg = STATSHUB_METRICS.get(metric) or {}
    aliases = [metric.replace("_", " ")] + list(cfg.get("aliases") or [])
    alias_norms = sorted({_norm_stat_key(a) for a in aliases if a}, key=len, reverse=True)
    max_value = float(cfg.get("max") or 50) * 1.6
    averages, hits = [], []
    def consider(key, value):
        nkey = _norm_stat_key(key)
        if not any(alias and alias in nkey for alias in alias_norms):
            return
        number = _num(value)
        if number is None or number < 0:
            return
        if any(x in nkey for x in ["hitrate", "percentage", "percent", "rate", "success"]):
            rate = number / 100 if number > 1 else number
            if 0 <= rate <= 1:
                hits.append((5, rate))
            return
        if number > max_value:
            return
        score = 1
        if any(x in nkey for x in ["pergame", "average", "avg", "mean", "per90", "permatch"]):
            score = 6
        elif "total" in nkey or "season" in nkey:
            score = 2
        averages.append((score, number))
    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, (int, float, str)):
                    consider(key, value)
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(result)
    text = _mcp_result_text(result)
    try:
        walk(json.loads(text))
    except Exception:
        pass
    for alias in aliases:
        pattern = re.escape(alias).replace(r"\ ", r"[\s_-]+")
        for match in re.finditer(pattern + r"[^0-9]{0,45}(\d+(?:[.,]\d+)?)\s*(%|per game|/game|avg|average)?", text, re.I):
            number = float(match.group(1).replace(",", "."))
            suffix = (match.group(2) or "").lower()
            if suffix == "%":
                if 0 <= number <= 100:
                    hits.append((4, number / 100))
            elif number <= max_value:
                averages.append((5 if suffix else 3, number))
    if not averages and not hits:
        return None
    for match in re.finditer(r"\b(?:hit rate|success rate|percentage)\D{0,20}(\d+(?:[.,]\d+)?)\s*%", text, re.I):
        hits.append((5, float(match.group(1).replace(",", ".")) / 100))
    n_match = re.search(r"\b(?:appearances|matches|games|partidos)\D{0,20}(\d{1,3})\b", text, re.I)
    return {"player": player, "metric": metric, "source": "StatsHub MCP jugador",
            "average": max(averages)[1] if averages else None,
            "hitRate": max(hits)[1] if hits else None,
            "n": int(n_match.group(1)) if n_match else None}

async def statshub_mcp_player_stats(player, metric):
    if not player or not metric:
        return None
    cache_key = "statshub-mcp-player:v38:" + norm_team(player) + ":" + metric
    hit = cache_get(cache_key, 6 * 3600)
    if hit and isinstance(hit.get("data"), dict) and hit["data"].get("average") is not None:
        return hit["data"]
    tokens = _statshub_tokens() or {}
    if not (tokens.get("access_token") or tokens.get("refresh_token")):
        return None
    try:
        tools = await _statshub_tools()
    except Exception:
        return None
    tool = _find_statshub_tool(tools, "player_trends") or _find_statshub_tool(tools, "player_stats")
    if not tool:
        return None
    player_id, player_url = None, None
    search_tool = _find_statshub_tool(tools, "search")
    if search_tool and (_tool_needs_id(tool, {"playerid", "player_id", "id"}) or True):
        try:
            found = await _statshub_call_tool(search_tool, {
                "query": player, "player": player, "entity_type": "player", "limit": 5})
            candidate = _extract_search_candidate(found, player, kind="player")
            if candidate:
                player_id, player_url = candidate.get("id"), candidate.get("url")
        except Exception:
            pass
    context = {"player": player, "query": player, "player_id": player_id, "id": player_id,
               "metric": metric, "market": metric, "entity_type": "player", "limit": 10}
    try:
        result = await _statshub_call_tool(tool, context, ttl=6 * 3600)
    except Exception:
        return None
    parsed = _parse_statshub_player_metric(result, player, metric)
    if parsed:
        parsed["url"] = player_url
        parsed["tool"] = tool.get("name")
        cache_set(cache_key, parsed)
    return parsed

def _extract_injury_details(result, source="StatsHub MCP"):
    details, seen = [], set()
    keywords = ("injur", "missing", "suspend", "unavailable", "doubt", "absent")
    def add(detail):
        if detail and detail.get("name"):
            key = norm_team(detail["name"])
            if key not in seen:
                seen.add(key)
                details.append(detail)
    def walk(node, path=""):
        if isinstance(node, dict):
            text = " ".join(str(node.get(k) or "") for k in ("status", "reason", "type", "cause", "availability")).lower()
            if node.get("name") and any(word in text for word in keywords):
                add(_missing_detail(node, source))
            for key, value in node.items():
                walk(value, path + "/" + str(key).lower())
        elif isinstance(node, list):
            if any(word in path for word in keywords):
                for item in node:
                    if isinstance(item, dict):
                        add(_missing_detail(item, source))
            for value in node:
                walk(value, path)
    walk(result)
    try:
        walk(json.loads(_mcp_result_text(result)))
    except Exception:
        pass
    return details

def _merge_statshub_context(primary, secondary):
    if not primary:
        return secondary
    if not secondary:
        return primary
    result = dict(primary)
    if not result.get("lineups") and secondary.get("lineups"):
        result["lineups"] = secondary["lineups"]
    holder = {"injuries": result.get("injuries") or _empty_injuries()}
    _merge_injuries(holder, secondary.get("injuries"))
    result["injuries"] = holder["injuries"]
    sources = list(result.get("sources") or [])
    for source in secondary.get("sources") or []:
        if source not in sources:
            sources.append(source)
    result["sources"] = sources
    result["fixtureUrl"] = result.get("fixtureUrl") or secondary.get("fixtureUrl")
    return result if result.get("lineups") or result.get("injuries") else None

async def statshub_mcp_context(home, away, day):
    if not _statshub_connected():
        return None
    cache_key = "statshub-mcp-context:v22:" + norm_team(home) + ":" + norm_team(away) + ":" + str(day)
    hit = cache_get(cache_key, 1800)
    if hit and isinstance(hit.get("data"), dict) and (hit["data"].get("lineups") or hit["data"].get("injuries")):
        return hit["data"]
    tools = await _statshub_tools()
    if not tools:
        return None
    lineups_tool = _find_statshub_tool(tools, "lineups")
    news_tool = _find_statshub_tool(tools, "team_news")
    fixtures_tool = _find_statshub_tool(tools, "fixtures")
    search_tool = _find_statshub_tool(tools, "search")
    fixture_id, fixture_url = None, None
    needs_id = bool(lineups_tool and _tool_needs_id(lineups_tool, {"fixtureid", "matchid", "eventid", "id"}))
    if needs_id and (search_tool or fixtures_tool):
        tool = search_tool or fixtures_tool
        try:
            found = await _statshub_call_tool(tool, {
                "query": home + " vs " + away, "home": home, "away": away,
                "date": day, "entity_type": "fixture", "limit": 10}, ttl=6 * 3600)
            candidate = _extract_fixture_candidate(found, home, away, day)
            if candidate:
                fixture_id, fixture_url = candidate.get("id"), candidate.get("url")
        except Exception:
            pass
    result = {"lineups": None, "injuries": None, "sources": [], "fixtureUrl": fixture_url}
    if lineups_tool:
        try:
            payload = await _statshub_call_tool(lineups_tool, {
                "query": home + " vs " + away, "home": home, "away": away, "date": day,
                "fixture_id": fixture_id, "id": fixture_id, "entity_type": "fixture"}, ttl=1800)
            wrapped = '<script type="application/json">' + json.dumps(payload, ensure_ascii=False) + "</script>" + _mcp_result_text(payload)
            parsed = _statshub_parse_page(wrapped, home, away)
            if parsed.get("lineups"):
                if isinstance(parsed["lineups"], dict):
                    parsed["lineups"]["source"] = "StatsHub MCP"
                    for side in ("home", "away"):
                        if isinstance(parsed["lineups"].get(side), dict):
                            parsed["lineups"][side]["source"] = "StatsHub MCP"
                result["lineups"] = parsed["lineups"]
                result["sources"].append("alineaciones StatsHub MCP" if parsed["lineups"].get("confirmed") else "alineación prevista StatsHub MCP")
            if parsed.get("injuries"):
                result["injuries"] = parsed["injuries"]
                result["sources"].append("bajas StatsHub MCP")
            if not result.get("fixtureUrl"):
                match = re.search(r"https://www\.statshub\.com/fixture/[^\s\"')]+", _mcp_result_text(payload))
                if match:
                    result["fixtureUrl"] = match.group(0)
        except Exception:
            pass
    injuries = result.get("injuries") or _empty_injuries()
    has_injuries = bool(injuries.get("home") or injuries.get("away") or injuries.get("homeDoubtful") or injuries.get("awayDoubtful"))
    if news_tool and not has_injuries:
        details = {"home": [], "away": []}
        for side, team in (("home", home), ("away", away)):
            try:
                payload = await _statshub_call_tool(news_tool, {
                    "team": team, "query": team, "date": day, "entity_type": "team"}, ttl=3 * 3600)
                details[side] = _extract_injury_details(payload, "StatsHub MCP")
            except Exception:
                pass
        if details["home"] or details["away"]:
            holder = {"injuries": injuries}
            _merge_injuries(holder, _injuries_from_details(details["home"], details["away"]))
            result["injuries"] = holder["injuries"]
            if "bajas StatsHub MCP" not in result["sources"]:
                result["sources"].append("bajas StatsHub MCP")
    if result.get("lineups") or result.get("injuries"):
        cache_set(cache_key, result)
        return result
    return None


def _statshub_parse_page(text, home, away):
    raw = html.unescape(text or "").replace("\\/", "/").replace("\\u0026", "&").replace("&quot;", '"')
    lower = raw.lower()
    parsed = {"confirmed": False, "predicted": "predicted lineup" in lower or "predictedlineup" in lower,
              "home": None, "away": None, "source": "StatsHub"}
    details = {"home": [], "away": []}

    def ensure_side(side):
        if not parsed[side]:
            parsed[side] = {"formation": None, "starters": 0, "substitutes": 0,
                            "attackScore": None, "source": "StatsHub", "predicted": True}
        return parsed[side]

    def side_from_path(path):
        if "home" in path:
            return "home"
        if "away" in path:
            return "away"
        return None

    def walk(node, path=""):
        if isinstance(node, dict):
            lowered = {str(k).lower(): v for k, v in node.items()}
            side = side_from_path(path)
            for candidate in ("home", "away"):
                formation = lowered.get(candidate + "formation") or lowered.get(candidate + "teamformation")
                if formation:
                    item = ensure_side(candidate)
                    item["formation"] = formation
                    item["attackScore"] = _formation_attack_score(formation)
            if side and lowered.get("formation"):
                item = ensure_side(side)
                item["formation"] = lowered["formation"]
                item["attackScore"] = _formation_attack_score(lowered["formation"])
            if lowered.get("confirmed") is True and "lineup" in path:
                parsed["confirmed"] = True
                parsed["predicted"] = False
            for key, value in node.items():
                lk = str(key).lower()
                new_path = path + "/" + lk
                value_side = side_from_path(new_path) or side
                if isinstance(value, list):
                    if value_side and any(word in lk for word in ("predictedlineup", "lineup", "starters", "startingxi")):
                        players = [p for p in value if isinstance(p, dict)]
                        starters = [p for p in players if not p.get("substitute") and p.get("isStarter") is not False]
                        item = ensure_side(value_side)
                        item["starters"] = max(item["starters"], min(11, len(starters) if starters else len(players)))
                        if "predicted" in lk:
                            parsed["predicted"] = True
                    if any(word in lk for word in ("missing", "injur", "suspend", "absent", "unavailable")):
                        for entry in value:
                            detail = _missing_detail(entry, "StatsHub")
                            if detail and value_side:
                                details[value_side].append(detail)
                walk(value, new_path)
        elif isinstance(node, list):
            for entry in node:
                walk(entry, path)

    for blob in _statshub_json_blobs(raw):
        walk(blob)

    for side in ("home", "away"):
        match = re.search(r'"' + side + r'(?:Team)?Formation"\s*:\s*"([3-5](?:-[1-5]){2,3})"', raw, re.I)
        if match:
            item = ensure_side(side)
            item["formation"] = match.group(1)
            item["attackScore"] = _formation_attack_score(match.group(1))
    if not (parsed["home"] and parsed["home"].get("formation")) or not (parsed["away"] and parsed["away"].get("formation")):
        formations = []
        for marker in ("predicted lineup", "predictedlineup", "lineups", "lineup"):
            pos = lower.find(marker)
            if pos >= 0:
                formations = re.findall(r"\b[3-5](?:-[1-5]){2,3}\b", raw[pos:pos + 6000])
                if formations:
                    break
        unique = []
        for formation in formations:
            if formation not in unique:
                unique.append(formation)
        if len(unique) >= 2:
            for side, formation in zip(("home", "away"), unique[:2]):
                item = ensure_side(side)
                if not item.get("formation"):
                    item["formation"] = formation
                    item["attackScore"] = _formation_attack_score(formation)
    for side in ("home", "away"):
        if parsed[side] and parsed[side].get("formation") and parsed[side]["starters"] < 11 and parsed["predicted"]:
            parsed[side]["starters"] = 11
        if parsed[side] and not parsed[side].get("formation") and parsed[side]["starters"] < 11:
            parsed[side] = None

    if not details["home"] and not details["away"]:
        home_name, away_name = str(home).lower(), str(away).lower()
        pattern = re.compile(r'"(?:name|playerName)"\s*:\s*"([^"]{3,60})"(.{0,350}?)"(?:status|reason|type|cause)"\s*:\s*"([^"]*(?:injur|missing|suspend|doubt|unavailable)[^"]*)"', re.I | re.S)
        for match in pattern.finditer(raw):
            before = lower[max(0, match.start() - 1500):match.start()]
            side = "home" if before.rfind(home_name) > before.rfind(away_name) else "away"
            if before.rfind(home_name) < 0 and before.rfind(away_name) < 0:
                continue
            details[side].append({"name": match.group(1), "reason": match.group(3),
                                  "doubtful": "doubt" in match.group(3).lower(), "source": "StatsHub"})

    result = {"lineups": None, "injuries": None, "sources": []}
    if parsed["home"] or parsed["away"]:
        parsed["confirmed"] = bool(parsed["confirmed"] and parsed["home"] and parsed["away"] and
                                   parsed["home"]["starters"] >= 11 and parsed["away"]["starters"] >= 11)
        parsed["predicted"] = not parsed["confirmed"]
        result["lineups"] = parsed
        result["sources"].append("alineaciones StatsHub" if parsed["confirmed"] else "alineación prevista StatsHub")
    if details["home"] or details["away"]:
        result["injuries"] = _injuries_from_details(details["home"], details["away"])
        result["sources"].append("bajas StatsHub")
    return result

async def statshub_context(home, away, day):
    mcp = None
    try:
        mcp = await statshub_mcp_context(home, away, day)
    except Exception:
        mcp = None
    if mcp and mcp.get("lineups") and mcp.get("injuries"):
        return mcp
    fixture_url = (mcp or {}).get("fixtureUrl")
    if not fixture_url:
        for team in (home, away):
            _url, text, _slug = await _statshub_team_page(team)
            if text:
                fixture_url = _statshub_fixture_link(text, home, away)
                if fixture_url:
                    break
    web = None
    if fixture_url:
        fixture_id = fixture_url.rstrip("/").split("/")[-1]
        text = await _cached_public("statshub-fixture:v22:" + fixture_id, 1800, fixture_url, False, "https://www.statshub.com/")
        if text:
            web = _statshub_parse_page(text, home, away)
            web["fixtureUrl"] = fixture_url
            if not (web["lineups"] or web["injuries"]):
                web = None
    return _merge_statshub_context(mcp, web)

@app.get("/api/model-context")
async def model_context(request: Request, league: str, home: str, away: str, date: str = ""):
    require_auth(request)
    out = {"supported": False, "fixtureId": None, "sofascoreEventId": None, "statshubFixtureUrl": None,
           "referee": None, "refereeProfile": None,
           "lineups": {"confirmed": False, "predicted": False, "home": None, "away": None, "source": None},
           "injuries": _empty_injuries(),
           "predictions": None, "sources": []}
    day = str(date or "")[:10]
    if not day:
        day = datetime.datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d")
    try:
        statshub_first = await statshub_context(home, away, day)
        if statshub_first:
            out["supported"] = True
            out["statshubFixtureUrl"] = statshub_first.get("fixtureUrl")
            _merge_lineups(out, statshub_first.get("lineups"))
            _merge_injuries(out, statshub_first.get("injuries"))
            for source in statshub_first.get("sources") or []:
                _add_source(out, source)
    except Exception:
        pass
    try:
        sofa = await sofascore_context(home, away, day)
        if sofa:
            out["supported"] = True
            out["sofascoreEventId"] = sofa.get("eventId")
            out["referee"] = sofa.get("referee") or out["referee"]
            _merge_lineups(out, sofa.get("lineups"))
            _merge_injuries(out, sofa.get("injuries"))
            for source in sofa.get("sources") or []:
                _add_source(out, source)
    except Exception:
        pass
    fixture = None
    if KEYS.get("apiFootball"):
        try:
            res = await cached_fetch("model-fixtures:v22:" + day, 6 * 3600, 0, "apiFootball",
                "https://v3.football.api-sports.io/fixtures",
                {"x-apisports-key": KEYS["apiFootball"]}, {"date": day, "timezone": "Europe/Madrid"})
            rows = ((res.get("data") or {}).get("response") or [])
            best, best_score = None, 0.0
            for row in rows:
                teams = row.get("teams") or {}
                home_name = (teams.get("home") or {}).get("name") or ""
                away_name = (teams.get("away") or {}).get("name") or ""
                score = (_team_match_score(home, home_name) + _team_match_score(away, away_name)) / 2.0
                if score > best_score:
                    best, best_score = row, score
            if best and best_score >= 0.62:
                fixture = best
        except Exception:
            fixture = None
    if fixture:
        fixture_info = fixture.get("fixture") or {}
        teams = fixture.get("teams") or {}
        home_team = teams.get("home") or {}
        away_team = teams.get("away") or {}
        out["supported"] = True
        out["fixtureId"] = fixture_info.get("id")
        out["referee"] = fixture_info.get("referee") or out["referee"]
        out["kickoff"] = fixture_info.get("date")
        out["sources"].append("API-Football")
        fixture_id = out["fixtureId"]
        kickoff = None
        try:
            kickoff = datetime.datetime.fromisoformat(str(fixture_info.get("date") or "").replace("Z", "+00:00"))
        except Exception:
            kickoff = None
        now = datetime.datetime.now(datetime.timezone.utc)
        if fixture_id and kickoff and kickoff <= now + datetime.timedelta(hours=3):
            try:
                res = await cached_fetch("model-lineups:v22:" + str(fixture_id), 600, 0, "apiFootball",
                    "https://v3.football.api-sports.io/fixtures/lineups",
                    {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": fixture_id})
                rows = ((res.get("data") or {}).get("response") or [])
                parsed = {"confirmed": False, "predicted": False, "home": None, "away": None, "source": "API-Football"}
                for row in rows:
                    team = row.get("team") or {}
                    item = {"formation": row.get("formation"),
                            "starters": len(row.get("startXI") or []),
                            "substitutes": len(row.get("substitutes") or []),
                            "attackScore": _formation_attack_score(row.get("formation")),
                            "source": "API-Football", "predicted": False}
                    if team.get("id") == home_team.get("id") or _team_match_score(home, team.get("name") or "") >= 0.62:
                        parsed["home"] = item
                    elif team.get("id") == away_team.get("id") or _team_match_score(away, team.get("name") or "") >= 0.62:
                        parsed["away"] = item
                parsed["confirmed"] = bool(parsed["home"] and parsed["away"] and parsed["home"]["starters"] >= 11 and parsed["away"]["starters"] >= 11)
                _merge_lineups(out, parsed)
                if parsed["confirmed"]:
                    _add_source(out, "alineaciones API-Football")
            except Exception:
                pass
        if fixture_id:
            try:
                res = await cached_fetch("model-injuries:v22:" + str(fixture_id), 6 * 3600, 0, "apiFootball",
                    "https://v3.football.api-sports.io/injuries",
                    {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": fixture_id})
                rows = ((res.get("data") or {}).get("response") or [])
                details = {"home": [], "away": []}
                for row in rows:
                    team = row.get("team") or {}
                    player = row.get("player") or {}
                    reason_text = " ".join(str(player.get(k) or "") for k in ("reason", "type")).lower()
                    detail = {"name": player.get("name") or "", "reason": player.get("reason") or player.get("type") or "",
                              "doubtful": "question" in reason_text or "doubt" in reason_text, "source": "API-Football"}
                    if team.get("id") == home_team.get("id") or _team_match_score(home, team.get("name") or "") >= 0.62:
                        details["home"].append(detail)
                    elif team.get("id") == away_team.get("id") or _team_match_score(away, team.get("name") or "") >= 0.62:
                        details["away"].append(detail)
                _merge_injuries(out, _injuries_from_details(details["home"], details["away"]))
                if rows:
                    _add_source(out, "bajas API-Football")
            except Exception:
                pass
            try:
                res = await cached_fetch("predictions:" + str(fixture_id), 12 * 3600, 0, "apiFootball",
                    "https://v3.football.api-sports.io/predictions",
                    {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": fixture_id})
                rows = ((res.get("data") or {}).get("response") or [])
                if rows:
                    pred = (rows[0].get("predictions") or {})
                    percent = pred.get("percent") or {}
                    out["predictions"] = {
                        "home": _pct_value(percent.get("home")),
                        "draw": _pct_value(percent.get("draw")),
                        "away": _pct_value(percent.get("away")),
                        "underOver": pred.get("under_over"),
                        "advice": pred.get("advice"),
                    }
                    _add_source(out, "predicción API-Football")
            except Exception:
                pass
    injuries_total = int((out.get("injuries") or {}).get("home") or 0) + int((out.get("injuries") or {}).get("away") or 0)
    if (not (out.get("lineups") or {}).get("home") and not (out.get("lineups") or {}).get("away")) or injuries_total == 0:
        try:
            statshub = await statshub_context(home, away, day)
            if statshub:
                out["supported"] = True
                out["statshubFixtureUrl"] = statshub.get("fixtureUrl")
                _merge_lineups(out, statshub.get("lineups"))
                _merge_injuries(out, statshub.get("injuries"))
                for source in statshub.get("sources") or []:
                    _add_source(out, source)
        except Exception:
            pass
    cfg = AUTO_STATS_LEAGUES.get(league) or {}
    if out.get("referee") and cfg.get("csv"):
        try:
            rows = await get_csv_rows(cfg["csv"])
            profile = referee_profile(rows, out["referee"])
            if profile:
                out["refereeProfile"] = profile
                out["supported"] = True
                _add_source(out, "histórico árbitro")
        except Exception:
            pass
    return {"source": "api" if out["supported"] else "none", "data": out}


def _parse_result_date(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return datetime.date.fromisoformat(text[:10])
    except Exception:
        pass
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y/%m/%d"):
        try:
            return datetime.datetime.strptime(text[:10], fmt).date()
        except Exception:
            continue
    return None

def _num_or_none(value):
    try:
        if value is None or value == "":
            return None
        number = float(str(value).replace("%", ""))
        return int(number) if number.is_integer() else number
    except Exception:
        return None

def _team_match_score(target, candidate):
    wanted, cand = norm_team(target), norm_team(candidate)
    if not wanted or not cand:
        return 0
    if wanted == cand:
        return 1
    wt, ct = set(wanted.split()), set(cand.split())
    overlap = len(wt & ct) / max(1, min(len(wt), len(ct)))
    score = max(overlap, difflib.SequenceMatcher(None, wanted, cand).ratio())
    if wanted in cand or cand in wanted:
        score = max(score, 0.9)
    return score

def _result_candidate_score(home, away, cand, target_date):
    hs = _team_match_score(home, cand.get("home"))
    aws = _team_match_score(away, cand.get("away"))
    if hs < 0.62 or aws < 0.62:
        return -1
    score = (hs + aws) / 2
    cand_date = _parse_result_date(cand.get("date"))
    if target_date and cand_date:
        diff = abs((cand_date - target_date).days)
        if diff > 1:
            return -1
        score -= diff * 0.03
    return score

def _csv_result_candidate(row, source):
    hg, ag = _num_or_none(row.get("FTHG")), _num_or_none(row.get("FTAG"))
    hc, ac = _num_or_none(row.get("HC")), _num_or_none(row.get("AC"))
    hy, ay = _num_or_none(row.get("HY")), _num_or_none(row.get("AY"))
    hr, ar = _num_or_none(row.get("HR")), _num_or_none(row.get("AR"))
    corners = hc + ac if hc is not None and ac is not None else None
    cards = hy + ay + (hr or 0) + (ar or 0) if hy is not None and ay is not None else None
    cards_points = 10 * (hy + ay) + 25 * ((hr or 0) + (ar or 0)) if hy is not None and ay is not None else None
    return {
        "found": True, "finished": hg is not None and ag is not None, "status": "FT" if hg is not None and ag is not None else "",
        "home": row.get("HomeTeam"), "away": row.get("AwayTeam"), "date": row.get("Date"),
        "homeGoals": hg, "awayGoals": ag, "corners": corners, "cards": cards, "cardsPoints": cards_points,
        "source": source,
    }

@app.get("/api/pick-result")
async def pick_result(request: Request, league: str = "", home: str = "", away: str = "", date: str = "", stats: int = 0):
    require_auth(request)
    home, away = home.strip(), away.strip()
    if len(home) < 2 or len(away) < 2 or len(home) > 80 or len(away) > 80:
        raise HTTPException(status_code=400, detail="Equipos no permitidos")
    if league and league not in LEAGUES and league not in AUTO_STATS_LEAGUES:
        raise HTTPException(status_code=400, detail="Liga no permitida")
    target_date = _parse_result_date(date)
    cfg = AUTO_STATS_LEAGUES.get(league) or {}
    candidates = []

    def best_candidate():
        scored = []
        for c in candidates:
            score = _result_candidate_score(home, away, c, target_date)
            if stats and c.get("corners") is not None and c.get("cards") is not None:
                score += 0.02
            elif stats and c.get("fixtureId"):
                score += 0.01
            scored.append((score, c))
        scored = [(score, c) for score, c in scored if score >= 0.68]
        if not scored:
            return None
        return max(scored, key=lambda x: x[0])[1]

    async def load_csv(force=False):
        rows = []
        source = "resultados CSV"
        if cfg.get("csv"):
            rows = await get_csv_rows(cfg["csv"], force=force)
        elif cfg.get("extraCsv"):
            rows = await get_extra_csv_rows(cfg["extraCsv"], force=force)
            source = "resultados CSV extra"
        return [_csv_result_candidate(r, source) for r in rows or []]

    if cfg.get("csv") or cfg.get("extraCsv"):
        candidates.extend(await load_csv(False))
        best = best_candidate()
        today = datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()
        if (not best or not best.get("finished")) and target_date and abs((today - target_date).days) <= 4:
            fresh = await load_csv(True)
            if fresh:
                candidates = [c for c in candidates if not str(c.get("source", "")).startswith("resultados CSV")] + fresh

    best = best_candidate()
    if cfg.get("footballData") and KEYS.get("footballData") and (not best or not best.get("finished")):
        try:
            res = await cached_fetch("result-fd:" + cfg["footballData"], 1800, 0, "footballData",
                "https://api.football-data.org/v4/competitions/" + cfg["footballData"] + "/matches",
                {"X-Auth-Token": KEYS["footballData"]}, {"status": "FINISHED"})
            for m in ((res.get("data") or {}).get("matches") or []):
                score = m.get("score") or {}
                full = score.get("regularTime") or score.get("fullTime") or {}
                candidates.append({
                    "found": True, "finished": True, "status": m.get("status") or "FINISHED",
                    "home": (m.get("homeTeam") or {}).get("name"), "away": (m.get("awayTeam") or {}).get("name"),
                    "date": m.get("utcDate"), "homeGoals": full.get("home"), "awayGoals": full.get("away"),
                    "corners": None, "cards": None, "cardsPoints": None, "source": "football-data",
                })
        except Exception:
            pass

    best = best_candidate()
    needs_stats = bool(stats and best and best.get("finished") and (best.get("corners") is None or best.get("cards") is None))
    if KEYS.get("apiFootball") and (not best or not best.get("finished") or needs_stats):
        try:
            day = (target_date or datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()).isoformat()
            today = datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()
            ttl = 1800 if target_date and abs((today - target_date).days) <= 2 else 7 * 24 * 3600
            res = await cached_fetch("result-apifootball:" + day, ttl, 0, "apiFootball",
                "https://v3.football.api-sports.io/fixtures",
                {"x-apisports-key": KEYS["apiFootball"]}, {"date": day, "timezone": "Europe/Madrid"})
            data = res.get("data") or {}
            if not api_errors(data):
                for item in data.get("response") or []:
                    fixture = item.get("fixture") or {}
                    status_short = ((fixture.get("status") or {}).get("short") or "")
                    full = ((item.get("score") or {}).get("fulltime") or {})
                    goals = item.get("goals") or {}
                    candidates.append({
                        "found": True, "finished": status_short in {"FT", "AET", "PEN"}, "status": status_short,
                        "home": ((item.get("teams") or {}).get("home") or {}).get("name"),
                        "away": ((item.get("teams") or {}).get("away") or {}).get("name"),
                        "date": fixture.get("date"),
                        "homeGoals": full.get("home") if full.get("home") is not None else goals.get("home"),
                        "awayGoals": full.get("away") if full.get("away") is not None else goals.get("away"),
                        "corners": None, "cards": None, "cardsPoints": None,
                        "fixtureId": fixture.get("id"), "source": "API-Football",
                    })
        except Exception:
            pass

    best = best_candidate()
    if stats and best and best.get("finished") and best.get("fixtureId") and (best.get("corners") is None or best.get("cards") is None):
        try:
            res = await cached_fetch("result-apifootball-stats:" + str(best["fixtureId"]), 12 * 3600, 0, "apiFootball",
                "https://v3.football.api-sports.io/fixtures/statistics",
                {"x-apisports-key": KEYS["apiFootball"]}, {"fixture": best["fixtureId"]})
            totals = {"Corner Kicks": 0, "Yellow Cards": 0, "Red Cards": 0}
            seen = set()
            for team_stats in ((res.get("data") or {}).get("response") or []):
                for stat in team_stats.get("statistics") or []:
                    if stat.get("type") in totals:
                        value = _num_or_none(stat.get("value"))
                        if value is not None:
                            totals[stat["type"]] += value
                            seen.add(stat["type"])
            if "Corner Kicks" in seen:
                best["corners"] = totals["Corner Kicks"]
            if "Yellow Cards" in seen:
                best["cards"] = totals["Yellow Cards"] + totals["Red Cards"]
                best["cardsPoints"] = 10 * totals["Yellow Cards"] + 25 * totals["Red Cards"]
            if seen:
                best["source"] = str(best.get("source") or "") + " + estadísticas"
        except Exception:
            pass

    if not best:
        return {"source": "none", "data": {"found": False, "finished": False, "reason": "Resultado no encontrado todavía"}}
    return {"source": "api", "data": best}



# --- V29: alertas y escaneos programados en todas las ligas ---
# El escaneo corre en el servidor (no en el navegador): revisa cuotas 1X2 solo
# como referencia, comprueba mercados sin 1X2 en los partidos candidatos y
# guarda alertas nuevas sin repetir la misma salvo mejora clara de cuota.
SCAN_GROUPS_SERVER = {'principales': ['soccer_spain_la_liga', 'soccer_spain_segunda_division', 'soccer_epl', 'soccer_italy_serie_a', 'soccer_germany_bundesliga', 'soccer_france_ligue_one', 'soccer_netherlands_eredivisie', 'soccer_portugal_primeira_liga', 'soccer_uefa_champs_league', 'soccer_uefa_europa_league', 'soccer_uefa_europa_conference_league', 'soccer_efl_champ'], 'europa': ['soccer_spain_la_liga', 'soccer_spain_segunda_division', 'soccer_spain_copa_del_rey', 'soccer_epl', 'soccer_efl_champ', 'soccer_england_league1', 'soccer_england_league2', 'soccer_fa_cup', 'soccer_england_efl_cup', 'soccer_england_efl_trophy', 'soccer_italy_serie_a', 'soccer_italy_serie_b', 'soccer_italy_coppa_italia', 'soccer_germany_bundesliga', 'soccer_germany_bundesliga2', 'soccer_germany_dfb_pokal', 'soccer_germany_liga3', 'soccer_germany_bundesliga_women', 'soccer_france_ligue_one', 'soccer_france_ligue_two', 'soccer_france_coupe_de_france', 'soccer_netherlands_eredivisie', 'soccer_portugal_primeira_liga', 'soccer_belgium_first_div', 'soccer_spl', 'soccer_austria_bundesliga', 'soccer_switzerland_superleague', 'soccer_turkey_super_league', 'soccer_greece_super_league', 'soccer_poland_ekstraklasa', 'soccer_denmark_superliga', 'soccer_norway_eliteserien', 'soccer_sweden_allsvenskan', 'soccer_sweden_superettan', 'soccer_finland_veikkausliiga', 'soccer_league_of_ireland', 'soccer_russia_premier_league', 'soccer_uefa_champs_league', 'soccer_uefa_europa_league', 'soccer_uefa_europa_conference_league', 'soccer_uefa_nations_league', 'soccer_uefa_champs_league_qualification', 'soccer_uefa_champs_league_women', 'soccer_uefa_european_championship', 'soccer_uefa_euro_qualification', 'soccer_fifa_world_cup_qualifiers_europe'], 'todo': ['soccer_spain_la_liga', 'soccer_spain_segunda_division', 'soccer_spain_copa_del_rey', 'soccer_epl', 'soccer_efl_champ', 'soccer_england_league1', 'soccer_england_league2', 'soccer_fa_cup', 'soccer_england_efl_cup', 'soccer_england_efl_trophy', 'soccer_italy_serie_a', 'soccer_italy_serie_b', 'soccer_italy_coppa_italia', 'soccer_germany_bundesliga', 'soccer_germany_bundesliga2', 'soccer_germany_dfb_pokal', 'soccer_germany_liga3', 'soccer_germany_bundesliga_women', 'soccer_france_ligue_one', 'soccer_france_ligue_two', 'soccer_france_coupe_de_france', 'soccer_netherlands_eredivisie', 'soccer_portugal_primeira_liga', 'soccer_belgium_first_div', 'soccer_spl', 'soccer_austria_bundesliga', 'soccer_switzerland_superleague', 'soccer_turkey_super_league', 'soccer_greece_super_league', 'soccer_poland_ekstraklasa', 'soccer_denmark_superliga', 'soccer_norway_eliteserien', 'soccer_sweden_allsvenskan', 'soccer_sweden_superettan', 'soccer_finland_veikkausliiga', 'soccer_league_of_ireland', 'soccer_russia_premier_league', 'soccer_uefa_champs_league', 'soccer_uefa_europa_league', 'soccer_uefa_europa_conference_league', 'soccer_uefa_nations_league', 'soccer_uefa_champs_league_qualification', 'soccer_uefa_champs_league_women', 'soccer_uefa_european_championship', 'soccer_uefa_euro_qualification', 'soccer_fifa_world_cup_qualifiers_europe', 'soccer_usa_mls', 'soccer_mexico_ligamx', 'soccer_brazil_campeonato', 'soccer_brazil_serie_b', 'soccer_argentina_primera_division', 'soccer_chile_campeonato', 'soccer_conmebol_copa_libertadores', 'soccer_conmebol_copa_sudamericana', 'soccer_japan_j_league', 'soccer_korea_kleague1', 'soccer_australia_aleague', 'soccer_saudi_arabia_pro_league', 'soccer_china_superleague', 'soccer_africa_cup_of_nations', 'soccer_fifa_world_cup', 'soccer_fifa_world_cup_qualifiers_south_america', 'soccer_fifa_world_cup_womens', 'soccer_fifa_club_world_cup', 'soccer_concacaf_gold_cup', 'soccer_concacaf_leagues_cup', 'soccer_conmebol_copa_america']}
SPAIN_BOOKS_SERVER = {"sport888", "betsson", "williamhill", "winamax_es", "betclic_es", "marca", "bet365_es"}
LEAGUE_PRIORITY_SERVER = {
    "soccer_spain_la_liga": 12, "soccer_epl": 11, "soccer_italy_serie_a": 10,
    "soccer_germany_bundesliga": 10, "soccer_france_ligue_one": 9,
    "soccer_uefa_champs_league": 12, "soccer_uefa_europa_league": 9,
    "soccer_spain_segunda_division": 9, "soccer_netherlands_eredivisie": 8,
    "soccer_portugal_primeira_liga": 8, "soccer_efl_champ": 7,
}
PRINCIPALES_SERVER = set(SCAN_GROUPS_SERVER["principales"])
EXTRA_SCAN_GROUPS = {"europa": list(EXTRA_LEAGUES), "todo": list(EXTRA_LEAGUES)}

async def _scan_plan(group="todo", limit=18):
    """V30: elige ligas con partidos en 48 h usando el catálogo real activo.

    Antes solo se miraba una lista fija de 67 ligas y se contaban como
    revisadas las extra desactivadas. Ahora el preflight gratuito /events
    comprueba también cualquier liga de fútbol activa que devuelva la API,
    y solo se pagan cuotas de las mejores con partidos próximos.
    """
    group = group if group in SCAN_GROUPS_SERVER else "todo"
    base = list(SCAN_GROUPS_SERVER.get(group) or [])
    sports_by_key = {}
    try:
        sports = await cached_fetch("odds-sports:v8", 6 * 3600, 0, "oddsApi",
            "https://api.the-odds-api.com/v4/sports", {}, {"apiKey": KEYS["oddsApi"]}, cost=0)
        for x in sports.get("data") or []:
            if isinstance(x, dict) and x.get("key") and x.get("active") is not False:
                sports_by_key[str(x["key"])] = x
    except Exception:
        sports_by_key = {}
    if sports_by_key:
        active_base = [k for k in base if k in sports_by_key]
        inactive = len(base) - len(active_base)
    else:
        active_base, inactive = base, 0
    dynamic = []
    if group == "todo" and sports_by_key:
        banned = ("women", "futsal", "esports", "virtual", "winner")
        dynamic = [k for k in sports_by_key
                   if k not in base and _valid_soccer_league_key(k)
                   and not any(b in k for b in banned)]
    keys = list(dict.fromkeys(active_base + dynamic))
    semaphore = asyncio.Semaphore(8)
    async def check(key):
        if cache_get("odds:v30:" + key, 7200):
            return key, None, False
        async with semaphore:
            events = await _odds_events_window(key, 48)
        if events is None:
            return key, None, True
        return key, len(events), False
    results = await asyncio.gather(*(check(k) for k in keys)) if keys else []
    with_events, errors, no_events = [], [], 0
    for key, count, error in results:
        label = LEAGUES.get(key) or str((sports_by_key.get(key) or {}).get("title") or key)
        if error:
            errors.append(label)
            continue
        if count == 0:
            no_events += 1
            continue
        score = LEAGUE_PRIORITY_SERVER.get(key, 6 if key in LEAGUES else 0) + min(count or 4, 12) * 0.35
        with_events.append({"key": key, "label": label, "events": count,
                            "score": round(score, 2), "dynamic": key not in LEAGUES})
    with_events.sort(key=lambda x: -x["score"])
    remaining_real = _quota_real("oddsApi").get("remaining")
    effective_limit = max(1, min(int(limit or 18), 30))
    if remaining_real is not None:
        if remaining_real < 30:
            effective_limit = min(effective_limit, 4)
        elif remaining_real < 80:
            effective_limit = min(effective_limit, 8)
    quota_exhausted = remaining_real is not None and remaining_real <= 0
    selected = [] if quota_exhausted else with_events[:effective_limit]
    extra_enabled = KEYS.get("footballOdds") != "demo"
    return {"group": group, "selected": selected, "checked": len(keys),
            "knownChecked": len(active_base), "dynamicChecked": len(dynamic),
            "inactive": inactive, "withEvents": len(with_events),
            "noEvents": no_events, "errors": errors[:12],
            "errorCount": len(errors),
            "skippedQuota": max(0, len(with_events) - len(selected)),
            "quotaExhausted": quota_exhausted,
            "remainingReal": remaining_real,
            "extraEnabled": extra_enabled,
            "extraDisabled": 0 if extra_enabled else len(EXTRA_LEAGUES)}

@app.get("/api/scan-plan")
async def scan_plan(request: Request, group: str = "todo", limit: int = 18):
    require_auth(request)
    return {"source": "api", "age_seconds": 0, "data": await _scan_plan(group, limit)}
_SCAN_LOCK = asyncio.Lock()
_SCAN_TASK = None
_SCHEDULER_TASK = None
_SCAN_STATE = {"running": False, "trigger": None, "message": "Sin escaneo en curso",
               "startedAt": None, "finishedAt": None, "progress": None}


class _InternalRequest:
    def __init__(self):
        self.headers = {"x-app-password": APP_PASSWORD}


def _madrid_now():
    return datetime.datetime.now(ZoneInfo("Europe/Madrid"))


def _iso_now():
    return _madrid_now().isoformat(timespec="seconds")


def _parse_dt(value):
    try:
        dt = datetime.datetime.fromisoformat(str(value or "").replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt
    except Exception:
        return None


def _num(value):
    try:
        if value is None or value == "":
            return None
        out = float(value)
        return out if math.isfinite(out) else None
    except Exception:
        return None


def _clamp(value, low, high):
    return max(low, min(high, value))


def _ceil_cent(value):
    return math.ceil((value - 1e-9) * 100) / 100.0


def _book_group(key):
    key = str(key or "")
    if key.startswith("unibet"):
        return "unibet"
    if key.startswith("winamax"):
        return "winamax"
    if key.startswith("sport888"):
        return "sport888"
    if key.startswith("betclic"):
        return "betclic"
    return key


def _offer_sort_key(offer):
    priority = 0 if offer.get("key") in SPAIN_BOOKS_SERVER else 1 if offer.get("key") == "betfair_ex_eu" else 2
    return (-float(offer.get("effective") or 0), priority)


def _poisson_pmf(lam, max_n=12):
    lam = max(0.01, float(lam or 0.01))
    out = [math.exp(-lam)]
    for i in range(1, max_n + 1):
        out.append(out[-1] * lam / i)
    return out


def _poisson_over(lam, line):
    pmf = _poisson_pmf(lam, 30)
    under = sum(pmf[: int(math.floor(line)) + 1])
    return _clamp(1 - under, 0, 1)


def _nb_over(lam, line, r):
    if not lam or lam <= 0 or not r or r <= 0:
        return _poisson_over(lam, line)
    p = r / (r + lam)
    pmf = p ** r
    under = pmf
    for k in range(1, int(math.floor(line)) + 1):
        pmf *= ((k - 1 + r) / k) * (lam / (r + lam))
        under += pmf
    return _clamp(1 - under, 0, 1)


def _normal_cdf(z):
    t = 1 / (1 + 0.2316419 * abs(z))
    d = 0.3989423 * math.exp(-z * z / 2)
    prob = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))))
    return 1 - prob if z > 0 else prob


def _league_goal_prior(key):
    key = key or ""
    if "bundesliga" in key and "women" not in key:
        return 3.05
    if "netherlands" in key or "usa_mls" in key:
        return 3.0
    if key == "soccer_epl":
        return 2.85
    if "segunda" in key or "greece" in key:
        return 2.35
    if "serie_b" in key or "ligue_two" in key:
        return 2.45
    if "portugal" in key:
        return 2.55
    return 2.65


def _fit_lambdas(p_home, p_draw, p_away, prior):
    best = None

    def search(h_min, h_max, a_min, a_max, step):
        nonlocal best
        lh = h_min
        while lh <= h_max + 1e-9:
            ph = _poisson_pmf(lh, 12)
            la = a_min
            while la <= a_max + 1e-9:
                pa = _poisson_pmf(la, 12)
                cum, cum_a, home, draw = [], 0.0, 0.0, 0.0
                for i in range(13):
                    cum_a += pa[i]
                    cum.append(cum_a)
                for h in range(13):
                    draw += ph[h] * pa[h]
                    if h > 0:
                        home += ph[h] * cum[h - 1]
                away = max(0.0, 1 - home - draw)
                err = (home - p_home) ** 2 + (draw - p_draw) ** 2 + (away - p_away) ** 2 + 0.003 * ((lh + la) - prior) ** 2
                if best is None or err < best["err"]:
                    best = {"lh": lh, "la": la, "err": err, "home": home, "draw": draw, "away": away}
                la += step
            lh += step

    search(0.15, 3.6, 0.15, 3.6, 0.1)
    search(max(0.05, best["lh"] - 0.09), best["lh"] + 0.09,
           max(0.05, best["la"] - 0.09), best["la"] + 0.09, 0.02)
    return best


def _model_metrics_server(ev, fair_by_name, league_key):
    p_home = fair_by_name.get(ev.get("home_team"))
    p_draw = fair_by_name.get("Draw")
    p_away = fair_by_name.get(ev.get("away_team"))
    if p_home is None or p_draw is None or p_away is None:
        return None
    prior = _league_goal_prior(league_key)
    fit = _fit_lambdas(p_home, p_draw, p_away, prior)
    lh, la = fit["lh"], fit["la"]
    total, diff = lh + la, lh - la
    corners = _clamp(10.0 + 0.45 * (total - prior) + 0.35 * abs(diff), 8.2, 12.8)
    cards = _clamp(4.25 + 0.30 * abs(diff) - 0.10 * (total - prior), 3.4, 5.8)
    return {"home": p_home, "draw": p_draw, "away": p_away, "lh": lh, "la": la,
            "total": total, "cornersLambda": corners, "cardsLambda": cards,
            "over25": _poisson_over(total, 2.5),
            "btts": (1 - math.exp(-lh)) * (1 - math.exp(-la)),
            "corners95": _poisson_over(corners, 9.5),
            "cards45": _poisson_over(cards, 4.5)}


def _scheduler_defaults():
    return {"version": 35, "enabled": True, "times": ["09:30", "16:30"], "group": "todo",
            "deepLimit": 4, "minProb": 65, "minEdge": 3, "maxAlerts": 10,
            "onlySpain": True, "quotaGuard": 90, "catchUpHours": 3}


def _sanitize_scheduler_settings(raw):
    out = _scheduler_defaults()
    if isinstance(raw, dict):
        out.update({k: v for k, v in raw.items() if k in out})
    out["enabled"] = bool(out.get("enabled"))
    times = []
    raw_times = out.get("times") or []
    if isinstance(raw_times, str):
        raw_times = re.split(r"[\s,;]+", raw_times)
    for value in raw_times:
        m = re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", str(value).strip())
        if m:
            item = "%02d:%02d" % (int(m.group(1)), int(m.group(2)))
            if item not in times:
                times.append(item)
    out["times"] = sorted(times)[:6] or ["09:30", "16:30"]
    if out.get("group") not in SCAN_GROUPS_SERVER:
        out["group"] = "todo"
    out["deepLimit"] = int(_clamp(_num(out.get("deepLimit")) or 4, 1, 8))
    out["minProb"] = _clamp(_num(out.get("minProb")) or 65, 50, 90)
    out["minEdge"] = _clamp(_num(out.get("minEdge")) if _num(out.get("minEdge")) is not None else 3, 0, 15)
    out["maxAlerts"] = int(_clamp(_num(out.get("maxAlerts")) or 10, 1, 25))
    out["onlySpain"] = bool(out.get("onlySpain"))
    out["quotaGuard"] = _clamp(_num(out.get("quotaGuard")) or 90, 50, 100)
    out["catchUpHours"] = _clamp(_num(out.get("catchUpHours")) or 3, 0.25, 12)
    out["version"] = int(_clamp(_num(out.get("version")) or 29, 1, 99))
    return out


def _scheduler_settings():
    try:
        conn = db()
        row = conn.execute("SELECT payload FROM scheduler_settings WHERE id=1").fetchone()
        conn.close()
        if row:
            raw = json.loads(row[0])
            settings = _sanitize_scheduler_settings(raw)
            # Migración V29: aunque en V23 quedara Principales guardado,
            # ahora el escaneo programado revisa todas las ligas.
            if not isinstance(raw, dict) or (_num(raw.get("version")) or 0) < 29:
                settings["group"] = "todo"
                settings["deepLimit"] = min(6, int(settings.get("deepLimit") or 6))
                settings["version"] = 29
                try:
                    _save_scheduler_settings(settings)
                except Exception:
                    pass
            return settings
    except Exception:
        pass
    return _scheduler_defaults()


def _save_scheduler_settings(settings):
    settings = _sanitize_scheduler_settings(settings)
    conn = db()
    conn.execute("INSERT INTO scheduler_settings(id, payload, updated) VALUES(1,?,?) "
                 "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, updated=excluded.updated",
                 (json.dumps(settings), time.time()))
    conn.commit(); conn.close()
    return settings


def _slot_datetime(day, hhmm):
    hour, minute = [int(x) for x in hhmm.split(":")]
    return datetime.datetime.combine(day, datetime.time(hour, minute), tzinfo=ZoneInfo("Europe/Madrid"))


def _next_scheduled_run(settings, now=None):
    if not settings.get("enabled"):
        return None
    now = now or _madrid_now()
    for offset in (0, 1):
        day = now.date() + datetime.timedelta(days=offset)
        for hhmm in settings.get("times") or []:
            slot = _slot_datetime(day, hhmm)
            if slot > now:
                return slot.isoformat(timespec="minutes")
    return None


def _scan_run_dict(row):
    if not row:
        return None
    keys = ["id", "slotKey", "trigger", "status", "startedAt", "finishedAt", "group",
            "leagues", "events", "candidates", "checked", "alertsNew", "alertsSeen",
            "errors", "message"]
    out = dict(zip(keys, row[:len(keys)]))
    try:
        out["detail"] = json.loads(row[len(keys)]) if len(row) > len(keys) and row[len(keys)] else {}
    except Exception:
        out["detail"] = {}
    return out


def _recent_scan_runs(limit=8):
    conn = db()
    rows = conn.execute(
        "SELECT id, slot_key, trigger_name, status, started_at, finished_at, group_name, leagues, events, "
        "candidates, checked, alerts_new, alerts_seen, errors, message, payload FROM scan_runs ORDER BY id DESC LIMIT ?",
        (int(limit),)).fetchall()
    conn.close()
    return [_scan_run_dict(r) for r in rows]


def _unread_alert_count():
    conn = db()
    row = conn.execute("SELECT COUNT(*) FROM alerts WHERE read_at IS NULL").fetchone()
    conn.close()
    return int(row[0] if row else 0)


def _recent_alerts(limit=50):
    conn = db()
    rows = conn.execute(
        "SELECT id, created_at, last_seen_at, read_at, payload FROM alerts ORDER BY id DESC LIMIT ?",
        (int(limit),)).fetchall()
    conn.close()
    out = []
    for alert_id, created_at, last_seen_at, read_at, payload in rows:
        try:
            item = json.loads(payload or "{}")
        except Exception:
            item = {}
        item.update({"alertId": alert_id, "createdAt": created_at,
                     "lastSeenAt": last_seen_at, "readAt": read_at, "unread": read_at is None})
        out.append(item)
    return out


def _estimated_scan_credits(settings):
    keys = SCAN_GROUPS_SERVER.get(settings.get("group") or "todo") or []
    base = len(keys)
    try:
        sports = cache_get("odds-sports:v8", 6 * 3600)
        active = {x.get("key") for x in ((sports or {}).get("data") or [])
                  if x and x.get("active") is not False}
        if active:
            base = len([k for k in keys if k in active])
    except Exception:
        pass
    return min(base, 24) + int(settings.get("deepLimit") or 6) * 5


def _scheduler_public_state():
    settings = _scheduler_settings()
    runs = _recent_scan_runs(8)
    estimate = _estimated_scan_credits(settings)
    return {
        "version": 29,
        "settings": settings,
        "nextRun": _next_scheduled_run(settings),
        "running": bool(_SCAN_STATE.get("running")),
        "scanState": dict(_SCAN_STATE),
        "lastRun": runs[0] if runs else None,
        "runs": runs,
        "alerts": _recent_alerts(50),
        "unread": _unread_alert_count(),
        "telegramConfigured": bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID),
        "webhookConfigured": bool(ALERT_WEBHOOK_URL),
        "cronConfigured": bool(CRON_SECRET),
        "oddsUsage": usage_count("oddsApi"),
        "oddsCap": CAPS["oddsApi"],
        "estimatedCreditsNoCache": estimate,
    }


def _analyse_h2h_event(ev, league_key):
    offers, books = {}, []
    for book in ev.get("bookmakers") or []:
        market = next((m for m in (book.get("markets") or []) if m.get("key") == "h2h"), None)
        if not market or len(market.get("outcomes") or []) < 2:
            continue
        prices = {}
        updated = _parse_dt(book.get("last_update"))
        updated_ms = int(updated.timestamp() * 1000) if updated else None
        for outcome in market.get("outcomes") or []:
            name, price = outcome.get("name"), _num(outcome.get("price"))
            if not name or not price or price <= 1:
                continue
            prices[name] = price
            exchange = book.get("key") in ("betfair_ex_eu", "matchbook")
            offers.setdefault(name, []).append({
                "price": price, "effective": 1 + (price - 1) * 0.98 if exchange else price,
                "book": book.get("title"), "key": book.get("key"),
                "group": _book_group(book.get("key")), "exchange": exchange,
                "updated": updated_ms,
            })
        if prices:
            books.append({"key": book.get("key"), "title": book.get("title"), "prices": prices,
                          "over": sum(1 / p for p in prices.values()), "updated": updated_ms})
    if not books:
        return None
    for lst in offers.values():
        lst.sort(key=_offer_sort_key)
    ref = None
    for wanted in ("pinnacle", "sbobet", "betfair_ex_eu", "matchbook"):
        ref = next((b for b in books if b.get("key") == wanted), None)
        if ref:
            break
    if not ref:
        ref = sorted(books, key=lambda b: b.get("over") or 99)[0]
    fair_by_name, lines = {}, []
    for name, lst in offers.items():
        ref_price = (ref.get("prices") or {}).get(name)
        fair = (1 / ref_price) / ref["over"] if ref_price and ref.get("over") else None
        if fair is not None:
            fair_by_name[name] = fair
        best_spain = next((o for o in lst if o.get("key") in SPAIN_BOOKS_SERVER), None)
        second_spain = next((o for o in lst if best_spain and o.get("key") in SPAIN_BOOKS_SERVER
                             and o.get("group") != best_spain.get("group")), None)
        betfair = next((o for o in lst if o.get("key") == "betfair_ex_eu"), None)
        edge = lambda o: fair * o["effective"] - 1 if fair is not None and o else None
        lines.append({"name": name, "fair": fair, "best": lst[0] if lst else None,
                      "bestSpain": best_spain, "secondSpain": second_spain, "betfair": betfair,
                      "spainEdge": edge(best_spain), "secondSpainEdge": edge(second_spain),
                      "betfairEdge": edge(betfair), "edge": edge(lst[0] if lst else None)})
    model = _model_metrics_server(ev, fair_by_name, league_key)
    return {"ev": ev, "leagueKey": league_key, "league": (EXTRA_LEAGUES.get(league_key) or {}).get("label") or LEAGUES.get(league_key, league_key),
            "ref": ref, "lines": lines, "fairByName": fair_by_name, "model": model}


def _candidate_score(item, now):
    ev = item.get("ev") or {}
    kickoff = _parse_dt(ev.get("commence_time"))
    if not ev.get("id") or not kickoff or str(item.get("leagueKey") or "").startswith("extra:"):
        return None
    now_utc = now.astimezone(datetime.timezone.utc)
    if kickoff < now_utc - datetime.timedelta(minutes=10) or kickoff > now_utc + datetime.timedelta(hours=36):
        return None
    hours = (kickoff - now_utc).total_seconds() / 3600
    score = (35 if kickoff.astimezone(ZoneInfo("Europe/Madrid")).date() == now.date() else 0)
    score += LEAGUE_PRIORITY_SERVER.get(item.get("leagueKey"), 0) + max(0, 12 - hours / 3)
    model = item.get("model") or {}
    for key in ("over25", "btts", "corners95", "cards45"):
        p = _num(model.get(key))
        if p is None:
            continue
        best_side = max(p, 1 - p)
        score += max(0, best_side - 0.58) * 35 + (1 if best_side >= 0.65 else 0)
    favourite = max([x.get("fair") or 0 for x in item.get("lines") or []] or [0])
    if favourite >= 0.65:
        score += 10
    elif favourite >= 0.60:
        score += 5
    disagreement = max([max(x.get("spainEdge") if x.get("spainEdge") is not None else -9,
                            x.get("betfairEdge") if x.get("betfairEdge") is not None else -9)
                        for x in item.get("lines") or []] or [-9])
    if disagreement > -9:
        score += min(max(disagreement, 0), 0.10) * 220
    if any(x.get("bestSpain") for x in item.get("lines") or []):
        score += 8
    elif any(x.get("betfair") for x in item.get("lines") or []):
        score += 4
    return score


def _select_scan_candidates(items, limit, now):
    scored = []
    for item in items:
        score = _candidate_score(item, now)
        if score is not None:
            scored.append((score, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    chosen, per_league = [], {}
    for score, item in scored:
        if len(chosen) >= limit:
            break
        league = item.get("leagueKey")
        if per_league.get(league, 0) >= 2:
            continue
        item["candidateScore"] = score
        chosen.append(item)
        per_league[league] = per_league.get(league, 0) + 1
    for score, item in scored:
        if len(chosen) >= limit:
            break
        if item not in chosen:
            item["candidateScore"] = score
            chosen.append(item)
    # Reserva huecos para ligas fuera de Principales: ahí puede estar el value.
    outside_available = len([1 for _, item in scored
                             if item.get("leagueKey") not in PRINCIPALES_SERVER])
    desired_outside = min((limit * 2 + 4) // 5, outside_available)
    while sum(1 for item in chosen if item.get("leagueKey") not in PRINCIPALES_SERVER) < desired_outside:
        outside = [(score, item) for score, item in scored
                   if item not in chosen and item.get("leagueKey") not in PRINCIPALES_SERVER]
        main_chosen = [item for item in chosen if item.get("leagueKey") in PRINCIPALES_SERVER]
        if not outside or not main_chosen:
            break
        best_score, best_item = outside[0]
        worst_item = min(main_chosen, key=lambda x: x.get("candidateScore") or 0)
        if best_score < (worst_item.get("candidateScore") or 0) - 18:
            break
        best_item["candidateScore"] = best_score
        chosen[chosen.index(worst_item)] = best_item
    chosen.sort(key=lambda x: x.get("candidateScore") or 0, reverse=True)
    return chosen


def _geo_blend(parts):
    valid = [(float(v), float(w)) for v, w in parts if _num(v) is not None and float(v) > 0 and w > 0]
    if not valid:
        return None
    total = sum(w for _, w in valid)
    return math.exp(sum(math.log(v) * w for v, w in valid) / total)


def _arith_blend(parts):
    valid = [(float(v), float(w)) for v, w in parts if _num(v) is not None and w > 0]
    if not valid:
        return None
    return sum(v * w for v, w in valid) / sum(w for _, w in valid)


def _score_matrix(lh, la):
    ph, pa, rho = _poisson_pmf(lh, 10), _poisson_pmf(la, 10), -0.08
    matrix, total = [], 0.0
    for h in range(11):
        row = []
        for a in range(11):
            tau = 1.0
            if h == 0 and a == 0:
                tau = 1 - lh * la * rho
            elif h == 0 and a == 1:
                tau = 1 + lh * rho
            elif h == 1 and a == 0:
                tau = 1 + la * rho
            elif h == 1 and a == 1:
                tau = 1 - rho
            prob = max(0.0, ph[h] * pa[a] * tau)
            row.append(prob)
            total += prob
        matrix.append(row)
    if total > 0:
        matrix = [[p / total for p in row] for row in matrix]
    return matrix


def _build_server_strong_model(item, stats, context):
    base = item.get("model")
    if not base:
        return None
    stats = stats if isinstance(stats, dict) and stats.get("supported") else {}
    home, away = stats.get("home") or {}, stats.get("away") or {}
    combined = stats.get("combined") or {}
    ctx = context if isinstance(context, dict) else {}
    form_home = ((_num(home.get("gf_weighted", home.get("gf"))) + _num(away.get("ga_weighted", away.get("ga")))) / 2
                 if _num(home.get("gf_weighted", home.get("gf"))) is not None and _num(away.get("ga_weighted", away.get("ga"))) is not None else None)
    form_away = ((_num(away.get("gf_weighted", away.get("gf"))) + _num(home.get("ga_weighted", home.get("ga")))) / 2
                 if _num(away.get("gf_weighted", away.get("gf"))) is not None and _num(home.get("ga_weighted", home.get("ga"))) is not None else None)
    xg_home = ((_num(home.get("xg_for")) + _num(away.get("xg_against"))) / 2
               if _num(home.get("xg_for")) is not None and _num(away.get("xg_against")) is not None else None)
    xg_away = ((_num(away.get("xg_for")) + _num(home.get("xg_against"))) / 2
               if _num(away.get("xg_for")) is not None and _num(home.get("xg_against")) is not None else None)
    xg_source = home.get("xg_source") or away.get("xg_source")
    xg_weight = 0.30 if xg_source == "Understat" else 0.20 if xg_source else 0
    lh = _geo_blend([(base["lh"], 0.42), (form_home, 0.30), (xg_home, xg_weight)]) or base["lh"]
    la = _geo_blend([(base["la"], 0.42), (form_away, 0.30), (xg_away, xg_weight)]) or base["la"]
    lineups = ctx.get("lineups") or {}
    lineup_factor = 1 if lineups.get("confirmed") else 0.45 if lineups.get("predicted") else 0
    if lineup_factor:
        hs = _num((lineups.get("home") or {}).get("attackScore"))
        as_ = _num((lineups.get("away") or {}).get("attackScore"))
        if hs is not None:
            lh *= 1 + (hs - 0.5) * 0.06 * lineup_factor
        if as_ is not None:
            la *= 1 + (as_ - 0.5) * 0.06 * lineup_factor
    injuries = ctx.get("injuries") or {}
    inj_home = _clamp((_num(injuries.get("home")) or 0) + 0.5 * (_num(injuries.get("homeDoubtful")) or 0), 0, 8)
    inj_away = _clamp((_num(injuries.get("away")) or 0) + 0.5 * (_num(injuries.get("awayDoubtful")) or 0), 0, 8)
    lh *= 1 - min(0.06, inj_home * 0.015) + min(0.04, inj_away * 0.010)
    la *= 1 - min(0.06, inj_away * 0.015) + min(0.04, inj_home * 0.010)
    lh, la = _clamp(lh, 0.15, 3.8), _clamp(la, 0.15, 3.8)
    matrix = _score_matrix(lh, la)
    matrix_btts = sum(matrix[h][a] for h in range(1, 11) for a in range(1, 11))
    btts_shift = _clamp((_num(combined.get("btts")) - matrix_btts) * 0.35, -0.04, 0.04) if _num(combined.get("btts")) is not None else 0
    team_corners = None
    if all(_num(x) is not None for x in (home.get("corners_for"), away.get("corners_against"),
                                         away.get("corners_for"), home.get("corners_against"))):
        team_corners = (home["corners_for"] + away["corners_against"] + away["corners_for"] + home["corners_against"]) / 2
    corners_lambda = _arith_blend([(base["cornersLambda"], 0.35), (team_corners, 0.65)]) or base["cornersLambda"]
    if lineup_factor:
        attack_values = [_num((lineups.get("home") or {}).get("attackScore")),
                         _num((lineups.get("away") or {}).get("attackScore"))]
        attack_values = [x for x in attack_values if x is not None]
        if attack_values:
            corners_lambda *= 1 + ((sum(attack_values) / len(attack_values)) - 0.5) * 0.05 * lineup_factor
    corners_lambda = _clamp(corners_lambda, 6.5, 15.5)
    team_cards = (home["cards_for"] + away["cards_for"]
                  if _num(home.get("cards_for")) is not None and _num(away.get("cards_for")) is not None
                  else _num(combined.get("cards")))
    fouls = (home["fouls_for"] + away["fouls_for"]
             if _num(home.get("fouls_for")) is not None and _num(away.get("fouls_for")) is not None else None)
    referee_profile = ctx.get("refereeProfile") or {}
    cards_lambda = _clamp(_arith_blend([
        (base["cardsLambda"], 0.25), (team_cards, 0.35),
        (fouls * 0.185 if fouls is not None else None, 0.15),
        (_num(referee_profile.get("cards")), 0.25)]) or base["cardsLambda"], 2.2, 8.5)
    red_lambda = _clamp(_num(referee_profile.get("reds")) if _num(referee_profile.get("reds")) is not None else 0.14, 0.03, 0.45)
    quality = 0.35
    if stats and (home.get("n") or away.get("n")):
        quality += 0.20
    quality += 0.18 if xg_source == "Understat" else 0.10 if xg_source else 0
    sh_source = str(((home.get("statshub") or {}).get("source") or (away.get("statshub") or {}).get("source") or ""))
    if home.get("statshub") or away.get("statshub"):
        quality += 0.10 if "MCP" in sh_source else 0.06
    if (_num(referee_profile.get("n")) or 0) >= 5:
        quality += 0.12
    quality += 0.10 if lineups.get("confirmed") else 0.05 if lineups.get("predicted") else 0
    if inj_home or inj_away:
        quality += 0.05
    notes = []
    if xg_home is not None and xg_away is not None:
        notes.append("xG %s %.2f - %.2f" % (xg_source or "", xg_home, xg_away))
    if form_home is not None and form_away is not None:
        notes.append("forma %.2f - %.2f" % (form_home, form_away))
    if ctx.get("referee"):
        notes.append("árbitro " + str(ctx["referee"]))
    if lineups.get("confirmed"):
        notes.append("alineaciones confirmadas " + str(lineups.get("source") or ""))
    elif lineups.get("predicted"):
        notes.append("alineación prevista " + str(lineups.get("source") or ""))
    if inj_home or inj_away:
        notes.append("bajas %s - %s" % (inj_home, inj_away))
    sources = list(stats.get("sources") or []) + list(ctx.get("sources") or [])
    if sources:
        notes.append("fuentes " + ", ".join(dict.fromkeys(str(x) for x in sources)))
    return {"lh": lh, "la": la, "total": lh + la, "matrix": matrix, "bttsShift": btts_shift,
            "cornersLambda": corners_lambda, "cardsLambda": cards_lambda,
            "yellowLambda": max(1.8, cards_lambda - red_lambda), "redLambda": red_lambda,
            "quality": _clamp(quality, 0.25, 1), "notes": notes,
            "xgHome": xg_home, "xgAway": xg_away, "xgSource": xg_source,
            "formHome": form_home, "formAway": form_away, "referee": ctx.get("referee")}


def _server_model_prob(model, market_key, point, side):
    if not model:
        return None
    if market_key == "alternate_totals_corners":
        p = _nb_over(model["cornersLambda"], point, 28)
        return p if side == "A" else 1 - p
    if market_key == "alternate_totals_cards":
        if point > 10:
            mean = 10 * model["yellowLambda"] + 25 * model["redLambda"]
            sd = math.sqrt(100 * model["yellowLambda"] + 625 * model["redLambda"] + 20)
            p = 1 - _normal_cdf((point + 0.5 - mean) / sd)
        else:
            p = _nb_over(model["cardsLambda"], point, 10)
        return p if side == "A" else 1 - p
    matrix = model.get("matrix") or _score_matrix(model["lh"], model["la"])
    win = half_win = push = half_loss = loss = 0.0
    for h in range(11):
        for a in range(11):
            p = matrix[h][a]
            if market_key == "totals":
                diff = (h + a - point) if side == "A" else (point - (h + a))
            elif market_key == "btts":
                if h > 0 and a > 0:
                    win += p
                else:
                    loss += p
                continue
            elif market_key == "spreads":
                diff = (h - a if side == "A" else a - h) + point
            else:
                continue
            if diff > 0.25:
                win += p
            elif diff == 0.25:
                half_win += p
            elif diff == 0:
                push += p
            elif diff == -0.25:
                half_loss += p
            else:
                loss += p
    if market_key == "btts":
        prob = _clamp(win + (model.get("bttsShift") or 0), 0.01, 0.99)
        return prob if side == "A" else 1 - prob
    # Probabilidad efectiva: a cuota ~2, media ganada/perdida y push valen
    # aproximadamente 0,25 / 0,25 / 0,5 de una victoria en términos de EV.
    return win + 0.25 * (half_win + half_loss) + 0.5 * push


def _calibrate_prob_server(fair, own, market, quality):
    if fair is None:
        return own
    if own is None:
        return fair
    base_weight = {"Tarjetas": 0.40, "Córners": 0.38, "Goles": 0.34, "Hándicap": 0.32}.get(market, 0.30)
    weight = base_weight * _clamp(0.55 + 0.45 * (quality or 0.5), 0.55, 1)
    logit = lambda p: math.log(_clamp(p, 0.001, 0.999) / (1 - _clamp(p, 0.001, 0.999)))
    calibrated = 1 / (1 + math.exp(-((1 - weight) * logit(fair) + weight * logit(own))))
    calibrated = 0.5 + (calibrated - 0.5) * 0.97
    max_diff = 0.11 if market in ("Tarjetas", "Córners") else 0.09
    return _clamp(calibrated, max(0.01, fair - max_diff), min(0.99, fair + max_diff))


def _fmt_point_server(point):
    text = ("%.2f" % float(point)).rstrip("0").rstrip(".")
    return ("+" + text) if float(point) > 0 else text


def _analyse_event_markets_server(ev, item):
    if not ev or not ev.get("bookmakers"):
        return []
    pairs, offers = {}, {}
    priority = lambda k: 0 if k == "pinnacle" else 1 if k == "sbobet" else 2 if k == "betfair_ex_eu" else 3 if k == "matchbook" else 4

    def add_offer(sel_key, price, book, updated_ms):
        if not price or price <= 1:
            return
        exchange = book.get("key") in ("betfair_ex_eu", "matchbook")
        offers.setdefault(sel_key, []).append({
            "price": price, "effective": 1 + (price - 1) * 0.98 if exchange else price,
            "book": book.get("title"), "key": book.get("key"), "group": _book_group(book.get("key")),
            "exchange": exchange, "updated": updated_ms})

    def add_pair(key, market, market_key, point, label_a, label_b, price_a, price_b, book, updated_ms, confidence):
        if not price_a or not price_b or price_a <= 1 or price_b <= 1:
            return
        over = 1 / price_a + 1 / price_b
        cand = {"key": key, "market": market, "marketKey": market_key, "point": point,
                "labelA": label_a, "labelB": label_b, "book": book.get("title"),
                "bookKey": book.get("key"), "over": over,
                "fairA": (1 / price_a) / over, "fairB": (1 / price_b) / over,
                "confidence": confidence}
        old = pairs.get(key)
        if not old or priority(cand["bookKey"]) < priority(old["bookKey"]) or (
                priority(cand["bookKey"]) == priority(old["bookKey"]) and cand["over"] < old["over"]):
            pairs[key] = cand
        add_offer(key + "|A", price_a, book, updated_ms)
        add_offer(key + "|B", price_b, book, updated_ms)

    for book in ev.get("bookmakers") or []:
        book_updated = _parse_dt(book.get("last_update"))
        book_updated_ms = int(book_updated.timestamp() * 1000) if book_updated else None
        for market in book.get("markets") or []:
            outcomes = market.get("outcomes") or []
            m_updated = _parse_dt(market.get("last_update"))
            updated_ms = int(m_updated.timestamp() * 1000) if m_updated else book_updated_ms
            if market.get("key") == "btts":
                yes = next((o for o in outcomes if o.get("name") == "Yes"), None)
                no = next((o for o in outcomes if o.get("name") == "No"), None)
                if yes and no:
                    add_pair("btts", "Ambos marcan", "btts", None, "Sí", "No",
                             _num(yes.get("price")), _num(no.get("price")), book, updated_ms, 1)
            elif market.get("key") in ("totals", "alternate_totals_corners", "alternate_totals_cards"):
                points = []
                for outcome in outcomes:
                    if outcome.get("point") is not None and outcome.get("point") not in points:
                        points.append(outcome.get("point"))
                for point in points:
                    over_o = next((o for o in outcomes if o.get("name") == "Over" and o.get("point") == point), None)
                    under_o = next((o for o in outcomes if o.get("name") == "Under" and o.get("point") == point), None)
                    if not over_o or not under_o:
                        continue
                    if market["key"] == "totals" and not (0.5 <= point <= 4.5):
                        continue
                    if market["key"] == "alternate_totals_corners" and not (7.5 <= point <= 12.5):
                        continue
                    if market["key"] == "alternate_totals_cards" and not ((1.5 <= point <= 6.5) or (15.5 <= point <= 55.5)):
                        continue
                    market_name = "Goles" if market["key"] == "totals" else "Córners" if market["key"] == "alternate_totals_corners" else "Tarjetas"
                    suffix = " pts" if market["key"] == "alternate_totals_cards" and point > 10 else ""
                    confidence = 1 if market["key"] == "totals" else 0.82 if market["key"] == "alternate_totals_corners" else 0.62 if point > 10 else 0.78
                    add_pair("%s:%s" % (market["key"], point), market_name, market["key"], point,
                             "Over %s%s" % (point, suffix), "Under %s%s" % (point, suffix),
                             _num(over_o.get("price")), _num(under_o.get("price")), book, updated_ms, confidence)
            elif market.get("key") == "spreads":
                for home_o in [o for o in outcomes if o.get("name") == ev.get("home_team") and abs(_num(o.get("point")) or 0) <= 2]:
                    away_o = next((o for o in outcomes if o.get("name") == ev.get("away_team")
                                   and abs((_num(o.get("point")) or 0) + (_num(home_o.get("point")) or 0)) < 1e-9), None)
                    if away_o:
                        add_pair("spreads:%s" % home_o.get("point"), "Hándicap", "spreads", home_o.get("point"),
                                 "%s %s" % (ev.get("home_team"), _fmt_point_server(home_o.get("point"))),
                                 "%s %s" % (ev.get("away_team"), _fmt_point_server(away_o.get("point"))),
                                 _num(home_o.get("price")), _num(away_o.get("price")), book, updated_ms, 0.95)

    picks = []
    now_ms = int(time.time() * 1000)
    for pair in pairs.values():
        for side in ("A", "B"):
            label = pair["labelA"] if side == "A" else pair["labelB"]
            fair = pair["fairA"] if side == "A" else pair["fairB"]
            point_for_model = pair["point"] if side == "A" else -pair["point"] if pair["marketKey"] == "spreads" and pair["point"] is not None else pair["point"]
            model_prob = _server_model_prob(item.get("strongModel"), pair["marketKey"], point_for_model, side)
            calibrated = _calibrate_prob_server(fair, model_prob, pair["market"],
                                                (item.get("strongModel") or {}).get("quality", 0.45))
            lst = sorted(offers.get(pair["key"] + "|" + side) or [], key=_offer_sort_key)
            if not lst:
                continue
            best = lst[0]
            best_spain = next((o for o in lst if o.get("key") in SPAIN_BOOKS_SERVER), None)
            second_spain = next((o for o in lst if best_spain and o.get("key") in SPAIN_BOOKS_SERVER
                                 and o.get("group") != best_spain.get("group")), None)
            betfair = next((o for o in lst if o.get("key") == "betfair_ex_eu"), None)
            edge_of = lambda o: fair * o["effective"] - 1 if o else None
            general_edge, spain_edge = edge_of(best), edge_of(best_spain)
            second_spain_edge, betfair_edge = edge_of(second_spain), edge_of(betfair)
            stale_offer = lambda o: bool(o and o.get("updated") and now_ms - o["updated"] > 90 * 60 * 1000)
            if best_spain and stale_offer(best_spain) and second_spain and not stale_offer(second_spain) and (second_spain_edge or -9) >= 0.03:
                best_spain, spain_edge = second_spain, second_spain_edge
                second_spain = next((o for o in lst if o.get("key") in SPAIN_BOOKS_SERVER
                                     and o.get("group") != best_spain.get("group") and not stale_offer(o)), None)
                second_spain_edge = edge_of(second_spain)
            if second_spain and stale_offer(second_spain):
                second_spain = next((o for o in lst if o.get("key") in SPAIN_BOOKS_SERVER and best_spain
                                     and o.get("group") != best_spain.get("group") and not stale_offer(o)), None)
                second_spain_edge = edge_of(second_spain)
            head, head_edge = best, general_edge
            if best_spain and ((spain_edge or -9) >= 0.015 or not ((betfair_edge or -9) >= 0.03)):
                head, head_edge = best_spain, spain_edge
            elif betfair and (betfair_edge or -9) >= 0.03:
                head, head_edge = betfair, betfair_edge
            elif best_spain:
                head, head_edge = best_spain, spain_edge
            newest = max([o.get("updated") or 0 for o in lst] or [0])
            stale = bool(head.get("updated") and ((newest and newest - head["updated"] > 90 * 60 * 1000)
                                                  or now_ms - head["updated"] > 90 * 60 * 1000))
            sharp_ref = priority(pair["bookKey"]) < 4
            status, reason, cls = "SIN VALUE", "", "muted"
            if spain_edge is not None and 0.03 <= spain_edge <= 0.12 and second_spain_edge is not None and second_spain_edge >= 0.03 and sharp_ref and not stale:
                head, head_edge, status, cls, reason = best_spain, spain_edge, "VALUE", "ok", "Confirmado por otra casa española"
            elif spain_edge is not None and spain_edge >= 0.03:
                head, head_edge, status, cls = best_spain, spain_edge, "REVISAR", "warn"
                reason = ("Value demasiado alto, puede ser cuota errónea" if spain_edge > 0.12 else
                          "Cuota antigua" if stale else "Referencia débil" if not sharp_ref else
                          "Sin confirmación de otra casa española")
            elif betfair_edge is not None and betfair_edge >= 0.03:
                head, head_edge, status, cls, reason = betfair, betfair_edge, "REVISAR", "warn", "Comprobar cuota y liquidez en Betfair.es"
            elif general_edge is not None and general_edge >= 0.03:
                head, head_edge, status, cls, reason = best, general_edge, "REVISAR", "warn", "Value solo en casa no española"
            elif head_edge is not None and head_edge >= 0.015:
                status, reason = "CERCA", "Cerca de value, todavía no claro"
            calibrated_edge = calibrated * head["effective"] - 1 if calibrated is not None else None
            own_edge = model_prob * head["effective"] - 1 if model_prob is not None else None
            if status == "VALUE" and (calibrated_edge or -9) < 0.015:
                status, cls, reason = "REVISAR", "warn", "Mercado da value, modelo propio no lo confirma"
            elif status == "CERCA" and (calibrated_edge or -9) >= 0.03 and fair >= 0.58:
                status, cls, reason = "MODELO", "warn", "Mercado cerca y modelo propio ve value"
            age_min = (now_ms - head["updated"]) / 60000 if head.get("updated") else None
            freshness_score = -6 if age_min is None else 4 if age_min <= 15 else 2 if age_min <= 45 else -4 if age_min <= 90 else -12
            score = (100 if cls == "ok" else 65 if cls == "warn" else 35 if status == "CERCA" else 0)
            score += min(max(calibrated_edge or 0, 0), 0.12) * 220 + (calibrated or 0) * 10
            score += (pair.get("confidence") or 0.8) * 5 + freshness_score
            if (head_edge or 0) > 0.12:
                score -= 10
            if cls == "warn" and head is best and head.get("key") not in SPAIN_BOOKS_SERVER and head.get("key") != "betfair_ex_eu":
                score -= 15
            score += _clamp(((calibrated or fair) - fair) * 160, -14, 14)
            score += ((item.get("strongModel") or {}).get("quality", 0.45)) * 4
            selection = ("Ambos marcan " + label if pair["market"] == "Ambos marcan" else
                         "Hándicap " + label if pair["market"] == "Hándicap" else pair["market"] + " " + label)
            target_edge = 0.02 if (calibrated_edge or 0) >= 0.03 else 0.03
            min_price = None
            if calibrated and 0 < calibrated < 1:
                effective_min = (1 + target_edge) / calibrated
                min_price = _ceil_cent(1 + (effective_min - 1) / 0.98 if head.get("exchange") else effective_min)
            strong = item.get("strongModel") or {}
            picks.append({
                "id": "%s|%s|%s" % (ev.get("id") or "", pair["key"], side),
                "eventId": ev.get("id") or "", "match": "%s - %s" % (ev.get("home_team"), ev.get("away_team")),
                "home": ev.get("home_team"), "away": ev.get("away_team"),
                "league": item.get("league"), "leagueKey": item.get("leagueKey"),
                "date": ev.get("commence_time") or (item.get("ev") or {}).get("commence_time"),
                "market": pair["market"], "marketKey": pair["marketKey"], "point": pair["point"],
                "side": side, "handicapPoint": (pair["point"] if side == "A" else -pair["point"]) if pair["marketKey"] == "spreads" and pair["point"] is not None else None,
                "selection": selection, "label": label, "fair": fair, "modelProb": model_prob,
                "calibratedProb": calibrated, "calibratedEdge": calibrated_edge, "ownEdge": own_edge,
                "modelQuality": strong.get("quality"), "price": head["price"],
                "effectivePrice": head["effective"], "book": head["book"], "bookKey": head["key"],
                "updated": head.get("updated"), "edge": head_edge, "spainEdge": spain_edge,
                "secondSpainEdge": second_spain_edge, "betfairEdge": betfair_edge,
                "generalEdge": general_edge, "status": status, "reason": reason, "cls": cls,
                "score": score, "fairPrice": 1 / calibrated if calibrated else None,
                "minPrice": min_price, "secondSpainPrice": second_spain.get("price") if second_spain else None,
                "secondSpainBook": second_spain.get("book") if second_spain else None,
                "betfairPrice": betfair.get("price") if betfair else None,
                "refBook": pair["book"], "confidence": pair["confidence"], "stale": stale,
                "strongModel": {k: strong.get(k) for k in
                                ("lh", "la", "total", "cornersLambda", "cardsLambda", "quality", "notes",
                                 "xgHome", "xgAway", "xgSource", "formHome", "formAway", "referee")} if strong else None,
                "offersSummary": [{"key": o.get("key"), "book": o.get("book"), "price": o.get("price"),
                                   "effective": o.get("effective"), "updated": o.get("updated")}
                                  for o in lst if o.get("key") in SPAIN_BOOKS_SERVER or o.get("key") == "betfair_ex_eu" or priority(o.get("key")) < 4],
            })
    return sorted(picks, key=lambda p: p.get("score") or 0, reverse=True)


def _alert_candidates(picks, settings):
    min_prob = float(settings.get("minProb") or 65) / 100
    min_edge = float(settings.get("minEdge") or 0) / 100
    out = []
    for pick in picks:
        if (pick.get("calibratedProb") or 0) < min_prob or (pick.get("calibratedProb") or 0) > 0.92:
            continue
        if (pick.get("fair") or 0) < 0.58:
            continue
        if (pick.get("calibratedEdge") or -9) < min_edge or (pick.get("calibratedEdge") or 0) > 0.12:
            continue
        if not (1.10 <= (pick.get("price") or 0) <= 2.10):
            continue
        if pick.get("stale") or pick.get("demo"):
            continue
        if pick.get("source") in ("provider-value", "provider-early", "oddsDirect") and (pick.get("calibratedEdge") or 0) < max(min_edge, 0.03):
            continue
        if settings.get("onlySpain") and pick.get("bookKey") not in SPAIN_BOOKS_SERVER and pick.get("bookKey") != "betfair_ex_eu":
            continue
        out.append(pick)
    out.sort(key=lambda p: p.get("score") or 0, reverse=True)
    chosen, per_match, per_match_market = [], {}, set()
    for pick in out:
        match_key = str(pick.get("eventId") or pick.get("match"))
        market_key = (match_key, pick.get("market"))
        if per_match.get(match_key, 0) >= 2 or market_key in per_match_market:
            continue
        chosen.append(pick)
        per_match[match_key] = per_match.get(match_key, 0) + 1
        per_match_market.add(market_key)
        if len(chosen) >= int(settings.get("maxAlerts") or 10):
            break
    return chosen


def _store_alerts(scan_id, picks):
    conn = db()
    new_alerts, seen = [], 0
    cutoff = (_madrid_now() - datetime.timedelta(hours=18)).isoformat(timespec="seconds")
    for pick in picks:
        fingerprint = hashlib.sha256(("|".join(str(pick.get(k) or "") for k in
                                               ("eventId", "marketKey", "point", "side", "bookKey"))).encode()).hexdigest()
        row = conn.execute(
            "SELECT id, price, calibrated_edge FROM alerts WHERE fingerprint=? AND created_at>=? ORDER BY id DESC LIMIT 1",
            (fingerprint, cutoff)).fetchone()
        improved = bool(row and ((pick.get("price") or 0) >= (row[1] or 0) + 0.03 or
                                 (pick.get("calibratedEdge") or 0) >= (row[2] or 0) + 0.015))
        if row and not improved:
            conn.execute("UPDATE alerts SET last_seen_at=? WHERE id=?", (_iso_now(), row[0]))
            seen += 1
            continue
        payload = dict(pick)
        payload["fingerprint"] = fingerprint
        payload["improved"] = improved
        cur = conn.execute(
            "INSERT INTO alerts(fingerprint, created_at, last_seen_at, read_at, scan_id, event_id, kickoff, league, "
            "league_key, match_name, market, selection, book, book_key, price, min_price, fair, model_prob, "
            "calibrated_prob, edge, calibrated_edge, status, reason, payload) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (fingerprint, _iso_now(), _iso_now(), None, scan_id, pick.get("eventId"), pick.get("date"),
             pick.get("league"), pick.get("leagueKey"), pick.get("match"), pick.get("market"),
             pick.get("selection"), pick.get("book"), pick.get("bookKey"), pick.get("price"),
             pick.get("minPrice"), pick.get("fair"), pick.get("modelProb"), pick.get("calibratedProb"),
             pick.get("edge"), pick.get("calibratedEdge"), pick.get("status"), pick.get("reason"),
             json.dumps(payload)))
        payload.update({"alertId": cur.lastrowid, "createdAt": _iso_now(), "unread": True})
        new_alerts.append(payload)
    conn.commit(); conn.close()
    return new_alerts, seen


async def _send_external_alerts(alerts, run):
    if not alerts:
        return {"telegram": False, "webhook": False}
    result = {"telegram": False, "webhook": False}
    lines = ["⚑ Value Studio V35: %d alerta(s) nueva(s)" % len(alerts)]
    for pick in alerts[:5]:
        kickoff = _parse_dt(pick.get("date"))
        when = kickoff.astimezone(ZoneInfo("Europe/Madrid")).strftime("%d/%m %H:%M") if kickoff else ""
        lines.append("\n%s · %s\n%s @ %.2f en %s\nCalibrada %.1f%% · value %+.1f%% · mínima %.2f · %s" % (
            when, pick.get("match"), pick.get("selection"), pick.get("price") or 0, pick.get("book"),
            (pick.get("calibratedProb") or 0) * 100, (pick.get("calibratedEdge") or 0) * 100,
            pick.get("minPrice") or 0, pick.get("status")))
    if PUBLIC_BASE_URL:
        lines.append("\n" + PUBLIC_BASE_URL)
    text = "\n".join(lines)[:3900]
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
                response = await client.post(
                    "https://api.telegram.org/bot" + TELEGRAM_BOT_TOKEN + "/sendMessage",
                    json={"chat_id": TELEGRAM_CHAT_ID, "text": text, "disable_web_page_preview": True})
                result["telegram"] = response.status_code < 400
            if ALERT_WEBHOOK_URL:
                response = await client.post(ALERT_WEBHOOK_URL, json={
                    "type": "value_alerts", "text": text, "alerts": alerts, "run": run})
                result["webhook"] = response.status_code < 400
    except Exception:
        pass
    return result


async def _safe_internal(coro):
    try:
        return await coro
    except Exception:
        return None


async def _extra_events_by_league():
    cache_key = "footballodds:odds:v8"
    res = cache_get(cache_key, 2700)
    if not res:
        data = await fetch_json("footballOdds", "https://footballoddsapi.com/v1/odds",
                                {"X-Api-Key": KEYS["footballOdds"]}, {}, cost=1)
        cache_set(cache_key, data)
        res = {"source": "api", "age_seconds": 0, "data": data}
    banned = ["women", "femen", "u17", "u19", "u20", "u21", "u23", "reserve",
              "cup", "copa", "second", "liga 2", "2. liga", "division 2"]
    out = {key: [] for key in EXTRA_LEAGUES}
    for fixture in ((res.get("data") or {}).get("fixtures") or []):
        country = str(fixture.get("country") or "").strip().lower()
        name = str(fixture.get("league") or "").strip().lower()
        if any(b in name for b in banned):
            continue
        for key, cfg in EXTRA_LEAGUES.items():
            if country in cfg["countries"] and any(t in name for t in cfg["terms"]):
                event = normalize_extra_event(fixture)
                if event:
                    out[key].append(event)
                break
    return out


async def _run_scheduled_scan(trigger="manual", slot_key=None, settings_override=None):
    if _SCAN_LOCK.locked():
        return {"started": False, "running": True, "message": "Ya hay un escaneo en curso"}
    async with _SCAN_LOCK:
        settings = _sanitize_scheduler_settings(settings_override or _scheduler_settings())
        group = settings.get("group") or "todo"
        started_at = _iso_now()
        odds_before, statshub_before = usage_count("oddsApi"), usage_count("statshubMcp")
        conn = db()
        try:
            cur = conn.execute(
                "INSERT INTO scan_runs(slot_key, trigger_name, status, started_at, group_name, message) VALUES(?,?,?,?,?,?)",
                (slot_key, trigger, "running", started_at, group, "Escaneando"))
            scan_id = cur.lastrowid
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return {"started": False, "running": False, "message": "Ese escaneo programado ya se hizo"}
        conn.close()
        _SCAN_STATE.update({"running": True, "trigger": trigger, "startedAt": started_at,
                            "finishedAt": None, "message": "Escaneando ligas", "progress": None})
        leagues_scanned = events_seen = candidates_count = checked = errors = 0
        all_picks, detail = [], {"cacheLeagues": 0, "apiLeagues": 0, "skippedLeagues": 0,
                                  "quotaSkippedLeagues": 0, "activeLeagues": 0,
                                  "extraLeagues": 0, "extraEvents": 0,
                                  "candidatesOutsideMain": 0, "checkedOutsideMain": 0,
                                  "deepStoppedEarly": False,
                                  "skippedCandidates": 0, "oddsBefore": odds_before,
                                  "statshubBefore": statshub_before}
        status, message = "ok", ""
        try:
            if not KEYS.get("oddsApi"):
                raise RuntimeError("Falta ODDS_API_KEY")
            guard = CAPS["oddsApi"] * float(settings.get("quotaGuard") or 90) / 100
            cached_any = any(cache_get("odds:v30:" + k, 7200)
                             for k in SCAN_GROUPS_SERVER.get(group, []))
            # Ritmo mensual: no quemar los 450 créditos la primera semana.
            _now = _madrid_now()
            _days = 31 if _now.month in (1,3,5,7,8,10,12) else 30 if _now.month in (4,6,9,11) else 29 if _now.year % 4 == 0 else 28
            _pace = CAPS["oddsApi"] * min(1.0, (_now.day + 1) / _days) * 1.25
            if trigger != "manual" and usage_count("oddsApi") >= min(guard, _pace) and not cached_any:
                status, message = "skipped", "Escaneo saltado por ritmo de cuota Odds API (%d/%d, ritmo hoy %.0f)" % (usage_count("oddsApi"), CAPS["oddsApi"], _pace)
            else:
                active = None
                try:
                    sports = await cached_fetch("odds-sports:v8", 6 * 3600, 0, "oddsApi",
                                                "https://api.the-odds-api.com/v4/sports", {},
                                                {"apiKey": KEYS["oddsApi"]}, cost=0)
                    active = {x.get("key") for x in (sports.get("data") or []) if x and x.get("active") is not False}
                    if not active:
                        active = None
                except Exception:
                    active = None
                group_keys = SCAN_GROUPS_SERVER.get(group, [])
                try:
                    plan = await _scan_plan(group, limit=18 if trigger == "manual" else 14)
                    keys = [x["key"] for x in plan.get("selected") or []]
                    detail.update({"planChecked": plan.get("checked"),
                                   "planWithEvents": plan.get("withEvents"),
                                   "planNoEvents": plan.get("noEvents"),
                                   "planErrors": plan.get("errors"),
                                   "planSkippedQuota": plan.get("skippedQuota")})
                except Exception:
                    keys = [k for k in group_keys if not active or k in active]
                detail["activeLeagues"] = len(keys)
                detail["skippedLeagues"] = detail.get("planNoEvents") or 0
                cached_keys = [k for k in keys if cache_get("odds:v30:" + k, 7200)]
                uncached_keys = [k for k in keys if k not in cached_keys]
                ordered_keys = cached_keys + uncached_keys
                reserve = int(settings.get("deepLimit") or 6) * 5
                league_guard = (guard if trigger != "manual" else CAPS["oddsApi"]) - reserve
                items, completed, planned_league_credits = [], 0, 0
                semaphore = asyncio.Semaphore(6)
                async def fetch_league(league_key):
                    nonlocal completed, planned_league_credits
                    cache_key = "odds:v30:" + league_key
                    async with semaphore:
                        if not cache_get(cache_key, 7200):
                            events48 = await _odds_events_window(league_key, 48)
                            if events48 is not None and not events48:
                                return league_key, {"source": "preflight", "data": []}, False
                            if usage_count("oddsApi") + planned_league_credits + 1 > league_guard:
                                return league_key, None, True
                            planned_league_credits += 1
                        try:
                            res = await cached_fetch(cache_key, 7200, 0, "oddsApi",
                                                     "https://api.the-odds-api.com/v4/sports/" + league_key + "/odds",
                                                     {}, {"apiKey": KEYS["oddsApi"], "regions": "eu",
                                                          "markets": "h2h", "oddsFormat": "decimal"}, cost=1)
                        except Exception:
                            res = None
                        completed += 1
                        _SCAN_STATE.update({"message": "Revisando todas las ligas (%d/%d)" % (completed, len(ordered_keys)),
                                            "progress": "%d/%d ligas" % (completed, len(ordered_keys))})
                        return league_key, res, False
                results = await asyncio.gather(*(fetch_league(k) for k in ordered_keys)) if ordered_keys else []
                for league_key, res, quota_skipped in results:
                    if quota_skipped:
                        detail["quotaSkippedLeagues"] += 1
                        detail["skippedLeagues"] += 1
                        continue
                    if not res:
                        errors += 1
                        continue
                    leagues_scanned += 1
                    detail["cacheLeagues" if res.get("source") in ("cache", "preflight") else "apiLeagues"] += 1
                    for ev in res.get("data") or []:
                        events_seen += 1
                        item = _analyse_h2h_event(ev, league_key)
                        if item:
                            items.append(item)
                extra_keys = [] if KEYS.get("footballOdds") == "demo" else EXTRA_SCAN_GROUPS.get(group, [])
                if extra_keys:
                    _SCAN_STATE.update({"message": "Revisando ligas extra", "progress": "extra"})
                    try:
                        extra_by_league = await _extra_events_by_league()
                        for league_key in extra_keys:
                            leagues_scanned += 1
                            detail["extraLeagues"] += 1
                            for ev in extra_by_league.get(league_key) or []:
                                events_seen += 1
                                detail["extraEvents"] += 1
                                item = _analyse_h2h_event(ev, league_key)
                                if item:
                                    items.append(item)
                    except Exception:
                        errors += 1
                        detail["extraError"] = True
                candidates = _select_scan_candidates(items, int(settings.get("deepLimit") or 6), _madrid_now())
                detail["candidatesOutsideMain"] = sum(
                    1 for x in candidates if x.get("leagueKey") not in PRINCIPALES_SERVER)
                candidates_count = len(candidates)
                for index, item in enumerate(candidates, 1):
                    ev = item.get("ev") or {}
                    _SCAN_STATE.update({"message": "Comprobando mercados %d/%d: %s - %s" % (
                        index, len(candidates), ev.get("home_team"), ev.get("away_team")),
                        "progress": "%d/%d partidos" % (index, len(candidates))})
                    _full = KEYS.get("footballOdds") == "demo"
                    _deep_cost = 5 if _full else 3
                    cache_key = "event-markets:v30:%s%s:%s" % ("full:" if _full else "", item.get("leagueKey"), ev.get("id"))
                    if not cache_get(cache_key, 1800) and usage_count("oddsApi") + _deep_cost > guard and trigger != "manual":
                        detail["skippedCandidates"] += 1
                        continue
                    try:
                        markets_res, stats_res, context_res = await asyncio.gather(
                            cached_fetch(cache_key, 1800, 0, "oddsApi",
                                         "https://api.the-odds-api.com/v4/sports/" + item["leagueKey"] +
                                         "/events/" + str(ev.get("id")) + "/odds", {},
                                         {"apiKey": KEYS["oddsApi"], "regions": "eu",
                                          "markets": ("totals,spreads,btts,alternate_totals_corners,alternate_totals_cards" if _full else "btts,alternate_totals_corners,alternate_totals_cards"),
                                          "oddsFormat": "decimal"}, cost=_deep_cost),
                            _safe_internal(auto_stats(_InternalRequest(), item["leagueKey"],
                                                      ev.get("home_team"), ev.get("away_team"))),
                            _safe_internal(model_context(_InternalRequest(), item["leagueKey"],
                                                         ev.get("home_team"), ev.get("away_team"),
                                                         str(ev.get("commence_time") or "")[:10])),
                        )
                        item["autoStats"] = (stats_res or {}).get("data") if isinstance(stats_res, dict) else None
                        item["modelContext"] = (context_res or {}).get("data") if isinstance(context_res, dict) else None
                        item["strongModel"] = _build_server_strong_model(item, item["autoStats"], item["modelContext"])
                        picks = _analyse_event_markets_server(markets_res.get("data") or {}, item)
                        all_picks.extend(picks)
                        checked += 1
                        if item.get("leagueKey") not in PRINCIPALES_SERVER:
                            detail["checkedOutsideMain"] += 1
                        # Mínimo 4 a fondo; si ya hay 2 alertas, no gastar más.
                        if checked >= min(4, len(candidates)) and len(_alert_candidates(all_picks, settings)) >= 2:
                            detail["deepStoppedEarly"] = True
                            break
                    except Exception:
                        errors += 1
                # Radar V29: OddsPapi gratis (Pinnacle+30 vs Bet365.es) o FootballOdds de pago.
                try:
                    radar = await _provider_picks("value")
                    radar_picks = [p for p in radar.get("picks") or [] if p.get("market") != "1X2"]
                    all_picks.extend(radar_picks)
                    detail["providerPicks"] = len(radar_picks)
                    detail["providerLeagues"] = radar.get("leagues")
                    detail["providerDemo"] = radar.get("demo"); detail["providerMode"] = radar.get("sourceMode")
                except Exception:
                    detail["providerError"] = True
                # V38: OddsDirect, todos los mercados existentes y sin 1X2.
                try:
                    od = await _oddsdirect_daily_picks(limit=4)
                    od_picks = [p for p in od.get("picks") or [] if p.get("market") != "1X2"]
                    all_picks.extend(od_picks)
                    detail["oddsDirectPicks"] = len(od_picks)
                    detail["oddsDirectFixtures"] = od.get("fixturesChecked")
                    detail["oddsDirectMarkets"] = od.get("marketKeysSeen")
                    detail["oddsDirectSelections"] = od.get("selectionsSeen")
                    detail["oddsDirectMarketKeys"] = [x.get("key") for x in od.get("marketsReviewed") or [] if not x.get("excluded")]
                    detail["oddsDirectRemaining"] = od.get("remainingReal")
                except Exception:
                    detail["oddsDirectError"] = True
                alert_picks = _alert_candidates(all_picks, settings)
                new_alerts, seen_alerts = _store_alerts(scan_id, alert_picks)
                detail.update({"alertsSeen": seen_alerts, "picksAnalysed": len(all_picks)})
                run_summary = {"id": scan_id, "trigger": trigger, "group": group,
                               "leagues": leagues_scanned, "events": events_seen,
                               "candidates": candidates_count, "checked": checked,
                               "alertsNew": len(new_alerts), "alertsSeen": seen_alerts}
                detail["external"] = await _send_external_alerts(new_alerts, run_summary)
                message = ("Escaneo terminado: %d alerta(s) nueva(s), %d ya conocida(s) · %d ligas · %d partidos · %d a fondo" %
                           (len(new_alerts), seen_alerts, leagues_scanned, events_seen, checked))
                if detail.get("quotaSkippedLeagues"):
                    message += " · cuota: %d ligas sin revisar" % detail["quotaSkippedLeagues"]
                detail["newAlerts"] = len(new_alerts)
        except Exception as exc:
            status, message = "error", str(exc)[:300]
            errors += 1
            new_alerts, seen_alerts = [], 0
        if status == "skipped":
            new_alerts, seen_alerts = [], 0
        detail.update({"oddsAfter": usage_count("oddsApi"), "statshubAfter": usage_count("statshubMcp"),
                       "oddsCredits": max(0, usage_count("oddsApi") - odds_before),
                       "statshubCalls": max(0, usage_count("statshubMcp") - statshub_before)})
        finished_at = _iso_now()
        conn = db()
        conn.execute(
            "UPDATE scan_runs SET status=?, finished_at=?, leagues=?, events=?, candidates=?, checked=?, "
            "alerts_new=?, alerts_seen=?, errors=?, message=?, payload=? WHERE id=?",
            (status, finished_at, leagues_scanned, events_seen, candidates_count, checked,
             len(locals().get("new_alerts") or []), int(locals().get("seen_alerts") or 0), errors,
             message, json.dumps(detail), scan_id))
        conn.commit(); conn.close()
        _SCAN_STATE.update({"running": False, "finishedAt": finished_at, "message": message, "progress": None})
        return {"started": True, "running": False, "scanId": scan_id, "status": status,
                "message": message, "alertsNew": len(locals().get("new_alerts") or [])}


def _start_scan_background(trigger="manual", slot_key=None, settings_override=None):
    global _SCAN_TASK
    if _SCAN_STATE.get("running") or (_SCAN_TASK and not _SCAN_TASK.done()):
        return {"started": False, "running": True, "message": "Ya hay un escaneo en curso"}
    _SCAN_STATE.update({"running": True, "trigger": trigger, "startedAt": _iso_now(),
                        "finishedAt": None, "message": "Preparando escaneo", "progress": None})
    _SCAN_TASK = asyncio.create_task(_run_scheduled_scan(trigger, slot_key, settings_override))
    return {"started": True, "running": True, "message": "Escaneo lanzado"}


def _due_scheduled_slot(settings, now=None):
    if not settings.get("enabled"):
        return None
    now = now or _madrid_now()
    catch_up = datetime.timedelta(hours=float(settings.get("catchUpHours") or 3))
    due = []
    for hhmm in settings.get("times") or []:
        slot = _slot_datetime(now.date(), hhmm)
        if slot <= now <= slot + catch_up:
            due.append(slot)
    if not due:
        return None
    slot = max(due)
    slot_key = slot.strftime("%Y-%m-%dT%H:%M")
    conn = db()
    row = conn.execute("SELECT id FROM scan_runs WHERE slot_key=?", (slot_key,)).fetchone()
    conn.close()
    return None if row else (slot_key, slot)


async def _scheduler_loop():
    await asyncio.sleep(8)
    while True:
        try:
            settings = _scheduler_settings()
            due = _due_scheduled_slot(settings)
            if due and not _SCAN_STATE.get("running"):
                slot_key, slot = due
                trigger = "programado" if abs((_madrid_now() - slot).total_seconds()) <= 120 else "recuperado"
                _start_scan_background(trigger, slot_key)
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            raise
        except Exception:
            await asyncio.sleep(60)


@app.on_event("startup")
async def _v24_startup():
    global _SCHEDULER_TASK
    db().close()
    if not _SCHEDULER_TASK or _SCHEDULER_TASK.done():
        _SCHEDULER_TASK = asyncio.create_task(_scheduler_loop())


@app.get("/api/alerts")
async def alerts_state(request: Request):
    require_auth(request)
    return _scheduler_public_state()


@app.post("/api/alerts/settings")
async def alerts_settings(request: Request):
    require_auth(request)
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    _save_scheduler_settings(payload if isinstance(payload, dict) else {})
    return _scheduler_public_state()


@app.post("/api/alerts/scan-now")
async def alerts_scan_now(request: Request):
    require_auth(request)
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    settings = _scheduler_settings()
    if isinstance(payload, dict):
        settings.update({k: v for k, v in payload.items() if k in settings})
    result = _start_scan_background("manual", None, settings)
    state = _scheduler_public_state()
    state.update(result)
    return state


@app.post("/api/alerts/read")
async def alerts_read(request: Request):
    require_auth(request)
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    conn = db()
    if isinstance(payload, dict) and payload.get("id"):
        conn.execute("UPDATE alerts SET read_at=? WHERE id=? AND read_at IS NULL",
                     (_iso_now(), int(payload["id"])))
    else:
        conn.execute("UPDATE alerts SET read_at=? WHERE read_at IS NULL", (_iso_now(),))
    conn.commit(); conn.close()
    return _scheduler_public_state()


@app.api_route("/api/cron/scan", methods=["GET", "POST"])
async def cron_scan(request: Request, force: int = 0):
    secret = CRON_SECRET or APP_PASSWORD
    if not secret:
        raise HTTPException(status_code=400, detail="Configura CRON_SECRET para usar el cron externo")
    provided = (request.headers.get("x-cron-secret") or request.headers.get("x-app-password")
                or request.query_params.get("key") or "")
    if not hmac.compare_digest(str(provided), str(secret)):
        raise HTTPException(status_code=401, detail="Secreto de cron incorrecto")
    settings = _scheduler_settings()
    if force:
        result = _start_scan_background("cron", None, settings)
        return {"ok": True, **result, "nextRun": _next_scheduled_run(settings)}
    due = _due_scheduled_slot(settings)
    if due:
        slot_key, slot = due
        result = _start_scan_background("cron", slot_key, settings)
        return {"ok": True, "due": slot_key, **result, "nextRun": _next_scheduled_run(settings)}
    return {"ok": True, "due": None, "running": bool(_SCAN_STATE.get("running")),
            "nextRun": _next_scheduled_run(settings), "message": "Sin escaneo debido ahora"}



# ================= V29: radar proveedor + tablero live + auditoría =================
# FootballOddsAPI: /value y /early dan value contra Pinnacle/Betfair sin margen
# en 100+ ligas con 1 llamada; /odds live da todos los feeds para consenso.
# Con clave "demo": 15 min de retraso, value capado y filtros ignorados, así que
# todo sale marcado demo=True y la app lo trata como simulación con stake 0.
SPAIN_FEEDS = {
    "betsson": ("betsson", "Betsson.es (feed, confirmar)"),
    "williamhill": ("williamhill", "William Hill.es (feed, confirmar)"),
    "betclic": ("betclic_es", "Betclic.es (feed, confirmar)"),
    "playtech": ("marca", "Marca Apuestas (feed Playtech, confirmar)"),
}
_LIVE_LAST_FAIR = {}
_LIVE_FREEZE = {}


def _football_odds_demo():
    return KEYS.get("footballOdds") == "demo"


def _median(values):
    vals = sorted(values)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def _provider_pick(bet, kind):
    feed = str(bet.get("feed") or "")
    if feed not in SPAIN_FEEDS:
        return None
    odds = _num(bet.get("odds"))
    fair_odds = _num(bet.get("fair")) or _num(bet.get("estimate"))
    if not odds or odds <= 1.05 or odds > 3.20 or not fair_odds or fair_odds <= 1:
        return None
    value = (_num(bet.get("value")) or 0) / 100
    if not value:
        value = odds / fair_odds - 1
    if value < 0.025:
        return None
    kickoff_ms = _num(bet.get("kickoff"))
    if kickoff_ms and kickoff_ms < time.time() * 1000 + 10 * 60 * 1000:
        return None
    market_raw = str(bet.get("market") or "")
    side_raw = str(bet.get("side") or "")
    line = _num(bet.get("line"))
    home, away = str(bet.get("home") or ""), str(bet.get("away") or "")
    if market_raw == "ou" and line is not None:
        market, market_key = "Goles", "totals"
        side = "A" if side_raw == "over" else "B"
        selection = "Goles %s %s" % ("Over" if side == "A" else "Under", ("%g" % line))
        handicap_point = None
    elif market_raw == "ah" and line is not None:
        market, market_key = "Hándicap", "spreads"
        side = "A" if side_raw == "home" else "B"
        handicap_point = line if side == "A" else -line
        team = home if side == "A" else away
        selection = "Hándicap %s %s" % (team, _fmt_point_server(handicap_point))
    elif market_raw == "1x2":
        market, market_key, side, handicap_point = "1X2", "h2h", side_raw, None
        selection = "1X2 " + {"home": home, "draw": "Empate", "away": away}.get(side_raw, side_raw)
    else:
        return None
    fair = 1 / fair_odds
    # Recorte prudente: el value del proveedor no se cree entero.
    haircut = 0.55 if kind == "value" else 0.35
    calibrated_edge = min(value * haircut, 0.10)
    calibrated = _clamp((1 + calibrated_edge) / odds, 0.01, 0.97)
    if calibrated > fair:
        calibrated = fair
        calibrated_edge = calibrated * odds - 1
    demo = _football_odds_demo()
    book_key, book = SPAIN_FEEDS[feed]
    updated = _num(bet.get("updated")) or _num(bet.get("found"))
    score = 65 + min(max(calibrated_edge, 0), 0.12) * 220 + calibrated * 10 + (6 if kind == "value" else 0)
    reason = ("Value temprano sin Pinnacle todavía; confirmar en la .es" if kind == "early"
              else "Value vs Pinnacle/Betfair en feed; confirmar cuota exacta en la .es")
    if demo:
        reason = "SIMULACIÓN demo (15 min tarde, value capado). " + reason
    return {
        "id": "fo:%s|%s|%s|%s|%s" % (bet.get("fixture_id"), market_raw, line, side_raw, feed),
        "eventId": "fo:%s" % bet.get("fixture_id"),
        "match": "%s - %s" % (home, away), "home": home, "away": away,
        "league": ("%s · %s" % (bet.get("country"), bet.get("league"))).strip(" ·"),
        "leagueKey": "provider:%s" % bet.get("league_id"),
        "date": _iso_ms(kickoff_ms) if kickoff_ms else None,
        "market": market, "marketKey": market_key, "point": line, "side": side,
        "handicapPoint": handicap_point, "selection": selection, "label": selection,
        "fair": fair, "modelProb": None, "calibratedProb": calibrated,
        "calibratedEdge": calibrated_edge, "ownEdge": None, "modelQuality": None,
        "price": odds, "effectivePrice": odds, "book": book, "bookKey": book_key,
        "updated": int(updated) if updated else None,
        "edge": value, "providerValue": value, "spainEdge": value,
        "secondSpainEdge": None, "betfairEdge": None, "generalEdge": value,
        "status": "REVISAR", "reason": reason, "cls": "warn", "score": score,
        "fairPrice": fair_odds, "minPrice": _ceil_cent(1.02 / calibrated) if calibrated else None,
        "secondSpainPrice": None, "secondSpainBook": None, "betfairPrice": None,
        "refBook": "Pinnacle/Betfair sin margen" if kind == "value" else "Estimación proveedor",
        "confidence": 0.9 if kind == "value" else 0.65, "stale": False,
        "source": "provider-" + kind, "feed": feed, "demo": demo,
        "correlationGroup": "goles", "strongModel": None, "offersSummary": [],
    }


# --- V29: radar gratuito OddsPapi ---
# Pinnacle+30 (referencia sharp sin margen) contra Bet365.es en las ligas
# prioritarias con partidos en <24 h. Máx. 6 torneos = 4 peticiones por
# refresco (3 torneos/llamada y casa), caché 6 h para cuidar el plan gratis. Sin 1X2: goles, BTTS y AH.
_ODDSPAPI_PRIORITY = [
    ("spain", "laliga", 100), ("spain", "segunda", 92), ("spain", "copa-del-rey", 80),
    ("england", "premier-league", 99), ("england", "championship", 88),
    ("italy", "serie-a", 97), ("italy", "serie-b", 82),
    ("germany", "bundesliga", 97), ("france", "ligue-1", 95),
    ("netherlands", "eredivisie", 90), ("portugal", "primeira-liga", 90),
    ("international-clubs", "champions-league", 100),
    ("international-clubs", "europa-league", 94),
    ("international-clubs", "conference-league", 90),
    ("belgium", "first-division", 86), ("scotland", "premiership", 84),
    ("austria", "bundesliga", 84), ("switzerland", "super-league", 84),
    ("turkey", "super-lig", 86), ("greece", "super-league", 84),
    ("poland", "ekstraklasa", 82), ("denmark", "superliga", 84),
    ("norway", "eliteserien", 82), ("sweden", "allsvenskan", 82),
    ("finland", "veikkausliiga", 78), ("ireland", "premier-division", 76),
    ("czech-republic", "", 80), ("croatia", "", 80), ("serbia", "", 78),
    ("romania", "", 76), ("hungary", "", 76), ("ukraine", "", 76),
    ("brazil", "serie-a", 84), ("argentina", "", 82), ("mexico", "liga-mx", 82),
    ("usa", "mls", 80), ("japan", "j1-league", 78), ("south-korea", "k-league-1", 76),
    ("england", "league-one", 78), ("england", "league-two", 74),
    ("england", "fa-cup", 82), ("england", "efl-cup", 80),
    ("spain", "segunda-division", 92), ("germany", "2-bundesliga", 84),
    ("france", "ligue-2", 82), ("portugal", "liga-portugal", 90),
    ("belgium", "pro-league", 86), ("turkiye", "", 86), ("czechia", "", 80),
    ("united-states", "mls", 80), ("korea-republic", "", 76),
    ("israel", "", 78), ("cyprus", "", 74), ("south-africa", "", 74),
    ("egypt", "", 72), ("morocco", "", 72), ("saudi-arabia", "", 78),
    ("australia", "a-league", 76), ("colombia", "", 76), ("peru", "", 72),
]
_ODDSPAPI_MARKETS = {
    "104": ("Ambos marcan", "btts", None, ("Ambos marcan Sí", "Ambos marcan No")),
    "108": ("Goles", "totals", 1.5, ("Goles Over 1.5", "Goles Under 1.5")),
    "1010": ("Goles", "totals", 2.5, ("Goles Over 2.5", "Goles Under 2.5")),
    "1012": ("Goles", "totals", 3.5, ("Goles Over 3.5", "Goles Under 3.5")),
    "1060": ("Hándicap", "spreads", -1.5, None), "1062": ("Hándicap", "spreads", -1.25, None),
    "1064": ("Hándicap", "spreads", -1.0, None), "1066": ("Hándicap", "spreads", -0.75, None),
    "1068": ("Hándicap", "spreads", -0.5, None), "1070": ("Hándicap", "spreads", -0.25, None),
    "1072": ("Hándicap", "spreads", 0.0, None), "1074": ("Hándicap", "spreads", 0.25, None),
    "1076": ("Hándicap", "spreads", 0.5, None),
}


def _oddspapi_price(book, market_id, outcome_id):
    try:
        outcome = (((book or {}).get("markets") or {}).get(str(market_id)) or {}).get("outcomes", {}).get(str(outcome_id)) or {}
        for player in (outcome.get("players") or {}).values():
            if player.get("active") is False:
                continue
            price = _num(player.get("price"))
            if price and price > 1.01:
                changed = _parse_dt(player.get("changedAt"))
                return price, int(changed.timestamp() * 1000) if changed else None
    except Exception:
        pass
    return None, None


def _oddspapi_fixtures(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("fixtures", "data", "results"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


async def _oddspapi_free_picks(force=False):
    if not KEYS.get("oddsPapi"):
        return {"kind": "value", "demo": False, "disabled": True, "sourceMode": "disabled",
                "totalBets": 0, "leagues": 0, "picks": [], "source": "none", "age_seconds": 0}
    cat = await cached_fetch("oddspapi:tournaments:v30", 24 * 3600, 0, "oddsPapi",
        "https://api.oddspapi.io/v4/tournaments", {},
        {"apiKey": KEYS["oddsPapi"], "sportId": 10, "language": "en"}, cost=1)
    ranked = []
    for t in _oddspapi_fixtures(cat.get("data")):
        upcoming = _num(t.get("upcomingFixtures")) or 0 if isinstance(t, dict) else 0
        if not isinstance(t, dict) or not upcoming:
            continue
        slug = str(t.get("tournamentSlug") or "").lower()
        category = str(t.get("categorySlug") or "").lower()
        name = str(t.get("tournamentName") or "").lower()
        if any(bad in slug or bad in name for bad in ("women", "u17", "u19", "u20", "u21", "u23", "reserve", "youth", "friendly", "virtual", "esports", "futsal", "beach", "indoor")):
            continue
        score = 0
        for cat_want, slug_want, points in _ODDSPAPI_PRIORITY:
            if category == cat_want and (not slug_want or slug_want in slug):
                score = max(score, points)
        if not score:
            # V30: relleno con todo el catálogo. Antes, en parón de ligas
            # grandes, el radar se quedaba en 2 ligas aunque hubiera fútbol.
            score = 38 + min(upcoming, 20)
            if any(x in slug or x in name for x in ("cup", "copa", "trophy")):
                score -= 6
            if any(x in slug for x in ("-2", "-3", "division-2", "division-3", "league-2", "league-3")):
                score -= 8
        ranked.append((score, upcoming, t))
    ranked.sort(key=lambda x: (-x[0], -x[1]))
    _remaining = _quota_real("oddsApi").get("remaining")
    _radar_limit = 12 if (_remaining is not None and _remaining < 30) else 9
    chosen = [t for _, _, t in ranked[:_radar_limit]]
    priority_matched = sum(1 for score, _, _ in ranked if score >= 70)
    catalog_with_upcoming = len(ranked)
    picks, seen_fixtures = [], set()
    now_ms = time.time() * 1000
    for start in range(0, len(chosen), 3):
        batch = chosen[start:start + 3]
        ids = ",".join(str(t.get("tournamentId")) for t in batch)
        books_data = {}
        for bookmaker in ("pinnacle+30", "bet365.es"):
            res = await cached_fetch("oddspapi:obt:v30:%s:%s" % (bookmaker, ids), 8 * 3600,
                1 if force else 0, "oddsPapi", "https://api.oddspapi.io/v4/odds-by-tournaments", {},
                {"apiKey": KEYS["oddsPapi"], "tournamentIds": ids, "bookmaker": bookmaker,
                 "language": "en", "verbosity": 3}, cost=1)
            books_data[bookmaker] = {str(f.get("fixtureId")): f for f in _oddspapi_fixtures(res.get("data")) if isinstance(f, dict)}
            await asyncio.sleep(0.55)
        if not any((f.get("bookmakerOdds") or {}).get("bet365.es") for f in books_data["bet365.es"].values()):
            res = await cached_fetch("oddspapi:obt:v30:bet365:%s" % ids, 8 * 3600,
                1 if force else 0, "oddsPapi", "https://api.oddspapi.io/v4/odds-by-tournaments", {},
                {"apiKey": KEYS["oddsPapi"], "tournamentIds": ids, "bookmaker": "bet365",
                 "language": "en", "verbosity": 3}, cost=1)
            books_data["bet365.es"] = {str(f.get("fixtureId")): f for f in _oddspapi_fixtures(res.get("data")) if isinstance(f, dict)}
            await asyncio.sleep(0.55)
        tournament_names = {str(t.get("tournamentId")): "%s · %s" % (t.get("categoryName") or "", t.get("tournamentName") or "") for t in batch}
        for fixture_id, sharp_fixture in books_data["pinnacle+30"].items():
            soft_fixture = books_data["bet365.es"].get(fixture_id)
            if not soft_fixture:
                continue
            sharp = (sharp_fixture.get("bookmakerOdds") or {}).get("pinnacle+30") or {}
            soft = ((soft_fixture.get("bookmakerOdds") or {}).get("bet365.es")
                    or (soft_fixture.get("bookmakerOdds") or {}).get("bet365") or {})
            if not sharp or not soft:
                continue
            home = str(sharp_fixture.get("participant1Name") or soft_fixture.get("participant1Name") or "")
            away = str(sharp_fixture.get("participant2Name") or soft_fixture.get("participant2Name") or "")
            start_dt = _parse_dt(sharp_fixture.get("startTime") or soft_fixture.get("startTime"))
            if not home or not away or not start_dt or start_dt.timestamp() * 1000 < now_ms + 10 * 60 * 1000 or start_dt.timestamp() * 1000 > now_ms + 72 * 3600 * 1000:
                continue
            seen_fixtures.add(fixture_id)
            for market_id, (market, market_key, point, labels) in _ODDSPAPI_MARKETS.items():
                sharp_prices = [_oddspapi_price(sharp, market_id, int(market_id) + i)[0] for i in (0, 1)]
                if not all(sharp_prices):
                    continue
                over = sum(1 / x for x in sharp_prices)
                for side_index in (0, 1):
                    price, updated = _oddspapi_price(soft, market_id, int(market_id) + side_index)
                    if not price or price < 1.10 or price > 3.20:
                        continue
                    fair = (1 / sharp_prices[side_index]) / over
                    raw_edge = fair * price - 1
                    if raw_edge < 0.025 or raw_edge > 0.25:
                        continue
                    calibrated_edge = min(raw_edge * 0.65, 0.10)
                    calibrated = min(fair, _clamp((1 + calibrated_edge) / price, 0.01, 0.97))
                    calibrated_edge = calibrated * price - 1
                    if labels:
                        selection = labels[side_index]
                        handicap_point = None
                    else:
                        handicap_point = point if side_index == 0 else -point
                        selection = "Hándicap %s %s" % (home if side_index == 0 else away, _fmt_point_server(handicap_point))
                    picks.append({
                        "id": "op:%s|%s|%s" % (fixture_id, market_id, side_index),
                        "eventId": "op:%s" % fixture_id,
                        "match": "%s - %s" % (home, away), "home": home, "away": away,
                        "league": tournament_names.get(str(sharp_fixture.get("tournamentId")), "OddsPapi"),
                        "leagueKey": "oddspapi:%s" % sharp_fixture.get("tournamentId"),
                        "date": start_dt.isoformat(), "market": market, "marketKey": market_key,
                        "point": point, "side": "A" if side_index == 0 else "B",
                        "handicapPoint": handicap_point, "selection": selection, "label": selection,
                        "fair": fair, "modelProb": None, "calibratedProb": calibrated,
                        "calibratedEdge": calibrated_edge, "ownEdge": None, "modelQuality": None,
                        "price": price, "effectivePrice": price,
                        "book": "Bet365.es (OddsPapi, confirmar)", "bookKey": "bet365_es",
                        "updated": updated or int(now_ms), "edge": raw_edge,
                        "providerValue": raw_edge, "spainEdge": raw_edge,
                        "secondSpainEdge": None, "betfairEdge": None, "generalEdge": raw_edge,
                        "status": "REVISAR",
                        "reason": "Bet365.es contra Pinnacle+30 sin margen (OddsPapi gratis); confirma la cuota exacta en bet365.es",
                        "cls": "warn", "score": 68 + min(max(calibrated_edge, 0), 0.12) * 220 + calibrated * 10,
                        "fairPrice": 1 / fair if fair else None,
                        "minPrice": _ceil_cent(1.02 / calibrated) if calibrated else None,
                        "secondSpainPrice": None, "secondSpainBook": None, "betfairPrice": None,
                        "refBook": "Pinnacle+30 sin margen", "confidence": 0.9, "stale": False,
                        "source": "oddspapi-free", "feed": "bet365.es", "demo": False,
                        "correlationGroup": "goles", "strongModel": None, "offersSummary": [],
                    })
    picks.sort(key=lambda x: x.get("score") or 0, reverse=True)
    return {"kind": "value", "demo": False, "sourceMode": "oddspapi-free",
            "totalBets": len(seen_fixtures), "fixtures": len(seen_fixtures),
            "leagues": len(chosen),
            "leagueNames": ["%s · %s" % (t.get("categoryName") or "", t.get("tournamentName") or "") for t in chosen],
            "priorityMatched": priority_matched,
            "catalogWithUpcoming": catalog_with_upcoming,
            "picks": picks[:60], "source": "oddsPapi", "age_seconds": 0}



async def _provider_picks(kind, force=False):
    kind = "early" if kind == "early" else "value"
    demo = _football_odds_demo()
    if demo:
        if kind == "early":
            return {"kind": "early", "demo": False, "sourceMode": "oddspapi-free",
                    "totalBets": 0, "leagues": 0, "picks": [], "source": "oddsPapi", "age_seconds": 0}
        return await _oddspapi_free_picks(force=force)
    params = {}
    if not demo:
        # Con clave de pago sí filtramos en servidor: solo feeds españoles.
        params = {"feed": ",".join(SPAIN_FEEDS.keys()), "min_value": 2.5, "max_odds": 3.2}
    res = await cached_fetch("provider-%s:v30" % kind, 600 if kind == "value" else 1800,
                             1 if force else 0, "footballOdds",
                             "https://footballoddsapi.com/v1/" + kind,
                             {"X-Api-Key": KEYS["footballOdds"]}, params, cost=1)
    bets = (res.get("data") or {}).get("bets") or []
    picks, leagues = [], set()
    for bet in bets:
        if bet.get("league_id") is not None:
            leagues.add(bet.get("league_id"))
        pick = _provider_pick(bet, kind)
        if pick:
            picks.append(pick)
    picks.sort(key=lambda p: p.get("score") or 0, reverse=True)
    return {"kind": kind, "demo": demo, "sourceMode": "footballodds-paid", "totalBets": len(bets),
            "leagues": len(leagues), "picks": picks[:60],
            "source": res.get("source"), "age_seconds": res.get("age_seconds")}


@app.get("/api/provider-value")
async def provider_value(request: Request, kind: str = "value", force: int = 0):
    require_auth(request)
    return {"source": "footballOdds", "age_seconds": 0,
            "data": await _provider_picks(kind, force=bool(force))}


def _audit_bucket(value_pct):
    v = _num(value_pct) or 0
    return "<3%" if v < 3 else "3-5%" if v < 5 else "5-8%" if v < 8 else "8%+"


def _audit_aggregate(bets, kind):
    groups = {}
    total = 0
    for bet in bets:
        if str(bet.get("feed") or "") not in SPAIN_FEEDS:
            continue
        profit = _num(bet.get("profit"))
        if profit is None:
            continue
        total += 1
        odds, close = _num(bet.get("odds")), _num(bet.get("close"))
        clv = (odds / close - 1) if odds and close and close > 1 else None
        for group_kind, name in (("feed", bet.get("feed")), ("market", bet.get("market")),
                                 ("value", _audit_bucket(bet.get("value")))):
            key = (group_kind, str(name))
            g = groups.setdefault(key, {"kind": kind, "group": group_kind, "name": str(name),
                                        "n": 0, "profit": 0.0, "clvSum": 0.0, "clvN": 0, "beat": 0})
            g["n"] += 1
            g["profit"] += profit
            if clv is not None:
                g["clvSum"] += clv
                g["clvN"] += 1
                g["beat"] += 1 if clv > 0 else 0
    rows = []
    for g in groups.values():
        rows.append({"kind": g["kind"], "group": g["group"], "name": g["name"], "n": g["n"],
                     "profit": round(g["profit"], 2),
                     "yieldPct": g["profit"] / g["n"] if g["n"] else None,
                     "clvAvg": g["clvSum"] / g["clvN"] if g["clvN"] else None,
                     "beatClosePct": g["beat"] / g["clvN"] if g["clvN"] else None})
    rows.sort(key=lambda r: (r["group"], -r["n"]))
    return {"kind": kind, "settledSpain": total, "rows": rows}


@app.get("/api/provider-audit")
async def provider_audit(request: Request, force: int = 0):
    require_auth(request)
    out = {"demo": _football_odds_demo(), "audits": []}
    if out["demo"]:
        return {"source": "disabled-demo", "age_seconds": 0, "data": out}
    for kind in ("value", "early"):
        params = {"status": "settled"}
        if not out["demo"]:
            params["feed"] = ",".join(SPAIN_FEEDS.keys())
        res = await cached_fetch("provider-audit-%s:v30" % kind, 6 * 3600,
                                 1 if force else 0, "footballOdds",
                                 "https://footballoddsapi.com/v1/" + kind,
                                 {"X-Api-Key": KEYS["footballOdds"]}, params, cost=1)
        bets = (res.get("data") or {}).get("bets") or []
        audit = _audit_aggregate(bets, kind)
        audit["totalSettled"] = len(bets)
        out["audits"].append(audit)
    return {"source": "footballOdds", "age_seconds": 0, "data": out}


def _settle_profit(market, line, side, odds, home_goals, away_goals):
    """Beneficio por unidad con líneas cuarto (media ganada/perdida)."""
    if market == "1x2":
        won = (side == "home" and home_goals > away_goals) or \
              (side == "draw" and home_goals == away_goals) or \
              (side == "away" and away_goals > home_goals)
        return (odds - 1) if won else -1.0
    if line is None:
        return None
    frac = abs(line * 4) % 2
    lines = [line - 0.25, line + 0.25] if frac == 1 else [line]
    total = 0.0
    for part in lines:
        if market == "ou":
            diff = (home_goals + away_goals - part) if side == "over" else (part - home_goals - away_goals)
        else:  # ah, line es hándicap local
            diff = (home_goals - away_goals + part) if side == "home" else (away_goals - home_goals - part)
        total += (odds - 1) if diff > 0 else 0.0 if diff == 0 else -1.0
    return total / len(lines)


def _record_live_signals(signals):
    conn = db()
    bucket = int(time.time() // 600)
    for sig in signals:
        fingerprint = hashlib.sha256(("|".join(str(sig.get(k) or "") for k in
                                      ("fixtureId", "marketRaw", "line", "sideRaw", "feed")) + "|" + str(bucket)).encode()).hexdigest()
        conn.execute(
            "INSERT OR IGNORE INTO live_signals(fingerprint, created_at, fixture_id, kickoff_ms, league, "
            "match_name, market, line, side, selection, feed, book, odds, fair, edge, demo, payload) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (fingerprint, _iso_now(), str(sig.get("fixtureId")), sig.get("kickoffMs"), sig.get("league"),
             sig.get("match"), sig.get("marketRaw"), sig.get("line"), sig.get("sideRaw"),
             sig.get("selection"), sig.get("feed"), sig.get("book"), sig.get("price"),
             sig.get("fair"), sig.get("edge"), 1 if sig.get("demo") else 0, json.dumps(sig)))
    conn.commit(); conn.close()


async def _live_board(force=False):
    demo = _football_odds_demo()
    if demo:
        return {"demo": True, "disabled": True, "fixtures": 0, "leagues": 0,
                "signals": [], "frozen": 0, "threshold": 0.04,
                "source": "disabled-demo", "age_seconds": 0}
    params = {} if demo else {"status": "live"}
    res = await cached_fetch("live-board:v30", 60 if demo else 20, 1 if force else 0,
                             "footballOdds", "https://footballoddsapi.com/v1/odds",
                             {"X-Api-Key": KEYS["footballOdds"]}, params, cost=1)
    fixtures = [f for f in ((res.get("data") or {}).get("fixtures") or [])
                if (f.get("status") or "") == "live"]
    now_ms = time.time() * 1000
    threshold = 0.05 if demo else 0.04
    max_age_ms = (20 * 60 * 1000) if demo else (120 * 1000)
    signals, frozen = [], 0
    for fixture in fixtures:
        consensus, spain_offers = {}, []
        for feed, odds in (fixture.get("odds") or {}).items():
            if not isinstance(odds, dict):
                continue
            updated = _num(odds.get("updated"))
            pairs = []
            prices = odds.get("1x2")
            if isinstance(prices, list) and len(prices) == 3 and all(_num(p) and p > 1 for p in prices):
                over = sum(1 / p for p in prices)
                for side_raw, price in zip(("home", "draw", "away"), prices):
                    pairs.append(("1x2", None, side_raw, price, (1 / price) / over))
            for market_raw, keys in (("ah", ("home", "away")), ("ou", ("over", "under"))):
                block = odds.get(market_raw)
                if not isinstance(block, dict):
                    continue
                lines = block.get("lines") or []
                first, second = block.get(keys[0]) or [], block.get(keys[1]) or []
                for idx, line in enumerate(lines):
                    if idx >= len(first) or idx >= len(second):
                        continue
                    p1, p2 = _num(first[idx]), _num(second[idx])
                    if not p1 or not p2 or p1 <= 1 or p2 <= 1:
                        continue
                    over = 1 / p1 + 1 / p2
                    pairs.append((market_raw, _num(line), keys[0], p1, (1 / p1) / over))
                    pairs.append((market_raw, _num(line), keys[1], p2, (1 / p2) / over))
            for market_raw, line, side_raw, price, fair in pairs:
                key = (market_raw, line, side_raw)
                if feed in SPAIN_FEEDS:
                    spain_offers.append({"feed": feed, "marketRaw": market_raw, "line": line,
                                         "sideRaw": side_raw, "price": price, "updated": updated})
                else:
                    consensus.setdefault(key, []).append(fair)
        best_by_market = {}
        for offer in spain_offers:
            key = (offer["marketRaw"], offer["line"], offer["sideRaw"])
            fairs = consensus.get(key) or []
            if len(fairs) < 5 or not (1.08 <= offer["price"] <= 3.50):
                continue
            if offer["updated"] and now_ms - offer["updated"] > max_age_ms:
                continue
            fair = _median(fairs)
            if not fair:
                continue
            freeze_key = str(fixture.get("fixture_id"))
            last = _LIVE_LAST_FAIR.get((freeze_key,) + key)
            if last and now_ms - last[1] < 180 * 1000 and abs(fair - last[0]) > 0.12:
                _LIVE_FREEZE[freeze_key] = now_ms + 120 * 1000
            _LIVE_LAST_FAIR[(freeze_key,) + key] = (fair, now_ms)
            if _LIVE_FREEZE.get(freeze_key, 0) > now_ms:
                frozen += 1
                continue
            edge = fair * offer["price"] - 1
            if edge < threshold or edge > 0.20:
                continue
            home, away = str(fixture.get("home") or ""), str(fixture.get("away") or "")
            if offer["marketRaw"] == "ou":
                market = "Goles"
                selection = "Goles %s %s" % ("Over" if offer["sideRaw"] == "over" else "Under",
                                             ("%g" % offer["line"]))
            elif offer["marketRaw"] == "ah":
                market = "Hándicap"
                handicap = offer["line"] if offer["sideRaw"] == "home" else -offer["line"]
                selection = "Hándicap %s %s" % (home if offer["sideRaw"] == "home" else away,
                                                _fmt_point_server(handicap))
            else:
                market = "1X2"
                selection = "1X2 " + {"home": home, "draw": "Empate", "away": away}.get(offer["sideRaw"], "")
            book_key, book = SPAIN_FEEDS[offer["feed"]]
            sig = {
                "fixtureId": fixture.get("fixture_id"), "kickoffMs": _num(fixture.get("kickoff")),
                "match": "%s - %s" % (home, away), "home": home, "away": away,
                "league": ("%s · %s" % (fixture.get("country"), fixture.get("league"))).strip(" ·"),
                "market": market, "marketRaw": offer["marketRaw"], "line": offer["line"],
                "sideRaw": offer["sideRaw"], "selection": selection,
                "price": offer["price"], "book": book, "bookKey": book_key, "feed": offer["feed"],
                "fair": fair, "edge": edge, "feeds": len(fairs),
                "updated": int(offer["updated"]) if offer["updated"] else None,
                "minPrice": _ceil_cent(1.02 / fair), "demo": demo,
                "stakePct": 0 if demo else min(0.005, max(0, edge / (offer["price"] - 1)) * 0.12),
                "verdict": "SIMULACIÓN DEMO" if demo else "REVISAR EN LA .ES",
            }
            current = best_by_market.get(market)
            if not current or sig["edge"] > current["edge"]:
                best_by_market[market] = sig
        signals.extend(best_by_market.values())
    signals.sort(key=lambda x: x.get("edge") or 0, reverse=True)
    signals = signals[:20]
    if signals:
        _record_live_signals(signals)
    return {"demo": demo, "fixtures": len(fixtures),
            "leagues": len({f.get("league_id") for f in fixtures}),
            "signals": signals, "frozen": frozen, "threshold": threshold,
            "source": res.get("source"), "age_seconds": res.get("age_seconds")}


@app.get("/api/live-board")
async def live_board(request: Request, force: int = 0):
    require_auth(request)
    return {"source": "footballOdds", "age_seconds": 0, "data": await _live_board(force=bool(force))}


@app.get("/api/live-signals")
async def live_signals(request: Request, settle: int = 0):
    require_auth(request)
    if settle:
        conn = db()
        pending = conn.execute(
            "SELECT id, fixture_id, kickoff_ms, market, line, side, odds FROM live_signals "
            "WHERE result='pendiente' AND kickoff_ms IS NOT NULL AND kickoff_ms < ? LIMIT 40",
            ((time.time() - 2.5 * 3600) * 1000,)).fetchall()
        conn.close()
        by_date = {}
        for row in pending:
            day = datetime.datetime.fromtimestamp(row[2] / 1000, datetime.timezone.utc).date().isoformat()
            by_date.setdefault(day, []).append(row)
        for day, rows in by_date.items():
            try:
                res = await cached_fetch("provider-fixtures:v28:" + day, 6 * 3600, 0,
                                         "footballOdds", "https://footballoddsapi.com/v1/fixtures",
                                         {"X-Api-Key": KEYS["footballOdds"]}, {"date": day}, cost=1)
            except Exception:
                continue
            finished = {str(f.get("fixture_id")): f for f in ((res.get("data") or {}).get("fixtures") or [])
                        if (f.get("status") or "") == "finished"}
            conn = db()
            for row in rows:
                fixture = finished.get(str(row[1]))
                if not fixture:
                    continue
                hg, ag = _num(fixture.get("home_score")), _num(fixture.get("away_score"))
                if hg is None or ag is None:
                    continue
                profit = _settle_profit(row[3], row[4], row[5], row[6], int(hg), int(ag))
                if profit is None:
                    continue
                result = "ganada" if profit > 0.01 else "perdida" if profit < -0.99 else \
                    "media ganada" if profit > 0 else "media perdida" if profit < 0 else "nula"
                conn.execute("UPDATE live_signals SET result=?, profit=?, home_goals=?, away_goals=? WHERE id=?",
                             (result, profit, int(hg), int(ag), row[0]))
            conn.commit(); conn.close()
    conn = db()
    rows = conn.execute(
        "SELECT id, created_at, league, match_name, selection, book, odds, fair, edge, demo, result, profit, "
        "home_goals, away_goals FROM live_signals ORDER BY id DESC LIMIT 60").fetchall()
    summary_rows = conn.execute(
        "SELECT demo, COUNT(*), SUM(CASE WHEN profit IS NOT NULL THEN 1 ELSE 0 END), "
        "COALESCE(SUM(profit),0) FROM live_signals GROUP BY demo").fetchall()
    conn.close()
    signals = [{"id": r[0], "createdAt": r[1], "league": r[2], "match": r[3], "selection": r[4],
                "book": r[5], "odds": r[6], "fair": r[7], "edge": r[8], "demo": bool(r[9]),
                "result": r[10], "profit": r[11], "homeGoals": r[12], "awayGoals": r[13]} for r in rows]
    summary = [{"demo": bool(r[0]), "total": r[1], "settled": r[2] or 0,
                "profitUnits": round(r[3] or 0, 2),
                "yieldPct": (r[3] / r[2]) if r[2] else None} for r in summary_rows]
    return {"source": "db", "age_seconds": 0, "data": {"signals": signals, "summary": summary}}

# --- Futuros de temporada Odds-API.io V37 ---
# Integra todos los mercados season que devuelva la API: equipos y jugadores.
# No se hardcodea una lista cerrada de mercados; el catálogo solo ordena competiciones.
_FUTURES_CATALOG = [
    ("spain-laliga", "LaLiga", True), ("spain-segunda-division", "Segunda", True),
    ("spain-copa-del-rey", "Copa del Rey", True),
    ("england-premier-league", "Premier League", True), ("england-championship", "Championship", True),
    ("england-league-one", "League One", False), ("england-league-two", "League Two", False),
    ("england-fa-cup", "FA Cup", False), ("england-efl-cup", "EFL Cup", False),
    ("italy-serie-a", "Serie A", True), ("italy-serie-b", "Serie B", False),
    ("italy-coppa-italia", "Coppa Italia", False),
    ("germany-bundesliga", "Bundesliga", True), ("germany-2-bundesliga", "Bundesliga 2", False),
    ("germany-dfb-pokal", "DFB Pokal", False),
    ("france-ligue-1", "Ligue 1", True), ("france-ligue-2", "Ligue 2", False),
    ("france-coupe-de-france", "Copa de Francia", False),
    ("netherlands-eredivisie", "Eredivisie", True), ("portugal-liga-portugal", "Primeira Liga", True),
    ("belgium-pro-league", "Bélgica", False), ("scotland-premiership", "Escocia", False),
    ("austria-bundesliga", "Austria", False), ("switzerland-super-league", "Suiza", False),
    ("turkiye-super-lig", "Turquía", False), ("greece-super-league", "Grecia", False),
    ("international-clubs-champions-league", "Champions League", True),
    ("international-clubs-europa-league", "Europa League", True),
    ("international-clubs-conference-league", "Conference League", True),
    ("brazil-serie-a", "Brasil Serie A", False), ("argentina-liga-profesional", "Argentina", False),
    ("mexico-liga-mx", "Liga MX", False), ("usa-mls", "MLS", False),
    ("japan-j1-league", "Japón J1", False), ("south-korea-k-league-1", "Corea del Sur", False),
    ("australia-a-league", "Australia A-League", False), ("saudi-arabia-pro-league", "Arabia Saudí", False),
]
_FUTURES_CATALOG_MAP = {slug: {"slug": slug, "label": label, "priority": priority}
                        for slug, label, priority in _FUTURES_CATALOG}
_FUTURES_MARKET_LABELS = {
    "winner": "Ganador", "top goalscorer": "Máximo goleador", "top assists": "Máximo asistente",
    "relegation": "Descenso", "direct relegation": "Descenso directo", "promotion": "Ascenso",
    "to reach final": "Llegar a la final", "league phase winner": "Ganador fase liga",
    "league phase top 8": "Top 8 fase liga", "top 2 finish": "Top 2", "top 4 finish": "Top 4",
    "top 5 finish": "Top 5", "top 6 finish": "Top 6", "top 10 finish": "Top 10",
}
_FUTURES_PLAYER_KEYS = {"top goalscorer", "top assists"}
_FUTURES_RELEGATION_WINNERS = {
    "spain-laliga": 3, "spain-segunda-division": 4, "england-premier-league": 3,
    "england-championship": 3, "england-league-one": 4, "england-league-two": 2,
    "italy-serie-a": 3, "italy-serie-b": 4, "germany-bundesliga": 3, "germany-2-bundesliga": 3,
    "france-ligue-1": 3, "france-ligue-2": 2, "netherlands-eredivisie": 3,
    "portugal-liga-portugal": 2, "scotland-premiership": 2, "switzerland-super-league": 2,
    "turkiye-super-lig": 4, "greece-super-league": 2,
}
_FUTURES_DIRECT_RELEGATION_WINNERS = {
    "germany-bundesliga": 2, "germany-2-bundesliga": 2, "france-ligue-1": 2,
    "netherlands-eredivisie": 2, "italy-serie-b": 3, "scotland-premiership": 1,
    "switzerland-super-league": 1,
}
_FUTURES_PROMOTION_WINNERS = {
    "england-championship": 3, "england-league-one": 3, "england-league-two": 4,
    "spain-segunda-division": 3, "italy-serie-b": 3, "germany-2-bundesliga": 3,
    "france-ligue-2": 3,
}

def _future_rows(payload, keys=()):
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in keys:
            rows = payload.get(key)
            if isinstance(rows, list):
                return [x for x in rows if isinstance(x, dict)]
        rows = payload.get("data")
        if isinstance(rows, list):
            return [x for x in rows if isinstance(x, dict)]
        if isinstance(rows, dict):
            for key in keys:
                nested = rows.get(key)
                if isinstance(nested, list):
                    return [x for x in nested if isinstance(x, dict)]
    return []

def _future_book_key(name):
    text = re.sub(r"[^a-z0-9]+", "_", str(name or "").strip().lower()).strip("_")
    return {
        "bet365": "bet365_es", "888sport_es": "sport888", "888sport": "sport888",
        "william_hill_es": "williamhill", "william_hill": "williamhill",
        "betclic_es": "betclic_es", "winamax_es": "winamax_es", "marca_apuestas": "marca",
        "betfair_exchange": "betfair_ex_eu", "betfair_es": "betfair_es",
        "betano_es": "betano_es", "codere_es": "codere_es", "luckia_es": "luckia_es",
        "sportium_es": "sportium_es", "versus_es": "versus_es", "kirolbet_es": "kirolbet_es",
    }.get(text, text)

def _future_is_spain_book(name):
    text = str(name or "").strip().lower()
    if text.endswith(" es") or text.endswith(" spain") or text.endswith(".es"):
        return True
    return text in {"bet365", "marca apuestas", "codere", "luckia", "sportium", "versus", "kirolbet", "retena"}

def _future_is_sharp_book(name):
    text = str(name or "").strip().lower()
    return text in {"pinnacle", "on sharp", "betfair exchange", "singbet", "sbobet", "ps3838", "sharp", "matchbook"}

def _future_market_label(key, name=""):
    raw = str(name or key or "").strip()
    low = raw.lower()
    if low in _FUTURES_MARKET_LABELS:
        return _FUTURES_MARKET_LABELS[low]
    m = re.fullmatch(r"top\s+(\d+)(?:\s+finish)?", low)
    if m:
        return "Top " + m.group(1)
    return raw[:1].upper() + raw[1:] if raw else "Mercado futuro"

def _future_market_type(key, runner_ids, participant_ids):
    low = str(key or "").lower()
    if low in _FUTURES_PLAYER_KEYS or any(x in low for x in ("goalscorer", "assists", "player", "mvp", "golden boot", "pichichi")):
        return "player"
    if participant_ids and runner_ids:
        inside = sum(1 for pid in runner_ids if pid in participant_ids)
        if inside == 0:
            return "player"
        if inside < len(runner_ids) * 0.7:
            return "mixed"
    return "team"

def _future_median(values):
    vals = sorted(v for v in values if v is not None and math.isfinite(v))
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2.0

def _future_weighted_median(pairs):
    vals = sorted((float(v), float(w)) for v, w in pairs if v is not None and w > 0)
    if not vals:
        return None
    total = sum(w for _, w in vals)
    acc = 0.0
    for value, weight in vals:
        acc += weight
        if acc >= total / 2.0:
            return value
    return vals[-1][0]

def _future_winners_count(key, league_slug, book_sums, runner_count, completeness):
    low = str(key or "").lower()
    m = re.fullmatch(r"top\s+(\d+)(?:\s+finish)?", low)
    if m:
        return max(1, int(m.group(1)))
    if low == "league phase top 8":
        return 8
    if low == "to reach final":
        return 2
    known = None
    if low in ("winner", "league phase winner") or low in _FUTURES_PLAYER_KEYS:
        known = 1
    elif low == "relegation":
        known = _FUTURES_RELEGATION_WINNERS.get(league_slug, 3)
    elif low == "direct relegation":
        known = _FUTURES_DIRECT_RELEGATION_WINNERS.get(league_slug, 2)
    elif low == "promotion":
        known = _FUTURES_PROMOTION_WINNERS.get(league_slug, 3)
    median_sum = _future_median(book_sums)
    estimated = None
    if median_sum:
        estimated = int(round(median_sum / 1.15))
        estimated = max(1, min(max(1, runner_count - 1), estimated))
    if known is not None:
        if estimated is not None and completeness >= 0.9 and abs(estimated - known) > 1:
            return estimated
        return known
    return estimated or 1

def _future_parse_competition(outright, odds_payload, include_markets=False):
    league_obj = outright.get("league") if isinstance(outright.get("league"), dict) else {}
    slug = str(league_obj.get("slug") or outright.get("leagueSlug") or "").strip()
    catalog = _FUTURES_CATALOG_MAP.get(slug) or {}
    label = catalog.get("label") or league_obj.get("name") or outright.get("name") or slug or "Competición"
    participants = []
    participant_ids = set()
    participant_names = {}
    for row in outright.get("participants") or []:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("id") or row.get("participantId") or row.get("name") or "").strip()
        name = str(row.get("name") or pid).strip()
        if pid and name:
            participants.append({"id": pid, "name": name})
            participant_ids.add(pid)
            participant_names[pid] = name
    bookmakers = odds_payload.get("bookmakers") if isinstance(odds_payload, dict) else {}
    if not isinstance(bookmakers, dict):
        bookmakers = {}
    market_books = {}
    market_names = {}
    for book, markets in bookmakers.items():
        if not isinstance(markets, list):
            continue
        for market in markets:
            if not isinstance(market, dict):
                continue
            key = str(market.get("name") or market.get("key") or "").strip()
            if not key:
                continue
            status = str(market.get("status") or "live").lower()
            if status in ("settled", "suspended", "closed", "finished"):
                continue
            runners = {}
            for runner in market.get("runners") or []:
                if not isinstance(runner, dict):
                    continue
                rstatus = str(runner.get("status") or "live").lower()
                if rstatus in ("settled", "suspended", "closed", "finished", "won", "lost", "void"):
                    continue
                pid = str(runner.get("participantId") or runner.get("id") or runner.get("name") or "").strip()
                name = str(runner.get("name") or participant_names.get(pid) or pid).strip()
                price = _num(runner.get("odds") if runner.get("odds") is not None else runner.get("price"))
                if pid and name and price and price > 1.01:
                    runners[pid] = {"id": pid, "name": name, "price": price}
            if len(runners) >= 2:
                market_names[key] = str(market.get("name") or key)
                updated = _parse_dt(market.get("updatedAt") or market.get("updated_at"))
                market_books.setdefault(key, []).append({
                    "book": str(book), "runners": runners,
                    "sumQ": sum(1.0 / r["price"] for r in runners.values()),
                    "updatedAt": market.get("updatedAt") or market.get("updated_at"),
                    "updatedMs": int(updated.timestamp() * 1000) if updated else None,
                })
    markets_out = []
    candidates = []
    total_runners = 0
    for key in sorted(market_books.keys(), key=lambda x: _future_market_label(x, market_names.get(x))):
        books = market_books[key]
        runner_ids = []
        runner_names = {}
        for entry in books:
            for pid, runner in entry["runners"].items():
                if pid not in runner_names:
                    runner_ids.append(pid)
                    runner_names[pid] = participant_names.get(pid) or runner["name"]
        market_type = _future_market_type(key, runner_ids, participant_ids)
        completeness_by_book = []
        for entry in books:
            if market_type == "team" and participant_ids:
                priced = sum(1 for pid in entry["runners"] if pid in participant_ids)
                completeness = priced / max(1, len(participant_ids))
            elif market_type == "player":
                completeness = 0.78 if len(entry["runners"]) >= 12 else 0.62 if len(entry["runners"]) >= 6 else 0.45
            else:
                completeness = 0.7
            entry["completeness"] = _clamp(completeness, 0.2, 1.0)
            completeness_by_book.append(entry["completeness"])
        completeness = _future_median(completeness_by_book) or 0.6
        winners = _future_winners_count(key, slug, [b["sumQ"] for b in books], len(runner_ids), completeness)
        for entry in books:
            entry["overround"] = entry["sumQ"] / winners - 1.0 if winners else None
            for runner in entry["runners"].values():
                runner["normalizedProb"] = _clamp((1.0 / runner["price"]) * winners / entry["sumQ"], 0.0005, 0.98) if entry["sumQ"] > 0 else None
        median_overround = _future_median([b.get("overround") for b in books])
        label_market = _future_market_label(key, market_names.get(key))
        runners_out = []
        for pid in runner_ids:
            offers = []
            for entry in books:
                runner = entry["runners"].get(pid)
                if not runner:
                    continue
                offers.append({
                    "book": entry["book"], "bookKey": _future_book_key(entry["book"]),
                    "price": runner["price"], "normalizedProb": runner.get("normalizedProb"),
                    "updatedAt": entry.get("updatedAt"), "updatedMs": entry.get("updatedMs"),
                    "spain": _future_is_spain_book(entry["book"]), "sharp": _future_is_sharp_book(entry["book"]),
                    "completeness": entry.get("completeness"), "overround": entry.get("overround"),
                })
            if not offers:
                continue
            offers.sort(key=lambda x: x["price"], reverse=True)
            spain_offers = [o for o in offers if o["spain"]]
            chosen = spain_offers[0] if spain_offers else offers[0]
            refs = [o for o in offers if o["book"] != chosen["book"] and o.get("normalizedProb")]
            weighted = []
            for offer in refs:
                weight = 3.0 if offer["sharp"] else 0.8 if offer["spain"] else 1.0
                weight *= 0.55 + 0.45 * (offer.get("completeness") or 0.6)
                weighted.append((offer["normalizedProb"], weight))
            consensus = _future_weighted_median(weighted)
            participant_type = "team" if pid in participant_ids else "player" if market_type in ("player", "mixed") else "team"
            raw_edge = consensus * chosen["price"] - 1.0 if consensus else None
            ref_probs = sorted(o["normalizedProb"] for o in refs)
            dispersion = 0.0
            if len(ref_probs) >= 4 and consensus:
                q1 = ref_probs[len(ref_probs) // 4]
                q3 = ref_probs[(3 * len(ref_probs)) // 4]
                dispersion = max(0.0, (q3 - q1) / consensus)
            elif len(ref_probs) >= 2 and consensus:
                dispersion = max(0.0, (ref_probs[-1] - ref_probs[0]) / consensus)
            sharp_refs = sum(1 for o in refs if o["sharp"])
            confidence = 0.34 + min(len(refs), 6) * 0.07 + (0.15 if sharp_refs else 0.0) + completeness * 0.15
            confidence -= min(0.2, dispersion * 0.18)
            if participant_type == "player":
                confidence -= 0.08
            if median_overround is not None and median_overround > 0.35:
                confidence -= 0.07
            confidence = _clamp(confidence, 0.2, 0.95)
            haircut = 0.62 if participant_type == "team" else 0.45
            haircut *= 0.65 + 0.35 * confidence
            if len(refs) < 2:
                haircut *= 0.7
            if median_overround is not None and median_overround > 0.35:
                haircut *= 0.8
            calibrated_edge = None
            calibrated_prob = None
            if raw_edge is not None:
                calibrated_edge = _clamp(raw_edge * haircut, -0.5, 0.12)
                calibrated_prob = _clamp((1.0 + calibrated_edge) / chosen["price"], 0.0005, 0.98)
            age_hours = None
            if chosen.get("updatedMs"):
                age_hours = max(0.0, (time.time() * 1000 - chosen["updatedMs"]) / 3600000.0)
            second_spain = next((o for o in spain_offers if o["book"] != chosen["book"]), None)
            second_spain_edge = consensus * second_spain["price"] - 1.0 if consensus and second_spain else None
            if not chosen["spain"]:
                verdict, cls, reason = "NO ENTRA", "muted", "La mejor cuota no está en una casa española; sirve como referencia"
            elif consensus is None:
                verdict, cls, reason = "SIN CONSENSO", "muted", "Solo hay una casa con esta selección"
            elif raw_edge is not None and raw_edge > 0.30:
                verdict, cls, reason = "REVISAR", "warn", "Value demasiado alto: posible cuota antigua o errónea"
            elif calibrated_edge is not None and calibrated_edge >= 0.04 and confidence >= 0.55 and (age_hours is None or age_hours <= 48):
                verdict, cls, reason = "REVISAR Y CONFIRMAR", "warn", "Supera el consenso sin margen tras recorte prudente"
            elif calibrated_edge is not None and calibrated_edge >= 0.025:
                verdict, cls, reason = "CERCA", "warn", "Cerca de value, todavía no claro"
            else:
                verdict, cls, reason = "SIN VALUE CLARO", "muted", "No supera el consenso con margen suficiente"
            score = (calibrated_edge or -0.1) * 1000 + confidence * 20 + (8 if chosen["spain"] else 0)
            if age_hours is not None and age_hours > 48:
                score -= 12
            if raw_edge is not None and raw_edge > 0.3:
                score -= 15
            ref_names = [o["book"] for o in refs if o["sharp"]][:2]
            ref_book = "Consenso " + str(len(refs)) + " casas" + ((" · " + ", ".join(ref_names)) if ref_names else "")
            runner_out = {
                "id": str(outright.get("id") or "") + "|" + key + "|" + pid,
                "eventId": str(outright.get("id") or ""), "outrightId": str(outright.get("id") or ""),
                "match": "Futuro · " + str(label), "league": label, "leagueKey": "future:" + slug,
                "leagueSlug": slug, "date": outright.get("date"),
                "market": "Futuros jugadores" if participant_type == "player" else "Futuros equipos",
                "marketKey": "future:" + key, "futureMarketKey": key, "futureMarketLabel": label_market,
                "participantId": pid, "participantName": runner_names[pid], "participantType": participant_type,
                "selection": label_market + ": " + runner_names[pid],
                "price": chosen["price"], "book": chosen["book"], "bookKey": chosen["bookKey"],
                "bestOverallPrice": offers[0]["price"], "bestOverallBook": offers[0]["book"],
                "bestSpainPrice": spain_offers[0]["price"] if spain_offers else None,
                "bestSpainBook": spain_offers[0]["book"] if spain_offers else None,
                "secondSpainPrice": second_spain["price"] if second_spain else None,
                "secondSpainBook": second_spain["book"] if second_spain else None,
                "secondSpainEdge": second_spain_edge,
                "fair": consensus, "marketFair": consensus, "modelProb": None,
                "calibratedProb": calibrated_prob, "edge": raw_edge, "calibratedEdge": calibrated_edge,
                "fairPrice": 1.0 / consensus if consensus else None,
                "minPrice": _ceil_cent(1.02 / calibrated_prob) if calibrated_prob else None,
                "refBook": ref_book, "refBooks": len(refs), "booksCount": len(offers),
                "sharpRefs": sharp_refs, "confidence": round(confidence, 3),
                "completeness": round(completeness, 3), "overround": median_overround,
                "winners": winners, "updated": chosen.get("updatedMs"), "updatedAt": chosen.get("updatedAt"),
                "ageHours": age_hours, "status": verdict, "cls": cls, "reason": reason, "score": score,
                "source": "odds-api-io-futures",
                "offersSummary": [{"book": o["book"], "bookKey": o["bookKey"], "price": o["price"],
                                   "spain": o["spain"], "sharp": o["sharp"], "updated": o.get("updatedMs")}
                                  for o in offers[:10]],
            }
            runners_out.append(runner_out)
            if consensus is not None and calibrated_edge is not None and calibrated_edge >= 0.015 and (raw_edge is None or raw_edge <= 0.5):
                candidates.append(runner_out)
        runners_out.sort(key=lambda x: (-(x.get("fair") or 0), -(x.get("calibratedEdge") or -9)))
        total_runners += len(runners_out)
        market_out = {
            "key": key, "name": market_names.get(key) or key, "label": label_market, "type": market_type,
            "winners": winners, "booksCount": len(books), "runnerCount": len(runners_out),
            "completeness": round(completeness, 3), "overround": median_overround,
            "books": [{"book": b["book"], "runners": len(b["runners"]), "overround": b.get("overround"),
                       "updatedAt": b.get("updatedAt")} for b in books],
            "bestCalibratedEdge": max([r.get("calibratedEdge") or -9 for r in runners_out], default=None),
        }
        if include_markets:
            market_out["runners"] = runners_out
        markets_out.append(market_out)
    candidates.sort(key=lambda x: x.get("score") or 0, reverse=True)
    competition = {
        "slug": slug, "label": label, "priority": bool(catalog.get("priority")),
        "outrightId": str(outright.get("id") or ""), "status": outright.get("status"),
        "date": outright.get("date"), "participants": len(participants),
        "marketCount": len(markets_out), "runnerCount": total_runners,
        "candidateCount": len(candidates), "markets": markets_out,
    }
    return competition, candidates

async def _odds_api_io_get(path, params, cache_key, ttl, force=0):
    query = dict(params or {})
    query["apiKey"] = KEYS.get("oddsApiIo", "")
    try:
        return await cached_fetch(cache_key, ttl, force, "oddsApiIo",
                                  "https://api.odds-api.io/v3" + path, {}, query, cost=1, timeout=35)
    except HTTPException as e:
        if "HTTP 429" in str(e.detail) and "Tope local" not in str(e.detail):
            await asyncio.sleep(3)
            return await cached_fetch(cache_key, ttl, 1, "oddsApiIo",
                                      "https://api.odds-api.io/v3" + path, {}, query, cost=1, timeout=35)
        raise

async def _future_selected_bookmakers(force=0):
    if ODDS_API_IO_BOOKMAKERS:
        return ODDS_API_IO_BOOKMAKERS[:30], "env", 0, 0
    hit = await _odds_api_io_get("/bookmakers/selected", {}, "oddsapiio:selected:v37", 3600, force)
    data = hit.get("data") or {}
    rows = data.get("bookmakers") if isinstance(data, dict) else data
    names = []
    for row in rows or []:
        if isinstance(row, str):
            name = row
        elif isinstance(row, dict):
            name = row.get("name") or row.get("bookmaker") or row.get("title") or ""
        else:
            name = ""
        name = str(name).strip()
        if name and name not in names:
            names.append(name)
    def rank(name):
        if _future_is_spain_book(name):
            return 0
        if _future_is_sharp_book(name):
            return 1
        if name.lower() in ("betano", "betway", "unibet", "1xbet", "stake", "bc.game", "betsson", "william hill", "888sport"):
            return 2
        return 3
    names.sort(key=lambda x: (rank(x), x.lower()))
    return names[:30], "selected", hit.get("age_seconds") or 0, 1 if hit.get("source") == "api" else 0

async def _futures_data(scope="priority", league="", force=0):
    scope = str(scope or "priority").lower()
    league = str(league or "").strip()
    if scope not in ("priority", "all", "league"):
        raise HTTPException(status_code=400, detail="Ámbito de futuros no permitido")
    if scope == "league" and not re.fullmatch(r"[a-z0-9-]{2,80}", league):
        raise HTTPException(status_code=400, detail="Competición de futuros no permitida")
    base = {"configured": bool(KEYS.get("oddsApiIo")), "scope": scope, "league": league,
            "catalog": list(_FUTURES_CATALOG_MAP.values()), "competitions": [], "candidates": [],
            "marketCatalog": [], "selectedBookmakers": [], "errors": [],
            "usage": usage_count("oddsApiIo"), "cap": CAPS["oddsApiIo"]}
    if not KEYS.get("oddsApiIo"):
        base["message"] = "Falta ODDS_API_IO_KEY en Render. Crea la clave en Odds-API.io, activa el add-on Outrights y ponla como variable. No la mandes por chat."
        return base
    try:
        bookmakers, bookmaker_source, selected_age, api_calls = await _future_selected_bookmakers(force)
    except HTTPException as e:
        base["errors"] = [str(e.detail)]
        base["message"] = "No se pudieron leer las casas seleccionadas de Odds-API.io."
        return base
    base["selectedBookmakers"] = bookmakers
    base["bookmakerSource"] = bookmaker_source
    if not bookmakers:
        base["message"] = "No hay casas seleccionadas en Odds-API.io. Selecciona Bet365/Betano ES/Pinnacle y demás en tu dashboard, o define ODDS_API_IO_BOOKMAKERS con nombres exactos ya seleccionados."
        return base
    params = {"sport": "football", "kind": "season", "status": "pending,live"}
    if scope == "league":
        params["league"] = league
    list_key = "oddsapiio:outrights:v37:" + (league if scope == "league" else "all")
    try:
        list_hit = await _odds_api_io_get("/outrights", params, list_key, 6 * 3600, force)
    except HTTPException as e:
        detail = str(e.detail)
        base["errors"] = [detail]
        base["addonRequired"] = "HTTP 403" in detail
        base["message"] = "Odds-API.io rechazó Outrights: revisa que el add-on esté activo en tu plan." if base["addonRequired"] else "No se pudo cargar la lista de futuros."
        base["usage"] = usage_count("oddsApiIo")
        return base
    api_calls += 1 if list_hit.get("source") == "api" else 0
    ages = [selected_age, list_hit.get("age_seconds") or 0]
    outrights = _future_rows(list_hit.get("data"), ("outrights", "data"))
    wanted = None
    if scope == "priority":
        wanted = {slug for slug, _, priority in _FUTURES_CATALOG if priority}
    elif scope == "all":
        wanted = set(_FUTURES_CATALOG_MAP.keys())
    grouped = {}
    for outright in outrights:
        league_obj = outright.get("league") if isinstance(outright.get("league"), dict) else {}
        slug = str(league_obj.get("slug") or outright.get("leagueSlug") or "").strip()
        if not slug or str(outright.get("kind") or "season").lower() != "season":
            continue
        if wanted is not None and slug not in wanted:
            continue
        if scope == "league" and slug != league:
            continue
        grouped.setdefault(slug, []).append(outright)
    chosen_outrights = []
    for slug, rows in grouped.items():
        def outright_rank(row):
            status_rank = 0 if str(row.get("status") or "").lower() == "live" else 1
            dt = _parse_dt(row.get("date"))
            return (status_rank, dt.timestamp() if dt else 4102444800)
        chosen_outrights.append(sorted(rows, key=outright_rank)[0])
    chosen_outrights.sort(key=lambda row: (
        0 if (_FUTURES_CATALOG_MAP.get(str((row.get("league") or {}).get("slug") or "")) or {}).get("priority") else 1,
        str((_FUTURES_CATALOG_MAP.get(str((row.get("league") or {}).get("slug") or "")) or {}).get("label") or "")))
    if not chosen_outrights:
        base["message"] = "La API no devuelve futuros season pendientes/en vivo para este ámbito ahora mismo."
        base["usage"] = usage_count("oddsApiIo")
        return base
    books_hash = hashlib.sha1(",".join(sorted(x.lower() for x in bookmakers)).encode()).hexdigest()[:10]
    semaphore = asyncio.Semaphore(4)
    async def fetch_odds(outright):
        async with semaphore:
            outright_id = str(outright.get("id") or "")
            return await _odds_api_io_get(
                "/outrights/odds",
                {"outrightId": outright_id, "bookmakers": ",".join(bookmakers)},
                "oddsapiio:outright-odds:v37:" + outright_id + ":" + books_hash,
                12 * 3600, force)
    results = await asyncio.gather(*(fetch_odds(row) for row in chosen_outrights), return_exceptions=True)
    competitions = []
    all_candidates = []
    errors = []
    addon_required = False
    for outright, result in zip(chosen_outrights, results):
        league_obj = outright.get("league") if isinstance(outright.get("league"), dict) else {}
        slug = str(league_obj.get("slug") or "")
        label = (_FUTURES_CATALOG_MAP.get(slug) or {}).get("label") or league_obj.get("name") or slug
        if isinstance(result, Exception):
            detail = str(getattr(result, "detail", result))
            if "HTTP 403" in detail:
                addon_required = True
            errors.append(label + ": " + detail)
            competitions.append({"slug": slug, "label": label, "priority": bool((_FUTURES_CATALOG_MAP.get(slug) or {}).get("priority")),
                                 "outrightId": str(outright.get("id") or ""), "status": outright.get("status"),
                                 "date": outright.get("date"), "marketCount": 0, "runnerCount": 0,
                                 "candidateCount": 0, "markets": [], "error": detail})
            continue
        api_calls += 1 if result.get("source") == "api" else 0
        ages.append(result.get("age_seconds") or 0)
        competition, candidates = _future_parse_competition(outright, result.get("data") or {}, include_markets=(scope == "league"))
        if not competition["marketCount"]:
            competition["error"] = "Sin mercados con cuotas de las casas seleccionadas"
        competitions.append(competition)
        all_candidates.extend(candidates)
    all_candidates.sort(key=lambda x: x.get("score") or 0, reverse=True)
    market_catalog = {}
    for competition in competitions:
        for market in competition.get("markets") or []:
            row = market_catalog.setdefault(market["key"], {"key": market["key"], "label": market["label"],
                                                            "type": market["type"], "competitions": 0, "runners": 0})
            row["competitions"] += 1
            row["runners"] += market.get("runnerCount") or 0
    base.update({
        "competitions": competitions, "candidates": all_candidates[:300],
        "marketCatalog": sorted(market_catalog.values(), key=lambda x: (x["type"], x["label"])),
        "errors": errors[:12], "addonRequired": addon_required,
        "apiCallsThisLoad": api_calls, "cacheAgeSeconds": max(ages) if ages else 0,
        "usage": usage_count("oddsApiIo"),
        "summary": {
            "competitionsScanned": len(competitions),
            "competitionsWithMarkets": sum(1 for c in competitions if c.get("marketCount")),
            "markets": sum(c.get("marketCount") or 0 for c in competitions),
            "runners": sum(c.get("runnerCount") or 0 for c in competitions),
            "candidates": len(all_candidates),
            "teamCandidates": sum(1 for c in all_candidates if c.get("participantType") == "team"),
            "playerCandidates": sum(1 for c in all_candidates if c.get("participantType") == "player"),
            "teamMarkets": sum(1 for c in competitions for m in c.get("markets") or [] if m.get("type") == "team"),
            "playerMarkets": sum(1 for c in competitions for m in c.get("markets") or [] if m.get("type") == "player"),
        },
    })
    if addon_required and not all_candidates:
        base["message"] = "Odds-API.io devuelve 403 en cuotas de futuros: falta activar el add-on Outrights o el plan no lo incluye."
    elif errors and not all_candidates:
        base["message"] = "Se cargó la lista, pero fallaron cuotas en algunas competiciones. Revisa los avisos."
    return base

@app.get("/api/futures")
async def futures(request: Request, scope: str = "priority", league: str = "", force: int = 0):
    require_auth(request)
    data = await _futures_data(scope, league, force)
    return {"source": "oddsApiIo", "age_seconds": data.get("cacheAgeSeconds") or 0, "data": data}

def _future_parse_results(payload, league_slug):
    outrights = _future_rows(payload, ("outrights", "data"))
    competitions = []
    for outright in outrights:
        league_obj = outright.get("league") if isinstance(outright.get("league"), dict) else {}
        slug = str(league_obj.get("slug") or league_slug or "")
        label = (_FUTURES_CATALOG_MAP.get(slug) or {}).get("label") or league_obj.get("name") or slug
        markets = []
        for market in outright.get("markets") or []:
            if not isinstance(market, dict):
                continue
            key = str(market.get("name") or market.get("key") or "").strip()
            winners = []
            for winner in market.get("winners") or []:
                if isinstance(winner, dict):
                    winners.append({"participantId": str(winner.get("participantId") or winner.get("id") or ""),
                                    "name": str(winner.get("name") or "")})
                elif winner:
                    winners.append({"participantId": "", "name": str(winner)})
            if key and winners:
                markets.append({"key": key, "label": _future_market_label(key, key),
                                "type": _future_market_type(key, [w["participantId"] for w in winners], set()),
                                "settledAt": market.get("settledAt"), "winners": winners})
        if markets:
            competitions.append({"slug": slug, "label": label, "outrightId": str(outright.get("id") or ""),
                                 "status": outright.get("status"), "markets": markets})
    return competitions

async def _futures_results_data(league, force=0):
    league = str(league or "").strip()
    if not re.fullmatch(r"[a-z0-9-]{2,80}", league):
        raise HTTPException(status_code=400, detail="Competición de futuros no permitida")
    base = {"configured": bool(KEYS.get("oddsApiIo")), "league": league,
            "label": (_FUTURES_CATALOG_MAP.get(league) or {}).get("label") or league,
            "competitions": [], "usage": usage_count("oddsApiIo"), "cap": CAPS["oddsApiIo"]}
    if not KEYS.get("oddsApiIo"):
        base["message"] = "Falta ODDS_API_IO_KEY en Render."
        return base
    try:
        hit = await _odds_api_io_get("/outrights/results",
                                     {"sport": "football", "league": league, "kind": "season"},
                                     "oddsapiio:outright-results:v37:" + league, 24 * 3600, force)
    except HTTPException as e:
        detail = str(e.detail)
        base["error"] = detail
        base["addonRequired"] = "HTTP 403" in detail
        base["message"] = "No se pudieron cargar resultados de futuros."
        base["usage"] = usage_count("oddsApiIo")
        return base
    base["competitions"] = _future_parse_results(hit.get("data"), league)
    base["ageSeconds"] = hit.get("age_seconds") or 0
    base["usage"] = usage_count("oddsApiIo")
    if not base["competitions"]:
        base["message"] = "Todavía no hay mercados de futuros liquidados en esta competición."
    return base

@app.get("/api/futures/results")
async def futures_results(request: Request, league: str = "spain-laliga", force: int = 0):
    require_auth(request)
    data = await _futures_results_data(league, force)
    return {"source": "oddsApiIo", "age_seconds": data.get("ageSeconds") or 0, "data": data}

HTML = r"""
<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Value Studio</title>
<style>
*{box-sizing:border-box}html{scroll-behavior:smooth}body{font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;background:#07111f;color:#eef4ff;margin:0;padding:0 14px 92px}
button,select,input{font:inherit}button{cursor:pointer;border:0;border-radius:11px;padding:11px 14px;background:#1b2c47;color:#eef4ff;font-weight:700}button:active{transform:scale(.98)}
input,select{width:100%;background:#0b1930;color:#fff;border:1px solid #2b4166;border-radius:11px;padding:11px 12px;outline:none}input:focus,select:focus{border-color:#22c55e}
.primary{background:#16a34a;color:#fff;box-shadow:0 8px 24px rgba(22,163,74,.25)}.ghost{background:#13243f;border:1px solid #2b4166}.danger{background:#3b1d2a;color:#fda4af}
.topbar{position:sticky;top:0;z-index:30;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 2px;background:rgba(7,17,31,.94);backdrop-filter:blur(12px);border-bottom:1px solid #1c2f4f}
.brand{display:flex;align-items:center;gap:10px}.logo{width:40px;height:40px;border-radius:12px;background:linear-gradient(135deg,#22c55e,#0ea5e9);display:grid;place-items:center;font-weight:900;color:#04111f}.brand b{font-size:19px;display:block;line-height:1}.brand span{font-size:12px;color:#93a7c7}.version{font-size:12px;color:#86efac;background:#0d2b1d;border:1px solid #166534;padding:6px 9px;border-radius:999px}
main{max-width:1120px;margin:0 auto}.screen{display:none;padding-top:18px}.screen.active{display:block}
.hero{display:flex;justify-content:space-between;align-items:center;gap:18px;background:radial-gradient(circle at 85% 10%,rgba(34,197,94,.28),transparent 34%),linear-gradient(135deg,#10233f,#0b1930);border:1px solid #24406b;border-radius:22px;padding:24px;margin-bottom:14px}
.eyebrow{letter-spacing:.14em;font-size:11px;font-weight:900;color:#4ade80;margin:0 0 8px}h1{font-size:clamp(28px,6vw,46px);line-height:1.02;margin:0 0 10px}h2{font-size:28px;margin:0}h3{margin:0 0 10px}.muted{color:#9db0cf}.hero p{max-width:620px;color:#b8c7df;line-height:1.5}.hero .primary{white-space:nowrap;padding:15px 20px;font-size:16px}
.kpi-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:12px 0}.kpi{background:#0e1d34;border:1px solid #22385e;border-radius:16px;padding:14px}.kpi b{font-size:26px;display:block}.kpi span{color:#93a7c7;font-size:13px}.kpi.green b{color:#4ade80}.kpi.amber b{color:#fbbf24}
.action-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}.action{text-align:left;background:#0e1d34;border:1px solid #22385e;border-radius:18px;padding:18px;min-height:118px}.action:hover{border-color:#22c55e}.action .icon{font-size:24px;color:#4ade80;display:block;margin-bottom:10px}.action b{font-size:18px;display:block;margin-bottom:5px}.action span{color:#9db0cf;font-weight:500;line-height:1.35}
.panel{background:#0e1d34;border:1px solid #22385e;border-radius:18px;padding:16px;margin:12px 0}.screen-head{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:12px}.screen-head p{color:#9db0cf;margin:5px 0 0}
.legend{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center}.dot{width:11px;height:11px;border-radius:50%;display:inline-block;margin-right:6px}.dot.g{background:#22c55e}.dot.a{background:#f59e0b}.dot.n{background:#64748b}
.chip-row{display:flex;gap:8px;overflow-x:auto;padding:2px 0 10px;scrollbar-width:none}.chip{white-space:nowrap;background:#13243f;border:1px solid #2b4166;color:#cbd8ec}.chip.active{background:#14532d;border-color:#22c55e;color:#dcfce7}
.scan-row{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:4px 0 12px}.scan-row>span{color:#9db0cf;font-weight:800}.segmented{display:flex;background:#081426;border:1px solid #22385e;border-radius:13px;padding:4px;gap:4px}.segmented button{background:transparent;color:#9db0cf;padding:9px 12px}.segmented button.active{background:#1d4ed8;color:#fff}
.search-row{display:grid;grid-template-columns:1fr auto;gap:9px}.filter-panel{margin-top:14px;border-top:1px solid #22385e;padding-top:14px}.toggle-row{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:12px}.toggle{display:flex;align-items:center;gap:9px;background:#0b1930;border:1px solid #2b4166;border-radius:12px;padding:11px;font-weight:800}.toggle input{width:auto;accent-color:#22c55e}
.form-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.field label{display:block;color:#93a7c7;font-size:12px;font-weight:800;margin:0 0 5px}.preset-row{display:grid;grid-template-columns:1fr auto auto auto;gap:8px;margin-top:12px}
details.league-picker{margin-top:14px;border-top:1px solid #22385e;padding-top:12px}summary{cursor:pointer;color:#93c5fd;font-weight:900}.league-actions{display:grid;grid-template-columns:1fr auto auto;gap:8px;margin-top:10px}
.empty{text-align:center;padding:38px 18px;background:#0e1d34;border:1px dashed #2b4166;border-radius:18px;color:#9db0cf}.empty b{color:#fff;font-size:19px;display:block;margin-bottom:7px}.loading{padding:22px;text-align:center;color:#93c5fd;background:#0e1d34;border:1px solid #22385e;border-radius:16px}
.summary-bar{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.pill{background:#13243f;border:1px solid #2b4166;border-radius:999px;padding:7px 11px;font-size:13px;font-weight:800}.pill.green{color:#86efac;border-color:#166534;background:#0d2b1d}.pill.amber{color:#fcd34d;border-color:#92400e;background:#2b1d08}
.daily-panel{background:linear-gradient(135deg,#0d2b1d,#0e1d34 58%);border:1px solid #166534;border-radius:20px;padding:17px;margin:12px 0}.daily-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px}.daily-head h2{font-size:23px}.daily-head p{color:#a7c4b5;margin:4px 0 0}.daily-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:11px}.daily-pick{background:#0b1930;border:1px solid #2b4166;border-radius:16px;padding:14px;position:relative}.daily-pick.ok{border-color:#22c55e;box-shadow:inset 0 4px 0 #22c55e}.daily-pick.warn{border-color:#f59e0b;box-shadow:inset 0 4px 0 #f59e0b}.rank{width:34px;height:34px;border-radius:50%;background:#16a34a;color:#fff;display:grid;place-items:center;font-weight:950;margin-bottom:9px}.daily-pick.warn .rank{background:#d97706}.pick-market{color:#4ade80;font-size:12px;font-weight:950;letter-spacing:.08em;text-transform:uppercase}.daily-pick h3{font-size:17px;line-height:1.3;margin:5px 0}.pick-selection{font-size:20px;font-weight:950;line-height:1.25;margin:9px 0}.pick-meta{color:#9db0cf;font-size:13px;line-height:1.5}.pick-numbers{display:grid;grid-template-columns:1fr 1fr 1fr;gap:7px;margin:11px 0}.pick-numbers div{background:#13243f;border-radius:11px;padding:8px;text-align:center}.pick-numbers span{display:block;color:#93a7c7;font-size:11px}.pick-numbers b{font-size:16px}.market-value-list{display:grid;gap:9px;margin:12px 0}.market-value{background:#0b1930;border:1px solid #22385e;border-radius:14px;padding:12px}.market-value.ok{border-color:#166534}.market-value.warn{border-color:#92400e}.market-value-head{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}.ref-label{color:#7f93b5;font-size:12px;font-weight:900;letter-spacing:.08em;text-transform:uppercase;margin:10px 0 6px}.pick-numbers.four{grid-template-columns:repeat(4,1fr)}.execution{margin:11px 0;padding:11px;border-radius:13px;border:1px solid #2b4166;background:#081426}.execution.ok{border-color:#22c55e;background:#0d2b1d}.execution.warn{border-color:#92400e;background:#2b1d08}.execution.no{border-color:#475569;background:#111827}.exec-head{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}.exec-head b{font-size:15px}.exec-head span{color:#cbd8ec;font-size:12px;text-align:right;line-height:1.35}.exec-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:7px;margin-top:9px}.exec-grid div{background:rgba(19,36,63,.9);border-radius:10px;padding:8px;text-align:center}.exec-grid span{display:block;color:#93a7c7;font-size:11px}.exec-grid b{font-size:14px}.explain{color:#dbeafe;line-height:1.45;margin:9px 0 0;font-size:13px}.bank-row{display:flex;align-items:center;justify-content:space-between;gap:10px;background:#081426;border:1px solid #22385e;border-radius:13px;padding:10px 12px;margin:0 0 12px}.bank-row label{font-weight:900}.bank-row small{display:block;color:#93a7c7;font-weight:600;margin-top:2px}.bank-row input{width:110px;text-align:right;font-weight:900}@media(max-width:560px){.pick-numbers.four{grid-template-columns:1fr 1fr}.exec-grid{grid-template-columns:1fr 1fr 1fr}.exec-head{display:block}.exec-head span{display:block;text-align:left;margin-top:3px}}
@media(max-width:760px){.daily-grid{grid-template-columns:1fr}.daily-head{align-items:flex-start}.daily-head .primary{white-space:nowrap}}
.external-links{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.source-link{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:9px 12px;border:1px solid #2b4166;border-radius:12px;background:#13243f;color:#e5eefc;text-decoration:none;font-weight:850;font-size:13px}.source-link:active{transform:scale(.98)}.source-note{color:#93a7c7;font-size:12px;line-height:1.45;margin-top:2px}
.auto-stats{background:#0b1930;border:1px solid #166534;border-radius:14px;padding:12px;margin:10px 0}.auto-stats h4{margin:0 0 8px;font-size:15px}.auto-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px}.auto-team{background:#13243f;border-radius:11px;padding:9px;line-height:1.5;font-size:13px}.support{font-weight:950}.support.pos{color:#4ade80}.support.neg{color:#fda4af}.support.neu{color:#fbbf24}@media(max-width:640px){.auto-grid{grid-template-columns:1fr}}
.match-card{background:#0e1d34;border:1px solid #22385e;border-radius:18px;padding:15px;margin:11px 0}.match-card.has-value{border-color:#166534;box-shadow:inset 4px 0 0 #22c55e}.match-card.has-review{box-shadow:inset 4px 0 0 #f59e0b}
.match-top{display:flex;justify-content:space-between;gap:10px;align-items:center;color:#93a7c7;font-size:13px}.badge{font-size:12px;font-weight:900;border-radius:999px;padding:5px 9px;background:#1e293b;color:#cbd5e1}.badge.value{background:#14532d;color:#bbf7d0}.badge.review{background:#451a03;color:#fde68a}
.teams{font-size:18px;font-weight:900;line-height:1.35;margin:10px 0 12px}.teams span{display:block}.odds-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}.odds-box{background:#13243f;border:1px solid #2b4166;border-radius:14px;padding:11px;text-align:center;position:relative}.odds-box.value{border-color:#22c55e;background:#0d2b1d}.odds-box.review{border-color:#f59e0b;background:#2b1d08}.odds-box .sel{font-size:12px;color:#93a7c7;font-weight:900;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.odds-box .price{font-size:24px;font-weight:950;margin:3px 0}.odds-box .prob{font-size:13px;color:#cbd8ec}.odds-box .edge{font-size:13px;font-weight:900}.edge.pos{color:#4ade80}.edge.neg{color:#94a3b8}.odds-box .book{font-size:11px;color:#7f93b5;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:3px}.save-mini{margin-top:8px;width:100%;padding:7px;background:#1e3a5f;font-size:12px}
.match-foot{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:12px;color:#9db0cf;font-size:13px}.market-strip{display:flex;flex-wrap:wrap;gap:6px}.market-strip span{background:#0b1930;border:1px solid #22385e;border-radius:999px;padding:5px 8px}.analyse-btn{background:#1d4ed8;white-space:nowrap}
.match-detail{display:none;margin-top:14px;border-top:1px solid #22385e;padding-top:14px}.match-detail.open{display:block}.detail-note{color:#93a7c7;font-size:13px;line-height:1.45}.line-detail{background:#0b1930;border:1px solid #22385e;border-radius:12px;padding:10px;margin:8px 0;line-height:1.45}
.scheduler-state{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin:12px 0}.scheduler-state div{background:#081426;border:1px solid #22385e;border-radius:13px;padding:11px}.scheduler-state span{display:block;color:#93a7c7;font-size:12px;font-weight:800}.scheduler-state b{display:block;margin-top:4px;line-height:1.35}.alert-card{background:#0b1930;border:1px solid #22385e;border-radius:15px;padding:13px;margin:10px 0}.alert-card.unread{border-color:#22c55e;box-shadow:inset 4px 0 0 #22c55e}.alert-head{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}.run-row{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid #22385e;line-height:1.45}.nav-badge{display:inline-grid;place-items:center;min-width:20px;height:20px;padding:0 5px;border-radius:999px;background:#dc2626;color:#fff;font-size:11px;font-weight:950;vertical-align:top;margin-left:5px}.bottom-nav button,.side-nav button{position:relative}@media(max-width:760px){.scheduler-state{grid-template-columns:1fr 1fr}}
.prob{line-height:1.45}.market-table{display:grid;gap:8px}.market-row{display:grid;grid-template-columns:118px 1fr;gap:10px;background:#0b1930;border:1px solid #22385e;border-radius:13px;padding:11px}.market-row>b{color:#93c5fd}.market-row .vals{display:flex;flex-wrap:wrap;gap:6px}.val{background:#13243f;border-radius:9px;padding:5px 8px}.val b{color:#fff}.nextgoal{display:grid;grid-template-columns:repeat(6,1fr);gap:6px}.ng{background:#13243f;border-radius:10px;padding:8px 4px;text-align:center}.ng span{display:block;color:#93a7c7;font-size:11px}.ng b{font-size:15px}
.scenario{display:flex;flex-wrap:wrap;align-items:end;gap:8px;background:#0b1930;border:1px solid #22385e;border-radius:13px;padding:11px;margin-top:10px}.scenario label{color:#93a7c7;font-size:12px;font-weight:800}.scenario input{width:72px;margin-top:4px}.scenOut{flex-basis:100%;line-height:1.55}
.live-calc{border-color:#166534;background:linear-gradient(135deg,#0d2b1d,#0e1d34 62%)}.live-calc h3{font-size:21px}.live-form{grid-template-columns:repeat(3,1fr)}.live-form input{font-size:17px;font-weight:850;text-align:center}.live-presets{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.live-presets button{background:#13243f;border:1px solid #2b4166;color:#cbd8ec}.live-result-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:12px}.live-result{background:#0b1930;border:1px solid #2b4166;border-radius:15px;padding:13px}.live-result.good{border-color:#22c55e}.live-result.mid{border-color:#f59e0b}.live-result h4{margin:0 0 8px;color:#93c5fd}.live-big{font-size:31px;font-weight:950;line-height:1}.live-line{display:flex;justify-content:space-between;gap:8px;padding:7px 0;border-top:1px solid #22385e}.live-line span{color:#cbd8ec}.live-line b{white-space:nowrap}.fixture-minute{font-size:24px;color:#4ade80;line-height:1}@media(max-width:760px){.live-result-grid{grid-template-columns:1fr}.live-form{grid-template-columns:1fr 1fr 1fr}}@media(max-width:430px){.live-form{grid-template-columns:1fr 1fr}}
.fixture-card{display:grid;grid-template-columns:74px 1fr auto;gap:12px;align-items:center;background:#0e1d34;border:1px solid #22385e;border-radius:16px;padding:14px;margin:10px 0}.fixture-time{color:#93c5fd;font-weight:900}.fixture-teams{font-weight:900;line-height:1.4}.fixture-score{font-size:24px;font-weight:950;background:#13243f;border-radius:12px;padding:8px 12px;text-align:center}.fixture-meta{color:#93a7c7;font-size:13px}
.vs-grid{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:center}.vs{width:42px;height:42px;border-radius:50%;background:#14532d;color:#bbf7d0;display:grid;place-items:center;font-weight:950}.big-btn{width:100%;padding:15px;font-size:16px;margin-top:12px}
.stat-cards{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:12px 0}.stat-card{background:#0b1930;border:1px solid #22385e;border-radius:15px;padding:14px;line-height:1.55}.stat-card b{font-size:17px}
.pick-card{background:#0b1930;border:1px solid #22385e;border-radius:15px;padding:14px;margin:10px 0}.control-box{background:#081426;border:1px solid #166534;border-radius:15px;padding:13px;margin-bottom:12px;line-height:1.5}.control-box b{color:#86efac}.breakdown{margin:14px 0}.breakdown details{margin:10px 0}.table-wrap{overflow-x:auto}.table-wrap table{min-width:560px}.profit-chart{width:100%;height:120px;background:#081426;border:1px solid #22385e;border-radius:14px;margin:10px 0}.pick-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.pick-tag{background:#13243f;border:1px solid #2b4166;border-radius:999px;padding:4px 8px;font-size:12px;font-weight:800;color:#cbd8ec}.pick-head{display:flex;justify-content:space-between;gap:10px}.pick-controls{display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:8px;margin-top:11px;align-items:end}.pick-controls label{color:#93a7c7;font-size:12px;font-weight:800}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:8px;border-bottom:1px solid #22385e;text-align:left}.ok{color:#4ade80}.warn{color:#fbbf24}.bad{color:#f87171}
.future-controls{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:12px 0}.future-scope{display:flex;flex-wrap:wrap;gap:8px}.future-scope button.active{background:#16a34a;color:#fff;border-color:#16a34a}.future-offers{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}.future-offer{border:1px solid #2b4a78;border-radius:999px;padding:4px 8px;font-size:12px;color:#c8d7f2;background:#0a1a31}.future-offer.spain{border-color:#22c55e;color:#bbf7d0}.future-offer.sharp{border-color:#f59e0b;color:#fde68a}.future-table-wrap{overflow-x:auto;margin-top:10px}.future-table{width:100%;border-collapse:collapse;min-width:680px}.future-table th,.future-table td{padding:8px;border-bottom:1px solid #22385e;text-align:left;vertical-align:top}.future-table th{color:#93a7c7;font-size:12px;text-transform:uppercase;letter-spacing:.04em}@media(max-width:760px){.future-controls{grid-template-columns:1fr 1fr}}
.bottom-nav{position:fixed;left:0;right:0;bottom:0;z-index:40;display:grid;grid-template-columns:repeat(6,1fr);background:rgba(8,20,38,.97);border-top:1px solid #22385e;padding:7px 6px calc(7px + env(safe-area-inset-bottom))}.bottom-nav button{background:transparent;color:#8fa3c2;padding:7px 1px;font-size:11px;border-radius:11px}.bottom-nav button span{display:block;font-size:20px;line-height:1;margin-bottom:3px}.bottom-nav button.active{background:#12325f;color:#fff}
.side-nav{display:none}
@media(max-width:640px){body{padding-left:10px;padding-right:10px}.hero{display:block;padding:20px}.hero .primary{width:100%;margin-top:8px}.kpi-grid{grid-template-columns:repeat(2,1fr)}.action-grid{grid-template-columns:1fr 1fr}.action{min-height:132px;padding:15px}.form-grid{grid-template-columns:1fr 1fr}.preset-row{grid-template-columns:1fr 1fr}.league-actions{grid-template-columns:1fr}.toggle-row{grid-template-columns:1fr}.market-row{grid-template-columns:1fr}.nextgoal{grid-template-columns:repeat(3,1fr)}.vs-grid{grid-template-columns:1fr}.vs{margin:0 auto}.stat-cards{grid-template-columns:1fr}.pick-controls{grid-template-columns:1fr 1fr}.fixture-card{grid-template-columns:58px 1fr auto;padding:12px}.teams{font-size:16px}.odds-box .price{font-size:21px}.screen-head{align-items:flex-start}.brand span{display:none}}
@media(min-width:920px){body{padding-left:238px;padding-bottom:34px}.bottom-nav{display:none}.side-nav{display:flex;flex-direction:column;gap:7px;position:fixed;left:0;top:0;bottom:0;width:218px;padding:84px 16px 18px;background:#081426;border-right:1px solid #1c2f4f;z-index:20}.side-nav button{text-align:left;background:transparent;color:#9db0cf;padding:13px 14px}.side-nav button.active{background:#12325f;color:#fff}.topbar{margin-left:-224px;padding-left:18px;padding-right:18px}}
.bp-bar{background:linear-gradient(135deg,#0e2a1a,#0e1d34);border:1px solid #1f6f43;border-radius:16px;padding:13px 15px;margin:12px 0}
.bp-bar b{color:#4ade80}
.bp-cols{display:grid;grid-template-columns:1fr;gap:14px}
@media(min-width:900px){.bp-cols{grid-template-columns:280px 1fr 1fr}}
.bp-col{background:#0b1930;border:1px solid #22385e;border-radius:16px;padding:14px}
.bp-col h3{margin-top:0}
.bp-profile{display:flex;align-items:center;gap:8px;justify-content:space-between;background:#0e1d34;border:1px solid #22385e;border-radius:12px;padding:10px;margin:8px 0}
.bp-profile.active{border-color:#22c55e}
.bp-star{color:#facc15;font-size:18px}
.bp-chips{display:flex;flex-wrap:wrap;gap:7px;margin:8px 0 14px}
.bp-chip{background:#13243f;border:1px solid #2b4166;color:#cbd8ec;border-radius:999px;padding:7px 11px;font-weight:800;cursor:pointer}
.bp-chip.on{background:#16a34a;border-color:#22c55e;color:#fff}
.bp-chip small{opacity:.75;font-weight:600}
.bp-sample{background:#0e1d34;border:1px solid #22385e;border-radius:12px;padding:11px;margin:10px 0}
.bp-sample h4{margin:0 0 8px}
.bp-table{width:100%;border-collapse:collapse;font-size:14px}
.bp-table th,.bp-table td{padding:8px 7px;border-bottom:1px solid #22385e;text-align:right}
.bp-table th:first-child,.bp-table td:first-child{text-align:left}
.bp-pos{color:#4ade80;font-weight:900}
.bp-neg{color:#f87171;font-weight:800}
.bp-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
.bp-tabs button.on{background:#16a34a;color:#fff}
.bp-canvas{width:100%;height:180px;background:#081426;border:1px solid #22385e;border-radius:12px}
.bp-mini{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:9px;margin:10px 0}
.bp-mini div{background:#0b1930;border:1px solid #22385e;border-radius:12px;padding:10px}
.bp-mini span{display:block;color:#94a3b8;font-size:12px;font-weight:800}
.bp-mini b{font-size:19px}
.bp-strip{display:flex;flex-wrap:wrap;gap:7px;margin-top:9px}
.bp-strip span{background:#0b1930;border:1px solid #22385e;border-radius:999px;padding:6px 10px;font-size:13px}
</style></head><body>
<header class="topbar"><div class="brand"><div class="logo">V</div><div><b>Value Studio</b><span>Prepartido · Futuros · Directo · Sistemas</span></div></div><div class="version">Versión 43</div></header>
<nav class="side-nav">
<button data-nav="inicio" class="active" onclick="showScreen('inicio')">⌂&nbsp; Inicio</button>
<button data-nav="prepartido" onclick="showScreen('prepartido')">▦&nbsp; Prepartido</button>
<button data-nav="futuros" onclick="showScreen('futuros')">◎&nbsp; Futuros</button>
<button data-nav="directo" onclick="showScreen('directo')">●&nbsp; Directo</button>
<button data-nav="explorador" onclick="showScreen('explorador')">◉&nbsp; Explorador</button>
<button data-nav="sistemas" onclick="showScreen('sistemas')">≡&nbsp; Sistemas</button>
<button data-nav="alarmas" onclick="showScreen('alarmas')">⚑&nbsp; Alarmas<span id="alarmBadgeSide" class="nav-badge" hidden>0</span></button>
<button data-nav="mas" onclick="showScreen('mas')">☰&nbsp; Más</button>
</nav>
<main>
<section id="screen-inicio" class="screen active">
<div class="hero"><div><p class="eyebrow">SIN 1X2 · FILTRO DURO · SI NO HAY VALUE, NO SE APUESTA</p><h1>Picks que pasan filtro, máximo 3</h1><p>Reviso todas las ligas activas y busco value con probabilidad calibrada del 65% o más: mercado sin margen mezclado con modelo propio por mercado, xG, forma, estadísticas StatsHub MCP por mercado si está conectado (web de respaldo), alineaciones StatsHub/Sofascore, bajas y árbitro. OddsDirect revisa todos sus mercados y el 1X2 queda fuera. El 1X2 solo se usa como referencia para calcular probabilidades, nunca como pick.</p></div><button class="primary" onclick="generateDailyPicks()">Buscar picks de hoy</button></div>
<div id="dailyPicksHome"></div>
<div id="homeProfileBar"></div>
<div class="kpi-grid">
<div class="kpi green"><b id="homeGreen">0</b><span>Value en mercados</span></div>
<div class="kpi amber"><b id="homeWarn">0</b><span>Para revisar</span></div>
<div class="kpi"><b id="homeMatches">0</b><span>Partidos analizados</span></div>
<div class="kpi"><b id="homePicks">0</b><span>Picks guardados</span></div>
</div>
<div class="action-grid">
<button class="action" onclick="showScreen('prepartido')"><span class="icon">▦</span><b>Prepartido</b><span>Cupón y value en goles, ambos marcan, hándicap, córners y tarjetas.</span></button>
<button class="action" onclick="showScreen('futuros')"><span class="icon">◎</span><b>Futuros</b><span>Ganador, Top 2/4/6, descenso, ascenso, goleador y asistente contra consenso.</span></button>
<button class="action" onclick="openLive()"><span class="icon">●</span><b>Directo</b><span>Partidos en juego, marcador, minuto y filtros rápidos.</span></button>
<button class="action" onclick="showScreen('explorador')"><span class="icon">◉</span><b>Explorador</b><span>Forma de los equipos, H2H, goles y ambos marcan.</span></button>
<button class="action" onclick="showScreen('sistemas')"><span class="icon">≡</span><b>Sistemas</b><span>Tus picks, beneficio, yield y cuota de cierre.</span></button>
</div>
<div class="panel legend"><b>Cómo se lee</b><span><i class="dot g"></i>Value probable</span><span><i class="dot a"></i>Revisar cuota</span><span><i class="dot n"></i>Sin value claro</span></div>
</section>

<section id="screen-prepartido" class="screen">
<div class="screen-head"><div><h2>Prepartido</h2><p>Value en todos los mercados, sin picks de 1X2.</p></div><button class="primary" onclick="scanSelected()">Buscar</button></div>
<div id="dailyPicksPanel"></div>
<div class="panel"><div class="screen-head" style="margin:0"><div><h3>Radar gratis · Bet365.es vs Pinnacle</h3><p>OddsPapi gratis: Pinnacle+30 contra Bet365.es en ligas prioritarias y, si hay parón, relleno con todo el catálogo. Partidos en 72 h. Sin 1X2. Confirma la cuota en bet365.es antes de entrar.</p></div><button class="ghost" onclick="loadProviderRadar(true)">Actualizar radar</button></div><div id="providerRadar" style="margin-top:12px"><div class="empty"><b>Radar sin cargar</b>Pulsa Actualizar radar. FootballOdds demo ya no se usa: esto va con OddsPapi gratis y caché de 8 h.</div></div></div>
<div id="bpProfileBar"></div>
<details class="league-picker" id="bpFiltersBox"><summary>Filtros del cupón · cuota real, valor, PPP, muestra, estadísticas y rachas</summary>
<div class="form-grid" style="margin-top:12px">
<div class="field"><label>Día</label><select id="bpDay" onchange="if(lastAnalysed)renderOdds(lastAnalysed,lastMeta)"><option value="">Hoy y mañana (48 h)</option><option value="0">Solo hoy</option><option value="1">Solo mañana</option><option value="2">Pasado mañana</option></select></div>
<div class="field"><label>Ordenar por</label><select id="bpSort" onchange="if(lastAnalysed)renderOdds(lastAnalysed,lastMeta)"><option value="">Value / score</option><option value="time">Hora</option><option value="league">Liga</option><option value="pppHome">PPP local</option><option value="pppAway">PPP visitante</option><option value="bpValue">Valor cuota real</option></select></div>
<div class="field"><label>Mercado para filtrar</label><select id="bpFilterMarket"></select></div>
<div class="field"><label>Cuota real mínima</label><input id="bpRealMin" type="number" step="0.01" placeholder="Ej. 1.50"></div>
<div class="field"><label>Cuota real máxima</label><input id="bpRealMax" type="number" step="0.01" placeholder="Ej. 2.00"></div>
<div class="field"><label>Cuota casa mínima</label><input id="bpBookMin" type="number" step="0.01" placeholder="Ej. 2.00"></div>
<div class="field"><label>Valor mínimo %</label><input id="bpValueMin" type="number" step="0.5" placeholder="Ej. 5"></div>
<div class="field"><label>PPP local mínimo</label><input id="bpPppHomeMin" type="number" step="0.1" placeholder="Ej. 1.8"></div>
<div class="field"><label>PPP visitante máximo</label><input id="bpPppAwayMax" type="number" step="0.1" placeholder="Ej. 1.2"></div>
<div class="field"><label>Muestra mínima (partidos)</label><input id="bpSampleMin" type="number" step="1" placeholder="Ej. 10"></div>
<div class="field"><label>Estadística favorita combinada mínima</label><input id="bpStatMin" type="number" step="0.1" placeholder="Ej. 2.8 goles"></div>
<div class="field"><label>Racha favorita mínima (local o visitante)</label><input id="bpStreakMin" type="number" step="1" placeholder="Ej. 2"></div>
<label class="toggle"><input type="checkbox" id="bpOnlyFavLeagues" checked onchange="if(lastAnalysed)renderOdds(lastAnalysed,lastMeta)"> Solo ligas favoritas del perfil</label>
<label class="toggle"><input type="checkbox" id="bpShowNoOdds" onchange="if(lastAnalysed)renderOdds(lastAnalysed,lastMeta)"> Mostrar partidos sin cuota principal</label>
</div>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px">
<button class="primary" onclick="bpLoadCoupon()">Cargar cuota real, PPP, stats y rachas del cupón</button>
<button class="ghost" onclick="bpApplyFilters()">Aplicar filtros</button>
<button class="ghost" onclick="bpClearFilters()">Limpiar</button>
<button class="ghost" onclick="bpSavePreset()">Guardar como preset</button>
<select id="bpPresetSelect" onchange="bpLoadPreset(this.value)"><option value="">Añadir un preset…</option></select>
</div>
<p class="detail-note">Ejemplo del manual: gol antes del descanso más del 50% (cuota real Over 0.5 HT máxima 2.00), Ambos marcan Sí al menos 45% (cuota real máxima 2.22), cuota de la casa mínima 2.00 en Over 2.5, media de goles del local mínima 1.5, racha Over 1.5 de al menos 1 y muestra mínima de 10 partidos. Los presets se aplican sobre el perfil activo.</p>
<div id="bpCouponState" class="muted" style="margin-top:8px"></div>
</details>
<div class="panel">
<div class="chip-row" id="profileChips">
<button class="chip active" data-profile="value" onclick="applyProfile('value')">Value mercados</button>
<button class="chip" data-profile="todos" onclick="applyProfile('todos')">Todos los partidos</button>
<button class="chip" data-profile="goles" onclick="applyProfile('goles')">Goles</button>
<button class="chip" data-profile="btts" onclick="applyProfile('btts')">Ambos marcan</button>
<button class="chip" data-profile="corners" onclick="applyProfile('corners')">Córners</button>
<button class="chip" data-profile="tarjetas" onclick="applyProfile('tarjetas')">Tarjetas</button>
</div>
<div class="scan-row"><span>Ligas</span><div class="segmented" id="scanSegmented">
<button data-scan="principales" onclick="setScanGroup('principales')">Principales</button>
<button data-scan="europa" onclick="setScanGroup('europa')">Europa</button>
<button class="active" data-scan="todo" onclick="setScanGroup('todo')">Todo</button>
</div></div>
<div class="search-row"><input id="filterSearch" placeholder="Buscar equipo o liga" oninput="toggleSpain()"><button class="ghost" onclick="toggleFilters()">Filtros</button></div>
<div id="filterPanel" class="filter-panel" hidden>
<div class="toggle-row">
<label class="toggle"><input type="checkbox" id="onlySpain" checked onchange="toggleSpain()"> Solo España / Betfair</label>
<label class="toggle"><input type="checkbox" id="showAll" onchange="toggleSpain()"> Mostrar todos</label>
</div>
<div class="form-grid">
<div class="field"><label>Value mínimo %</label><input id="filterMinEdge" type="number" step="0.5" placeholder="Ej. 3" onchange="toggleSpain()"></div>
<div class="field"><label>Probabilidad mínima %</label><input id="filterMinProb" type="number" step="1" placeholder="Ej. 50" onchange="toggleSpain()"></div>
<div class="field"><label>Ordenar por</label><select id="sortBy" onchange="toggleSpain()"><option value="score">Mejor value</option><option value="time">Hora</option><option value="edge">Mayor edge</option><option value="prob">Probabilidad</option><option value="league">Liga</option></select></div>
<div class="field"><label>Cuota mínima</label><input id="filterMinOdds" type="number" step="0.01" placeholder="Ej. 1.50" onchange="toggleSpain()"></div>
<div class="field"><label>Cuota máxima</label><input id="filterMaxOdds" type="number" step="0.01" placeholder="Ej. 3.00" onchange="toggleSpain()"></div>
<div class="field"><label>Mercado</label><select id="probMarket" onchange="toggleSpain()"><option value="">Sin mercado</option><option value="home">Gana local</option><option value="draw">Empate</option><option value="away">Gana visitante</option><option value="over25">Over 2.5 goles</option><option value="btts">Ambos marcan</option><option value="corners95">Córners Over 9.5</option><option value="cards45">Tarjetas Over 4.5</option></select></div>
<div class="field"><label>Prob. del mercado %</label><input id="probThreshold" type="number" step="1" placeholder="Ej. 55" onchange="toggleSpain()"></div>
</div>
<div class="preset-row"><select id="presetSelect"></select><button class="ghost" onclick="loadPreset()">Cargar</button><button class="ghost" onclick="savePreset()">Guardar</button><button class="ghost" onclick="clearFilters()">Limpiar</button></div>
</div>
<details class="league-picker"><summary>Buscar una liga concreta</summary><div class="league-actions"><select id="league"><optgroup label="España"><option value="soccer_spain_la_liga">LaLiga</option><option value="soccer_spain_segunda_division">Segunda</option><option value="soccer_spain_copa_del_rey">Copa del Rey</option></optgroup><optgroup label="Inglaterra"><option value="soccer_epl">Premier League</option><option value="soccer_efl_champ">Championship</option><option value="soccer_england_league1">League One</option><option value="soccer_england_league2">League Two</option><option value="soccer_fa_cup">FA Cup</option><option value="soccer_england_efl_cup">EFL Cup</option><option value="soccer_england_efl_trophy">EFL Trophy</option></optgroup><optgroup label="Italia"><option value="soccer_italy_serie_a">Serie A</option><option value="soccer_italy_serie_b">Serie B</option><option value="soccer_italy_coppa_italia">Coppa Italia</option></optgroup><optgroup label="Alemania"><option value="soccer_germany_bundesliga">Bundesliga</option><option value="soccer_germany_bundesliga2">Bundesliga 2</option><option value="soccer_germany_dfb_pokal">DFB Pokal</option><option value="soccer_germany_liga3">Liga 3 Alemania</option><option value="soccer_germany_bundesliga_women">Bundesliga femenina</option></optgroup><optgroup label="Francia"><option value="soccer_france_ligue_one">Ligue 1</option><option value="soccer_france_ligue_two">Ligue 2</option><option value="soccer_france_coupe_de_france">Copa de Francia</option></optgroup><optgroup label="Resto de Europa"><option value="soccer_netherlands_eredivisie">Eredivisie</option><option value="soccer_portugal_primeira_liga">Primeira Liga</option><option value="soccer_belgium_first_div">Bélgica</option><option value="soccer_spl">Escocia</option><option value="soccer_austria_bundesliga">Austria</option><option value="soccer_switzerland_superleague">Suiza</option><option value="soccer_turkey_super_league">Turquía</option><option value="soccer_greece_super_league">Grecia</option><option value="soccer_poland_ekstraklasa">Polonia</option><option value="soccer_denmark_superliga">Dinamarca</option><option value="soccer_norway_eliteserien">Noruega</option><option value="soccer_sweden_allsvenskan">Suecia</option><option value="soccer_sweden_superettan">Superettan Suecia</option><option value="soccer_finland_veikkausliiga">Finlandia</option><option value="soccer_league_of_ireland">Irlanda</option><option value="soccer_russia_premier_league">Rusia</option></optgroup><optgroup label="UEFA y selecciones Europa"><option value="soccer_uefa_champs_league">Champions League</option><option value="soccer_uefa_europa_league">Europa League</option><option value="soccer_uefa_europa_conference_league">Conference League</option><option value="soccer_uefa_nations_league">Nations League</option><option value="soccer_uefa_champs_league_qualification">Previa Champions</option><option value="soccer_uefa_champs_league_women">Champions femenina</option><option value="soccer_uefa_european_championship">Eurocopa</option><option value="soccer_uefa_euro_qualification">Clasificación Eurocopa</option><option value="soccer_fifa_world_cup_qualifiers_europe">Clasificación Mundial Europa</option></optgroup><optgroup label="Extra Europa (segunda fuente)"><option value="extra:chequia">Chequia extra</option><option value="extra:croacia">Croacia extra</option><option value="extra:serbia">Serbia extra</option><option value="extra:rumania">Rumanía extra</option><option value="extra:hungria">Hungría extra</option><option value="extra:eslovaquia">Eslovaquia extra</option><option value="extra:eslovenia">Eslovenia extra</option><option value="extra:bulgaria">Bulgaria extra</option><option value="extra:ucrania">Ucrania extra</option><option value="extra:israel">Israel extra</option><option value="extra:chipre">Chipre extra</option><option value="extra:islandia">Islandia extra</option><option value="extra:estonia">Estonia extra</option></optgroup><optgroup label="Resto del mundo"><option value="soccer_usa_mls">MLS</option><option value="soccer_mexico_ligamx">Liga MX</option><option value="soccer_brazil_campeonato">Brasil Serie A</option><option value="soccer_brazil_serie_b">Brasil Serie B</option><option value="soccer_argentina_primera_division">Argentina</option><option value="soccer_chile_campeonato">Chile</option><option value="soccer_conmebol_copa_libertadores">Libertadores</option><option value="soccer_conmebol_copa_sudamericana">Sudamericana</option><option value="soccer_japan_j_league">Japón</option><option value="soccer_korea_kleague1">Corea del Sur</option><option value="soccer_australia_aleague">Australia</option><option value="soccer_saudi_arabia_pro_league">Arabia Saudí</option><option value="soccer_china_superleague">China</option><option value="soccer_africa_cup_of_nations">Copa África</option><option value="soccer_fifa_world_cup">Mundial</option><option value="soccer_fifa_world_cup_qualifiers_south_america">Clasificación Mundial Sudamérica</option><option value="soccer_fifa_world_cup_womens">Mundial femenino</option><option value="soccer_fifa_club_world_cup">Mundial de Clubes</option><option value="soccer_concacaf_gold_cup">Copa Oro</option><option value="soccer_concacaf_leagues_cup">Leagues Cup</option><option value="soccer_conmebol_copa_america">Copa América</option></optgroup></select><button onclick="loadOdds()">Cargar liga</button><button class="ghost" onclick="loadOdds(1)">Actualizar</button></div></details>
</div>
<div id="odds"><div class="empty"><b>Todavía no has buscado</b>Pulsa Buscar para cargar el cupón de todas las ligas activas.<br><br><button class="primary" onclick="scanSelected()">Buscar value</button></div></div>
</section>


<section id="screen-futuros" class="screen">
<div class="screen-head"><div><h2>Futuros</h2><p>Equipos y jugadores: ganador, Top 2/4/5/6/10, descenso, descenso directo, ascenso, llegar a la final, fase liga, máximo goleador y máximo asistente. Si la API añade otro mercado season, entra solo.</p></div><button class="primary" id="futuresLoadBtn" onclick="loadFutures(false)">Cargar futuros</button></div>
<div class="panel">
<div class="future-scope" role="group" aria-label="Ámbito de futuros">
<button class="ghost active" data-future-scope="priority" onclick="setFutureScope('priority')">Prioritarias</button>
<button class="ghost" data-future-scope="all" onclick="setFutureScope('all')">Todas las competiciones</button>
<button class="ghost" data-future-scope="league" onclick="setFutureScope('league')">Una competición</button>
<button class="ghost" onclick="loadFutures(true)">Actualizar cuotas</button>
<button class="ghost" onclick="loadFutureResults(false)">Ver liquidados</button>
</div>
<div class="future-controls">
<div class="field"><label>Competición</label><select id="futureLeague" onchange="futureLeagueChanged()"></select></div>
<div class="field"><label>Tipo</label><select id="futureType" onchange="renderFutures()"><option value="">Equipos y jugadores</option><option value="team">Solo equipos</option><option value="player">Solo jugadores</option></select></div>
<div class="field"><label>Mercado</label><select id="futureMarket" onchange="renderFutures()"><option value="">Todos los mercados</option></select></div>
<div class="field"><label>Buscar equipo o jugador</label><input id="futureSearch" placeholder="Ej. Mbappé, Real Madrid" oninput="renderFutures()"></div>
<div class="field"><label>Value prudente mínimo</label><select id="futureMinEdge" onchange="renderFutures()"><option value="0.015">1,5% o más</option><option value="0.025">2,5% o más</option><option value="0.04">4% o más</option><option value="0">Todos los candidatos</option></select></div>
<div class="field"><label>Ordenar por</label><select id="futureSort" onchange="renderFutures()"><option value="score">Score</option><option value="edge">Value prudente</option><option value="prob">Probabilidad consenso</option><option value="price">Cuota</option><option value="league">Competición</option></select></div>
</div>
<label style="display:flex;gap:8px;align-items:center;color:#c8d7f2;font-weight:700"><input id="futureOnlySpain" type="checkbox" checked onchange="renderFutures()" style="width:auto"> Solo cuota ejecutable en casa española</label>
<p class="detail-note">Método: cada casa se normaliza sin margen según cuántos ganadores tiene el mercado; el consenso excluye la casa elegida y pondera más a Pinnacle/ON Sharp/Betfair Exchange si están seleccionadas. El value se recorta fuerte, más en jugadores porque la lista de goleadores/asistentes suele venir incompleta y puede haber empate/dead-heat. Caché: lista 6 h y cuotas 12 h para no quemar la API. Actualizar fuerza llamada nueva.</p>
<div id="futuresSummary" style="margin-top:12px"><div class="empty"><b>Futuros sin cargar</b>Al entrar se cargan las prioritarias desde caché si existe. Para ver todo el catálogo pulsa Todas las competiciones.</div></div>
</div>
<div id="futuresCandidates"></div>
<div id="futuresBoard" style="margin-top:14px"></div>
<div id="futuresResults" style="margin-top:14px"></div>
</section>

<section id="screen-directo" class="screen">
<div class="screen-head"><div><h2>Directo</h2><p>Pon minuto, marcador, córners y tarjetas y te digo la probabilidad de otro gol, otro córner y otra tarjeta.</p></div></div>
<div id="bpLiveBar"></div>
<details class="league-picker"><summary>Filtros del cupón en directo · marcador, tiempo y estadísticas</summary>
<div class="form-grid" style="margin-top:12px">
<div class="field"><label>Minuto mínimo</label><input id="bpLiveMinuteMin" type="number" placeholder="Ej. 70" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div class="field"><label>Minuto máximo</label><input id="bpLiveMinuteMax" type="number" placeholder="Ej. 85" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div class="field"><label>Marcador exacto</label><input id="bpLiveScore" placeholder="Ej. 0-0 o 1-0" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div class="field"><label>Goles totales mínimos</label><input id="bpLiveGoalsMin" type="number" placeholder="Ej. 2" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div class="field"><label>Goles totales máximos</label><input id="bpLiveGoalsMax" type="number" placeholder="Ej. 1" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div class="field"><label>Diferencia máxima</label><input id="bpLiveDiffMax" type="number" placeholder="Ej. 1" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
</div>
<p class="detail-note">Ejemplo del manual: 0-0, minuto 70 en adelante, cuota Over 0.5 por encima de 2 y 10 tiros con 5 a puerta del local. Aquí filtras marcador, tiempo y goles al instante; tiros, córners y tarjetas en directo se ven en Eventos y stats de cada partido y en la calculadora.</p>
</details>
<div class="panel"><div class="screen-head" style="margin:0"><div><h3>Tablero live · cuota descolgada</h3><p>Busca feeds españoles pagando por encima del consenso de muchos feeds en la misma línea. Con demo es simulación y stake 0.</p></div><button class="primary" onclick="loadLiveBoard(true)">Buscar en directo</button></div><div id="liveBoard" style="margin-top:12px"><div class="empty"><b>Sin buscar</b>Pulsa Buscar en directo. Las señales se guardan en papel y se liquidan solas.</div></div><div id="liveSignals" style="margin-top:12px"></div></div>
<div class="panel live-calc" id="liveCalcPanel">
<h3>Calculadora en directo</h3>
<p class="muted" id="liveCalcMatch">Ejemplo cargado. Cambia los números y se recalcula solo.</p>
<div class="search-row" style="margin:12px 0"><input id="scoremerUrl" placeholder="Pega el enlace completo del partido de Scoremer"><button class="primary" onclick="importScoremer()">Importar Scoremer</button></div>
<div class="external-links"><a class="source-link" href="https://lv.scoremer.com" target="_blank" rel="noopener">Abrir Scoremer directo</a><a class="source-link" href="https://lv.scoremer.com/corner" target="_blank" rel="noopener">Córners Scoremer</a></div>
<p class="detail-note">Abre el partido en Scoremer, copia la dirección completa de arriba y pégala aquí. Acepta enlaces de www.scoremer.com y lv.scoremer.com.</p>
<details class="league-picker" id="scoremerTextBox" open><summary>Si da HTTP 403: pegar texto de Scoremer</summary>
<p class="detail-note">En la pestaña del partido de Scoremer pulsa <b>Ctrl+A</b> y luego <b>Ctrl+C</b>. Vuelve aquí, pega con <b>Ctrl+V</b> en este cajón y pulsa <b>Leer texto pegado</b>. Así los datos salen de tu navegador y Scoremer no puede bloquear al servidor.</p>
<textarea id="scoremerText" rows="5" style="width:100%;box-sizing:border-box" placeholder="Pega aquí todo el texto copiado de la ficha de Scoremer"></textarea>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px"><button class="primary" onclick="importScoremerText()">Leer texto pegado</button><button class="ghost" onclick="document.getElementById('scoremerText').value=''">Borrar texto</button></div>
</details>
<div class="form-grid" style="margin:12px 0">
<div class="field"><label>Equipo local</label><input id="liveCalcHomeTeam" placeholder="Ej. Sevilla"></div>
<div class="field"><label>Equipo visitante</label><input id="liveCalcAwayTeam" placeholder="Ej. Real Betis"></div>
<div class="field"><label>Liga opcional</label><input id="liveCalcLeague" placeholder="LaLiga, Premier League, Serie A..."></div>
</div>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px"><button class="ghost" onclick="loadLiveContext()">Cargar histórico equipos</button></div>
<p class="detail-note" id="liveContextInfo">Sin equipos, la calculadora usa un partido medio: 2,60 goles, 10 córners y 4,2 tarjetas esperadas. Con histórico de equipos ajusta ese ritmo y estrecha el rango.</p>
<div class="form-grid live-form">
<div class="field"><label>Minuto</label><input id="liveCalcMinute" type="text" inputmode="numeric" value="67" placeholder="67 o 90+3" oninput="calculateLive()"></div>
<div class="field"><label>Goles local</label><input id="liveCalcHomeGoals" type="number" min="0" max="15" step="1" value="1" oninput="calculateLive()"></div>
<div class="field"><label>Goles visitante</label><input id="liveCalcAwayGoals" type="number" min="0" max="15" step="1" value="1" oninput="calculateLive()"></div>
<div class="field"><label>Córners local</label><input id="liveCalcHomeCorners" type="number" min="0" max="30" step="1" value="4" oninput="calculateLive()"></div>
<div class="field"><label>Córners visitante</label><input id="liveCalcAwayCorners" type="number" min="0" max="30" step="1" value="3" oninput="calculateLive()"></div>
<div class="field"><label>Tarjetas local</label><input id="liveCalcHomeCards" type="number" min="0" max="15" step="1" value="2" oninput="calculateLive()"></div>
<div class="field"><label>Tarjetas visitante</label><input id="liveCalcAwayCards" type="number" min="0" max="15" step="1" value="1" oninput="calculateLive()"></div>
<div class="field"><label>Rojas local</label><input id="liveCalcHomeReds" type="number" min="0" max="4" step="1" value="0" oninput="calculateLive()"></div>
<div class="field"><label>Rojas visitante</label><input id="liveCalcAwayReds" type="number" min="0" max="4" step="1" value="0" oninput="calculateLive()"></div>
</div>
<div class="line-detail" style="margin:12px 0">
<h4 style="margin:0 0 6px">Ritmo manual del partido</h4>
<p class="detail-note" style="margin-top:0">Opcional, pero muy recomendable. Pon los datos tal como salgan en tu casa o en Scoremer. La app decide sola si es <b>cerrado</b>, <b>normal</b> o <b>ida y vuelta</b> y ajusta gol, córners, tarjetas, próximo gol y resultado final.</p>
<div class="form-grid live-form">
<div class="field"><label>Ataques local</label><input id="liveCalcHomeAttacks" type="number" min="0" max="250" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Ataques visitante</label><input id="liveCalcAwayAttacks" type="number" min="0" max="250" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Ataques peligrosos local</label><input id="liveCalcHomeDangerous" type="number" min="0" max="150" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Ataques peligrosos visitante</label><input id="liveCalcAwayDangerous" type="number" min="0" max="150" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Tiros local</label><input id="liveCalcHomeShots" type="number" min="0" max="60" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Tiros visitante</label><input id="liveCalcAwayShots" type="number" min="0" max="60" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Tiros a puerta local</label><input id="liveCalcHomeShotsOn" type="number" min="0" max="40" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Tiros a puerta visitante</label><input id="liveCalcAwayShotsOn" type="number" min="0" max="40" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Posesión local %</label><input id="liveCalcHomePossession" type="number" min="0" max="100" step="1" placeholder="Ej. 58" oninput="calculateLive()"></div>
<div class="field"><label>Posesión visitante %</label><input id="liveCalcAwayPossession" type="number" min="0" max="100" step="1" placeholder="Ej. 42" oninput="calculateLive()"></div>
</div>
</div>
<div class="form-grid" style="margin:12px 0">
<div class="field"><label>Cuota real otro gol (tu casa)</label><input id="liveOddsGoal" type="number" step="0.01" placeholder="Ej. 1.85" oninput="calculateLive()"></div>
<div class="field"><label>Cuota real otro córner</label><input id="liveOddsCorner" type="number" step="0.01" placeholder="Ej. 1.70" oninput="calculateLive()"></div>
<div class="field"><label>Cuota real otra tarjeta</label><input id="liveOddsCard" type="number" step="0.01" placeholder="Ej. 2.10" oninput="calculateLive()"></div>
</div>
<div class="live-presets"><button onclick="setLivePreset('cerrado')">Partido cerrado</button><button onclick="setLivePreset('normal')">Normal</button><button onclick="setLivePreset('abierto')">Abierto / ida y vuelta</button></div>
<details class="league-picker"><summary>Ajustar ritmo esperado antes del partido</summary>
<div class="form-grid" style="margin-top:12px">
<div class="field"><label>Goles esperados</label><input id="liveCalcExpGoals" type="number" min="0.5" max="5" step="0.05" value="2.60" oninput="calculateLive()"></div>
<div class="field"><label>Córners esperados</label><input id="liveCalcExpCorners" type="number" min="4" max="18" step="0.5" value="10" oninput="calculateLive()"></div>
<div class="field"><label>Tarjetas esperadas</label><input id="liveCalcExpCards" type="number" min="1" max="9" step="0.1" value="4.2" oninput="calculateLive()"></div>
<div class="field"><label>Tiros a puerta total</label><input id="liveCalcShotsOn" type="number" min="0" max="40" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
<div class="field"><label>Faltas total</label><input id="liveCalcFouls" type="number" min="0" max="60" step="1" placeholder="Opcional" oninput="calculateLive()"></div>
</div>
<p class="detail-note">Si antes del partido el Over 2.5 estaba muy bajo, sube goles esperados a 2,9-3,2. Si era partido de pocos goles, baja a 2,1-2,4. El tiros a puerta total solo hace falta si no has puesto tiros a puerta por equipo arriba. Las faltas afinan tarjetas.</p>
</details>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:14px"><button class="primary" onclick="calculateLive()">Calcular probabilidades</button><button class="ghost" onclick="resetLiveCalc()">Limpiar</button></div>
<div id="liveCalcOut"></div>
<p class="detail-note">Cuota justa = 1 / probabilidad. Si en directo la casa paga más que la cuota justa, según este modelo hay value; si paga menos, no. El cálculo mezcla el ritmo esperado con lo que ya ha pasado: minuto, marcador, córners, tarjetas, rojas, faltas y el ritmo manual: ataques, ataques peligrosos, tiros, tiros a puerta y posesión por equipo. El rango es orientativo: sin histórico de equipos es ancho a propósito, porque el decimal exacto sería falsa precisión.</p>
</div>
<div class="panel">
<div class="segmented" style="margin-bottom:12px"><button id="liveTab" class="active" onclick="openLive()">En directo</button><button id="fixturesTab" onclick="openFixtures()">Próximos</button></div>
<div class="search-row"><input id="liveSearch" placeholder="Buscar equipo o liga" oninput="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"><button class="ghost" onclick="document.getElementById('liveFilters').hidden=!document.getElementById('liveFilters').hidden">Filtros</button></div>
<div id="liveFilters" hidden style="margin-top:12px"><div class="form-grid">
<div class="field"><label>Minuto mínimo</label><input id="liveMinute" type="number" placeholder="Ej. 70" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<div class="field"><label>Marcador</label><input id="liveScore" placeholder="Ej. 0-0" onchange="if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'))"></div>
<label class="toggle"><input type="checkbox" id="autoLive"> Actualizar cada 5 min</label>
</div></div>
</div>
<div id="fixtures"><div class="empty"><b>Directo sin cargar</b>Pulsa En directo para ver los partidos en juego.</div></div>
</section>

<section id="screen-explorador" class="screen">
<div class="screen-head"><div><h2>Explorador</h2><p>Compara dos equipos antes de apostar.</p></div></div>
<div class="panel">
<div class="vs-grid"><input id="h2hHome" placeholder="Equipo local"><div class="vs">VS</div><input id="h2hAway" placeholder="Equipo visitante"></div>
<button class="primary big-btn" onclick="loadH2H()">Analizar partido</button>
<p class="muted">Verás últimos 10 partidos, goles, Over 2.5, ambos marcan y enfrentamientos directos.</p>
<div id="h2hOut"></div>
</div>
<div class="panel" id="bpExplorerPanel">
<h3>Explorador · Market Analysis, NextGoal y Head2Head</h3>
<p class="muted">Carga un partido del cupón o escribe los equipos y la liga. Compara cuota real del perfil, cuota de la casa, cuota del año actual, cuota de enfrentamientos directos y cuota personalizada.</p>
<div class="form-grid">
<div class="field"><label>Partido del cupón</label><select id="bpExplorerMatch" onchange="bpExplorerFromCoupon()"><option value="">Primero busca en Prepartido…</option></select></div>
<div class="field"><label>Liga</label><select id="bpExplorerLeague"></select></div>
<div class="field"><label>Muestra cuota personalizada</label><select id="bpCustomSample"><option value="8">Últimos 8 partidos</option><option value="1">Temporada actual</option><option value="2" selected>Actual + anterior</option><option value="3">3 temporadas</option><option value="5">5 temporadas</option></select></div>
<div class="field"><label>Escenario minuto</label><input id="bpScenarioMinute" type="number" min="0" max="90" value="0"></div>
<div class="field"><label>Escenario marcador</label><input id="bpScenarioScore" value="0-0"></div>
<div class="field"><label>Modo NextGoal</label><select id="bpNextGoalMode"><option value="fijo">Fijo: 0-15, 16-30…</option><option value="dinamico">Dinámico: desde ahora a 15, 30, final</option></select></div>
</div>
<div class="bp-tabs">
<button class="ghost on" data-bptab="market" onclick="bpExplorerTab('market')">Pregame Market Analysis</button>
<button class="ghost" data-bptab="nextgoal" onclick="bpExplorerTab('nextgoal')">NextGoal</button>
<button class="ghost" data-bptab="h2h" onclick="bpExplorerTab('h2h')">Head2Head Analysis</button>
<button class="primary" onclick="bpLoadExplorer()">Cargar explorador</button>
</div>
<div id="bpExplorerOut"><div class="empty"><b>Sin partido cargado</b>Busca en Prepartido, elige un partido aquí o escribe local y visitante arriba.</div></div>
</div>
</section>

<section id="screen-sistemas" class="screen">
<div class="screen-head"><div><h2>Sistemas</h2><p>Control automático: resultados, cierre, CLV y rendimiento.</p></div><button id="controlBtn" class="primary" onclick="autoControlPicks(true)">Actualizar control</button></div>
<div class="panel"><div class="screen-head" style="margin:0"><div><h3>Auditoría del radar</h3><p>Value liquidado del proveedor en feeds españoles: yield, CLV contra cierre Pinnacle y % que bate el cierre.</p></div><button class="ghost" onclick="loadProviderAudit(true)">Auditar</button></div><div id="providerAudit" style="margin-top:12px"><div class="empty"><b>Sin auditar</b>Si un segmento no bate el cierre con muestra, se apaga.</div></div></div>
<div class="panel" id="bpBacktestPanel">
<h3>Backtesting · crea tu sistema prepartido</h3><p class="muted">Al probar el sistema verás histórico, partidos de los próximos 5 días que cumplen tus parámetros y rentabilidad por equipo en casa, fuera y ambas para quitar o poner equipos por sede.</p>
<p class="muted">Prueba la rentabilidad pasada con cuotas de cierre históricas. Mercados con cuota histórica real: 1X2 y Over/Under 2.5. En el resto verás acierto y cuota real media, sin inventar yield.</p>
<div id="bpBacktestForm"></div>
<div id="bpBacktestOut" style="margin-top:12px"><div class="empty"><b>Sin sistema probado</b>Elige ligas, temporadas, mercado y filtros y pulsa Probar sistema.</div></div>
</div>
<div class="panel" id="bpCommunityPanel">
<h3>Comunidad · sistemas de ejemplo</h3>
<p class="muted">Sistemas ya configurados para cargar en Backtesting con un clic y seguirlos o modificarlos. Son ejemplos creados aquí, no una comunidad real de usuarios.</p>
<div id="bpCommunity"></div>
</div>
<div class="panel"><div id="pickControl"></div><div id="picksSummary"></div><div id="picksBreakdown"></div><div id="picksList"></div>
<details class="league-picker"><summary>Importar o exportar</summary><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px"><button class="ghost" onclick="exportPicks()">Exportar CSV</button><label class="toggle">Importar CSV <input type="file" accept=".csv,text/csv" onchange="importPicks(this)"></label><button class="danger" onclick="clearPicks()">Borrar registro</button></div></details>
</div>
</section>

<section id="screen-alarmas" class="screen">
<div class="screen-head"><div><h2>Alarmas y escaneos</h2><p>El servidor busca value sin 1X2 a las horas programadas y guarda solo alertas nuevas.</p></div><button class="primary" onclick="runScheduledScanNow()">Escanear ahora</button></div>
<div class="panel" id="bpGeneralAlarmsPanel">
<h3>Alarmas generales · ligas completas</h3>
<p class="muted">Como en el manual: elige ligas (las favoritas de tu perfil ya vienen seleccionadas), mercado y filtros de cuota de la casa, valor y cuota real en prepartido, o minuto y marcador en directo. Se comprueban al cargar el cupón y el directo y avisan con notificación del navegador si la activas. Las alarmas de servidor y Telegram de abajo siguen funcionando igual.</p>
<div id="bpGeneralAlarms"></div>
</div>
<div class="panel"><h3>Estado</h3><div id="schedulerState"><div class="loading">Cargando programación…</div></div></div>
<div class="panel"><h3>Programación automática</h3>
<div class="form-grid">
<label class="toggle"><input type="checkbox" id="schedEnabled" onchange="markSchedulerDirty()"> Escaneos activados</label>
<div class="field"><label>Horas (Madrid, separadas por coma)</label><input id="schedTimes" type="text" value="09:30, 16:30" onchange="markSchedulerDirty()"></div>
<div class="field"><label>Ligas</label><select id="schedGroup" onchange="markSchedulerDirty()"><option value="todo">Todo</option><option value="europa">Europa</option><option value="principales">Principales</option></select></div>
<div class="field"><label>Máx. partidos a fondo</label><input id="schedDeep" type="number" min="1" max="12" step="1" value="10" onchange="markSchedulerDirty()"></div>
<div class="field"><label>Calibrada mínima %</label><input id="schedProb" type="number" min="50" max="90" step="1" value="65" onchange="markSchedulerDirty()"></div>
<div class="field"><label>Value calibrado mínimo %</label><input id="schedEdge" type="number" min="0" max="15" step="0.5" value="3" onchange="markSchedulerDirty()"></div>
<div class="field"><label>Máx. alertas por escaneo</label><input id="schedMax" type="number" min="1" max="25" step="1" value="10" onchange="markSchedulerDirty()"></div>
<div class="field"><label>Protección cuota Odds %</label><input id="schedQuota" type="number" min="50" max="100" step="1" value="90" onchange="markSchedulerDirty()"></div>
<label class="toggle"><input type="checkbox" id="schedSpain" onchange="markSchedulerDirty()"> Solo España / Betfair</label>
</div>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:14px"><button class="primary" onclick="saveSchedulerSettings()">Guardar programación</button><button class="ghost" onclick="runScheduledScanNow()">Escanear ahora</button><button class="ghost" onclick="enableNotifications()">Activar notificaciones</button></div>
<p class="detail-note">Por defecto: 09:30 y 16:30, TODAS las ligas activas más ligas extra como radar, mínimo 6 y máximo 10 partidos a fondo, calibrada ≥65% y value ≥3%. Si tras 6 ya hay 2 alertas, para y no gasta más. Sin caché y con todas activas serían hasta unos 117 créditos Odds API por escaneo; en la práctica solo cuentan las ligas en temporada y la caché de 45 min reduce mucho. La misma alerta no se repite en 18 h salvo que la cuota suba 0,03 o el value mejore 1,5 puntos.</p>
<p class="detail-note">Si Render gratuito está dormido a la hora exacta, el escaneo se recupera al despertar si han pasado menos de 3 h. Para avisos fuera de la app puedes conectar Telegram con TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID en Render.</p>
</div>
<div class="panel"><div class="screen-head" style="margin:0"><div><h3>Alertas</h3><p id="alertsSummary">Cargando…</p></div><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="ghost" onclick="loadAlerts(false)">Actualizar</button><button class="ghost" onclick="markAlertsRead()">Marcar leídas</button></div></div><div id="alertsList" style="margin-top:12px"></div></div>
<div class="panel"><h3>Últimos escaneos</h3><div id="scanRunsOut">Cargando…</div></div>
<div class="panel"><details><summary>Comprobación manual con el cupón actual</summary>
<div class="form-grid" style="margin-top:12px">
<div class="field"><label>Value mínimo %</label><input id="alarmEdge" type="number" step="0.5" value="3"></div>
<div class="field"><label>Probabilidad mínima %</label><input id="alarmProb" type="number" step="1" value="0"></div>
<label class="toggle"><input type="checkbox" id="autoAlarms"> Avisar tras buscar</label>
</div>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:14px"><button class="primary" onclick="checkAlarms(true)">Comprobar cupón actual</button></div>
<div id="alarmsOut" style="margin-top:14px"></div></details></div>
</section>

<section id="screen-mas" class="screen">
<div class="screen-head"><div><h2>Más</h2><p>Clasificación, calculadora y ajustes.</p></div></div>
<div class="action-grid" style="margin-bottom:12px"><button class="action" onclick="showScreen('explorador')"><span class="icon">◉</span><b>Explorador</b><span>Forma, H2H y últimos partidos.</span></button><button class="action" onclick="showScreen('alarmas')"><span class="icon">⚑</span><b>Alarmas</b><span>Avisos cuando aparezca value.</span></button></div>
<div class="panel" id="bpAdminPanel">
<h3>Administración de cuenta · tipo BetPractice</h3>
<p class="muted">Dependiendo del perfil activado verás unas ligas, mercados, estadísticas, rachas, casas, cuotas reales y PPP u otros en Prepartido, Directo y Explorador. Puedes crear tantos perfiles como necesites, uno por estrategia.</p>
<div id="bpSettings"></div>
<div id="bpProfiles"></div>
</div>
<div class="panel"><h3>Clasificación</h3><div class="league-actions"><select id="code"><option value="PD">LaLiga</option><option value="PL">Premier League</option><option value="SA">Serie A</option><option value="BL1">Bundesliga</option><option value="FL1">Ligue 1</option><option value="CL">Champions League</option><option value="DED">Eredivisie</option><option value="PPL">Portugal</option><option value="ELC">Championship</option><option value="BSA">Brasil</option></select><button onclick="loadStandings()">Cargar</button></div><div id="standings"></div></div>
<div class="panel"><h3>Calculadora value</h3><div class="form-grid"><div class="field"><label>Probabilidad %</label><input id="prob" type="number" step="0.1" placeholder="Ej. 55"></div><div class="field"><label>Cuota</label><input id="price" type="number" step="0.01" placeholder="Ej. 2.00"></div><div class="field"><label>Bank €</label><input id="bank" type="number" step="1" placeholder="Ej. 100" onchange="setBank(this.value)"></div></div><button class="primary big-btn" onclick="calc()">Calcular</button><div id="calcOut" style="margin-top:12px"></div></div>
<div class="panel"><h3>Motor automático</h3><div class="line-detail"><b>Al abrir la app</b><div class="muted">Si los picks de hoy no están hechos, se lanzan solos una vez al día. No tienes que entrar en ninguna web.</div></div><div class="line-detail"><b>Qué hace solo</b><div class="muted">1. Revisa ligas con partidos en 36 h (preflight gratuito) y el radar OddsPapi Bet365.es vs Pinnacle. 2. Elige 8 candidatos mezclando principales y resto de ligas, comprueba mínimo 4 a fondo y, si no salen 3 picks con probabilidad calibrada del 65% o más, sigue hasta 8. 3. Comprueba goles, ambos marcan, hándicap, córners y tarjetas. 4. Calcula modelo propio por mercado con forma ponderada, xG real en ligas top cuando responde o xG estimado por tiros, estadísticas StatsHub MCP de goles, córners, tarjetas, tiros y faltas si está conectado (web pública de respaldo), alineaciones previstas StatsHub y confirmadas Sofascore/API-Football, bajas/dudosos y árbitro con histórico si existe. 5. Mezcla mercado y modelo en una probabilidad calibrada y ordena solo picks sin 1X2 con calibrada ≥65%, evitando repetir partido, equipos y mercados muy parecidos. 6. Te dice cuota mínima, frescura y stake prudente. 7. Registra los picks en seguimiento, captura el cierre si abres cerca del partido y liquida el resultado solo.</div></div><div class="line-detail"><b>Escaneos programados V29</b><div class="muted">En Alarmas puedes fijar horas. El servidor revisa ligas con partidos en 36 h sin pagar las vacías, comprueba 6 candidatos con los 5 mercados, suma el radar OddsPapi gratis y guarda alertas nuevas sin repetir la misma. Ritmo mensual para no quemar Odds API. Si Render gratuito duerme, recupera el escaneo al despertar dentro de 3 h.</div></div><div class="line-detail"><b>Créditos</b><div class="muted">Usa caché para no repetir llamadas. Actualizar a mano puede gastar créditos otra vez si la caché ha caducado.</div></div></div>
<div class="panel"><details id="connectionsDetails"><summary>Ajustes y conexiones</summary><div id="statshubMsg" style="margin:12px 0"></div><div id="status" style="margin:12px 0">Cargando…</div><button class="ghost" onclick="loadStatus(1)">Probar conexiones</button><p class="muted">Versión 43 mejora Backtesting: partidos de los próximos 5 días que cumplen los parámetros, rentabilidad de cada equipo de las ligas seleccionadas en casa, fuera y ambas, y botones para quitar o poner equipos por sede actualizando histórico y próximos. La V42 soluciona el HTTP 403 de Scoremer probando enlace exacto, ruta /es/ y lector alternativo, y añade cajón para pegar el texto completo de la ficha con Ctrl+A, Ctrl+C y Ctrl+V. La V41 arregla el importador de Scoremer: acepta los dos formatos de ficha, enlaces www y lv, texto pegado alrededor del enlace y rellena ataques, ataques peligrosos, tiros, tiros a puerta y posesión. La V40 añade ritmo manual en la calculadora en directo: ataques, ataques peligrosos, tiros, tiros a puerta y posesión por equipo, clasificación automática cerrado, normal o ida y vuelta y ajuste en gol, córners, tarjetas, próximo gol y resultado final. La V39 pinta en Inicio y Prepartido el listado real de mercados OddsDirect revisados en los partidos de los picks diarios: agregado por mercado y detalle por partido, con selecciones, estado modelado o revisado sin modelo completo y 1X2 marcado como excluido. La V38 integra OddsDirect en picks diarios y alertas: recorre todos los mercados que devuelva Bet365.com, sin 1X2, los modela con StatsHub de equipo y jugador, descuenta el margen completo y exige calibrada ≥65%, mercado ≥58%, value ≥3% y cuota 1,10-2,10. La cuota se confirma en bet365.es. La V37 integra futuros de temporada Odds-API.io: todos los mercados season que devuelva la API, equipos y jugadores, consenso sin margen, mejor cuota española, guardado en seguimiento y liquidación por resultados. Sobre la V36 con la suite tipo BetPractice (perfiles, cuota real, PPP, rachas, explorador Market Analysis/NextGoal/Head2Head, backtesting, comunidad y alarmas generales) sobre la V35. Prueba OddsDirect por pasos con peticiones ligeras, timeout largo y diagnóstico del paso que falla. OddsDirect en modo prueba para contrastar cuotas Bet365 .com contra bet365.es antes de usarlas en picks. Cobertura real: escáner con todas las ligas activas que devuelva la API y partidos en 48 h, radar OddsPapi con relleno de catálogo hasta 9 ligas, conteo honesto de errores y extra desactivadas, StatsHub con guardado permanente cifrado, FootballOdds demo desactivado y ritmo mensual de créditos. Calculadora en directo con histórico de equipos, rangos de probabilidad y fiabilidad según el contexto. Scoremer como fuente de directo por enlace del partido para rellenar minuto, marcador, córners, tarjetas, rojas y tiros a puerta. Calculadora en directo con minuto, marcador, córners y tarjetas. Picks del día y alertas revisando todas las ligas activas. StatsHub MCP como fuente principal si lo conectas con OAuth (no hay API key que copiar; el panel guarda y renueva el token). Si no está conectado o falla, usa la web pública de StatsHub como respaldo, además de Sofascore/API-Football para confirmar alineaciones y bajas. Para que la conexión sobreviva a redeploys, usa disco persistente en Render o DB_PATH en una ruta persistente.</p></details></div>
</section>
</main>
<nav class="bottom-nav">
<button data-nav="inicio" class="active" onclick="showScreen('inicio')"><span>⌂</span>Inicio</button>
<button data-nav="prepartido" onclick="showScreen('prepartido')"><span>▦</span>Prepartido</button>
<button data-nav="futuros" onclick="showScreen('futuros')"><span>◎</span>Futuros</button>
<button data-nav="directo" onclick="openLive()"><span>●</span>Directo</button>
<button data-nav="sistemas" onclick="showScreen('sistemas')"><span>≡</span>Sistemas</button>
<button data-nav="mas" onclick="showScreen('mas')"><span>☰</span>Más<em id="alarmBadgeBottom" class="nav-badge" hidden>0</em></button>
</nav>
<script>
let timer=null;
async function api(path,options={}){
  let headers={...(options.headers||{})};
  const pw=sessionStorage.getItem('appPassword')||'';
  if(pw) headers['x-app-password']=pw;
  let r=await fetch(path,{...options,headers});
  if(r.status===401&&!options.silentAuth){
    const p=prompt('Contraseña de la app');
    if(p){sessionStorage.setItem('appPassword',p);return api(path,options);}
  }
  const data=await r.json();
  if(!r.ok) throw new Error(data.detail||('HTTP '+r.status));
  return data;
}
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
async function connectStatsHub(){
  try{const d=await api('/api/statshub/oauth/start');window.location.href=d.authorizationUrl;}
  catch(e){alert(e.message);}
}
async function disconnectStatsHub(){
  if(!confirm('¿Desconectar StatsHub MCP de esta app?'))return;
  try{await api('/api/statshub/oauth/disconnect');loadStatus(0);}
  catch(e){alert(e.message);}
}
async function copyStatsHubBlob(){
  try{
    const d=await api('/api/statshub/token-blob');
    await navigator.clipboard.writeText(d.blob);
    alert('Copiado. En Render crea la variable '+d.env+' y pega el texto copiado como valor. No lo mandes por chat.');
  }catch(e){alert(e.message);}
}
async function loadOddsDirectSample(){
  const el=document.getElementById('oddsDirectSample');
  if(!el)return;
  const btn=document.getElementById('oddsDirectBtn');
  if(btn){btn.disabled=true;btn.textContent='Probando… puede tardar';}
  el.innerHTML='<span class="muted">Probando OddsDirect por pasos: competiciones, partidos y cuotas. Puede tardar hasta un minuto si la beta va lenta.</span>';
  try{
    const d=await api('/api/oddsdirect/sample?force=1');
    if(!d.configured){el.innerHTML='<span class="bad">'+esc(d.message||'Sin clave')+'</span>';return;}
    if(d.error){el.innerHTML='<span class="bad" style="overflow-wrap:anywhere">OddsDirect error: '+esc(d.error)+'</span>'+((d.steps&&d.steps.length)?'<div class="muted">'+d.steps.map(esc).join(' · ')+'</div>':'');return;}
    const fmt=arr=>(arr&&arr.length)?arr.map(x=>esc(x.name)+' <b>'+Number(x.odds).toFixed(2)+'</b>').join(' · '):'<span class="muted">sin dato</span>';
    const pair=p=>p?(esc(p.market)+' '+esc(p.line)+': '+fmt(p.selections)):'<span class="muted">sin dato</span>';
    let h='<div class="muted">'+esc(d.note||'')+'</div>';
    h+='<div>Competiciones: <b>'+esc(d.competitions??'-')+'</b> · partidos en la fuente: <b>'+esc(d.fixturesTotal??'-')+'</b> · próximos revisables: <b>'+esc(d.upcoming72h??'-')+'</b> · uso local '+esc(d.usage)+'/'+esc(d.cap)+(d.remainingReal!==null&&d.remainingReal!==undefined?' · restantes reales <b>'+esc(d.remainingReal)+'</b>':'')+(d.elapsedSeconds?' · '+esc(d.elapsedSeconds)+' s':'')+'</div>';
    if(d.steps&&d.steps.length)h+='<div class="muted">'+d.steps.map(esc).join(' · ')+'</div>';
    (d.samples||[]).forEach(x=>{
      const when=x.kickoff?new Date(x.kickoff).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
      h+='<div class="line-detail"><b>'+esc(x.match)+'</b><div class="muted">'+esc(x.competition)+' · '+esc(when)+' · '+esc(x.selections)+' selecciones · '+esc(x.marketKeysCount)+' mercados</div>'
        +'<div>1X2: '+fmt(x.result)+'</div>'
        +'<div>Goles 2.5: '+fmt(x.goals25)+'</div>'
        +'<div>Ambos marcan: '+fmt(x.btts)+'</div>'
        +'<div>Córners: '+pair(x.corners)+'</div>'
        +'<div>Tarjetas: '+pair(x.cards)+'</div>'
        +'<div class="muted" style="font-size:11px;word-break:break-word">'+esc((x.marketKeys||[]).join(' · '))+'</div></div>';
    });
    if(!(d.samples||[]).length)h+='<div class="empty"><b>Sin partidos de muestra</b>La clave responde, pero no hay partidos revisables en la ventana.</div>';
    el.innerHTML=h;
  }catch(e){el.innerHTML='<span class="bad" style="overflow-wrap:anywhere">'+esc(e.message)+'</span>';}
  finally{const btn=document.getElementById('oddsDirectBtn');if(btn){btn.disabled=false;btn.textContent='Probar OddsDirect';}}
}

function handleStatsHubReturn(){
  const params=new URLSearchParams(window.location.search);
  const value=params.get('statshub');
  if(!value)return;
  showScreen('mas');
  const details=document.getElementById('connectionsDetails');if(details)details.open=true;
  const msg=document.getElementById('statshubMsg');
  if(msg)msg.innerHTML=value==='connected'?'<span class="ok">StatsHub MCP conectado. Pulsa Probar conexiones para ver herramientas y cupo.</span>':value==='scope'?'<span class="bad">StatsHub rechazó offline_access. Pulsa Conectar StatsHub otra vez y ya irá sin ese scope.</span>':value==='client'?'<span class="bad">StatsHub rechazó el cliente registrado. Pulsa Conectar StatsHub otra vez para registrar uno nuevo.</span>':'<span class="bad">No se pudo conectar StatsHub MCP. Revisa APP_PASSWORD/PUBLIC_BASE_URL y vuelve a intentarlo.</span>';
  history.replaceState({},'',window.location.pathname);
}
async function loadStatus(test=0){
  const el=document.getElementById('status');
  try{
    const s=await api('/api/status?test='+test);
    el.innerHTML=Object.entries(s).map(([k,v])=>{
      if(k==='statshubMcp'){
        const state=v.connected?'<span class="ok">conectado</span>':'<span class="bad">sin conectar</span>';
        const refresh=v.hasRefreshToken?' · refresh token guardado':'';
        const tools=v.tools?' · '+v.tools+' herramientas':'';
        const button=v.connected?(v.source==='env'||v.source==='env-blob'?'<button class="ghost" onclick="connectStatsHub()">Reconectar por OAuth</button> <span class="ok">guardado permanente</span>':'<button class="ghost" onclick="connectStatsHub()">Reconectar</button> <button class="ghost" onclick="copyStatsHubBlob()">Copiar guardado permanente</button> <button class="ghost" onclick="disconnectStatsHub()">Desconectar</button>'):'<button class="primary" onclick="connectStatsHub()">Conectar StatsHub</button>';
        return '<div class="line-detail"><b>StatsHub MCP</b><div>'+state+' · uso '+v.usage+'/'+v.cap+refresh+tools+(v.test?' · prueba: '+esc(v.test):'')+'</div><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px">'+button+'</div><div class="muted">Sin API key: OAuth una vez y el servidor renueva el token solo.</div></div>';
      }
      if(k==='oddsDirect'){
        return '<div class="line-detail"><b>OddsDirect Bet365 .com</b><div>'+(v.configured?'<span class="ok">configurada</span>':'<span class="bad">sin clave</span>')+' · uso local '+v.usage+'/'+v.cap+(v.remainingReal!==null&&v.remainingReal!==undefined?' · <b>restantes reales '+v.remainingReal+'</b>':'')+(v.test?' · prueba: '+esc(v.test):'')+'</div><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px"><button class="ghost" id="oddsDirectBtn" onclick="loadOddsDirectSample()">Probar OddsDirect</button></div><div class="muted">V40: alimenta picks diarios y alertas con todos los mercados modelables, sin 1X2. Este botón enseña una muestra y el listado bruto por partido. Confirma la cuota en bet365.es. Clave en Render: ODDS_DIRECT_KEY.</div><div id="oddsDirectSample" style="margin-top:8px;overflow-wrap:anywhere"></div></div>';
      }
      if(k==='scoremer'){
        return '<div class="line-detail"><b>Scoremer directo</b><div><span class="ok">sin clave</span> · importador por enlace del partido en Directo</div><div class="muted">No hay API pública: pega el enlace del partido y rellena la calculadora. Si bloquea la IP del servidor con HTTP 403, pega el texto completo de la ficha en el cajón de Directo.</div></div>';
      }
      return '<div>'+esc(k)+': '+(v.suspended?'<span class="bad">suspendida · ignorada</span>':v.demo?'<span class="bad">demo · no se usa</span>':v.configured?'<span class="ok">configurada</span>':'<span class="bad">sin clave</span>')+' · uso local '+v.usage+'/'+v.cap+(v.remainingReal!==null&&v.remainingReal!==undefined?' · <b>restantes reales '+v.remainingReal+'</b>':'')+(v.test?' · prueba: '+esc(v.test):'')+'</div>';
    }).join('');
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
let lastFixtures=null,lastRenderedFixtures=[];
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
    if(!bpLivePass(x))return false;
    return true;
  });
  lastRenderedFixtures=filtered.slice(0,120);const rows=lastRenderedFixtures.map((x,index)=>{
    const f=x.fixture||{},t=x.teams||{},g=x.goals||{},l=x.league||{};
    const when=f.date?new Date(f.date).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
    const detail='<button class="ghost" onclick="useLiveFixture('+index+')">Calcular directo</button> <button class="ghost" onclick="searchScoremer('+index+')">Buscar Scoremer</button>'+((f.id&&f.source!=='footballData')?' <button class="ghost" onclick="loadFixtureDetail('+f.id+')">Eventos y stats</button>':'');
    const timeHtml=f.status?.elapsed?'<div class="fixture-minute">'+esc(f.status.elapsed)+'&#39;</div><div class="fixture-meta">'+esc(when)+'</div>':esc(when)+'<div class="fixture-meta">'+esc(f.status?.short||'')+'</div>';
    return '<div class="fixture-card"><div class="fixture-time">'+timeHtml+'</div><div><div class="fixture-teams">'+esc(t.home?.name)+'<br>'+esc(t.away?.name)+'</div><div class="fixture-meta">'+esc(l.name)+'</div>'+detail+'</div><div class="fixture-score">'+esc(g.home??'-')+'-'+esc(g.away??'-')+'</div></div>';
  }).join('');
  el.innerHTML='<div class="summary-bar"><span class="pill">'+filtered.length+' partidos</span>'+(notice?'<span class="pill">'+esc(notice)+'</span>':'')+'</div>'+(errs?'<p class="bad">'+esc(errs)+'</p>':'')+(rows||'<div class="empty"><b>Sin partidos</b>Prueba a quitar filtros o carga próximos partidos.</div>')+'<div id="fixtureDetail"></div>';
  bpCheckGeneralAlarms(false);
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
async function loadFixtures(){const el=document.getElementById('fixtures');el.innerHTML='<div class="loading">Cargando próximos partidos…</div>';try{renderFixtures(await api('/api/fixtures'),el);}catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}}
async function loadLive(){const el=document.getElementById('fixtures');el.innerHTML='<div class="loading">Cargando directo…</div>';try{renderFixtures(await api('/api/live'),el);}catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}}
let liveContext=null;
let liveMatchSignals=null;
function parseLiveMinute(value){
  const txt=String(value??'').trim().replace(',', '.');
  const m=txt.match(/^(\d+(?:\.\d+)?)(?:\s*\+\s*(\d+(?:\.\d+)?))?/);
  if(!m)return 0;
  return Math.max(0,Math.min(120,(parseFloat(m[1])||0)+(parseFloat(m[2])||0)));
}
function liveShareElapsed(minute,points){
  minute=Math.max(0,Math.min(95,minute||0));
  for(let i=1;i<points.length;i++){
    if(minute<=points[i][0]){
      const x0=points[i-1][0],y0=points[i-1][1],x1=points[i][0],y1=points[i][1];
      return y0+(y1-y0)*(minute-x0)/Math.max(1,x1-x0);
    }
  }
  return 1;
}
function liveRemainingLambda(minute,current,expected,points,alpha,stateMult,minMult,maxMult){
  const share=liveShareElapsed(minute,points);
  const expectedElapsed=expected*share;
  let pace=(alpha+Math.max(0,current))/(alpha+expectedElapsed);
  pace=Math.max(minMult,Math.min(maxMult,pace));
  return Math.max(0,expected*(1-share)*pace*(stateMult||1));
}

function livePair(home,away){
  const h=(home===null||home===undefined||home===''||!isFinite(home))?null:Math.max(0,Number(home));
  const a=(away===null||away===undefined||away===''||!isFinite(away))?null:Math.max(0,Number(away));
  if(h===null&&a===null)return null;
  return {home:h??0,away:a??0,total:(h??0)+(a??0),complete:h!==null&&a!==null};
}
function liveMatchProfile(input,minute,shareElapsed){
  const attacks=livePair(input.attacksHome,input.attacksAway);
  const dangerous=livePair(input.dangerousAttacksHome,input.dangerousAttacksAway);
  const shots=livePair(input.shotsHome,input.shotsAway);
  const shotsOn=livePair(input.shotsOnTargetHome,input.shotsOnTargetAway);
  const possession=livePair(input.possessionHome,input.possessionAway);
  const elapsed=Math.max(0.08,Math.min(1,shareElapsed||minute/95));
  const linearElapsed=Math.max(0.08,Math.min(1,minute/90));
  const components=[];
  const addComponent=(key,label,pair,expected,weight)=>{
    if(!pair||pair.total<=0)return;
    const ratio=Math.max(0.25,Math.min(2.2,(pair.total+2)/(expected+2)));
    const balance=pair.complete&&pair.total>0?2*Math.min(pair.home,pair.away)/pair.total:0.65;
    components.push({key,label,home:pair.home,away:pair.away,total:pair.total,per90:pair.total/Math.max(0.12,linearElapsed),ratio,balance,weight,homeShare:pair.total>0?pair.home/pair.total:0.5});
  };
  addComponent('dangerous','Ataques peligrosos',dangerous,88*elapsed,0.34);
  addComponent('shotsOn','Tiros a puerta',shotsOn,8.6*elapsed,0.27);
  addComponent('shots','Tiros',shots,25.5*elapsed,0.24);
  addComponent('attacks','Ataques',attacks,215*linearElapsed,0.15);
  if(!components.length&&!possession){
    return {available:false,type:'sin-datos',label:'Sin ritmo manual',score:1,paceRatio:1,balance:null,confidence:'sin datos',goalMult:1,cornerMult:1,cardMult:1,components:[],homeThreatShare:null,possessionHome:null,possessionAway:null,dominanceLabel:''};
  }
  const weightSum=components.reduce((sum,x)=>sum+x.weight,0)||1;
  const paceRatio=components.length?Math.exp(components.reduce((sum,x)=>sum+x.weight*Math.log(x.ratio),0)/weightSum):1;
  let balance=components.length?components.reduce((sum,x)=>sum+x.weight*x.balance,0)/weightSum:null;
  let possessionHome=null,possessionAway=null,possessionBalance=null;
  if(possession&&possession.total>0){
    possessionHome=100*possession.home/possession.total;
    possessionAway=100-possessionHome;
    possessionBalance=2*Math.min(possessionHome,possessionAway)/100;
    balance=balance===null?possessionBalance:0.82*balance+0.18*possessionBalance;
  }
  const score=paceRatio*(0.78+0.22*(balance??0.7));
  let type='normal',label='Normal';
  if(components.length<2||minute<10){type='provisional';label='Normal provisional';}
  else if(score<0.82){type='cerrado';label='Cerrado';}
  else if(score>1.13){type='ida-vuelta';label='Ida y vuelta';}
  const coverage=Math.min(1,components.length/3);
  const reliability=Math.max(0.25,Math.min(1,minute/60))*coverage;
  const confidence=(minute>=45&&components.length>=3)?'alta':(minute>=25&&components.length>=2)?'media':'baja';
  const typeGoal=type==='cerrado'?-0.04:type==='ida-vuelta'?0.04:0;
  const typeCorner=type==='cerrado'?-0.03:type==='ida-vuelta'?0.03:0;
  const goalMult=Math.max(0.72,Math.min(1.32,1+reliability*(0.38*Math.log(paceRatio)+typeGoal)));
  const cornerMult=Math.max(0.78,Math.min(1.25,1+reliability*(0.28*Math.log(paceRatio)+typeCorner)));
  const cardMult=type==='cerrado'?1.06:type==='ida-vuelta'?0.98:1;
  let homeThreatShare=null;
  if(components.length){
    homeThreatShare=components.reduce((sum,x)=>sum+x.weight*x.homeShare,0)/weightSum;
    if(possessionHome!==null)homeThreatShare=0.88*homeThreatShare+0.12*(possessionHome/100);
  }else if(possessionHome!==null){homeThreatShare=possessionHome/100;}
  let dominanceLabel='';
  if(homeThreatShare!==null&&Math.abs(homeThreatShare-0.5)>=0.16)dominanceLabel=homeThreatShare>0.5?'Dominio local':'Dominio visitante';
  return {available:true,type,label,score,paceRatio,balance,confidence,reliability,goalMult,cornerMult,cardMult,components,homeThreatShare,possessionHome,possessionAway,dominanceLabel};
}
function liveProbabilities(input){
  const minute=parseLiveMinute(input.minute);
  const hg=Math.max(0,input.homeGoals||0),ag=Math.max(0,input.awayGoals||0);
  const hc=Math.max(0,input.homeCorners||0),ac=Math.max(0,input.awayCorners||0);
  const hCards=Math.max(0,input.homeCards||0),aCards=Math.max(0,input.awayCards||0);
  const reds=Math.max(0,(input.homeReds||0)+(input.awayReds||0));
  const expGoals=Math.max(0.5,Math.min(5,input.expectedGoals||2.6));
  const expCorners=Math.max(4,Math.min(18,input.expectedCorners||10));
  const expCards=Math.max(1,Math.min(9,input.expectedCards||4.2));
  const diff=Math.abs(hg-ag);
  const late=minute<=0?0:minute<45?0.3:minute<60?0.6:minute<75?0.85:1;
  const goalPoints=[[0,0],[15,0.13],[30,0.28],[45,0.44],[60,0.60],[75,0.77],[90,0.94],[95,1]];
  const cornerPoints=[[0,0],[15,0.15],[30,0.31],[45,0.46],[60,0.62],[75,0.78],[90,0.94],[95,1]];
  const cardPoints=[[0,0],[15,0.10],[30,0.22],[45,0.34],[60,0.50],[75,0.68],[90,0.90],[95,1]];
  let goalState=1+late*(diff===0?0.07:diff===1?0.11:diff===2?-0.03:-0.16);
  goalState*=1+0.03*reds;
  let lambdaGoals=liveRemainingLambda(minute,hg+ag,expGoals,goalPoints,3.2,goalState,0.5,1.8);
  const profile=liveMatchProfile(input,minute,liveShareElapsed(minute,goalPoints));
  const hasManualShotsOn=(input.shotsOnTargetHome!==null&&input.shotsOnTargetHome!==undefined&&isFinite(input.shotsOnTargetHome))||(input.shotsOnTargetAway!==null&&input.shotsOnTargetAway!==undefined&&isFinite(input.shotsOnTargetAway));
  if(profile.available)lambdaGoals*=profile.goalMult;
  if(!hasManualShotsOn&&isFinite(input.shotsOnTarget)&&input.shotsOnTarget!==null&&input.shotsOnTarget!==''){
    const share=liveShareElapsed(minute,goalPoints);
    const sotMult=Math.max(0.75,Math.min(1.35,Math.sqrt((2+Math.max(0,input.shotsOnTarget))/(2+8.5*share))));
    lambdaGoals*=Math.pow(sotMult,0.6);
  }
  if(minute>=10){
    const shareElapsed=liveShareElapsed(minute,goalPoints);
    if(input.xgHome!==null&&input.xgHome!==undefined&&input.xgAway!==null&&input.xgAway!==undefined&&isFinite(input.xgHome)&&isFinite(input.xgAway)){
      const xgTotal=Math.max(0,input.xgHome)+Math.max(0,input.xgAway);
      const expectedXg=Math.max(0.05,expGoals*shareElapsed*0.92);
      const xgMult=Math.max(0.8,Math.min(1.25,Math.sqrt((0.35+xgTotal)/(0.35+expectedXg))));
      lambdaGoals*=Math.pow(xgMult,0.5);
    }
    if(!profile.available&&input.dangerousAttacksHome!==null&&input.dangerousAttacksHome!==undefined&&input.dangerousAttacksAway!==null&&input.dangerousAttacksAway!==undefined&&isFinite(input.dangerousAttacksHome)&&isFinite(input.dangerousAttacksAway)){
      const daTotal=Math.max(0,input.dangerousAttacksHome)+Math.max(0,input.dangerousAttacksAway);
      const expectedDa=Math.max(5,80*shareElapsed);
      const daMult=Math.max(0.85,Math.min(1.18,Math.sqrt((20+daTotal)/(20+expectedDa))));
      lambdaGoals*=Math.pow(daMult,0.35);
    }
  }
  let cornerState=1+late*(diff===0?0.04:diff===1?0.12:diff===2?0.02:-0.08);
  cornerState*=Math.pow(0.94,reds);
  let lambdaCorners=liveRemainingLambda(minute,hc+ac,expCorners,cornerPoints,5,cornerState,0.5,1.8);
  if(profile.available)lambdaCorners*=profile.cornerMult;
  let cardState=1+late*(diff===0?0.10:diff===1?0.12:diff===2?0.04:0.02);
  cardState*=Math.pow(1.08,reds);
  let lambdaCards=liveRemainingLambda(minute,hCards+aCards,expCards,cardPoints,4,cardState,0.5,1.55);
  if(isFinite(input.fouls)&&input.fouls!==null&&input.fouls!==''){
    const share=liveShareElapsed(minute,cornerPoints);
    const foulMult=Math.max(0.8,Math.min(1.3,Math.sqrt((6+Math.max(0,input.fouls))/(6+24*share))));
    lambdaCards*=Math.pow(foulMult,0.7);
  }
  if(profile.available)lambdaCards*=profile.cardMult;
  const hasHistoricalShare=input.homeGoalShare!==null&&input.homeGoalShare!==undefined&&isFinite(input.homeGoalShare);
  let homeShare=hasHistoricalShare?input.homeGoalShare:0.54;
  if(hg<ag)homeShare+=(hasHistoricalShare?0.03:0.06)*late;
  if(ag<hg)homeShare-=(hasHistoricalShare?0.03:0.06)*late;
  if(!hasHistoricalShare)homeShare+=(hc-ac)/Math.max(10,hc+ac)*0.08;
  homeShare-=0.12*(input.homeReds||0);
  homeShare+=0.12*(input.awayReds||0);
  if(input.xgHome!==null&&input.xgHome!==undefined&&input.xgAway!==null&&input.xgAway!==undefined&&isFinite(input.xgHome)&&isFinite(input.xgAway)){
    const xgTotal=Math.max(0,input.xgHome)+Math.max(0,input.xgAway);
    if(xgTotal>=0.3)homeShare=0.7*homeShare+0.3*(Math.max(0,input.xgHome)/xgTotal);
  }
  if(profile.available&&profile.homeThreatShare!==null){
    const threatWeight=0.18+0.24*(profile.reliability||0.4);
    homeShare=(1-threatWeight)*homeShare+threatWeight*profile.homeThreatShare;
  }else if(input.dangerousAttacksHome!==null&&input.dangerousAttacksHome!==undefined&&input.dangerousAttacksAway!==null&&input.dangerousAttacksAway!==undefined&&isFinite(input.dangerousAttacksHome)&&isFinite(input.dangerousAttacksAway)){
    const daTotal=Math.max(0,input.dangerousAttacksHome)+Math.max(0,input.dangerousAttacksAway);
    if(daTotal>=10)homeShare=0.85*homeShare+0.15*(Math.max(0,input.dangerousAttacksHome)/daTotal);
  }
  homeShare=Math.max(0.2,Math.min(0.8,homeShare));
  const lh=lambdaGoals*homeShare,la=lambdaGoals*(1-homeShare);
  const pGoal=1-Math.exp(-lambdaGoals);
  const pCorner=1-Math.exp(-lambdaCorners);
  const pCard=1-Math.exp(-lambdaCards);
  let btts;
  if(hg>0&&ag>0)btts=1;
  else if(hg===0&&ag===0)btts=(1-Math.exp(-lh))*(1-Math.exp(-la));
  else if(hg===0)btts=1-Math.exp(-lh);
  else btts=1-Math.exp(-la);
  let homeWin=0,draw=0,awayWin=0;
  const ph=poissonPmf(lh,10),pa=poissonPmf(la,10);
  for(let h=0;h<=10;h++)for(let a=0;a<=10;a++){
    const p=ph[h]*pa[a],fh=hg+h,fa=ag+a;
    if(fh>fa)homeWin+=p;else if(fh===fa)draw+=p;else awayWin+=p;
  }
  return {minute,totalGoals:hg+ag,totalCorners:hc+ac,totalCards:hCards+aCards,
    remainingMinutes:Math.max(0,95-minute),lambdaGoals,lambdaCorners,lambdaCards,
    pGoal,pGoal2:poissonOver(lambdaGoals,1.5),pNoGoal:Math.exp(-lambdaGoals),
    pCorner,pCorner2:poissonOver(lambdaCorners,1.5),pCorner3:poissonOver(lambdaCorners,2.5),
    pCard,pCard2:poissonOver(lambdaCards,1.5),pCard3:poissonOver(lambdaCards,2.5),
    nextHome:pGoal*homeShare,nextAway:pGoal*(1-homeShare),homeShare,btts,homeWin,draw,awayWin,profile};
}
function liveFairOdds(p){return p>0.001?fmtOdds(1/p):'—';}
function liveResultCard(title,mainLabel,p,lines,lambda,rangeText=''){
  const cls=p>=0.65?'good':p>=0.5?'mid':'';
  return '<div class="live-result '+cls+'"><h4>'+title+'</h4><div class="live-big">'+pctFmt(p,1)+'</div>'
    +(rangeText?'<div class="pick-meta">rango orientativo '+rangeText+'</div>':'')
    +'<div class="pick-meta">'+mainLabel+' · cuota justa <b>'+liveFairOdds(p)+'</b></div>'
    +lines.map(x=>'<div class="live-line"><span>'+x[0]+'</span><b>'+pctFmt(x[1],1)+' · '+liveFairOdds(x[1])+'</b></div>').join('')
    +'<div class="pick-meta">Esperados hasta el final: '+lambda.toFixed(2)+'</div></div>';
}
function liveNum(id){
  const el=document.getElementById(id);
  if(!el||el.value==='')return null;
  const v=parseFloat(String(el.value).replace(',', '.'));
  return isFinite(v)?v:null;
}
function calculateLive(){
  const out=document.getElementById('liveCalcOut');
  if(!out)return null;
  const sig=k=>{const v=liveMatchSignals?liveMatchSignals[k]:undefined;return (v===null||v===undefined||!isFinite(v))?undefined:v;};
  const baseInput={
    minute:document.getElementById('liveCalcMinute')?.value,
    homeGoals:liveNum('liveCalcHomeGoals')||0,awayGoals:liveNum('liveCalcAwayGoals')||0,
    homeCorners:liveNum('liveCalcHomeCorners')||0,awayCorners:liveNum('liveCalcAwayCorners')||0,
    homeCards:liveNum('liveCalcHomeCards')||0,awayCards:liveNum('liveCalcAwayCards')||0,
    homeReds:liveNum('liveCalcHomeReds')||0,awayReds:liveNum('liveCalcAwayReds')||0,
    expectedGoals:liveNum('liveCalcExpGoals')||2.6,expectedCorners:liveNum('liveCalcExpCorners')||10,
    expectedCards:liveNum('liveCalcExpCards')||4.2,
    shotsOnTarget:liveNum('liveCalcShotsOn'),fouls:liveNum('liveCalcFouls'),
    attacksHome:liveNum('liveCalcHomeAttacks')??sig('attacksHome'),attacksAway:liveNum('liveCalcAwayAttacks')??sig('attacksAway'),
    shotsHome:liveNum('liveCalcHomeShots')??sig('shotsHome'),shotsAway:liveNum('liveCalcAwayShots')??sig('shotsAway'),
    shotsOnTargetHome:liveNum('liveCalcHomeShotsOn')??sig('shotsOnTargetHome'),shotsOnTargetAway:liveNum('liveCalcAwayShotsOn')??sig('shotsOnTargetAway'),
    possessionHome:liveNum('liveCalcHomePossession')??sig('possessionHome'),possessionAway:liveNum('liveCalcAwayPossession')??sig('possessionAway'),
    homeGoalShare:(liveContext&&liveContext.homeGoalShare!==null&&liveContext.homeGoalShare!==undefined&&isFinite(liveContext.homeGoalShare))?liveContext.homeGoalShare:undefined,
    xgHome:sig('xgHome'),xgAway:sig('xgAway'),
    dangerousAttacksHome:liveNum('liveCalcHomeDangerous')??sig('dangerousAttacksHome'),dangerousAttacksAway:liveNum('liveCalcAwayDangerous')??sig('dangerousAttacksAway')
  };
  const r=liveProbabilities(baseInput);
  const conf=(liveContext&&isFinite(liveContext.confidence))?liveContext.confidence:0.35;
  const goalSpread=Math.max(0.08,0.20-0.10*conf);
  const cornerSpread=Math.max(0.05,0.14-0.06*conf);
  const cardSpread=Math.max(0.10,0.24-0.12*conf);
  const baseShare=isFinite(baseInput.homeGoalShare)?baseInput.homeGoalShare:0.54;
  const shareDelta=(liveContext&&liveContext.supported)?0.06:0.12;
  const low=liveProbabilities({...baseInput,
    expectedGoals:baseInput.expectedGoals*(1-goalSpread),
    expectedCorners:baseInput.expectedCorners*(1-cornerSpread),
    expectedCards:baseInput.expectedCards*(1-cardSpread),
    homeGoalShare:Math.max(0.2,baseShare-shareDelta)});
  const high=liveProbabilities({...baseInput,
    expectedGoals:baseInput.expectedGoals*(1+goalSpread),
    expectedCorners:baseInput.expectedCorners*(1+cornerSpread),
    expectedCards:baseInput.expectedCards*(1+cardSpread),
    homeGoalShare:Math.min(0.8,baseShare+shareDelta)});
  const range=(a,b)=>pctFmt(Math.min(a,b),0)+'-'+pctFmt(Math.max(a,b),0);
  const confLabel=conf<0.5?'baja':conf<0.68?'media':'media-alta';
  const g=r.totalGoals,c=r.totalCorners,k=r.totalCards;
  const prof=r.profile||{};
  const signedPct=v=>((v>=0?'+':'')+(v*100).toFixed(0)+'%');
  const profilePill=prof.available?'<span class="pill green">Tipo: '+esc(prof.label)+(prof.dominanceLabel?' · '+esc(prof.dominanceLabel):'')+'</span>':'<span class="pill">Tipo: sin ritmo manual</span>';
  const profileHtml=prof.available
    ? '<div class="line-detail"><b>Partido '+esc(prof.label.toLowerCase())+'</b> · índice de ritmo '+prof.score.toFixed(2)+' · confianza '+esc(prof.confidence)
      +(prof.balance!==null&&prof.balance!==undefined?' · equilibrio entre equipos '+pctFmt(prof.balance,0):'')
      +(prof.possessionHome!==null&&prof.possessionHome!==undefined?' · posesión '+prof.possessionHome.toFixed(0)+'% - '+prof.possessionAway.toFixed(0)+'%':'')
      +'<br><span class="muted">'
      +(prof.components.length?prof.components.map(x=>esc(x.label)+' '+x.home+'-'+x.away+' ('+x.per90.toFixed(x.key==='attacks'||x.key==='dangerous'?0:1)+' por 90)').join(' · '):'Solo posesión: no basta para clasificar el ritmo, se usa para el reparto local/visitante.')
      +'</span><br>Ajuste aplicado: gol '+signedPct(prof.goalMult-1)+' · córners '+signedPct(prof.cornerMult-1)+' · tarjetas '+signedPct(prof.cardMult-1)
      +(prof.homeThreatShare!==null&&prof.homeThreatShare!==undefined?' · amenaza local '+pctFmt(prof.homeThreatShare,0)+' / visitante '+pctFmt(1-prof.homeThreatShare,0):'')
      +'</div>'
    : '<div class="line-detail"><b>Tipo de partido sin clasificar.</b> <span class="muted">Pon ataques, ataques peligrosos, tiros, tiros a puerta y posesión por equipo para que decida si es cerrado, normal o ida y vuelta.</span></div>';
  out.innerHTML='<div class="summary-bar"><span class="pill green">Min '+r.minute+'</span>'+profilePill+'<span class="pill">Marcador total '+g+' goles</span><span class="pill">Córners '+c+'</span><span class="pill">Tarjetas '+k+'</span><span class="pill">Quedan ~'+Math.round(r.remainingMinutes)+' min</span><span class="pill">Fiabilidad '+confLabel+'</span></div>'+profileHtml
    +'<div class="live-result-grid">'
    +liveResultCard('⚽ Otro gol','Over '+(g+0.5)+' goles',r.pGoal,[['2 goles más · Over '+(g+1.5),r.pGoal2],['Sin más goles · Under '+(g+0.5),r.pNoGoal]],r.lambdaGoals,range(low.pGoal,high.pGoal))
    +liveResultCard('🚩 Otro córner','Over '+(c+0.5)+' córners',r.pCorner,[['2 córners más · Over '+(c+1.5),r.pCorner2],['3 córners más · Over '+(c+2.5),r.pCorner3]],r.lambdaCorners,range(low.pCorner,high.pCorner))
    +liveResultCard('🟨 Otra tarjeta','Over '+(k+0.5)+' tarjetas',r.pCard,[['2 tarjetas más · Over '+(k+1.5),r.pCard2],['3 tarjetas más · Over '+(k+2.5),r.pCard3]],r.lambdaCards,range(low.pCard,high.pCard))
    +'</div>'
    +'<div class="line-detail"><b>Próximo gol:</b> local '+pctFmt(r.nextHome,1)+' · sin más goles '+pctFmt(r.pNoGoal,1)+' · visitante '+pctFmt(r.nextAway,1)+'<br><b>Ambos marcan al final:</b> '+pctFmt(r.btts,1)+' · <b>Resultado final:</b> 1 '+pctFmt(r.homeWin,1)+' · X '+pctFmt(r.draw,1)+' · 2 '+pctFmt(r.awayWin,1)
    +liveManualOddsHtml(low)
    +'<br><span class="muted">Rango orientativo: próximo gol local '+range(low.nextHome,high.nextHome)+' · gana local '+range(low.homeWin,high.homeWin)+'. '+(liveContext&&liveContext.supported?'Con histórico de equipos el rango se estrecha, pero sigue sin ser una frecuencia de escenarios idénticos.':'Sin histórico de equipos, el rango es ancho a propósito.')+'</span></div>';
  return r;
}
async function loadLiveContext(homeName,awayName,leagueName){
  const home=(homeName||document.getElementById('liveCalcHomeTeam')?.value||'').trim();
  const away=(awayName||document.getElementById('liveCalcAwayTeam')?.value||'').trim();
  const league=(leagueName!==undefined&&leagueName!==null?leagueName:(document.getElementById('liveCalcLeague')?.value||'')).trim();
  const info=document.getElementById('liveContextInfo');
  if(!home||!away){if(info)info.textContent='Pon equipo local y visitante para cargar el histórico. Sin eso se usa un partido medio.';return null;}
  const setVal=(id,v)=>{const el=document.getElementById(id);if(el)el.value=v;};
  setVal('liveCalcHomeTeam',home);setVal('liveCalcAwayTeam',away);if(league)setVal('liveCalcLeague',league);
  if(info)info.textContent='Cargando histórico de '+home+' y '+away+'…';
  try{
    const res=await api('/api/live-context?home='+encodeURIComponent(home)+'&away='+encodeURIComponent(away)+'&league='+encodeURIComponent(league));
    const d=res.data||{};
    liveContext=d;
    if(isFinite(d.expectedGoals))setVal('liveCalcExpGoals',Number(d.expectedGoals).toFixed(2));
    if(isFinite(d.expectedCorners))setVal('liveCalcExpCorners',Number(d.expectedCorners).toFixed(1));
    if(isFinite(d.expectedCards))setVal('liveCalcExpCards',Number(d.expectedCards).toFixed(1));
    if(info){
      const conf=isFinite(d.confidence)?d.confidence:0.35;
      const confLabel=conf<0.5?'baja':conf<0.68?'media':'media-alta';
      let txt='<b>Contexto:</b> '+esc(home)+' - '+esc(away)+' · goles esperados '+Number(d.expectedGoals||2.6).toFixed(2)+' ('+Number(d.lh||0).toFixed(2)+' - '+Number(d.la||0).toFixed(2)+') · córners '+Number(d.expectedCorners||10).toFixed(1)+' · tarjetas '+Number(d.expectedCards||4.2).toFixed(1)+' · fiabilidad '+confLabel+'.';
      if(d.notes&&d.notes.length)txt+=' '+esc(d.notes.join(' · '))+'.';
      if(d.sources&&d.sources.length)txt+=' Fuentes: '+esc(d.sources.join(', '))+'.';
      if(!d.supported)txt+=' No se emparejó histórico suficiente; se mantiene un partido medio.';
      info.innerHTML=txt;
    }
  }catch(e){
    liveContext=null;
    if(info)info.textContent='Histórico: '+e.message+'. Se usa un partido medio.';
  }
  calculateLive();
  return liveContext;
}
function setLivePreset(type){
  liveContext=null;
  const info=document.getElementById('liveContextInfo');
  if(info)info.textContent='Ritmo manual ('+type+'). Sin histórico de equipos, la fiabilidad es baja y el rango sale ancho.';
  const values={cerrado:[2.25,8.5,4.6],normal:[2.6,10,4.2],abierto:[3.05,11,3.9]}[type]||[2.6,10,4.2];
  document.getElementById('liveCalcExpGoals').value=values[0];
  document.getElementById('liveCalcExpCorners').value=values[1];
  document.getElementById('liveCalcExpCards').value=values[2];
  calculateLive();
}
function resetLiveCalc(){
  const set=(id,v)=>{const el=document.getElementById(id);if(el)el.value=v;};
  set('liveCalcMinute','');set('liveCalcHomeGoals',0);set('liveCalcAwayGoals',0);
  set('liveCalcHomeCorners',0);set('liveCalcAwayCorners',0);set('liveCalcHomeCards',0);set('liveCalcAwayCards',0);
  set('liveCalcHomeReds',0);set('liveCalcAwayReds',0);set('liveCalcShotsOn','');set('liveCalcFouls','');
  ['liveCalcHomeAttacks','liveCalcAwayAttacks','liveCalcHomeDangerous','liveCalcAwayDangerous','liveCalcHomeShots','liveCalcAwayShots','liveCalcHomeShotsOn','liveCalcAwayShotsOn','liveCalcHomePossession','liveCalcAwayPossession'].forEach(id=>set(id,''));
  set('liveCalcHomeTeam','');set('liveCalcAwayTeam','');set('liveCalcLeague','');
  set('liveCalcExpGoals','2.60');set('liveCalcExpCorners','10');set('liveCalcExpCards','4.2');
  liveContext=null;liveMatchSignals=null;
  const info=document.getElementById('liveContextInfo');
  if(info)info.textContent='Sin equipos, la calculadora usa un partido medio: 2,60 goles, 10 córners y 4,2 tarjetas esperadas. Con histórico de equipos ajusta ese ritmo y estrecha el rango.';
  const label=document.getElementById('liveCalcMatch');
  if(label)label.textContent='Pon el minuto y los datos del partido.';
  calculateLive();
}

function applyScoremerData(d){
  const label=document.getElementById('liveCalcMatch');
  const set=(id,v)=>{const el=document.getElementById(id);if(el)el.value=(v===null||v===undefined?'':v);};
    set('liveCalcMinute',d.minute||'');
    set('liveCalcHomeGoals',d.homeGoals??0);set('liveCalcAwayGoals',d.awayGoals??0);
    set('liveCalcHomeCorners',d.homeCorners??0);set('liveCalcAwayCorners',d.awayCorners??0);
    set('liveCalcHomeCards',d.homeCards??0);set('liveCalcAwayCards',d.awayCards??0);
    set('liveCalcHomeReds',d.homeReds??0);set('liveCalcAwayReds',d.awayReds??0);
    set('liveCalcShotsOn',d.shotsOnTarget??'');set('liveCalcFouls','');
    set('liveCalcHomeAttacks',d.attacksHome??'');set('liveCalcAwayAttacks',d.attacksAway??'');
    set('liveCalcHomeDangerous',d.dangerousAttacksHome??'');set('liveCalcAwayDangerous',d.dangerousAttacksAway??'');
    const homeShots=(d.homeShotsOnTarget!==null&&d.homeShotsOnTarget!==undefined)||(d.homeShotsOffTarget!==null&&d.homeShotsOffTarget!==undefined)?(d.homeShotsOnTarget||0)+(d.homeShotsOffTarget||0):'';
    const awayShots=(d.awayShotsOnTarget!==null&&d.awayShotsOnTarget!==undefined)||(d.awayShotsOffTarget!==null&&d.awayShotsOffTarget!==undefined)?(d.awayShotsOnTarget||0)+(d.awayShotsOffTarget||0):'';
    set('liveCalcHomeShots',homeShots);set('liveCalcAwayShots',awayShots);
    set('liveCalcHomeShotsOn',d.homeShotsOnTarget??'');set('liveCalcAwayShotsOn',d.awayShotsOnTarget??'');
    set('liveCalcHomePossession',d.possessionHome??'');set('liveCalcAwayPossession',d.possessionAway??'');
    set('liveCalcHomeTeam',d.home||'');set('liveCalcAwayTeam',d.away||'');
    liveMatchSignals={xgHome:d.xgHome,xgAway:d.xgAway,dangerousAttacksHome:d.dangerousAttacksHome,dangerousAttacksAway:d.dangerousAttacksAway,attacksHome:d.attacksHome,attacksAway:d.attacksAway,shotsHome:homeShots==='' ? undefined:homeShots,shotsAway:awayShots==='' ? undefined:awayShots,shotsOnTargetHome:d.homeShotsOnTarget,shotsOnTargetAway:d.awayShotsOnTarget,possessionHome:d.possessionHome,possessionAway:d.possessionAway};
    if(label){
      let extra='';
      if(d.dangerousAttacksHome!==null&&d.dangerousAttacksHome!==undefined)extra+=' · ataques peligrosos '+d.dangerousAttacksHome+'-'+d.dangerousAttacksAway;
      if(d.xgHome!==null&&d.xgHome!==undefined)extra+=' · xG '+d.xgHome+'-'+d.xgAway;
      label.textContent=(d.home||'Local')+' - '+(d.away||'Visitante')+' · Scoremer '+(d.status||'')+extra;
    }
  calculateLive();
  document.getElementById('liveCalcPanel')?.scrollIntoView({behavior:'smooth',block:'start'});
  loadLiveContext(d.home||'',d.away||'','');
}
async function importScoremer(){
  const input=document.getElementById('scoremerUrl');
  const label=document.getElementById('liveCalcMatch');
  const raw=(input?.value||'').trim();
  const urlMatch=raw.match(/https?:\/\/[^\s]+/i);
  const value=urlMatch?urlMatch[0]:raw;
  if(!value){if(label)label.textContent='Pega primero el enlace completo del partido de Scoremer.';return;}
  if(label)label.textContent='Leyendo Scoremer…';
  try{
    const res=await api('/api/scoremer-live?force=1&url='+encodeURIComponent(value));
    applyScoremerData(res.data||{});
  }catch(e){
    if(label)label.textContent='Scoremer: '+e.message;
    const box=document.getElementById('scoremerTextBox');
    if(box){box.open=true;box.scrollIntoView({behavior:'smooth',block:'center'});}
  }
}
async function importScoremerText(){
  const label=document.getElementById('liveCalcMatch');
  const text=document.getElementById('scoremerText')?.value||'';
  const url=document.getElementById('scoremerUrl')?.value||'';
  if(text.trim().length<80){
    if(label)label.textContent='Pega el texto completo de Scoremer: en el partido pulsa Ctrl+A, Ctrl+C y aquí Ctrl+V.';
    return;
  }
  if(label)label.textContent='Leyendo texto de Scoremer…';
  try{
    const res=await api('/api/scoremer-parse',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,url})});
    applyScoremerData(res.data||{});
  }catch(e){
    if(label)label.textContent='Scoremer: '+e.message;
  }
}
function searchScoremer(index){
  const x=(lastRenderedFixtures||[])[index];
  if(!x)return;
  const t=x.teams||{};
  const q='site:scoremer.com/match_live "'+(t.home?.name||'')+'" "'+(t.away?.name||'')+'"';
  window.open('https://www.google.com/search?q='+encodeURIComponent(q),'_blank','noopener');
}
async function useLiveFixture(index){
  const x=(lastRenderedFixtures||[])[index];
  if(!x)return;
  const f=x.fixture||{},t=x.teams||{},g=x.goals||{},l=x.league||{};
  const set=(id,v)=>{const el=document.getElementById(id);if(el)el.value=(v===null||v===undefined?'':v);};
  set('liveCalcMinute',f.status?.elapsed??'');
  set('liveCalcHomeGoals',g.home??0);set('liveCalcAwayGoals',g.away??0);
  set('liveCalcHomeCorners',0);set('liveCalcAwayCorners',0);
  set('liveCalcHomeCards',0);set('liveCalcAwayCards',0);
  set('liveCalcHomeReds',0);set('liveCalcAwayReds',0);
  set('liveCalcShotsOn','');set('liveCalcFouls','');
  ['liveCalcHomeAttacks','liveCalcAwayAttacks','liveCalcHomeDangerous','liveCalcAwayDangerous','liveCalcHomeShots','liveCalcAwayShots','liveCalcHomeShotsOn','liveCalcAwayShotsOn','liveCalcHomePossession','liveCalcAwayPossession'].forEach(id=>set(id,''));
  const label=document.getElementById('liveCalcMatch');
  set('liveCalcHomeTeam',t.home?.name||'');set('liveCalcAwayTeam',t.away?.name||'');set('liveCalcLeague',l.name||'');
  liveMatchSignals=null;
  if(label)label.textContent=(t.home?.name||'Local')+' - '+(t.away?.name||'Visitante')+(l.name?' · '+l.name:'')+'. Si no vienen córners/tarjetas, ponlos tú.';
  calculateLive();
  document.getElementById('liveCalcPanel')?.scrollIntoView({behavior:'smooth',block:'start'});
  loadLiveContext(t.home?.name||'',t.away?.name||'',l.name||'');
  if(f.id&&f.source!=='footballData'){
    try{
      const res=await api('/api/fixture-statistics?fixture='+f.id);
      const stats=res.data.response||[];
      if(stats.length>=2){
        const mapOf=row=>{const m={};(row.statistics||[]).forEach(z=>m[z.type]=parseFloat(z.value)||0);return m;};
        const a=mapOf(stats[0]),b=mapOf(stats[1]);
        set('liveCalcHomeCorners',a['Corner Kicks']||0);set('liveCalcAwayCorners',b['Corner Kicks']||0);
        set('liveCalcHomeCards',(a['Yellow Cards']||0)+(a['Red Cards']||0));
        set('liveCalcAwayCards',(b['Yellow Cards']||0)+(b['Red Cards']||0));
        set('liveCalcHomeReds',a['Red Cards']||0);set('liveCalcAwayReds',b['Red Cards']||0);
        set('liveCalcShotsOn',(a['Shots on Goal']||0)+(b['Shots on Goal']||0));
        set('liveCalcFouls',(a['Fouls']||0)+(b['Fouls']||0));
        set('liveCalcHomeShots',a['Total Shots']??'');set('liveCalcAwayShots',b['Total Shots']??'');
        set('liveCalcHomeShotsOn',a['Shots on Goal']??'');set('liveCalcAwayShotsOn',b['Shots on Goal']??'');
        set('liveCalcHomePossession',a['Ball Possession']??'');set('liveCalcAwayPossession',b['Ball Possession']??'');
        if(label)label.textContent=(t.home?.name||'Local')+' - '+(t.away?.name||'Visitante')+' · datos cargados de la fuente.';
        calculateLive();
      }
    }catch(e){}
  }
}

const SCAN_GROUPS={"principales": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_epl", "soccer_italy_serie_a", "soccer_germany_bundesliga", "soccer_france_ligue_one", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_efl_champ"], "europa": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_spain_copa_del_rey", "soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2", "soccer_fa_cup", "soccer_england_efl_cup", "soccer_england_efl_trophy", "soccer_italy_serie_a", "soccer_italy_serie_b", "soccer_italy_coppa_italia", "soccer_germany_bundesliga", "soccer_germany_bundesliga2", "soccer_germany_dfb_pokal", "soccer_germany_liga3", "soccer_germany_bundesliga_women", "soccer_france_ligue_one", "soccer_france_ligue_two", "soccer_france_coupe_de_france", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_belgium_first_div", "soccer_spl", "soccer_austria_bundesliga", "soccer_switzerland_superleague", "soccer_turkey_super_league", "soccer_greece_super_league", "soccer_poland_ekstraklasa", "soccer_denmark_superliga", "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_sweden_superettan", "soccer_finland_veikkausliiga", "soccer_league_of_ireland", "soccer_russia_premier_league", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_uefa_nations_league", "soccer_uefa_champs_league_qualification", "soccer_uefa_champs_league_women", "soccer_uefa_european_championship", "soccer_uefa_euro_qualification", "soccer_fifa_world_cup_qualifiers_europe", "extra:chequia", "extra:croacia", "extra:serbia", "extra:rumania", "extra:hungria", "extra:eslovaquia", "extra:eslovenia", "extra:bulgaria", "extra:ucrania", "extra:israel", "extra:chipre", "extra:islandia", "extra:estonia"], "todo": ["soccer_spain_la_liga", "soccer_spain_segunda_division", "soccer_spain_copa_del_rey", "soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2", "soccer_fa_cup", "soccer_england_efl_cup", "soccer_england_efl_trophy", "soccer_italy_serie_a", "soccer_italy_serie_b", "soccer_italy_coppa_italia", "soccer_germany_bundesliga", "soccer_germany_bundesliga2", "soccer_germany_dfb_pokal", "soccer_germany_liga3", "soccer_germany_bundesliga_women", "soccer_france_ligue_one", "soccer_france_ligue_two", "soccer_france_coupe_de_france", "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga", "soccer_belgium_first_div", "soccer_spl", "soccer_austria_bundesliga", "soccer_switzerland_superleague", "soccer_turkey_super_league", "soccer_greece_super_league", "soccer_poland_ekstraklasa", "soccer_denmark_superliga", "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_sweden_superettan", "soccer_finland_veikkausliiga", "soccer_league_of_ireland", "soccer_russia_premier_league", "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_uefa_nations_league", "soccer_uefa_champs_league_qualification", "soccer_uefa_champs_league_women", "soccer_uefa_european_championship", "soccer_uefa_euro_qualification", "soccer_fifa_world_cup_qualifiers_europe", "extra:chequia", "extra:croacia", "extra:serbia", "extra:rumania", "extra:hungria", "extra:eslovaquia", "extra:eslovenia", "extra:bulgaria", "extra:ucrania", "extra:israel", "extra:chipre", "extra:islandia", "extra:estonia", "soccer_usa_mls", "soccer_mexico_ligamx", "soccer_brazil_campeonato", "soccer_brazil_serie_b", "soccer_argentina_primera_division", "soccer_chile_campeonato", "soccer_conmebol_copa_libertadores", "soccer_conmebol_copa_sudamericana", "soccer_japan_j_league", "soccer_korea_kleague1", "soccer_australia_aleague", "soccer_saudi_arabia_pro_league", "soccer_china_superleague", "soccer_africa_cup_of_nations", "soccer_fifa_world_cup", "soccer_fifa_world_cup_qualifiers_south_america", "soccer_fifa_world_cup_womens", "soccer_fifa_club_world_cup", "soccer_concacaf_gold_cup", "soccer_concacaf_leagues_cup", "soccer_conmebol_copa_america"]};
let lastAnalysed=null,lastMeta='';
let dynamicLeagueLabels={};
function leagueLabel(key){if(dynamicLeagueLabels[key])return dynamicLeagueLabels[key];const o=document.querySelector('#league option[value="'+key+'"]');return o?o.textContent:key;}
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
      const staleFor=o=>!!(o&&o.updated&&((newest&&newest-o.updated>3*3600*1000)||Date.now()-o.updated>90*60*1000));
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
  return {home:pH,draw:pD,away:pA,lh,la,total,cornersLambda,cardsLambda,over25:poissonOver(total,2.5),btts:(1-Math.exp(-lh))*(1-Math.exp(-la)),corners95:poissonOver(cornersLambda,9.5),cards45:poissonOver(cardsLambda,4.5)};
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
  const curCorners=parseInt(box.querySelector('.scenCorners')?.value)||0;
  const curCards=parseInt(box.querySelector('.scenCards')?.value)||0;
  const live=liveProbabilities({minute,homeGoals:curH,awayGoals:curA,homeCorners:Math.ceil(curCorners/2),awayCorners:Math.floor(curCorners/2),homeCards:Math.ceil(curCards/2),awayCards:Math.floor(curCards/2),expectedGoals:lh+la,expectedCorners:parseFloat(btn.dataset.corners)||10,expectedCards:parseFloat(btn.dataset.cards)||4.2,homeGoalShare:(lh+la)>0?lh/(lh+la):0.54});
  box.querySelector('.scenOut').innerHTML='<div><b>Escenario min '+minute+' · '+curH+'-'+curA+':</b> final 1 '+pctFmt(home)+' · X '+pctFmt(draw)+' · 2 '+pctFmt(away)+'</div>'
    +'<div><b>Próximo gol:</b> local '+pctFmt(nextHome)+' · sin más goles '+pctFmt(noGoal)+' · visitante '+pctFmt(nextAway)+'</div>'
    +'<div><b>Gol en 15 min:</b> '+pctFmt(in15)+' · <b>en 30 min:</b> '+pctFmt(in30)+' · <b>al menos 1 más:</b> '+pctFmt(1-noGoal)+' · <b>al menos 2 más:</b> '+pctFmt(poissonOver(rt,1.5))+'</div>'
    +'<div><b>Ambos marcan final:</b> '+pctFmt(btts)+'</div>'
    +'<div><b>Otro gol / Over '+(curH+curA+0.5)+':</b> '+pctFmt(live.pGoal,1)+' · cuota justa '+liveFairOdds(live.pGoal)+' · <b>otro córner / Over '+(curCorners+0.5)+':</b> '+pctFmt(live.pCorner,1)+' · '+liveFairOdds(live.pCorner)+' · <b>otra tarjeta / Over '+(curCards+0.5)+':</b> '+pctFmt(live.pCard,1)+' · '+liveFairOdds(live.pCard)+'</div>';
}
function probabilityHtml(ev,lines,ref,leagueKey,delayed){
  const fairOf=name=>{const x=(lines||[]).find(y=>y.name===name);return x?x.fair:null;};
  const pH=fairOf(ev.home_team),pD=fairOf('Draw'),pA=fairOf(ev.away_team);
  if(pH===null||pD===null||pA===null)return '<div class="prob muted">Sin referencia suficiente para calcular mercados.</div>';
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
    return '<span class="val">'+fmtPoint(line)+' <b>'+pctFmt(win)+'</b>'+(push>0.005?' nulo '+pctFmt(push):'')+'</span>';
  }).join('');
  const cornersLambda=Math.max(8.2,Math.min(12.8,10.0+0.45*(total-prior)+0.35*Math.abs(diff)));
  const cardsLambda=Math.max(3.4,Math.min(5.8,4.25+0.30*Math.abs(diff)-0.10*(total-prior)));
  const overTxt=(lambda,arr)=>arr.map(line=>'<span class="val">Over '+line+' <b>'+pctFmt(poissonOver(lambda,line))+'</b></span>').join('');
  const weights=[0.13,0.15,0.16,0.17,0.18,0.21],labels=['0-15','16-30','31-45','46-60','61-75','76-90'];
  const nextGoal='<div class="nextgoal">'+weights.map((w,i)=>'<div class="ng"><span>'+labels[i]+'</span><b>'+pctFmt(1-Math.exp(-total*w))+'</b></div>').join('')+'</div>';
  const scenario='<div class="scenario"><b>Simulador en directo</b><label>Minuto<input class="scenMinute" type="text" inputmode="numeric" value="0"></label><label>Goles local<input class="scenHome" type="number" value="0"></label><label>Goles visitante<input class="scenAway" type="number" value="0"></label><label>Córners total<input class="scenCorners" type="number" value="0"></label><label>Tarjetas total<input class="scenCards" type="number" value="0"></label><button onclick="simulateScenario(this)" data-lh="'+lh+'" data-la="'+la+'" data-corners="'+cornersLambda+'" data-cards="'+cardsLambda+'">Simular</button><div class="scenOut"></div></div>';
  const realButton=(!delayed&&leagueKey&&!leagueKey.startsWith('extra:')&&ev.id)
    ? '<div style="margin-top:12px"><button class="ghost" onclick="loadRealMarkets(this)" data-league="'+esc(leagueKey)+'" data-event="'+esc(ev.id)+'">Actualizar mercados</button><div class="realMarkets"></div></div>'
    : '<p class="detail-note">Cuotas de otros mercados no disponibles en esta fuente.</p>';
  const row=(label,vals)=>'<div class="market-row"><b>'+label+'</b><div class="vals">'+vals+'</div></div>';
  const val=(label,p)=>'<span class="val">'+label+' <b>'+pctFmt(p)+'</b></span>';
  return '<div class="prob"><h3>Mercados</h3><div class="market-table">'
    +row('1X2 referencia',val('1',pH)+val('X',pD)+val('2',pA))
    +row('Doble oportunidad',val('1X',pH+pD)+val('12',pH+pA)+val('X2',pD+pA))
    +row('Goles','<span class="val">Esperados <b>'+lh.toFixed(2)+' - '+la.toFixed(2)+'</b></span>'+overTxt(total,[0.5,1.5,2.5,3.5])+val('Under 2.5',1-poissonOver(total,2.5)))
    +row('Ambos marcan',val('Sí',btts)+val('No',1-btts))
    +row('Hándicap local',handicap)
    +row('Córners','<span class="val">Media <b>'+cornersLambda.toFixed(1)+'</b></span>'+overTxt(cornersLambda,[8.5,9.5,10.5,11.5]))
    +row('Tarjetas','<span class="val">Media <b>'+cardsLambda.toFixed(1)+'</b></span>'+overTxt(cardsLambda,[2.5,3.5,4.5,5.5]))
    +row('Marcadores',scores.slice(0,3).map(x=>val(x.h+'-'+x.a,x.p)).join(''))
    +'</div><h3 style="margin-top:14px">NextGoal · probabilidad de gol</h3>'+nextGoal
    +scenario
    +'<p class="detail-note">Probabilidad 1X2 sin margen de la casa de referencia. Al actualizar mercados, la V28 mezcla mercado con modelo propio por mercado: Dixon-Coles para goles, binomial negativa para córners/tarjetas, xG, alineaciones, bajas y árbitro.</p>'
    +realButton+'</div>';
}
const SPAIN_BOOKS=new Set(['sport888','betsson','williamhill','winamax_es','betclic_es','marca','bet365_es']);
function bookGroup(k){k=String(k||'');return k.startsWith('unibet')?'unibet':k.startsWith('winamax')?'winamax':k.startsWith('sport888')?'sport888':k.startsWith('betclic')?'betclic':k;}
function modelProbForMarket(item,marketKey,point,side){
  const m=item&&item.model;if(!m)return null;
  if(marketKey==='totals'){const p=poissonOver(m.total,point);return side==='A'?p:1-p;}
  if(marketKey==='btts')return side==='A'?m.btts:1-m.btts;
  if(marketKey==='alternate_totals_corners'){const p=poissonOver(m.cornersLambda,point);return side==='A'?p:1-p;}
  if(marketKey==='alternate_totals_cards'){if(point>10)return null;const p=poissonOver(m.cardsLambda,point);return side==='A'?p:1-p;}
  if(marketKey==='spreads'){
    const ph=poissonPmf(m.lh,10),pa=poissonPmf(m.la,10);let win=0,push=0,loss=0;
    for(let h=0;h<=10;h++)for(let a=0;a<=10;a++){
      const prob=ph[h]*pa[a],diff=(side==='A'?h-a:a-h)+point;
      if(diff>0)win+=prob;else if(diff===0)push+=prob;else loss+=prob;
    }
    return win+loss>0?win/(win+loss):null;
  }
  return null;
}


function clampNum(x,min,max){return Math.max(min,Math.min(max,x));}
function validNum(x){return x!==null&&x!==undefined&&isFinite(Number(x))?Number(x):null;}
function avgValid(values){const v=(values||[]).map(validNum).filter(x=>x!==null);return v.length?v.reduce((a,b)=>a+b,0)/v.length:null;}
function geoBlend(parts){
  const valid=(parts||[]).filter(x=>validNum(x.value)!==null&&x.value>0&&x.weight>0);
  if(!valid.length)return null;
  const total=valid.reduce((a,x)=>a+x.weight,0);
  return Math.exp(valid.reduce((a,x)=>a+Math.log(x.value)*x.weight,0)/total);
}
function arithBlend(parts){
  const valid=(parts||[]).filter(x=>validNum(x.value)!==null&&x.weight>0);
  if(!valid.length)return null;
  const total=valid.reduce((a,x)=>a+x.weight,0);
  return valid.reduce((a,x)=>a+Number(x.value)*x.weight,0)/total;
}
function logit(p){p=clampNum(p,0.001,0.999);return Math.log(p/(1-p));}
function invLogit(x){return 1/(1+Math.exp(-x));}
function nbOver(lambda,line,r){
  if(!(lambda>0)||!(r>0))return poissonOver(lambda,line);
  const p=r/(r+lambda);let pmf=Math.pow(p,r),under=pmf;
  for(let k=1;k<=Math.floor(line);k++){pmf*=((k-1+r)/k)*(lambda/(r+lambda));under+=pmf;}
  return clampNum(1-under,0,1);
}
function normalCdf(z){
  const t=1/(1+0.2316419*Math.abs(z));
  const d=0.3989423*Math.exp(-z*z/2);
  const prob=d*t*(0.3193815+t*(-0.3565638+t*(1.781478+t*(-1.821256+t*1.330274))));
  return z>0?1-prob:prob;
}
function scoreMatrix(lh,la){
  const ph=poissonPmf(lh,10),pa=poissonPmf(la,10),rho=-0.08,matrix=[];
  let total=0;
  for(let h=0;h<=10;h++){matrix[h]=[];for(let a=0;a<=10;a++){
    let tau=1;
    if(h===0&&a===0)tau=1-lh*la*rho;
    else if(h===0&&a===1)tau=1+lh*rho;
    else if(h===1&&a===0)tau=1+la*rho;
    else if(h===1&&a===1)tau=1-rho;
    const prob=Math.max(0,ph[h]*pa[a]*tau);matrix[h][a]=prob;total+=prob;
  }}
  if(total>0)for(let h=0;h<=10;h++)for(let a=0;a<=10;a++)matrix[h][a]/=total;
  return matrix;
}
function buildStrongModel(item){
  if(!item)return null;
  if(!item.model)item.model=modelMetrics(item.ev,item.lines,item.leagueKey);
  const m=item.model;if(!m)return null;
  const stats=item.autoStats&&item.autoStats.supported?item.autoStats:null;
  const home=(stats&&stats.home)||{},away=(stats&&stats.away)||{},combined=(stats&&stats.combined)||{};
  const ctx=item.modelContext||{};
  const formHome=(validNum(home.gf_weighted??home.gf)!==null&&validNum(away.ga_weighted??away.ga)!==null)?(Number(home.gf_weighted??home.gf)+Number(away.ga_weighted??away.ga))/2:null;
  const formAway=(validNum(away.gf_weighted??away.gf)!==null&&validNum(home.ga_weighted??home.ga)!==null)?(Number(away.gf_weighted??away.gf)+Number(home.ga_weighted??home.ga))/2:null;
  const xgHome=(validNum(home.xg_for)!==null&&validNum(away.xg_against)!==null)?(Number(home.xg_for)+Number(away.xg_against))/2:null;
  const xgAway=(validNum(away.xg_for)!==null&&validNum(home.xg_against)!==null)?(Number(away.xg_for)+Number(home.xg_against))/2:null;
  const xgSource=home.xg_source||away.xg_source||null;
  const xgWeight=xgSource==='Understat'?0.30:(xgSource?0.20:0);
  let lh=geoBlend([{value:m.lh,weight:0.42},{value:formHome,weight:0.30},{value:xgHome,weight:xgWeight}])||m.lh;
  let la=geoBlend([{value:m.la,weight:0.42},{value:formAway,weight:0.30},{value:xgAway,weight:xgWeight}])||m.la;
  const lineups=ctx.lineups||{};
  const lineupFactor=lineups.confirmed?1:(lineups.predicted?0.45:0);
  if(lineupFactor){
    const hs=validNum(lineups.home&&lineups.home.attackScore),as=validNum(lineups.away&&lineups.away.attackScore);
    if(hs!==null)lh*=1+(hs-0.5)*0.06*lineupFactor;
    if(as!==null)la*=1+(as-0.5)*0.06*lineupFactor;
  }
  const injuries=ctx.injuries||{home:0,away:0};
  const injHome=clampNum((Number(injuries.home)||0)+0.5*(Number(injuries.homeDoubtful)||0),0,8);
  const injAway=clampNum((Number(injuries.away)||0)+0.5*(Number(injuries.awayDoubtful)||0),0,8);
  lh*=1-Math.min(0.06,injHome*0.015)+Math.min(0.04,injAway*0.010);
  la*=1-Math.min(0.06,injAway*0.015)+Math.min(0.04,injHome*0.010);
  lh=clampNum(lh,0.15,3.8);la=clampNum(la,0.15,3.8);
  const matrix=scoreMatrix(lh,la);
  let matrixBtts=0;for(let h=1;h<=10;h++)for(let a=1;a<=10;a++)matrixBtts+=matrix[h][a];
  const bttsShift=validNum(combined.btts)!==null?clampNum((Number(combined.btts)-matrixBtts)*0.35,-0.04,0.04):0;
  const teamCorners=(validNum(home.corners_for)!==null&&validNum(away.corners_against)!==null&&validNum(away.corners_for)!==null&&validNum(home.corners_against)!==null)
    ?(Number(home.corners_for)+Number(away.corners_against)+Number(away.corners_for)+Number(home.corners_against))/2:null;
  let cornersLambda=arithBlend([{value:m.cornersLambda,weight:0.35},{value:teamCorners,weight:0.65}])||m.cornersLambda;
  if(lineupFactor){
    const attack=avgValid([lineups.home&&lineups.home.attackScore,lineups.away&&lineups.away.attackScore]);
    if(attack!==null)cornersLambda*=1+(attack-0.5)*0.05*lineupFactor;
  }
  cornersLambda=clampNum(cornersLambda,6.5,15.5);
  const teamCards=(validNum(home.cards_for)!==null&&validNum(away.cards_for)!==null)?Number(home.cards_for)+Number(away.cards_for):validNum(combined.cards);
  const fouls=(validNum(home.fouls_for)!==null&&validNum(away.fouls_for)!==null)?Number(home.fouls_for)+Number(away.fouls_for):null;
  const refereeProfile=ctx.refereeProfile||null;
  const cardsLambda=clampNum(arithBlend([
    {value:m.cardsLambda,weight:0.25},{value:teamCards,weight:0.35},
    {value:fouls!==null?fouls*0.185:null,weight:0.15},
    {value:refereeProfile?refereeProfile.cards:null,weight:0.25}
  ])||m.cardsLambda,2.2,8.5);
  const redLambda=clampNum(validNum(refereeProfile&&refereeProfile.reds)??0.14,0.03,0.45);
  const yellowLambda=Math.max(1.8,cardsLambda-redLambda);
  let quality=0.35;
  if(stats&&(home.n||away.n))quality+=0.20;
  if(xgSource==='Understat')quality+=0.18;else if(xgSource)quality+=0.10;
  const shSource=(home.statshub&&home.statshub.source)||(away.statshub&&away.statshub.source)||'';if(home.statshub||away.statshub)quality+=shSource.includes('MCP')?0.10:0.06;
  if(refereeProfile&&refereeProfile.n>=5)quality+=0.12;
  if(lineups.confirmed)quality+=0.10;else if(lineups.predicted)quality+=0.05;
  if(injHome||injAway)quality+=0.05;
  quality=clampNum(quality,0.25,1);
  const notes=[];
  if(xgHome!==null&&xgAway!==null)notes.push('xG '+(xgSource||'')+' '+xgHome.toFixed(2)+' - '+xgAway.toFixed(2));
  if(formHome!==null&&formAway!==null)notes.push('forma '+formHome.toFixed(2)+' - '+formAway.toFixed(2));
  if(ctx.referee)notes.push('árbitro '+ctx.referee+(refereeProfile?' · '+Number(refereeProfile.cards||0).toFixed(1)+' tarjetas/partido':' · sin histórico'));
  if(lineups.confirmed)notes.push('alineaciones confirmadas '+(lineups.source||'')+' '+(lineups.home.formation||'')+' vs '+(lineups.away.formation||''));
  else if(lineups.predicted)notes.push('alineación prevista '+(lineups.source||'')+' '+((lineups.home&&lineups.home.formation)||'')+' vs '+((lineups.away&&lineups.away.formation)||''));
  else notes.push('alineaciones aún no confirmadas');
  if(injHome||injAway){
    const homeNames=(injuries.homeNames||[]).slice(0,3).join(', ');
    const awayNames=(injuries.awayNames||[]).slice(0,3).join(', ');
    notes.push('bajas '+injHome+' - '+injAway+(homeNames||awayNames?': '+homeNames+(homeNames&&awayNames?' / ':'')+awayNames:''));
  }
  const sh=combined.statshub||{};
  const shParts=[];
  if(sh.corners&&sh.corners.total!==undefined)shParts.push('córners '+Number(sh.corners.total).toFixed(1));
  if(sh.cards&&sh.cards.total!==undefined)shParts.push('tarjetas '+Number(sh.cards.total).toFixed(1));
  if(sh.shots&&sh.shots.total!==undefined)shParts.push('tiros '+Number(sh.shots.total).toFixed(1));
  if(sh.shots_on_target&&sh.shots_on_target.total!==undefined)shParts.push('a puerta '+Number(sh.shots_on_target.total).toFixed(1));
  if(sh.fouls&&sh.fouls.total!==undefined)shParts.push('faltas '+Number(sh.fouls.total).toFixed(1));
  if(shParts.length)notes.push(((home.statshub&&home.statshub.source)||(away.statshub&&away.statshub.source)||'StatsHub')+' '+shParts.join(' · '));
  if(ctx.sources&&ctx.sources.length)notes.push('fuentes '+ctx.sources.join(', '));
  return {lh,la,total:lh+la,matrix,bttsShift,cornersLambda,cardsLambda,yellowLambda,redLambda,
    quality,xgHome,xgAway,xgSource,formHome,formAway,referee:ctx.referee||null,refereeProfile,
    lineups,injuries:{home:injHome,away:injAway},notes,marketLh:m.lh,marketLa:m.la};
}
function strongModelProb(model,marketKey,point,side){
  if(!model)return null;
  if(marketKey==='alternate_totals_corners'){const p=nbOver(model.cornersLambda,point,28);return side==='A'?p:1-p;}
  if(marketKey==='alternate_totals_cards'){
    if(point>10){
      const mean=10*model.yellowLambda+25*model.redLambda;
      const sd=Math.sqrt(100*model.yellowLambda+625*model.redLambda+20);
      const p=1-normalCdf((point+0.5-mean)/sd);return side==='A'?p:1-p;
    }
    const p=nbOver(model.cardsLambda,point,10);return side==='A'?p:1-p;
  }
  const matrix=model.matrix||scoreMatrix(model.lh,model.la);
  let win=0,halfWin=0,push=0,halfLoss=0,loss=0;
  for(let h=0;h<=10;h++)for(let a=0;a<=10;a++){
    const p=matrix[h][a];let diff=null;
    if(marketKey==='totals')diff=side==='A'?(h+a-point):(point-(h+a));
    else if(marketKey==='btts'){if(h>0&&a>0)win+=p;else loss+=p;continue;}
    else if(marketKey==='spreads')diff=(side==='A'?h-a:a-h)+point;
    else continue;
    if(diff>0.25)win+=p;else if(diff===0.25)halfWin+=p;else if(diff===0)push+=p;else if(diff===-0.25)halfLoss+=p;else loss+=p;
  }
  if(marketKey==='btts'){const prob=clampNum(win+(model.bttsShift||0),0.01,0.99);return side==='A'?prob:1-prob;}
  return win+0.25*(halfWin+halfLoss)+0.5*push;
}
function calibrateProb(fair,own,market,quality){
  if(validNum(fair)===null)return own;
  if(validNum(own)===null)return fair;
  const baseWeight=market==='Tarjetas'?0.40:market==='Córners'?0.38:market==='Goles'?0.34:market==='Hándicap'?0.32:0.30;
  const weight=baseWeight*clampNum(0.55+0.45*(quality||0.5),0.55,1);
  let calibrated=invLogit((1-weight)*logit(fair)+weight*logit(own));
  calibrated=0.5+(calibrated-0.5)*0.97;
  const maxDiff=(market==='Tarjetas'||market==='Córners')?0.11:0.09;
  return clampNum(calibrated,Math.max(0.01,fair-maxDiff),Math.min(0.99,fair+maxDiff));
}
function modelQualityLabel(q){
  q=Number(q)||0;
  return q>=0.85?'alta':q>=0.68?'media-alta':q>=0.52?'media':'baja';
}
function renderStrongModel(p){
  const model=p&&p.strongModel;
  if(!model)return '';
  const notes=(model.notes||[]).map(x=>'<span class="pick-tag">'+esc(x)+'</span>').join('');
  return '<div class="auto-stats"><h4>Modelo fuerte V35 · calidad '+esc(modelQualityLabel(model.quality))+' ('+Math.round((model.quality||0)*100)+'%)</h4>'
    +'<div class="pick-meta">Mercado <b>'+pctFmt(p.fair,1)+'</b> · modelo propio <b>'+pctFmt(p.modelProb,1)+'</b> · calibrada <b>'+pctFmt(p.calibratedProb,1)+'</b></div>'
    +'<div class="pick-meta" style="margin-top:6px">Goles esperados modelo '+Number(model.lh).toFixed(2)+' - '+Number(model.la).toFixed(2)
    +' · córners '+Number(model.cornersLambda).toFixed(1)+' · tarjetas '+Number(model.cardsLambda).toFixed(1)+'</div>'
    +(notes?'<div class="pick-tags">'+notes+'</div>':'')+'</div>';
}

function providerPickRow(p){
  const when=p.date?new Date(p.date).toLocaleString('es-ES',{weekday:'short',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
  const ex=executionInfo(p);
  return '<div class="market-value warn"><div class="market-value-head"><div><div class="pick-market">'+esc(p.market)+' · '+esc(p.league)+'</div><b>'+esc(p.match)+'</b></div><span class="badge review">'+esc(ex.verdict)+'</span></div>'
    +'<div class="pick-selection" style="font-size:18px">'+esc(p.selection)+'</div>'
    +'<div class="pick-numbers four"><div><span>Cuota feed</span><b>'+fmtOdds(p.price)+'</b></div><div><span>Mínima</span><b>'+fmtOdds(ex.minPrice)+'</b></div><div><span>Calibrada</span><b>'+pctFmt(p.calibratedProb,1)+'</b></div><div><span>Value prudente</span><b>'+fmtSignedPct(p.calibratedEdge)+'</b></div></div>'
    +'<div class="pick-meta">'+esc(when)+' · '+esc(p.book)+' · referencia '+esc(p.refBook)+' · value proveedor '+fmtSignedPct(p.providerValue)+' · cuota vista '+esc(ex.fresh.label)+'</div>'
    +executionHtml(p)
    +'<div style="margin-top:10px">'+marketPickButton(p,'ghost')+'</div></div>';
}
async function loadProviderRadar(force){
  const box=document.getElementById('providerRadar');if(!box)return;
  box.innerHTML='<div class="loading">Comparando Bet365.es contra Pinnacle+30…</div>';
  try{
    const [rv,re]=await Promise.all([
      api('/api/provider-value?kind=value'+(force?'&force=1':'')),
      api('/api/provider-value?kind=early'+(force?'&force=1':''))]);
    const value=(rv.data&&rv.data.picks)||[],early=(re.data&&re.data.picks)||[];
    const mode=(rv.data&&rv.data.sourceMode)||'';
    const head='<div class="summary-bar"><span class="pill '+'green'+'">'+(mode==='oddspapi-free'?'ODDSPAPI GRATIS · Pinnacle+30 vs Bet365.es':'FOOTBALLODDS DE PAGO')+'</span>'
      +'<span class="pill">'+((rv.data&&rv.data.leagues)||0)+' ligas revisadas</span><span class="pill">'+((rv.data&&rv.data.fixtures)||0)+' partidos vistos</span><span class="pill">'+value.length+' candidatos</span>'+(early.length?'<span class="pill">'+early.length+' tempranos</span>':'')+'</div>'
      +((rv.data&&rv.data.leagueNames&&rv.data.leagueNames.length)?'<p class="detail-note">Ligas del radar: '+esc(rv.data.leagueNames.join(' · '))+'</p>':'');
    box.innerHTML=head
      +(value.length?'<h4 style="margin:12px 0 8px">Value contra Pinnacle sin margen</h4><div class="market-value-list">'+value.slice(0,12).map(providerPickRow).join('')+'</div>'
        :'<div class="empty"><b>Sin value Bet365.es contra Pinnacle ahora</b>No se fuerza nada. El radar se cachea 8 h para cuidar las 250 peticiones gratis.</div>')
      +(early.length?'<details class="league-picker" style="margin-top:12px"><summary>Value temprano, sin Pinnacle todavía ('+early.length+')</summary><div class="market-value-list" style="margin-top:10px">'+early.slice(0,8).map(providerPickRow).join('')+'</div></details>':'')
      +'<p class="detail-note">OddsPapi no garantiza la cuota exacta de bet365.es: entra solo si mantiene la cuota mínima o más. El value bruto se recorta al 65% antes de decidir.</p>';
  }catch(e){box.innerHTML='<div class="empty"><b>Radar no disponible</b>'+esc(e.message)+'</div>';}
}
async function loadLiveBoard(force){
  const box=document.getElementById('liveBoard');if(!box)return;
  box.innerHTML='<div class="loading">Comparando feeds españoles contra el consenso live…</div>';
  try{
    const res=await api('/api/live-board'+(force?'?force=1':''));
    const d=res.data||{},signals=d.signals||[];
    const head='<div class="summary-bar"><span class="pill '+(d.disabled?'amber':'green')+'">'+(d.disabled?'DESACTIVADO EN GRATIS':'TIEMPO REAL')+'</span>'
      +'<span class="pill">'+(d.fixtures||0)+' partidos live</span><span class="pill">'+(d.leagues||0)+' ligas</span>'
      +'<span class="pill">umbral '+fmtSignedPct(d.threshold)+'</span>'+(d.frozen?'<span class="pill amber">'+d.frozen+' congeladas por salto</span>':'')+'</div>';
    box.innerHTML=head+(signals.length
      ?'<div class="market-value-list" style="margin-top:12px">'+signals.map(sig=>{
          const stake=sig.stakePct>0?fmtEuro(getBank()*sig.stakePct)+' · '+(sig.stakePct*100).toFixed(2).replace('.',',')+'% bank':'0 € · no entrar';
          return '<div class="market-value warn"><div class="market-value-head"><div><div class="pick-market">'+esc(sig.market)+' · '+esc(sig.league)+'</div><b>'+esc(sig.match)+'</b></div><span class="badge review">'+esc(sig.verdict)+'</span></div>'
            +'<div class="pick-selection" style="font-size:18px">'+esc(sig.selection)+'</div>'
            +'<div class="pick-numbers four"><div><span>Cuota feed</span><b>'+fmtOdds(sig.price)+'</b></div><div><span>Mínima</span><b>'+fmtOdds(sig.minPrice)+'</b></div><div><span>Consenso</span><b>'+pctFmt(sig.fair,1)+'</b></div><div><span>Edge</span><b>'+fmtSignedPct(sig.edge)+'</b></div></div>'
            +'<div class="pick-meta">'+esc(sig.book)+' · consenso de '+sig.feeds+' feeds · stake máx '+esc(stake)+'</div></div>';
        }).join('')+'</div>'
      :'<div class="empty" style="margin-top:12px"><b>Sin cuota descolgada ahora</b>Ningún feed español supera el consenso con el umbral exigido. En live, no ver nada es lo normal.</div>')
      +'<p class="detail-note">Señal guardada en papel y liquidada sola al acabar. Si el consenso salta más de 12 puntos, ese partido se congela 2 min (posible gol).</p>';
    loadLiveSignals();
  }catch(e){box.innerHTML='<div class="empty"><b>Tablero no disponible</b>'+esc(e.message)+'</div>';}
}
async function loadLiveSignals(){
  const box=document.getElementById('liveSignals');if(!box)return;
  try{
    const res=await api('/api/live-signals?settle=1');
    const d=res.data||{},rows=d.signals||[],summary=d.summary||[];
    if(!rows.length){box.innerHTML='';return;}
    const sum=summary.map(x=>'<span class="pill '+(x.demo?'amber':'green')+'">'+(x.demo?'Papel demo':'Papel real')+': '+x.settled+' liquidadas · '+(x.profitUnits>=0?'+':'')+x.profitUnits+' u'+(x.yieldPct!==null&&x.yieldPct!==undefined?' · yield '+fmtSignedPct(x.yieldPct):'')+'</span>').join('');
    box.innerHTML='<h4 style="margin:6px 0 8px">Señales live en papel</h4><div class="summary-bar">'+sum+'</div>'
      +rows.slice(0,10).map(r=>'<div style="display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid #22385e"><span>'+esc(r.match)+' · '+esc(r.selection)+' @ '+fmtOdds(r.odds)+(r.demo?' · demo':'')+'</span><b>'+esc(r.result)+(r.profit!==null&&r.profit!==undefined?' ('+(r.profit>=0?'+':'')+Number(r.profit).toFixed(2)+' u)':'')+'</b></div>').join('');
  }catch(e){}
}
async function loadProviderAudit(force){
  const box=document.getElementById('providerAudit');if(!box)return;
  box.innerHTML='<div class="loading">Liquidando histórico del radar…</div>';
  try{
    const res=await api('/api/provider-audit'+(force?'?force=1':''));
    const d=res.data||{};
    const names={feed:'Feed',market:'Mercado',value:'Value inicial'};
    box.innerHTML='<div class="summary-bar"><span class="pill '+(d.demo?'amber':'green')+'">'+(d.demo?'Datos demo':'Datos clave de pago')+'</span></div>'
      +(d.audits||[]).map(audit=>{
        const rows=(audit.rows||[]).filter(r=>r.n>=3);
        return '<h4 style="margin:14px 0 8px">'+(audit.kind==='value'?'Value vs Pinnacle':'Value temprano')+' · '+audit.settledSpain+' liquidadas en feeds españoles</h4>'
          +(rows.length?'<div style="overflow-x:auto"><table class="data-table"><thead><tr><th>Segmento</th><th>n</th><th>Beneficio u</th><th>Yield</th><th>CLV medio</th><th>Bate cierre</th></tr></thead><tbody>'
            +rows.map(r=>'<tr><td>'+esc(names[r.group]||r.group)+': '+esc(r.name)+'</td><td>'+r.n+'</td><td>'+(r.profit>=0?'+':'')+r.profit+'</td><td>'+fmtSignedPct(r.yieldPct)+'</td><td>'+fmtSignedPct(r.clvAvg)+'</td><td>'+(r.beatClosePct===null||r.beatClosePct===undefined?'—':pctFmt(r.beatClosePct,0))+'</td></tr>').join('')
            +'</tbody></table></div>'
            :'<div class="empty"><b>Muestra insuficiente</b>Aún no hay segmentos con 3+ liquidadas en feeds españoles.</div>');
      }).join('')
      +'<p class="detail-note">Regla: segmento con 100+ liquidadas y CLV medio ≤0 se apaga, aunque el yield salga positivo por suerte.</p>';
  }catch(e){box.innerHTML='<div class="empty"><b>Auditoría no disponible</b>'+esc(e.message)+'</div>';}
}
async function confirmPickOdds(btn){
  if(!btn)return;
  const old=btn.textContent;btn.disabled=true;btn.textContent='Confirmando…';
  try{
    const res=await api('/api/event-markets?full=1&fresh=1&league='+encodeURIComponent(btn.dataset.league)+'&event='+encodeURIComponent(btn.dataset.event));
    const analysed=analyseMarketEvent(res.data,{league:'',leagueKey:btn.dataset.league,ev:res.data,lines:[],model:null});
    const cand=analysed.find(x=>(btn.dataset.marketkey&&x.marketKey===btn.dataset.marketkey&&String(x.point)===String(btn.dataset.point)&&x.side===btn.dataset.side)||x.selection===btn.dataset.selection);
    if(!cand){alert('Ese mercado ya no aparece en el feed. No entrar sin verlo en tu casa.');return;}
    const ex=executionInfo(cand);
    alert(cand.selection+'\nAhora: '+fmtOdds(cand.price)+' en '+cand.book+' · mínima '+fmtOdds(ex.minPrice)+'\n'+ex.verdict+': '+ex.action+'\nValue calibrado '+fmtSignedPct(cand.calibratedEdge??cand.edge)+' · cuota vista '+ex.fresh.label);
  }catch(e){alert('No se pudo confirmar: '+e.message);}
  finally{btn.disabled=false;btn.textContent=old;}
}
function liveManualOddsHtml(low){
  const rows=[['Otro gol',low.pGoal,liveNum('liveOddsGoal')],['Otro córner',low.pCorner,liveNum('liveOddsCorner')],['Otra tarjeta',low.pCard,liveNum('liveOddsCard')]]
    .filter(r=>r[2]&&r[2]>1);
  if(!rows.length)return '';
  return '<div class="line-detail"><b>Con tu cuota real (probabilidad conservadora, extremo bajo del rango):</b><br>'
    +rows.map(r=>{
      const edge=r[1]*r[2]-1,minOdds=1.03/r[1];
      const stake=edge>=0.04?fmtEuro(Math.min(getBank()*0.005,getBank()*Math.max(0,edge/(r[2]-1))*0.12)):'0 €';
      const verdict=edge>=0.04?'ENTRA SI SIGUE ASÍ':edge>=0?'CERCA, no entra':'NO ENTRA';
      return esc(r[0])+': cuota '+fmtOdds(r[2])+' · mínima '+fmtOdds(minOdds)+' · edge conservador '+fmtSignedPct(edge)+' · <b>'+verdict+'</b> · stake máx '+stake;
    }).join('<br>')+'</div>';
}

let lastDailyData=null;
function getBank(){
  const v=parseFloat(localStorage.getItem('valueBankV16')||'100');
  return isFinite(v)&&v>0?Math.min(100000,Math.max(10,v)):100;
}
function setBank(value){
  const v=parseFloat(String(value||'').replace(',','.'));
  if(!isFinite(v)||v<=0)return;
  localStorage.setItem('valueBankV16',String(Math.min(100000,Math.max(10,v))));
  const calcBank=document.getElementById('bank');
  if(calcBank)calcBank.value=getBank();
  if(lastDailyData)renderDailyPicks(lastDailyData);
}
function fmtOdds(x){return isFinite(x)?Number(x).toFixed(2).replace('.',','):'—';}
function fmtEuro(x){return isFinite(x)?Number(x).toFixed(2).replace('.',',')+' €':'—';}
function ceilCent(x){return Math.ceil(x*100)/100;}
function minPriceForEdge(fair,targetEdge,exchange){
  if(!(fair>0&&fair<1))return null;
  const effective=(1+targetEdge)/fair;
  return ceilCent(exchange?1+(effective-1)/0.98:effective);
}
function freshnessInfo(updated){
  const t=Number(updated||0);
  if(!t||!isFinite(t))return {ageMin:null,label:'hora no informada',score:-3,stale:false,unknown:true};
  const ageMin=Math.max(0,Math.round((Date.now()-t)/60000));
  const time=new Date(t).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'});
  const ago=ageMin<60?('hace '+ageMin+' min'):('hace '+(ageMin/60).toFixed(ageMin<180?1:0).replace('.',',')+' h');
  if(ageMin<=15)return {ageMin,label:time+' · fresca · '+ago,score:4,stale:false,unknown:false};
  if(ageMin<=45)return {ageMin,label:time+' · reciente · '+ago,score:2,stale:false,unknown:false};
  if(ageMin<=90)return {ageMin,label:time+' · antigua · '+ago,score:-4,stale:false,unknown:false};
  return {ageMin,label:time+' · muy antigua · '+ago,score:-12,stale:true,unknown:false};
}
function correlationGroup(market){
  if(['Goles','Ambos marcan','Hándicap'].includes(market))return 'goles';
  if(market==='Córners')return 'corners';
  if(market==='Tarjetas')return 'tarjetas';
  return String(market||'otro').toLowerCase();
}
function isSpainPick(p){
  if(p&&p.bookKey)return SPAIN_BOOKS.has(p.bookKey);
  return /888|betsson|william hill|winamax|betclic|marca|bet365/i.test(String((p&&p.book)||''));
}
function isBetfairPick(p){
  return (p&&p.bookKey==='betfair_ex_eu')||/betfair/i.test(String((p&&p.book)||''));
}
function executionInfo(p){
  p=p||{};
  const marketFair=Number(p.fair),price=Number(p.price);
  const fair=validNum(p.calibratedProb)!==null?Number(p.calibratedProb):marketFair;
  const exchange=isBetfairPick(p);
  const effective=Number(p.effectivePrice)||(exchange?1+(price-1)*0.98:price);
  const marketEdge=(p.edge===null||p.edge===undefined||!isFinite(Number(p.edge)))?(marketFair*effective-1):Number(p.edge);
  const edge=validNum(p.calibratedEdge)!==null?Number(p.calibratedEdge):(fair*effective-1);
  const targetEdge=edge>=0.03?0.02:0.03;
  const minPrice=Number(p.minPrice)||minPriceForEdge(fair,targetEdge,exchange);
  const fresh=freshnessInfo(p.updated);
  const executableBook=isSpainPick(p)||exchange;
  let verdict='NO ENTRA TODAVÍA',verdictCls='no',action='Solo entraría si sube a '+fmtOdds(minPrice)+' o más';
  if(p.demo&&edge>=0.015){
    verdict='SIMULACIÓN DEMO';verdictCls='warn';action='Clave demo: 15 min de retraso y value capado. Stake 0, no entrar';
  }else if(edge>=0.03&&!executableBook){
    verdict='NO ENTRA';action='El value no está en una casa española ni en Betfair.es';
  }else if(edge>=0.03&&fresh.stale){
    verdict='REVISAR CUOTA';verdictCls='warn';action='Cuota muy antigua: actualiza antes de entrar';
  }else if(edge>=0.03&&p.status==='VALUE'&&fresh.ageMin!==null&&fresh.ageMin<=45){
    verdict='ENTRA SI SIGUE ASÍ';verdictCls='ok';action='Entra solo si '+String(p.book||'la casa')+' mantiene '+fmtOdds(minPrice)+' o más';
  }else if(edge>=0.03){
    verdict='REVISAR Y CONFIRMAR';verdictCls='warn';action='Confirma en la casa que sigue a '+fmtOdds(minPrice)+' o más';
  }
  let stakePct=0;
  if(edge>=0.03&&executableBook&&!p.demo&&fresh.ageMin!==null&&fresh.ageMin<=90&&effective>1){
    const fullKelly=Math.max(0,edge/(effective-1));
    let factor=p.status==='VALUE'?0.25:0.15;
    factor*=Math.max(0.6,Math.min(1,Number(p.confidence)||0.85));
    factor*=fresh.unknown?0.6:(fresh.ageMin>60?0.7:(fresh.ageMin>15?0.9:1));
    if(edge>0.12)factor*=0.35;
    stakePct=Math.min(p.status==='VALUE'?0.015:0.0075,fullKelly*factor);
  }
  const stakeEuros=getBank()*stakePct;
  return {fair,marketFair,price,effective,edge,marketEdge,targetEdge,minPrice,fairPrice:fair>0?1/fair:null,fresh,executableBook,verdict,verdictCls,action,stakePct,stakeEuros};
}
function pickExplanation(p,ex){
  ex=ex||executionInfo(p);
  const parts=[];
  parts.push('Mercado '+pctFmt(ex.marketFair,1)+', modelo propio '+(validNum(p.modelProb)!==null?pctFmt(Number(p.modelProb),1):'sin dato')+' y probabilidad calibrada '+pctFmt(ex.fair,1)+' (cuota justa '+fmtOdds(ex.fairPrice)+'). '+String(p.book||'la casa')+' paga '+fmtOdds(ex.price)+', así que el value calibrado es '+fmtSignedPct(ex.edge)+'.');
  if(Number(p.secondSpainEdge)>=0.03)parts.push('Otra casa española también está por encima del mercado, así que no parece una cuota suelta.');
  else if(p.reason)parts.push(String(p.reason)+'.');
  if(validNum(p.modelProb)!==null&&Number(p.modelProb)<ex.marketFair-0.08)parts.push('Ojo: el modelo propio va bastante por debajo del mercado.');
  else if(validNum(p.modelProb)!==null&&Number(p.modelProb)>=ex.marketFair+0.03)parts.push('El modelo propio ve más probabilidad que el mercado.');
  if(p.strongModel&&p.strongModel.notes&&p.strongModel.notes.length)parts.push('Datos usados: '+p.strongModel.notes.join(' · ')+'.');
  if(ex.fresh.stale)parts.push('La cuota vista es muy antigua: no entres sin actualizar.');
  else if(ex.fresh.unknown)parts.push('La fuente no informa la hora de esta cuota: confírmala en la casa.');
  return parts.join(' ');
}
function executionHtml(p){
  const ex=executionInfo(p);
  const stake=ex.stakePct>0?(fmtEuro(ex.stakeEuros)+' · '+(ex.stakePct*100).toFixed(2).replace('.',',')+'% bank'):'0 € · no entrar';
  return '<div class="execution '+ex.verdictCls+'"><div class="exec-head"><b>'+esc(ex.verdict)+'</b><span>'+esc(ex.action)+'</span></div>'
    +'<div class="exec-grid"><div><span>Cuota mínima</span><b>'+fmtOdds(ex.minPrice)+'</b></div><div><span>Stake prudente</span><b>'+esc(stake)+'</b></div><div><span>Cuota vista</span><b>'+esc(ex.fresh.label)+'</b></div></div>'
    +'<p class="explain">'+esc(pickExplanation(p,ex))+'</p></div>';
}
function dailyBankRow(){
  return '<div class="bank-row"><label>Tu bank para el stake<small>Stake prudente: máximo 1,5% en verde y 0,75% en ámbar.</small></label><input class="bank-v16" type="number" min="10" step="10" value="'+getBank()+'" onchange="setBank(this.value)" aria-label="Bank en euros"></div>';
}
function analyseMarketEvent(ev,item){
  if(!ev||!ev.bookmakers)return [];
  if(item&&!item.model)item.model=modelMetrics(item.ev,item.lines,item.leagueKey);
  if(item&&!item.strongModel)item.strongModel=buildStrongModel(item);
  const pairs=new Map(),offers=new Map();
  const priority=k=>k==='pinnacle'?0:k==='sbobet'?1:k==='betfair_ex_eu'?2:k==='matchbook'?3:4;
  const addOffer=(selKey,price,book,updated)=>{
    if(!(price>1))return;
    if(!offers.has(selKey))offers.set(selKey,[]);
    const exchange=(book.key==='betfair_ex_eu'||book.key==='matchbook');
    offers.get(selKey).push({price,effective:exchange?1+(price-1)*0.98:price,book:book.title,key:book.key,group:bookGroup(book.key),exchange,updated});
  };
  const addPair=(key,market,marketKey,point,labelA,labelB,priceA,priceB,book,updated,confidence)=>{
    if(!(priceA>1&&priceB>1))return;
    const over=1/priceA+1/priceB;
    const cand={key,market,marketKey,point,labelA,labelB,book:book.title,bookKey:book.key,over,fairA:(1/priceA)/over,fairB:(1/priceB)/over,confidence};
    const old=pairs.get(key);
    if(!old||priority(cand.bookKey)<priority(old.bookKey)||(priority(cand.bookKey)===priority(old.bookKey)&&cand.over<old.over))pairs.set(key,cand);
    addOffer(key+'|A',priceA,book,updated);
    addOffer(key+'|B',priceB,book,updated);
  };
  (ev.bookmakers||[]).forEach(book=>{
    const updated=book.last_update?Date.parse(book.last_update):null;
    (book.markets||[]).forEach(m=>{
      const out=m.outcomes||[],mUpdated=m.last_update?Date.parse(m.last_update):updated;
      if(m.key==='btts'){
        const y=out.find(o=>o.name==='Yes'),n=out.find(o=>o.name==='No');
        if(y&&n)addPair('btts','Ambos marcan','btts',null,'Sí','No',y.price,n.price,book,mUpdated,1);
      }else if(['totals','alternate_totals_corners','alternate_totals_cards'].includes(m.key)){
        const points=[...new Set(out.map(o=>o.point).filter(x=>x!==undefined&&x!==null))];
        points.forEach(point=>{
          const ov=out.find(o=>o.name==='Over'&&o.point===point),un=out.find(o=>o.name==='Under'&&o.point===point);
          if(!ov||!un)return;
          if(m.key==='totals'&&!(point>=0.5&&point<=4.5))return;
          if(m.key==='alternate_totals_corners'&&!(point>=7.5&&point<=12.5))return;
          if(m.key==='alternate_totals_cards'&&!((point>=1.5&&point<=6.5)||(point>=15.5&&point<=55.5)))return;
          const market=m.key==='totals'?'Goles':m.key==='alternate_totals_corners'?'Córners':'Tarjetas';
          const suffix=(m.key==='alternate_totals_cards'&&point>10)?' pts':'';
          const confidence=m.key==='totals'?1:m.key==='alternate_totals_corners'?0.82:(point>10?0.62:0.78);
          addPair(m.key+':'+point,market,m.key,point,'Over '+point+suffix,'Under '+point+suffix,ov.price,un.price,book,mUpdated,confidence);
        });
      }else if(m.key==='spreads'){
        out.filter(o=>o.name===ev.home_team&&Math.abs(o.point||0)<=2).forEach(ho=>{
          const ao=out.find(o=>o.name===ev.away_team&&Math.abs((o.point||0)+(ho.point||0))<1e-9);
          if(ao)addPair('spreads:'+ho.point,'Hándicap','spreads',ho.point,ev.home_team+' '+fmtPoint(ho.point),ev.away_team+' '+fmtPoint(ao.point),ho.price,ao.price,book,mUpdated,0.95);
        });
      }
    });
  });
  const picks=[];
  pairs.forEach(pair=>{
    ['A','B'].forEach(side=>{
      const label=side==='A'?pair.labelA:pair.labelB;
      const fair=side==='A'?pair.fairA:pair.fairB;
      const pointForModel=pair.marketKey==='spreads'?(side==='A'?pair.point:-pair.point):pair.point;
      const modelProb=item&&item.strongModel?strongModelProb(item.strongModel,pair.marketKey,pointForModel,side):modelProbForMarket(item,pair.marketKey,pointForModel,side);
      const calibratedProb=calibrateProb(fair,modelProb,pair.market,item&&item.strongModel?item.strongModel.quality:0.45);
      const list=(offers.get(pair.key+'|'+side)||[]).slice().sort((a,b)=>{
        const d=b.effective-a.effective;if(Math.abs(d)>1e-9)return d;
        const pa=SPAIN_BOOKS.has(a.key)?0:a.key==='betfair_ex_eu'?1:2;
        const pb=SPAIN_BOOKS.has(b.key)?0:b.key==='betfair_ex_eu'?1:2;
        return pa-pb;
      });
      if(!list.length)return;
      const best=list[0];
      let bestSpain=list.find(o=>SPAIN_BOOKS.has(o.key))||null;
      let secondSpain=bestSpain?list.find(o=>SPAIN_BOOKS.has(o.key)&&o.group!==bestSpain.group)||null:null;
      const betfair=list.find(o=>o.key==='betfair_ex_eu')||null;
      const edgeOf=o=>o?fair*o.effective-1:null;
      const generalEdge=edgeOf(best);let spainEdge=edgeOf(bestSpain),secondSpainEdge=edgeOf(secondSpain);const betfairEdge=edgeOf(betfair);
      const isStaleOffer=o=>!!(o&&o.updated&&Date.now()-o.updated>90*60*1000);
      if(bestSpain&&isStaleOffer(bestSpain)&&secondSpain&&!isStaleOffer(secondSpain)&&secondSpainEdge>=0.03){bestSpain=secondSpain;spainEdge=secondSpainEdge;secondSpain=list.find(o=>SPAIN_BOOKS.has(o.key)&&o.group!==bestSpain.group&&!isStaleOffer(o))||null;secondSpainEdge=edgeOf(secondSpain);}
      if(secondSpain&&isStaleOffer(secondSpain)){secondSpain=list.find(o=>SPAIN_BOOKS.has(o.key)&&bestSpain&&o.group!==bestSpain.group&&!isStaleOffer(o))||null;secondSpainEdge=edgeOf(secondSpain);}
      let head=best,headEdge=generalEdge;
      if(bestSpain&&(spainEdge>=0.015||!(betfairEdge>=0.03))){head=bestSpain;headEdge=spainEdge;}
      else if(betfair&&betfairEdge>=0.03){head=betfair;headEdge=betfairEdge;}
      else if(bestSpain){head=bestSpain;headEdge=spainEdge;}
      const newest=Math.max(...list.map(o=>o.updated||0),0);
      const stale=!!(head.updated&&((newest&&newest-head.updated>90*60*1000)||Date.now()-head.updated>90*60*1000));
      const sharpRef=priority(pair.bookKey)<4;
      let status='SIN VALUE',reason='',cls='muted';
      if(spainEdge!==null&&spainEdge>=0.03&&spainEdge<=0.12&&secondSpainEdge!==null&&secondSpainEdge>=0.03&&sharpRef&&!stale){
        head=bestSpain;headEdge=spainEdge;status='VALUE';cls='ok';reason='Confirmado por otra casa española';
      }else if(spainEdge!==null&&spainEdge>=0.03){
        head=bestSpain;headEdge=spainEdge;status='REVISAR';cls='warn';
        reason=spainEdge>0.12?'Value demasiado alto, puede ser cuota errónea':stale?'Cuota antigua':!sharpRef?'Referencia débil':'Sin confirmación de otra casa española';
      }else if(betfairEdge!==null&&betfairEdge>=0.03){
        head=betfair;headEdge=betfairEdge;status='REVISAR';cls='warn';reason='Comprobar cuota y liquidez en Betfair.es';
      }else if(generalEdge!==null&&generalEdge>=0.03){
        head=best;headEdge=generalEdge;status='REVISAR';cls='warn';reason='Value solo en casa no española';
      }else if(headEdge!==null&&headEdge>=0.015){
        status='CERCA';cls='';reason='Cerca de value, todavía no claro';
      }
      const calibratedEdge=calibratedProb*head.effective-1;
      const ownEdge=modelProb!==null?modelProb*head.effective-1:null;
      if(status==='VALUE'&&calibratedEdge<0.015){status='REVISAR';cls='warn';reason='Mercado da value, modelo propio no lo confirma';}
      else if(status==='CERCA'&&calibratedEdge>=0.03&&fair>=0.58){status='MODELO';cls='warn';reason='Mercado cerca y modelo propio ve value';}
      let score=(cls==='ok'?100:cls==='warn'?65:status==='CERCA'?35:0)+Math.min(Math.max(calibratedEdge||0,0),0.12)*220+calibratedProb*10+(pair.confidence||0.8)*5+freshnessInfo(head.updated).score;
      if(headEdge>0.12)score-=10;
      if(cls==='warn'&&head===best&&!SPAIN_BOOKS.has(head.key)&&head.key!=='betfair_ex_eu')score-=15;
      score+=clampNum((calibratedProb-fair)*160,-14,14)+((item&&item.strongModel?item.strongModel.quality:0.45)*4);
      const selection=pair.market==='Ambos marcan'?'Ambos marcan '+label:pair.market==='Hándicap'?'Hándicap '+label:pair.market+' '+label;
      picks.push({
        id:(ev.id||'')+'|'+pair.key+'|'+side,eventId:ev.id||'',
        match:ev.home_team+' - '+ev.away_team,home:ev.home_team,away:ev.away_team,
        league:item?item.league:'',leagueKey:item?item.leagueKey:'',date:ev.commence_time||(item?item.ev.commence_time:''),
        market:pair.market,marketKey:pair.marketKey,point:pair.point,side,handicapPoint:pair.marketKey==='spreads'?(side==='A'?pair.point:-pair.point):null,selection,label,fair,modelProb,calibratedProb,calibratedEdge,ownEdge,modelQuality:item&&item.strongModel?item.strongModel.quality:null,strongModel:item?item.strongModel||null:null,price:head.price,effectivePrice:head.effective,book:head.book,bookKey:head.key,updated:head.updated||null,
        edge:headEdge,spainEdge,secondSpainEdge,betfairEdge,generalEdge,status,reason,cls,score,
        fairPrice:1/calibratedProb,minPrice:minPriceForEdge(calibratedProb,calibratedEdge>=0.03?0.02:0.03,head.exchange),correlationGroup:correlationGroup(pair.market),
        secondSpainPrice:secondSpain?secondSpain.price:null,secondSpainBook:secondSpain?secondSpain.book:null,betfairPrice:betfair?betfair.price:null,
        refBook:pair.book,confidence:pair.confidence,autoStats:item?item.autoStats||null:null,
        offersSummary:list.filter(o=>SPAIN_BOOKS.has(o.key)||o.key==='betfair_ex_eu'||priority(o.key)<4).map(o=>({key:o.key,book:o.book,price:o.price,effective:o.effective,updated:o.updated||null}))
      });
    });
  });
  return picks.sort((a,b)=>b.score-a.score);
}
function marketPickButton(p,cls){
  const ex=executionInfo(p);
  const tracked=isPickTracked(p);
  return '<button class="'+cls+'" '+(tracked?'disabled ':'')+'onclick="savePick(this)" data-match="'+esc(p.match)+'" data-league="'+esc(p.league)+'" data-leaguekey="'+esc(p.leagueKey||'')+'" data-eventid="'+esc(p.eventId||'')+'" data-home="'+esc(p.home||'')+'" data-away="'+esc(p.away||'')+'" data-market="'+esc(p.market||'')+'" data-marketkey="'+esc(p.marketKey||'')+'" data-point="'+(p.point===null||p.point===undefined?'':p.point)+'" data-side="'+esc(p.side||'')+'" data-handicap="'+(p.handicapPoint===null||p.handicapPoint===undefined?'':p.handicapPoint)+'" data-selection="'+esc(p.selection)+'" data-odds="'+p.price+'" data-book="'+esc(p.book)+'" data-bookkey="'+esc(p.bookKey||'')+'" data-refbook="'+esc(p.refBook||'')+'" data-fair="'+(p.calibratedProb??p.fair)+'" data-edge="'+(p.calibratedEdge??p.edge)+'" data-marketfair="'+p.fair+'" data-modelprob="'+(p.modelProb??'')+'" data-modelquality="'+(p.modelQuality??'')+'" data-date="'+esc(p.date||'')+'" data-status="'+esc(p.status||'')+'" data-minprice="'+(ex.minPrice||'')+'" data-stake="'+ex.stakeEuros.toFixed(2)+'" data-updated="'+(p.updated||'')+'">'+(tracked?'En seguimiento ✓':'Guardar pick')+'</button>';
}
function fmtSignedPct(e){return e===null||e===undefined||!isFinite(e)?'—':(e>=0?'+':'')+(e*100).toFixed(1)+'%';}
function renderMarketValueList(item){
  const picks=(item&&item.marketPicks)||[];
  if(!picks.length)return '<div class="empty"><b>Sin mercados en el feed</b>No han llegado goles, ambos marcan, hándicap, córners ni tarjetas para este partido.</div>';
  const interesting=picks.filter(p=>p.edge>=0.015);
  const shown=(interesting.length?interesting:picks.slice(0,3)).slice(0,8);
  const cards=shown.map(p=>'<div class="market-value '+p.cls+'"><div class="market-value-head"><div><div class="pick-market">'+esc(p.market)+'</div><b>'+esc(p.selection)+'</b></div><span class="badge '+(p.cls==='ok'?'value':p.cls==='warn'?'review':'')+'">'+esc(p.status)+' '+fmtSignedPct(p.edge)+'</span></div>'
    +'<div class="pick-numbers"><div><span>Cuota</span><b>'+Number(p.price).toFixed(2)+'</b></div><div><span>Calibrada</span><b>'+pctFmt(p.calibratedProb??p.fair,1)+'</b></div><div><span>Value</span><b>'+fmtSignedPct(p.calibratedEdge??p.edge)+'</b></div></div>'
    +'<div class="pick-meta">'+esc(p.book)+' · referencia '+esc(p.refBook)+' · mercado '+pctFmt(p.fair,1)+(p.modelProb!==null?' · modelo '+pctFmt(p.modelProb,1):'')+'</div>'
    +(p.edge>=0.015?executionHtml(p):'')
    +(p.edge>=0.015?marketPickButton(p,'ghost'):'')+'</div>').join('');
  const all=picks.slice().sort((a,b)=>a.market.localeCompare(b.market)||b.edge-a.edge).map(p=>'<div style="display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid #22385e"><span>'+esc(p.selection)+'</span><span class="'+p.cls+'"><b>'+p.price+'</b> · '+pctFmt(p.fair,1)+' · '+fmtSignedPct(p.edge)+'</span></div>').join('');
  return '<h3>Value en mercados · sin 1X2</h3>'+(interesting.length?'':'<p class="warn">No hay value claro en este partido. Te muestro las opciones más cercanas.</p>')
    +'<div class="market-value-list">'+cards+'</div>'
    +'<details class="league-picker"><summary>Ver todas las líneas comprobadas ('+picks.length+')</summary><div style="margin-top:10px">'+all+'</div><p class="detail-note">Probabilidad calibrada: mercado sin margen mezclado con modelo propio. En tarjetas, una línea con “pts” es de puntos de amonestación, no número de tarjetas.</p></details>';
}
function renderRealMarkets(ev,item){
  const picks=analyseMarketEvent(ev,item);
  if(item)item.marketPicks=picks;
  return renderMarketValueList(item||{ev,league:'',marketPicks:picks});
}
async function loadModelInputs(item){
  if(!item)return;
  const jobs=[];
  if(!item.autoStats)jobs.push(api('/api/auto-stats?league='+encodeURIComponent(item.leagueKey)+'&home='+encodeURIComponent(item.ev.home_team)+'&away='+encodeURIComponent(item.ev.away_team)+bpProfileQuery()).then(r=>{item.autoStats=r.data;}).catch(()=>{item.autoStats=null;}));
  if(!item.modelContext)jobs.push(api('/api/model-context?league='+encodeURIComponent(item.leagueKey)+'&home='+encodeURIComponent(item.ev.home_team)+'&away='+encodeURIComponent(item.ev.away_team)+'&date='+encodeURIComponent(madridDateKey(item.ev.commence_time||Date.now()))).then(r=>{item.modelContext=r.data;}).catch(()=>{item.modelContext=null;}));
  if(jobs.length)await Promise.all(jobs);
  item.strongModel=buildStrongModel(item);
}
async function loadRealMarkets(btn){
  if(!btn||btn.dataset.loaded)return;
  btn.dataset.loaded='1';
  const box=btn.parentElement.querySelector('.realMarkets');
  btn.disabled=true;box.innerHTML='<div class="loading">Comprobando todos los mercados…</div>';
  try{
    const item=(lastAnalysed||[]).find(x=>String(x.ev.id)===String(btn.dataset.event));
    const [res]=await Promise.all([
      api('/api/event-markets?full=1&league='+encodeURIComponent(btn.dataset.league)+'&event='+encodeURIComponent(btn.dataset.event)),
      loadModelInputs(item)
    ]);
    box.innerHTML=renderRealMarkets(res.data,item);
    loadStatus(0);
  }catch(e){box.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
  finally{btn.disabled=false;}
}
function madridDateKey(value){
  try{return new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Madrid',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(value));}
  catch(e){return new Date(value).toISOString().slice(0,10);}
}
function selectDailyCandidates(analysed,limit=8){
  const now=Date.now(),today=madridDateKey(now);
  const priority={'soccer_spain_la_liga':12,'soccer_epl':11,'soccer_italy_serie_a':10,'soccer_germany_bundesliga':10,'soccer_france_ligue_one':9,'soccer_uefa_champs_league':12,'soccer_uefa_europa_league':9,'soccer_spain_segunda_division':9,'soccer_netherlands_eredivisie':8,'soccer_portugal_primeira_liga':8,'soccer_efl_champ':7};
  const scored=(analysed||[]).filter(item=>{
    const t=Date.parse(item.ev.commence_time||'');
    return item.ev.id&&item.leagueKey&&!item.leagueKey.startsWith('extra:')&&isFinite(t)&&t>now-10*60*1000&&t<now+48*3600*1000;
  }).map(item=>{
    if(!item.model)item.model=modelMetrics(item.ev,item.lines,item.leagueKey);
    const t=Date.parse(item.ev.commence_time),hours=(t-now)/3600000;
    let score=(madridDateKey(t)===today?35:0)+(priority[item.leagueKey]||0)+Math.max(0,12-hours/3);
    if(item.model){
      [item.model.over25,item.model.btts,item.model.corners95,item.model.cards45].forEach(p=>{
        if(p===null||p===undefined||!isFinite(p))return;
        const bestSide=Math.max(p,1-p);
        score+=Math.max(0,bestSide-0.58)*35;
        if(bestSide>=0.65)score+=1;
      });
    }
    const favourite=Math.max(...item.lines.map(x=>x.fair||0),0);
    if(favourite>=0.65)score+=10;
    else if(favourite>=0.60)score+=5;
    const disagreement=Math.max(...item.lines.map(x=>Math.max(x.spainEdge??-9,x.betfairEdge??-9)),-9);
    if(disagreement>-9)score+=Math.min(Math.max(disagreement,0),0.10)*220;
    if(item.lines.some(x=>x.bestSpain))score+=8;
    else if(item.lines.some(x=>x.betfair))score+=4;
    return {item,score};
  }).sort((a,b)=>b.score-a.score);
  const chosen=[],perLeague={};
  scored.forEach(x=>{
    if(chosen.length>=limit)return;
    const n=perLeague[x.item.leagueKey]||0;
    if(n>=2)return;
    x.item.candidateScore=x.score;chosen.push(x.item);perLeague[x.item.leagueKey]=n+1;
  });
  scored.forEach(x=>{if(chosen.length<limit&&!chosen.includes(x.item)){x.item.candidateScore=x.score;chosen.push(x.item);}});
  const principales=new Set(SCAN_GROUPS.principales||[]);
  const desiredOutside=Math.min(Math.ceil(limit*0.4),scored.filter(x=>!principales.has(x.item.leagueKey)).length);
  while(chosen.filter(x=>!principales.has(x.leagueKey)).length<desiredOutside){
    const best=scored.find(x=>!chosen.includes(x.item)&&!principales.has(x.item.leagueKey));
    const mainChosen=chosen.filter(x=>principales.has(x.leagueKey));
    if(!best||!mainChosen.length)break;
    const worst=mainChosen.reduce((a,b)=>((a.candidateScore??999)<(b.candidateScore??999)?a:b));
    if(best.score<(worst.candidateScore??0)-18)break;
    best.item.candidateScore=best.score;chosen[chosen.indexOf(worst)]=best.item;
  }
  chosen.sort((a,b)=>(b.candidateScore||0)-(a.candidateScore||0));
  return chosen;
}
function normKey(s){
  return String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
}
const DAILY_MIN_FAIR=0.65;
function pickPassesDaily(p){
  const cal=p.calibratedProb??p.fair,edge=p.calibratedEdge??p.edge;
  const fresh=freshnessInfo(p.updated);
  return cal>=DAILY_MIN_FAIR&&cal<=0.92&&p.fair>=0.58&&p.price>=1.10&&p.price<=2.10
    &&edge>=0.03&&edge<=0.12&&!p.demo&&p.market!=='1X2'
    &&(isSpainPick(p)||isBetfairPick(p))
    &&fresh.ageMin!==null&&fresh.ageMin<=90
    &&['VALUE','REVISAR','MODELO'].includes(p.status);
}
function selectWatchDailyPicks(allPicks,chosen){
  const chosenKeys=new Set((chosen||[]).map(p=>normKey(p.match)+'|'+normKey(p.selection)));
  return (allPicks||[]).filter(p=>{
    const cal=p.calibratedProb??p.fair,edge=p.calibratedEdge??p.edge;
    return cal>=0.60&&cal<=0.92&&p.fair>=0.55&&p.price>=1.10&&p.price<=2.40&&edge>=0.015
      &&p.market!=='1X2'&&(isSpainPick(p)||isBetfairPick(p))
      &&!chosenKeys.has(normKey(p.match)+'|'+normKey(p.selection));
  }).sort((a,b)=>(b.score||0)-(a.score||0)).slice(0,3);
}
function selectTopDailyPicks(allPicks){
  let pool=(allPicks||[]).filter(pickPassesDaily);
  const seen=new Set();
  pool=pool.filter(p=>{
    const key=normKey(p.match)+'|'+normKey(p.market)+'|'+normKey(p.selection);
    if(seen.has(key))return false;
    seen.add(key);return true;
  });
  const chosen=[],usedMatches=new Set(),usedTeams=new Set(),marketCount={},groupCount={},leagueCount={},bookCount={};
  while(chosen.length<3){
    let best=null,bestAdjusted=-Infinity;
    pool.forEach(p=>{
      const matchKey=normKey(p.match);
      if(usedMatches.has(matchKey))return;
      const teamExposure=[p.home,p.away].filter(t=>usedTeams.has(normKey(t))).length;
      const group=p.correlationGroup||correlationGroup(p.market);
      const adjusted=p.score
        -(((p.calibratedProb??p.fair)>0.78)?((p.calibratedProb??p.fair)-0.78)*160:0)
        -(marketCount[p.market]||0)*7
        -(groupCount[group]||0)*5
        -(leagueCount[p.leagueKey||p.league]||0)*4
        -(bookCount[p.bookKey||p.book]||0)*2
        -teamExposure*9;
      if(adjusted>bestAdjusted){best=p;bestAdjusted=adjusted;}
    });
    if(!best)break;
    chosen.push(best);
    usedMatches.add(normKey(best.match));
    [best.home,best.away].forEach(t=>{if(t)usedTeams.add(normKey(t));});
    marketCount[best.market]=(marketCount[best.market]||0)+1;
    const group=best.correlationGroup||correlationGroup(best.market);
    groupCount[group]=(groupCount[group]||0)+1;
    leagueCount[best.leagueKey||best.league]=(leagueCount[best.leagueKey||best.league]||0)+1;
    bookCount[best.bookKey||best.book]=(bookCount[best.bookKey||best.book]||0)+1;
  }
  return chosen;
}
function autoSupport(p){
  const c=p&&p.autoStats&&p.autoStats.combined;
  if(!c)return 0;
  const clamp=x=>Math.max(-5,Math.min(5,x));
  const pointMatch=String(p.selection||'').match(/(Over|Under) ([0-9.]+)/);
  const side=pointMatch?pointMatch[1]:'',point=pointMatch?parseFloat(pointMatch[2]):null;
  if(p.market==='Goles'&&c.over25!==null&&c.over25!==undefined){
    let prob=c.over25-(point-2.5)*0.18;
    if(side==='Under')prob=1-prob;
    return clamp((prob-0.5)*12);
  }
  if(p.market==='Ambos marcan'&&c.btts!==null&&c.btts!==undefined){
    const prob=String(p.selection).includes(' No')?1-c.btts:c.btts;
    return clamp((prob-0.5)*12);
  }
  if(p.market==='Córners'&&c.corners_over95!==null&&c.corners_over95!==undefined){
    let prob=c.corners_over95-(point-9.5)*0.10;
    if(side==='Under')prob=1-prob;
    return clamp((prob-0.5)*10);
  }
  if(p.market==='Tarjetas'&&c.cards_over45!==null&&c.cards_over45!==undefined&&point<10){
    let prob=c.cards_over45-(point-4.5)*0.16;
    if(side==='Under')prob=1-prob;
    return clamp((prob-0.5)*10);
  }
  return 0;
}
function statshubTeamLine(x){
  const m=x&&x.statshub&&x.statshub.metrics;
  if(!m)return '';
  const parts=[];
  const add=(key,label,dec)=>{const v=m[key];if(v&&v.for!==undefined&&v.against!==undefined)parts.push(label+' '+Number(v.for).toFixed(dec)+'-'+Number(v.against).toFixed(dec));else if(v&&v.for!==undefined)parts.push(label+' '+Number(v.for).toFixed(dec));};
  add('corners','córners',1);add('cards','tarjetas',1);add('shots','tiros',1);add('shots_on_target','a puerta',1);
  add('fouls','faltas',1);add('tackles','tackles',1);add('offsides','fuera juego',1);add('crosses','centros',1);
  add('saves','paradas',1);add('throw_ins','bandas',1);add('goal_kicks','meta',1);add('free_kicks','tiros libres',1);
  return parts.length?'<br>'+esc(x.statshub.source||'StatsHub')+': '+esc(parts.join(' · ')):'';
}
function autoTeamLine(label,x){
  if(!x||(!x.n&&!x.statshub))return '<div class="auto-team"><b>'+esc(label)+'</b><div class="muted">Sin datos suficientes</div></div>';
  return '<div class="auto-team"><b>'+esc(label)+'</b> · '+esc(x.form||'')+'<br>'
    +'Goles '+Number(x.gf||0).toFixed(2)+' a favor · '+Number(x.ga||0).toFixed(2)+' en contra<br>'
    +'Over 2.5 <b>'+pctFmt(x.over25)+'</b> · Ambos marcan <b>'+pctFmt(x.btts)+'</b>'
    +(x.xg_for!==null&&x.xg_for!==undefined?'<br>xG '+esc(x.xg_source||'')+' <b>'+Number(x.xg_for).toFixed(2)+'</b> a favor · <b>'+Number(x.xg_against||0).toFixed(2)+'</b> en contra':'')
    +(x.corners!==null&&x.corners!==undefined?'<br>Córners totales <b>'+Number(x.corners).toFixed(1)+'</b> · Tarjetas <b>'+Number(x.cards||0).toFixed(1)+'</b>':'')
    +statshubTeamLine(x)
    +'<div class="muted">'+(x.n?'Últimos '+x.n+' en esta condición':esc((x.statshub&&x.statshub.source)||'StatsHub'))+'</div></div>';
}
function renderAutoStats(stats,home,away){
  if(!stats)return '';
  if(!stats.supported)return '<div class="auto-stats"><h4>Forma automática</h4><div class="muted">'+esc(stats.reason||'Sin datos automáticos para esta liga')+'</div></div>';
  const c=stats.combined||{};
  return '<div class="auto-stats"><h4>Forma automática · sin entrar tú</h4><div class="auto-grid">'
    +autoTeamLine((home||'Local')+' en casa',stats.home)
    +autoTeamLine((away||'Visitante')+' fuera',stats.away)
    +'</div><div class="pick-meta" style="margin-top:9px">Combinado: Over 2.5 <b>'+pctFmt(c.over25)+'</b> · Ambos marcan <b>'+pctFmt(c.btts)+'</b>'
    +(c.corners!==null&&c.corners!==undefined?' · Córners <b>'+Number(c.corners).toFixed(1)+'</b>':'')
    +(c.cards!==null&&c.cards!==undefined?' · Tarjetas <b>'+Number(c.cards).toFixed(1)+'</b>':'')
    +(c.shots!==null&&c.shots!==undefined?' · Tiros <b>'+Number(c.shots).toFixed(1)+'</b>':'')
    +(c.shots_on_target!==null&&c.shots_on_target!==undefined?' · A puerta <b>'+Number(c.shots_on_target).toFixed(1)+'</b>':'')
    +(c.fouls!==null&&c.fouls!==undefined?' · Faltas <b>'+Number(c.fouls).toFixed(1)+'</b>':'')
    +(stats.sources&&stats.sources.length?'<br><span class="muted">Fuentes: '+esc(stats.sources.join(', '))+'</span>':'')
    +'</div></div>';
}
async function loadAutoStatsBox(box){
  if(!box||box.dataset.loaded)return;
  box.dataset.loaded='1';box.innerHTML='<div class="loading">Cargando forma automática…</div>';
  try{
    const res=await api('/api/auto-stats?league='+encodeURIComponent(box.dataset.leaguekey)+'&home='+encodeURIComponent(box.dataset.home)+'&away='+encodeURIComponent(box.dataset.away)+bpProfileQuery());
    const item=(lastAnalysed||[]).find(x=>x.leagueKey===box.dataset.leaguekey&&x.ev.home_team===box.dataset.home&&x.ev.away_team===box.dataset.away);
    if(item)item.autoStats=res.data;
    box.innerHTML=(item?bpCouponStrip(item):'')+renderAutoStats(res.data,box.dataset.home,box.dataset.away);
  }catch(e){box.innerHTML='<div class="auto-stats"><h4>Forma automática</h4><div class="warn">'+esc(e.message)+'</div></div>';}
}
function dailyPickCard(p,rank){
  const when=p.date?new Date(p.date).toLocaleString('es-ES',{weekday:'short',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
  const ex=executionInfo(p);
  return '<article class="daily-pick '+p.cls+'"><div class="rank">'+rank+'</div><div class="pick-market">'+esc(p.market)+' · '+esc(p.status)+'</div>'
    +'<h3>'+esc(p.match)+'</h3><div class="pick-meta">'+esc(when)+' · '+esc(p.league)+'</div>'
    +'<div class="pick-selection">'+esc(p.selection)+'</div>'
    +'<div class="pick-numbers four"><div><span>Cuota</span><b>'+fmtOdds(p.price)+'</b></div><div><span>Mínima</span><b>'+fmtOdds(ex.minPrice)+'</b></div><div><span>Calibrada</span><b>'+pctFmt(p.calibratedProb??p.fair,1)+'</b></div><div><span>Value</span><b>'+fmtSignedPct(p.calibratedEdge??p.edge)+'</b></div></div>'
    +'<div class="pick-meta">'+esc(p.book)+' · referencia '+esc(p.refBook)+' · mercado '+pctFmt(p.fair,1)+' · modelo '+pctFmt(p.modelProb,1)+'</div>'
    +executionHtml(p)
    +renderStrongModel(p)
    +(p.autoStats?bpCouponStrip({ev:{id:p.eventId||'',home_team:p.home||'',away_team:p.away||''},autoStats:p.autoStats,lines:[],marketPicks:[p]}):'')
    +(p.autoStats?renderAutoStats(p.autoStats,p.home,p.away):'')
    +((p.autoSupport||0)!==0?'<div class="support '+((p.autoSupport||0)>1?'pos':(p.autoSupport||0)<-1?'neg':'neu')+'">Forma automática: '+((p.autoSupport||0)>1?'apoya este pick':(p.autoSupport||0)<-1?'va en contra, ojo':'neutra')+'</div>':'')
    +'<div style="margin-top:11px;display:flex;gap:8px;flex-wrap:wrap">'+marketPickButton(p,'primary')
    +(String(p.leagueKey||'').startsWith('oddsdirect:')
      ?'<button class="ghost" onclick="generateDailyPicks()">Confirmar en bet365.es y refrescar</button>'
      :p.leagueKey&&!String(p.leagueKey).startsWith('provider:')&&!String(p.leagueKey).startsWith('extra:')&&p.eventId
      ?'<button class="ghost" onclick="confirmPickOdds(this)" data-league="'+esc(p.leagueKey)+'" data-event="'+esc(p.eventId)+'" data-selection="'+esc(p.selection)+'" data-marketkey="'+esc(p.marketKey||'')+'" data-point="'+(p.point===null||p.point===undefined?'':p.point)+'" data-side="'+esc(p.side||'')+'" data-minprice="'+(ex.minPrice||'')+'">Confirmar cuota ahora</button>'
      :'<button class="ghost" onclick="loadProviderRadar(true);showScreen(\'prepartido\')">Refrescar radar</button>')
    +'</div></article>';
}

function oddsDirectMarketStatus(x){
  if(x.excluded)return 'Excluido · no entra en picks';
  if((x.modelledGroups||0)>0)return 'Modelado con StatsHub';
  return 'Revisado · sin modelo completo';
}
function oddsDirectMarketsHtml(od){
  const markets=(od&&od.marketsReviewed)||[];
  if(!markets.length)return '';
  const active=markets.filter(x=>!x.excluded);
  const modelled=active.filter(x=>(x.modelledGroups||0)>0).length;
  const rows=markets.map(x=>'<div class="line-detail" style="margin:6px 0;padding:8px 10px">'
    +'<b>'+esc(x.label||x.key)+'</b> <span class="muted" style="font-size:11px">'+esc(x.key)+'</span>'
    +'<div class="muted">'+esc(x.selections||0)+' selecciones · '+esc(x.fixtures||0)+' partido(s) · '+esc(oddsDirectMarketStatus(x))
    +((x.modelledGroups||0)>0?' · '+esc(x.modelledGroups)+' grupo(s) completo(s)':'')
    +((x.candidatePicks||0)>0?' · <b>'+esc(x.candidatePicks)+' candidato(s)</b>':'')
    +'</div></div>').join('');
  const byFixture=((od&&od.marketsByFixture)||[]).map(f=>{
    const when=f.kickoff?new Date(f.kickoff).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
    const list=(f.markets||[]).map(x=>esc(x.label||x.key)+' ('+esc(x.key)+'): '+esc(x.selections||0)+' · '+esc(oddsDirectMarketStatus(x))
      +((x.candidatePicks||0)>0?' · '+esc(x.candidatePicks)+' candidato(s)':'')).join('<br>');
    return '<details style="margin-top:8px"><summary><b>'+esc(f.match)+'</b> · '+esc(f.league||'')+(when?' · '+esc(when):'')
      +' · '+esc((f.markets||[]).filter(x=>!x.excluded).length)+' mercados · '+esc(f.selections||0)+' selecciones sin 1X2</summary>'
      +'<div class="muted" style="font-size:12px;line-height:1.55;margin-top:6px;overflow-wrap:anywhere">'+list+'</div></details>';
  }).join('');
  return '<details class="line-detail" style="margin:10px 0"><summary><b>Mercados OddsDirect revisados</b> · '
    +esc(active.length)+' tipos · '+esc(modelled)+' modelados · '+esc(od.fixturesChecked||0)+' partidos · sin 1X2 en picks</summary>'
    +'<p class="detail-note">Listado real de los partidos usados para los picks diarios. “Modelado” significa que hubo mercado completo y datos StatsHub para calcular probabilidad. “Revisado · sin modelo completo” significa que la API lo devolvió, pero faltó la otra parte del mercado, datos de equipo/jugador o el margen era demasiado alto.</p>'
    +rows
    +(byFixture?'<h4 style="margin:14px 0 4px">Por partido</h4>'+byFixture:'')
    +'</details>';
}
function renderDailyPicks(data){
  lastDailyData=data||null;
  const today=madridDateKey(Date.now());
  const picks=(data&&data.picks)||[],watch=(data&&data.watch)||[];
  const hasPicks=!!picks.length;
  const generatedToday=!!(data&&data.date===today&&data.generatedAt);
  const checked=data&&data.checked?data.checked:0;
  const generatedTime=data&&data.generatedAt?new Date(data.generatedAt).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'}):'';
  const providerNote=data&&data.provider
    ? ' · radar '+(data.provider.leagues||0)+' ligas · '+(data.provider.fixtures||0)+' partidos vistos'+(data.provider.sourceMode==='oddspapi-free'?' (OddsPapi gratis)':'')
    : '';
  const odNote=data&&data.provider&&data.provider.oddsDirect
    ? ' · OddsDirect '+(data.provider.oddsDirect.fixturesChecked||0)+' partidos · '+(data.provider.oddsDirect.marketKeysSeen||0)+' tipos de mercado · '+(data.provider.oddsDirect.selectionsSeen||0)+' selecciones, sin 1X2'
    : '';
  const odMarketsHtml=oddsDirectMarketsHtml(data&&data.provider?data.provider.oddsDirect:null);
  const scan=data&&data.scanStats;
  const lowCoverage=generatedToday&&!checked&&(!(data&&data.scannedEvents)||(scan&&!scan.coverageOk));
  const quotaOut=!!(scan&&(scan.quotaExhausted||scan.remainingReal===0));
  const partialNote=scan&&((scan.errors||0)>0||(scan.skippedQuota||0)>0)
    ? '<br><br>Cobertura parcial: '+(scan.checked||0)+' ligas activas comprobadas'+(scan.errors?' · '+scan.errors+' sin datos':'')+(scan.skippedQuota?' · '+scan.skippedQuota+' con partidos fuera por cuota':'')+(scan.remainingReal!==null&&scan.remainingReal!==undefined?' · créditos Odds API restantes '+scan.remainingReal:'')+(scan.errorMessage?'<br>Error exacto: '+esc(scan.errorMessage.slice(0,220)):'')+'.'
    : '';
  const watchHtml=watch.length
    ? '<h3 style="margin:16px 0 8px">En vigilancia · no pasan el filtro completo</h3><div class="daily-grid">'
      +watch.map((p,i)=>dailyPickCard(p,'V'+(i+1))).join('')+'</div>'
      +'<p class="detail-note">Vigilancia no es apuesta: les falta value, frescura o confirmación. Solo entrarían si la cuota sube a la mínima y se confirma en la casa.</p>'
    : '';
  const html=!hasPicks
    ? '<div class="daily-panel"><div class="daily-head"><div><h2>Picks que pasan filtro · máx 3</h2><p>Sin 1X2 · calibrada ≥65% · value calibrado ≥3% · cuota fresca en España/Betfair.</p></div><button class="primary" onclick="generateDailyPicks()">'+(generatedToday?'Actualizar':'Lanzar ahora')+'</button></div>'+dailyBankRow()
      +(generatedToday
        ? '<div class="empty"><b>'+(quotaOut?'Sin créditos de cuotas':lowCoverage?'Sin cobertura suficiente':'Hoy no se apuesta')+'</b>'+(quotaOut?'The Odds API está a 0 créditos, así que el escáner de mercados está parado. El radar gratuito sigue mirando Bet365.es contra Pinnacle'+providerNote+'. Si sale algo que pase filtro, aparecerá aquí.':lowCoverage?'No ha aparecido ningún partido revisable en las próximas 48 h'+providerNote+'. No es lo mismo que no haya value: sin cobertura no se apuesta, pero tampoco se puede decir que el filtro haya mirado todo.':'Ningún pick pasa el filtro completo tras revisar '+checked+' partidos a fondo'+providerNote+odNote+'. Forzar 3 picks sería inventar value.')+partialNote+(generatedTime?'<br><br>Última revisión: '+generatedTime:'')+'</div>'
        : '<div class="empty"><b>Se lanzan solos al abrir</b>Si hoy todavía no están hechos, la app los prepara automáticamente. También puedes lanzarlos ahora.</div>')
      +odMarketsHtml+watchHtml+'</div>'
    : '<div class="daily-panel"><div class="daily-head"><div><h2>'+(data.date===today?'Picks que pasan filtro · máx 3':'Últimos picks que pasaron filtro')+'</h2><p>Sin 1X2 · '+checked+' partidos a fondo'+providerNote+odNote+(generatedTime?' · '+generatedTime:'')+'</p></div><button class="ghost" onclick="generateDailyPicks()">Actualizar</button></div>'
      +dailyBankRow()+odMarketsHtml+'<div class="daily-grid">'+picks.map((p,i)=>dailyPickCard(p,i+1)).join('')+'</div>'
      +(picks.length<3?'<p class="warn">Solo '+picks.length+' pick(s) pasan el filtro. No completo hasta 3 con picks flojos.</p>':'')
      +watchHtml
      +'<p class="detail-note">Filtro duro: calibrada 65-92%, mercado ≥58%, value calibrado 3-12%, cuota 1,10-2,10 vista hace ≤90 min en casa española o Betfair. Aun así, confirma la cuota exacta antes de entrar.</p></div>';
  ['dailyPicksHome','dailyPicksPanel'].forEach(id=>{const el=document.getElementById(id);if(el)el.innerHTML=html;});
}

function renderDailyLoading(text){
  const html='<div class="daily-panel"><div class="daily-head"><div><h2>Picks que pasan filtro · máx 3</h2><p>Sin 1X2 · todas las ligas · buscando solo probabilidad calibrada del 65% o más.</p></div></div><div class="loading">'+esc(text)+'</div></div>';
  ['dailyPicksHome','dailyPicksPanel'].forEach(id=>{const el=document.getElementById(id);if(el)el.innerHTML=html;});
}
function loadStoredDailyPicks(){
  try{
    const data=JSON.parse(localStorage.getItem('dailyPicksV12')||'null');
    return data&&data.version>=40?data:null;
  }catch(e){return null;}
}

async function fetchExternalDailyPicks(target){
  let providerInfo=null;
  const settled=await Promise.allSettled([
    api('/api/provider-value?kind=value'),
    api('/api/provider-value?kind=early'),
    api('/api/oddsdirect/daily-picks?limit=6')
  ]);
  const rv=settled[0].status==='fulfilled'?settled[0].value:null;
  const re=settled[1].status==='fulfilled'?settled[1].value:null;
  const od=settled[2].status==='fulfilled'?settled[2].value:null;
  if(rv||od){
    providerInfo={demo:!!(rv&&rv.data&&rv.data.demo),leagues:(rv&&rv.data&&rv.data.leagues)||0,
      fixtures:(rv&&rv.data&&rv.data.fixtures)||0,leagueNames:(rv&&rv.data&&rv.data.leagueNames)||[],
      sourceMode:(rv&&rv.data&&rv.data.sourceMode)||'',
      oddsDirect:od&&od.data?{fixturesChecked:od.data.fixturesChecked||0,fixturesSeen:od.data.fixturesSeen||0,
        selectionsSeen:od.data.selectionsSeen||0,marketKeysSeen:od.data.marketKeysSeen||0,
        modelledGroups:od.data.modelledGroups||0,remainingReal:od.data.remainingReal??null,
        marketsReviewed:od.data.marketsReviewed||[],marketsByFixture:od.data.marketsByFixture||[],
        message:od.data.message||''}:null};
  }
  [rv,re].forEach(r=>{((r&&r.data&&r.data.picks)||[]).forEach(p=>{
    if(p.market!=='1X2'&&(p.calibratedProb||0)>=0.60)target.push(p);
  });});
  ((od&&od.data&&od.data.picks)||[]).forEach(p=>{
    if(p.market!=='1X2'&&p.source==='oddsDirect'&&(p.calibratedProb||0)>=0.60)target.push(p);
  });
  return providerInfo;
}
let dailyRunning=false;
async function generateDailyPicks(auto=false){
  if(dailyRunning)return;
  dailyRunning=true;
  try{
  if(!auto)showScreen('prepartido');
  setScanGroup('todo');applyProfile('todos');
  renderDailyLoading('Buscando partidos de hoy en todas las ligas activas…');
  const analysed=await scanOdds('todo',{skipConfirm:true});
  if(!analysed){renderDailyPicks(loadStoredDailyPicks());return;}
  const candidates=selectDailyCandidates(analysed,6);
  if(!candidates.length){
    const radarPicks=[];
    const providerInfo=await fetchExternalDailyPicks(radarPicks);
    const topPicks=selectTopDailyPicks(radarPicks);
    const data={version:40,date:madridDateKey(Date.now()),generatedAt:new Date().toISOString(),checked:(providerInfo&&providerInfo.oddsDirect?providerInfo.oddsDirect.fixturesChecked||0:0),scannedLeagues:lastScanStats?lastScanStats.leagues:0,scannedEvents:analysed.length,scanStats:lastScanStats,provider:providerInfo,picks:topPicks,watch:selectWatchDailyPicks(radarPicks,topPicks)};
    registerDailyPicks(data.picks);
    localStorage.setItem('dailyPicksV12',JSON.stringify(data));renderDailyPicks(data);return;
  }
  const allPicks=[];let checked=0;
  const providerInfo=await fetchExternalDailyPicks(allPicks);
  for(let i=0;i<candidates.length;i++){
    const item=candidates[i];
    renderDailyLoading((i>=4?'Buscando más opciones con calibrada ≥65% ':'Comprobando mercados y forma automática ')+(i+1)+'/'+candidates.length+': '+item.ev.home_team+' - '+item.ev.away_team);
    try{
      await loadModelInputs(item);
      const res=await api('/api/event-markets?league='+encodeURIComponent(item.leagueKey)+'&event='+encodeURIComponent(item.ev.id));
      item.marketPicks=analyseMarketEvent(res.data,item);
      item.marketPicks.forEach(p=>{p.autoSupport=p.strongModel?0:autoSupport(p);p.score+=p.autoSupport;});
      item.marketPicks.sort((a,b)=>b.score-a.score);
      checked++;
      allPicks.push(...item.marketPicks);
      if(i>=2&&selectTopDailyPicks(allPicks).length>=3)break;
    }catch(e){item.marketPicks=[];}
  }
  lastMeta='Picks que pasan filtro · sin 1X2 · calibrada ≥65% · '+checked+' partidos a fondo';
  renderOdds(lastAnalysed,lastMeta);
  const topPicks=selectTopDailyPicks(allPicks);const data={version:40,date:madridDateKey(Date.now()),generatedAt:new Date().toISOString(),checked:checked+(providerInfo&&providerInfo.oddsDirect?providerInfo.oddsDirect.fixturesChecked||0:0),scannedLeagues:lastScanStats?lastScanStats.leagues:0,scannedEvents:analysed.length,scanStats:lastScanStats,provider:providerInfo,picks:topPicks,watch:selectWatchDailyPicks(allPicks,topPicks)};
  [...data.picks,...(data.watch||[])].forEach(p=>{if(p.strongModel)delete p.strongModel.matrix;});
  registerDailyPicks(data.picks);
  localStorage.setItem('dailyPicksV12',JSON.stringify(data));
  renderDailyPicks(data);
  setTimeout(()=>autoControlPicks(false),700);
  loadStatus(0);
  if(!auto)document.getElementById('dailyPicksPanel')?.scrollIntoView({behavior:'smooth',block:'start'});
  }finally{dailyRunning=false;}
}
function autoDailyOnOpen(){
  const today=madridDateKey(Date.now());
  const stored=loadStoredDailyPicks();
  if(stored&&stored.date===today&&stored.version>=40)return;
  if(localStorage.getItem('dailyAutoAttemptV40')===today)return;
  localStorage.setItem('dailyAutoAttemptV40',today);
  setTimeout(()=>generateDailyPicks(true),900);
}
function renderOdds(analysed,meta){
    const el=document.getElementById('odds');
    const fmtEdge=e=>e===null||e===undefined?'':(e>=0?'+':'')+(e*100).toFixed(1)+'%';
    const allMarketPicks=analysed.flatMap(x=>x.marketPicks||[]);
    const greenCount=allMarketPicks.filter(x=>x.cls==='ok').length;
    const warnCount=allMarketPicks.filter(x=>x.cls==='warn').length;
    const checkedCount=analysed.filter(x=>x.marketPicks).length;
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
    let ordered=analysed.filter(item=>matchPass(item)&&bpItemPass(item));
    const bestMarketScore=item=>Math.max(...(item.marketPicks||[]).map(x=>x.score),-9);
    const bestMarketEdge=item=>Math.max(...(item.marketPicks||[]).map(x=>x.edge??-9),-9);
    if(sortBy==='time')ordered.sort((a,b)=>String(a.ev.commence_time||'').localeCompare(String(b.ev.commence_time||'')));
    else if(sortBy==='edge')ordered.sort((a,b)=>bestMarketEdge(b)-bestMarketEdge(a));
    else if(sortBy==='prob')ordered.sort((a,b)=>Math.max(...(b.marketPicks||[]).map(x=>x.fair??0),b.model?.over25||0)-Math.max(...(a.marketPicks||[]).map(x=>x.fair??0),a.model?.over25||0));
    else if(sortBy==='league')ordered.sort((a,b)=>a.league.localeCompare(b.league));
    else ordered.sort((a,b)=>(bestMarketScore(b)-bestMarketScore(a))||String(a.ev.commence_time||'').localeCompare(String(b.ev.commence_time||'')));
    ordered=bpSortItems(ordered);
    const rows=ordered.map(item=>{
      const {ev,lines,ref,league,leagueKey,delayed}=item;
      const shown=lines.filter(isShown);
      const marketPicks=item.marketPicks||[];
      const marketShown=marketPicks.filter(x=>(minEdge===null||x.edge>=minEdge/100)&&(minProb===null||x.fair>=minProb/100)&&(minOdds===null||x.price>=minOdds)&&(maxOdds===null||x.price<=maxOdds));
      const include=showAll||bpFiltersActive()||document.getElementById('bpShowNoOdds')?.checked||marketShown.some(x=>x.cls==='ok'||x.cls==='warn'||x.edge>=0.015)||(!item.marketPicks&&shown.length>0);
      if(!include) return '';
      if(!item.model)item.model=modelMetrics(ev,lines,leagueKey);
      const when=ev.commence_time?new Date(ev.commence_time).toLocaleString('es-ES',{weekday:'short',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
      const bestMarket=marketPicks.length?marketPicks.slice().sort((a,b)=>b.score-a.score)[0]:null;
      const hasValue=marketPicks.some(x=>x.cls==='ok'),hasReview=marketPicks.some(x=>x.cls==='warn');
      const badge=!item.marketPicks?'<span class="badge">MERCADOS SIN COMPROBAR</span>':bestMarket&&bestMarket.cls==='ok'?'<span class="badge value">VALUE '+fmtEdge(bestMarket.edge)+'</span>':bestMarket&&bestMarket.cls==='warn'?'<span class="badge review">REVISAR '+fmtEdge(bestMarket.edge)+'</span>':bestMarket&&bestMarket.edge>=0.015?'<span class="badge">CERCA '+fmtEdge(bestMarket.edge)+'</span>':'<span class="badge">SIN VALUE EN MERCADOS</span>';
      const orderedLines=lines.slice().sort((a,b)=>{
        const rank=x=>x.name===ev.home_team?0:x.name==='Draw'?1:x.name===ev.away_team?2:3;
        return rank(a)-rank(b);
      });
      const oddsBoxes=orderedLines.map(x=>{
        const short=x.name===ev.home_team?'1':x.name==='Draw'?'X':x.name===ev.away_team?'2':x.name;
        const label=x.name==='Draw'?'Empate':x.name;
        return '<div class="odds-box"><div class="sel">'+esc(short)+' · '+esc(label)+'</div><div class="price">'+x.head.price+'</div><div class="prob">Prob. referencia '+(x.fair===null?'—':(x.fair*100).toFixed(1)+'%')+'</div><div class="book">'+esc(x.head.book)+'</div></div>';
      }).join('');
      const strip=bestMarket&&bestMarket.edge>=0.015
        ? '<div class="market-strip"><span>'+esc(bestMarket.selection)+' <b>'+Number(bestMarket.price).toFixed(2)+'</b></span><span>Value <b>'+fmtEdge(bestMarket.edge)+'</b></span><span>'+esc(bestMarket.book)+'</span></div>'
        : item.model?'<div class="market-strip"><span>Over 2.5 <b>'+pctFmt(item.model.over25)+'</b></span><span>Ambos marcan <b>'+pctFmt(item.model.btts)+'</b></span><span>Córners 9.5 <b>'+pctFmt(item.model.corners95)+'</b></span><span>Tarjetas 4.5 <b>'+pctFmt(item.model.cards45)+'</b></span></div>':'<div class="market-strip"><span>Sin modelo de mercados</span></div>';
      return '<article class="match-card '+(hasValue?'has-value':hasReview?'has-review':'')+'">'
        +'<div class="match-top"><span>'+esc(when)+' · '+esc(league)+'</span>'+badge+'</div>'
        +'<div class="teams"><span>'+esc(ev.home_team)+'</span><span>'+esc(ev.away_team)+'</span></div>'
        +'<div class="ref-label">1X2 solo referencia · no es pick</div><div class="odds-grid">'+oddsBoxes+'</div>'
        +'<div class="match-foot">'+strip+'<button class="analyse-btn" onclick="toggleDetail(this)">Analizar</button></div>'
        +'<div class="match-detail">'+(item.marketPicks?renderMarketValueList(item):'')+bpCouponStrip(item)+(item.autoStats?renderAutoStats(item.autoStats,ev.home_team,ev.away_team):'<div class="autoStatsBox" data-leaguekey="'+esc(leagueKey)+'" data-home="'+esc(ev.home_team)+'" data-away="'+esc(ev.away_team)+'"></div>')+probabilityHtml(ev,lines,ref,leagueKey,delayed)+(ref?'<p class="detail-note">El 1X2 de '+esc(ref.title)+' solo sirve como referencia. Los picks salen de goles, ambos marcan, hándicap, córners y tarjetas.</p>':'')+'</div>'
        +'</article>';
    }).filter(Boolean).join('');
    const homeGreen=document.getElementById('homeGreen'),homeWarn=document.getElementById('homeWarn'),homeMatches=document.getElementById('homeMatches');
    if(homeGreen)homeGreen.textContent=greenCount;
    if(homeWarn)homeWarn.textContent=warnCount;
    if(homeMatches)homeMatches.textContent=analysed.length;
    el.innerHTML='<div class="summary-bar"><span class="pill green">'+greenCount+' value en mercados</span><span class="pill amber">'+warnCount+' para revisar</span><span class="pill">'+checkedCount+' partidos comprobados a fondo</span><span class="pill">'+ordered.length+' partidos</span><span class="pill">'+esc(meta)+'</span></div>'
      +(checkedCount?'':'<div class="empty" style="margin-bottom:12px"><b>Los mercados todavía no están comprobados</b>Pulsa Buscar picks de hoy o abre Analizar en un partido para comprobar todos sus mercados.<br><br><button class="primary" onclick="generateDailyPicks()">Buscar picks de hoy</button></div>')
      +(rows||'<div class="empty"><b>Sin partidos con este perfil</b>Prueba Todos los partidos o limpia los filtros.<br><br><button class="primary" onclick="applyProfile(\'todos\')">Ver todos</button> <button class="ghost" onclick="clearFilters()">Limpiar filtros</button></div>');
    bpRenderExplorerOptions();
    if(document.getElementById('autoAlarms')?.checked)checkAlarms(false);
}

let selectedScanGroup='principales';
function showScreen(name){
  document.querySelectorAll('.screen').forEach(el=>el.classList.toggle('active',el.id==='screen-'+name));
  document.querySelectorAll('[data-nav]').forEach(el=>el.classList.toggle('active',el.dataset.nav===name||(name==='explorador'&&el.dataset.nav==='mas')||(name==='alarmas'&&el.dataset.nav==='mas')));
  window.scrollTo({top:0,behavior:'smooth'});
  if(name==='sistemas'){setTimeout(()=>autoControlPicks(false),250);bpRenderBacktestForm();bpRenderCommunity();}
  if(name==='alarmas'){loadAlerts(false);bpRenderGeneralAlarms();}
  if(name==='explorador')bpRenderExplorerOptions();
  if(name==='mas'){bpRenderSettings();bpRenderProfiles();}
  if(name==='prepartido'||name==='directo'||name==='inicio')bpRenderBars();
}
function go(id){showScreen(['clasificacion','calculadora','conexiones'].includes(id)?'mas':id);}
function setScanGroup(group){selectedScanGroup=group;document.querySelectorAll('#scanSegmented button').forEach(b=>b.classList.toggle('active',b.dataset.scan===group));}
function scanSelected(){scanOdds(selectedScanGroup);}
function startValue(){generateDailyPicks();}
function toggleFilters(){const p=document.getElementById('filterPanel');p.hidden=!p.hidden;}
function openLive(){showScreen('directo');document.getElementById('liveTab')?.classList.add('active');document.getElementById('fixturesTab')?.classList.remove('active');loadLive();}
function openFixtures(){showScreen('directo');document.getElementById('fixturesTab')?.classList.add('active');document.getElementById('liveTab')?.classList.remove('active');loadFixtures();}
function toggleDetail(btn){const d=btn.closest('.match-card')?.querySelector('.match-detail');if(!d)return;d.classList.toggle('open');const open=d.classList.contains('open');btn.textContent=open?'Cerrar':'Analizar';if(open){loadAutoStatsBox(d.querySelector('.autoStatsBox'));if(!d.querySelector('.market-value-list')){const mb=d.querySelector('button[data-league][data-event]');if(mb)loadRealMarkets(mb);}}}
const FILTER_IDS=['filterSearch','filterMinEdge','filterMinProb','filterMinOdds','filterMaxOdds','probMarket','probThreshold','sortBy','onlySpain','showAll'];
function getFilterSettings(){const o={};FILTER_IDS.forEach(id=>{const el=document.getElementById(id);if(el)o[id]=el.type==='checkbox'?el.checked:el.value;});return o;}
function applyFilterSettings(o){FILTER_IDS.forEach(id=>{const el=document.getElementById(id);if(!el||!(id in o))return;if(el.type==='checkbox')el.checked=!!o[id];else el.value=o[id];});toggleSpain();}
function clearFilters(){document.querySelectorAll('#profileChips .chip').forEach(b=>b.classList.remove('active'));applyFilterSettings({filterSearch:'',filterMinEdge:'',filterMinProb:'',filterMinOdds:'',filterMaxOdds:'',probMarket:'',probThreshold:'',sortBy:'score',onlySpain:true,showAll:false});}
function applyProfile(name){
  document.querySelectorAll('#profileChips .chip').forEach(b=>b.classList.toggle('active',b.dataset.profile===name));
  const base={filterSearch:'',filterMinEdge:'',filterMinProb:'',filterMinOdds:'',filterMaxOdds:'',probMarket:'',probThreshold:'',sortBy:'score',onlySpain:true,showAll:false};
  if(name==='value')Object.assign(base,{filterMinEdge:'3'});
  if(name==='todos')Object.assign(base,{onlySpain:false,showAll:true,sortBy:'time'});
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
const LEAGUE_KEY_BY_LABEL={'LaLiga':'soccer_spain_la_liga','Segunda':'soccer_spain_segunda_division','Premier League':'soccer_epl','Championship':'soccer_efl_champ','Serie A':'soccer_italy_serie_a','Bundesliga':'soccer_germany_bundesliga','Ligue 1':'soccer_france_ligue_one','Eredivisie':'soccer_netherlands_eredivisie','Primeira Liga':'soccer_portugal_primeira_liga','Champions League':'soccer_uefa_champs_league','Europa League':'soccer_uefa_europa_league','Conference League':'soccer_uefa_europa_conference_league'};
function pickIdentityKey(p){return [normKey(p&&p.match),normKey(p&&p.selection),String((p&&p.date)||'').slice(0,10)].join('|');}
function isPickTracked(p){const key=pickIdentityKey(p);return loadPicks().some(x=>pickIdentityKey(x)===key);}
function pickHomeAway(p){
  if(p.home&&p.away)return [p.home,p.away];
  const parts=String(p.match||'').split(' - ');
  return parts.length>=2?[parts[0],parts.slice(1).join(' - ')]:['',''];
}
function pickLeagueKey(p){return p.leagueKey||LEAGUE_KEY_BY_LABEL[p.league]||'';}
function pickMarket(p){
  if(p.market)return p.market;
  const sel=String(p.selection||'');
  if(sel.startsWith('Ambos marcan'))return 'Ambos marcan';
  if(sel.startsWith('Hándicap'))return 'Hándicap';
  if(sel.startsWith('Córners'))return 'Córners';
  if(sel.startsWith('Tarjetas'))return 'Tarjetas';
  if(sel.startsWith('Goles'))return 'Goles';
  return 'Otro';
}
function pickPoint(p){
  if(p.point!==null&&p.point!==undefined&&p.point!==''&&isFinite(Number(p.point)))return Number(p.point);
  const m=String(p.selection||'').match(/(Over|Under)\s+([0-9]+(?:\.[0-9]+)?)/i);
  return m?parseFloat(m[2]):null;
}
function savedPickFromDaily(p,stake){
  return {date:p.date||new Date().toISOString(),match:p.match,home:p.home||'',away:p.away||'',league:p.league,leagueKey:p.leagueKey||'',eventId:p.eventId||'',market:p.market||'',marketKey:p.marketKey||'',point:p.point,side:p.side||'',handicapPoint:p.handicapPoint,selection:p.selection,odds:parseFloat(p.price),book:p.book,bookKey:p.bookKey||'',refBook:p.refBook||'',fair:parseFloat(p.calibratedProb??p.fair),edge:parseFloat(p.calibratedEdge??p.edge),marketFair:parseFloat(p.fair),modelProb:parseFloat(p.modelProb),calibratedProb:parseFloat(p.calibratedProb??p.fair),modelQuality:parseFloat(p.modelQuality),status:p.status||'',minPrice:parseFloat(p.minPrice)||'',oddsUpdatedAt:p.updated||'',stake:Math.round(stake*100)/100,result:'pendiente',closing:'',closingFair:'',closingBook:'',closingRefBook:'',closingCapturedAt:'',source:'automático',savedAt:new Date().toISOString()};
}
function registerDailyPicks(dailyPicks){
  if(!dailyPicks||!dailyPicks.length)return 0;
  const picks=loadPicks();let changed=0;
  dailyPicks.forEach(p=>{
    const ex=executionInfo(p);
    if(!(Number(p.calibratedEdge??p.edge)>=0.03&&ex.executableBook&&ex.stakeEuros>0))return;
    const data=savedPickFromDaily(p,ex.stakeEuros);
    const existing=picks.find(x=>pickIdentityKey(x)===pickIdentityKey(data));
    if(existing){
      ['home','away','leagueKey','eventId','market','marketKey','point','side','handicapPoint','bookKey','refBook'].forEach(k=>{if((existing[k]===undefined||existing[k]===''||existing[k]===null)&&data[k]!==undefined&&data[k]!=='')existing[k]=data[k];});
      if(existing.source==='manual')existing.source='manual+automático';
      changed++;
    }else{
      picks.unshift(data);changed++;
    }
  });
  if(changed){localStorage.setItem('valuePicksV10',JSON.stringify(picks));renderPicks();}
  return changed;
}
function savePick(btn){
  const picks=loadPicks();
  const data={date:btn.dataset.date||new Date().toISOString(),match:btn.dataset.match,home:btn.dataset.home||'',away:btn.dataset.away||'',league:btn.dataset.league,leagueKey:btn.dataset.leaguekey||'',eventId:btn.dataset.eventid||'',market:btn.dataset.market||'',marketKey:btn.dataset.marketkey||'',point:btn.dataset.point===''?null:parseFloat(btn.dataset.point),side:btn.dataset.side||'',handicapPoint:btn.dataset.handicap===''?null:parseFloat(btn.dataset.handicap),selection:btn.dataset.selection,odds:parseFloat(btn.dataset.odds),book:btn.dataset.book,bookKey:btn.dataset.bookkey||'',refBook:btn.dataset.refbook||'',fair:parseFloat(btn.dataset.fair),edge:parseFloat(btn.dataset.edge),marketFair:parseFloat(btn.dataset.marketfair),modelProb:parseFloat(btn.dataset.modelprob),calibratedProb:parseFloat(btn.dataset.fair),modelQuality:parseFloat(btn.dataset.modelquality),status:btn.dataset.status||'',minPrice:parseFloat(btn.dataset.minprice)||'',oddsUpdatedAt:btn.dataset.updated||'',stake:parseFloat(btn.dataset.stake)>0?parseFloat(btn.dataset.stake):10,result:'pendiente',closing:'',closingFair:'',closingBook:'',closingRefBook:'',closingCapturedAt:'',source:'manual',savedAt:new Date().toISOString()};
  if(picks.some(p=>pickIdentityKey(p)===pickIdentityKey(data))){btn.textContent='En seguimiento ✓';btn.disabled=true;return;}
  picks.unshift(data);
  storePicks(picks);btn.textContent='En seguimiento ✓';btn.disabled=true;
}
function updatePick(i,field,value){
  const p=loadPicks();if(!p[i])return;
  p[i][field]=(field==='stake'||field==='odds'||field==='closing')?parseFloat(value):value;
  if(field==='result'){p[i].manualResult=true;p[i].autoResult=false;}
  if(field==='closing'){p[i].closingSource='manual';p[i].closingFair='';p[i].closingCapturedAt=new Date().toISOString();}
  storePicks(p);
}
function deletePick(i){const p=loadPicks();p.splice(i,1);storePicks(p);}
function clearPicks(){if(confirm('Borrar todo el registro de picks'))storePicks([]);}
function pickClv(p){
  const odds=parseFloat(p.odds),closingFair=parseFloat(p.closingFair),closing=parseFloat(p.closing);
  if(odds>1&&closingFair>0&&closingFair<1)return odds*closingFair-1;
  if(odds>1&&closing>1)return odds/closing-1;
  return null;
}
function pickProfit(p){
  const stake=parseFloat(p.stake)||0,odds=parseFloat(p.odds)||0;
  if(p.result==='ganada')return stake*(odds-1);
  if(p.result==='media ganada')return stake*(odds-1)/2;
  if(p.result==='media perdida')return -stake/2;
  if(p.result==='perdida')return -stake;
  return 0;
}
function pickStats(rows){
  const out={total:rows.length,settled:0,pending:0,wins:0,losses:0,voids:0,stakeSettled:0,profit:0,clvSum:0,clvN:0,clvPositive:0,oddsSum:0,oddsN:0,edgeSum:0,edgeN:0};
  rows.forEach(p=>{
    const stake=parseFloat(p.stake)||0,odds=parseFloat(p.odds)||0,clv=pickClv(p),edge=parseFloat(p.edge);
    if(odds>1){out.oddsSum+=odds;out.oddsN++;}
    if(isFinite(edge)){out.edgeSum+=edge;out.edgeN++;}
    if(clv!==null){out.clvSum+=clv;out.clvN++;if(clv>0)out.clvPositive++;}
    if(p.result==='ganada'){out.settled++;out.wins++;out.stakeSettled+=stake;out.profit+=pickProfit(p);}
    else if(p.result==='perdida'){out.settled++;out.losses++;out.stakeSettled+=stake;out.profit+=pickProfit(p);}
    else if(p.result==='media ganada'||p.result==='media perdida'){out.settled++;out.stakeSettled+=stake;out.profit+=pickProfit(p);if(p.result==='media ganada')out.wins+=0.5;else out.losses+=0.5;}
    else if(p.result==='nula'){out.settled++;out.voids++;}
    else out.pending++;
  });
  out.hitRate=(out.wins+out.losses)?out.wins/(out.wins+out.losses):null;
  out.yieldPct=out.stakeSettled?out.profit/out.stakeSettled:null;
  out.clvAvg=out.clvN?out.clvSum/out.clvN:null;
  out.clvPositivePct=out.clvN?out.clvPositive/out.clvN:null;
  out.avgOdds=out.oddsN?out.oddsSum/out.oddsN:null;
  out.avgEdge=out.edgeN?out.edgeSum/out.edgeN:null;
  return out;
}
function settlePickWithResult(p,r){
  if(!r||!r.finished)return null;
  const hg=Number(r.homeGoals),ag=Number(r.awayGoals);
  if(!isFinite(hg)||!isFinite(ag))return {pendingReason:'Resultado sin marcador completo'};
  const market=pickMarket(p),point=pickPoint(p),sel=String(p.selection||'');
  const scoreText=hg+'-'+ag;
  const overUnder=value=>{
    if(value===null||value===undefined||!isFinite(Number(value)))return {pendingReason:'Falta el dato de '+market.toLowerCase()+' en la fuente'};
    if(point===null)return {pendingReason:'No se reconoce la línea del pick'};
    const isUnder=/Under/i.test(sel)||p.side==='B';
    const diff=isUnder?point-Number(value):Number(value)-point;
    const result=diff>0.25?'ganada':diff===0.25?'media ganada':diff===0?'nula':diff===-0.25?'media perdida':'perdida';
    return {result,scoreText,detail:market+' '+value+' · línea '+point};
  };
  if(market==='Goles')return overUnder(hg+ag);
  if(market==='Ambos marcan'){
    const yes=hg>0&&ag>0;
    const pickYes=/Sí|Si|Yes/i.test(sel)&&!/No/i.test(sel);
    return {result:(yes===pickYes)?'ganada':'perdida',scoreText,detail:yes?'Ambos marcaron':'No marcaron ambos'};
  }
  if(market==='Córners')return overUnder(r.corners);
  if(market==='Tarjetas')return overUnder(point!==null&&point>10?r.cardsPoints:r.cards);
  if(market==='Hándicap'){
    let handicap=(p.handicapPoint!==null&&p.handicapPoint!==undefined&&p.handicapPoint!=='')?Number(p.handicapPoint):null;
    if(handicap===null){
      const m=sel.match(/([+-][0-9]+(?:\.[0-9]+)?)\s*$/);
      handicap=m?parseFloat(m[1]):null;
    }
    if(handicap===null||!isFinite(handicap))return {pendingReason:'No se reconoce el hándicap'};
    const teams=pickHomeAway(p);
    const isAway=p.side==='B'||(teams[1]&&sel.includes(teams[1]));
    const diff=(isAway?ag-hg:hg-ag)+handicap;
    const result=diff>0.25?'ganada':diff===0.25?'media ganada':diff===0?'nula':diff===-0.25?'media perdida':'perdida';
    return {result,scoreText,detail:'Hándicap '+(handicap>0?'+':'')+handicap};
  }
  return {pendingReason:'Mercado no liquidable automáticamente'};
}
let controlRunning=false;
async function autoControlPicks(manual=false){
  if(controlRunning)return;
  controlRunning=true;
  const btn=document.getElementById('controlBtn');
  if(btn){btn.disabled=true;btn.textContent='Actualizando…';}
  let closingCaptured=0,settled=0,checked=0;
  const notes=[];
  try{
    const picks=loadPicks(),now=Date.now();
    const closingGroups=new Map();
    picks.forEach((p,i)=>{
      if(p.result!=='pendiente'||!p.eventId||!pickLeagueKey(p))return;
      const t=Date.parse(p.date||'');
      if(!isFinite(t))return;
      const mins=(t-now)/60000;
      const last=p.closingCapturedAt?Date.parse(p.closingCapturedAt):0;
      if(mins<=150&&mins>=-20&&(!last||now-last>25*60000)){
        const key=pickLeagueKey(p)+'|'+p.eventId;
        if(!closingGroups.has(key))closingGroups.set(key,[]);
        closingGroups.get(key).push(i);
      }
    });
    for(const [key,indexes] of [...closingGroups.entries()].slice(0,6)){
      const first=picks[indexes[0]];
      try{
        const res=await api('/api/event-markets?full=1&league='+encodeURIComponent(pickLeagueKey(first))+'&event='+encodeURIComponent(first.eventId)+'&fresh=1');
        const analysed=analyseMarketEvent(res.data,{league:first.league,leagueKey:pickLeagueKey(first),ev:res.data,lines:[],model:null});
        indexes.forEach(i=>{
          const p=picks[i];
          const cand=analysed.find(x=>(p.marketKey&&x.marketKey===p.marketKey&&String(x.point)===String(p.point)&&x.side===p.side)||x.selection===p.selection);
          if(!cand)return;
          const offer=(cand.offersSummary||[]).find(o=>o.key===p.bookKey);
          p.closing=offer?offer.price:cand.price;
          p.closingBook=offer?offer.book:cand.book;
          p.closingFair=cand.fair;
          p.closingRefBook=cand.refBook;
          p.closingCapturedAt=new Date().toISOString();
          p.closingApprox=Date.parse(p.date)<now||Date.parse(p.date)-now>60*60000;
          closingCaptured++;
        });
      }catch(e){notes.push('cierre: '+e.message);}
    }
    const settleGroups=new Map();
    picks.forEach((p,i)=>{
      if(p.result!=='pendiente'||p.manualResult)return;
      const t=Date.parse(p.date||'');
      const due=isFinite(t)?now>t+2.25*3600000:String(p.date||'').slice(0,10)<madridDateKey(now);
      if(!due)return;
      const lastCheck=p.lastResultCheckAt?Date.parse(p.lastResultCheckAt):0;
      if(!manual&&lastCheck&&now-lastCheck<30*60000)return;
      const teams=pickHomeAway(p);
      if(!teams[0]||!teams[1])return;
      const key=[pickLeagueKey(p),teams[0],teams[1],String(p.date||'').slice(0,10)].join('|');
      if(!settleGroups.has(key))settleGroups.set(key,[]);
      settleGroups.get(key).push(i);
    });
    for(const indexes of [...settleGroups.values()].slice(0,12)){
      const first=picks[indexes[0]],teams=pickHomeAway(first);
      const needsStats=indexes.some(i=>['Córners','Tarjetas'].includes(pickMarket(picks[i])));
      try{
        const resultDay=isFinite(Date.parse(first.date||''))?madridDateKey(Date.parse(first.date)):String(first.date||'').slice(0,10);
        const q='/api/pick-result?league='+encodeURIComponent(pickLeagueKey(first))+'&home='+encodeURIComponent(teams[0])+'&away='+encodeURIComponent(teams[1])+'&date='+encodeURIComponent(resultDay)+'&stats='+(needsStats?1:0);
        const res=await api(q);
        checked++;
        indexes.forEach(i=>{picks[i].lastResultCheckAt=new Date().toISOString();});
        const r=res.data||{};
        indexes.forEach(i=>{
          const p=picks[i];
          if(!r.found){p.pendingReason='Resultado no encontrado todavía';return;}
          if(!r.finished){p.pendingReason='Partido aún no finalizado en la fuente';return;}
          const outcome=settlePickWithResult(p,r);
          if(outcome&&outcome.result){
            p.result=outcome.result;
            p.score=outcome.scoreText;
            p.resultDetail=outcome.detail||'';
            p.resultSource=r.source||'';
            p.autoResult=true;
            p.settledAt=new Date().toISOString();
            p.pendingReason='';
            settled++;
          }else if(outcome&&outcome.pendingReason){
            p.pendingReason=outcome.pendingReason;
            if(r.homeGoals!==undefined&&r.awayGoals!==undefined)p.score=r.homeGoals+'-'+r.awayGoals;
          }
        });
      }catch(e){notes.push('resultado: '+e.message);}
    }
    localStorage.setItem('valuePicksV10',JSON.stringify(picks));
    let message='';
    if(closingCaptured||settled||checked){
      message='Control actualizado: '+closingCaptured+' cierre(s) capturado(s), '+checked+' partido(s) comprobado(s), '+settled+' pick(s) liquidado(s).';
    }else{
      message='Nada pendiente de actualizar ahora. El cierre se captura si abres la app en las 2,5 horas previas al partido; el resultado se liquida solo tras el final.';
    }
    if(notes.length)message+=' Avisos: '+notes.slice(0,2).join(' · ');
    localStorage.setItem('pickControlLastV17',JSON.stringify({at:new Date().toISOString(),message}));
    renderPicks();
  }catch(e){
    localStorage.setItem('pickControlLastV17',JSON.stringify({at:new Date().toISOString(),message:'No se pudo actualizar el control: '+e.message}));
    renderPicks();
  }finally{
    controlRunning=false;
    if(btn){btn.disabled=false;btn.textContent='Actualizar control';}
  }
}
function breakdownTable(title,picks,keyFn,open=false){
  const groups=new Map();
  picks.forEach(p=>{
    const key=keyFn(p)||'Sin dato';
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(p);
  });
  const rows=[...groups.entries()].map(([name,rows])=>({name,stats:pickStats(rows)}))
    .filter(x=>x.stats.settled||x.stats.clvN)
    .sort((a,b)=>b.stats.settled-a.stats.settled||((b.stats.yieldPct??-9)-(a.stats.yieldPct??-9)));
  if(!rows.length)return '';
  const body=rows.map(x=>{
    const st=x.stats;
    return '<tr><td><b>'+esc(x.name)+'</b></td><td>'+st.settled+'/'+st.total+'</td><td>'+(st.hitRate===null?'—':pctFmt(st.hitRate))+'</td><td class="'+(st.profit>=0?'ok':'bad')+'">'+fmtEuro(st.profit)+'</td><td class="'+((st.yieldPct||0)>=0?'ok':'bad')+'">'+(st.yieldPct===null?'—':fmtSignedPct(st.yieldPct))+'</td><td class="'+((st.clvAvg||0)>=0?'ok':'bad')+'">'+(st.clvAvg===null?'—':fmtSignedPct(st.clvAvg))+'</td></tr>';
  }).join('');
  return '<details class="league-picker" '+(open?'open':'')+'><summary>'+esc(title)+'</summary><div class="table-wrap"><table><tr><th>Grupo</th><th>Liquidados</th><th>Aciertos</th><th>Beneficio</th><th>Yield</th><th>CLV</th></tr>'+body+'</table></div></details>';
}
function profitChart(picks){
  const settled=picks.filter(p=>['ganada','media ganada','media perdida','perdida','nula'].includes(p.result)).slice().sort((a,b)=>String(a.date).localeCompare(String(b.date)));
  if(settled.length<2)return '';
  let acc=0;const values=[0];
  settled.forEach(p=>{acc+=pickProfit(p);values.push(acc);});
  const min=Math.min(...values,0),max=Math.max(...values,0),range=(max-min)||1;
  const points=values.map((v,i)=>{
    const x=10+(i/(values.length-1))*680;
    const y=105-((v-min)/range)*90;
    return x.toFixed(1)+','+y.toFixed(1);
  }).join(' ');
  const zeroY=105-((0-min)/range)*90;
  return '<h3>Evolución del beneficio</h3><svg class="profit-chart" viewBox="0 0 700 120" preserveAspectRatio="none" role="img" aria-label="Evolución del beneficio"><line x1="10" y1="'+zeroY+'" x2="690" y2="'+zeroY+'" stroke="#475569" stroke-width="1"/><polyline points="'+points+'" fill="none" stroke="'+(acc>=0?'#22c55e':'#f87171')+'" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/></svg><div class="muted">Beneficio acumulado: <b>'+fmtEuro(acc)+'</b> en '+settled.length+' picks liquidados.</div>';
}
function controlDiagnosis(picks,st){
  if(!picks.length)return 'Los 3 picks diarios con value se registrarán solos aquí. También puedes guardar picks manualmente.';
  if(st.settled<10)return 'Muestra todavía pequeña: '+st.settled+' picks liquidados. No saques conclusiones hasta tener al menos 30, y mejor 100.';
  const parts=[];
  if(st.clvN>=10)parts.push(st.clvAvg>0?'CLV positivo: normalmente coges mejor cuota que el cierre, buena señal.':'CLV negativo: el cierre suele ser mejor que tu cuota, mala señal aunque haya rachas verdes.');
  if(st.yieldPct!==null)parts.push('Yield actual '+fmtSignedPct(st.yieldPct)+' con '+st.settled+' liquidados.');
  const byMarket=new Map();
  picks.forEach(p=>{const k=pickMarket(p);if(!byMarket.has(k))byMarket.set(k,[]);byMarket.get(k).push(p);});
  const marketRows=[...byMarket.entries()].map(([name,rows])=>({name,stats:pickStats(rows)})).filter(x=>x.stats.settled>=10&&x.stats.yieldPct!==null).sort((a,b)=>b.stats.yieldPct-a.stats.yieldPct);
  if(marketRows.length>=2)parts.push('Mejor mercado con muestra: '+marketRows[0].name+' ('+fmtSignedPct(marketRows[0].stats.yieldPct)+'). Peor: '+marketRows[marketRows.length-1].name+' ('+fmtSignedPct(marketRows[marketRows.length-1].stats.yieldPct)+').');
  return parts.join(' ');
}
function renderPicks(){
  const list=document.getElementById('picksList'),sum=document.getElementById('picksSummary'),control=document.getElementById('pickControl'),breakdown=document.getElementById('picksBreakdown');
  if(!list||!sum)return;
  const picks=loadPicks(),st=pickStats(picks);
  const homePicks=document.getElementById('homePicks');if(homePicks)homePicks.textContent=picks.length;
  let lastControl=null;
  try{lastControl=JSON.parse(localStorage.getItem('pickControlLastV17')||'null');}catch(e){}
  if(control){
    control.innerHTML='<div class="control-box"><b>Control automático V19</b><br>'
      +(lastControl?esc(lastControl.message)+'<br><span class="muted">Última revisión: '+esc(new Date(lastControl.at).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}))+'</span>':'Al abrir la app reviso cierres cercanos y resultados terminados.')
      +'<br><span class="muted">Pendientes: '+st.pending+' · liquidados: '+st.settled+' · con CLV: '+st.clvN+' · los automáticos usan el stake sugerido como seguimiento</span></div>';
  }
  sum.innerHTML='<div class="kpi-grid">'
    +'<div class="kpi"><b>'+picks.length+'</b><span>Picks · '+st.pending+' pendientes</span></div>'
    +'<div class="kpi"><b>'+(st.hitRate===null?'—':pctFmt(st.hitRate))+'</b><span>Aciertos</span></div>'
    +'<div class="kpi '+(st.profit>=0?'green':'amber')+'"><b>'+fmtEuro(st.profit)+'</b><span>Beneficio</span></div>'
    +'<div class="kpi"><b>'+(st.yieldPct===null?'—':fmtSignedPct(st.yieldPct))+'</b><span>Yield</span></div>'
    +'<div class="kpi '+(st.clvAvg!==null&&st.clvAvg>=0?'green':'amber')+'"><b>'+(st.clvAvg===null?'—':fmtSignedPct(st.clvAvg))+'</b><span>CLV medio</span></div>'
    +'<div class="kpi"><b>'+(st.clvPositivePct===null?'—':pctFmt(st.clvPositivePct))+'</b><span>CLV positivo</span></div>'
    +'<div class="kpi"><b>'+(st.avgOdds===null?'—':fmtOdds(st.avgOdds))+'</b><span>Cuota media</span></div>'
    +'<div class="kpi"><b>'+(st.avgEdge===null?'—':fmtSignedPct(st.avgEdge))+'</b><span>Value medio</span></div></div>';
  if(breakdown){
    breakdown.innerHTML='<div class="breakdown"><p class="detail-note">'+esc(controlDiagnosis(picks,st))+'</p>'
      +profitChart(picks)
      +breakdownTable('Rendimiento por mercado',picks,p=>pickMarket(p),true)
      +breakdownTable('Rendimiento por liga',picks,p=>p.league||'Sin liga')
      +breakdownTable('Rendimiento por casa',picks,p=>p.book||'Sin casa')
      +breakdownTable('Rendimiento por estado',picks,p=>p.status||'Sin estado')
      +breakdownTable('Rendimiento por origen',picks,p=>p.source||'manual')
      +'</div>';
  }
  list.innerHTML=picks.length?picks.map((p,i)=>{
    const clv=pickClv(p),profit=pickProfit(p);
    const tags=[
      p.source||'manual',
      p.status||'',
      p.autoResult?'liquidado solo':'',
      p.score?'marcador '+p.score:'',
      p.resultDetail||'',
      p.closing?'cierre '+fmtOdds(parseFloat(p.closing))+(p.closingApprox?' aprox.':'')+(p.closingCapturedAt?' · '+new Date(p.closingCapturedAt).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'}):''):'',
      clv!==null?'CLV '+fmtSignedPct(clv):'',
      ['ganada','media ganada','media perdida','perdida'].includes(p.result)?'beneficio '+fmtEuro(profit):'',
      p.result==='pendiente'&&p.pendingReason?p.pendingReason:''
    ].filter(Boolean).map(x=>'<span class="pick-tag">'+esc(x)+'</span>').join('');
    return '<div class="pick-card"><div class="pick-head"><div><b>'+esc(p.match)+'</b><div class="muted">'+esc(p.league||'')+(p.date?' · '+esc(new Date(p.date).toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})):'')+'</div></div><span class="badge '+(p.result==='ganada'?'value':p.result==='perdida'?'review':'')+'">'+esc(p.result)+'</span></div>'
      +'<div style="margin-top:8px"><b>'+esc(p.selection)+'</b> · cuota '+esc(p.odds)+(p.minPrice?' · mínima '+esc(p.minPrice):'')+' · '+esc(p.book||'')+'</div>'
      +(tags?'<div class="pick-tags">'+tags+'</div>':'')
      +'<div class="pick-controls"><label>Stake €<input type="number" step="0.01" value="'+esc(p.stake)+'" onchange="updatePick('+i+',\'stake\',this.value)"></label><label>Resultado<select onchange="updatePick('+i+',\'result\',this.value)">'+['pendiente','ganada','perdida','nula'].map(r=>'<option '+(p.result===r?'selected':'')+'>'+r+'</option>').join('')+'</select></label><label>Cuota cierre<input type="number" step="0.01" value="'+esc(p.closing||'')+'" onchange="updatePick('+i+',\'closing\',this.value)"></label><button class="danger" onclick="deletePick('+i+')">Borrar</button></div></div>';
  }).join(''):'<div class="empty"><b>Sin picks en seguimiento</b>Los 3 picks diarios con value se guardarán solos. También puedes guardar uno manualmente en Prepartido.</div>';
}
function exportPicks(){
  const rows=[['fecha','partido','liga','mercado','seleccion','cuota','cuota_minima','casa','stake','resultado','cuota_cierre','clv','marcador','origen','estado_pick','prob_mercado','prob_modelo','prob_calibrada','calidad_modelo']].concat(loadPicks().map(p=>{
    const clv=pickClv(p);
    return [p.date,p.match,p.league,pickMarket(p),p.selection,p.odds,p.minPrice||'',p.book,p.stake,p.result,p.closing||'',clv===null?'':(clv*100).toFixed(2)+'%',p.score||'',p.source||'manual',p.status||'',p.marketFair||'',p.modelProb||'',p.calibratedProb||p.fair||'',p.modelQuality||''];
  }));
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
    const header=lines[0]||'';
    if(/marcador|origen/i.test(header)){
      return {date:c[0]||'',match:c[1]||'',league:c[2]||'',market:c[3]||'',selection:c[4]||'',odds:parseFloat(String(c[5]||'').replace(',','.')),minPrice:parseFloat(String(c[6]||'').replace(',','.'))||'',book:c[7]||'',stake:parseFloat(String(c[8]||'10').replace(',','.'))||10,result:(c[9]||'pendiente').toLowerCase(),closing:parseFloat(String(c[10]||'').replace(',','.'))||'',score:c[12]||'',source:c[13]||'manual',status:c[14]||''};
    }
    if(/mercado/i.test(header)){
      return {date:c[0]||'',match:c[1]||'',league:c[2]||'',market:c[3]||'',selection:c[4]||'',odds:parseFloat(String(c[5]||'').replace(',','.')),minPrice:parseFloat(String(c[6]||'').replace(',','.'))||'',book:c[7]||'',stake:parseFloat(String(c[8]||'10').replace(',','.'))||10,result:(c[9]||'pendiente').toLowerCase(),closing:parseFloat(String(c[10]||'').replace(',','.'))||'',source:'manual'};
    }
    return {date:c[0]||'',match:c[1]||'',league:c[2]||'',selection:c[3]||'',odds:parseFloat(String(c[4]||'').replace(',','.')),book:c[5]||'',stake:parseFloat(String(c[6]||'10').replace(',','.'))||10,result:(c[7]||'pendiente').toLowerCase(),closing:parseFloat(String(c[8]||'').replace(',','.'))||'',source:'manual'};
  }).filter(p=>p.match&&p.odds>1);
  storePicks(imported.concat(loadPicks()));alert('Importados '+imported.length+' picks');
}
async function enableNotifications(){
  if(!('Notification' in window)){alert('Este navegador no admite notificaciones');return;}
  const p=await Notification.requestPermission();alert('Notificaciones: '+p);
}

let schedulerData=null,schedulerFormDirty=false,alertPollStarted=false,alertFastTimer=null;
function markSchedulerDirty(){schedulerFormDirty=true;}
function fmtDateTime(value){if(!value)return '—';const d=new Date(value);return isNaN(d)?String(value):d.toLocaleString('es-ES',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});}
function collectSchedulerSettings(){return {enabled:document.getElementById('schedEnabled').checked,times:document.getElementById('schedTimes').value,group:document.getElementById('schedGroup').value,deepLimit:Number(document.getElementById('schedDeep').value),minProb:Number(document.getElementById('schedProb').value),minEdge:Number(document.getElementById('schedEdge').value),maxAlerts:Number(document.getElementById('schedMax').value),quotaGuard:Number(document.getElementById('schedQuota').value),onlySpain:document.getElementById('schedSpain').checked,version:35};}
function fillSchedulerForm(settings){if(schedulerFormDirty||!settings)return;document.getElementById('schedEnabled').checked=!!settings.enabled;document.getElementById('schedTimes').value=(settings.times||[]).join(', ');document.getElementById('schedGroup').value=settings.group||'todo';document.getElementById('schedDeep').value=settings.deepLimit||6;document.getElementById('schedProb').value=settings.minProb||65;document.getElementById('schedEdge').value=settings.minEdge??3;document.getElementById('schedMax').value=settings.maxAlerts||10;document.getElementById('schedQuota').value=settings.quotaGuard||90;document.getElementById('schedSpain').checked=!!settings.onlySpain;}
function renderScheduler(data){
  schedulerData=data;fillSchedulerForm(data.settings);
  const last=data.lastRun,state=document.getElementById('schedulerState');
  if(state)state.innerHTML='<div class="scheduler-state">'
    +'<div><span>Programador</span><b>'+(data.settings.enabled?'Activado':'Pausado')+'</b></div>'
    +'<div><span>Próximo escaneo</span><b>'+(data.running?'En curso':fmtDateTime(data.nextRun))+'</b></div>'
    +'<div><span>Alertas sin leer</span><b>'+data.unread+'</b></div>'
    +'<div><span>Odds API</span><b>'+data.oddsUsage+'/'+data.oddsCap+' · est. máx. '+data.estimatedCreditsNoCache+' sin caché</b></div></div>'
    +(data.running?'<div class="loading">'+esc(data.scanState.message||'Escaneando…')+'</div>':'')
    +(last?'<p class="detail-note">Último: '+fmtDateTime(last.startedAt)+' · '+esc(last.trigger||'')+' · '+esc(last.status||'')+' · '+esc(last.message||'')+'</p>':'<p class="detail-note">Todavía no hay escaneos guardados.</p>')
    +'<p class="detail-note">Telegram: '+(data.telegramConfigured?'<span class="ok">conectado</span>':'sin conectar')+' · Webhook: '+(data.webhookConfigured?'<span class="ok">conectado</span>':'sin conectar')+' · Cron externo: '+(data.cronConfigured?'<span class="ok">preparado</span>':'sin secreto')+'</p>';
  ['alarmBadgeSide','alarmBadgeBottom'].forEach(id=>{const el=document.getElementById(id);if(el){el.hidden=!data.unread;el.textContent=data.unread>9?'9+':data.unread;}});
  const summary=document.getElementById('alertsSummary');if(summary)summary.textContent=data.unread?data.unread+' sin leer':'Sin alertas pendientes';
  const list=document.getElementById('alertsList');
  if(list)list.innerHTML=(data.alerts&&data.alerts.length)?data.alerts.map(a=>'<article class="alert-card '+(a.unread?'unread':'')+'">'
    +'<div class="alert-head"><div><div class="pick-market">'+esc(a.market||'')+' · '+esc(a.status||'')+(a.improved?' · MEJORA':'')+'</div><b>'+esc(a.match||'')+'</b><div class="pick-meta">'+fmtDateTime(a.date)+' · '+esc(a.league||'')+' · alerta '+fmtDateTime(a.createdAt)+'</div></div><span class="badge '+(a.cls==='ok'?'value':'review')+'">'+fmtSignedPct(a.calibratedEdge??a.edge)+'</span></div>'
    +'<div class="pick-selection">'+esc(a.selection||'')+'</div>'
    +'<div class="pick-numbers four"><div><span>Cuota</span><b>'+fmtOdds(a.price)+'</b></div><div><span>Mínima</span><b>'+fmtOdds(a.minPrice)+'</b></div><div><span>Calibrada</span><b>'+pctFmt(a.calibratedProb,1)+'</b></div><div><span>Value</span><b>'+fmtSignedPct(a.calibratedEdge)+'</b></div></div>'
    +'<div class="pick-meta">'+esc(a.book||'')+' · referencia '+esc(a.refBook||'')+' · mercado '+pctFmt(a.fair,1)+' · modelo '+pctFmt(a.modelProb,1)+(a.reason?' · '+esc(a.reason):'')+'</div>'
    +executionHtml(a)+'<div style="margin-top:10px">'+marketPickButton(a,'ghost')+'</div></article>').join('')
    :'<div class="empty"><b>Sin alertas todavía</b>Cuando un escaneo encuentre calibrada y value suficientes, aparecerá aquí.</div>';
  const runs=document.getElementById('scanRunsOut');
  if(runs)runs.innerHTML=(data.runs&&data.runs.length)?data.runs.map(r=>'<div class="run-row"><div><b>'+fmtDateTime(r.startedAt)+' · '+esc(r.trigger||'')+'</b><div class="muted">'+esc(r.group||'')+' · '+r.leagues+' ligas · '+r.events+' partidos · '+r.checked+' a fondo · '+r.alertsNew+' nuevas · '+r.alertsSeen+' conocidas'+(r.detail&&r.detail.oddsCredits!==undefined?' · '+r.detail.oddsCredits+' créditos Odds':'')+'</div><div class="muted">'+esc(r.message||'')+'</div></div><span class="badge '+(r.status==='ok'?'value':r.status==='error'?'review':'')+'">'+esc(r.status||'')+'</span></div>').join('')
    :'<p class="muted">Sin escaneos todavía.</p>';
  if(alertFastTimer)clearTimeout(alertFastTimer);
  if(data.running)alertFastTimer=setTimeout(()=>loadAlerts(true,true),5000);
}
async function loadAlerts(notify=false,silent=false){
  try{
    const data=await api('/api/alerts',{silentAuth:silent});
    const prevMax=Number(localStorage.getItem('lastAlertIdV23')||0);
    const maxId=Math.max(0,...(data.alerts||[]).map(a=>a.alertId||0));
    if(notify&&prevMax){
      const fresh=(data.alerts||[]).filter(a=>a.alertId>prevMax&&a.unread);
      if(fresh.length&&'Notification' in window&&Notification.permission==='granted'){
        new Notification('Value Studio: '+fresh.length+' alerta(s) nueva(s)',{body:fresh[0].match+' · '+fresh[0].selection+' @ '+Number(fresh[0].price).toFixed(2)+' · value '+fmtSignedPct(fresh[0].calibratedEdge)});
      }
    }
    if(maxId)localStorage.setItem('lastAlertIdV23',String(maxId));
    renderScheduler(data);return data;
  }catch(e){
    const state=document.getElementById('schedulerState');if(state)state.innerHTML='<span class="bad">'+esc(e.message)+'</span>';
    return null;
  }
}
async function saveSchedulerSettings(){
  try{const data=await api('/api/alerts/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(collectSchedulerSettings())});schedulerFormDirty=false;renderScheduler(data);alert('Programación guardada. Próximo escaneo: '+fmtDateTime(data.nextRun));}
  catch(e){alert(e.message);}
}
async function runScheduledScanNow(){
  try{const data=await api('/api/alerts/scan-now',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(collectSchedulerSettings())});renderScheduler(data);if(!data.started)alert(data.message||'Ya hay un escaneo en curso');}
  catch(e){alert(e.message);}
}
async function markAlertsRead(){
  try{renderScheduler(await api('/api/alerts/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({all:true})}));}
  catch(e){alert(e.message);}
}
function startAlertPolling(){if(alertPollStarted)return;alertPollStarted=true;loadAlerts(false,true);setInterval(()=>loadAlerts(true,true),60000);}

function checkAlarms(manual=true){
  bpCheckGeneralAlarms(true);
  const out=document.getElementById('alarmsOut');if(!out)return;
  const all=(lastAnalysed||[]).flatMap(item=>item.marketPicks||[]);
  if(!all.length){out.innerHTML='<div class="empty"><b>Primero lanza los 3 picks de hoy</b>Las alarmas miran los mercados principales y todos los mercados OddsDirect modelables con StatsHub. Nunca 1X2.<br><br><button class="primary" onclick="generateDailyPicks()">Buscar picks de hoy</button></div>';return;}
  const minEdge=(parseFloat(document.getElementById('alarmEdge').value)||0)/100;
  const minProb=(parseFloat(document.getElementById('alarmProb').value)||0)/100;
  const hits=all.filter(x=>x.edge>=minEdge&&x.fair>=minProb).sort((a,b)=>b.score-a.score);
  out.innerHTML=hits.length?hits.slice(0,20).map(x=>'<div class="line-detail"><b>'+esc(x.match)+'</b><div class="muted">'+esc(x.league)+' · '+esc(x.market)+'</div><span class="'+x.cls+'">'+esc(x.selection)+' '+Number(x.price).toFixed(2)+' ('+esc(x.book)+') · value '+fmtSignedPct(x.edge)+'</span></div>').join(''):'<div class="empty"><b>Sin alarmas</b>Ningún mercado supera esos filtros.</div>';
  const sig=hits.slice(0,5).map(x=>x.match+x.selection+x.price).join('|');
  if(hits.length&&'Notification' in window&&Notification.permission==='granted'&&(manual||sessionStorage.getItem('lastAlarmSig')!==sig)){
    new Notification('Value en mercados: '+hits.length+' alarmas',{body:hits[0].match+' · '+hits[0].selection+' · value '+fmtSignedPct(hits[0].edge)});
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
  out.innerHTML='<div class="loading">Analizando equipos…</div>';
  try{
    const [hs,as]=await Promise.all([api('/api/team-search?name='+encodeURIComponent(homeName)),api('/api/team-search?name='+encodeURIComponent(awayName))]);
    const home=hs.data.response?.[0]?.team,away=as.data.response?.[0]?.team;
    if(!home||!away){out.innerHTML='<span class="warn">No encontré uno de los equipos. Prueba el nombre en inglés.</span>';return;}
    const [hl,al,h2h]=await Promise.all([api('/api/team-last?team='+home.id),api('/api/team-last?team='+away.id),api('/api/h2h?home='+home.id+'&away='+away.id)]);
    const sh=summarizeTeam(hl.data.response,home.id),sa=summarizeTeam(al.data.response,away.id);
    const meetings=(h2h.data.response||[]).filter(x=>x.goals&&x.goals.home!==null);
    const hw=meetings.filter(x=>x.goals.home>x.goals.away).length,dr=meetings.filter(x=>x.goals.home===x.goals.away).length,aw=meetings.length-hw-dr;
    const over=meetings.filter(x=>x.goals.home+x.goals.away>2.5).length,btts=meetings.filter(x=>x.goals.home>0&&x.goals.away>0).length;
    const teamHtml=(team,s)=>'<div class="stat-card"><b>'+esc(team.name)+'</b><div class="muted">Últimos '+s.n+' partidos</div><div>'+s.w+' ganados · '+s.d+' empates · '+s.l+' perdidos</div><div>Goles: '+s.gf+' a favor · '+s.ga+' en contra</div><div>Over 2.5: <b>'+s.over+'%</b> · Ambos marcan: <b>'+s.btts+'%</b></div><div>Portería a cero: '+s.cs+'% · Sin marcar: '+s.fts+'%</div></div>';
    out.innerHTML='<div class="stat-cards">'+teamHtml(home,sh)+teamHtml(away,sa)+'</div>'
      +'<div class="panel" style="margin:0"><h3>Enfrentamientos directos</h3><div>'+meetings.length+' partidos · local '+hw+' · empate '+dr+' · visitante '+aw+(meetings.length?' · Over 2.5 '+Math.round(over/meetings.length*100)+'% · Ambos marcan '+Math.round(btts/meetings.length*100)+'%':'')+'</div>'
      +meetings.slice(0,10).map(x=>'<div class="muted" style="padding:7px 0;border-bottom:1px solid #22385e">'+esc((x.fixture.date||'').slice(0,10))+' · '+esc(x.teams.home.name)+' <b>'+x.goals.home+'-'+x.goals.away+'</b> '+esc(x.teams.away.name)+'</div>').join('')+'</div>';
    bpLoadExplorer();
    loadStatus(0);
  }catch(e){out.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function toggleSpain(){if(lastAnalysed) renderOdds(lastAnalysed,lastMeta);}
async function loadOdds(force=0){
  const el=document.getElementById('odds');el.innerHTML='<div class="loading">Cargando liga…</div>';
  try{
    const key=document.getElementById('league').value;
    const extra=key.startsWith('extra:');
    const path=extra?('/api/extra-odds?league='+encodeURIComponent(key)+(force?'&force=1':'')):('/api/odds?league='+key+(force?'&force=1':''));
    const res=await api(path);
    lastAnalysed=analyseOdds(res.data||[],leagueLabel(key),extra,key);
    lastMeta=leagueLabel(key)+(extra?' · posible retraso, revisar cuota':'');
    renderOdds(lastAnalysed,lastMeta);
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
let lastScanStats=null;
async function scanOdds(group,options={}){
  const el=document.getElementById('odds');
  let plan=null;
  try{
    const res=await api('/api/scan-plan?group='+encodeURIComponent(group)+'&limit=18');
    plan=res.data||null;
  }catch(e){plan=null;}
  let todo=[],extraKeys=[];
  if(plan&&Array.isArray(plan.selected)){
    dynamicLeagueLabels={};
    plan.selected.forEach(x=>{dynamicLeagueLabels[x.key]=x.label;});
    todo=plan.selected.map(x=>x.key);
    if(plan.extraEnabled&&(group==='todo'||group==='europa')){
      extraKeys=(SCAN_GROUPS[group]||[]).filter(k=>k.startsWith('extra:'));
    }
  }else{
    todo=(SCAN_GROUPS[group]||[]).filter(k=>!k.startsWith('extra:'));
  }
  const keys=todo.concat(extraKeys);
  const analysedByIndex=new Array(keys.length).fill(null).map(()=>[]);
  let errors=0,errorLeagues=[],errorMessages=[],fromCache=0,fromApi=0,completed=0,nextIndex=0;
  let leaguesWithMatches=0,emptyLeagues=0;
  async function worker(){
    while(nextIndex<keys.length){
      const i=nextIndex++,key=keys[i],extra=key.startsWith('extra:');
      try{
        const res=await api(extra?('/api/extra-odds?league='+encodeURIComponent(key)):('/api/odds?window=48&league='+encodeURIComponent(key)));
        if(res.source==='cache'||res.source==='preflight')fromCache++;else fromApi++;
        analysedByIndex[i]=analyseOdds(res.data||[],leagueLabel(key),extra,key);
        if(analysedByIndex[i].length)leaguesWithMatches++;else emptyLeagues++;
      }catch(e){errors++;errorLeagues.push(leagueLabel(key));if(e.message&&!errorMessages.includes(e.message))errorMessages.push(e.message);}
      completed++;
      el.innerHTML='<div class="loading">Buscando value en ligas con partidos en 48 h '+completed+'/'+keys.length+'<br><b>'+esc(leagueLabel(key))+'</b></div>';
    }
  }
  await Promise.all(Array.from({length:Math.min(6,keys.length||1)},()=>worker()));
  const analysed=analysedByIndex.flat();
  analysed.sort((a,b)=>b.maxScore-a.maxScore);
  lastAnalysed=analysed;
  const planErrors=plan?(plan.errorCount||0):0;
  const allErrorLeagues=errorLeagues.concat(plan?(plan.errors||[]):[]).slice(0,8);
  lastScanStats={group,leagues:keys.length,checked:plan?plan.checked:keys.length,
    withEvents:plan?plan.withEvents:leaguesWithMatches,
    noEvents:plan?plan.noEvents:emptyLeagues,
    errors:errors+planErrors,errorLeagues:allErrorLeagues,
    errorMessage:errorMessages[0]||'',
    dynamicChecked:plan?(plan.dynamicChecked||0):0,
    remainingReal:plan?(plan.remainingReal??null):null,
    quotaExhausted:!!(plan&&plan.quotaExhausted),
    skippedQuota:plan?(plan.skippedQuota||0):0,
    extraDisabled:plan?(plan.extraDisabled||0):0,
    events:analysed.length,fromCache,fromApi,
    coverageOk:!!plan&&!planErrors&&!errors&&!(plan.skippedQuota)&&analysed.length>0};
  const parts=[(plan&&plan.quotaExhausted)?'sin créditos Odds API: modo radar':leaguesWithMatches+' ligas con partidos en 48 h'];
  if(plan)parts.push(plan.checked+' ligas activas comprobadas');
  if(plan&&plan.noEvents)parts.push(plan.noEvents+' sin partidos en 48 h');
  if(plan&&plan.skippedQuota)parts.push(plan.skippedQuota+' con partidos fuera por cuota');
  if(lastScanStats.errors)parts.push(lastScanStats.errors+' sin datos'+(allErrorLeagues.length?': '+allErrorLeagues.join(', '):''));
  if(plan)parts.push((plan.dynamicChecked||0)+' ligas nuevas del catálogo');
  if(plan&&plan.remainingReal!==null&&plan.remainingReal!==undefined)parts.push('créditos Odds API restantes '+plan.remainingReal);
  if(errorMessages.length)parts.push('error: '+errorMessages[0].slice(0,180));
  if(plan&&plan.extraDisabled)parts.push(plan.extraDisabled+' extra desactivadas en gratis');
  lastMeta=parts.join(' · ');
  renderOdds(lastAnalysed,lastMeta);
  loadStatus(0);
  return analysed;
}
async function loadStandings(){
  const el=document.getElementById('standings');el.innerHTML='<div class="loading">Cargando clasificación…</div>';
  try{
    const res=await api('/api/standings?code='+document.getElementById('code').value);
    const table=res.data.standings?.[0]?.table||[];
    el.innerHTML='<div style="overflow-x:auto"><table><tr><th>#</th><th>Equipo</th><th>Pts</th><th>G-E-P</th></tr>'+table.map(r=>'<tr><td>'+r.position+'</td><td>'+esc(r.team?.name)+'</td><td><b>'+r.points+'</b></td><td>'+r.won+'-'+r.draw+'-'+r.lost+'</td></tr>').join('')+'</table></div>';
  }catch(e){el.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function calc(){
  const p=parseFloat(document.getElementById('prob').value)/100;
  const o=parseFloat(document.getElementById('price').value);
  const bankInput=parseFloat(document.getElementById('bank').value);
  if(isFinite(bankInput)&&bankInput>0)localStorage.setItem('valueBankV16',String(Math.min(100000,Math.max(10,bankInput))));
  const bank=getBank();
  const edge=p*o-1;
  const kelly=o>1?Math.max(0,(p*o-1)/(o-1)):0;
  const stake=Math.min(bank*0.015,bank*kelly/4);
  const minOdds=p>0&&p<1?minPriceForEdge(p,edge>=0.03?0.02:0.03,false):null;
  document.getElementById('calcOut').innerHTML='Edge: <b>'+fmtSignedPct(edge)+'</b> · cuota mínima: <b>'+fmtOdds(minOdds)+'</b> · stake prudente: <b>'+fmtEuro(stake)+'</b> <span class="muted">(Kelly 1/4 con tope 1,5% del bank)</span>';
}

// --- Suite tipo BetPractice V36 ---
const BP_LEAGUES=[
['soccer_spain_la_liga','LaLiga'],['soccer_spain_segunda_division','Segunda'],['soccer_spain_copa_del_rey','Copa del Rey'],
['soccer_epl','Premier League'],['soccer_efl_champ','Championship'],['soccer_england_league1','League One'],['soccer_england_league2','League Two'],
['soccer_italy_serie_a','Serie A'],['soccer_italy_serie_b','Serie B'],['soccer_germany_bundesliga','Bundesliga'],['soccer_germany_bundesliga2','Bundesliga 2'],
['soccer_france_ligue_one','Ligue 1'],['soccer_france_ligue_two','Ligue 2'],['soccer_netherlands_eredivisie','Eredivisie'],
['soccer_portugal_primeira_liga','Primeira Liga'],['soccer_belgium_first_div','Bélgica'],['soccer_spl','Escocia'],
['soccer_austria_bundesliga','Austria'],['soccer_switzerland_superleague','Suiza'],['soccer_turkey_super_league','Turquía'],
['soccer_greece_super_league','Grecia'],['soccer_poland_ekstraklasa','Polonia'],['soccer_denmark_superliga','Dinamarca'],
['soccer_norway_eliteserien','Noruega'],['soccer_sweden_allsvenskan','Suecia'],['soccer_finland_veikkausliiga','Finlandia'],
['soccer_uefa_champs_league','Champions League'],['soccer_uefa_europa_league','Europa League'],['soccer_uefa_europa_conference_league','Conference League'],
['soccer_usa_mls','MLS'],['soccer_mexico_ligamx','Liga MX'],['soccer_brazil_campeonato','Brasil Serie A'],
['soccer_argentina_primera_division','Argentina'],['soccer_japan_j_league','Japón'],['soccer_korea_kleague1','Corea del Sur'],
['extra:chequia','Chequia extra'],['extra:croacia','Croacia extra'],['extra:serbia','Serbia extra'],['extra:rumania','Rumanía extra']];
const BP_MARKETS=[
['home','Ganador local (1)'],['draw','Empate (X)'],['away','Ganador visitante (2)'],['dc1x','Doble oportunidad 1X'],['dcx2','Doble oportunidad X2'],
['htOver05','Over 0.5 HT'],['htUnder05','Under 0.5 HT'],['htOver15','Over 1.5 HT'],['htUnder15','Under 1.5 HT'],
['over15','Over 1.5 FT'],['under15','Under 1.5 FT'],['over25','Over 2.5 FT'],['under25','Under 2.5 FT'],
['over35','Over 3.5 FT'],['under35','Under 3.5 FT'],['bttsYes','Ambos marcan Sí'],['bttsNo','Ambos marcan No'],
['homeScores','Marca el local'],['awayScores','Marca el visitante'],
['cornersOver95','Córners Over 9.5'],['cornersUnder95','Córners Under 9.5'],
['cardsOver45','Tarjetas Over 4.5'],['cardsUnder45','Tarjetas Under 4.5'],
['handicap','Hándicap (sin cuota real)'],['shots','Tiros (sin cuota real)'],['shotsOn','Tiros a puerta (sin cuota real)']];
const BP_STATS=[
['shots','Tiros totales'],['shotsOn','Tiros a puerta'],['shotsOff','Tiros que no fueron a puerta'],
['shotsBlocked','Tiros bloqueados · sin fuente'],['shotsInside','Tiros dentro del área · sin fuente'],['shotsOutside','Tiros fuera del área · sin fuente'],
['passes','Pases totales'],['passAccuracy','Pases precisos %'],['attacks','Ataques totales · sin fuente'],['dangerousAttacks','Ataques peligrosos · sin fuente'],
['fouls','Faltas'],['offsides','Fueras de juego'],['corners','Córners'],['possession','Posesión %'],
['yellow','Tarjetas amarillas'],['red','Tarjetas rojas'],['cards','Tarjetas totales'],['saves','Paradas'],
['substitutions','Sustituciones · sin fuente'],['goalKicks','Saques de puerta'],['bigChances','Ocasiones de gol'],
['freeKicks','Tiros libres'],['throwIns','Saques de banda'],['ballSafes','Atajos · sin fuente'],
['injuries','Lesiones · sin fuente'],['penalties','Penaltis'],['goalsTotal','Goles totales'],
['goalsConceded','Goles concedidos'],['goalsScored','Goles metidos'],['xg','xG'],['bttsPct','Ambos marcan %'],['over25Pct','Over 2.5 %']];
const BP_STREAKS=[
['win','Victorias'],['draw','Empates'],['lose','Derrotas'],['noWin','Sin ganar'],['noLose','Sin perder'],['noDraw','Sin empatar'],
['under05','Under 0.5 FT'],['under15','Under 1.5 FT'],['under25','Under 2.5 FT'],['under35','Under 3.5 FT'],['under45','Under 4.5 FT'],
['over05','Over 0.5 FT'],['over15','Over 1.5 FT'],['over25','Over 2.5 FT'],['over35','Over 3.5 FT'],['over45','Over 4.5 FT'],
['bttsYes','Ambos marcan Sí'],['bttsNo','Ambos marcan No'],
['htScore00','Marcador HT 0-0'],['htScore11','Marcador HT 1-1'],['htScore22','Marcador HT 2-2'],['htScore10','Marcador HT 1-0'],
['htScore20','Marcador HT 2-0'],['htScore21','Marcador HT 2-1'],['htScore01','Marcador HT 0-1'],['htScore02','Marcador HT 0-2'],['htScore12','Marcador HT 1-2'],
['htWin','Ganando al descanso'],['htDraw','Empate al descanso'],['htLose','Perdiendo al descanso'],
['htUnder05','Under 0.5 HT'],['htUnder15','Under 1.5 HT'],['htUnder25','Under 2.5 HT'],
['htOver05','Over 0.5 HT'],['htOver15','Over 1.5 HT'],['htOver25','Over 2.5 HT'],
['ltn','Derrotas sin marcar'],['fts','Sin marcar gol'],['scores','Marcando gol'],['comeback','Remontadas'],
['csYes','Sin encajar gol'],['csNo','Encajando gol'],['wtnYes','Ganar sin encajar'],['wtnNo','Ganar encajando']];
const BP_BOOKS=['Bet365.es','Betfair','Winamax','888sport','Betsson','William Hill','Betclic','Codere','Sportium','Luckia','Versus','Betway','Kirolbet','Retabet'];
const BP_BOOK_KEYS={'Betfair':'betfair_ex_eu','Winamax':'winamax_es','888sport':'sport888','Betsson':'betsson','William Hill':'williamhill','Betclic':'betclic_es'};
const BP_VENUES=[['casaFuera','Local en casa y visitante fuera'],['todos','Todos los partidos'],
['localCasaVisitanteTodos','Local en casa y visitante todos'],['localTodosVisitanteFuera','Local todos y visitante fuera']];
const BP_SAMPLE_OPTS=[['8','Últimos 8 partidos'],['1','Temporada actual'],['2','Actual + anterior'],['3','3 temporadas'],['5','5 temporadas']];
function bpLabel(list,key){const x=list.find(y=>y[0]===key);return x?x[1]:key;}
function bpDefaultProfiles(){return [
{id:'principal',name:'Principal',cuotaReal:{sample:'1',venue:'casaFuera'},ppp:{venue:'casaFuera'},stats:{sample:'1',venue:'casaFuera'},streaks:{sample:'1',venue:'casaFuera'},
 leagues:[],markets:['over25','bttsYes','cornersOver95','cardsOver45'],favStats:['xg','corners','cards'],favStreaks:['over25','bttsYes','noLose'],books:['Bet365.es','Betfair']},
{id:'ejemplo-manual',name:'Ejemplo del manual · goles',cuotaReal:{sample:'1',venue:'casaFuera'},ppp:{venue:'casaFuera'},stats:{sample:'1',venue:'casaFuera'},streaks:{sample:'1',venue:'casaFuera'},
 leagues:['soccer_spain_la_liga','soccer_france_ligue_one','soccer_germany_bundesliga','soccer_epl'],
 markets:['htOver05','over25','bttsYes'],favStats:['goalsTotal'],favStreaks:['over15'],books:['Bet365.es']},
{id:'muestra-grande',name:'Muestra grande',cuotaReal:{sample:'3',venue:'todos'},ppp:{venue:'todos'},stats:{sample:'2',venue:'todos'},streaks:{sample:'2',venue:'todos'},
 leagues:[],markets:['home','draw','away','over25','under25','bttsYes','bttsNo'],favStats:['goalsTotal','shotsOn','corners'],favStreaks:['win','noLose','over15'],books:['Bet365.es','Betfair','Winamax']},
{id:'solo-espana',name:'Solo España',cuotaReal:{sample:'2',venue:'casaFuera'},ppp:{venue:'casaFuera'},stats:{sample:'1',venue:'casaFuera'},streaks:{sample:'1',venue:'casaFuera'},
 leagues:['soccer_spain_la_liga','soccer_spain_segunda_division'],markets:['over25','bttsYes','cornersOver95'],favStats:['corners','cards','xg'],favStreaks:['bttsYes','csYes','over15'],books:['Bet365.es','Winamax','Codere']}
];}
let bpState=null,bpDraft=null,bpSettings=null;
function bpLoadState(){
  try{bpState=JSON.parse(localStorage.getItem('bpProfilesV36')||'null');}catch(e){bpState=null;}
  if(!bpState||!Array.isArray(bpState.profiles)||!bpState.profiles.length)bpState={activeId:'principal',profiles:bpDefaultProfiles()};
  if(!bpState.profiles.find(p=>p.id===bpState.activeId))bpState.activeId=bpState.profiles[0].id;
  try{bpSettings=JSON.parse(localStorage.getItem('bpSettingsV36')||'null');}catch(e){bpSettings=null;}
  if(!bpSettings)bpSettings={font:'m',oddsFormat:'eu',defaultBook:'S BEST',timezone:'Europe/Madrid',language:'es'};
  return bpState;
}
function bpSaveState(){localStorage.setItem('bpProfilesV36',JSON.stringify(bpState));localStorage.setItem('bpSettingsV36',JSON.stringify(bpSettings));}
function bpActive(){bpLoadState();return bpState.profiles.find(p=>p.id===bpState.activeId)||bpState.profiles[0];}
function bpFormatOdds(x){
  if(x===null||x===undefined||!isFinite(x)||Number(x)<=1)return '—';
  const v=Number(x);bpLoadState();
  if(bpSettings.oddsFormat==='us')return v>=2?('+'+Math.round((v-1)*100)):String(Math.round(-100/(v-1)));
  if(bpSettings.oddsFormat==='uk'){const f=v-1;return f.toFixed(2).replace(/\.?0+$/,'')+'/1';}
  return v.toFixed(2).replace('.',',');
}
function bpSampleLabel(spec){return bpLabel(BP_SAMPLE_OPTS,String(spec));}
function bpVenueLabel(mode){return bpLabel(BP_VENUES,mode);}
function bpProfileSummary(p){
  return 'Cuota real: '+bpSampleLabel(p.cuotaReal.sample)+' · '+bpVenueLabel(p.cuotaReal.venue)
   +' | PPP: '+bpVenueLabel(p.ppp.venue)
   +' | Estadísticas: '+bpSampleLabel(p.stats.sample)+' · '+bpVenueLabel(p.stats.venue)
   +' | Rachas: '+bpSampleLabel(p.streaks.sample)+' · '+bpVenueLabel(p.streaks.venue)
   +' | Ligas: '+(p.leagues.length?p.leagues.map(k=>bpLabel(BP_LEAGUES,k)).join(', '):'todas')
   +' | Mercados: '+p.markets.map(k=>bpLabel(BP_MARKETS,k)).join(', ')
   +' | Casas: '+p.books.join(', ');
}
function bpProfileQuery(customSample){
  const p=bpActive();
  return '&cr_sample='+encodeURIComponent(p.cuotaReal.sample)+'&cr_venue='+encodeURIComponent(p.cuotaReal.venue)
   +'&ppp_venue='+encodeURIComponent(p.ppp.venue)
   +'&st_sample='+encodeURIComponent(p.stats.sample)+'&st_venue='+encodeURIComponent(p.stats.venue)
   +'&rk_sample='+encodeURIComponent(p.streaks.sample)+'&rk_venue='+encodeURIComponent(p.streaks.venue)
   +(customSample?'&custom_sample='+encodeURIComponent(customSample):'');
}
function bpClearModelCache(){
  (lastAnalysed||[]).forEach(item=>{item.autoStats=null;item.model=null;item.strongModel=null;item.marketPicks=undefined;});
}
function bpRenderBars(){
  const p=bpActive();
  const html='<div class="bp-bar"><div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center">'
   +'<div>Perfil activo: <b>'+esc(p.name)+'</b><div class="muted" style="font-size:13px">'+esc(bpProfileSummary(p))+'</div></div>'
   +'<div style="display:flex;gap:8px;flex-wrap:wrap"><select onchange="bpActivateProfile(this.value)">'
   +bpState.profiles.map(x=>'<option value="'+esc(x.id)+'"'+(x.id===p.id?' selected':'')+'>'+(x.id===p.id?'★ ':'')+esc(x.name)+'</option>').join('')
   +'</select><button class="ghost" onclick="showScreen(\'mas\');document.getElementById(\'bpAdminPanel\')?.scrollIntoView({behavior:\'smooth\'})">Administración de cuenta</button></div></div></div>';
  ['bpProfileBar','bpLiveBar'].forEach(id=>{const el=document.getElementById(id);if(el)el.innerHTML=html;});
  const home=document.getElementById('homeProfileBar');if(home)home.innerHTML=html;
}
function bpActivateProfile(id){
  bpLoadState();bpState.activeId=id;bpSaveState();bpDraft=null;bpClearModelCache();
  bpRenderAll();
  if(lastAnalysed)renderOdds(lastAnalysed,lastMeta);
  if(lastFixtures)renderFixtures(lastFixtures,document.getElementById('fixtures'));
}
function bpRenderSettings(){
  const el=document.getElementById('bpSettings');if(!el)return;bpLoadState();
  const books=['S BEST',...BP_BOOKS];
  el.innerHTML='<h4>Ajustes generales</h4><div class="form-grid">'
   +'<div class="field"><label>Tamaño de fuente</label><select id="bpSetFont"><option value="s"'+(bpSettings.font==='s'?' selected':'')+'>Pequeña</option><option value="m"'+(bpSettings.font==='m'?' selected':'')+'>Normal</option><option value="l"'+(bpSettings.font==='l'?' selected':'')+'>Grande</option></select></div>'
   +'<div class="field"><label>Formato de cuota</label><select id="bpSetOdds"><option value="eu"'+(bpSettings.oddsFormat==='eu'?' selected':'')+'>Europeo 1,70</option><option value="us"'+(bpSettings.oddsFormat==='us'?' selected':'')+'>Americano -143</option><option value="uk"'+(bpSettings.oddsFormat==='uk'?' selected':'')+'>Británico 0.7/1</option></select></div>'
   +'<div class="field"><label>Bookie por defecto</label><select id="bpSetBook">'+books.map(b=>'<option'+(bpSettings.defaultBook===b?' selected':'')+'>'+esc(b)+'</option>').join('')+'</select><small class="muted">S BEST muestra la casa favorita con la cuota más alta.</small></div>'
   +'<div class="field"><label>Idioma</label><select id="bpSetLang"><option value="es">Español</option></select></div>'
   +'<div class="field"><label>Huso horario</label><select id="bpSetTz"><option>Europe/Madrid</option><option>Atlantic/Canary</option><option>Europe/London</option></select></div>'
   +'<div class="field"><label>Ubicación</label><input value="España" disabled></div>'
   +'</div><div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px"><button class="primary" onclick="bpSaveSettings()">Guardar ajustes</button>'
   +'<button class="ghost" onclick="showScreen(\'alarmas\')">Cuenta Telegram y alarmas</button>'
   +'<button class="ghost" onclick="enableNotifications()">Permiso notificaciones</button></div>'
   +'<p class="detail-note">Conceptos: cuota 1,70 equivale a 58,8%. Cuota real es la que asigna tu perfil según la muestra. Valor es la diferencia porcentual entre la cuota de la casa y la cuota real. PPP es la media de puntos por partido.</p>';
  const tz=document.getElementById('bpSetTz');if(tz)tz.value=bpSettings.timezone;
}
function bpSaveSettings(){
  bpSettings={font:document.getElementById('bpSetFont').value,oddsFormat:document.getElementById('bpSetOdds').value,
   defaultBook:document.getElementById('bpSetBook').value,language:'es',timezone:document.getElementById('bpSetTz').value};
  bpSaveState();bpApplySettings();bpRenderBars();
  if(lastAnalysed)renderOdds(lastAnalysed,lastMeta);
  alert('Ajustes guardados. Afectan a toda la suite.');
}
function bpApplySettings(){
  bpLoadState();
  document.body.style.fontSize=bpSettings.font==='s'?'15px':bpSettings.font==='l'?'17.5px':'16px';
}
function bpChips(field,list,selected,max){
  return '<div class="bp-chips">'+list.map(([key,label])=>{
    const on=selected.includes(key);
    return '<button type="button" class="bp-chip'+(on?' on':'')+'" onclick="bpToggleDraft(\''+field+'\',\''+key+'\','+(max||0)+')">'+esc(label)+'</button>';
  }).join('')+'</div>';
}
function bpBookChips(selected){
  return '<div class="bp-chips">'+BP_BOOKS.map(b=>{
    const on=selected.includes(b);const feed=b==='Bet365.es'?'radar':BP_BOOK_KEYS[b]?'feed':'sin feed';
    return '<button type="button" class="bp-chip'+(on?' on':'')+'" onclick="bpToggleDraft(\'books\',\''+esc(b)+'\',0)">'+esc(b)+' <small>'+feed+'</small></button>';
  }).join('')+'</div>';
}
function bpToggleDraft(field,value,max){
  if(!bpDraft)return;
  const list=bpDraft[field];const i=list.indexOf(value);
  if(i>=0)list.splice(i,1);
  else{
    if(max&&list.length>=max){alert('Puedes añadir hasta '+max+'. Quita uno antes.');return;}
    list.push(value);
  }
  bpRenderProfiles();
}
function bpSampleBlock(title,field,withSample,help){
  const d=bpDraft[field];
  return '<div class="bp-sample"><h4>'+esc(title)+'</h4><p class="muted" style="font-size:13px">'+esc(help)+'</p><div class="form-grid">'
   +(withSample?'<div class="field"><label>Muestra</label><select onchange="bpDraft.'+field+'.sample=this.value">'
     +BP_SAMPLE_OPTS.map(([v,l])=>'<option value="'+v+'"'+(String(d.sample)===v?' selected':'')+'>'+esc(l)+'</option>').join('')+'</select></div>':'')
   +'<div class="field"><label>Localía</label><select onchange="bpDraft.'+field+'.venue=this.value">'
   +BP_VENUES.map(([v,l])=>'<option value="'+v+'"'+(d.venue===v?' selected':'')+'>'+esc(l)+'</option>').join('')+'</select></div></div></div>';
}
function bpRenderProfiles(){
  const el=document.getElementById('bpProfiles');if(!el)return;bpLoadState();
  const list='<div class="bp-col"><h3>Columna 1 · Tus perfiles</h3>'
   +bpState.profiles.map(p=>'<div class="bp-profile'+(p.id===bpState.activeId?' active':'')+'"><div>'
     +(p.id===bpState.activeId?'<span class="bp-star">★</span> ':'')+'<b>'+esc(p.name)+'</b>'
     +'<div class="muted" style="font-size:12px">'+esc(p.leagues.length?p.leagues.length+' ligas':'Todas las ligas')+' · '+p.markets.length+' mercados</div></div>'
     +'<div style="display:flex;gap:6px;flex-wrap:wrap"><button class="ghost" onclick="bpActivateProfile(\''+p.id+'\')">Activar</button>'
     +'<button class="ghost" onclick="bpEditProfile(\''+p.id+'\')">Editar</button></div></div>').join('')
   +'<button class="primary big-btn" onclick="bpNewProfile()">NEW + Crear perfil</button>'
   +'<p class="detail-note">La estrella marca el perfil activo. Crea un perfil por estrategia: Over 2.5 en Europa, Ambos marcan en Japón, etc.</p></div>';
  let editor='<div class="bp-col"><h3>Columna 2 · Muestras</h3><p class="muted">Pulsa Editar en un perfil o crea uno nuevo para configurar cuota real, PPP, estadísticas y rachas.</p></div>'
   +'<div class="bp-col"><h3>Columna 3 · Ligas, mercados, estadísticas, rachas y casas</h3><p class="muted">Aquí eliges sobre qué quieres trabajar con ese perfil activado.</p></div>';
  if(bpDraft){
    editor='<div class="bp-col"><h3>Columna 2 · Muestras</h3>'
     +'<div class="field"><label>Nombre del perfil</label><input id="bpDraftName" value="'+esc(bpDraft.name)+'" oninput="bpDraft.name=this.value"></div>'
     +bpSampleBlock('a. Perfil de cuota real','cuotaReal',true,'Muestra con la que se calcula tu cuota real y se encuentra valor: últimos 8 partidos, temporada actual, actual y anterior… y si el local cuenta solo como local o todos, igual con el visitante.')
     +bpSampleBlock('b. Perfil de PPP','ppp',false,'Media de puntos por partido de la temporada actual. Elige si cuentan solo los puntos del local como local o también como visitante, y lo mismo con el visitante.')
     +bpSampleBlock('c. Perfil de muestra de estadísticas','stats',true,'Temporadas y localía para calcular la media de tus estadísticas.')
     +bpSampleBlock('d. Perfil de muestra de rachas','streaks',true,'Temporadas y localía para calcular las rachas.')
     +'</div><div class="bp-col"><h3>Columna 3 · Qué quieres ver</h3>'
     +'<h4>a. Ligas favoritas</h4><p class="muted" style="font-size:13px">Se verán por defecto en cada herramienta. Si no añades ninguna, se muestran todas las disponibles. En el cupón puedes añadir otras temporalmente.</p>'
     +bpChips('leagues',BP_LEAGUES,bpDraft.leagues,0)
     +'<h4>b. Mercados favoritos · hasta 7</h4>'+bpChips('markets',BP_MARKETS,bpDraft.markets,7)
     +'<h4>c. Estadísticas favoritas · hasta 3</h4><p class="muted" style="font-size:13px">Se verán en el cupón prepartido y en directo. Las marcadas sin fuente no tienen dato gratuito aquí y saldrán como sin dato.</p>'
     +bpChips('favStats',BP_STATS,bpDraft.favStats,3)
     +'<h4>Rachas favoritas · hasta 3</h4>'+bpChips('favStreaks',BP_STREAKS,bpDraft.favStreaks,3)
     +'<h4>Casas de apuestas favoritas</h4><p class="muted" style="font-size:13px">Se mostrará el valor en todas ellas cuando haya feed. La que se ve por defecto se elige en Ajustes generales.</p>'
     +bpBookChips(bpDraft.books)
     +'<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><button class="primary" onclick="bpSaveProfile(false)">Guardar</button>'
     +'<button class="primary" onclick="bpSaveProfile(true)">Guardar y activar</button>'
     +'<button class="ghost" onclick="bpDuplicateProfile()">Duplicar</button>'
     +'<button class="danger" onclick="bpDeleteProfile()">Borrar</button>'
     +'<button class="ghost" onclick="bpDraft=null;bpRenderProfiles()">Cancelar</button></div></div>';
  }
  el.innerHTML='<div class="bp-cols" style="margin-top:14px">'+list+editor+'</div>';
}
function bpNewProfile(){
  bpDraft={id:'p'+Date.now(),name:'Nuevo perfil',cuotaReal:{sample:'1',venue:'casaFuera'},ppp:{venue:'casaFuera'},
   stats:{sample:'1',venue:'casaFuera'},streaks:{sample:'1',venue:'casaFuera'},leagues:[],markets:['over25','bttsYes'],
   favStats:['goalsTotal'],favStreaks:['over15'],books:['Bet365.es']};
  bpRenderProfiles();
}
function bpEditProfile(id){
  const p=bpState.profiles.find(x=>x.id===id);if(!p)return;
  bpDraft=JSON.parse(JSON.stringify(p));bpRenderProfiles();
}
function bpSaveProfile(activate){
  if(!bpDraft)return;
  bpDraft.name=(document.getElementById('bpDraftName')?.value||bpDraft.name||'Perfil').trim()||'Perfil';
  const i=bpState.profiles.findIndex(p=>p.id===bpDraft.id);
  if(i>=0)bpState.profiles[i]=JSON.parse(JSON.stringify(bpDraft));else bpState.profiles.push(JSON.parse(JSON.stringify(bpDraft)));
  if(activate)bpState.activeId=bpDraft.id;
  bpSaveState();bpClearModelCache();bpRenderAll();
  if(lastAnalysed)renderOdds(lastAnalysed,lastMeta);
  alert('Perfil guardado'+(activate?' y activado':'')+': '+bpDraft.name);
}
function bpDuplicateProfile(){
  if(!bpDraft)return;
  bpDraft=JSON.parse(JSON.stringify(bpDraft));bpDraft.id='p'+Date.now();bpDraft.name+=' copia';bpRenderProfiles();
}
function bpDeleteProfile(){
  if(!bpDraft)return;
  if(bpState.profiles.length<=1){alert('Tiene que quedar al menos un perfil.');return;}
  if(!confirm('Borrar el perfil '+bpDraft.name+'?'))return;
  bpState.profiles=bpState.profiles.filter(p=>p.id!==bpDraft.id);
  if(bpState.activeId===bpDraft.id)bpState.activeId=bpState.profiles[0].id;
  bpDraft=null;bpSaveState();bpClearModelCache();bpRenderAll();
}
function bpStatValue(team,combined,key){
  if(!team)return null;
  const m=(team.statshub&&team.statshub.metrics)||{};
  const mv=(metric,field)=>m[metric]&&m[metric][field]!==undefined?m[metric][field]:null;
  const map={
    goalsTotal:combined&&combined.goals!==undefined?combined.goals:(team.gf!==undefined&&team.ga!==undefined?team.gf+team.ga:null),
    goalsScored:team.gf,goalsConceded:team.ga,corners:team.corners,cards:team.cards,
    yellow:team.yellow_for!==undefined?team.yellow_for:mv('yellow_cards','for'),
    red:team.red_for!==undefined?team.red_for:mv('red_cards','for'),
    shots:team.shots_for!==undefined?team.shots_for:team.shots,
    shotsOn:team.sot_for,
    shotsOff:(team.shots_for!==undefined&&team.sot_for!==undefined&&team.shots_for!==null&&team.sot_for!==null)?team.shots_for-team.sot_for:null,
    fouls:team.fouls_for,possession:team.possession!==undefined?team.possession:mv('possession','for'),
    passes:team.passes_for!==undefined?team.passes_for:mv('passes','for'),
    passAccuracy:team.pass_accuracy!==undefined?team.pass_accuracy:mv('pass_accuracy','for'),
    offsides:team.offsides_for!==undefined?team.offsides_for:mv('offsides','for'),
    saves:team.saves_for!==undefined?team.saves_for:mv('saves','for'),
    goalKicks:team.goal_kicks_for!==undefined?team.goal_kicks_for:mv('goal_kicks','for'),
    bigChances:team.big_chances_for!==undefined?team.big_chances_for:mv('big_chances','for'),
    freeKicks:team.free_kicks_for!==undefined?team.free_kicks_for:mv('free_kicks','for'),
    throwIns:team.throw_ins_for!==undefined?team.throw_ins_for:mv('throw_ins','for'),
    penalties:team.penalties_for!==undefined?team.penalties_for:mv('penalties','for'),
    xg:team.xg_for,bttsPct:team.btts!==undefined?team.btts*100:null,over25Pct:team.over25!==undefined?team.over25*100:null
  };
  const v=map[key];return v===undefined?null:v;
}
function bpCombinedStat(stats,key){
  if(!stats)return null;
  const c=stats.combined||{};
  if(key==='goalsTotal')return c.goals;
  if(key==='corners')return c.corners;
  if(key==='cards')return c.cards;
  if(key==='shots')return c.shots;
  if(key==='shotsOn')return c.shots_on_target;
  if(key==='fouls')return c.fouls;
  const h=bpStatValue(stats.home,c,key),a=bpStatValue(stats.away,c,key);
  const vals=[h,a].filter(v=>v!==null&&v!==undefined&&isFinite(v));
  return vals.length?vals.reduce((x,y)=>x+y,0)/vals.length:null;
}
function bpPickBookOffer(candidates,fallback){
  const list=(candidates||[]).filter(x=>x&&x.price>1);
  if(!list.length)return fallback||null;
  bpLoadState();
  const wantedKey=BP_BOOK_KEYS[bpSettings.defaultBook];
  if(wantedKey){const hit=list.find(x=>x.key===wantedKey);if(hit)return {price:hit.price,book:hit.book,key:hit.key};}
  if(bpSettings.defaultBook==='S BEST'){
    const favKeys=bpActive().books.map(b=>BP_BOOK_KEYS[b]).filter(Boolean);
    const fav=list.filter(x=>favKeys.includes(x.key));
    if(fav.length){const best=fav.slice().sort((a,b)=>b.price-a.price)[0];return {price:best.price,book:best.book,key:best.key};}
  }
  return fallback||{price:list[0].price,book:list[0].book,key:list[0].key};
}
function bpBookPrice(item,marketKey){
  if(!item)return null;
  if(['home','draw','away'].includes(marketKey)){
    const name=marketKey==='home'?item.ev.home_team:marketKey==='away'?item.ev.away_team:'Draw';
    const line=(item.lines||[]).find(x=>x.name===name);
    if(!line)return null;
    const fallback=line.head?{price:line.head.price,book:line.head.book,key:line.head.key}:null;
    return bpPickBookOffer([line.head,line.bestSpain,line.betfair,line.v,line.second],fallback);
  }
  const wanted={over15:['Goles','Over 1.5'],under15:['Goles','Under 1.5'],over25:['Goles','Over 2.5'],under25:['Goles','Under 2.5'],
   over35:['Goles','Over 3.5'],under35:['Goles','Under 3.5'],bttsYes:['Ambos marcan','Sí'],bttsNo:['Ambos marcan','No'],
   cornersOver95:['Córners','Over 9.5'],cornersUnder95:['Córners','Under 9.5'],
   cardsOver45:['Tarjetas','Over 4.5'],cardsUnder45:['Tarjetas','Under 4.5']}[marketKey];
  if(!wanted)return null;
  const pick=(item.marketPicks||[]).find(p=>p.market===wanted[0]&&p.label===wanted[1]);
  if(!pick)return null;
  return bpPickBookOffer(pick.offersSummary,{price:pick.price,book:pick.book,key:pick.bookKey});
}
function bpRealItem(stats,marketKey){return stats&&stats.cuotaReal?stats.cuotaReal[marketKey]||null:null;}
function bpValuePct(item,marketKey){
  const real=bpRealItem(item&&item.autoStats,marketKey);const book=bpBookPrice(item,marketKey);
  return real&&book&&real.odds?(book.price/real.odds-1)*100:null;
}
function bpCouponStrip(item){
  const p=bpActive();const s=item.autoStats;
  if(!s||!s.supported)return '<div class="bp-strip"><span>Perfil '+esc(p.name)+': pulsa Cargar cuota real del cupón o Analizar mercados</span></div>';
  const parts=[];
  if(s.home&&s.home.ppp)parts.push('PPP local <b>'+Number(s.home.ppp.ppp).toFixed(2)+'</b> ('+s.home.ppp.n+')');
  if(s.away&&s.away.ppp)parts.push('PPP visitante <b>'+Number(s.away.ppp.ppp).toFixed(2)+'</b> ('+s.away.ppp.n+')');
  p.favStats.forEach(key=>{
    const v=bpCombinedStat(s,key);
    parts.push(esc(bpLabel(BP_STATS,key).replace(' · sin fuente',''))+' <b>'+(v===null||v===undefined?'sin dato':Number(v).toFixed(2))+'</b>');
  });
  p.favStreaks.forEach(key=>{
    const h=s.home&&s.home.streaks?s.home.streaks[key]:null;
    const a=s.away&&s.away.streaks?s.away.streaks[key]:null;
    parts.push('Racha '+esc(bpLabel(BP_STREAKS,key))+' <b>'+(h??'—')+' / '+(a??'—')+'</b>');
  });
  p.markets.forEach(key=>{
    const real=bpRealItem(s,key);const book=bpBookPrice(item,key);const val=bpValuePct(item,key);
    if(!real){parts.push(esc(bpLabel(BP_MARKETS,key))+' <b>sin cuota real</b>');return;}
    parts.push(esc(bpLabel(BP_MARKETS,key))+' real <b>'+bpFormatOdds(real.odds)+'</b>'
      +(book?' · casa '+bpFormatOdds(book.price)+' '+esc(book.book):'')
      +(val!==null?' · <span class="'+(val>=0?'bp-pos':'bp-neg')+'">valor '+(val>=0?'+':'')+val.toFixed(1)+'%</span>':''));
  });
  const sample=s.home&&s.home.sample?s.home.sample.cuotaRealN:null;
  const sampleA=s.away&&s.away.sample?s.away.sample.cuotaRealN:null;
  if(sample!==null)parts.push('Muestra cuota real <b>'+sample+' / '+sampleA+'</b>');
  return '<div class="bp-strip">'+parts.map(x=>'<span>'+x+'</span>').join('')+'</div>'
   +'<div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap"><button class="ghost" onclick="bpToggleHistory(this)">Histórico de la muestra</button>'
   +'<button class="ghost" onclick="bpOpenExplorerFromItem(\''+esc(String(item.ev.id))+'\')">Abrir en Explorador</button>'
   +'<button class="ghost" onclick="bpAlarmForMatch(\''+esc(String(item.ev.id))+'\')">🔔 Alarma de este partido</button></div>'
   +'<div class="bp-history" hidden>'+bpHistoryHtml(item)+'</div>';
}
function bpHistoryHtml(item){
  const s=item.autoStats;if(!s)return '';
  const side=(title,rows)=>'<div><b>'+esc(title)+'</b>'+((rows||[]).map(r=>'<div class="muted" style="padding:4px 0;border-bottom:1px solid #22385e">'
    +esc(String(r.date).slice(0,10))+' · '+(r.side==='home'?'casa':'fuera')+' vs '+esc(r.opponent)+' <b>'+r.gf+'-'+r.ga+'</b>'
    +(r.ht_gf!==null&&r.ht_gf!==undefined?' (HT '+r.ht_gf+'-'+r.ht_ga+')':'')+'</div>').join('')||'<div class="muted">Sin partidos</div>')+'</div>';
  return '<div class="auto-grid" style="margin-top:10px">'+side(item.ev.home_team,s.home&&s.home.history)+side(item.ev.away_team,s.away&&s.away.history)+'</div>'
   +'<p class="detail-note">Histórico con el que se calcula la cuota real del perfil activo. El total de partidos se corresponde con la muestra elegida.</p>';
}
function bpToggleHistory(btn){
  const box=btn.parentElement.parentElement.querySelector('.bp-history');
  if(box)box.hidden=!box.hidden;
}
async function bpLoadCoupon(){
  const state=document.getElementById('bpCouponState');
  if(!lastAnalysed||!lastAnalysed.length){if(state)state.textContent='Primero busca partidos en Prepartido.';return;}
  const p=bpActive();
  const onlyFav=document.getElementById('bpOnlyFavLeagues')?.checked;
  let items=lastAnalysed.filter(item=>!onlyFav||!p.leagues.length||p.leagues.includes(item.leagueKey));
  items=items.slice(0,24);
  let done=0;
  for(const item of items){
    if(state)state.textContent='Cargando cuota real, PPP, estadísticas y rachas '+(done+1)+'/'+items.length+': '+item.ev.home_team+' - '+item.ev.away_team;
    try{await loadModelInputs(item);}catch(e){}
    done++;
  }
  if(state)state.textContent='Cupón cargado con el perfil '+p.name+': '+done+' partidos. Ya puedes filtrar por cuota real, valor, PPP, muestra, estadística y racha.';
  renderOdds(lastAnalysed,lastMeta);
  bpCheckGeneralAlarms(false);
}
function bpNum(id){const v=parseFloat(document.getElementById(id)?.value);return isFinite(v)?v:null;}
function bpFiltersActive(){
  return ['bpRealMin','bpRealMax','bpBookMin','bpValueMin','bpPppHomeMin','bpPppAwayMax','bpSampleMin','bpStatMin','bpStreakMin']
    .some(id=>bpNum(id)!==null);
}
function bpItemPass(item){
  const p=bpActive();
  const onlyFav=document.getElementById('bpOnlyFavLeagues')?.checked;
  if(onlyFav&&p.leagues.length&&!p.leagues.includes(item.leagueKey))return false;
  const day=document.getElementById('bpDay')?.value;
  if(day!==''&&day!==null&&day!==undefined){
    const target=new Date();target.setDate(target.getDate()+Number(day));
    if(madridDateKey(item.ev.commence_time)!==madridDateKey(target))return false;
  }
  if(!bpFiltersActive())return true;
  const s=item.autoStats;
  if(!s||!s.supported)return false;
  const market=document.getElementById('bpFilterMarket')?.value||p.markets[0]||'over25';
  const real=bpRealItem(s,market);const book=bpBookPrice(item,market);const val=bpValuePct(item,market);
  const realMin=bpNum('bpRealMin'),realMax=bpNum('bpRealMax'),bookMin=bpNum('bpBookMin'),valueMin=bpNum('bpValueMin');
  if(realMin!==null&&(!real||real.odds<realMin))return false;
  if(realMax!==null&&(!real||real.odds>realMax))return false;
  if(bookMin!==null&&(!book||book.price<bookMin))return false;
  if(valueMin!==null&&(val===null||val<valueMin))return false;
  const pppHomeMin=bpNum('bpPppHomeMin'),pppAwayMax=bpNum('bpPppAwayMax');
  if(pppHomeMin!==null&&(!s.home.ppp||s.home.ppp.ppp<pppHomeMin))return false;
  if(pppAwayMax!==null&&(!s.away.ppp||s.away.ppp.ppp>pppAwayMax))return false;
  const sampleMin=bpNum('bpSampleMin');
  if(sampleMin!==null){
    const n=Math.min(s.home.sample?.cuotaRealN||0,s.away.sample?.cuotaRealN||0);
    if(n<sampleMin)return false;
  }
  const statMin=bpNum('bpStatMin');
  if(statMin!==null){
    const v=p.favStats.length?bpCombinedStat(s,p.favStats[0]):null;
    if(v===null||v===undefined||v<statMin)return false;
  }
  const streakMin=bpNum('bpStreakMin');
  if(streakMin!==null){
    const key=p.favStreaks[0];
    const best=Math.max(s.home.streaks?.[key]||0,s.away.streaks?.[key]||0);
    if(!key||best<streakMin)return false;
  }
  return true;
}
function bpSortItems(items){
  const mode=document.getElementById('bpSort')?.value||'';
  const copy=items.slice();
  if(mode==='time')copy.sort((a,b)=>Date.parse(a.ev.commence_time)-Date.parse(b.ev.commence_time));
  else if(mode==='league')copy.sort((a,b)=>String(a.league).localeCompare(String(b.league))||Date.parse(a.ev.commence_time)-Date.parse(b.ev.commence_time));
  else if(mode==='pppHome')copy.sort((a,b)=>((b.autoStats?.home?.ppp?.ppp)||-1)-((a.autoStats?.home?.ppp?.ppp)||-1));
  else if(mode==='pppAway')copy.sort((a,b)=>((b.autoStats?.away?.ppp?.ppp)||-1)-((a.autoStats?.away?.ppp?.ppp)||-1));
  else if(mode==='bpValue'){
    const market=document.getElementById('bpFilterMarket')?.value||bpActive().markets[0];
    copy.sort((a,b)=>((bpValuePct(b,market))??-999)-((bpValuePct(a,market))??-999));
  }
  return copy;
}
function bpApplyFilters(){if(lastAnalysed)renderOdds(lastAnalysed,lastMeta);}
function bpClearFilters(){
  ['bpRealMin','bpRealMax','bpBookMin','bpValueMin','bpPppHomeMin','bpPppAwayMax','bpSampleMin','bpStatMin','bpStreakMin']
   .forEach(id=>{const el=document.getElementById(id);if(el)el.value='';});
  bpApplyFilters();
}
function bpPresets(){try{return JSON.parse(localStorage.getItem('bpPresetsV36')||'[]');}catch(e){return[];}}
function bpRenderPresets(){
  const sel=document.getElementById('bpPresetSelect');if(!sel)return;
  const expert={name:'Experto · ejemplo del manual',values:{bpFilterMarket:'htOver05',bpRealMax:'2.00',bpBookMin:'',bpSampleMin:'10',bpStreakMin:'1'}};
  const all=[expert,...bpPresets()];
  sel.innerHTML='<option value="">Añadir un preset…</option>'+all.map((x,i)=>'<option value="'+i+'">'+esc(x.name)+'</option>').join('');
  sel.dataset.presets=JSON.stringify(all);
}
function bpSavePreset(){
  const name=prompt('Nombre del preset');if(!name)return;
  const ids=['bpDay','bpSort','bpFilterMarket','bpRealMin','bpRealMax','bpBookMin','bpValueMin','bpPppHomeMin','bpPppAwayMax','bpSampleMin','bpStatMin','bpStreakMin'];
  const values={};ids.forEach(id=>values[id]=document.getElementById(id)?.value||'');
  const presets=bpPresets();presets.push({name,values});
  localStorage.setItem('bpPresetsV36',JSON.stringify(presets));bpRenderPresets();
  alert('Preset guardado. Se aplicará sobre el perfil activo.');
}
function bpLoadPreset(index){
  if(index==='')return;
  const sel=document.getElementById('bpPresetSelect');
  const all=JSON.parse(sel.dataset.presets||'[]');const preset=all[Number(index)];if(!preset)return;
  Object.entries(preset.values||{}).forEach(([id,value])=>{const el=document.getElementById(id);if(el)el.value=value;});
  bpApplyFilters();
}

// --- Explorador, Backtesting, Alarmas generales, Directo, Comunidad ---
let bpExplorerItem=null,bpExplorerStats=null,bpExplorerTabName='market';
function bpRenderExplorerOptions(){
  const sel=document.getElementById('bpExplorerMatch');if(!sel)return;
  const items=lastAnalysed||[];
  sel.innerHTML='<option value="">Elige partido del cupón…</option>'+items.slice(0,80).map((item,i)=>
   '<option value="'+i+'">'+esc(item.league)+' · '+esc(item.ev.home_team)+' - '+esc(item.ev.away_team)+'</option>').join('');
  const league=document.getElementById('bpExplorerLeague');
  if(league&&!league.options.length)league.innerHTML=BP_LEAGUES.map(([k,l])=>'<option value="'+k+'">'+esc(l)+'</option>').join('');
}
function bpExplorerFromCoupon(){
  const sel=document.getElementById('bpExplorerMatch');const item=(lastAnalysed||[])[Number(sel.value)];
  if(!item)return;
  bpExplorerItem=item;
  document.getElementById('h2hHome').value=item.ev.home_team;
  document.getElementById('h2hAway').value=item.ev.away_team;
  const league=document.getElementById('bpExplorerLeague');if(league)league.value=item.leagueKey;
}
function bpOpenExplorerFromItem(eventId){
  const item=(lastAnalysed||[]).find(x=>String(x.ev.id)===String(eventId));
  if(item){bpExplorerItem=item;document.getElementById('h2hHome').value=item.ev.home_team;document.getElementById('h2hAway').value=item.ev.away_team;
   const league=document.getElementById('bpExplorerLeague');if(league)league.value=item.leagueKey;}
  showScreen('explorador');bpLoadExplorer();
}
function bpExplorerTab(name){
  bpExplorerTabName=name;
  document.querySelectorAll('[data-bptab]').forEach(b=>b.classList.toggle('on',b.dataset.bptab===name));
  bpRenderExplorer();
}
async function bpLoadExplorer(){
  const out=document.getElementById('bpExplorerOut');
  const home=document.getElementById('h2hHome').value.trim(),away=document.getElementById('h2hAway').value.trim();
  const league=document.getElementById('bpExplorerLeague')?.value||(bpExplorerItem&&bpExplorerItem.leagueKey)||'soccer_spain_la_liga';
  if(home.length<3||away.length<3){out.innerHTML='<span class="warn">Escribe los dos equipos o elige un partido del cupón.</span>';return;}
  out.innerHTML='<div class="loading">Cargando cuota real, año actual, H2H y cuota personalizada…</div>';
  try{
    const custom=document.getElementById('bpCustomSample')?.value||'2';
    const res=await api('/api/auto-stats?league='+encodeURIComponent(league)+'&home='+encodeURIComponent(home)
      +'&away='+encodeURIComponent(away)+bpProfileQuery(custom));
    bpExplorerStats=res.data;
    if(bpExplorerItem&&bpExplorerItem.ev.home_team===home)bpExplorerItem.autoStats=res.data;
    bpRenderExplorer();
  }catch(e){out.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function bpLambdaFromOver25(p){
  if(!p||p<=0.02||p>=0.98)return 2.65;
  let lo=0.2,hi=6;
  for(let i=0;i<40;i++){const mid=(lo+hi)/2;if(poissonOver(mid,2.5)<p)lo=mid;else hi=mid;}
  return (lo+hi)/2;
}
function bpScenario(){
  const minute=Math.max(0,Math.min(90,parseFloat(document.getElementById('bpScenarioMinute')?.value)||0));
  const score=(document.getElementById('bpScenarioScore')?.value||'0-0').split('-').map(x=>parseInt(x)||0);
  return {minute,home:score[0]||0,away:score[1]||0};
}
function bpRenderExplorer(){
  const out=document.getElementById('bpExplorerOut');if(!out)return;
  const s=bpExplorerStats;
  if(!s){return;}
  if(!s.supported){out.innerHTML='<div class="empty"><b>Sin muestra en esta liga</b>'+esc(s.note||'Prueba otra liga o el nombre exacto de los equipos.')+'</div>';return;}
  const p=bpActive();const home=document.getElementById('h2hHome').value,away=document.getElementById('h2hAway').value;
  const head='<h3>'+esc(home)+' - '+esc(away)+'</h3><p class="muted">Perfil '+esc(p.name)+' · '+esc(bpProfileSummary(p))+'</p>'
   +'<div class="bp-mini"><div><span>PPP local</span><b>'+(s.home.ppp?Number(s.home.ppp.ppp).toFixed(2):'—')+'</b></div>'
   +'<div><span>PPP visitante</span><b>'+(s.away.ppp?Number(s.away.ppp.ppp).toFixed(2):'—')+'</b></div>'
   +'<div><span>Muestra cuota real</span><b>'+(s.home.sample?.cuotaRealN??'—')+' / '+(s.away.sample?.cuotaRealN??'—')+'</b></div>'
   +'<div><span>Goles combinados</span><b>'+(s.combined?.goals?Number(s.combined.goals).toFixed(2):'—')+'</b></div></div>';
  if(bpExplorerTabName==='nextgoal'){out.innerHTML=head+bpNextGoalHtml(s);bpDrawNextGoal(s);return;}
  if(bpExplorerTabName==='h2h'){out.innerHTML=head+bpH2HHtml(s,home,away);return;}
  const rows=p.markets.map(key=>{
    const real=bpRealItem(s,key);
    const year=s.cuotaRealYear?s.cuotaRealYear[key]:null;
    const h2h=s.cuotaH2H?s.cuotaH2H[key]:null;
    const custom=s.cuotaRealCustom?s.cuotaRealCustom[key]:null;
    const book=bpExplorerItem?bpBookPrice(bpExplorerItem,key):null;
    const val=real&&book?(book.price/real.odds-1)*100:null;
    const cell=x=>x?bpFormatOdds(x.odds)+' <small class="muted">'+pctFmt(x.p,0)+'</small>':'—';
    return '<tr><td><b>'+esc(bpLabel(BP_MARKETS,key))+'</b></td><td>'+cell(real)+'</td>'
     +'<td>'+(book?bpFormatOdds(book.price)+'<div class="muted" style="font-size:12px">'+esc(book.book)+'</div>':'sin cargar')+'</td>'
     +'<td class="'+(val===null?'':val>=0?'bp-pos':'bp-neg')+'">'+(val===null?'—':(val>=0?'+':'')+val.toFixed(1)+'%')+'</td>'
     +'<td>'+cell(year)+'</td><td>'+cell(h2h)+'</td><td>'+cell(custom)+'</td></tr>';
  }).join('');
  const sc=bpScenario();
  const lambda=bpLambdaFromOver25(bpRealItem(s,'over25')?.p);
  const remaining=lambda*Math.max(0,90-sc.minute)/90;
  const goalsNow=sc.home+sc.away;
  const probMore=1-Math.exp(-remaining);
  const probOver25=poissonOver(remaining,2.5-goalsNow);
  const probOver15=poissonOver(remaining,1.5-goalsNow);
  out.innerHTML=head
   +'<div style="overflow-x:auto"><table class="bp-table"><tr><th>Mercado favorito</th><th>Cuota real</th><th>Cuota casa</th><th>Valor</th><th>Año actual</th><th>Enfrentamientos directos</th><th>Personalizada</th></tr>'+rows+'</table></div>'
   +'<p class="detail-note">Cuota real: muestra del perfil. Año actual: temporada actual casa/fuera. Directos: solo cuando el local era local y el visitante visitante, dentro de la muestra personalizada. Personalizada: temporadas elegidas arriba.</p>'
   +'<h4>Escenario '+sc.home+'-'+sc.away+' en el minuto '+sc.minute+'</h4>'
   +'<div class="bp-mini"><div><span>Otro gol hasta el final</span><b>'+pctFmt(probMore,0)+'</b></div>'
   +'<div><span>Over 1.5 final</span><b>'+pctFmt(probOver15,0)+'</b></div>'
   +'<div><span>Over 2.5 final</span><b>'+pctFmt(probOver25,0)+'</b></div>'
   +'<div><span>Ritmo goles muestra</span><b>'+lambda.toFixed(2)+'</b></div></div>'
   +'<h4>Gráfica: probabilidad de otro gol según el minuto</h4><canvas id="bpGraph" class="bp-canvas" width="900" height="360"></canvas>'
   +'<div style="margin-top:10px"><button class="ghost" onclick="bpRenderExplorer()">Recalcular escenario</button></div>';
  bpDrawGraph(lambda);
}
function bpDrawGraph(lambda){
  const canvas=document.getElementById('bpGraph');if(!canvas)return;
  const ctx=canvas.getContext('2d');const W=canvas.width,H=canvas.height;
  ctx.clearRect(0,0,W,H);ctx.strokeStyle='#2b4166';ctx.lineWidth=2;
  ctx.beginPath();ctx.moveTo(60,20);ctx.lineTo(60,H-50);ctx.lineTo(W-20,H-50);ctx.stroke();
  ctx.strokeStyle='#22c55e';ctx.lineWidth=4;ctx.beginPath();
  for(let minute=0;minute<=90;minute+=2){
    const p=1-Math.exp(-lambda*(90-minute)/90);
    const x=60+(W-90)*minute/90,y=20+(H-80)*(1-p);
    if(minute===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
  }
  ctx.stroke();ctx.fillStyle='#cbd8ec';ctx.font='24px sans-serif';
  ctx.fillText('0\'',55,H-15);ctx.fillText('45\'',W/2,H-15);ctx.fillText('90\'',W-70,H-15);ctx.fillText('100%',5,35);
}
function bpNextGoalRows(s){
  const sc=bpScenario();const mode=document.getElementById('bpNextGoalMode')?.value||'fijo';
  const lambda=bpLambdaFromOver25(bpRealItem(s,'over25')?.p);
  const rows=[];
  if(mode==='dinamico'){
    [[sc.minute,Math.min(90,sc.minute+15)],[sc.minute,Math.min(90,sc.minute+30)],[sc.minute,90]].forEach(([a,b])=>{
      if(b>a)rows.push({label:a+'-'+b+' (desde ahora)',p:1-Math.exp(-lambda*(b-a)/90)});
    });
  }else{
    for(let start=Math.floor(sc.minute/15)*15;start<90;start+=15){
      const a=Math.max(start,sc.minute),b=Math.min(90,start+15);
      if(b>a)rows.push({label:a+'-'+b,p:1-Math.exp(-lambda*(b-a)/90),
        noGoal:Math.exp(-lambda*(b-a)/90)});
    }
  }
  return {rows,lambda,sc,mode};
}
function bpNextGoalHtml(s){
  const {rows,lambda,sc,mode}=bpNextGoalRows(s);
  return '<h4>NextGoal · modo '+esc(mode)+' · escenario '+sc.home+'-'+sc.away+' minuto '+sc.minute+'</h4>'
   +'<table class="bp-table"><tr><th>Tramo</th><th>Al menos un gol</th><th>Sin gol</th><th>Cuota real gol</th></tr>'
   +rows.map(r=>'<tr><td><b>'+esc(r.label)+'</b></td><td>'+pctFmt(r.p,1)+'</td><td>'+pctFmt(1-r.p,1)+'</td><td>'+bpFormatOdds(1/r.p)+'</td></tr>').join('')
   +'</table><canvas id="bpNextCanvas" class="bp-canvas" width="900" height="360" style="margin-top:12px"></canvas>'
   +'<p class="detail-note">Estimado con el ritmo de goles de la muestra del perfil ('+lambda.toFixed(2)+' goles por partido). Nuestra fuente gratuita no trae el minuto histórico de cada gol, así que no es el conteo minuto a minuto de BetPractice.</p>'
   +'<button class="ghost" onclick="bpRenderExplorer()">Recalcular tramos</button>';
}
function bpDrawNextGoal(s){
  const canvas=document.getElementById('bpNextCanvas');if(!canvas)return;
  const {rows}=bpNextGoalRows(s);const ctx=canvas.getContext('2d');const W=canvas.width,H=canvas.height;
  ctx.clearRect(0,0,W,H);
  const bw=(W-100)/Math.max(1,rows.length);
  rows.forEach((r,i)=>{
    const h=(H-90)*r.p,x=60+i*bw+10,y=H-60-h;
    ctx.fillStyle='#16a34a';ctx.fillRect(x,y,bw-20,h);
    ctx.fillStyle='#e2e8f0';ctx.font='22px sans-serif';
    ctx.fillText(Math.round(r.p*100)+'%',x+8,y-10);ctx.fillText(r.label.split(' ')[0],x+4,H-25);
  });
}
function bpH2HHtml(s,home,away){
  const pct=(team,key)=>{const x=team&&team.cuotaRealTeam?team.cuotaRealTeam[key]:null;return x?pctFmt(x.raw,0):'—';};
  const lines=[['over05','Over 0.5 FT'],['under05','Under 0.5 FT'],['over15','Over 1.5 FT'],['under15','Under 1.5 FT'],
   ['over25','Over 2.5 FT'],['under25','Under 2.5 FT'],['over35','Over 3.5 FT'],['under35','Under 3.5 FT'],
   ['over45','Over 4.5 FT'],['under45','Under 4.5 FT'],['bttsYes','Ambos marcan Sí FT'],
   ['htOver05','Over 0.5 HT'],['htUnder05','Under 0.5 HT'],['htOver15','Over 1.5 HT'],['htUnder15','Under 1.5 HT'],
   ['htOver25','Over 2.5 HT'],['htUnder25','Under 2.5 HT']];
  const indiv=(team,name)=>'<div class="stat-card"><b>'+esc(name)+'</b>'
   +'<div>Victorias: '+pct(team,'win')+' · Empates: '+pct(team,'draw')+' · Derrotas: '+pct(team,'lose')+'</div>'
   +'<div>Media goles: '+(team.gf!==undefined?Number(team.gf).toFixed(2):'—')+' metidos · '+(team.ga!==undefined?Number(team.ga).toFixed(2):'—')+' encajados</div>'
   +'<div>Ambos marcan: '+pct(team,'bttsYes')+' · Sin encajar: '+pct(team,'clean')+' · Sin marcar: '+pct(team,'fails')+'</div>'
   +'<div class="muted">Muestra cuota real: '+(team.sample?.cuotaRealN??'—')+' partidos</div></div>';
  return '<h4>Temporada y muestra del perfil</h4><table class="bp-table"><tr><th>Mercado</th><th>'+esc(home)+'</th><th>'+esc(away)+'</th></tr>'
   +lines.map(([k,l])=>'<tr><td>'+esc(l)+'</td><td>'+pct(s.home,k)+'</td><td>'+pct(s.away,k)+'</td></tr>').join('')+'</table>'
   +'<h4>Estadísticas individuales</h4><div class="stat-cards">'+indiv(s.home,home)+indiv(s.away,away)+'</div>'
   +'<h4>Enfrentamientos directos de la muestra</h4>'+bpHistoryHtml({ev:{home_team:home,away_team:away},autoStats:s})
   +'<p class="detail-note">Abajo tienes también el análisis clásico de últimos partidos y H2H con el botón Analizar partido.</p>';
}
let bpBtLeagues=['soccer_spain_la_liga','soccer_epl','soccer_italy_serie_a','soccer_germany_bundesliga','soccer_france_ligue_one'];
const BP_BT_MARKETS=[['home','1X2 · Ganador local'],['draw','1X2 · Empate'],['away','1X2 · Ganador visitante'],
['over15','Over 1.5 FT'],['under15','Under 1.5 FT'],['over25','Over 2.5 FT'],['under25','Under 2.5 FT'],
['over35','Over 3.5 FT'],['under35','Under 3.5 FT'],['bttsYes','Ambos marcan Sí'],['bttsNo','Ambos marcan No'],
['htHome','1X2 HT · Local'],['htDraw','1X2 HT · Empate'],['htAway','1X2 HT · Visitante'],
['htOver05','Over 0.5 HT'],['htUnder05','Under 0.5 HT'],['htOver15','Over 1.5 HT'],['htUnder15','Under 1.5 HT']];

let bpBtLastData=null;
function bpBtExcluded(){
  try{return JSON.parse(localStorage.getItem('bpBtExcludedTeamsV43')||'[]');}catch(e){return[];}
}
function bpBtSaveExcluded(list){
  localStorage.setItem('bpBtExcludedTeamsV43',JSON.stringify(list));
  bpBtRenderExcludedBox();
}
function bpBtRenderExcludedBox(){
  const el=document.getElementById('bpBtExcludedBox');if(!el)return;
  const list=bpBtExcluded();
  if(!list.length){el.innerHTML='<p class="detail-note">Ningún equipo quitado. Después de probar el sistema, en la tabla de rentabilidad puedes quitar cada equipo en casa, fuera o en ambas.</p>';return;}
  el.innerHTML=list.map((x,i)=>'<span class="pill" style="display:inline-flex;gap:6px;align-items:center;margin:3px">'
    +esc(x.team)+' · '+esc(x.venue==='home'?'casa':x.venue==='away'?'fuera':'ambas')
    +' <button type="button" class="ghost" style="padding:2px 7px" onclick="bpBtRemoveExcluded('+i+')">Poner</button></span>').join('');
}
function bpBtRemoveExcluded(index){
  const list=bpBtExcluded();list.splice(index,1);bpBtSaveExcluded(list);
  if(bpBtLastData)bpRunBacktest();
}
function bpBtToggleTeam(index,venue){
  const row=(bpBtLastData?.teamProfitability||[])[index];if(!row)return;
  let list=bpBtExcluded();
  const same=x=>x.league===row.leagueKey&&x.team===row.team;
  if(venue==='both'){
    const hasHome=list.some(x=>same(x)&&(x.venue==='home'||x.venue==='both'));
    const hasAway=list.some(x=>same(x)&&(x.venue==='away'||x.venue==='both'));
    list=list.filter(x=>!same(x));
    if(!(hasHome&&hasAway))list.push({league:row.leagueKey,team:row.team,venue:'both'});
  }else{
    const has=list.some(x=>same(x)&&(x.venue===venue||x.venue==='both'));
    if(has){
      const other=venue==='home'?'away':'home';
      const hadOther=list.some(x=>same(x)&&(x.venue===other||x.venue==='both'));
      list=list.filter(x=>!same(x));
      if(hadOther)list.push({league:row.leagueKey,team:row.team,venue:other});
    }else{
      list.push({league:row.leagueKey,team:row.team,venue});
    }
  }
  bpBtSaveExcluded(list);
  bpRunBacktest();
}
function bpBtStatCell(x){
  if(!x||!x.bets)return '<span class="muted">0 ap.</span>';
  const profit=x.profit===null||x.profit===undefined?'sin cuota':((x.profit>=0?'+':'')+x.profit.toFixed(2)+' €');
  const yld=x.yield===null||x.yield===undefined?'':(' · '+fmtSignedPct(x.yield));
  return '<b>'+x.bets+' ap.</b> · '+(x.hitRate===null?'—':pctFmt(x.hitRate,0))+'<br><span class="'+(x.profit>=0?'bp-pos':'bp-neg')+'">'+profit+yld+'</span>';
}
function bpBtRenderTeamTable(){
  const el=document.getElementById('bpBtTeamTable');if(!el||!bpBtLastData)return;
  const q=(document.getElementById('bpBtTeamSearch')?.value||'').toLowerCase();
  const sort=document.getElementById('bpBtTeamSort')?.value||'yield';
  let rows=(bpBtLastData.teamProfitability||[]).map((row,index)=>({row,index}))
    .filter(({row})=>!q||(row.team+' '+row.league).toLowerCase().includes(q));
  rows.sort((a,b)=>{
    const av=a.row.both,bv=b.row.both;
    if(sort==='profit')return (bv.profit??-999999)-(av.profit??-999999);
    if(sort==='bets')return bv.bets-av.bets;
    if(sort==='team')return a.row.team.localeCompare(b.row.team);
    return (bv.yield??-999)-(av.yield??-999)||bv.bets-av.bets;
  });
  el.innerHTML='<div style="overflow-x:auto"><table class="bp-table"><tr><th>Equipo</th><th>En casa</th><th>Fuera</th><th>Ambas</th><th>Quitar / poner</th></tr>'
   +rows.map(({row,index})=>{
     const ex=row.excludedVenues||[];
     const btn=(venue,label)=>'<button type="button" class="'+(ex.includes(venue)?'danger':'ghost')+'" style="padding:4px 7px;margin:2px" onclick="bpBtToggleTeam('+index+',\''+venue+'\')">'+(ex.includes(venue)?'Poner ':'Quitar ')+label+'</button>';
     const bothBtn='<button type="button" class="'+(ex.length>=2?'danger':'ghost')+'" style="padding:4px 7px;margin:2px" onclick="bpBtToggleTeam('+index+',\'both\')">'+(ex.length>=2?'Poner ambas':'Quitar ambas')+'</button>';
     return '<tr><td><b>'+esc(row.team)+'</b><br><span class="muted">'+esc(row.league)+'</span></td>'
      +'<td>'+bpBtStatCell(row.home)+'</td><td>'+bpBtStatCell(row.away)+'</td><td>'+bpBtStatCell(row.both)+'</td>'
      +'<td style="white-space:nowrap">'+btn('home','casa')+btn('away','fuera')+bothBtn+'</td></tr>';
   }).join('')+'</table></div>';
}
function bpRenderBacktestForm(){
  const el=document.getElementById('bpBacktestForm');if(!el||el.dataset.done)return;el.dataset.done='1';
  const btLeagues=BP_LEAGUES.filter(([k])=>!k.startsWith('extra:')&&!k.includes('copa')&&!k.includes('uefa')&&!k.includes('champs'));
  el.innerHTML='<h4>Filtros básicos</h4><div class="bp-chips" id="bpBtLeagueChips">'
   +btLeagues.map(([k,l])=>'<button type="button" class="bp-chip'+(bpBtLeagues.includes(k)?' on':'')+'" data-btleague="'+k+'" onclick="bpToggleBtLeague(\''+k+'\',this)">'+esc(l)+'</button>').join('')+'</div>'
   +'<div class="form-grid">'
   +'<div class="field"><label>Temporadas</label><select id="btSeasons"><option value="1">Actual</option><option value="2">2</option><option value="3" selected>3</option><option value="5">5</option></select></div>'
   +'<div class="field"><label>Mercado principal</label><select id="btMarket">'+BP_BT_MARKETS.map(([k,l])=>'<option value="'+k+'"'+(k==='over25'?' selected':'')+'>'+esc(l)+'</option>').join('')+'</select></div>'
   +'<div class="field"><label>Casa para la cuota</label><select id="btBook"><option value="bet365">Bet365</option><option value="betfair">Betfair Exchange</option><option value="avg">Media del mercado</option></select></div>'
   +'<div class="field"><label>Unidad €</label><input id="btUnit" type="number" value="10" step="1"></div>'
   +'<div class="field"><label>Real Odd Profile · muestra</label><select id="btSample">'+BP_SAMPLE_OPTS.map(([v,l])=>'<option value="'+v+'"'+(v==='2'?' selected':'')+'>'+esc(l)+'</option>').join('')+'</select></div>'
   +'<div class="field"><label>Real Odd Profile · localía</label><select id="btVenue">'+BP_VENUES.map(([v,l])=>'<option value="'+v+'">'+esc(l)+'</option>').join('')+'</select></div>'
   +'</div><h4>Filtros avanzados</h4><div class="form-grid">'
   +'<div class="field"><label>Cuota casa mínima</label><input id="btBookMin" type="number" step="0.01"></div>'
   +'<div class="field"><label>Cuota casa máxima</label><input id="btBookMax" type="number" step="0.01"></div>'
   +'<div class="field"><label>Cuota real mínima</label><input id="btRealMin" type="number" step="0.01"></div>'
   +'<div class="field"><label>Cuota real máxima</label><input id="btRealMax" type="number" step="0.01"></div>'
   +'<div class="field"><label>Valor mínimo %</label><input id="btValueMin" type="number" step="0.5"></div>'
   +'<div class="field"><label>Valor máximo %</label><input id="btValueMax" type="number" step="0.5"></div>'
   +'<div class="field"><label>Jornada aprox. mínima</label><input id="btRoundMin" type="number"></div>'
   +'<div class="field"><label>Jornada aprox. máxima</label><input id="btRoundMax" type="number"></div>'
   +'<div class="field"><label>Días concretos (0=lunes…6=domingo)</label><input id="btDays" placeholder="Ej. 5,6"></div>'
   +'<div class="field"><label>Meses exactos</label><input id="btMonths" placeholder="Ej. 11,12,1,2"></div>'
   +'<div class="field"><label>Comparar otra casa · diferencia mín %</label><input id="btDiffMin" type="number" step="0.5"></div>'
   +'<div class="field"><label>Comparar otra casa · diferencia máx %</label><input id="btDiffMax" type="number" step="0.5"></div>'
   +'<div class="field"><label>Mercado adicional</label><select id="btSecond"><option value="">Ninguno</option>'+BP_BT_MARKETS.map(([k,l])=>'<option value="'+k+'">'+esc(l)+'</option>').join('')+'</select></div>'
   +'<div class="field"><label>Adicional cuota real máxima</label><input id="btSecondRealMax" type="number" step="0.01" placeholder="Ej. 1.20"></div>'
   +'<div class="field"><label>Adicional cuota real mínima</label><input id="btSecondRealMin" type="number" step="0.01"></div>'
   +'<div class="field"><label>Margen personalizado %</label><input id="btMargin" type="number" step="1"></div>'
   +'<div class="field"><label>Equipo incluido</label><input id="btIncludeTeam" placeholder="Ej. Sevilla"></div>'
   +'<div class="field"><label>Equipo excluido</label><input id="btExcludeTeam"></div>'
   +'<div class="field"><label>Estadística · media goles combinada mínima</label><input id="btStatGoalsMin" type="number" step="0.1"></div>'
   +'<div class="field"><label>Muestra mínima por equipo</label><input id="btSampleMin" type="number" value="5"></div>'
   +'<label class="toggle"><input type="checkbox" id="btOptimal"> Solo cuota óptima</label>'
   +'<label class="toggle"><input type="checkbox" id="btContrary"> Apostar a lo contrario</label>'
   +'</div><details class="league-picker" open><summary>Equipos quitados de este sistema</summary><div id="bpBtExcludedBox" style="margin-top:10px"></div></details>'
   +'<button class="primary big-btn" onclick="bpRunBacktest()">Probar sistema</button>'
   +'<p class="detail-note">La cuota real de cada partido se calcula solo con partidos anteriores, sin mirar el futuro. Cuotas históricas de cierre de Bet365, Betfair Exchange o media cuando la fuente las trae.</p>';
  bpBtRenderExcludedBox();
}
function bpToggleBtLeague(key,btn){
  const i=bpBtLeagues.indexOf(key);
  if(i>=0)bpBtLeagues.splice(i,1);else bpBtLeagues.push(key);
  btn.classList.toggle('on',bpBtLeagues.includes(key));
}
function bpBtNum(id){const v=parseFloat(document.getElementById(id)?.value);return isFinite(v)?v:null;}
async function bpRunBacktest(){
  const out=document.getElementById('bpBacktestOut');
  out.innerHTML='<div class="loading">Probando el sistema en el pasado…</div>';
  const list=id=>(document.getElementById(id)?.value||'').split(',').map(x=>parseInt(x.trim())).filter(isFinite);
  const body={leagues:bpBtLeagues,seasons:Number(document.getElementById('btSeasons').value),
   market:document.getElementById('btMarket').value,secondMarket:document.getElementById('btSecond').value||null,
   book:document.getElementById('btBook').value,unit:bpBtNum('btUnit')||10,
   sample:document.getElementById('btSample').value,venue:document.getElementById('btVenue').value,
   excludedTeams:bpBtExcluded(),
   filters:{bookMin:bpBtNum('btBookMin'),bookMax:bpBtNum('btBookMax'),realMin:bpBtNum('btRealMin'),realMax:bpBtNum('btRealMax'),
    valueMin:bpBtNum('btValueMin'),valueMax:bpBtNum('btValueMax'),roundMin:bpBtNum('btRoundMin'),roundMax:bpBtNum('btRoundMax'),
    days:list('btDays'),months:list('btMonths'),bookDiffMin:bpBtNum('btDiffMin'),bookDiffMax:bpBtNum('btDiffMax'),
    secondRealMin:bpBtNum('btSecondRealMin'),secondRealMax:bpBtNum('btSecondRealMax'),margin:bpBtNum('btMargin'),
    includeTeam:document.getElementById('btIncludeTeam').value,excludeTeam:document.getElementById('btExcludeTeam').value,
    statGoalsMin:bpBtNum('btStatGoalsMin'),sampleMin:bpBtNum('btSampleMin'),
    optimal:document.getElementById('btOptimal').checked,contrary:document.getElementById('btContrary').checked}};
  try{
    const res=await api('/api/backtest',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=res.data;
    bpBtLastData=d;
    const upcomingHtml='<h4 style="margin-top:18px">Próximos 5 días que cumplen este sistema ('+(d.upcoming||[]).length+' de '+(d.upcomingChecked||0)+' revisados)</h4>'
     +((d.upcoming||[]).length
       ? '<div style="overflow-x:auto"><table class="bp-table"><tr><th>Fecha · partido</th><th>Mercado</th><th>Cuota casa</th><th>Cuota real</th><th>Valor</th><th>Jornada</th></tr>'
         +d.upcoming.map(x=>'<tr><td>'+esc(x.date)+' · '+esc(x.league)+'<br><b>'+esc(x.match)+'</b></td><td>'+esc(x.market)+'</td>'
           +'<td>'+(x.price?bpFormatOdds(x.price):'sin cuota')+'</td><td>'+(x.realOdds?bpFormatOdds(x.realOdds):'—')+'</td>'
           +'<td>'+(x.value===null||x.value===undefined?'—':fmtSignedPct(x.value))+'</td><td>'+x.jornada+'</td></tr>').join('')
         +'</table></div>'
       : '<div class="empty"><b>Ningún partido próximo cumple todos los parámetros</b>Revisa cuota casa, cuota real, valor, jornada y equipos quitados.</div>')
     +(d.upcomingNote?'<p class="warn">'+esc(d.upcomingNote)+'</p>':'');
    out.innerHTML='<h4>'+esc(d.market)+' · '+esc(d.book)+'</h4>'
     +'<div class="bp-mini"><div><span>Partidos revisados</span><b>'+d.checked+'</b></div>'
     +'<div><span>Apuestas</span><b>'+d.bets+'</b></div><div><span>Aciertos</span><b>'+(d.hitRate===null?'—':pctFmt(d.hitRate,1))+'</b></div>'
     +'<div><span>Cuota media</span><b>'+(d.avgPrice?bpFormatOdds(d.avgPrice):'—')+'</b></div>'
     +'<div><span>Cuota real media</span><b>'+(d.avgRealOdds?bpFormatOdds(d.avgRealOdds):'—')+'</b></div>'
     +'<div><span>Beneficio</span><b class="'+(d.profit>=0?'bp-pos':'bp-neg')+'">'+d.profit.toFixed(2)+' €</b></div>'
     +'<div><span>Yield</span><b>'+(d.yield===null?'—':fmtSignedPct(d.yield))+'</b></div>'
     +'<div><span>Peor racha perdiendo</span><b>'+d.maxLosingStreak+'</b></div></div>'
     +(d.note?'<p class="warn">'+esc(d.note)+'</p>':'')
     +upcomingHtml
     +'<h4 style="margin-top:18px">Histórico del sistema</h4>'
     +'<canvas id="btCanvas" class="bp-canvas" width="900" height="360"></canvas>'
     +'<div style="overflow-x:auto;margin-top:12px"><table class="bp-table"><tr><th>Fecha · partido</th><th>Resultado</th><th>Cuota</th><th>Cuota real</th><th>Valor</th><th>Beneficio</th></tr>'
     +d.picks.slice(0,60).map(pick=>'<tr><td>'+esc(pick.date)+' · '+esc(pick.league)+'<br><b>'+esc(pick.match)+'</b></td><td>'+esc(pick.score)+(pick.ht?' ('+esc(pick.ht)+')':'')+'</td>'
       +'<td>'+(pick.price?bpFormatOdds(pick.price):'—')+'</td><td>'+(pick.realOdds?bpFormatOdds(pick.realOdds):'—')+'</td>'
       +'<td>'+(pick.value===null?'—':fmtSignedPct(pick.value))+'</td>'
       +'<td class="'+(pick.hit?'bp-pos':'bp-neg')+'">'+(pick.hit?'✓ ':'✗ ')+pick.profit.toFixed(2)+' €</td></tr>').join('')
     +'</table></div>'
     +'<h4 style="margin-top:18px">Rentabilidad por equipo · ligas seleccionadas</h4>'
     +'<p class="detail-note">Calculada con las apuestas que cumple el sistema antes de quitar equipos. Cada apuesta cuenta para el local en casa y para el visitante fuera. Al quitar o poner un equipo se vuelve a probar el sistema y se actualizan histórico y próximos 5 días.</p>'
     +'<div class="form-grid"><div class="field"><label>Buscar equipo o liga</label><input id="bpBtTeamSearch" placeholder="Ej. Sevilla" oninput="bpBtRenderTeamTable()"></div>'
     +'<div class="field"><label>Ordenar por</label><select id="bpBtTeamSort" onchange="bpBtRenderTeamTable()"><option value="yield">Rentabilidad en ambas</option><option value="profit">Beneficio en ambas</option><option value="bets">Apuestas en ambas</option><option value="team">Nombre</option></select></div></div>'
     +'<div id="bpBtTeamTable" style="margin-top:10px"></div>';
    bpDrawBankroll(d.bankroll||[]);
    bpBtRenderTeamTable();
    bpBtRenderExcludedBox();
  }catch(e){out.innerHTML='<span class="bad">'+esc(e.message)+'</span>';}
}
function bpDrawBankroll(series){
  const canvas=document.getElementById('btCanvas');if(!canvas||!series.length)return;
  const ctx=canvas.getContext('2d');const W=canvas.width,H=canvas.height;
  const min=Math.min(0,...series),max=Math.max(0,...series),range=(max-min)||1;
  ctx.clearRect(0,0,W,H);ctx.strokeStyle='#475569';ctx.lineWidth=2;
  const y0=20+(H-60)*(max/range);ctx.beginPath();ctx.moveTo(50,y0);ctx.lineTo(W-20,y0);ctx.stroke();
  ctx.strokeStyle=series[series.length-1]>=0?'#22c55e':'#f87171';ctx.lineWidth=4;ctx.beginPath();
  series.forEach((v,i)=>{
    const x=50+(W-80)*i/Math.max(1,series.length-1),y=20+(H-60)*((max-v)/range);
    if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
  });
  ctx.stroke();ctx.fillStyle='#cbd8ec';ctx.font='24px sans-serif';
  ctx.fillText('Bankroll €',55,35);ctx.fillText(series[series.length-1].toFixed(0)+' €',W-150,35);
}
function bpRenderCommunity(){
  const el=document.getElementById('bpCommunity');if(!el)return;
  const systems=[
   {name:'Over 2.5 con valor en ligas de goles',desc:'Cuota casa 1,70-2,30, valor mínimo 5%, muestra actual+anterior casa/fuera.',market:'over25',bookMin:1.7,bookMax:2.3,valueMin:5},
   {name:'Under 2.5 cuota real baja',desc:'Cuota real máxima 1,80 y cuota casa mínima 1,75.',market:'under25',realMax:1.8,bookMin:1.75},
   {name:'Local fuerte por PPP y cuota real',desc:'Ganador local con cuota real máxima 1,90 y valor mínimo 3%.',market:'home',realMax:1.9,valueMin:3},
   {name:'Gol antes del descanso',desc:'Over 0.5 HT con cuota real máxima 1,45. Sin cuota histórica: mira acierto.',market:'htOver05',realMax:1.45},
   {name:'Ambos marcan tendencia',desc:'BTTS Sí con cuota real máxima 1,85 y media de goles combinada mínima 2,6.',market:'bttsYes',realMax:1.85,statGoalsMin:2.6}
  ];
  el.innerHTML=systems.map((s,i)=>'<div class="line-detail"><b>'+esc(s.name)+'</b><div class="muted">'+esc(s.desc)+'</div>'
   +'<button class="ghost" style="margin-top:8px" onclick="bpLoadCommunity('+i+')">Cargar en Backtesting</button></div>').join('');
  el.dataset.systems=JSON.stringify(systems);
}
function bpLoadCommunity(index){
  const systems=JSON.parse(document.getElementById('bpCommunity').dataset.systems||'[]');
  const s=systems[index];if(!s)return;
  bpRenderBacktestForm();
  const set=(id,v)=>{const el=document.getElementById(id);if(el)el.value=v===undefined?'':v;};
  set('btMarket',s.market);set('btBookMin',s.bookMin);set('btBookMax',s.bookMax);set('btRealMax',s.realMax);
  set('btValueMin',s.valueMin);set('btStatGoalsMin',s.statGoalsMin);
  document.getElementById('bpBacktestPanel')?.scrollIntoView({behavior:'smooth'});
}
function bpAlarms(){try{return JSON.parse(localStorage.getItem('bpAlarmsV36')||'[]');}catch(e){return[];}}
function bpRenderGeneralAlarms(){
  const el=document.getElementById('bpGeneralAlarms');if(!el)return;
  const p=bpActive();
  el.innerHTML='<div class="form-grid">'
   +'<div class="field"><label>Nombre</label><input id="bpAlarmName" placeholder="Ej. Over 2.5 con valor"></div>'
   +'<div class="field"><label>Mercado prepartido</label><select id="bpAlarmMarket">'+BP_MARKETS.map(([k,l])=>'<option value="'+k+'">'+esc(l)+'</option>').join('')+'</select></div>'
   +'<div class="field"><label>Cuota casa mínima</label><input id="bpAlarmBookMin" type="number" step="0.01"></div>'
   +'<div class="field"><label>Valor mínimo %</label><input id="bpAlarmValueMin" type="number" step="0.5" value="5"></div>'
   +'<div class="field"><label>Cuota real mínima</label><input id="bpAlarmRealMin" type="number" step="0.01"></div>'
   +'<div class="field"><label>Cuota real máxima</label><input id="bpAlarmRealMax" type="number" step="0.01"></div>'
   +'<div class="field"><label>Directo · minuto mínimo</label><input id="bpAlarmMinuteMin" type="number" placeholder="Ej. 70"></div>'
   +'<div class="field"><label>Directo · marcador</label><input id="bpAlarmScore" placeholder="Ej. 1-0"></div>'
   +'<label class="toggle"><input type="checkbox" id="bpAlarmFavLeagues" checked> Solo ligas favoritas del perfil ('+esc(p.leagues.length?p.leagues.map(k=>bpLabel(BP_LEAGUES,k)).join(', '):'todas')+')</label>'
   +'</div><div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><button class="primary" onclick="bpSaveGeneralAlarm()">Guardar alarma general</button>'
   +'<button class="ghost" onclick="bpCheckGeneralAlarms(true)">Comprobar ahora</button></div>'
   +'<div id="bpAlarmList" style="margin-top:12px">'+bpAlarmListHtml()+'</div><div id="bpAlarmHits"></div>';
}
function bpAlarmListHtml(){
  const alarms=bpAlarms();
  if(!alarms.length)return '<p class="muted">Sin alarmas generales guardadas.</p>';
  return alarms.map((a,i)=>'<div class="line-detail"><b>'+esc(a.name)+'</b><div class="muted">'
   +esc(a.matchId?'Partido concreto':bpLabel(BP_MARKETS,a.market))
   +(a.bookMin?' · cuota ≥ '+a.bookMin:'')+(a.valueMin!==null&&a.valueMin!==undefined?' · valor ≥ '+a.valueMin+'%':'')
   +(a.realMin?' · real ≥ '+a.realMin:'')+(a.realMax?' · real ≤ '+a.realMax:'')
   +(a.minuteMin?' · directo minuto ≥ '+a.minuteMin:'')+(a.score?' · marcador '+esc(a.score):'')
   +'</div><button class="danger" onclick="bpDeleteAlarm('+i+')">Borrar</button></div>').join('');
}
function bpSaveGeneralAlarm(){
  const alarms=bpAlarms();
  alarms.push({name:document.getElementById('bpAlarmName').value.trim()||'Alarma general',
   market:document.getElementById('bpAlarmMarket').value,bookMin:bpNum('bpAlarmBookMin'),
   valueMin:bpNum('bpAlarmValueMin'),realMin:bpNum('bpAlarmRealMin'),realMax:bpNum('bpAlarmRealMax'),
   minuteMin:bpNum('bpAlarmMinuteMin'),score:document.getElementById('bpAlarmScore').value.trim(),
   favLeagues:document.getElementById('bpAlarmFavLeagues').checked,profileId:bpActive().id});
  localStorage.setItem('bpAlarmsV36',JSON.stringify(alarms));bpRenderGeneralAlarms();
}
function bpDeleteAlarm(index){
  const alarms=bpAlarms();alarms.splice(index,1);
  localStorage.setItem('bpAlarmsV36',JSON.stringify(alarms));bpRenderGeneralAlarms();
}
function bpAlarmForMatch(eventId){
  const item=(lastAnalysed||[]).find(x=>String(x.ev.id)===String(eventId));
  if(!item)return;
  const value=prompt('Valor mínimo % para avisar en '+item.ev.home_team+' - '+item.ev.away_team,'5');
  if(value===null)return;
  const alarms=bpAlarms();
  alarms.push({name:item.ev.home_team+' - '+item.ev.away_team,matchId:String(eventId),
   market:bpActive().markets[0]||'over25',valueMin:parseFloat(value)||0,favLeagues:false});
  localStorage.setItem('bpAlarmsV36',JSON.stringify(alarms));
  alert('Alarma guardada para este partido. Se comprueba al cargar el cupón.');
}
function bpCheckGeneralAlarms(manual){
  const alarms=bpAlarms();if(!alarms.length)return;
  const hits=[];const p=bpActive();
  alarms.forEach(alarm=>{
    (lastAnalysed||[]).forEach(item=>{
      if(alarm.matchId&&String(item.ev.id)!==alarm.matchId)return;
      if(alarm.favLeagues&&p.leagues.length&&!p.leagues.includes(item.leagueKey))return;
      if(!item.autoStats||!item.autoStats.supported)return;
      const real=bpRealItem(item.autoStats,alarm.market);const book=bpBookPrice(item,alarm.market);
      const val=bpValuePct(item,alarm.market);
      if(alarm.bookMin!==null&&alarm.bookMin!==undefined&&(!book||book.price<alarm.bookMin))return;
      if(alarm.valueMin!==null&&alarm.valueMin!==undefined&&(val===null||val<alarm.valueMin))return;
      if(alarm.realMin&&(!real||real.odds<alarm.realMin))return;
      if(alarm.realMax&&(!real||real.odds>alarm.realMax))return;
      if(alarm.bookMin===null&&alarm.valueMin===null&&!alarm.realMin&&!alarm.realMax)return;
      hits.push(alarm.name+': '+item.ev.home_team+' - '+item.ev.away_team+' · '+bpLabel(BP_MARKETS,alarm.market)
        +(real?' real '+bpFormatOdds(real.odds):'')+(book?' casa '+bpFormatOdds(book.price):'')
        +(val!==null?' valor '+(val>=0?'+':'')+val.toFixed(1)+'%':''));
    });
    if(alarm.minuteMin||alarm.score){
      ((lastFixtures&&lastFixtures.data&&lastFixtures.data.response)||[]).forEach(x=>{
        const minute=x.fixture?.status?.elapsed||0;const score=(x.goals?.home??'-')+'-'+(x.goals?.away??'-');
        if(alarm.minuteMin&&minute<alarm.minuteMin)return;
        if(alarm.score&&score!==alarm.score)return;
        hits.push(alarm.name+' directo: '+x.teams.home.name+' '+score+' '+x.teams.away.name+' minuto '+minute);
      });
    }
  });
  const box=document.getElementById('bpAlarmHits');
  if(box)box.innerHTML=hits.length?'<h4>Alarmas que se cumplen</h4>'+hits.slice(0,20).map(h=>'<div class="line-detail">'+esc(h)+'</div>').join('')
    :(manual?'<p class="muted">Ninguna alarma general se cumple con el cupón y directo cargados. Carga primero la cuota real del cupón.</p>':'');
  const sig=hits.slice(0,5).join('|');
  if(hits.length&&'Notification' in window&&Notification.permission==='granted'&&(manual||sessionStorage.getItem('bpAlarmSig')!==sig)){
    new Notification('Alarma BetPractice: '+hits.length,{body:hits[0]});
    sessionStorage.setItem('bpAlarmSig',sig);
  }
}
function bpLivePass(x){
  const minute=x.fixture?.status?.elapsed;
  const goals=(x.goals?.home||0)+(x.goals?.away||0);
  const diff=Math.abs((x.goals?.home||0)-(x.goals?.away||0));
  const score=(x.goals?.home??'-')+'-'+(x.goals?.away??'-');
  const min=bpNum('bpLiveMinuteMin'),max=bpNum('bpLiveMinuteMax');
  const wanted=(document.getElementById('bpLiveScore')?.value||'').trim();
  const gmin=bpNum('bpLiveGoalsMin'),gmax=bpNum('bpLiveGoalsMax'),dmax=bpNum('bpLiveDiffMax');
  if(min!==null&&!(minute>=min))return false;
  if(max!==null&&!(minute<=max))return false;
  if(wanted&&score!==wanted)return false;
  if(gmin!==null&&goals<gmin)return false;
  if(gmax!==null&&goals>gmax)return false;
  if(dmax!==null&&diff>dmax)return false;
  return true;
}
function bpRenderAll(){
  bpLoadState();bpApplySettings();bpRenderSettings();bpRenderProfiles();bpRenderBars();
  const marketSel=document.getElementById('bpFilterMarket');
  if(marketSel&&!marketSel.options.length)marketSel.innerHTML=BP_MARKETS.map(([k,l])=>'<option value="'+k+'">'+esc(l)+'</option>').join('');
  if(marketSel)marketSel.value=bpActive().markets[0]||'over25';
  bpRenderPresets();bpRenderExplorerOptions();bpRenderBacktestForm();bpRenderCommunity();bpRenderGeneralAlarms();
}
function bpInit(){bpRenderAll();}
document.getElementById('autoLive').addEventListener('change',e=>{
  if(timer) clearInterval(timer);
  if(e.target.checked){loadLive();timer=setInterval(loadLive,300000);}
});
document.getElementById('bank').value=getBank();calculateLive();bpInit();refreshPresets();renderPicks();renderDailyPicks(loadStoredDailyPicks());showScreen('inicio');handleStatsHubReturn();loadStatus(0);startAlertPolling();autoDailyOnOpen();setTimeout(()=>autoControlPicks(false),3500);
</script></body></html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML
