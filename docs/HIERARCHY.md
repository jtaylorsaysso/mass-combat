# Hierarchy Data Model

## Overview

The army hierarchy is implemented as a **logical overlay** on flat numpy arrays, not as nested objects. This design prioritizes performance for vectorized operations while maintaining organizational structure.

## Data Layout

### Flat Arrays (Structure of Arrays)

All per-unit data lives in flat numpy arrays on the `Army` object:

```python
class Army:
    # Per-unit state (all arrays of length `count`)
    pos: np.ndarray           # (N, 2) float32 — x, y positions
    alive: np.ndarray         # (N,) bool — is unit alive
    state: np.ndarray         # (N,) int8 — 0=idle, 1=run, 2=shoot, 3=flee
    cooldowns: np.ndarray     # (N,) float32 — time until can fire
    classes: np.ndarray       # (N,) int8 — 0=Grunt, 1=Sniper, 2=Rusher
    anim_offsets: np.ndarray  # (N,) float32 — animation timing offset
    
    # Hierarchy mappings (all arrays of length `count`)
    squad_of: np.ndarray      # (N,) int32 — which squad (0..79)
    company_of: np.ndarray    # (N,) int32 — which company (0..15)
    division_of: np.ndarray   # (N,) int32 — which division (0..3)
```

### Hierarchy Mappings

Units are assigned to organizational groups via simple index math:

```python
# Example: 800-unit army
unit_index = 37

squad_id = unit_index // 10           # = 3 (squad 3)
company_id = squad_id // 5            # = 0 (company 0)
division_id = company_id // 4         # = 0 (division 0)
```

This is pre-computed in `Army.__init__()`:

```python
self.squad_of = np.arange(count) // UNITS_PER_SQUAD
self.company_of = self.squad_of // SQUADS_PER_COMPANY
self.division_of = self.company_of // COMPANIES_PER_DIVISION
```

## Accessing Groups

### Slice Methods

The `Army` class provides convenience methods for efficient slicing:

```python
# Get all units in squad 5
s = army.squad_slice(5)      # slice(50, 60)
squad_positions = army.pos[s]
squad_alive = army.alive[s]

# Get all units in company 2
c = army.company_slice(2)    # slice(100, 150)
company_positions = army.pos[c]

# Get all units in division 1
d = army.division_slice(1)   # slice(200, 400)
division_positions = army.pos[d]
```

### Boolean Masking

For more complex queries, use boolean masks:

```python
# All alive units in squad 5
s = army.squad_slice(5)
alive_in_squad = army.alive[s]
positions = army.pos[s][alive_in_squad]

# All snipers in division 0
d = army.division_slice(0)
is_sniper = army.classes[d] == 1
sniper_positions = army.pos[d][is_sniper]
```

## Hierarchy Constants

Defined in `config.py`:

```python
UNITS_PER_SQUAD = 10
SQUADS_PER_COMPANY = 5      # → 50 units per company
COMPANIES_PER_DIVISION = 4  # → 200 units per division
DIVISIONS_PER_ARMY = 4      # → 800 units per army

NUM_SQUADS = 80             # per army
NUM_COMPANIES = 16          # per army
NUM_DIVISIONS = 4           # per army
```

## Per-Squad State (Phase 2+)

Higher-level state (e.g., morale) is tracked in separate arrays indexed by group ID:

```python
class Army:
    # ... existing per-unit arrays ...
    
    # Per-squad state (Phase 2A - Implemented)
    squad_morale: np.ndarray  # (80,) float32 — morale 0.0-1.0 per squad
    
    # Future: per-company state (Phase 3)
    company_orders: np.ndarray  # (16,) int8 — assigned objective
    
    # Future: per-division state (Phase 4)
    division_sector: np.ndarray  # (4,) int8 — assigned map sector
```

Access pattern:

```python
# Get morale of the squad that unit 37 belongs to
unit_id = 37
squad_id = army.squad_of[unit_id]  # = 3
morale = army.squad_morale[squad_id]

# Update morale for all units in a squad
squad_id = 5
s = army.squad_slice(squad_id)
if np.sum(army.alive[s]) < 3:  # Heavy casualties
    army.squad_morale[squad_id] -= 0.2
```

## Performance Characteristics

### ✅ Fast Operations

- Slice entire squad/company/division: `O(1)` slice creation
- Vectorized operations on groups: `O(N)` but SIMD-optimized
- Boolean masking: `O(N)` single pass

### ❌ Avoid

- Per-unit loops: `for i in range(800): ...`
- Nested object traversal: `army.divisions[0].companies[0].squads[0].units[0]`
- Repeated small allocations

## Example: Squad Morale Update (Phase 2A - Implemented)

```python
def update_squad_morale(army, dt):
    """Update morale for all squads based on casualties."""
    for squad_id in range(NUM_SQUADS):
        s = army.squad_slice(squad_id)
        alive_count = np.sum(army.alive[s])
        
        # Morale drains with casualties
        casualty_rate = 1.0 - (alive_count / UNITS_PER_SQUAD)
        army.squad_morale[squad_id] -= casualty_rate * 0.1 * dt
        
        # Clamp to [0, 1]
        army.squad_morale[squad_id] = np.clip(
            army.squad_morale[squad_id], 0.0, 1.0
        )
```

This pattern scales to company/division-level AI in later phases.
