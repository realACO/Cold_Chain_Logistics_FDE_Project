# Cold Chain Logistics FDE

A Streamlit dispatch console for asking questions about fleet telemetry, live corridor weather, and cold-chain SOPs. The agent uses a Groq-hosted chat model, SQL Server for fleet data and audit logs, Pinecone for SOP retrieval, and either Google Gemini or a local Hugging Face model for embeddings.

## Architecture

- **UI:** Streamlit (`src/ui.py`)
- **Agent:** LangGraph with a Groq chat model (`src/orchestrator.py`)
- **Fleet telemetry and audit logs:** Microsoft SQL Server
- **SOP search:** Pinecone vector index
- **Embeddings:** Gemini through Google Generative AI when `GOOGLE_API_KEY` is set; otherwise a local Hugging Face model (defaults to `BAAI/bge-m3`)
- **Live corridor conditions:** Open-Meteo API

The chat model is hosted by Groq; the local model fallback is for embeddings, not chat generation.

## Requirements

- Windows for the commands below (Python **3.12**, Docker Desktop, and Git)
- Microsoft ODBC Driver 18 for SQL Server
- API credentials for Groq and Pinecone
- A Google API key to use Gemini embeddings (optional if using the local embedding fallback)

### Dependency note

`src/agent_tools.py` and `scripts/ingest_sop_pinecone.py` import `langchain_google_genai`, but `langchain-google-genai` is not currently listed in `requirements.txt`. A fresh environment may therefore fail to start. Resolve the package-version compatibility with the existing LangChain/LangSmith pins before relying on a fresh install.

## Setup

### 1. Create and activate a virtual environment

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Install the Microsoft ODBC Driver 18 separately; `pyodbc` in `requirements.txt` is only the Python connector.

### 2. Configure environment variables

Create a `.env` file in the repository root. Keep it private and do not commit API keys or passwords.

```dotenv
GROQ_API_KEY=your_groq_api_key
PINECONE_API_KEY=your_pinecone_api_key
GOOGLE_API_KEY=your_google_api_key

SQL_SERVER_HOST=localhost
SQL_SERVER_PORT=1433
SQL_AGENT_USER=your_read_only_sql_user
SQL_AGENT_PASSWORD=your_read_only_sql_password
SQL_ADMIN_USER=your_sql_admin_user
SQL_ADMIN_PASSWORD=your_sql_admin_password

Local_Embeddings_Model=BAAI/bge-m3
```

`GROQ_API_KEY`, `PINECONE_API_KEY`, `SQL_AGENT_USER`, and `SQL_AGENT_PASSWORD` are required for the dispatch console. `SQL_ADMIN_USER` and `SQL_ADMIN_PASSWORD` are needed for database setup, data ingestion, and the admin audit-log view. `GOOGLE_API_KEY` selects Gemini embeddings; without it, the application falls back to local embeddings. The runtime and SOP ingestion script must use the same embedding provider so they use the same Pinecone index.

### 3. Start SQL Server

For a first-time local setup, start SQL Server in Docker with a persistent volume. Replace the password placeholder with a strong password that meets SQL Server's requirements:

```powershell
docker run -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=YOUR_STRONG_PASSWORD" -p 127.0.0.1:1433:1433 -v mssql_data:/var/opt/mssql --name legacy-mssql -d mcr.microsoft.com/mssql/server:2022-latest
```

Wait for SQL Server to finish starting before connecting. On later runs, open Docker Desktop and start the existing `legacy-mssql` container, or run:

```powershell
docker start legacy-mssql
```

The named volume preserves database files if the container is removed and recreated. Do not publish SQL Server's port to the public internet.

### 4. Load telemetry and configure the database

1. Run `scripts/ingest_legacy_data.py` with working SQL admin credentials in `.env`. It loads `data/raw/dynamic_supply_chain_logistics_dataset.csv` into the raw fleet table. It replaces that table when run again.
2. Execute `scripts/setup_security_and_view.sql` against the SQL Server as an administrator. This creates the fleet view and the restricted agent login.
3. Create `FDE_VIEWS.AgentAuditLog` and grant the agent user insert access. The SQL and steps are in `docs/instrutions.md`.

**Review `scripts/setup_security_and_view.sql` before running it:** it currently contains a demo login password. Replace it with a strong, unique password and set the matching value in `.env`; do not commit real credentials.

### 5. Ingest SOP documents

Put supported SOP files (`.md`, `.txt`, `.pdf`, `.csv`, or `.xlsx`) in `data/policy`, then run:

```powershell
python scripts\ingest_sop_pinecone.py
```

The script creates or updates the Pinecone index and tracks processed file hashes in `data/cache/ingestion_hash_cache.json`. Run it again when SOP files change.

### 6. Run the application

```powershell
streamlit run src\ui.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`.

Example question:

> Find any active shipments near Los Angeles (Latitude ~33.8, Longitude ~-118.1). Check the local weather there, and tell me if the current cargo temperature violates the SOP for fresh perishables.

## Useful commands

```powershell
# Check whether the database container is running
docker ps

# Stop SQL Server without deleting the container or its data
docker stop legacy-mssql

# Start it again later
docker start legacy-mssql

# Run the command-line agent instead of the Streamlit UI
python src\orchestrator.py
```

## Deployment notes

The app cannot reach a SQL Server container running on your own computer when deployed to a separate host. The database must be hosted somewhere reachable by the app, or the database code and SQL Server-specific queries/schema must be migrated. A hosted deployment also needs the ODBC Driver 18, secure secret configuration, and persistent storage for database state. Streamlit Community Cloud does not make a local Docker database available to the app.
