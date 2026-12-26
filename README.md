# HealthMate AI

A full-stack personalized nutrition, food logging, and AI meal-planning application built with **FastAPI**, **React (Vite + TypeScript)**, **LangGraph**, a **hybrid RAG nutrition pipeline**, and **Swiggy Food MCP** integration.

---

## Features

- **AI Meal Planning (LangGraph)** — Generates personalized meal plans through a 5-node stateful workflow (`load_profile` → `calculate_targets` → `generate_meal_plan` → `validate_plan` → `format_output`) with automatic validation and up to 3 retry loops for allergies, dietary preferences, and calorie bounds.
- **Hybrid RAG & Verified Nutrition Knowledge Base** — Combines hashed dense semantic vectors (cosine similarity), BM25 keyword overlap, strict metadata filtering (country, region, diet type, allergens, cultural restrictions), and Reciprocal Rank Fusion (RRF). Grounded in ICMR–NIN / IFCT 2017 (India) and USDA FoodData Central / Dietary Guidelines for Americans.
- **Deterministic Nutrition Math** — Exact arithmetic for macro/calorie/fiber calculations and target comparisons, with recipe caching (`RecipeCache`) and curated recipe enrichment.
- **Personalization & Variety Engine** — Tracks behavioral history, ratings, favorites, protein/cuisine diversity, duplicate detection via dish fingerprints, and supports single-item meal swaps.
- **Food Logging & Nutrition Insights** — Full CRUD for daily food logs, daily/date-range nutrition summaries, AI-powered nutrition insights (with fallback), sample data seeding, and progress visualization via Recharts.
- **What-If Simulator** — Estimates the nutritional delta of swapping foods using an LLM.
- **Swiggy Food MCP Integration** — Connects to `https://mcp.swiggy.com/food` via OAuth 2.1 with PKCE (Dynamic Client Registration RFC 7591, CSRF `state`, server-side token storage, automatic refresh on 401) to fetch addresses, search restaurants/menus, and rank real dishes against the user's nutrition gap using a 5-dimension heuristic scorer (with allergies enforced as hard exclusions).
- **Auth & Profiles** — JWT-based authentication (`HS256`, bcrypt password hashing) and rich user profiles covering biometrics, activity/goals, allergies, country/region, cuisines, cultural restrictions, spice level, budget, and cooking time preferences.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite Frontend (:5173)"] --> API["FastAPI Backend (:8000/api/v1)"]
    API --> DB[("PostgreSQL / SQLite")]
    API --> LG["LangGraph Meal Plan Workflow"]
    LG --> RAG["Hybrid RAG & Knowledge Base\n(Dense + BM25 + RRF)"]
    LG --> LLM["OpenRouter / OpenAI LLM"]
    API --> SW["Swiggy Food MCP\n(OAuth 2.1 PKCE + JSON-RPC)"]
```

### Meal Planning Workflow (`backend/app/ai/graphs/meal_plan_graph.py`)

```mermaid
flowchart TD
    A["load_profile"] --> B["calculate_targets\n(Harris-Benedict + activity)"]
    B --> C["generate_meal_plan\n(Grounded RAG + LLM)"]
    C --> D["validate_plan\n(Allergies, preferences, calorie bounds)"]
    D -- "Invalid (retry < 3)" --> C
    D -- "Valid or max retries" --> E["format_output"]
```

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python 3.12, FastAPI 0.115, Uvicorn, Pydantic v2 / pydantic-settings, SQLAlchemy 2.0, Alembic, structlog, httpx |
| **Database** | PostgreSQL 16 (Docker Compose default) or SQLite (local development) |
| **Auth** | JWT (`python-jose[cryptography]`, HS256), `passlib[bcrypt]` |
| **AI & RAG** | LangGraph 0.2, LangChain 0.3, `langchain-openai`, OpenRouter (default) or OpenAI, NumPy, optional LangSmith tracing |
| **Frontend** | React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3, React Router 6, TanStack React Query 5, Zustand 5, React Hook Form + Zod, Axios, Recharts, Lucide React |
| **External MCP** | Swiggy Food MCP (`https://mcp.swiggy.com/food`) via OAuth 2.1 PKCE + JSON-RPC 2.0 |
| **Testing & Tooling** | pytest, pytest-asyncio, pytest-cov, ESLint, Docker & Docker Compose |

---

## Project Structure

