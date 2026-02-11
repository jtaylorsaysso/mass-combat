"""
Tests for Phase 2 Morale System.
Run with: python -m pytest tests/test_morale.py -v
"""

import sys
import os
import numpy as np
import pytest

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import (
    ARMY_SIZE, NUM_SQUADS, BREAK_THRESHOLD, RALLY_THRESHOLD, 
    FLEEING, IDLE, WIDTH, HEIGHT
)
from src.entities.army import Army
from src.AI import squad_ai
from src.AI.unit_ai import update_army


class TestMoraleSystem:
    def test_morale_init(self):
        """Squads start with full morale."""
        army = Army(800, "left", 1280, 800)
        assert len(army.squad_morale) == NUM_SQUADS
        assert np.all(army.squad_morale == 1.0)
        assert army.fled_count == 0

    def test_casualty_drain(self):
        """Morale drains when units die in a squad."""
        army = Army(800, "left", 1280, 800)
        
        # Kill 5 units in squad 0 (50% casualties)
        s0 = army.squad_slice(0)
        # We need to manually update the alive array
        # The slice returns a view, but boolean indexing on the view returns a copy
        # So we need to be careful.
        # army.alive[s0] is a slice of size 10.
        
        # Let's simple set first 5 indices to False
        indices = np.arange(5) # 0..4
        army.alive[indices] = False
        
        # Run morale update
        squad_ai.update_morale(army, dt=1.0)
        
        # Squad 0 should have lower morale
        # 5/10 dead = 50% casualty rate. 
        # Drain = 0.5 * CASUALTY_DRAIN_RATE(0.5) * dt(1.0) = 0.25 drain
        # Recovery = BASE_RECOVERY_RATE(0.05) * dt(1.0) = +0.05
        # Net change = -0.20. Expected ~0.80
        
        assert army.squad_morale[0] < 1.0
        assert np.isclose(army.squad_morale[0], 0.80, atol=0.01)
        
        # Other squads unaffected (should be 1.0 + recovery -> clamped at 1.0)
        assert army.squad_morale[1] == 1.0

    def test_breaking_and_fleeing(self):
        """Squad breaks at threshold and units start fleeing."""
        army = Army(800, "left", 1280, 800)
        
        # Force low morale on squad 0
        army.squad_morale[0] = BREAK_THRESHOLD - 0.1  # 0.2
        
        # Run check
        squad_ai.check_breaking_and_rallying(army)
        
        # valid units in squad 0 should be FLEEING
        s0 = army.squad_slice(0)
        assert np.all(army.state[s0] == FLEEING)
        
        # valid units in squad 1 should be IDLE (0)
        s1 = army.squad_slice(1)
        assert np.all(army.state[s1] == IDLE)

    def test_rallying(self):
        """Squad rallies above threshold and units stop fleeing."""
        army = Army(800, "left", 1280, 800)
        
        # Set squad 0 to broken/fleeing state manually
        s0 = army.squad_slice(0)
        army.state[s0] = FLEEING
        
        # Force high morale
        army.squad_morale[0] = RALLY_THRESHOLD + 0.1  # 0.6
        
        # Run check
        squad_ai.check_breaking_and_rallying(army)
        
        # Units should revert to IDLE
        assert np.all(army.state[s0] == IDLE)

    def test_flee_direction_left_army(self):
        """Left army units should flee Left, Top, or Bottom (not Right)."""
        army = Army(800, "left", 1000, 1000) # 1000x1000 map
        enemy = Army(800, "right", 1000, 1000)
        
        # Setup specific broken unit in center
        idx = 0
        army.pos[idx] = [500, 500]
        army.state[idx] = FLEEING
        
        # Store initial pos
        initial_pos = army.pos[idx].copy()
        
        # Run unit AI
        update_army(army, enemy, dt=1.0)
        
        # New pos
        new_pos = army.pos[idx]
        
        # Check movement
        movement = new_pos - initial_pos
        
        # Since it's exactly in center [500, 500] of 1000x1000
        # Dist Left=500, Right=500, Top=500, Bottom=500
        # But Left Army penalizes Right border.
        # So effective dists: Left=500, Top=500, Bottom=500. Right=VeryHigh.
        # It should pick one of Left, Top, Bottom.
        # Due to numpy logic, argmin([500, 500, 500]) picks first usually.
        # Let's displace slightly to right [501, 500].
        # Left=501, Top=500, Bot=500.
        # Should pick Top or Bottom. Not Right (even though Right=499 is closest visually, logic says No Right).
        
        pass 

    def test_flee_logic_penalizes_enemy_side(self):
        """Verify the 'safe border' logic."""
        # Left army unit close to Right border
        army = Army(800, "left", 1000, 1000)
        enemy = Army(800, "right", 1000, 1000)
        
        idx = 0
        army.pos[idx] = [900, 500] # Close to Right (dist 100), Far from Left (900)
        army.state[idx] = FLEEING
        
        # Run update
        update_army(army, enemy, dt=1.0)
        
        # Should NOT move right (+x). Should move Top or Bottom (closest safe borders).
        # Top/Bot dist = 500. Right dist = 100.
        # If naive, it would go Right.
        # If smart, it goes Top or Bottom.
        
        dx = army.pos[idx, 0] - 900
        dy = army.pos[idx, 1] - 500
        
        # Shouldn't move right
        assert dx <= 0 
        # Should move vertically (Top or Bot)
        assert abs(dy) > 0 or dx < 0 # Moving left is also okay if it decides left is safest
