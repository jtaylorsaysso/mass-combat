"""
UNIT AI — Per-unit movement and firing logic.
=============================================
Extracted from the main loop. Operates on Army objects.
"""

import numpy as np

from config import BULLET_SPEED
from src.entities.unit_stats import STATS


def update_army(attacker, defender, dt):
    """
    Run one tick of AI for *attacker* targeting *defender*.

    Handles:
      - Movement: advance toward enemy centre of mass until within class range
      - Firing:   shoot at random enemy when cooldown expires

    Updates attacker.pos, attacker.state, attacker.cooldowns, attacker.bullets.
    """
    a_idx = attacker.alive_indices()
    d_idx = defender.alive_indices()
    if len(a_idx) == 0:
        return

    from config import FLEEING, FLEE_SPEED_MULTIPLIER, WIDTH, HEIGHT

    # Reset states for living units (except fleeing)
    # We must ensure we don't overwrite the FLEEING state
    non_fleeing = attacker.state[a_idx] != FLEEING
    attacker.state[a_idx[non_fleeing]] = 0  # idle

    # --- FLEEING BEHAVIOR (Phase 2) ---
    fleeing_mask = attacker.state[a_idx] == FLEEING
    if np.any(fleeing_mask):
        fleeing_idx = a_idx[fleeing_mask]
        flee_pos = attacker.pos[fleeing_idx]
        
        # Calculate distance to all borders
        dist_left = flee_pos[:, 0]
        dist_right = WIDTH - flee_pos[:, 0]
        dist_top = flee_pos[:, 1]
        dist_bottom = HEIGHT - flee_pos[:, 1]
        
        # Penalize moving towards the enemy side
        # Left army (starts left) -> avoid Right border (index 1)
        # Right army (starts right) -> avoid Left border (index 0)
        if attacker.side == "left":
            dist_right[:] = 99999.0
        else:
            dist_left[:] = 99999.0

        # Find minimum distance
        min_dist = np.minimum(
            np.minimum(dist_left, dist_right),
            np.minimum(dist_top, dist_bottom)
        )

        # Determine direction
        flee_dir = np.zeros((len(fleeing_idx), 2), dtype=np.float32)
        flee_dir[min_dist == dist_left] = [-1, 0]
        flee_dir[min_dist == dist_right] = [1, 0]
        flee_dir[min_dist == dist_top] = [0, -1]
        flee_dir[min_dist == dist_bottom] = [0, 1]

        # Move
        flee_classes = attacker.classes[fleeing_idx]
        base_speed = STATS.speed[flee_classes]
        attacker.pos[fleeing_idx] += flee_dir * base_speed[:, None] * FLEE_SPEED_MULTIPLIER * dt

        # Prevent firing
        attacker.cooldowns[fleeing_idx] = 999.0

    # --- NORMAL AI ---
    if len(d_idx) == 0:
        return

    # Index for non-fleeing units only
    active_idx = a_idx[non_fleeing]
    if len(active_idx) == 0:
        return

    # Direction multiplier: left army shoots right (+1), right army shoots left (-1)
    direction = 1.0 if attacker.side == "left" else -1.0

    # Enemy centre of mass (x only)
    enemy_mean_x = np.mean(defender.pos[d_idx, 0])

    # --- Movement ---
    active_cls = attacker.classes[active_idx]
    rng = STATS.range[active_cls]

    # Distance to enemy centre (always positive regardless of side)
    dist_to_enemy = np.abs(enemy_mean_x - attacker.pos[active_idx, 0])
    move_mask = dist_to_enemy > rng

    movers = active_idx[move_mask]
    if len(movers) > 0:
        s = STATS.speed[attacker.classes[movers]]
        attacker.pos[movers, 0] += s * dt * direction
        attacker.state[movers] = 1  # run

    # --- Firing ---
    attacker.cooldowns[active_idx] -= dt
    # Check which active units can fire
    can_fire_sub = attacker.cooldowns[active_idx] <= 0
    can_fire = active_idx[can_fire_sub]

    if len(can_fire) == 0:
        return

    classes = attacker.classes[can_fire]
    rates = STATS.fire_rate[classes]
    accs = STATS.accuracy[classes]
    ranges = STATS.bullet_life[classes]

    attacker.state[can_fire] = 2  # shoot
    attacker.cooldowns[can_fire] = (
        (1.0 / rates) + np.random.uniform(-0.2, 0.2, size=len(can_fire))
    )

    # Pick random living enemy as target for each firer
    targets = defender.pos[np.random.choice(d_idx, size=len(can_fire))]
    origins = attacker.pos[can_fire].copy()
    origins[:, 1] -= 2  # barrel offset

    dirs = targets - origins
    d_len = np.maximum(np.sqrt(dirs[:, 0] ** 2 + dirs[:, 1] ** 2), 1e-6)
    dirs /= d_len[:, None]

    # Accuracy spread
    dirs[:, 0] += np.random.uniform(-1, 1, size=len(can_fire)) * accs
    dirs[:, 1] += np.random.uniform(-1, 1, size=len(can_fire)) * accs

    attacker.bullets.add(origins, dirs * BULLET_SPEED, ranges)
