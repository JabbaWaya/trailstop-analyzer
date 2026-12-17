"""Seite: Übersicht der Trailing Stops mehrerer Wertpapiere."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from trailstop.identifiers import parse_identifier_list
from trailstop.report import fmt_days, fmt_num, fmt_pct, lead_summary
from views.common import (
    Settings,
    analyze_paper,
    load_paper,
    render_settings,
    symbols_for_identifier,
)
from views.detail import render_detail

MAX_PAPERS = 25


def _read_identifiers() -> tuple[list[str], list[tuple[str, str]], list[str]]:
    """Liest Upload und Paste-Feld zusammen und liefert gültige, ungültige und doppelte Kennungen."""
    upload = st.file_uploader(
        "Kennungsliste hochladen (CSV/TXT, eine WKN oder ISIN pro Zeile)",
        type=["csv", "txt"], key="list_upload",
    )
    pasted = st.text_area(
        "…oder Kennungen einfügen (eine pro Zeile)", height=120, key="identifier_list",
    )
    text = upload.getvalue().decode("utf-8-sig", errors="replace") if upload is not None else ""
    parsed = parse_identifier_list(text + "\n" + pasted)
    if len(parsed.valid) > MAX_PAPERS:
        st.warning(f"Es werden nur die ersten {MAX_PAPERS} Kennungen ausgewertet.")
        return parsed.valid[:MAX_PAPERS], parsed.invalid, parsed.duplicates
    return parsed.valid, parsed.invalid, parsed.duplicates


def _analyze_identifier(identifier: str, settings: Settings) -> dict[str, object]:
    """Berechnet eine Übersichtszeile und gibt Fehler als Statustext zurück."""
    try:
        paper = load_paper(identifier, settings, symbols=symbols_for_identifier(identifier))
        analysis = analyze_paper(paper, settings, models=(settings.lead,))
        summary = lead_summary(
            analysis.models[settings.lead], settings.confidence, settings.horizon, paper.stats.price,
        )
        return {
            "Kennung": identifier,
            "Name": paper.name,
            "Ticker": paper.symbol,
            "Währung": paper.currency,
            "Datum": paper.stats.date.strftime("%d.%m.%Y"),
            "Modell": settings.lead,
            "Trailing-Abstand": summary["Trailing-Abstand"],
            "Stop-Kurs": summary["Stop-Kurs"],
            f"P(Auslösung ≤ {settings.horizon} T)": summary[f"P(Auslösung ≤ {settings.horizon} T)"],
            "Halbwertszeit": summary["Halbwertszeit (Börsentage)"],
            "Status": "OK",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "Kennung": identifier,
            "Name": "–",
            "Ticker": "–",
            "Währung": "–",
            "Datum": "–",
            "Modell": settings.lead,
            "Trailing-Abstand": None,
            "Stop-Kurs": None,
            f"P(Auslösung ≤ {settings.horizon} T)": None,
            "Halbwertszeit": None,
            "Status": f"Fehler: {exc}",
        }


def _format_records(records: list[dict[str, object]], settings: Settings) -> pd.DataFrame:
    """Formatiert die Rohwerte der Übersicht für die Anzeige."""
    display = pd.DataFrame(records).copy()
    display["Trailing-Abstand"] = display["Trailing-Abstand"].map(
        lambda value: fmt_pct(value) if value is not None else "–"
    )
    display["Stop-Kurs"] = [
        f"{fmt_num(value)} {currency}" if value is not None else "–"
        for value, currency in zip(display["Stop-Kurs"], display["Währung"])
    ]
    probability = f"P(Auslösung ≤ {settings.horizon} T)"
    display[probability] = display[probability].map(
        lambda value: fmt_pct(value, 1) if value is not None else "–"
    )
    display["Halbwertszeit"] = display["Halbwertszeit"].map(
        lambda value: fmt_days(value, settings.sim_days) if value is not None else "–"
    )
    return display


def render_overview() -> None:
    """Zeigt die Kennungsliste, berechnet alle Papiere und bietet den Sprung in die Detailsicht."""
    st.title("Übersicht: Trailing Stops mehrerer Papiere")
    st.caption("Kennungen hochladen oder einfügen. Die Einstellungen in der Sidebar gelten für alle Papiere.")

    identifiers, invalid, duplicates = _read_identifiers()
    settings = render_settings()

    if invalid:
        st.warning(f"{len(invalid)} Zeile(n) konnten nicht als WKN oder ISIN gelesen werden.")
        with st.expander("Ungültige Zeilen anzeigen"):
            st.table(pd.DataFrame(invalid, columns=["Zeile", "Grund"]))
    if duplicates:
        st.caption(f"Duplikate entfernt: {', '.join(duplicates)}")

    if not identifiers:
        st.info("Bitte eine Datei hochladen oder Kennungen in das Textfeld einfügen.")
        return

    if not st.button("Übersicht berechnen", type="primary", key="compute_overview"):
        return

    records: list[dict[str, object]] = []
    progress = st.progress(0, text="Papiere werden analysiert …")
    for index, identifier in enumerate(identifiers, start=1):
        records.append(_analyze_identifier(identifier, settings))
        progress.progress(index / len(identifiers), text=f"{index}/{len(identifiers)}: {identifier}")
    progress.empty()

    result = pd.DataFrame(records)
    st.dataframe(_format_records(records, settings), hide_index=True, width="stretch")
    st.download_button(
        "Übersicht als CSV herunterladen",
        result.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        file_name="trailing_stop_uebersicht.csv",
        mime="text/csv",
    )

    st.subheader("Einzelanalyse öffnen")
    for record in records:
        if record["Status"] != "OK":
            continue
        if st.button(f"Details: {record['Kennung']} – {record['Name']}", key=f"detail_{record['Kennung']}"):
            detail_page = st.Page(render_detail, title="Einzelanalyse", url_path="detail", default=True)
            st.switch_page(detail_page, query_params={"id": str(record["Kennung"])})
