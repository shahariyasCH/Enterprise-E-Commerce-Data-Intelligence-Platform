# Enterprise E-Commerce Data Intelligence Platform

An end-to-end **Data Engineering, Analytics Engineering, and Business Intelligence** platform for e-commerce sales analytics. Runs zero-config locally on Windows 10/11 with Python 3.11+ and SQLite, with production-ready adapters for **Apache Airflow**, **Snowflake**, **dbt**, **PostgreSQL**, **PySpark**, **AWS S3**, **Power BI / Tableau**, and **AI-Powered Business Insights**.

---

## Architecture Overview

See [docs/architecture.md](docs/architecture.md) for the full Mermaid system diagram and [docs/data_dictionary.md](docs/data_dictionary.md) for table/column definitions.

```text
DATA SOURCES (CSV / REST API / Synthetic Generator / Optional Kafka)
   --> INGESTION (Python, Pandas, Immutable Raw Archive, Optional AWS S3)
   --> ORCHESTRATION (Airflow DAG `ecommerce_data_pipeline` or Standalone CLI)
   --> PROCESSING (Cleaning, Deduplication, Category Standardization, Financial Formulas)
   --> QUALITY GATE (Great Expectations / Deterministic Suite + JSON & Markdown Reports)
   --> STORAGE (SQLite Operational MVP + PostgreSQL & Snowflake Adapters)
   --> TRANSFORMATION & ANALYTICS (dbt Models + 12 Curated SQL KPI Queries)
   --> BI & AI (Streamlit Dashboard, Power BI & Tableau Exports, AI Business Analyst)
```

---

## Windows PowerShell Quickstart (Zero-Config MVP)

Open PowerShell in the project root directory and run the following commands:

```powershell
# 1. Create virtual environment
python -m venv .venv

# 2. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Generate synthetic e-commerce dataset (1,200+ records with intentional data-quality defects)
python -m ingestion.data_generator

# 5. Execute ETL pipeline (or run all 8 DAG stages via native local orchestrator, no Docker needed)
python etl_pipeline.py
# Or:
python orchestrate_local.py

# 6. Execute SQL analytics suite (12 KPI queries -> data/processed/sql_kpi_report.json)
python -c "from analytics.kpi_calculations import run_all_sql_analytics; res = run_all_sql_analytics(); print(f'Executed {len(res)} SQL queries')"

# 7. Run automated unit & integration tests
pytest -v tests/

# 8. Launch interactive Streamlit BI dashboard (or run .\run_local.ps1 for steps 5-8)
streamlit run app.py
```

---

## Core Modules

| Folder / File | Purpose |
|---|---|
| `etl_pipeline.py` | Standalone end-to-end ETL runner with execution telemetry |
| `app.py` | Multi-section Streamlit BI Dashboard (Executive, Sales, Product, Customer, Regional, Marketing, Data Engineering, AI Analyst) |
| `ingestion/` | Synthetic data generator (`data_generator.py`), immutable CSV extractor (`csv_extractor.py`), REST API extractor (`api_extractor.py`), Cloud S3/Azure/GCS adapters (`cloud_storage.py`) |
| `processing/` | Data cleaning & quarantine (`cleaning.py`), financial & star-schema transforms (`transformations.py`), optional PySpark/Kafka (`spark_processing.py`) |
| `quality/` | Data quality validation suite (`validation.py`) & JSON/Markdown reports (`quality_report.py`) |
| `database/` | SQLite DDL (`schema.sql`), `SQLiteManager`, and optional `PostgresManager` |
| `analytics/sql/` | 12 curated SQL KPI scripts covering revenue, MoM trends, CLV, retention, AOV, margins, channels, discounts, and payments |
| `ai_analytics/` | `AIBusinessAnalyst` grounded strictly in SQLite metrics (Gemini / OpenAI / deterministic offline fallback) |
| `exports/` | Power BI star-schema CSVs (`exports/powerbi/`) and Tableau analytical CSVs (`exports/tableau/`) |
| `orchestration/airflow/` | Modular Airflow DAG `ecommerce_data_pipeline` with 8 tasks, retries, and failure callbacks |
| `warehouse/snowflake/` | Snowflake DDL (`ECOMMERCE_DB.RAW`, `STAGING`, `ANALYTICS`), Python connector, and warehouse loader |
| `dbt/` | dbt staging, intermediate, and mart SQL models (`fct_sales`, `dim_customers`, `dim_products`, `dim_dates`, `sales_performance`) + schema tests |

---

## Optional Enterprise Integrations

### 1. Snowflake & dbt Configuration
1. Copy `.env.example` to `.env` and populate `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE=ECOMMERCE_DB`, `SNOWFLAKE_SCHEMA=ANALYTICS`.
2. Install optional packages: `pip install snowflake-connector-python dbt-snowflake`.
3. Copy `dbt/profiles.yml.example` to `~/.dbt/profiles.yml`.
4. Initialize Snowflake objects and load curated SQLite tables:
   ```powershell
   python -c "from warehouse.snowflake.load_data import sync_sqlite_to_snowflake; print(sync_sqlite_to_snowflake())"
   cd dbt; dbt run; dbt test
   ```

### 2. Local Orchestration (No Docker Required)
Run the 8-stage pipeline orchestrator directly in Python with automatic per-task retries, or use the one-command Windows runner:
```powershell
python orchestrate_local.py
# Or run pipeline + tests + Streamlit in one step:
.\run_local.ps1
```

*(Optional Docker Compose templates are also included in `docker-compose.yml` for Linux/containerized environments if needed later.)*

### 3. AI Business Analyst (Gemini or OpenAI)
Set `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` to enable live LLM explanations. Without API keys, the platform automatically uses the deterministic local analyst grounded in verified SQLite queries.