```text
HealthMate AI/
├── docker-compose.yml              # PostgreSQL + FastAPI backend + Vite frontend
├── .env.example                    # Root environment template
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pyproject.toml              # Pytest & coverage configuration
│   ├── alembic.ini                 # Alembic database migration config
│   ├── run.bat                     # Windows helper script to start uvicorn
│   ├── test_ai_connection.py       # Quick OpenRouter/OpenAI connectivity check
│   ├── .env.example
│   ├── migrations/                 # Alembic migration environment
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, lifespan & schema init
│   │   ├── core/                   # config.py, deps.py, security.py
│   │   ├── db/                     # base.py, session.py (PostgreSQL/SQLite)
│   │   ├── models/                 # User, UserProfile, FoodLog, MealPlan, DailyNutritionSummary, etc.
│   │   ├── schemas/                # Pydantic request/response schemas
│   │   ├── api/v1/
│   │   │   ├── router.py
│   │   │   └── endpoints/          # auth, users, profiles, food_logs, meal_plans, nutrition, swiggy
│   │   ├── ai/
│   │   │   ├── agents/             # profile_loader, target_calculator, meal_generator, plan_validator, output_formatter
│   │   │   ├── graphs/             # meal_plan_graph.py, meal_plan_state.py
│   │   │   └── rag/                # vector_store, nutrition_knowledge_base, nutrition_calculator, grounded_generator, recipe_enrichment, web_grounding
│   │   └── services/               # meal_personalization, insights, what_if, nutrition_gap, recipe_retrieval, swiggy_mcp, food_recommendation
│   └── tests/
│       ├── api/                    # test_auth, test_meal_plans, test_swiggy, test_swiggy_recommend
│       └── services/               # test_food_recommendation, test_meal_personalization, test_rag_pipeline, test_target_calculator
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── vite.config.ts              # Dev server (:5173) with /api proxy to backend
    ├── .env.example
    └── src/
        ├── App.tsx                 # Route definitions & ProtectedRoute wrapper
        ├── api/                    # client.ts, services.ts
        ├── store/                  # authStore.ts (Zustand)
        ├── types/                  # Shared TypeScript interfaces
        ├── components/
        │   ├── layout/Layout.tsx
        │   └── swiggy/             # SwiggyModal.tsx, SwiggyNutritionSearch.tsx
        └── pages/                  # Login, Register, Dashboard, FoodLog, MealPlan, Progress, Profile, WhatIf, SwiggySearch
```

---

## Quick Start

### Option A: Docker Compose

1. **Create environment files** from the templates:
   ```bash
   cp .env.example .env
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```
   Set at least `SECRET_KEY` and `OPENROUTER_API_KEY` (or `OPENAI_API_KEY`) in `backend/.env`.

2. **Start all services**:
   ```bash
   docker compose up --build
   ```

3. **Access the app**:
   - Frontend: `http://localhost:5173`
   - Backend API: `http://localhost:8000`
   - Swagger Docs: `http://localhost:8000/api/docs`
   - ReDoc: `http://localhost:8000/api/redoc`
   - Health Check: `http://localhost:8000/health`

---

### Option B: Local Development

#### Prerequisites
- Python 3.12+
- Node.js 20+ and npm
- PostgreSQL 16 (or SQLite via `DATABASE_URL=sqlite:///./healthmate.db`)

#### 1. Backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment and install dependencies:
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

Copy `.env.example` to `.env`, configure your values, and start the server:
```bash
uvicorn app.main:app --reload --port 8000
```
On Windows, you can also run `backend\run.bat`.

> **Note:** On startup, `app.main` runs `Base.metadata.create_all()` and applies column additions automatically for SQLite convenience. For production PostgreSQL deployments, use Alembic (`alembic upgrade head`).

#### 2. Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
The Vite dev server runs at `http://localhost:5173` and proxies `/api` requests to the backend URL configured in `VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`).

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql://healthmate:healthmate_secret@localhost:5432/healthmate` | SQLAlchemy DB URL (PostgreSQL or `sqlite:///./...`) |
| `SECRET_KEY` | dev placeholder | JWT signing secret — **change in production** |
| `ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT expiration window |
| `CORS_ORIGINS` | `["http://localhost:5173","http://localhost:3000"]` | JSON array of allowed origins |
| `ENVIRONMENT` | `development` | Application environment label |
| `OPENROUTER_API_KEY` | *(empty)* | Preferred LLM provider API key |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | OpenRouter API base URL |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | Model ID (e.g. `openai/gpt-4o-mini`, `google/gemini-2.0-flash-001`, `anthropic/claude-3.5-haiku`, `meta-llama/llama-3.3-70b-instruct`) |
| `OPENROUTER_SITE_URL` | `http://localhost:5173` | Sent as `HTTP-Referer` header to OpenRouter |
| `OPENROUTER_APP_NAME` | `HealthMate AI` | Sent as `X-Title` header to OpenRouter |
| `OPENAI_API_KEY` | *(empty)* | Optional direct OpenAI key if not using OpenRouter |
| `OPENAI_MODEL` | `gpt-4o-mini` | Direct OpenAI model name |
| `LANGCHAIN_API_KEY` | *(empty)* | Optional LangSmith API key |
| `LANGCHAIN_TRACING_V2` | `false` | Enable LangSmith tracing |
| `LANGCHAIN_PROJECT` | `healthmate-ai` | LangSmith project name |
| `SWIGGY_MCP_URL` | `https://mcp.swiggy.com/food` | Swiggy Food MCP JSON-RPC endpoint |
| `SWIGGY_REDIRECT_URI` | `http://localhost:8000/api/v1/swiggy/auth/callback` | OAuth 2.1 callback URL (use HTTPS in production) |

