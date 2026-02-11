"""
RENDERING — Unit and bullet drawing.
====================================
"""

import numpy as np
import pygame

from config import (
    SPRITE_W, SPRITE_H,
    GREEN_BULLET, RED_BULLET,
)


def render_bullets(screen, bullet_pool, color):
    """Draw all live bullets as single pixels."""
    if bullet_pool.count == 0:
        return
    bp = bullet_pool.pos[:bullet_pool.count].astype(int)
    for i in range(bullet_pool.count):
        screen.set_at((int(bp[i, 0]), int(bp[i, 1])), color)


def render_team(screen, army, sprite_set, run_timer):
    """
    Draw all alive units for one army.
    Batches by class × animation state for efficient blitting.
    """
    alive_idx = army.alive_indices()
    if len(alive_idx) == 0:
        return

    p = army.pos[alive_idx]
    s = army.state[alive_idx]
    c = army.classes[alive_idx]
    a = army.anim_offsets[alive_idx]

    def blit_batch(mask, sprite_key, cls_id):
        if not np.any(mask):
            return
        subset_p = p[mask]
        spr = sprite_set[cls_id][sprite_key]
        ix = (subset_p[:, 0] - SPRITE_W // 2).astype(int)
        iy = (subset_p[:, 1] - SPRITE_H // 2).astype(int)
        screen.blits([(spr, (x, y)) for x, y in zip(ix, iy)])

    for cid in (0, 1, 2):
        cls_mask = (c == cid)

        # Idle
        blit_batch(cls_mask & (s == 0), 'idle', cid)

        # Shoot
        blit_batch(cls_mask & (s == 2), 'shoot', cid)

        # Run (animated two-frame)
        run_mask = cls_mask & (s == 1)
        if np.any(run_mask):
            frame_select = ((run_timer + a) % 2).astype(int)
            blit_batch(run_mask & (frame_select == 0), 'run1', cid)
            blit_batch(run_mask & (frame_select == 1), 'run2', cid)
