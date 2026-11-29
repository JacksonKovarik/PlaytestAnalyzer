"""
LLMConnector — CONNECTOR (prompt construction)

Single responsibility: turn the analysis parameters plus the dataset context
chosen by a QueryStrategy into a system prompt and a user message, then send
them through whichever LLMProvider it was given.

Phase 3 change: the provider SDK call moved behind the LLMProvider port
(connectors/providers/) and the dataset section is supplied by a
QueryStrategy instead of always being the two raw files.  Controlled and
free-range remain prompt templates, orthogonal to the retrieval strategy.
"""

from __future__ import annotations

from connectors.providers.base import LLMProvider, LLMResponse
from models.playtest_goal import PlaytestGoal
from models.user_bounds import UserBounds


class LLMConnector:

    # Output budgets cover reasoning + visible tokens on reasoning models.
    EFFORT_CONFIG = {
        "low": {
            "max_tokens": 4096,
            "directive": (
                "Be concise. Limit each report section to 2–3 bullet points. "
                "Surface only the most critical findings. Skip minor observations."
            ),
        },
        "medium": {
            "max_tokens": 8192,
            "directive": (
                "Provide a balanced report. Each section should be thorough but focused. "
                "Include the top findings with brief supporting evidence."
            ),
        },
        "high": {
            "max_tokens": 16384,
            "directive": (
                "Provide a thorough, detailed analysis. Cite specific rows or values "
                "from the data for every finding. Expand each section fully."
            ),
        },
    }

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    # ── Public API ────────────────────────────────────────────────────────────

    def build_prompts(
        self, *, context_text: str, metadata: dict, mode: str,
        goal: PlaytestGoal | None, bounds: UserBounds | None, effort_level: str = "medium",
    ) -> tuple[str, str]:
        config = self._config(effort_level)
        system = self._build_system_prompt(metadata, config["directive"])
        task = self._build_controlled_task(goal) if mode == "controlled" else self._build_freerange_task(bounds)
        return system, f"{task}\n\n{context_text}"

    def analyze(
        self, *, context_text: str, metadata: dict, mode: str,
        goal: PlaytestGoal | None, bounds: UserBounds | None, effort_level: str = "medium",
    ) -> tuple[LLMResponse, int]:
        """Returns the provider response and the prompt size in characters."""
        system, user = self.build_prompts(
            context_text=context_text, metadata=metadata, mode=mode,
            goal=goal, bounds=bounds, effort_level=effort_level,
        )
        effort = effort_level if effort_level in self.EFFORT_CONFIG else "medium"
        response = self.provider.complete(
            system=system, user=user, effort=effort,
            max_output_tokens=self._config(effort_level)["max_tokens"],
        )
        return response, len(system) + len(user)

    # ── Prompt templates ──────────────────────────────────────────────────────

    def _config(self, effort_level: str) -> dict:
        return self.EFFORT_CONFIG.get(effort_level, self.EFFORT_CONFIG["medium"])

    def _build_system_prompt(self, metadata: dict, effort_directive: str) -> str:
        return (
            f'You are the Comparison Engine for a game playtesting analysis system.\n\n'
            f'Your purpose is to compare two playtesting datasets for '
            f'"{metadata["game_name"]}" (session date: {metadata["test_date"]}) '
            f'and produce an actionable report for a game designer or QA engineer.\n\n'
            f'Dataset A is from HUMAN playtesters.\n'
            f'Dataset B is from an AGENTIC (AI) playtester.\n\n'
            f'You will receive dataset context after the task brief. It is either the full raw '
            f'files or SQL aggregates plus retrieved raw events, as stated in the context. '
            f'Your analysis must:\n'
            f'1. Identify behavioural patterns that differ significantly between humans and the agent.\n'
            f'2. Flag any gameplay exploits, loopholes, or unintended strategies the agent discovered.\n'
            f'3. Surface any data anomalies that suggest bugs (impossible values, missing states, etc.).\n'
            f'4. Be specific — cite evidence from the data, not general observations.\n'
            f'5. Remain objective; do not assume agent behaviour is "wrong" just because it differs.\n\n'
            f'EFFORT LEVEL INSTRUCTION: {effort_directive}\n\n'
            f'Format your response as a structured Markdown report.'
        )

    def _build_controlled_task(self, goal: PlaytestGoal) -> str:
        return (
            "## Analysis Mode: CONTROLLED\n\n"
            "You have been given a specific investigation brief. Focus your entire "
            "analysis on this brief. Do not report findings outside its scope unless "
            "they represent a critical safety or progression-breaking bug.\n\n"
            f"{goal.to_prompt_fragment()}\n\n"
            "Produce your report with the following sections:\n"
            "1. **Investigation Summary** — restate the problem in your own words\n"
            "2. **Evidence From Human Data** — relevant excerpts and patterns\n"
            "3. **Evidence From Agent Data** — relevant excerpts and patterns\n"
            "4. **Comparison** — direct contrast of the two datasets\n"
            "5. **Verdict** — does the data confirm the target problem? Cite your reasoning.\n"
            "6. **Recommendations** — concrete next steps for the design team"
        )

    def _build_freerange_task(self, bounds: UserBounds) -> str:
        return (
            "## Analysis Mode: FREE-RANGE\n\n"
            "Perform open-ended discovery across both datasets. You are looking for "
            "anything interesting: exploits, strategic divergences, bugs, or unexpected "
            "agent behaviour.\n\n"
            f"{bounds.to_prompt_fragment()}\n\n"
            "Produce your report with the following sections:\n"
            "1. **Executive Summary** — 3–5 bullet points of the most important findings\n"
            "2. **Exploits & Unintended Strategies** — list each with supporting data\n"
            "3. **Behavioural Divergences** — where human and agent strategies differ most\n"
            "4. **Potential Bugs** — data anomalies that suggest implementation errors\n"
            "5. **Recommendations** — ranked by severity"
        )
