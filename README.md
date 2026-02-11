# Mass Combat RTS Wargame

A pygame-based real-time strategy simulation featuring hierarchical army organization and morale-based AI inspired by Total War games.

## Features

- **800 vs 800 unit battles** with three distinct unit classes
- **Hierarchical organization:** Army → Division → Company → Squad → Unit
- **Vectorized numpy combat** for smooth performance
- **Morale system** — squads track morale, break under pressure, and flee to safety

## Quick Start

### Requirements

- Python 3.8+
- pygame
- numpy

### Installation

```bash
pip install pygame numpy
```

### Running

```bash
python main.py
```

## Controls

| Key | Action |
|-----|--------|
| **R** | Restart battle |
| **Space** | Pause/unpause |
| **Up/Down** | Adjust army size (testing) |
| **Escape** | Quit |

## Unit Classes

| Class | Distribution | Characteristics |
|-------|-------------|-----------------|
| **Grunt** | 50% | Balanced stats, army backbone |
| **Sniper** | 25% | Long range, high accuracy, slow fire |
| **Rusher** | 25% | Fast, short range, inaccurate spray |

## Army Structure

```
Army (800)
├── Division (200) × 4
│   └── Company (50) × 4
│       └── Squad (10) × 5
│           └── Unit (1) × 10
```

Morale is tracked at the **Squad** level (10 units). When a squad's morale breaks, all units flee individually to the nearest border.

## Architecture

```
mass-combat/
├── config.py              # Game constants
├── main.py                # Entry point
└── src/
    ├── entities/          # Unit stats, army data
    ├── combat/            # Bullets, collision
    ├── AI/                # Unit/squad/company/division AI
    └── rendering/         # Graphics, UI
```

## Development Status

- ✅ **Phase 1:** Modular refactor complete
- ✅ **Phase 2A:** Basic Morale System (Complete)
- 🎯 **Phase 2B:** Advanced Morale Mechanics (Next)
- 📋 **Phase 3:** Squad & company AI
- 📋 **Phase 4:** Division & army AI
- 📋 **Phase 5:** Game mode & player controls

See [AGENTS.md](AGENTS.md) for detailed roadmap and development guidelines.

## Performance

- **Target:** 60 FPS at 800v800
- **Soft cap:** ~2000 total units before frame drops
- Uses vectorized numpy operations for efficiency

## License

MIT
