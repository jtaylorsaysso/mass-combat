"""
ARMY — Data container for one side's units.
==========================================
Holds all per-unit numpy arrays and the hierarchy index mapping.
"""

import numpy as np

from config import (
    MARGIN_X, ARMY_GAP,
    UNITS_PER_SQUAD, SQUADS_PER_COMPANY,
    COMPANIES_PER_DIVISION, DIVISIONS_PER_ARMY,
    NUM_SQUADS, NUM_COMPANIES, NUM_DIVISIONS,
)
from src.combat.bullet_pool import BulletPool


class Army:
    """
    All state for one army (one side of the battle).

    The hierarchy is a logical overlay on flat arrays:
        unit index -> squad -> company -> division -> army

    e.g. unit 37 belongs to squad 3, company 0, division 0.
    """

    def __init__(self, count, side, w, h):
        self.count = count
        self.side = side                       # "left" or "right"

        # --- Core per-unit arrays ---
        self.pos, self.cooldowns, self.anim_offsets, self.classes = \
            self._spawn(count, side, w, h)
        self.alive = np.ones(count, dtype=bool)
        self.state = np.zeros(count, dtype=np.int8)  # 0=idle, 1=run, 2=shoot

        # --- Bullet pool ---
        self.bullets = BulletPool()

        # --- Hierarchy index mapping ---
        # These map each unit index to its organisational group.
        self.squad_of = np.arange(count, dtype=np.int32) // UNITS_PER_SQUAD
        self.company_of = self.squad_of // SQUADS_PER_COMPANY
        self.division_of = self.company_of // COMPANIES_PER_DIVISION

        # --- Morale tracking (Phase 2) ---
        self.squad_morale = np.ones(NUM_SQUADS, dtype=np.float32)  # Start at 1.0 (full morale)
        self.squad_alive_last = np.full(NUM_SQUADS, UNITS_PER_SQUAD, dtype=np.int32)
        self.fled_count = 0

    def squad_casualties_since_last_check(self):
        """
        Calculate casualties per squad since last morale update.
        Returns array of shape (NUM_SQUADS,) with casualty counts.
        """
        current_alive = np.zeros(NUM_SQUADS, dtype=np.int32)
        for squad_id in range(NUM_SQUADS):
            s = self.squad_slice(squad_id)
            current_alive[squad_id] = np.sum(self.alive[s])
        
        casualties = self.squad_alive_last - current_alive
        self.squad_alive_last = current_alive  # Update for next check
        return casualties

    # -----------------------------------------------------------------
    # Convenience helpers
    # -----------------------------------------------------------------

    def alive_count(self):
        return int(np.sum(self.alive))

    def alive_indices(self):
        return np.where(self.alive)[0]

    def squad_slice(self, squad_id):
        """Return the index slice for a given squad."""
        start = squad_id * UNITS_PER_SQUAD
        end = start + UNITS_PER_SQUAD
        return slice(start, min(end, self.count))

    def company_slice(self, company_id):
        size = UNITS_PER_SQUAD * SQUADS_PER_COMPANY
        start = company_id * size
        return slice(start, min(start + size, self.count))

    def division_slice(self, division_id):
        size = UNITS_PER_SQUAD * SQUADS_PER_COMPANY * COMPANIES_PER_DIVISION
        start = division_id * size
        return slice(start, min(start + size, self.count))

    # -----------------------------------------------------------------
    # Spawning
    # -----------------------------------------------------------------

    @staticmethod
    def _spawn(count, side, w, h):
        """Generate initial positions and class assignments."""
        rows = int(np.ceil(np.sqrt(count * (h / (w * 0.3)))))
        cols = int(np.ceil(count / rows))
        spacing_y = (h - 40) / max(rows, 1)

        if side == "left":
            x_start = MARGIN_X
            spacing_x = min(15, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))
        else:
            x_start = w - MARGIN_X
            spacing_x = -min(15, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))

        positions = np.empty((count, 2), dtype=np.float32)
        classes = np.empty(count, dtype=np.int8)

        # Weighted random classes: 50% Grunt, 25% Sniper, 25% Rusher
        rand_vals = np.random.random(count)
        classes[rand_vals < 0.5] = 0
        classes[(rand_vals >= 0.5) & (rand_vals < 0.75)] = 1
        classes[rand_vals >= 0.75] = 2

        for i in range(count):
            r = i // cols
            c = i % cols
            positions[i, 0] = x_start + c * spacing_x + np.random.uniform(-4, 4)
            positions[i, 1] = 20 + r * spacing_y + np.random.uniform(-4, 4)

        cooldowns = np.random.uniform(0, 1.0, size=count).astype(np.float32)
        anim_offsets = np.random.uniform(0, 100, size=count).astype(np.float32)

        return positions, cooldowns, anim_offsets, classes
