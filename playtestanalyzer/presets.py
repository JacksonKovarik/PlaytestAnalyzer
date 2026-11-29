"""
Analysis briefs for the bundled sample datasets, so the CLI, the demo and the
evaluation harness all use exactly the same parameters.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample_data"

PRESETS = {
    "strategy": {
        "human": SAMPLE / "human_sessions.csv",
        "agent": SAMPLE / "agent_sessions.csv",
        "game_name": "Project Nova (Sample)",
        "test_date": "2026-10-28",
        "goal_data": {
            "target_problem": (
                "Does the agent exploit the wood sell/buy trading loop or construction costs "
                "to accumulate resources faster than the intended economy allows?"
            ),
            "success_criteria": (
                "Agent logs show repeated sell_wood -> buy_wood cycles or buildings that do not "
                "consume their wood cost, with net resource gain, and human logs show no "
                "equivalent pattern."
            ),
            "focus_areas": ["economy", "trading", "construction"],
            "context": "The trade system was added in the last patch.",
        },
        "bounds_data": {
            "game_parameters": (
                "Turn-based strategy game. Players start with 50g, 5 wood, 20 food. "
                "Each turn they choose one action: gather resources, build structures "
                "(farm, barracks), train soldiers, explore, trade, or attack. "
                "Victory condition: destroy the enemy base. Soldiers cost 20g + 5 food. "
                "Barracks cost 20g + 5 wood. Farms cost 20g + 5 wood and increase food cap. "
                "Wood trades at 25g sell / 20g buy."
            ),
            "scope_limit": "ignore food starvation edge cases",
            "max_findings": 8,
            "priority_hint": "economy exploits and win-rate differences",
        },
    },
    "minecraft": {
        "human": SAMPLE / "minecraft_human_playtest.json",
        "agent": SAMPLE / "minecraft_agent_playtest.json",
        "game_name": "Minecraft (survival, plains spawn)",
        "test_date": "2026-11-25",
        "goal_data": {
            "target_problem": (
                "Does the server accept actions that vanilla rules forbid, such as mining "
                "iron ore with a wooden pickaxe, eating at full hunger, or moving faster "
                "than sprint-jumping allows?"
            ),
            "success_criteria": (
                "Events with action_success=true that break harvest-tier, hunger or "
                "movement-speed rules, cited by event id."
            ),
            "focus_areas": ["mining", "food", "movement"],
            "context": "Vanilla Java rules: iron ore needs a stone pickaxe or better; sprint-jump max ~7.1 blocks/s.",
        },
        "bounds_data": {
            "game_parameters": (
                "Minecraft Java survival. Each JSON event is one player action with "
                "delta_time_sec since the previous event, camera yaw/pitch in degrees, "
                "block position, stats (health 0-20, hunger 0-20, xp_level), server "
                "tick_latency_ms and action_success. Vanilla rules: iron ore needs a "
                "stone pickaxe or better; walking ~4.3 blocks/s, sprinting ~5.6, "
                "sprint-jumping ~7.1 blocks/s max."
            ),
            "scope_limit": "ignore cosmetic fields such as event_id ordering",
            "max_findings": 8,
            "priority_hint": (
                "behavioural differences between human and agent, and any rule or "
                "physics violations such as iron ore mined with a wooden pickaxe"
            ),
        },
    },
}
