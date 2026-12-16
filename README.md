# SpareLink AI — Agentic AI-Powered Adaptive Industrial Recovery Network

> **Tagline:** *We don't just find parts. We restart industries.*

SpareLink AI is a local-first, full-stack industrial emergency recovery platform built to answer:
**"What is the fastest, safest, and most economical feasible way to restart a failed production line?"**

No AWS, cloud infrastructure, or mandatory paid API keys are required.

---

## Core Architecture & Stack

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide Icons, Recharts, React Flow, Leaflet (with offline cluster canvas fallback), PWA manifest.
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, JWT + bcrypt auth, SlowAPI rate limiting, WebSockets.
- **Database:** SQLite (`sqlite:///./sparelink.db`) out-of-the-box with repository/session abstractions supporting PostgreSQL + PostGIS + pgvector via `docker-compose.yml`.
- **Optimization & Graph:** Google OR-Tools CP-SAT split-sourcing (with deterministic fallback), NetworkX recovery & domino dependency graphs, Haversine distance calculations.
- **AI / OCR:** Deterministic label & specification parser + optional Tesseract OCR + optional Gemini API or local Ollama integration.

---

## Quick Local Setup (Windows PowerShell)

```powershell
# 1. Copy environment configuration
Copy-Item .env.example .env

# 2. Backend setup
cd backend
python -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 3. Frontend setup (in a second terminal)
cd frontend
npm install
npm run dev
```

Or run `.\scripts\start-dev.ps1`.

---

## Quick Local Setup (macOS / Linux)

```bash
cp .env.example .env

# Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (second terminal)
cd frontend
npm install
npm run dev
```

Or run `bash scripts/start-dev.sh`.

- **Frontend URL:** http://localhost:3000
- **Backend API & Swagger Docs:** http://localhost:8000/docs

---

## Optional PostgreSQL / Docker Compose Setup

```bash
docker compose up --build
```

---

## Demo Credentials (Password: `DemoPass@123`)

| Role | Email | Organization |
|---|---|---|
| Maintenance Engineer | `engineer@factorya.demo` | Factory A — Apex Precision Industries |
| Procurement Manager | `procurement@factorya.demo` | Factory A — Apex Precision Industries |
| Storekeeper (Factory B) | `storekeeper@factoryb.demo` | Factory B — Bharat Precision Gears |
| Storekeeper (Factory E) | `storekeeper@factorye.demo` | Factory E — Eastern Industrial Forge |
| Supplier (Supplier D) | `supplier@supplierd.demo` | Supplier D — Deccan Bearing Distributors |
| Logistics Dispatcher | `dispatcher@sparelink.demo` | Network Logistics |
| Administrator | `admin@sparelink.demo` | SpareLink Network Admin |

---

## Automated Testing

```powershell
# Backend pytest suite
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend checks
cd frontend
npm run typecheck
npm run lint
npm run build
```

---

## Resetting the Flagship SL-001 Demo

Click **Reset Demo** in the top navigation bar, call `POST /api/demo/reset`, or run `.\scripts\reset-demo.ps1` (`bash scripts/reset-demo.sh` on macOS).
