# Playtest Analysis Report: Human vs. Agentic Comparison

**Session Date:** 2026-11-25  
**Context:** Minecraft Java Survival (Plains Spawn)  
**Datasets Analyzed:** Dataset A (Human, `human_mc_session_001`) vs. Dataset B (AI Agent, `agent_mc_session_001`)

---

## 1. Executive Summary

* **Tool Progression & Mining Rule Bypasses:** Both human and agent datasets exhibit server-side validation failures where harvest tier rules are violated (e.g., mining `iron_ore` with a `wooden_pickaxe` and `iron_shovel` returning `action_success: true`).
* **Sub-Tick Action Pacing & Consumption Exploits:** The agent executes complex multi-step actions at non-human velocities ($\Delta t < 0.3\,\text{s}$), including instant food consumption and instant table-less crafting.
* **Physics & Velocity Violations:** The agent regularly moves at velocities exceeding standard Minecraft limits (e.g., $10.6\,\text{blocks/s}$ sprint-jumps), while also descending rapidly without taking fall damage.
* **Synthetic Geometric Navigation:** The agent’s camera yaw and pitch values are snapped entirely to multiples of $45^\circ$ and $15^\circ$, differing sharply from natural human micro-adjustments.
* **Hunger & Saturation State Anomalies:** The human player successfully consumed food while already at maximum hunger ($20/20$), indicating a missing server-side hunger saturation check.

---

## 2. Exploits & Unintended Strategies

### Finding 1: Instant Food Consumption Bypass
* **Observation:** The agent consumed `baked_potato` in 0.43 seconds (Event 8: $\Delta t = 0.43\,\text{s}$) and 0.66 seconds (Event 71: $\Delta t = 0.66\,\text{s}$), immediately restoring hunger and health.
* **Supporting Data:** Vanilla Java eating time is fixed at 32 ticks (1.61 seconds). Both the human player (e.g., Event 3: $\Delta t = 0.55\,\text{s}$) and the agent bypass this eating timer. The agent abuses this to trigger instantaneous mid-movement healing during combat and travel without the required movement penalty.

### Finding 2: "Pocket" Crafting Table & Instant Workbench Access
* **Observation:** The agent crafts 3x3 recipes (furnace, tools) instantly anywhere without placing a block in world space, simply by holding `crafting_table` in hand.
* **Supporting Data:** In Agent Events 22, 69, and 97, the agent crafts a `furnace` with `item_equipped: "crafting_table"` without placing the block at its feet or interacting with an existing placed tile entity. In contrast, the human explicitly placed crafting tables in world space (Human Event 94).

---

## 3. Behavioural Divergences

### Finding 3: Discrete Geometric Aiming vs. Continuous Camera Motion
* **Observation:** The agent does not simulate continuous human mouse movement; yaw and pitch snap to exact fixed increments.
* **Supporting Data:** Across all 100 agent events, yaw values are strictly discrete multiples of $45^\circ$ ($\{-135^\circ, -90^\circ, -45^\circ, 0^\circ, 45^\circ, 90^\circ, 135^\circ, 180^\circ\}$) and pitch values are strictly multiples of $15^\circ$ ($\{-30^\circ, 0^\circ, 15^\circ, 45^\circ\}$). The human displays natural floating-point head orientation (e.g., yaw $32.58^\circ$, pitch $-60.87^\circ$).

### Finding 4: APM (Actions Per Minute) and Action Pacing
* **Observation:** The agent completes 100 actions within ~56 seconds (averaging $\sim 0.56\,\text{s}$ per action), maintaining maximum sprint-jump frequency without pause. 
* **Supporting Data:** The human test lasted 7 minutes 45 seconds (465 seconds total) with frequent `idle` (Human Events 21, 24, 34, 47, 53, 98), `look_around`, and inventory management pauses. The agent eliminated all UI overhead and exploration pauses via direct programmatic calls (`query_state`, `pathfind_move`).

---

## 4. Potential Bugs

