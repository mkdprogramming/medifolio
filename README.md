# Medifolio — eFolio Medicine

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-CI-green)

> **eFolio Medicine — pharmacy medicine inventory with AI interaction checker.**

> ⚠️ **Disclaimer: demo only, NOT medical advice. Consult a pharmacist/doctor before taking, combining, or stopping any medicine.**

## What is this?

Medifolio is a small, real REST API for a pharmacy: track medicines, stock,
prices and expiry dates, get expiry alerts and refill lists, and check
whether two medicines are known to interact — using a local, rule-based
heuristic (no external AI service, no API key required).

## Features

- 🧾 Medicine inventory — create, list and fetch medicines (name, category, stock, price in BDT, expiry date, batch)
- ⏰ Expiry alerts — medicines expiring within N days, sorted by expiry, with `days_left`
- 💊 Interaction checker — local heuristic table (e.g. Warfarin + Aspirin = **high** risk) with risk level, matched pairs, advice and disclaimer
- 📦 Refill list — low-stock (stock ≤ 10) or expiring-soon medicines, plus a refill endpoint that increases stock
- 🌱 Auto-seeding — the SQLite database is created on demand and seeded with 6 medicines when empty

## Architecture

```text
Client / curl / browser
        │  HTTP / JSON
        ▼
FastAPI app  (src/main.py) ──► SQLite (stdlib sqlite3, DB_PATH env)
        │
        └──► Interaction checker (src/ai.py)
             local rule-based heuristic table — no external AI call
```

The DB path is read from the `DB_PATH` environment variable **on every
request** (default `app.db`), never cached at import time, so tests can
point it at a temporary file.

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| API framework | FastAPI |
| Database | SQLite (stdlib `sqlite3`) |
| AI | Local rule-based heuristic (`src/ai.py`) — optional `OPENAI_API_KEY` hook only, never required |
| Server | Uvicorn |
| Testing | pytest + httpx (FastAPI TestClient) |
| CI | GitHub Actions |
| Container | Docker / Docker Compose |

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API docs.

Seeded on first run (6 medicines):

| Medicine | Stock | Expiry |
|---|---|---|
| Paracetamol 500mg | 120 | 2027-06-30 |
| Amoxicillin 250mg | 45 | 2026-12-20 |
| Metformin 500mg | 8 | 2027-05-31 |
| Omeprazole 20mg | 60 | 2027-03-15 |
| Warfarin 5mg | 25 | 2027-01-31 |
| Aspirin 75mg | 30 | 2027-02-28 |

## Docker

```bash
docker build -t medifolio .
docker run -p 8000:8000 medifolio
# or
docker compose up --build
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Service info + disclaimer |
| GET | `/health` | `{"status": "ok"}` |
| GET | `/medicines` | List all medicines |
| POST | `/medicines` | Create a medicine (201) |
| GET | `/medicines/{id}` | Get one medicine (404 if missing) |
| GET | `/expiry-alerts?within_days=90` | Expiring within N days, sorted by expiry, with `days_left` |
| POST | `/check-interactions` | `{"medicines": ["Warfarin", "Aspirin"]}` → risk level, matched pairs, advice, disclaimer |
| GET | `/refills` | Low-stock (≤ 10) or expiring-soon (≤ 30 days) medicines |
| POST | `/refills` | `{"medicine_id": 3, "quantity": 20}` → increases stock |

Example:

```bash
curl http://127.0.0.1:8000/expiry-alerts?within_days=90
curl -X POST http://127.0.0.1:8000/check-interactions \
  -H 'Content-Type: application/json' \
  -d '{"medicines": ["Warfarin", "Aspirin"]}'
# → {"risk_level": "high", ...}
```

## Project Structure

```text
medifolio/
├── src/
│   ├── __init__.py
│   ├── main.py        # FastAPI app, SQLite (DB_PATH per request), seed data
│   └── ai.py          # Local rule-based interaction checker + disclaimer
├── tests/
│   └── test_app.py    # 8 tests (TestClient)
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── LICENSE
├── README.md
└── requirements.txt
```

## Roadmap

- [ ] Real AI provider integration behind the optional `OPENAI_API_KEY` hook (still demo-only, still with disclaimer)
- [ ] Larger interaction database sourced from a licensed drug-interaction dataset
- [ ] Authentication + per-pharmacy multi-tenancy
- [ ] Frontend dashboard (medicine table, expiry calendar, refill queue)
- [ ] SMS/email expiry notifications

## License

MIT — see [LICENSE](LICENSE).

---

Built by Md Muktadir Rahman — AI Software Engineer | DevOps

## Demo UI

A static demo page is included at `static/index.html`, served by the app at **GET `/ui`**
(e.g. `http://localhost:8000/ui`). It calls only the endpoints already defined in `src/main.py`
and needs no build step or CDN. Full API docs remain at `/docs`.
