#!/usr/bin/env python3
"""
DOT ARMY BATTLE
===============
Green army vs Red army - thousands of dots shooting until one side falls.
Press UP/DOWN to change army size and restart. Press R to restart.
Press SPACE to pause/unpause.

Optimized with numpy vectorized operations and spatial-grid collision detection.
"""

import sys
import time
import numpy as np
import pygame

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1280, 800
BG_COLOR = (10, 10, 18)
FPS_CAP = 60

# Army layout
MARGIN_X = 80          # how far from the edge armies spawn
ARMY_GAP = 200         # minimum gap between the two armies

# Dot settings
DOT_RADIUS = 3
DOT_HP = 1

# Bullet settings
BULLET_SPEED = 400.0   # px/s
BULLET_RADIUS = 2
FIRE_RATE = 1.2        # shots per second per dot (avg)
FIRE_JITTER = 0.6      # random spread so they don't all fire at once
BULLET_RANGE = 900.0   # max travel distance before despawn

# Movement
DOT_SPEED = 30.0       # px/s - slow advance
ADVANCE_UNTIL = 200    # stop advancing when this close to nearest enemy

# Collision grid cell size (bigger = fewer cells but more checks per cell)
CELL_SIZE = 20

# Starting army size (per side)
INITIAL_ARMY_SIZE = 500
MIN_ARMY = 100
MAX_ARMY = 10000
ARMY_STEP = 100

# Colors
GREEN_TEAM = np.array([0, 220, 60], dtype=np.uint8)
RED_TEAM = np.array([220, 40, 30], dtype=np.uint8)
GREEN_BULLET = (120, 255, 120)
RED_BULLET = (255, 120, 100)
HUD_COLOR = (200, 200, 200)
HUD_SHADOW = (0, 0, 0)


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def spawn_army(count, side, w, h):
    """Return (positions, cooldowns) for an army on the given side."""
    rows = int(np.ceil(np.sqrt(count * (h / (w * 0.3)))))
    cols = int(np.ceil(count / rows))
    spacing_y = (h - 40) / max(rows, 1)
    if side == "left":
        x_start = MARGIN_X
        spacing_x = min(20, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))
    else:
        x_start = w - MARGIN_X
        spacing_x = -min(20, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))

    positions = np.empty((count, 2), dtype=np.float32)
    for i in range(count):
        r = i // cols
        c = i % cols
        positions[i, 0] = x_start + c * spacing_x + np.random.uniform(-3, 3)
        positions[i, 1] = 20 + r * spacing_y + np.random.uniform(-3, 3)

    # Stagger initial cooldowns so they don't all fire frame 1
    cooldowns = np.random.uniform(0, 1.0 / FIRE_RATE, size=count).astype(np.float32)
    return positions, cooldowns


class BulletPool:
    """Contiguous numpy arrays for all bullets of one team."""
    CHUNK = 4096

    def __init__(self):
        self.cap = self.CHUNK
        self.count = 0
        self.pos = np.empty((self.cap, 2), dtype=np.float32)
        self.vel = np.empty((self.cap, 2), dtype=np.float32)
        self.dist = np.empty(self.cap, dtype=np.float32)  # distance traveled

    def _grow(self):
        self.cap += self.CHUNK
        self.pos = np.resize(self.pos, (self.cap, 2))
        self.vel = np.resize(self.vel, (self.cap, 2))
        self.dist = np.resize(self.dist, self.cap)

    def add(self, origins, velocities):
        """Add a batch of bullets."""
        n = len(origins)
        if n == 0:
            return
        while self.count + n > self.cap:
            self._grow()
        s = self.count
        self.pos[s:s+n] = origins
        self.vel[s:s+n] = velocities
        self.dist[s:s+n] = 0.0
        self.count += n

    def update(self, dt):
        """Move bullets and remove ones that exceeded range."""
        if self.count == 0:
            return
        n = self.count
        displacement = self.vel[:n] * dt
        self.pos[:n] += displacement
        self.dist[:n] += np.sqrt(displacement[:, 0]**2 + displacement[:, 1]**2)

        # Remove out-of-range or offscreen
        keep = (
            (self.dist[:n] < BULLET_RANGE) &
            (self.pos[:n, 0] > -10) & (self.pos[:n, 0] < WIDTH + 10) &
            (self.pos[:n, 1] > -10) & (self.pos[:n, 1] < HEIGHT + 10)
        )
        kept = int(np.sum(keep))
        if kept < n:
            self.pos[:kept] = self.pos[:n][keep]
            self.vel[:kept] = self.vel[:n][keep]
            self.dist[:kept] = self.dist[:n][keep]
            self.count = kept


