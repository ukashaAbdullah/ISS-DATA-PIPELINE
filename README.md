# ISS Orbital Tracker & Crew Monitor — Group Bugs

Project 1: **ETL + EDA Pipeline** built with Python, Requests, Pydantic v2, Pandas, SQLite, Plotly, and Streamlit.
The HTML/CSS hero banner is embedded directly inside `app.py` (no separate `index.html` file required).

## 1. Project Description (Rubric Requirements)

- **Dataset Choice:** Uses the public **Open-Notify API** (`http://api.open-notify.org/iss-now.json` for live ISS coordinates and `http://api.open-notify.org/astros.json` for active astronauts in space). Chosen because it provides free, real-time geospatial and categorical JSON data with no API key required—ideal for live ETL ingestion, validation, and exploratory analysis.
- **Storage Destination:** Validated records are loaded into a local **SQLite** database (`iss_data.db`) with four tables:
  - `positions`: Deduplicated timestamped coordinates (`UNIQUE timestamp`, indexed).
  - `crew`: Latest active astronaut manifest with UTC `fetched_at` metadata.
  - `crew_history`: Snapshot counts per spacecraft over time.
  - `etl_runs`: Pipeline observability log (status, API latency in ms, inserted flag, errors).
- **Planned Structured EDA:**
  1. **Geospatial Trajectory & Coverage:** Flat Natural Earth and 3D Orthographic globe maps with `±180°` antimeridian break handling, hemisphere quadrants, and latitude-band coverage.
  2. **Ground-Track Speed & Gap Auditing:** Haversine distance and speed calculations (`R = 6779 km`), excluding gaps > 5 minutes, with 3-point moving averages and histogram/boxplot outlier checks.
  3. **Data Quality Audit:** Missing values, duplicate timestamps, and API-reported vs unique crew count reconciliation.
  4. **Crew Analytics:** Spacecraft breakdown and longitudinal snapshot trends.

## 2. Folder Structure

```text
├── .streamlit/
│   └── config.toml        # Cohesive dark space Streamlit theme
├── app.py                 # Streamlit dashboard + inline HTML/CSS hero banner
├── etl.py                 # Extract, validate, transform, load & observability
├── models.py              # Strict Pydantic v2 schemas
├── requirements.txt       # Python dependencies
└── README.md
```

## 3.. Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 4. Deploy on Streamlit Community Cloud

1. Unzip this archive and push all files (including `.streamlit/config.toml`) to the root of your GitHub repository.
2. Open **share.streamlit.io** -> **Create app** -> select your repository and branch (`main`).
3. Set **Main file path** to `app.py` and click **Deploy**.
4. Once live, click **Collect 5 Points (5s apart)** to populate your orbital path, speed chart, and EDA tabs.    
