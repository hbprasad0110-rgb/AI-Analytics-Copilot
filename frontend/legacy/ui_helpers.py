from __future__ import annotations

from html import escape

import requests
import streamlit as st

from auth_helpers import get_api_url, is_authenticated


def apply_theme():
    st.markdown(
        """
        <style>
        :root {
            --copilot-brand: #211096;
            --copilot-brand-2: #3f35b3;
            --copilot-cyan: #47d4ed;
            --copilot-teal: #087987;
            --copilot-danger: #c6171d;
            --copilot-ink: #11111a;
            --copilot-muted: #666574;
            --copilot-surface: #ffffff;
            --copilot-bg: #fbf7ff;
            --copilot-sidebar: #f4f0fb;
            --copilot-panel: #f7f1fb;
            --copilot-border: #c8c1d7;
            --copilot-soft-border: #ddd7e8;
        }
        .stApp {
            background: var(--copilot-bg);
            color: var(--copilot-ink);
        }
        .block-container {
            max-width: 1280px;
            padding-top: 1.1rem;
            padding-bottom: 3rem;
        }
        header[data-testid="stHeader"] {
            background: transparent;
        }
        section[data-testid="stSidebar"] {
            background: var(--copilot-sidebar);
            border-right: 1px solid var(--copilot-border);
        }
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] {
            display: none;
        }
        section[data-testid="stSidebar"] * {
            color: var(--copilot-ink);
        }
        [data-testid="stSidebarContent"] {
            padding: 1.25rem 1rem 1.5rem;
        }
        [data-testid="stSidebarContent"] a {
            border-radius: 8px;
            padding: 0.56rem 0.75rem;
            text-decoration: none;
            font-weight: 650;
        }
        [data-testid="stSidebarContent"] a:hover {
            background: #e9e3f1;
        }
        div[data-testid="stMetric"],
        div[data-testid="stExpander"],
        div[data-testid="stDataFrame"],
        div[data-testid="stForm"] {
            background: var(--copilot-surface);
            border: 1px solid var(--copilot-soft-border);
            border-radius: 8px;
            box-shadow: none;
            padding: 0.75rem;
        }
        .stButton > button,
        .stDownloadButton > button,
        button[kind="primary"] {
            border-radius: 6px;
            border: 1px solid var(--copilot-brand);
            font-weight: 650;
            min-height: 2.55rem;
        }
        .stButton > button[kind="primary"],
        button[kind="primary"] {
            background: var(--copilot-brand);
        }
        .copilot-topbar {
            display: grid;
            grid-template-columns: minmax(260px, 1fr) auto;
            gap: 1rem;
            align-items: center;
            margin-bottom: 1rem;
        }
        .copilot-search {
            height: 3rem;
            max-width: 560px;
            border-radius: 18px;
            border: 1px solid var(--copilot-soft-border);
            background: #f1edf7;
            color: var(--copilot-muted);
            display: flex;
            align-items: center;
            gap: 0.7rem;
            padding: 0 1rem;
            font-size: 1rem;
        }
        .copilot-actions {
            display: flex;
            align-items: center;
            justify-content: flex-end;
            gap: 0.85rem;
        }
        .copilot-icon-btn {
            width: 2.25rem;
            height: 2.25rem;
            border-radius: 999px;
            border: 0;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: var(--copilot-ink);
            font-weight: 800;
        }
        .copilot-new {
            border-radius: 10px;
            background: var(--copilot-brand);
            color: white;
            padding: 0.65rem 1rem;
            font-weight: 760;
            white-space: nowrap;
            box-shadow: 0 7px 15px rgba(33, 16, 150, 0.16);
        }
        .copilot-avatar {
            width: 2.35rem;
            height: 2.35rem;
            border-radius: 50%;
            background: linear-gradient(145deg, #152238, #e6f6f8);
            border: 2px solid #161326;
        }
        .copilot-page-heading {
            margin: 0.55rem 0 1.4rem;
        }
        .copilot-title {
            font-size: 2.15rem;
            line-height: 1.15;
            font-weight: 820;
            margin: 0;
            color: var(--copilot-ink);
            letter-spacing: 0;
        }
        .copilot-subtitle {
            color: #2f2d3b;
            margin: 0.25rem 0 0;
            font-size: 1.02rem;
        }
        .copilot-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            border-radius: 999px;
            padding: 0.18rem 0.62rem;
            background: #e7fbff;
            color: #026577;
            border: 1px solid #cef5fb;
            font-size: 0.78rem;
            font-weight: 700;
        }
        .copilot-brand {
            display: flex;
            align-items: center;
            gap: 0.7rem;
            margin: 0.55rem 0 2rem;
        }
        .copilot-logo {
            width: 2.65rem;
            height: 2.65rem;
            border-radius: 8px;
            background: var(--copilot-brand);
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 900;
            font-size: 1.15rem;
        }
        .copilot-brand-title {
            color: #120083;
            font-size: 1.35rem;
            font-weight: 820;
            line-height: 1;
        }
        .copilot-brand-sub {
            color: #33313f;
            font-size: 0.72rem;
            letter-spacing: 0.12rem;
            text-transform: uppercase;
            font-weight: 720;
            margin-top: 0.25rem;
        }
        .copilot-sidebar-footer {
            border-top: 1px solid var(--copilot-border);
            margin-top: 1.2rem;
            padding-top: 1rem;
        }
        .copilot-stat-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 1rem;
            margin-bottom: 1.2rem;
        }
        .copilot-stat-card,
        .copilot-card,
        .copilot-table-card,
        .copilot-source-card,
        .copilot-report-card {
            background: var(--copilot-surface);
            border: 1px solid var(--copilot-border);
            border-radius: 12px;
            overflow: hidden;
        }
        .copilot-stat-card {
            min-height: 9.7rem;
            padding: 1.1rem 1.25rem;
        }
        .copilot-stat-top {
            display: flex;
            justify-content: space-between;
            gap: 0.75rem;
            align-items: center;
        }
        .copilot-stat-label,
        .copilot-section-kicker,
        .copilot-table th {
            color: #3b3748;
            font-size: 0.82rem;
            letter-spacing: 0.12rem;
            text-transform: uppercase;
            font-weight: 720;
        }
        .copilot-stat-value {
            margin-top: 0.9rem;
            font-size: 1.85rem;
            font-weight: 850;
            color: var(--copilot-ink);
        }
        .copilot-delta {
            color: #006d7f;
            background: #dff8fd;
            border-radius: 999px;
            padding: 0.16rem 0.52rem;
            font-size: 0.8rem;
            font-weight: 780;
        }
        .copilot-delta.bad {
            color: #bb1117;
            background: #fee5e3;
        }
        .copilot-sparkline {
            margin-top: 1rem;
            width: 100%;
            height: 3.15rem;
        }
        .copilot-card {
            padding: 1.45rem 1.65rem;
            margin-bottom: 1.4rem;
        }
        .copilot-card-title {
            font-size: 1.45rem;
            font-weight: 820;
            color: var(--copilot-ink);
            margin-bottom: 0.2rem;
        }
        .copilot-card-subtitle {
            color: #33313f;
            font-size: 1rem;
            margin-bottom: 1rem;
        }
        .copilot-chart-wrap {
            background: #fcf8ff;
            border-radius: 8px;
            padding: 1rem 1.15rem 0.3rem;
            border: 1px solid #f1ebf7;
        }
        .copilot-two-grid,
        .copilot-three-grid {
            display: grid;
            gap: 1rem;
            margin-bottom: 1.4rem;
        }
        .copilot-two-grid {
            grid-template-columns: 1fr 1fr;
        }
        .copilot-three-grid {
            grid-template-columns: repeat(3, minmax(0, 1fr));
        }
        .copilot-product-row {
            margin: 1rem 0;
        }
        .copilot-product-meta {
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            font-weight: 720;
            margin-bottom: 0.55rem;
        }
        .copilot-progress {
            height: 0.55rem;
            border-radius: 999px;
            background: #eee9f4;
            overflow: hidden;
        }
        .copilot-progress > span {
            display: block;
            height: 100%;
            border-radius: 999px;
        }
        .copilot-table {
            width: 100%;
            border-collapse: collapse;
        }
        .copilot-table-card {
            padding: 0;
        }
        .copilot-table th,
        .copilot-table td {
            padding: 1rem 1.15rem;
            border-bottom: 1px solid var(--copilot-soft-border);
            text-align: left;
            vertical-align: middle;
        }
        .copilot-table tr:last-child td {
            border-bottom: 0;
        }
        .status-chip {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            padding: 0.22rem 0.6rem;
            font-size: 0.82rem;
            font-weight: 720;
        }
        .status-success {
            background: #54d9ec;
            color: #063a44;
        }
        .status-error {
            background: #ffd8d6;
            color: #b51016;
        }
        .status-neutral {
            background: #e8e2ed;
            color: #302c3b;
        }
        .copilot-query-hero {
            max-width: 980px;
            margin: 1rem auto 1.2rem;
            text-align: center;
        }
        .copilot-query-title {
            font-size: 2.4rem;
            font-weight: 850;
            color: var(--copilot-ink);
        }
        .copilot-prompt-card {
            background: white;
            border: 1px solid var(--copilot-border);
            border-radius: 16px;
            padding: 1rem 1.25rem;
            margin: 1.2rem auto;
            max-width: 980px;
        }
        .copilot-suggestion-row {
            display: flex;
            justify-content: center;
            flex-wrap: wrap;
            gap: 0.7rem;
            margin-bottom: 1.6rem;
        }
        .copilot-suggestion {
            border: 1px solid var(--copilot-border);
            background: #f1edf7;
            border-radius: 999px;
            padding: 0.55rem 0.9rem;
            color: var(--copilot-ink);
            font-weight: 620;
        }
        .copilot-sql {
            background: #111827;
            color: #d4e1ff;
            border-radius: 10px;
            padding: 1.2rem;
            font-family: Consolas, monospace;
            font-size: 0.92rem;
            line-height: 1.55;
            overflow-x: auto;
        }
        .copilot-source-grid,
        .copilot-report-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 1rem;
        }
        .copilot-source-card {
            min-height: 13rem;
            padding: 1.25rem;
            border-top: 4px solid var(--copilot-teal);
        }
        .copilot-source-card.error {
            border-color: var(--copilot-danger);
            background: #fffdfd;
        }
        .copilot-source-card.paused {
            border-color: #d7d1df;
        }
        .copilot-source-head,
        .copilot-report-foot {
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            align-items: center;
        }
        .copilot-source-title {
            font-size: 1.35rem;
            font-weight: 820;
            margin-top: 1.15rem;
        }
        .copilot-source-meta {
            color: #31303d;
            font-size: 0.9rem;
            margin-top: 0.25rem;
        }
        .copilot-source-stats {
            display: grid;
            grid-template-columns: 1fr 1fr;
            border-top: 1px solid var(--copilot-border);
            margin-top: 1.15rem;
            padding-top: 1.05rem;
            gap: 1rem;
        }
        .copilot-add-card {
            border: 2px dashed var(--copilot-border);
            border-radius: 12px;
            min-height: 8rem;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #302c3b;
            font-size: 1.08rem;
        }
        .copilot-report-card {
            min-height: 20rem;
        }
        .copilot-report-art {
            height: 11rem;
            background: #0f1b27;
            position: relative;
            overflow: hidden;
        }
        .copilot-report-art.map {
            background: linear-gradient(145deg, #fcfbff, #e5d6dc);
        }
        .copilot-report-art.bars {
            background: linear-gradient(145deg, #f8f8f8, #d6d6d6);
        }
        .copilot-report-body {
            padding: 1rem 1.15rem 1.15rem;
        }
        .copilot-report-title {
            font-size: 1.25rem;
            font-weight: 740;
            margin-bottom: 0.5rem;
        }
        .copilot-report-question {
            color: #2e2c39;
            font-style: italic;
            min-height: 3rem;
        }
        .copilot-floating {
            position: fixed;
            right: 2.2rem;
            bottom: 2rem;
            width: 4rem;
            height: 4rem;
            border-radius: 50%;
            background: linear-gradient(145deg, #211096, #007b88);
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.5rem;
            font-weight: 900;
            box-shadow: 0 16px 32px rgba(33, 16, 150, 0.25);
            z-index: 100;
        }
        @media (max-width: 900px) {
            .copilot-topbar,
            .copilot-stat-grid,
            .copilot-two-grid,
            .copilot-three-grid,
            .copilot-source-grid,
            .copilot-report-grid {
                grid-template-columns: 1fr;
            }
            .copilot-actions {
                justify-content: flex-start;
            }
            .copilot-title,
            .copilot-query-title {
                font-size: 1.8rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def sidebar_status(active: str | None = None):
    pages = [
        ("Dashboard", "pages/1_Dashboard.py", "▦"),
        ("Ask", "pages/2_Ask_Copilot.py", "□"),
        ("History", "pages/3_Query_History.py", "↺"),
        ("Reports", "pages/5_Saved_Reports.py", "▥"),
        ("Data Sources", "pages/4_Data_Sources.py", "▤"),
        ("Settings", "pages/8_Admin.py", "⚙"),
    ]
    with st.sidebar:
        st.markdown(
            """
            <div class="copilot-brand">
                <div class="copilot-logo">▣</div>
                <div>
                    <div class="copilot-brand-title">Analytix AI</div>
                    <div class="copilot-brand-sub">Enterprise Workspace</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        for label, page, icon in pages:
            if label == active:
                st.markdown(
                    f"""
                    <div style="background:#e8e2ed;border-left:4px solid var(--copilot-brand);
                    border-radius:8px;padding:0.7rem 0.8rem;margin:0.15rem 0 0.35rem;
                    color:#120083;font-weight:780;">{icon}&nbsp;&nbsp;{escape(label)}</div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.page_link(page, label=f"{icon}  {label}")

        st.markdown('<div class="copilot-sidebar-footer"></div>', unsafe_allow_html=True)
        st.page_link("pages/2_Ask_Copilot.py", label="+  Ask Assistant")
        st.write(st.session_state.get("user_email", "Demo workspace") if is_authenticated() else "Signed out")
        try:
            response = requests.get(f"{get_api_url()}/health", timeout=5)
            label = "API connected" if response.ok else f"API {response.status_code}"
            st.markdown(f'<span class="copilot-pill">{label}</span>', unsafe_allow_html=True)
        except Exception:
            st.warning("API offline")


def top_bar(search_placeholder: str = "Search insights..."):
    st.markdown(
        f"""
        <div class="copilot-topbar">
            <div class="copilot-search">⌕ <span>{escape(search_placeholder)}</span></div>
            <div class="copilot-actions">
                <span class="copilot-icon-btn">!</span>
                <span class="copilot-icon-btn">?</span>
                <span class="copilot-new">+&nbsp;&nbsp;New Analysis</span>
                <span class="copilot-avatar"></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str):
    st.markdown(
        f"""
        <div class="copilot-page-heading">
            <div class="copilot-title">{escape(title)}</div>
            <div class="copilot-subtitle">{escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def floating_assistant():
    st.markdown('<div class="copilot-floating">✦</div>', unsafe_allow_html=True)


def status_chip(status: str):
    normalized = (status or "neutral").lower()
    cls = "status-success" if normalized in ("success", "active", "verified") else "status-error" if normalized in (
        "error",
        "failed",
    ) else "status-neutral"
    return f'<span class="status-chip {cls}">{escape(status.title() if status else "Neutral")}</span>'


def _sparkline(points: list[float], color: str = "#087987", fill: str = "none") -> str:
    if not points:
        points = [2, 4, 3, 6, 5]
    width = 220
    height = 58
    min_v = min(points)
    max_v = max(points)
    spread = max(max_v - min_v, 1)
    coords = []
    for idx, point in enumerate(points):
        x = idx * width / max(len(points) - 1, 1)
        y = height - ((point - min_v) / spread * (height - 10)) - 5
        coords.append((x, y))
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    if fill == "area":
        area = f'<polygon points="0,{height} {line} {width},{height}" fill="#e7e1f3" opacity="0.85"/>'
    else:
        area = ""
    return (
        f'<svg class="copilot-sparkline" viewBox="0 0 {width} {height}" preserveAspectRatio="none">'
        f"{area}<polyline points=\"{line}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"4\" "
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def metric_cards(cards: list[dict]):
    html = ['<div class="copilot-stat-grid">']
    for card in cards:
        delta = str(card.get("delta", ""))
        bad = " bad" if delta.startswith("-") or card.get("tone") == "bad" else ""
        html.append(
            f"""
            <div class="copilot-stat-card">
                <div class="copilot-stat-top">
                    <div class="copilot-stat-label">{escape(str(card.get("label", "")))}</div>
                    <div class="copilot-delta{bad}">{escape(delta)}</div>
                </div>
                <div class="copilot-stat-value">{escape(str(card.get("value", "")))}</div>
                {_sparkline(card.get("points", []), card.get("color", "#087987"))}
            </div>
            """
        )
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def line_chart_card(title: str, subtitle: str, points: list[float], labels: tuple[str, str, str] = ("Oct 01", "Oct 15", "Oct 31")):
    chart = _sparkline(points, color="#211096", fill="area")
    st.markdown(
        f"""
        <div class="copilot-card">
            <div class="copilot-card-title">{escape(title)}</div>
            <div class="copilot-card-subtitle">{escape(subtitle)}</div>
            <div class="copilot-chart-wrap">{chart}
                <div style="display:flex;justify-content:space-between;color:#666574;font-size:0.85rem;">
                    <span>{escape(labels[0])}</span><span>{escape(labels[1])}</span><span>{escape(labels[2])}</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def product_card(products: list[dict]):
    rows = ['<div class="copilot-card"><div class="copilot-card-title">Top Products</div>']
    palette = ["#211096", "#087987", "#872000", "#c9c4d4"]
    max_value = max([float(item.get("value", 0) or 0) for item in products] or [1])
    for idx, item in enumerate(products):
        value = float(item.get("value", 0) or 0)
        width = int((value / max_value) * 100) if max_value else 0
        rows.append(
            f"""
            <div class="copilot-product-row">
                <div class="copilot-product-meta">
                    <span>{escape(str(item.get("name", "Product")))}</span>
                    <span>{escape(str(item.get("display", f"${value:,.0f}")))}</span>
                </div>
                <div class="copilot-progress"><span style="width:{width}%;background:{palette[idx % len(palette)]};"></span></div>
            </div>
            """
        )
    rows.append("</div>")
    st.markdown("".join(rows), unsafe_allow_html=True)


def recent_queries_card(rows: list[dict]):
    html = [
        '<div class="copilot-card"><div class="copilot-card-title">Recent AI Queries</div>',
        '<table class="copilot-table"><thead><tr><th>Question</th><th>Status</th><th>Time</th></tr></thead><tbody>',
    ]
    for row in rows:
        html.append(
            "<tr>"
            f"<td><em>{escape(str(row.get('question', 'Untitled query')))}</em></td>"
            f"<td>{status_chip(str(row.get('status', 'success')))}</td>"
            f"<td>{escape(str(row.get('time', 'Just now')))}</td>"
            "</tr>"
        )
    html.append("</tbody></table></div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def dataframe_table_card(rows: list[dict], columns: list[tuple[str, str]], empty: str):
    if not rows:
        st.info(empty)
        return
    html = ['<div class="copilot-table-card"><table class="copilot-table"><thead><tr>']
    for _, label in columns:
        html.append(f"<th>{escape(label)}</th>")
    html.append("</tr></thead><tbody>")
    for row in rows:
        html.append("<tr>")
        for key, _ in columns:
            value = row.get(key, "")
            if key == "status":
                html.append(f"<td>{status_chip(str(value))}</td>")
            else:
                html.append(f"<td>{escape(str(value))}</td>")
        html.append("</tr>")
    html.append("</tbody></table></div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def source_cards(sources: list[dict]):
    html = ['<div class="copilot-source-grid">']
    for source in sources:
        name = source.get("name", "Data source")
        status = source.get("status", "Active")
        card_cls = "error" if str(status).lower() == "error" else "paused" if str(status).lower() == "paused" else ""
        html.append(
            f"""
            <div class="copilot-source-card {card_cls}">
                <div class="copilot-source-head">
                    <span class="copilot-icon-btn" style="background:#e8f4f4;color:#087987;">▤</span>
                    {status_chip(str(status))}
                </div>
                <div class="copilot-source-title">{escape(str(name))}</div>
                <div class="copilot-source-meta">{escape(str(source.get("meta", "Connected workspace source")))}</div>
                <div class="copilot-source-stats">
                    <div><div class="copilot-section-kicker">Last Synced</div><div>{escape(str(source.get("synced", "Recently")))}</div></div>
                    <div><div class="copilot-section-kicker">Row Count</div><div>{escape(str(source.get("rows", "--")))}</div></div>
                </div>
            </div>
            """
        )
    html.append('<div class="copilot-add-card">+&nbsp;&nbsp;Connect new data source</div></div>')
    st.markdown("".join(html), unsafe_allow_html=True)


def report_cards(reports: list[dict]):
    html = ['<div class="copilot-report-grid">']
    for idx, report in enumerate(reports):
        art_cls = ["", "map", "bars"][idx % 3]
        html.append(
            f"""
            <div class="copilot-report-card">
                <div class="copilot-report-art {art_cls}">
                    {_sparkline([2, 5, 4, 7, 5, 8, 12], color="#13d5d6", fill="area") if idx % 3 == 0 else ""}
                    <span class="copilot-pill" style="position:absolute;right:0.7rem;top:0.7rem;">
                        {escape(str(report.get("tag", "REPORT")))}
                    </span>
                </div>
                <div class="copilot-report-body">
                    <div class="copilot-report-title">{escape(str(report.get("title", "Saved report")))}</div>
                    <div class="copilot-report-question">"{escape(str(report.get("question", "AI-generated business insight")))}"</div>
                    <div class="copilot-report-foot">
                        <span><strong>{escape(str(report.get("author", "Workspace")))}</strong><br>
                        <small>{escape(str(report.get("updated", "Updated recently")))}</small></span>
                        <span style="font-size:1.3rem;color:#666574;">⌯</span>
                    </div>
                </div>
            </div>
            """
        )
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def render_chart(df, chart):
    ctype = chart.get("type", "none")
    x = chart.get("x")
    y = chart.get("y")
    if df.empty or ctype == "none" or not x:
        return
    st.caption(chart.get("title", "Chart"))
    if ctype in ("bar", "line") and y and x in df.columns and y in df.columns:
        series = df.set_index(x)[y]
        st.bar_chart(series) if ctype == "bar" else st.line_chart(series)
    elif ctype == "scatter" and y and x in df.columns and y in df.columns:
        st.scatter_chart(df, x=x, y=y)
    elif ctype == "hist" and x in df.columns:
        st.bar_chart(df[x].value_counts())
