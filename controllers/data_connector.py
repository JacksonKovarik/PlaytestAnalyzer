"""
DataConnector — CONTROLLER (server-side orchestration layer)

The seam between the UI/CLI and the analysis pipeline:

    PlaytestSet -> DatasetAdapter -> EventStore -> QueryStrategy
                -> LLMConnector (prompt) -> LLMProvider -> report + RunMetrics

Nothing here touches Streamlit; ScreenController and the CLI are its callers,
and both run exactly this code path.
"""

from __future__ import annotations

import time

from adapters import adapter_for
from connectors.llm_connector import LLMConnector
from connectors.providers import LLMProvider, default_provider_name, get_provider
from models.playtest_goal import PlaytestGoal
from models.playtest_set import PlaytestSet
from models.run_metrics import RunMetrics
from models.user_bounds import UserBounds
from storage.event_store import EventStore
from strategies import get_strategy


class DataConnector:

    def __init__(self, provider: LLMProvider | str | None = None):
        if provider is None:
            provider = default_provider_name()
        self.provider = get_provider(provider) if isinstance(provider, str) else provider
        self.llm = LLMConnector(self.provider)

    def run_analysis(
        self,
        *,
        playtest_set: PlaytestSet | None = None,
        human_file=None,
        agent_file=None,
        game_name: str = "",
        test_date: str = "",
        mode: str,
        goal_data: dict | None,
        bounds_data: dict | None,
        effort_level: str = "medium",
        strategy: str = "full",
    ) -> dict:
        """
        Run one analysis.  Pass either a ready ``playtest_set`` or two file-like
        objects (``human_file``/``agent_file``, e.g. Streamlit uploads) plus
        ``game_name``/``test_date``.

        Returns
        -------
        dict  { 'report': str, 'metadata': dict, 'metrics': dict, 'context': str }
        """
        t0 = time.perf_counter()

        # Step 1: dataset model (bytes only — no UI types below this line)
        pset = playtest_set or PlaytestSet.from_filelike(
            human_file, agent_file, game_name=game_name, test_date=test_date,
        )

        # Step 2: mode-specific parameter model
        goal, bounds = self._hydrate_parameters(mode, goal_data, bounds_data)

        # Step 3: ingest into the store when the strategy needs events
        strat = get_strategy(strategy)
        store = EventStore()
        notes: list[str] = []
        for source, data, name in (
            ("human", pset.human_bytes, pset.human_file_name),
            ("agent", pset.agent_bytes, pset.agent_file_name),
        ):
            adapter = adapter_for(name, data)
            if adapter is None:
                if strat.needs_events:
                    raise ValueError(
                        f"No dataset adapter for '{name}'. Use the 'full' strategy or a "
                        f"supported format (.csv, .json, .txt, .log)."
                    )
                continue
            store.add_events(adapter.parse(data, source=source, filename=name))

        # Step 4: choose the context
        query = self._retrieval_query(mode, goal, bounds)
        context = strat.build(playtest_set=pset, store=store, query=query)
        notes.extend(context.notes)
        pipeline_s = time.perf_counter() - t0

        # Step 5: prompt + provider call
        response, prompt_chars = self.llm.analyze(
            context_text=context.text, metadata=pset.to_metadata(), mode=mode,
            goal=goal, bounds=bounds, effort_level=effort_level,
        )

        metrics = RunMetrics(
            provider=self.provider.name,
            model=response.model,
            strategy=strat.name,
            mode=mode,
            effort_level=effort_level,
            context_chars=context.chars,
            context_tokens_est=context.tokens_est,
            prompt_chars=prompt_chars,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            llm_latency_s=round(response.latency_s, 4),
            pipeline_latency_s=round(pipeline_s, 4),
            total_latency_s=round(time.perf_counter() - t0, 4),
            truncated=response.truncated,
            tokens_are_estimates=response.tokens_are_estimates,
            human_events=store.count("human"),
            agent_events=store.count("agent"),
        )
        return {
            "report": response.text,
            "metadata": {**pset.to_metadata(), "notes": notes},
            "metrics": metrics.to_dict(),
            "context": context.text,
        }

    # ── Private helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _retrieval_query(mode: str, goal: PlaytestGoal | None, bounds: UserBounds | None) -> str:
        if mode == "controlled" and goal:
            return " ".join([goal.target_problem, goal.success_criteria,
                             " ".join(goal.focus_areas), goal.context])
        if bounds:
            return " ".join([bounds.priority_hint, bounds.game_parameters,
                             "exploit bug anomaly impossible unexpected"])
        return ""

    def _hydrate_parameters(self, mode: str, goal_data: dict | None, bounds_data: dict | None) -> tuple:
        if mode == "controlled":
            if not goal_data:
                raise ValueError("DataConnector: goal_data is required for controlled mode")
            return PlaytestGoal(**goal_data), None
        if mode == "freerange":
            if not bounds_data:
                raise ValueError("DataConnector: bounds_data is required for freerange mode")
            return None, UserBounds(**bounds_data)
        raise ValueError(
            f'DataConnector: unknown mode "{mode}". Expected "controlled" or "freerange".'
        )
