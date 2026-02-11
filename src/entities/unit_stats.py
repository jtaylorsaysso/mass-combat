"""
UNIT STATS & SPRITE GENERATION
===============================
Unit class definitions and stickman sprite factory.
Classes: 0=Grunt, 1=Sniper, 2=Rusher
"""

import numpy as np
import pygame

from config import SPRITE_W, SPRITE_H


# ---------------------------------------------------------------------------
# CLASS STATS  (ID: 0=Grunt, 1=Sniper, 2=Rusher)
# ---------------------------------------------------------------------------

class UnitStats:
    """Vectorized per-class stat arrays (indexed by class ID)."""

    def __init__(self):
        self.speed = np.array([35.0, 20.0, 70.0], dtype=np.float32)
        self.range = np.array([200.0, 550.0, 50.0], dtype=np.float32)
        self.fire_rate = np.array([1.0, 0.5, 2.0], dtype=np.float32)
        self.accuracy = np.array([0.04, 0.005, 0.15], dtype=np.float32)
        self.bullet_life = np.array([900.0, 1500.0, 400.0], dtype=np.float32)


STATS = UnitStats()


# ---------------------------------------------------------------------------
# SPRITE GENERATION
# ---------------------------------------------------------------------------

def create_stickman_sprites(base_color, class_id):
    """
    Generate a dict of pygame Surfaces keyed by animation state
    for a given team colour and class ID.
    """
    c = np.array(base_color, dtype=np.int16)

    if class_id == 1:       # Sniper — darker
        c = np.clip(c * 0.7, 0, 255).astype(np.uint8)
    elif class_id == 2:     # Rusher — brighter
        c = np.clip(c * 1.3, 0, 255).astype(np.uint8)
    else:
        c = c.astype(np.uint8)

    color_tup = tuple(c)
    head_color = (255, 255, 255) if sum(c) < 400 else (0, 0, 0)

    def make_surf(pixels):
        s = pygame.Surface((SPRITE_W, SPRITE_H), pygame.SRCALPHA)
        for y, row in enumerate(pixels):
            for x, char in enumerate(row):
                if char == '#':
                    s.set_at((x, y), color_tup)
                elif char == 'o':
                    s.set_at((x, y), head_color)
        return s

    idle = [
        " .###.", " .#o#.", " .###.", " ..#..", " .###.",
        " ..#..", " ..#..", " .#.#.", " .#.#."
    ]
    run1 = [
        " .###.", " .#o#.", " .###.", " ..#..", " #.#..",
        " ..#..", " ..#..", " ..#..", " #...#"
    ]
    run2 = [
        " .###.", " .#o#.", " .###.", " ..#..", " ..#.#",
        " ..#..", " ..#..", " ..#..", " #...#"
    ]
    shoot = [
        " .###.", " .#o#.", " .###.", " ..#..", " ...##",
        " ..#..", " ..#..", " .#.#.", " .#.#."
    ]

    return {
        'idle':  make_surf(idle),
        'run1':  make_surf(run1),
        'run2':  make_surf(run2),
        'shoot': make_surf(shoot),
    }
