"""
ResultsScreen — VIEW

Displays the Markdown report returned by the LLM, along with session metadata
(game name, date, files used).  Offers download of the raw report and a
"Start Over" button that resets the entire flow.
"""

import streamlit as st


class ResultsScreen:

    def __init__(self, controller):
        self.controller = controller

    def render(self):
        results  = st.session_state.results
        metadata = results["metadata"]
        report   = results["report"]
        mode     = st.session_state.analysis_mode

        st.title("Analysis Report")

        # ── Session metadata strip ─────────────────────────────────────────
        st.markdown(
            f"**Game:** {metadata['game_name']} &nbsp;|&nbsp; "
            f"**Date:** {metadata['test_date']} &nbsp;|&nbsp; "
            f"**Mode:** {'Controlled' if mode == 'controlled' else 'Free-Range'}"
        )
        st.caption(
            f"Human dataset: `{metadata['human_file_name']}`  &nbsp;·&nbsp;  "
            f"Agent dataset: `{metadata['agent_file_name']}`"
        )
        st.divider()

        # ── Metrics panel (RunMetrics) ─────────────────────────────────────
        m = results.get("metrics")
        if m:
            est = " (est.)" if m["tokens_are_estimates"] else ""
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Strategy", m["strategy"])
            c2.metric(f"Input tokens{est}", f"{m['input_tokens']:,}")
            c3.metric(f"Output tokens{est}", f"{m['output_tokens']:,}")
            c4.metric("LLM latency", f"{m['llm_latency_s']:.2f} s")
            c5.metric("Context size", f"{m['context_chars']:,} chars")
            st.caption(
                f"Provider: `{m['provider']}` · model: `{m['model']}` · effort: {m['effort_level']} · "
                f"pipeline: {m['pipeline_latency_s']:.3f} s · events: {m['human_events']} human / "
                f"{m['agent_events']} agent"
            )
            if m["truncated"]:
                st.warning("The model hit its output-token cap, so this report is cut off. "
                           "Re-run with a higher effort level.")
            if m["provider"] == "fake":
                st.info("Offline fake provider: the report below is a placeholder. "
                        "Set OPENAI_API_KEY, ANTHROPIC_API_KEY or GEMINI_API_KEY and pick that provider for real findings.")
            st.divider()

        # ── Report body ────────────────────────────────────────────────────
        st.markdown(report)

        st.divider()

        # ── Actions ────────────────────────────────────────────────────────
        col_dl, col_json, col_back, col_reset = st.columns(4)

        with col_dl:
            st.download_button(
                label="Download Report (.md)",
                data=report,
                file_name=f"playtest_report_{metadata['game_name'].replace(' ', '_')}_{metadata['test_date']}.md",
                mime="text/markdown",
                use_container_width=True,
            )

        with col_json:
            if m:
                import json
                st.download_button(
                    label="Download Metrics (.json)",
                    data=json.dumps({"metadata": metadata, "metrics": m}, indent=2),
                    file_name="run.json", mime="application/json", use_container_width=True,
                )

        with col_back:
            if st.button("← Adjust Parameters", use_container_width=True):
                self.controller.go_back()

        with col_reset:
            if st.button("Start Over", type="secondary", use_container_width=True):
                self.controller.reset()
