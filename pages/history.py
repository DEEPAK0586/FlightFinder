"""Search History and Saved Flights page backed by MySQL."""

from __future__ import annotations

from datetime import date
from typing import Callable, Optional

import pandas as pd
import streamlit as st

from database.connection import DatabaseError, test_connection
from database.queries import (
    clear_search_history,
    delete_saved_flight,
    delete_search_history_entry,
    get_saved_flights,
    get_search_history,
)
from services.flight_api import SearchParams
from services.flight_parser import format_price


def render_history_page(
    on_rerun_search: Optional[Callable[[SearchParams, str, str], None]] = None,
) -> None:
    """Render MySQL-backed search history and saved flights."""
    st.markdown("### Search History & Saved Flights")

    ok, db_status_msg = test_connection()
    if ok:
        st.success(db_status_msg)
    else:
        st.warning(db_status_msg)
        st.info(
            "Configure `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and "
            "`MYSQL_DATABASE` in your `.env` file and ensure MySQL Server is running."
        )
        return

    tab_history, tab_saved = st.tabs(["Recent Searches", "Saved Flights"])

    with tab_history:
        f1, f2, f3, f4 = st.columns([1.5, 1.5, 1, 1.5])
        origin_filter = f1.text_input("Filter by Origin IATA", max_chars=3, placeholder="e.g., MAA").strip().upper()
        dest_filter = f2.text_input("Filter by Destination IATA", max_chars=3, placeholder="e.g., DEL").strip().upper()
        limit = int(f3.number_input("Max Rows", min_value=5, max_value=200, value=25, step=5))
        if f4.button("Clear All History", use_container_width=True, key="btn_clear_history"):
            try:
                deleted = clear_search_history()
                st.success(f"Cleared {deleted} search history record(s).")
                st.rerun()
            except DatabaseError as exc:
                st.error(exc.user_message)

        try:
            records = get_search_history(
                limit=limit,
                origin_filter=origin_filter,
                destination_filter=dest_filter,
            )
        except DatabaseError as exc:
            st.error(exc.user_message)
            records = []

        if not records:
            st.info("No search history recorded yet. Perform a flight search to log queries here.")
        else:
            df_hist = pd.DataFrame(records)
            display_cols = [
                "id",
                "origin_code",
                "destination_code",
                "trip_type",
                "departure_date",
                "return_date",
                "passenger_count",
                "travel_class",
                "currency",
                "results_count",
                "min_price",
                "environment",
                "searched_at",
            ]
            existing_cols = [c for c in display_cols if c in df_hist.columns]
            st.dataframe(df_hist[existing_cols], use_container_width=True, hide_index=True)

            st.markdown("#### Quick Actions on Past Searches")
            for row in records[:10]:
                min_p = (
                    format_price(float(row["min_price"]), row["currency"])
                    if row.get("min_price") is not None
                    else "N/A"
                )
                r1, r2, r3 = st.columns([5, 1.3, 1.1])
                r1.markdown(
                    f"**#{row['id']}** `{row['origin_code']} → {row['destination_code']}` | "
                    f"Depart: `{row['departure_date']}` "
                    f"{'| Return: `' + str(row['return_date']) + '`' if row.get('return_date') else '(One-way)'} | "
                    f"{row['passenger_count']} pax | {row['travel_class']} | "
                    f"Offers: **{row['results_count']}** | Min: **{min_p}**"
                )
                if r2.button("Re-run Search", key=f"rerun_{row['id']}", use_container_width=True):
                    dep_d = row["departure_date"]
                    if isinstance(dep_d, str):
                        dep_d = date.fromisoformat(dep_d)
                    ret_d = row.get("return_date")
                    if isinstance(ret_d, str):
                        ret_d = date.fromisoformat(ret_d)

                    if dep_d < date.today():
                        st.warning(
                            f"Departure date ({dep_d}) is in the past. Please choose a future date on Home."
                        )
                    elif on_rerun_search is not None:
                        params = SearchParams(
                            origin=row["origin_code"],
                            destination=row["destination_code"],
                            departure_date=dep_d,
                            return_date=ret_d,
                            trip_type=row["trip_type"],
                            adults=int(row.get("adults") or 1),
                            children=int(row.get("children") or 0),
                            infants=int(row.get("infants") or 0),
                            travel_class=str(row["travel_class"]).strip().lower(),
                            currency=row["currency"],
                        )
                        on_rerun_search(
                            params,
                            row.get("origin_name") or row["origin_code"],
                            row.get("destination_name") or row["destination_code"],
                        )

                if r3.button("Delete", key=f"del_hist_{row['id']}", use_container_width=True):
                    delete_search_history_entry(int(row["id"]))
                    st.rerun()

    with tab_saved:
        try:
            saved = get_saved_flights(limit=50)
        except DatabaseError as exc:
            st.error(exc.user_message)
            saved = []

        if not saved:
            st.info("No saved flights yet. Click **Save Flight** on any flight card to bookmark it here.")
        else:
            for item in saved:
                price_str = format_price(float(item["total_price"]), item["currency"])
                s1, s2 = st.columns([5.5, 1])
                s1.markdown(
                    f"""
                    <div class="ff-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <div>
                                <b>{item['airline_name']} ({item['flight_number']})</b> —
                                <code>{item['origin_code']} → {item['destination_code']}</code>
                            </div>
                            <div style="font-size:1.15rem;font-weight:800;color:#1557B0;">{price_str}</div>
                        </div>
                        <div style="font-size:0.85rem;color:#475569;margin-top:0.35rem;">
                            Depart: {item['departure_date']} at {item['departure_time']} |
                            Arrive: {item['arrival_time']} |
                            Duration: {item['duration_display']} |
                            Stops: {item['stops']} |
                            Baggage: {item.get('baggage_info') or 'N/A'} |
                            Fare: {item.get('fare_info') or 'N/A'}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if s2.button("Remove", key=f"del_saved_{item['id']}", use_container_width=True):
                    delete_saved_flight(int(item["id"]))
                    st.rerun()


if __name__ == "__main__":
    render_history_page()
