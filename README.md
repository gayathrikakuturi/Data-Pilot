# DataPilot 🚀

**Autonomous Multi-Agent AI Business Intelligence Platform**

> Upload a CSV or Excel dataset → Get an auto-generated interactive dashboard → Investigate your data through natural-language conversation.

---

## Architecture

```
User Upload → Preprocessing → Quality Agent → Dataset Agent → Dashboard Agent
                                                                      ↓
                                                        Interactive Dashboard
                                                                      ↓
                                                              AI Chatbot
                                                                      ↓
                                              Supervisor → Analysis Agents (SQL/Pandas, Stats, Trend, Category, Region, Product)
                                                                      ↓
                                                            Insight Agent
                                                                      ↓
                                                            Critic Agent (validates)
                                                                      ↓
                                                         PASS → Dashboard Update
                                                         FAIL → Re-analyze (max 2 retries)
```

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python 3.9 + Flask |
| Agent Orchestration | LangGraph |
| LLM | Groq (`llama-3.3-70b-versatile`) |
| Database | PostgreSQL + SQLAlchemy |
| Data Processing | Pandas + NumPy + SciPy |
| Charts | Plotly.js |
| Frontend | Vanilla HTML/CSS/JS |

## Setup

### 1. (Recommended) Create a virtual environment

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### 2. Install dependencies

```bash
# Windows — install greenlet pre-built binary FIRST (avoids C++ Build Tools error):
pip install greenlet --only-binary=:all:

# Then install everything else:
pip install -r requirements.txt
```

> **Windows note:** `greenlet` (required by SQLAlchemy 2.x) needs C++ Build Tools to compile from source.
> Running `pip install greenlet --only-binary=:all:` first avoids this entirely by using a pre-built wheel.

### 3. Configure environment variables

```bash
# Windows:
copy .env.example .env

# macOS/Linux:
cp .env.example .env
```

Edit `.env` with your values:
```env
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/datapilot
SECRET_KEY=any_random_string_here
```

### 4. Create the PostgreSQL database

```sql
CREATE DATABASE datapilot;
```

### 5. Run the app

```bash
python run.py
```

Open **http://localhost:5000**

### 6. Run tests

```bash
pytest tests/ -v
```

## Usage

1. **Upload** — Drop a CSV or Excel file on the home page (or use the sample dataset)
2. **Dashboard** — Auto-generated KPIs, charts, and filters appear instantly
3. **Chat** — Ask natural-language questions like:
   - *"Why did profit decrease in Q3?"*
   - *"Which products have the highest margin?"*
   - *"Compare revenue by region"*
   - *"Is there a correlation between discount and profit?"*

## Project Structure

```
DataPilot/
├── app/
│   ├── agents/       # 13 specialized agents
│   ├── graph/        # LangGraph state + workflow
│   ├── tools/        # Deterministic Pandas/SQL/Stats tools
│   ├── services/     # Preprocessing, quality, dataset CRUD
│   ├── models/       # SQLAlchemy ORM models
│   └── routes/       # Flask API blueprints
├── frontend/
│   ├── templates/    # index.html, dashboard.html
│   └── static/       # CSS + JS
├── data/
│   └── sample/       # sales_data.csv (5000 rows)
└── tests/
```

## Agentic AI Concepts Demonstrated

- ✅ Multi-Agent Workflow (LangGraph)
- ✅ Supervisor → Tool Calling → Structured Outputs
- ✅ Shared State across all agents
- ✅ Conditional Routing
- ✅ Reflection / Criticism (Critic Agent)
- ✅ Self-Correction (retry loop)
- ✅ Conversational Context
- ✅ Dynamic UI driven by agent outputs
- ✅ LLM + Deterministic split (LLM plans, Python calculates)