def grid_collide(bullet_pool, target_pos, target_alive, hit_radius):
    """
    Check bullets against alive targets using a spatial hash grid.
    Returns mask of targets that got hit, and removes collided bullets.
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

    # Build grid for alive targets
    grid = {}
    tcx = (alive_pos[:, 0] / CELL_SIZE).astype(np.int32)
    tcy = (alive_pos[:, 1] / CELL_SIZE).astype(np.int32)
    for i in range(len(alive_indices)):
        key = (int(tcx[i]), int(tcy[i]))
        if key not in grid:
            grid[key] = []
        grid[key].append(i)

    # Check each bullet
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
        # Check 3x3 neighborhood
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                cell = grid.get((cx + dx, cy + dy))
                if cell is None:
                    continue
                for ti in cell:
                    if target_hit_local[ti]:
                        continue
                    tx, ty = float(alive_pos[ti, 0]), float(alive_pos[ti, 1])
                    if (bx - tx)**2 + (by - ty)**2 < r2:
                        bullet_hit[bi] = True
                        target_hit_local[ti] = True
                        break
                if bullet_hit[bi]:
                    break

    # Remove hit bullets
    kept = int(n_bullets - np.sum(bullet_hit))
    if kept < n_bullets:
        keep_mask = ~bullet_hit
        bullet_pool.pos[:kept] = bullet_pool.pos[:n_bullets][keep_mask]
        bullet_pool.vel[:kept] = bullet_pool.vel[:n_bullets][keep_mask]
        bullet_pool.dist[:kept] = bullet_pool.dist[:n_bullets][keep_mask]
        bullet_pool.count = kept

    # Map local hits back to full target array
    hit_full = np.zeros(n_targets, dtype=bool)
    hit_full[alive_indices[target_hit_local]] = True
    return hit_full


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("DOT ARMY BATTLE  —  ↑/↓ army size  |  R restart  |  SPACE pause")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("monospace", 18, bold=True)
    big_font = pygame.font.SysFont("monospace", 48, bold=True)

    army_size = INITIAL_ARMY_SIZE
    paused = False
    battle_over = False
    winner = ""

    def reset():
        nonlocal battle_over, winner
        battle_over = False
        winner = ""
        g_pos, g_cd = spawn_army(army_size, "left", WIDTH, HEIGHT)
        r_pos, r_cd = spawn_army(army_size, "right", WIDTH, HEIGHT)
        g_alive = np.ones(army_size, dtype=bool)
        r_alive = np.ones(army_size, dtype=bool)
        g_bullets = BulletPool()
        r_bullets = BulletPool()
        return g_pos, g_cd, g_alive, r_pos, r_cd, r_alive, g_bullets, r_bullets

    g_pos, g_cd, g_alive, r_pos, r_cd, r_alive, g_bullets, r_bullets = reset()

    running = True
    while running:
        dt = clock.tick(FPS_CAP) / 1000.0
        dt = min(dt, 0.05)  # clamp large spikes

        # --- Events ---
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_SPACE:
                    paused = not paused
                elif ev.key == pygame.K_r:
                    g_pos, g_cd, g_alive, r_pos, r_cd, r_alive, g_bullets, r_bullets = reset()
                elif ev.key == pygame.K_UP:
                    army_size = min(army_size + ARMY_STEP, MAX_ARMY)
                    g_pos, g_cd, g_alive, r_pos, r_cd, r_alive, g_bullets, r_bullets = reset()
                elif ev.key == pygame.K_DOWN:
                    army_size = max(army_size - ARMY_STEP, MIN_ARMY)
                    g_pos, g_cd, g_alive, r_pos, r_cd, r_alive, g_bullets, r_bullets = reset()

        if paused or battle_over:
            # Still draw
            pass
        else:
            # --- Update ---
            g_alive_count = int(np.sum(g_alive))
            r_alive_count = int(np.sum(r_alive))

            if g_alive_count == 0 or r_alive_count == 0:
                battle_over = True
                winner = "GREEN" if g_alive_count > 0 else "RED" if r_alive_count > 0 else "DRAW"
            else:
                # -- Movement: slow advance toward each other --
                g_alive_idx = np.where(g_alive)[0]
                r_alive_idx = np.where(r_alive)[0]

                # Green advance right
                g_mean_x = np.mean(g_pos[g_alive_idx, 0])
                r_mean_x = np.mean(r_pos[r_alive_idx, 0])
                if r_mean_x - g_mean_x > ADVANCE_UNTIL:
                    g_pos[g_alive_idx, 0] += DOT_SPEED * dt

                # Red advance left
                if r_mean_x - g_mean_x > ADVANCE_UNTIL:
                    r_pos[r_alive_idx, 0] -= DOT_SPEED * dt

                # -- Firing --
                g_cd[g_alive_idx] -= dt
                fire_mask_g = g_alive_idx[g_cd[g_alive_idx] <= 0]
                if len(fire_mask_g) > 0:
                    # Reset cooldown with jitter
                    g_cd[fire_mask_g] = (1.0 / FIRE_RATE) + np.random.uniform(
                        -FIRE_JITTER / FIRE_RATE, FIRE_JITTER / FIRE_RATE, size=len(fire_mask_g)
                    ).astype(np.float32)
                    # Pick random alive enemy target for each shooter
                    targets = r_pos[np.random.choice(r_alive_idx, size=len(fire_mask_g))]
                    origins = g_pos[fire_mask_g].copy()
                    dirs = targets - origins
                    lengths = np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2)
                    lengths = np.maximum(lengths, 1e-6)
                    dirs[:, 0] /= lengths
                    dirs[:, 1] /= lengths
                    # Add slight spread
                    spread = np.random.uniform(-0.05, 0.05, size=(len(fire_mask_g), 2)).astype(np.float32)
                    dirs += spread
                    vels = dirs * BULLET_SPEED
                    g_bullets.add(origins, vels)

                r_cd[r_alive_idx] -= dt
                fire_mask_r = r_alive_idx[r_cd[r_alive_idx] <= 0]
                if len(fire_mask_r) > 0:
                    r_cd[fire_mask_r] = (1.0 / FIRE_RATE) + np.random.uniform(
                        -FIRE_JITTER / FIRE_RATE, FIRE_JITTER / FIRE_RATE, size=len(fire_mask_r)
                    ).astype(np.float32)
                    targets = g_pos[np.random.choice(g_alive_idx, size=len(fire_mask_r))]
                    origins = r_pos[fire_mask_r].copy()
                    dirs = targets - origins
                    lengths = np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2)
                    lengths = np.maximum(lengths, 1e-6)
                    dirs[:, 0] /= lengths
                    dirs[:, 1] /= lengths
                    spread = np.random.uniform(-0.05, 0.05, size=(len(fire_mask_r), 2)).astype(np.float32)
                    dirs += spread
                    vels = dirs * BULLET_SPEED
                    r_bullets.add(origins, vels)

                # -- Move bullets --
                g_bullets.update(dt)
                r_bullets.update(dt)

                # -- Collision: green bullets hit red dots --
                hit_r = grid_collide(g_bullets, r_pos, r_alive, (DOT_RADIUS + BULLET_RADIUS) * 1.5)
                r_alive[hit_r] = False

                # -- Collision: red bullets hit green dots --
                hit_g = grid_collide(r_bullets, g_pos, g_alive, (DOT_RADIUS + BULLET_RADIUS) * 1.5)
                g_alive[hit_g] = False

        # --- Draw ---
        screen.fill(BG_COLOR)

        # Draw bullets as small rects for speed
        if g_bullets.count > 0:
            bp = g_bullets.pos[:g_bullets.count].astype(int)
            for i in range(g_bullets.count):
                screen.set_at((int(bp[i, 0]), int(bp[i, 1])), GREEN_BULLET)

        if r_bullets.count > 0:
            bp = r_bullets.pos[:r_bullets.count].astype(int)
            for i in range(r_bullets.count):
                screen.set_at((int(bp[i, 0]), int(bp[i, 1])), RED_BULLET)

        # Draw dots - use pygame.draw.circle for each alive dot
        g_alive_idx = np.where(g_alive)[0]
        r_alive_idx = np.where(r_alive)[0]

        # Batch draw using surfarray for dots to avoid per-dot python calls
        # Actually for clarity and small radius, circle is fine up to a few thousand
        for i in g_alive_idx:
            pygame.draw.circle(screen, GREEN_TEAM, (int(g_pos[i, 0]), int(g_pos[i, 1])), DOT_RADIUS)
        for i in r_alive_idx:
            pygame.draw.circle(screen, RED_TEAM, (int(r_pos[i, 0]), int(r_pos[i, 1])), DOT_RADIUS)

        # --- HUD ---
        g_count = int(np.sum(g_alive))
        r_count = int(np.sum(r_alive))
        fps = clock.get_fps()

        hud_lines = [
            f"FPS: {fps:5.1f}  |  Army: {army_size}/side  |  Bullets: {g_bullets.count + r_bullets.count}",
            f"GREEN: {g_count:5d}  vs  RED: {r_count:5d}",
            "↑/↓ size | R restart | SPACE pause"
        ]
        for i, line in enumerate(hud_lines):
            shadow = font.render(line, True, HUD_SHADOW)
            text = font.render(line, True, HUD_COLOR)
            screen.blit(shadow, (12, 10 + i * 22))
            screen.blit(text, (10, 8 + i * 22))

        # Health bars
        bar_w = 200
        bar_h = 12
        bar_y = HEIGHT - 30
        # Green bar
        g_ratio = g_count / max(army_size, 1)
        pygame.draw.rect(screen, (40, 40, 40), (20, bar_y, bar_w, bar_h))
        pygame.draw.rect(screen, (0, 200, 50), (20, bar_y, int(bar_w * g_ratio), bar_h))
        pygame.draw.rect(screen, (100, 100, 100), (20, bar_y, bar_w, bar_h), 1)

        # Red bar
        r_ratio = r_count / max(army_size, 1)
        pygame.draw.rect(screen, (40, 40, 40), (WIDTH - 20 - bar_w, bar_y, bar_w, bar_h))
        pygame.draw.rect(screen, (200, 40, 30), (WIDTH - 20 - bar_w, bar_y, int(bar_w * r_ratio), bar_h))
        pygame.draw.rect(screen, (100, 100, 100), (WIDTH - 20 - bar_w, bar_y, bar_w, bar_h), 1)

        if battle_over:
            if winner == "GREEN":
                color = (0, 255, 80)
            elif winner == "RED":
                color = (255, 60, 40)
            else:
                color = (200, 200, 200)
            msg = f"{winner} WINS!" if winner != "DRAW" else "DRAW!"
            shadow = big_font.render(msg, True, (0, 0, 0))
            text = big_font.render(msg, True, color)
            tw = text.get_width()
            screen.blit(shadow, (WIDTH // 2 - tw // 2 + 3, HEIGHT // 2 - 20 + 3))
            screen.blit(text, (WIDTH // 2 - tw // 2, HEIGHT // 2 - 20))
            sub = font.render("Press R to restart", True, HUD_COLOR)
            screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, HEIGHT // 2 + 40))

        if paused and not battle_over:
            text = big_font.render("PAUSED", True, (255, 255, 100))
            screen.blit(text, (WIDTH // 2 - text.get_width() // 2, HEIGHT // 2 - 20))

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
