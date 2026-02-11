"""
CONFIG — All constants for the stickman RTS wargame.
"""

# ---------------------------------------------------------------------------
# DISPLAY
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1280, 800
BG_COLOR = (20, 20, 30)
FPS_CAP = 60

# ---------------------------------------------------------------------------
# ARMY LAYOUT
# ---------------------------------------------------------------------------
MARGIN_X = 50
ARMY_GAP = 200

# ---------------------------------------------------------------------------
# HIERARCHY SIZES
# ---------------------------------------------------------------------------
UNITS_PER_SQUAD = 10
SQUADS_PER_COMPANY = 5
COMPANIES_PER_DIVISION = 4
DIVISIONS_PER_ARMY = 4

SQUAD_SIZE = UNITS_PER_SQUAD                                    # 10
COMPANY_SIZE = UNITS_PER_SQUAD * SQUADS_PER_COMPANY             # 50
DIVISION_SIZE = COMPANY_SIZE * COMPANIES_PER_DIVISION           # 200
ARMY_SIZE = DIVISION_SIZE * DIVISIONS_PER_ARMY                  # 800

# MORALE SYSTEM
BREAK_THRESHOLD = 0.3           # Morale below this → squad breaks
RALLY_THRESHOLD = 0.5           # Morale above this → squad rallies
CASUALTY_DRAIN_RATE = 0.5       # Morale drain per 100% casualties per second
BASE_RECOVERY_RATE = 0.05       # Natural recovery (faster to allow rallying)
FLEE_SPEED_MULTIPLIER = 1.0     # Normal speed

# Counts per army
NUM_SQUADS = ARMY_SIZE // UNITS_PER_SQUAD                       # 80
NUM_COMPANIES = ARMY_SIZE // COMPANY_SIZE                       # 16
NUM_DIVISIONS = DIVISIONS_PER_ARMY                              # 4

# ---------------------------------------------------------------------------
# SPRITE / HIT SETTINGS
# ---------------------------------------------------------------------------
# UNIT STATES
IDLE = 0
RUN = 1
SHOOT = 2
FLEEING = 3

SPRITE_W, SPRITE_H = 5, 9
HIT_RADIUS = 4
HP = 1

# ---------------------------------------------------------------------------
# BULLET SETTINGS
# ---------------------------------------------------------------------------
BULLET_SPEED = 400.0
BULLET_RADIUS = 2

# ---------------------------------------------------------------------------
# COLLISION GRID
# ---------------------------------------------------------------------------
CELL_SIZE = 20

# ---------------------------------------------------------------------------
# ARMY SIZE CONTROLS (for testing / sandbox mode)
# ---------------------------------------------------------------------------
INITIAL_ARMY_SIZE = ARMY_SIZE  # default to hierarchy-correct 800
MIN_ARMY = 100
MAX_ARMY = 2000               # soft cap for performance
ARMY_STEP = 100

# ---------------------------------------------------------------------------
# COLORS
# ---------------------------------------------------------------------------
GREEN_TEAM = (0, 255, 60)
RED_TEAM = (255, 40, 30)
GREEN_BULLET = (150, 255, 150)
RED_BULLET = (255, 150, 130)
HUD_COLOR = (200, 200, 200)
