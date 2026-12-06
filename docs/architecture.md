# System Architecture — Enterprise E-Commerce Data Intelligence Platform

## End-to-End Data Flow

```mermaid
flowchart TD
    A["Data Sources<br/>(CSV Files, REST API, Synthetic Generator, Optional Kafka)"] --> B["Ingestion Layer<br/>(csv_extractor.py, api_extractor.py, AWS S3 / Cloud Adapters)"]
    B --> C["Workflow Orchestration<br/>(Apache Airflow DAG: ecommerce_data_pipeline / Standalone CLI)"]
    C --> D["Data Processing & Cleaning<br/>(cleaning.py, transformations.py, Optional PySpark)"]
    D --> E["Data Quality Gate<br/>(validation.py, Great Expectations + Deterministic Suite)"]
    E --> F["Operational & Warehouse Storage<br/>(SQLite MVP, PostgreSQL Adapter, Snowflake ECOMMERCE_DB)"]
    F --> G["Analytics & Warehouse Modeling<br/>(dbt Staging/Intermediate/Marts + 12 SQL KPI Queries)"]
    G --> H["BI & Exports<br/>(Streamlit Dashboard, Power BI Star-Schema CSVs, Tableau Exports)"]
    F --> I["AI Business Analyst<br/>(Grounded SQL Context -> Gemini / OpenAI / Local Fallback)"]
```

## Architectural Principles

1. **Zero-Config Local MVP**: Runs completely offline on Windows 10/11 with Python 3.11+ and SQLite (`data/ecommerce.db`).
2. **Immutable Raw Zone**: `csv_extractor.py` never modifies source CSVs and archives timestamped raw snapshots under `data/raw/archive/`.
3. **Quarantine Over Silent Corruption**: Invalid dates, negative prices/quantities, missing `customer_id`, invalid payment statuses, and duplicate `order_id`s are isolated in `rejected_records` and `data/processed/rejected_ecommerce_sales.csv`.
4. **Verified AI Grounding**: `AIBusinessAnalyst` retrieves real aggregated metrics directly from SQLite and passes only verified numbers to Gemini/OpenAI or its deterministic local engine.
5. **Enterprise Extensibility**: Modular adapters for PostgreSQL, Snowflake (`ECOMMERCE_DB.RAW`, `STAGING`, `ANALYTICS`), dbt, Apache Airflow (Docker), PySpark, Kafka, AWS S3, Azure Blob, and GCS.
