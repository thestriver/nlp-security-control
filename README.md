# Natural Language Security Control

A Dockerized security system controlled via natural language commands.

**Repository:** [github.com/thestriver/nlp-security-control](https://github.com/thestriver/nlp-security-control)

## TL;DR

```bash
git clone https://github.com/thestriver/nlp-security-control.git
cd nlp-security-control
docker compose up --build

# Verify backend
curl localhost:8080/healthz

# Try a command
curl -X POST localhost:8080/nl/execute \
  -H "Content-Type: application/json" \
  -d '{"text":"arm the system"}'

# Open UI
open http://localhost:3005
```

## Design Decisions

- **Rule-based NLP** — works fully offline, deterministic, 100% testable without API keys
- **spaCy NER** for name extraction — PERSON entities first, relation-phrase fallback second
- **Relation phrases as names** — "mother-in-law" → "Mother-In-Law" is a valid user label, not an error
- **PIN masking is structural** — `User.pin` is excluded from Pydantic serialization; masked_pin is the only pin-related field in list/add API payloads. `/nl/execute` still shows extracted field names for debugging, but **`entities.pin` is redacted** (first digit + `***`) so the full secret is not echoed outside internal dispatch; `original_text` is unchanged so reviewers can still see the command wording.
- **Direct dispatch** — `/nl/execute` calls `system_state` methods directly, sharing one correlation ID through the whole request
- **`depends_on: service_healthy`** in docker-compose — frontend waits for backend `/healthz` before starting

---

## Architecture

```
Browser (React)
    │  POST /nl/execute {"text": "arm the system"}
    ▼
FastAPI Backend (port 8080)
    ├── CorrelationIDMiddleware  → injects X-Correlation-ID
    ├── POST /nl/execute         → NLP parser → dispatch → state
    ├── POST /api/arm-system     → direct API endpoints
    ├── GET  /api/list-users
    └── GET  /healthz
```

The NL endpoint calls state methods **directly** (not via HTTP) — clean tracing, no internal network hops.

---

## NLP Approach

**Offline hybrid: spaCy + regex + dateparser**

No API key required. No internet access needed after image build.

Pipeline (first match wins):
1. **EntityRuler** — custom cues: `sesame open` → DISARM, `sesame close` → ARM
2. **PhraseMatcher** — multi-word phrases: "coming to stay", "make sure she can", "turn off the alarm"
3. **Lemma Matcher** — token-level: `arm/activate/secure + the + alarm`
4. **Regex fallback** — catches remaining gap cases

**Name extraction:** spaCy NER finds PERSON entities ("John", "Sarah"). If no person is found, relation phrases like "mother-in-law" are used as the display label ("Mother-In-Law") — so the command succeeds without an error.

**Time parsing:** `dateparser` handles "today 5pm", "Sunday 10am". "for the weekend" → next Friday 00:00 to Sunday 23:59.

---

## Example Commands

| Command | Intent | Notes |
|---------|--------|-------|
| `arm the system` | ARM_SYSTEM | mode: away (default) |
| `please activate the alarm to stay mode` | ARM_SYSTEM | mode: stay |
| `turn off the alarm now` | DISARM_SYSTEM | |
| `add user John with pin 4321` | ADD_USER | |
| `add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am` | ADD_USER | time range parsed |
| `remove user John` | REMOVE_USER | |
| `show me all users` | LIST_USERS | PINs masked in response |
| `My mother-in-law is coming to stay for the weekend, make sure she can arm and disarm our system using passcode 1234` | ADD_USER | name="Mother-In-Law", weekend time range |
| `sesame open` | DISARM_SYSTEM | bonus creative command |
| `lock it down` | ARM_SYSTEM | bonus variation |

---

## API Reference

| Method | Path | Body |
|--------|------|------|
| POST | `/nl/execute` | `{"text": "..."}` |
| POST | `/api/arm-system` | `{"mode": "away"\|"home"\|"stay"}` |
| POST | `/api/disarm-system` | `{}` |
| POST | `/api/add-user` | `{name, pin, start_time?, end_time?, permissions?}` |
| POST | `/api/remove-user` | `{name?}` or `{pin?}` |
| GET  | `/api/list-users` | — |
| GET  | `/healthz` | — |

All responses include `correlation_id`. Pass `X-Correlation-ID` header to use your own trace ID.

---

## Running Tests


Backend

Use a **virtual environment** so installs work on Homebrew / PEP 668–managed Python.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python3 -m pip install -r requirements.txt
python3 -m spacy download en_core_web_sm

# All tests with coverage
pytest tests/ -v --cov=app --cov-report=term-missing

# NLP unit tests only
pytest tests/test_nlp.py -v

# Integration tests only
pytest tests/test_integration.py -v

# E2E tests only (full user journeys against the app)
pytest tests/test_e2e.py -v
```

113 backend tests; run `pytest` with `--cov=app` to see coverage.

Here's the test breakdown:

| File | Type | Count | What it covers |
|------|------|-------|----------------|
| `test_nlp.py` | Unit tests | 49 | Parser intent detection, entity extraction, mode/time/token matcher internals, weekend boundary cases, all 8 spec commands |
| `test_api.py` | Unit tests | 31 | Every REST endpoint, error codes, PIN masking, 500 handler, console logging |
| `test_config.py` | Unit tests | 5 | Env `Settings` validation (`LOG_LEVEL`, `LOG_FORMAT`, `DEFAULT_ARM_MODE`) and normalization |
| `test_integration.py` | Integration tests | 17 | Full NL→parse→dispatch→response flows, correlation ID propagation, edge cases |
| `test_e2e.py` | E2E tests | 11 | Complete user journeys: weekend guest scenario, multi-user lifecycle, arm/disarm cycles, security invariants |

### Frontend

From `frontend/`:

```bash
npm ci
npm test
npm run build
```

---

## Environment Variables

Read from the process environment or `backend/.env`.

| Variable | Default | Allowed values | Description |
|----------|---------|----------------|-------------|
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, `NOTSET` | Minimum level emitted by structured logs (`structlog`). Case-insensitive; stored uppercase. |
| `LOG_FORMAT` | `json` | `json`, `console` | `json` — one JSON object per line (production). `console` — colored, human-readable (local dev). Case-insensitive. |
| `DEFAULT_ARM_MODE` | `away` | `away`, `home`, `stay` | Default arm mode when none is specified: NL arm intent without missing parsed mode, and `POST /api/arm-system` with an empty body `{}`. |


