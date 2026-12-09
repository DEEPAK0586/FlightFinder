"""Sorting and filtering controls and logic for retrieved flight offers."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

from services.flight_parser import format_price

SORT_OPTIONS = [
    "Cheapest",
    "Fastest",
    "Earliest Departure",
    "Latest Departure",
]


def filter_and_sort_offers(
    offers: List[Dict[str, Any]],
    sort_by: str = "Cheapest",
    selected_airlines: Optional[List[str]] = None,
    price_range: Optional[Tuple[float, float]] = None,
    allow_direct: bool = True,
    allow_one_stop: bool = True,
    allow_multi_stop: bool = True,
) -> List[Dict[str, Any]]:
    """Filter parsed flight offers and return a newly sorted list."""
    if not offers:
        return []

    filtered: List[Dict[str, Any]] = []
    airline_set = set(selected_airlines) if selected_airlines is not None else None

    for offer in offers:
        if airline_set is not None and offer.get("airline_name") not in airline_set:
            continue

        price = float(offer.get("total_price", 0.0))
        if price_range is not None:
            min_p, max_p = price_range
            if price < min_p or price > max_p:
                continue

        stops = int(offer.get("stops", 0))
        if stops == 0 and not allow_direct:
            continue
        if stops == 1 and not allow_one_stop:
            continue
        if stops >= 2 and not allow_multi_stop:
            continue

        filtered.append(offer)

    if sort_by == "Fastest":
        return sorted(
            filtered,
            key=lambda x: (x.get("total_duration_minutes", 0), x.get("total_price", 0.0)),
        )
    if sort_by == "Earliest Departure":
        return sorted(
            filtered,
            key=lambda x: (x.get("departure_minutes_of_day", 0), x.get("total_price", 0.0)),
        )
    if sort_by == "Latest Departure":
        return sorted(
            filtered,
            key=lambda x: (-x.get("departure_minutes_of_day", 0), x.get("total_price", 0.0)),
        )

    # Default: Cheapest
    return sorted(
        filtered,
        key=lambda x: (x.get("total_price", 0.0), x.get("total_duration_minutes", 0)),
    )


def render_filters_and_sort(offers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Render interactive sort and filter controls and return matching offers."""
    if not offers:
        return []

    airlines = sorted({o["airline_name"] for o in offers if o.get("airline_name")})
    prices = [float(o["total_price"]) for o in offers]
    min_price = min(prices)
    max_price = max(prices)
    currency = offers[0].get("currency", "INR")

    with st.container(border=True):
        st.markdown("#### Sort & Filter Results")
        c1, c2, c3 = st.columns([1.4, 2, 1.8])

        sort_by = c1.selectbox("Sort Flights By", options=SORT_OPTIONS, key="filter_sort_by")

        selected_airlines = c2.multiselect(
            "Airlines",
            options=airlines,
            default=airlines,
            key="filter_airlines",
        )

        if max_price > min_price:
            price_range = c3.slider(
                f"Price Range ({currency})",
                min_value=float(min_price),
                max_value=float(max_price),
                value=(float(min_price), float(max_price)),
                key="filter_price_range",
            )
            c3.caption(
                f"{format_price(price_range[0], currency)} – {format_price(price_range[1], currency)}"
            )
        else:
            price_range = (float(min_price), float(max_price))
            c3.metric("Fixed Price", format_price(min_price, currency))

        s_col1, s_col2, s_col3, s_col4 = st.columns([1.2, 1.2, 1.4, 2])
        allow_direct = s_col1.checkbox("Direct flights only (Non-stop)", value=True, key="filter_direct")
        allow_one_stop = s_col2.checkbox("1-stop flights", value=True, key="filter_one_stop")
        allow_multi_stop = s_col3.checkbox("Multiple-stop flights (2+)", value=True, key="filter_multi_stop")

        filtered = filter_and_sort_offers(
            offers=offers,
            sort_by=sort_by,
            selected_airlines=selected_airlines,
            price_range=price_range,
            allow_direct=allow_direct,
            allow_one_stop=allow_one_stop,
            allow_multi_stop=allow_multi_stop,
        )
        s_col4.markdown(
            f"<div style='text-align:right; padding-top:0.35rem; color:#1E3A8A; font-weight:600;'>"
            f"Showing {len(filtered)} of {len(offers)} flights</div>",
            unsafe_allow_html=True,
        )

    return filtered
