import time

import pandas as pd
import plotly.express as px
import streamlit as st

from etl import (
    MAX_SPEED_GAP_SEC,
    MIN_SPEED_GAP_SEC,
    add_antimeridian_breaks,
    clear_positions,
    fetch_and_store,
    get_eda_data,
)

st.set_page_config(
    page_title="ISS Orbital Tracker | Group Bugs",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Inline HTML/CSS hero banner (no external index.html file required)
HERO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <style>
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 4px 2px 6px 2px;
      background: transparent;
      font-family: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
      color: #ffffff;
      overflow: hidden;
    }
    .hero {
      position: relative;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 24px;
      padding: 22px 28px;
      border-radius: 16px;
      background:
        radial-gradient(circle at 86% 24%, rgba(56, 189, 248, 0.22), transparent 44%),
        radial-gradient(circle at 12% 88%, rgba(99, 102, 241, 0.22), transparent 48%),
        linear-gradient(135deg, #060b19 0%, #0f172a 55%, #111c38 100%);
      border: 1px solid rgba(56, 189, 248, 0.30);
      box-shadow: 0 10px 26px rgba(2, 6, 23, 0.50);
    }
    .stars {
      position: absolute;
      inset: 0;
      background-image:
        radial-gradient(1.2px 1.2px at 14% 25%, rgba(255,255,255,0.7), transparent),
        radial-gradient(1.5px 1.5px at 31% 72%, rgba(186,230,253,0.55), transparent),
        radial-gradient(1px 1px at 53% 16%, rgba(255,255,255,0.55), transparent),
        radial-gradient(1.2px 1.2px at 72% 80%, rgba(165,180,252,0.55), transparent),
        radial-gradient(1.5px 1.5px at 89% 32%, rgba(255,255,255,0.65), transparent),
        radial-gradient(1px 1px at 44% 52%, rgba(125,211,252,0.45), transparent);
      pointer-events: none;
    }
    .content {
      position: relative;
      z-index: 1;
      max-width: 74%;
    }
    .status-row {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 10px;
    }
    .live-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 4px 11px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: #6ee7b7;
      background: rgba(16, 185, 129, 0.14);
      border: 1px solid rgba(52, 211, 153, 0.42);
    }
    .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #34d399;
      box-shadow: 0 0 10px #34d399;
      animation: pulse 1.8s infinite;
    }
    .team-tag {
      font-size: 12px;
      color: #e2e8f0;
      letter-spacing: 0.03em;
    }
    h1 {
      margin: 0 0 8px 0;
      font-size: clamp(22px, 2.8vw, 30px);
      font-weight: 750;
      letter-spacing: -0.02em;
      background: linear-gradient(90deg, #f8fafc 0%, #7dd3fc 52%, #38bdf8 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    p {
      margin: 0 0 14px 0;
      font-size: 13.5px;
      line-height: 1.5;
      color: #e2e8f0;
    }
    .badges {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
    }
    .badge {
      padding: 4px 10px;
      border-radius: 8px;
      font-size: 11.5px;
      font-weight: 600;
      line-height: 1.2;
      white-space: nowrap;
      color: #bae6fd;
      background: rgba(30, 41, 59, 0.92);
      border: 1px solid rgba(125, 211, 252, 0.30);
    }
    .radar-wrap {
      position: relative;
      z-index: 1;
      flex-shrink: 0;
      width: 142px;
      height: 142px;
    }
    .sat-group {
      transform-origin: 71px 71px;
      animation: orbit 9s linear infinite;
    }
    @keyframes orbit {
      from { transform: rotate(0deg); }
      to { transform: rotate(360deg); }
    }
    @keyframes pulse {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.4; transform: scale(0.85); }
    }
    @media (max-width: 680px) {
      .hero { padding: 18px; }
      .content { max-width: 100%; }
      .radar-wrap { display: none; }
    }
  </style>
