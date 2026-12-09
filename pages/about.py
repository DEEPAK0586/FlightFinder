"""About Project page explaining architecture, Duffel API integration, and environment modes."""

from __future__ import annotations

import streamlit as st

from config.settings import get_duffel_config, get_mysql_config


def render_about_page() -> None:
    """Render system documentation, architecture, and API test vs production notes."""
    duffel_cfg = get_duffel_config()
    mysql_cfg = get_mysql_config()

    st.markdown("### About FlightFinder")
    st.markdown(
        """
        **FlightFinder** is a full-stack Python flight search and price comparison application
        powered by **Streamlit**, the **Duffel Flights REST API**, **Pandas / NumPy**,
        **Plotly**, and **MySQL**.
        """
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            <div class="ff-card">
                <h4>Key Capabilities</h4>
                <ul>
                    <li>Bearer token authentication via <code>DUFFEL_ACCESS_TOKEN</code> and <code>Duffel-Version: v2</code>.</li>
                    <li>Domestic and international one-way &amp; round-trip flight search via <code>/air/offer_requests</code>.</li>
                    <li>Live airport &amp; city autocomplete via Duffel Places Suggestions (<code>/places/suggestions</code>).</li>
                    <li>Real-time offer &amp; price verification via Duffel Offers API (<code>/air/offers/{id}</code>).</li>
                    <li>Multi-criteria sorting (cheapest, fastest, earliest/latest departure) &amp; airline/stop filtering.</li>
                    <li>Side-by-side comparison matrix highlighting cheapest &amp; fastest options.</li>
                    <li>Interactive Plotly price &amp; route analytics built solely from live API responses.</li>
                    <li>Parameterized MySQL persistence for search history and saved flights.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        st.markdown(
            f"""
            <div class="ff-card">
                <h4>Active Environment Status</h4>
                <p><b>Duffel API Mode:</b> <code>{duffel_cfg.environment_label}</code></p>
                <p><b>API Base URL:</b> <code>{duffel_cfg.base_url}</code> (Version: <code>{duffel_cfg.api_version}</code>)</p>
                <p><b>Bearer Token Loaded:</b> <code>{'Yes' if duffel_cfg.is_configured else 'No (Add DUFFEL_ACCESS_TOKEN to .env)'}</code></p>
                <p><b>MySQL Target:</b> <code>{mysql_cfg.user}@{mysql_cfg.host}:{mysql_cfg.port}/{mysql_cfg.database}</code></p>
                <hr style="border:none;border-top:1px solid #E2E8F0;margin:0.75rem 0;">
                <p style="font-size:0.86rem;color:#475569;">
                    <b>Test vs Production Mode:</b> Duffel test tokens (<code>duffel_test_...</code>)
                    return simulated flight offers from Duffel Airways and test airline suppliers without
                    charging cards or creating real bookings. Replacing it with a live token
                    (<code>duffel_live_...</code>) queries real-time airline availability and live fares.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <div class="ff-card">
            <h4>Modular Project Architecture</h4>
            <ul>
                <li><code>config/settings.py</code> — Environment loading, currency/class constants, airport directory.</li>
                <li><code>services/auth.py</code> — Duffel Bearer token authentication header provider.</li>
                <li><code>services/flight_api.py</code> — Duffel Offer Requests, Offers, Places Suggestions &amp; validation.</li>
                <li><code>services/flight_parser.py</code> — ISO-8601 duration parser, slice/segment builder, Pandas transformer.</li>
                <li><code>database/connection.py &amp; queries.py</code> — MySQL connection manager, schema setup, parameterized SQL.</li>
                <li><code>components/</code> — Modular Streamlit search form, filters, flight cards, and comparison table.</li>
                <li><code>pages/</code> — Price Analytics (Plotly), Search History (MySQL), and About Project views.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_about_page()
