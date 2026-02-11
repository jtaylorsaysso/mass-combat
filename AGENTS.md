# Instructions for AI Agents

## Project Overview

**Mass Combat RTS Wargame** — A pygame-based real-time strategy simulation featuring hierarchical army organization and morale-based AI inspired by Total War games.

### Current State (Phase 1 Complete ✅)

The codebase has been refactored from a 590-line monolith into a modular architecture:

```
mass-combat/
├── config.py                    # All game constants + hierarchy sizes
├── main.py                      # Game loop entry point
└── src/
    ├── entities/
    │   ├── unit_stats.py        # UnitStats class + sprite generation
    │   └── army.py              # Army data container with hierarchy mapping
    ├── combat/
    │   ├── bullet_pool.py       # Object-pooled projectile storage
    │   └── collision.py         # Grid-based hit detection
    ├── AI/
    │   ├── unit_ai.py           # Per-unit movement + firing logic
    │   ├── squad_ai.py          # [STUB] Squad-level coordination (Phase 3)
    │   ├── company_ai.py        # [STUB] Company-level tactics (Phase 3)
    │   ├── division_ai.py       # [STUB] Division-level strategy (Phase 4)
    │   └── army_ai.py           # [STUB] Army-level grand strategy (Phase 4)
    └── rendering/
        ├── rendering.py         # Unit + bullet drawing
        └── ui_rendering.py      # HUD + victory screen
```

### Army Hierarchy

```
Army (800 units)
├── Division (200) × 4
│   └── Company (50) × 4
│       └── Squad (10) × 5
│           └── Unit (1) × 10
```

**Key Design:** Units stored in flat numpy arrays (SoA) for performance. Hierarchy is a logical overlay using index mappings (`squad_of`, `company_of`, `division_of` arrays).

### Unit Classes

- **Grunt (50%)** — Balanced stats, army backbone
- **Sniper (25%)** — Long range, high accuracy, slow fire rate
- **Rusher (25%)** — Fast, short range, inaccurate spray

### Performance Constraints

- **Soft cap:** ~2000 total units (1000 per side) before frame drops
- **Current default:** 800 vs 800 (within hierarchy structure)
- All logic uses vectorized numpy operations for efficiency

---

## Roadmap

### ✅ Phase 1 — Foundation Refactor (COMPLETE)

- Decomposed monolith into 9 modules
- Added hierarchy data structures to `Army` class
- Preserved identical behavior to original

### 🎯 Phase 2 — Morale System (NEXT)

**Core interest of the project.** Interleave morale early per user request.

- Add `squad_morale[80]` array per army (float 0.0–1.0)
- Morale events:
  - **Drain:** casualties in squad (Phase 2A), contagious routing (Phase 2B)
  - **Recover:** numerical advantage, rallying
- **Break threshold:** `squad_morale < 0.3` → units flee
- **Rally threshold:** `squad_morale > 0.5` → units rejoin fight
- **Flee behavior:**
  - Run to nearest border **AWAY from enemy**
  - Normal speed (1.0x)
  - No firing while fleeing
- **Visualization:**
  - HUD: morale bars per division

### 📋 Phase 3 — Squad & Company AI

- Squad AI: coordinated targeting, formation coherence
- Company AI: assign squad objectives (advance/hold/support)
- Orders flow: Company → Squad → Unit
- Broken squads ignore orders, flee individually

### 📋 Phase 4 — Division & Army AI

- Division AI: sector control, flanking, reserves
- Army AI: grand strategy (aggressive/defensive/balanced)
- AI personality types with different decision weights

### 📋 Phase 5 — Game Mode

- Pre-battle army composition screen
- Victory/defeat scoring (kills, fled, morale)
- Player controls at Army level (issue division orders)
- Win conditions: enemy routed or destroyed

---

## Development Guidelines

### Code Style

- **Vectorized operations:** Always use numpy array operations, avoid per-unit loops
- **Hierarchy access:** Use `Army.squad_slice(id)`, `company_slice(id)`, `division_slice(id)` for efficient slicing
- **State tracking:** Keep all per-unit state in flat arrays on `Army` object
- **Module boundaries:** Combat logic in `src/combat/`, AI in `src/AI/`, rendering in `src/rendering/`

### Testing Strategy

- **Manual verification:** Primary method (pygame visual testing)
- **Smoke tests:** Module import checks, basic data structure validation
- **Performance:** Monitor FPS at 800v800 (target: ~60fps)

### AI Development Pattern

When implementing layered AI (Phases 2-4):

1. Add state arrays to `Army` (e.g., `squad_morale`)
2. Create update function in appropriate `src/AI/*_ai.py` module
3. Call from `main.py` game loop in correct order
4. Visualize state in HUD for debugging

### Player Control Philosophy

Build AI as if no player exists. Player will issue high-level orders at Army level, but all tactical/operational AI must function autonomously. This ensures:

- AI vs AI battles work perfectly
- Player commands are strategic suggestions, not micromanagement
- System degrades gracefully if player doesn't intervene

---

## Current Implementation Details

### Army Class (`src/entities/army.py`)

Central data structure holding:

- **Per-unit arrays:** `pos`, `alive`, `state`, `cooldowns`, `classes`, `anim_offsets`
- **Hierarchy mappings:** `squad_of[i]`, `company_of[i]`, `division_of[i]`
- **Bullet pool:** `bullets` (BulletPool instance)
- **Convenience methods:** `alive_count()`, `alive_indices()`, `squad_slice(id)`

### Unit States

- `0` — Idle
- `1` — Running
- `2` — Shooting
- *(Future: `3` — Fleeing)*

### Game Loop Structure (`main.py`)

```python
while running:
    # Events (keyboard input)
    # Update (if not paused):
    #   - AI: update_army(green, red, dt)
    #   - Physics: bullets.update(dt)
    #   - Collision: grid_collide()
    # Render:
    #   - render_bullets()
    #   - render_team()
    #   - draw_hud()
```

---

## Quick Reference

### Running the Game

```bash
cd /home/jamest/Desktop/dev/mass-combat
python main.py
```

### Controls

- **R** — Restart battle
- **Space** — Pause/unpause
- **Up/Down** — Increase/decrease army size (for testing)
- **Escape** — Quit

### Key Files for Phase 2

- `src/entities/army.py` — Add `squad_morale` array
- `src/AI/squad_ai.py` — Morale update logic
- `src/AI/unit_ai.py` — Add flee behavior
- `src/rendering/ui_rendering.py` — Morale visualization
- `config.py` — Morale constants (thresholds, drain/recovery rates)