</head>
<body>
  <div class="hero">
    <div class="stars"></div>
    <div class="content">
      <div class="status-row">
        <span class="live-pill"><span class="dot"></span>Live Telemetry</span>
        <span class="team-tag">Group: Bugs &bull; Project 1: ETL + EDA Pipeline</span>
      </div>
      <h1>ISS Orbital Tracker &amp; Crew Monitor</h1>
      <p>
        End-to-end pipeline extracting live station coordinates and astronaut manifests,
        validating via Pydantic v2, transforming with Pandas, persisting in SQLite, and running structured EDA.
      </p>
      <div class="badges">
        <span class="badge">Open-Notify API</span>
        <span class="badge">Pydantic v2</span>
        <span class="badge">Pandas</span>
        <span class="badge">SQLite</span>
        <span class="badge">Plotly</span>
      </div>
    </div>
    <div class="radar-wrap" aria-hidden="true">
      <svg viewBox="0 0 142 142" width="142" height="142">
        <defs>
          <radialGradient id="earthGrad" cx="35%" cy="35%" r="65%">
            <stop offset="0%" stop-color="#38bdf8" />
            <stop offset="55%" stop-color="#0284c7" />
            <stop offset="100%" stop-color="#0f172a" />
          </radialGradient>
        </defs>
        <circle cx="71" cy="71" r="63" fill="none" stroke="rgba(56,189,248,0.18)" stroke-dasharray="4 5" />
        <ellipse cx="71" cy="71" rx="58" ry="26" transform="rotate(-24 71 71)" fill="none" stroke="rgba(56,189,248,0.52)" stroke-width="1.4" />
        <ellipse cx="71" cy="71" rx="58" ry="26" transform="rotate(32 71 71)" fill="none" stroke="rgba(129,140,248,0.22)" stroke-width="1" stroke-dasharray="3 4" />
        <circle cx="71" cy="71" r="28" fill="url(#earthGrad)" stroke="rgba(186,230,253,0.48)" stroke-width="1" />
        <circle cx="71" cy="71" r="28" fill="none" stroke="rgba(56,189,248,0.22)" stroke-width="6" />
        <g class="sat-group">
          <circle cx="123" cy="71" r="5" fill="#fb7185" />
          <circle cx="123" cy="71" r="9.5" fill="none" stroke="rgba(251,113,133,0.55)" stroke-width="1.5" />
        </g>
      </svg>
    </div>
  </div>
