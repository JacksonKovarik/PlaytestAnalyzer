"""
Run options widget shared by ControlledScreen and FreeRangeScreen:
effort level, retrieval strategy and LLM provider.
"""

import streamlit as st

from connectors.providers import available_providers, default_provider_name
from strategies import available_strategies

_STRATEGY_ORDER = ["hybrid", "sql", "full"]


def render_run_options() -> dict:
    st.markdown("#### Run options")
    col_e, col_s, col_p = st.columns(3)
    with col_e:
        effort_level = st.radio(
            "Analysis Effort", options=["low", "medium", "high"], index=1, horizontal=True,
            help="Low — brief summary, fastest.  Medium — balanced.  High — detailed, slowest.",
        )
    strategies = available_strategies()
    names = [n for n in _STRATEGY_ORDER if n in strategies] + \
            sorted(n for n in strategies if n not in _STRATEGY_ORDER)
    with col_s:
        strategy = st.selectbox(
            "Retrieval Strategy", names,
            format_func=lambda n: f"{n} — {strategies[n].description}",
            help="What the LLM sees: raw files (full, the Phase 2 baseline), SQL aggregates, "
                 "or aggregates plus the most relevant raw events (hybrid).",
        )
    providers = sorted(available_providers())
    default = default_provider_name()
    with col_p:
        provider = st.selectbox(
            "LLM Provider", providers,
            index=providers.index(default) if default in providers else 0,
            help="'fake' runs offline with no API key and returns a placeholder report.",
        )
    return {"effort_level": effort_level, "strategy": strategy, "provider": provider}