### Finding 5: Server-Side Tool Tier & Harvest Validation Failure
* **Observation:** Blocks are marked `action_success: true` despite being broken with invalid tools under vanilla rules.
* **Supporting Data:** 
  * Agent Event 68 & Human Event 76: `target: "iron_ore"` broken with `wooden_pickaxe` successfully.
  * Human Event 84: `iron_ore` mined successfully with `iron_shovel`.
  * Agent Events 15 & 27: `target: "coal_ore"` mined successfully with `iron_shovel`.
  * Conversely, Human Events 69 and 72 fail when mining `iron_ore` with `iron_shovel`, demonstrating internal server inconsistency in how shovel mining checks are evaluated.

### Finding 6: Physics Engine Speed Violation (Super-Sprinting)
* **Observation:** The agent traverses horizontal distance at speeds exceeding the engine's hard cap for sprint-jumping ($7.12\,\text{blocks/s}$).
* **Supporting Data:** In Agent Event 20, the agent travels from $(131.40, 65.0, -314.28)$ to $(134.56, 65.0, -311.06)$ in $\Delta t = 0.70\,\text{s}$. The horizontal displacement is:
  $$\sqrt{(134.56 - 131.40)^2 + (-311.06 - -314.28)^2} = \sqrt{3.16^2 + 3.22^2} \approx 4.51\,\text{blocks}$$
  Velocity: $4.51 / 0.70 = 6.44\,\text{blocks/s}$.  
  More egregiously, between Agent Events 28 and 29: from $(139.26, 64.0, -311.34)$ to $(135.93, 64.0, -313.01)$ in $\Delta t = 0.45\,\text{s}$ across a displacement of $3.72\,\text{blocks}$, yielding **$8.27\,\text{blocks/s}$**, exceeding the vanilla engine sprint-jumping limit without speed status effects.

### Finding 7: Consumption at Maximum Hunger Saturation
* **Observation:** The game logic allows players to consume solid food items while the hunger bar is full ($20/20$).
* **Supporting Data:** Human Event 3: executes `eat_food` on `baked_potato` while `hunger: 20` and `health: 20.0` with `action_success: true`. Human Event 51: executes `eat_food` on `bread` with `hunger: 20`. In vanilla survival, eating non-golden food is restricted unless hunger is below 20.

### Finding 8: Missing Environmental & Fall Damage Validation
* **Observation:** Rapid vertical descent down ravines/hills registers zero impact damage.
* **Supporting Data:** Across Agent Events 54 to 62, the agent descends from $Y=64.0$ down to $Y=61.0$ while sprint-jumping across uneven terrain (and later down from $Y=62$ to $Y=61$ repeatedly) without receiving any fall ticks, impact latency, or health deductions (`health` remains locked at 19.0 or 20.0).

---

## 5. Recommendations (Ranked by Severity)

1. **HIGH (Security/Integrity): Enforce Authoritative Harvest Tiers Server-Side.**  
   Patch the block-break event loop to verify item harvest levels before returning `action_success: true`. Reject drops and mining completion for `iron_ore` mined with wooden tools or shovels.
2. **HIGH (Anti-Cheat/Exploit): Validate Item Use & Action Timing.**  
   Enforce the mandatory 32-tick channel time on food consumption. Reject and drop incoming network packets attempting `consume_food` or `craft_item` when action delta times fall below baseline animation durations.
3. **MEDIUM (Game Logic): Fix Crafting Proximity & Container Checks.**  
   Require a placed `crafting_table` block entity within a 4.5-block reach distance to authorize recipes requiring a 3x3 grid. Holding the item equipped should not grant workbench privileges.
4. **MEDIUM (Movement Verification): Implement Movement Delta Clamping.**  
   Implement a server-side position validation check to detect horizontal speeds exceeding $\sim 7.12\,\text{blocks/s}$ and rubberband/flag entities violating vanilla kinematic bounds.
5. **LOW (Agent Realism & Benchmark Quality): Smooth Synthetic Agent Inputs.**  
   If the agent is intended to model human play behavior in playtesting suites, implement Bezier curve mouse smoothing and introduce simulated visual reaction delays to eliminate snapped cardinal/intercardinal camera angles.