</body>
</html>"""

# Dark mission-control styling with crisp white text everywhere
st.markdown(
    """
    <style>
      .stApp {
        background-color: #060b19;
        color: #ffffff;
      }
      header[data-testid="stHeader"] {
        background: #060b19;
      }
      .block-container {
        padding-top: 3.5rem;
        padding-bottom: 2.2rem;
        max-width: 1320px;
      }
      /* General headings & markdown text */
      .stApp h1, .stApp h2, .stApp h3, .stApp h4,
      .stMarkdown, .stMarkdown p, .stMarkdown li {
        color: #ffffff !important;
      }
      /* Captions */
      div[data-testid="stCaptionContainer"],
      div[data-testid="stCaptionContainer"] * {
        color: #e2e8f0 !important;
      }
      /* Metric Cards */
      div[data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.88), rgba(17, 28, 56, 0.72));
        border: 1px solid rgba(56, 189, 248, 0.28);
        border-radius: 14px;
        padding: 14px 18px;
        box-shadow: 0 6px 20px rgba(2, 6, 23, 0.35);
      }
      div[data-testid="stMetric"] label,
      div[data-testid="stMetric"] label * {
        color: #e2e8f0 !important;
        font-size: 0.84rem !important;
        letter-spacing: 0.03em;
      }
      div[data-testid="stMetricValue"],
      div[data-testid="stMetricValue"] * {
        color: #ffffff !important;
        font-weight: 700 !important;
      }
      div[data-testid="stMetricDelta"] svg {
        display: none;
      }
      /* Tabs - Force crisp white for unselected, cyan for hover/active */
      div[data-testid="stTabs"] button,
      div[data-testid="stTabs"] button *,
      button[role="tab"],
      button[role="tab"] *,
      button[data-baseweb="tab"],
      button[data-baseweb="tab"] * {
        color: #ffffff !important;
        opacity: 1 !important;
        font-size: 0.95rem !important;
        font-weight: 600 !important;
      }
      div[data-testid="stTabs"] button:hover,
      div[data-testid="stTabs"] button:hover *,
      button[role="tab"]:hover,
      button[role="tab"]:hover * {
        color: #38bdf8 !important;
      }
      div[data-testid="stTabs"] button[aria-selected="true"],
      div[data-testid="stTabs"] button[aria-selected="true"] *,
      button[role="tab"][aria-selected="true"],
      button[role="tab"][aria-selected="true"] * {
        color: #38bdf8 !important;
      }
      div[data-baseweb="tab-highlight"] {
        background-color: #38bdf8 !important;
      }
      div[data-baseweb="tab-border"] {
        background-color: rgba(148, 163, 184, 0.30) !important;
      }
      /* Radio buttons & Checkboxes */
      div[data-testid="stRadio"] *,
      div[data-testid="stCheckbox"] * {
        color: #ffffff !important;
      }
      /* Multiselect label */
      div[data-testid="stMultiSelect"] label,
      div[data-testid="stMultiSelect"] label * {
        color: #ffffff !important;
      }
      /* Expanders */
      div[data-testid="stExpander"] {
        border: 1px solid rgba(56, 189, 248, 0.22);
        border-radius: 12px;
        background: rgba(15, 23, 42, 0.45);
      }
      div[data-testid="stExpander"] summary,
      div[data-testid="stExpander"] summary * {
        color: #ffffff !important;
      }
      /* Secondary & Download buttons */
      button[kind="secondary"],
      div[data-testid="stDownloadButton"] button {
        background-color: #1e293b !important;
        color: #ffffff !important;
        border: 1px solid rgba(56, 189, 248, 0.35) !important;
      }
      button[kind="secondary"]:hover,
      div[data-testid="stDownloadButton"] button:hover {
        border-color: #38bdf8 !important;
        color: #38bdf8 !important;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# Shared high-contrast Plotly styling helper
def style_plotly_dark(fig, height=300, show_legend=True):
    fig.update_layout(
        height=height,
        showlegend=show_legend,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,23,42,0.5)",
        font=dict(color="#ffffff", size=12),
        legend=dict(
            font=dict(color="#ffffff"),
            title_font=dict(color="#ffffff"),
        ),
        xaxis=dict(
            tickfont=dict(color="#ffffff"),
            title_font=dict(color="#ffffff"),
            gridcolor="rgba(148,163,184,0.16)",
        ),
        yaxis=dict(
            tickfont=dict(color="#ffffff"),
            title_font=dict(color="#ffffff"),
            gridcolor="rgba(148,163,184,0.16)",
        ),
    )
    return fig

# Render inline hero banner
st.components.v1.html(HERO_HTML, height=225, scrolling=False)

# Action Control Bar
ctrl_c1, ctrl_c2, ctrl_c3 = st.columns([1.35, 1.65, 3.0])
with ctrl_c1:
    if st.button("Fetch 1 Live Snapshot", use_container_width=True, type="primary"):
        with st.spinner("Fetching live telemetry from Open-Notify..."):
            try:
                res = fetch_and_store(include_crew=True)
                if res["pos_inserted"]:
                    st.success(
                        f"Saved new point ({res['utc_time']} UTC) | "
                        f"ISS: {res['iss_latency_ms']} ms"
                    )
                else:
                    st.info(
                        f"Timestamp {res['utc_time']} UTC already stored (duplicate skipped)."
                    )
            except Exception as exc:
                st.error(f"ETL Error: {exc}")

