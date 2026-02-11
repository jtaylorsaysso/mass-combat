"""
COLLISION — Grid-based bullet/unit hit detection.
=================================================
"""

import numpy as np

from config import CELL_SIZE


def grid_collide(bullet_pool, target_pos, target_alive, hit_radius):
    """
    Test bullet_pool bullets against target units.
    Returns a boolean mask (len == len(target_pos)) of which targets were hit.
    Hit bullets are removed from the pool.
    """
    n_bullets = bullet_pool.count
    n_targets = len(target_pos)
    if n_bullets == 0 or n_targets == 0:
        return np.zeros(n_targets, dtype=bool)

    alive_indices = np.where(target_alive)[0]
    if len(alive_indices) == 0:
        return np.zeros(n_targets, dtype=bool)

    alive_pos = target_pos[alive_indices]
    r2 = hit_radius * hit_radius

    # Build spatial grid for alive targets
    grid = {}
    tcx = (alive_pos[:, 0] / CELL_SIZE).astype(np.int32)
    tcy = (alive_pos[:, 1] / CELL_SIZE).astype(np.int32)
    for i in range(len(alive_indices)):
        k = (int(tcx[i]), int(tcy[i]))
        if k not in grid:
            grid[k] = []
        grid[k].append(i)

    bpos = bullet_pool.pos[:n_bullets]
    bcx = (bpos[:, 0] / CELL_SIZE).astype(np.int32)
    bcy = (bpos[:, 1] / CELL_SIZE).astype(np.int32)
    bullet_hit = np.zeros(n_bullets, dtype=bool)
    target_hit_local = np.zeros(len(alive_indices), dtype=bool)

    for bi in range(n_bullets):
        if bullet_hit[bi]:
            continue
        cx, cy = int(bcx[bi]), int(bcy[bi])
        bx, by = float(bpos[bi, 0]), float(bpos[bi, 1])
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                cell = grid.get((cx + dx, cy + dy))
                if not cell:
                    continue
                for ti in cell:
                    if target_hit_local[ti]:
                        continue
                    tx, ty = float(alive_pos[ti, 0]), float(alive_pos[ti, 1])
                    if (bx - tx) ** 2 + (by - ty) ** 2 < r2:
                        bullet_hit[bi] = True
                        target_hit_local[ti] = True
                        break
                if bullet_hit[bi]:
                    break

    # Compact bullet pool — remove spent bullets
    kept = int(n_bullets - np.sum(bullet_hit))
    if kept < n_bullets:
        kmask = ~bullet_hit
        bullet_pool.pos[:kept] = bullet_pool.pos[:n_bullets][kmask]
        bullet_pool.vel[:kept] = bullet_pool.vel[:n_bullets][kmask]
        bullet_pool.dist[:kept] = bullet_pool.dist[:n_bullets][kmask]
        bullet_pool.max_dist[:kept] = bullet_pool.max_dist[:n_bullets][kmask]
        bullet_pool.count = kept

    hit_full = np.zeros(n_targets, dtype=bool)
    hit_full[alive_indices[target_hit_local]] = True
    return hit_full