> `backend/app/core/config.py` prioritizes `OPENROUTER_API_KEY` over `OPENAI_API_KEY` via `effective_ai_api_key`.

### Frontend (`frontend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000/api/v1` | Base URL for backend API calls |

---

## API Reference

All routes below (except `/health`, auth, and the Swiggy OAuth callback) are mounted under `/api/v1`. Interactive schemas are available at `/api/docs` and `/api/redoc`.

### Health
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health check |

### Auth (`/api/v1/auth`)
| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/register` | Register a new user |
| `POST` | `/login` | Authenticate and receive a JWT access token |

### Users (`/api/v1/users`) & Profiles (`/api/v1/profiles`)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/users/me` | Get current authenticated user |
| `GET` | `/profiles/me` | Get current user's profile |
| `POST` | `/profiles/me` | Create current user's profile |
| `PUT` | `/profiles/me` | Update current user's profile |

### Food Logs (`/api/v1/food-logs`)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | List food logs |
| `POST` | `/` | Create a food log entry |
| `GET` | `/{log_id}` | Get a single food log |
| `PUT` | `/{log_id}` | Update a food log |
| `DELETE` | `/{log_id}` | Delete a food log |

### Meal Plans (`/api/v1/meal-plans`)
| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/generate` | Generate a personalized meal plan via LangGraph |
| `GET` | `/` | List user meal plans |
| `GET` | `/{plan_id}` | Get a specific meal plan |
| `POST` | `/{plan_id}/feedback` | Submit rating/favorite/feedback |
| `GET` | `/preferences/profile` | Get learned user preference profile |
| `POST` | `/{plan_id}/items/{item_id}/swap` | Swap an individual meal plan item |
| `POST` | `/what-if` | Simulate nutrition delta for a food swap |

### Nutrition (`/api/v1/nutrition`)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/daily` | Get daily nutrition summary |
| `GET` | `/range` | Get nutrition summaries across a date range |
| `GET` | `/insights` | Get personalized AI nutrition insights |
| `POST` | `/seed-sample` | Seed sample nutrition data |
| `DELETE` | `/clear-all` | Clear user nutrition data |

### Swiggy MCP (`/api/v1/swiggy`)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/status` | Check Swiggy MCP connection status |
| `GET` | `/auth/start` | Initiate OAuth 2.1 PKCE login flow |
| `GET` | `/auth/callback` | Handle OAuth callback and store tokens server-side |
| `DELETE` | `/disconnect` | Disconnect Swiggy session |
| `GET` | `/addresses` | Fetch saved delivery addresses |
| `POST` | `/search-restaurants` | Search restaurants via Swiggy MCP |
| `POST` | `/search-menu` | Search restaurant menu items |
| `POST` | `/recommend` | Rank Swiggy dishes against user nutrition gaps & goals |

---

## Frontend Routes

- `/login` — Sign in
- `/register` — Create an account
- `/` — Dashboard *(protected)*
- `/food-log` — Daily food logging *(protected)*
- `/meal-plan` — AI meal plan generation, feedback & swapping *(protected)*
- `/progress` — Nutrition progress charts & trends *(protected)*
- `/profile` — Dietary profile, goals & cultural preferences *(protected)*
- `/what-if` — Food swap simulator *(protected)*
- `/swiggy-search` — Swiggy MCP dish search & goal-based recommendations *(protected)*

---

## Testing & Verification

### Backend Tests
```bash
cd backend
pytest
```
With coverage:
```bash
pytest --cov=app
```

### AI Provider Connectivity Check
```bash
cd backend
python test_ai_connection.py
```

### Frontend Checks
```bash
cd frontend
npm run type-check
npm run lint
npm run build
```

---

## Security & Disclaimers

- **Secrets & Sessions:** Never commit `.env`, `backend/.env`, `frontend/.env`, or `.swiggy_sessions/`. These paths are excluded in `.gitignore`. Swiggy OAuth tokens are stored server-side only and are never exposed to the browser.
- **Health Disclaimer:** Nutrition targets, meal plans, What-If estimates, and Swiggy dish recommendation scores are heuristic decision aids intended for informational purposes only and are not clinically validated medical advice.