with ctrl_c2:
    if st.button("Collect 5 Points (10s apart)", use_container_width=True):
        prog = st.progress(0, text="Starting 5-point live burst...")
        inserted = 0
        try:
            for i in range(5):
                res = fetch_and_store(include_crew=(i == 0))
                if res["pos_inserted"]:
                    inserted += 1
                prog.progress(
                    (i + 1) / 5,
                    text=f"Sample {i + 1}/5 ({res['utc_time']} UTC | {res['iss_latency_ms']} ms)",
                )
                if i < 4:
                    time.sleep(10)
            prog.empty()
            st.success(f"Burst complete: {inserted} unique new ISS positions saved.")
        except Exception as exc:
            prog.empty()
            st.error(f"Burst Error: {exc}")

with ctrl_c3:
    st.caption(
        "Tip: Click **Collect 5 Points** during demos to build a smoother trajectory and "
        f"speed chart. Gaps under {MIN_SPEED_GAP_SEC}s or over {MAX_SPEED_GAP_SEC // 60} min "
        "are excluded from speed math to reduce rounding spikes and orbital chord distortion."
    )

# Load enriched data from SQLite
df, crew_df, crew_hist_df, runs_df = get_eda_data()

if df.empty:
    st.info(
        "Database is currently empty. Click **Fetch 1 Live Snapshot** or "
        "**Collect 5 Points (10s apart)** above to record real-time ISS telemetry."
    )
    if not runs_df.empty:
        with st.expander("Recent ETL Run Log"):
            st.dataframe(runs_df, use_container_width=True, hide_index=True)
    st.stop()

latest = df.iloc[-1]
valid_speeds = df["speed_kmh"].dropna()
latest_speed_str = f"{valid_speeds.iloc[-1]:,.1f}" if not valid_speeds.empty else "N/A"
speed_delta_str = None
if len(valid_speeds) >= 2:
    last_speed_idx = valid_speeds.index[-1]
    last_ma3 = df.loc[last_speed_idx, "speed_ma3"]
    if pd.notna(last_ma3):
        diff_ma = float(valid_speeds.iloc[-1] - last_ma3)
        speed_delta_str = f"{diff_ma:+.1f} vs MA-3"

crew_count = len(crew_df) if not crew_df.empty else 0
craft_total = int(crew_df["craft"].nunique()) if not crew_df.empty else 0

# Hero KPI Strip
m1, m2, m3, m4 = st.columns(4)
m1.metric("Latitude", f"{latest['lat']:.3f}°", f"{latest['lat_hemi']}ern Hemisphere", delta_color="off")
m2.metric("Longitude", f"{latest['lon']:.3f}°", f"{latest['lon_hemi']}ern Hemisphere", delta_color="off")
m3.metric("Ground-Track Speed (km/h)", latest_speed_str, speed_delta_str, delta_color="off")
m4.metric(
    "Humans in Space",
    crew_count,
    f"{craft_total} spacecraft" if craft_total else None,
    delta_color="off",
)

st.caption(
    f"Latest UTC reading: **{latest['utc_time']}** | Stored points: **{len(df)}** | "
    f"Valid speed segments: **{len(valid_speeds)}**"
)

tab_map, tab_eda, tab_crew, tab_docs = st.tabs(
    ["Live Trajectory", "Structured EDA", "Crew Manifest", "Pipeline & Description"]
)

# ── TAB 1: LIVE TRAJECTORY & SPEED ───────────────────────────────────────────
with tab_map:
    map_head_l, map_head_m, map_head_r = st.columns([2.6, 1.4, 2.0])
    with map_head_l:
        st.subheader("ISS Orbital Trajectory")
    with map_head_m:
        auto_zoom = st.checkbox("Zoom to track", value=False)
    with map_head_r:
        proj_choice = st.radio(
            "Map View",
            options=["Natural Earth (Flat)", "3D Rotating Globe"],
            horizontal=True,
            label_visibility="collapsed",
        )
    projection = "orthographic" if "Globe" in proj_choice else "natural earth"

    map_df = add_antimeridian_breaks(df)
    fig_map = px.line_geo(
        map_df,
        lat="lat",
        lon="lon",
        hover_data=["utc_time", "speed_kmh"],
        projection=projection,
    )
    fig_map.update_traces(
        mode="lines+markers",
        line=dict(color="#22d3ee", width=2.5),
        marker=dict(size=5, color="#38bdf8"),
        name="Flight Path",
        showlegend=True,
    )
    fig_map.add_scattergeo(
        lat=[latest["lat"]],
        lon=[latest["lon"]],
        text=[f"ISS @ {latest['utc_time']} UTC ({latest['lat']:.2f}°, {latest['lon']:.2f}°)"],
        hoverinfo="text",
        mode="markers",
        marker=dict(
            size=11,
            color="#fb7185",
            line=dict(color="#ffffff", width=2),
        ),
        name="Current ISS",
    )
    geo_cfg = dict(
        showland=True,
        landcolor="#1e293b",
        showocean=True,
        oceancolor="#0a192f",
        showcoastlines=True,
        coastlinecolor="#38bdf8",
        showcountries=True,
        countrycolor="#334155",
        bgcolor="rgba(0,0,0,0)",
    )
    if projection == "orthographic":
        geo_cfg["projection_rotation"] = dict(
            lat=float(latest["lat"]),
            lon=float(latest["lon"]),
        )
    elif auto_zoom and len(df) >= 2:
        geo_cfg["fitbounds"] = "locations"
    fig_map.update_geos(**geo_cfg)
    fig_map.update_layout(
        height=430,
        margin=dict(l=0, r=0, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#ffffff"),
        uirevision="iss-map-state",
        legend=dict(orientation="h", y=1.02, x=0, font=dict(color="#ffffff")),
    )
    st.plotly_chart(fig_map, use_container_width=True, theme=None)

    st.subheader("Ground-Track Speed & 3-Point Moving Average")
    speed_data = df.dropna(subset=["speed_kmh"])
    if not speed_data.empty:
        fig_spd = px.line(
            speed_data,
            x="utc_time",
            y=["speed_kmh", "speed_ma3"],
            markers=True,
            color_discrete_map={"speed_kmh": "#38bdf8", "speed_ma3": "#fb7185"},
            labels={"value": "Speed (km/h)", "utc_time": "UTC Time", "variable": "Series"},
        )
        trace_labels = {
            "speed_kmh": "Ground-Track Speed",
            "speed_ma3": "3-Point Moving Avg",
        }
        fig_spd.for_each_trace(lambda t: t.update(name=trace_labels.get(t.name, t.name)))
        style_plotly_dark(fig_spd, height=300, show_legend=True)
        fig_spd.update_layout(
            legend=dict(orientation="h", y=1.12, x=0, font=dict(color="#ffffff"), title_font=dict(color="#ffffff")),
            xaxis=dict(showgrid=False, tickfont=dict(color="#ffffff"), title_font=dict(color="#ffffff")),
        )
        st.plotly_chart(fig_spd, use_container_width=True, theme=None)
    else:
        st.caption(
            f"Record at least 2 points spaced {MIN_SPEED_GAP_SEC}s to {MAX_SPEED_GAP_SEC // 60} min apart "
            "to compute and plot ground-track speed."
        )

# ── TAB 2: STRUCTURED EDA ────────────────────────────────────────────────────
with tab_eda:
    st.subheader("Data Quality & Pipeline Audit")
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Total Tracked Points", len(df))
    q2.metric("Missing Lat/Lon", int(df[["lat", "lon"]].isna().sum().sum()))
    q3.metric("Duplicate Timestamps", int(df["timestamp"].duplicated().sum()))
    q4.metric("Valid Speed Segments", len(valid_speeds))

    st.subheader("Descriptive Statistics (`df.describe()`)")
    num_cols = [c for c in ["lat", "lon", "dt_sec", "distance_km", "speed_kmh"] if c in df.columns]
    st.dataframe(df[num_cols].describe().round(2), use_container_width=True)

    e1, e2 = st.columns(2)
    with e1:
        st.subheader("Hemisphere Quadrant Distribution")
        hemi_counts = (
            df.groupby(["lat_hemi", "lon_hemi"], as_index=False)
            .size()
            .rename(columns={"size": "points"})
        )
        hemi_counts["quadrant"] = hemi_counts["lat_hemi"] + " / " + hemi_counts["lon_hemi"]
        fig_hemi = px.bar(
            hemi_counts,
            x="quadrant",
            y="points",
            text="points",
            color="quadrant",
            color_discrete_sequence=["#38bdf8", "#818cf8", "#2dd4bf", "#fb7185"],
        )
        fig_hemi.update_traces(textfont=dict(color="#ffffff"))
        style_plotly_dark(fig_hemi, height=300, show_legend=False)
        st.plotly_chart(fig_hemi, use_container_width=True, theme=None)

    with e2:
        st.subheader("Latitude Band Coverage")
        band_counts = df["lat_band"].value_counts().reset_index()
        band_counts.columns = ["band", "points"]
        fig_band = px.bar(
            band_counts,
            x="band",
            y="points",
            text="points",
            color="band",
            color_discrete_sequence=["#22d3ee", "#6366f1", "#f472b6"],
        )
        fig_band.update_traces(textfont=dict(color="#ffffff"))
        style_plotly_dark(fig_band, height=300, show_legend=False)
        st.plotly_chart(fig_band, use_container_width=True, theme=None)

    st.subheader("Ground-Track Speed Distribution (Outlier Check)")
    if not valid_speeds.empty:
        fig_hist = px.histogram(
            df.dropna(subset=["speed_kmh"]),
            x="speed_kmh",
            nbins=15,
            marginal="box",
            color_discrete_sequence=["#38bdf8"],
            labels={"speed_kmh": "Ground-Track Speed (km/h)"},
        )
        style_plotly_dark(fig_hist, height=300, show_legend=False)
        st.plotly_chart(fig_hist, use_container_width=True, theme=None)
    else:
        st.caption(
            f"Collect multiple points spaced {MIN_SPEED_GAP_SEC}s to {MAX_SPEED_GAP_SEC // 60} min apart "
            "to inspect the speed histogram and boxplot."
        )

    with st.expander("View Raw Enriched Positions Table"):
        st.dataframe(df.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)

    dl_col, rst_col = st.columns([2, 1])
    with dl_col:
        st.download_button(
            "Download Positions EDA CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="iss_positions_eda.csv",
            mime="text/csv",
        )
    with rst_col:
        with st.expander("Reset Track Data"):
            if st.button("Clear Positions Table", type="secondary"):
                clear_positions()
                st.rerun()

# ── TAB 3: CREW MANIFEST ─────────────────────────────────────────────────────
with tab_crew:
    st.subheader("Active Crew by Spacecraft")
    if not crew_df.empty:
        craft_counts = crew_df["craft"].value_counts().reset_index()
        craft_counts.columns = ["craft", "count"]
        fig_crew = px.bar(
            craft_counts,
            x="craft",
            y="count",
            text="count",
            color="craft",
            color_discrete_sequence=["#38bdf8", "#a78bfa", "#34d399"],
        )
        fig_crew.update_traces(textfont=dict(color="#ffffff"))
        style_plotly_dark(fig_crew, height=290, show_legend=False)
        st.plotly_chart(fig_crew, use_container_width=True, theme=None)

        selected_crafts = st.multiselect(
            "Filter by Spacecraft",
            options=sorted(crew_df["craft"].unique()),
            default=sorted(crew_df["craft"].unique()),
        )
        filtered_crew = crew_df[crew_df["craft"].isin(selected_crafts)]
        display_cols = [c for c in ["name", "craft", "fetched_at"] if c in filtered_crew.columns]
        st.dataframe(filtered_crew[display_cols], use_container_width=True, hide_index=True)

        if "total_in_space" in crew_df.columns and pd.notna(crew_df["total_in_space"].iloc[0]):
            api_num = int(crew_df["total_in_space"].iloc[0])
            if api_num != len(crew_df):
                st.warning(
                    f"API reported total={api_num}, unique records stored={len(crew_df)}."
                )
    else:
        st.info("No crew records loaded yet. Click **Fetch 1 Live Snapshot** to pull the roster.")

    if not crew_hist_df.empty:
        st.subheader("Crew Snapshot History")
        fig_hist_crew = px.line(
            crew_hist_df,
            x="fetched_at",
            y="crew_count",
            color="craft",
            markers=True,
        )
        style_plotly_dark(fig_hist_crew, height=280, show_legend=True)
        st.plotly_chart(fig_hist_crew, use_container_width=True, theme=None)

# ── TAB 4: PIPELINE DOCS & BENCHMARK OBSERVABILITY ───────────────────────────
with tab_docs:
    st.markdown(
        """
        ### Dataset Choice
        Uses the public **Open-Notify API** (`iss-now.json` and `astros.json`) because it provides free,
        real-time geospatial coordinates and active human spaceflight rosters with zero API-key setup—ideal
        for repeatable live ETL ingestion, strict schema validation, and geospatial/time-series EDA.

        ### Storage Target
        Validated records are loaded into a local **SQLite** database (`iss_data.db`) across four indexed tables:
- `positions`: Deduplicated timestamped ISS coordinates (`UNIQUE timestamp`).
- `crew`: Latest active astronaut manifest with `fetched_at` UTC metadata.
- `crew_history`: Snapshot counts per spacecraft for longitudinal tracking.
- `etl_runs`: Pipeline observability log capturing run status, API latency (ms), and error messages.

        ### Structured EDA Performed
1. **Geospatial Trajectory & Coverage:** Flat/3D globe mapping with ±180° antimeridian break handling, hemisphere quadrants, and latitude-band distribution.
2. **Orbital Speed & Gap Auditing:** Haversine ground-track speed (excluding gaps < 8s or > 5 min), 3-point moving average, and histogram/box-plot outlier inspection.
3. **Data Quality Verification:** Null checks, duplicate timestamp audits, and API-reported vs unique crew count reconciliation.
4. **Crew Analytics:** Spacecraft breakdown and longitudinal crew snapshot history.
        """
    )

    st.subheader("Live ETL Pipeline Benchmark Metrics")
    if not runs_df.empty:
        total_runs = len(runs_df)
        ok_runs = int((runs_df["status"] == "success").sum())
        success_rate = round((ok_runs / total_runs) * 100.0, 1)
        avg_iss_ms = runs_df["iss_latency_ms"].dropna().mean()
        avg_crew_ms = runs_df["crew_latency_ms"].dropna().mean()

        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Total ETL Runs", total_runs)
        b2.metric("Success Rate", f"{success_rate}%")
        b3.metric("Avg ISS Fetch (ms)", f"{avg_iss_ms:.1f}" if pd.notna(avg_iss_ms) else "N/A")
        b4.metric("Avg Crew Fetch (ms)", f"{avg_crew_ms:.1f}" if pd.notna(avg_crew_ms) else "N/A")

        st.dataframe(runs_df.head(15), use_container_width=True, hide_index=True)
    else:
        st.caption("Run at least one live fetch to populate ETL observability metrics.")
