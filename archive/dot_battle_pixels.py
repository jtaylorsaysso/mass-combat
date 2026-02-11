#!/usr/bin/env python3
"""
DOT ARMY BATTLE - PIXEL BUFFER EDITION
======================================
Same logic as dot_battle.py, but uses direct pixel array manipulation
instead of draw calls. This allows MASSIVE army counts (10k+).

Key difference: rendering is now a single blit of a numpy array.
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
MARGIN_X = 80
ARMY_GAP = 200

# Dot settings
DOT_RADIUS = 1  # 1px dots for maximum density
DOT_HP = 1

# Bullet settings
BULLET_SPEED = 400.0
BULLET_RADIUS = 1
FIRE_RATE = 1.0     
FIRE_JITTER = 0.6
BULLET_RANGE = 900.0

# Movement
DOT_SPEED = 30.0
ADVANCE_UNTIL = 200

# Collision grid (still vital for physics performance)
CELL_SIZE = 20

# Starting army size - MUCH HIGHER DEFAULT
INITIAL_ARMY_SIZE = 5000
MIN_ARMY = 1000
MAX_ARMY = 50000
ARMY_STEP = 1000

# Colors (as numpy arrays for direct assignment)
# Note: surfarray uses (width, height, 3) layout
BG_COLOR_ARR = np.array(BG_COLOR, dtype=np.uint8)
GREEN_TEAM = np.array([0, 255, 60], dtype=np.uint8)
RED_TEAM = np.array([255, 40, 30], dtype=np.uint8)
GREEN_BULLET = np.array([150, 255, 150], dtype=np.uint8)
RED_BULLET = np.array([255, 150, 130], dtype=np.uint8)
HUD_COLOR = (200, 200, 200)
HUD_SHADOW = (0, 0, 0)


# ---------------------------------------------------------------------------
# HELPERS (Identical logic, just higher defaults)
# ---------------------------------------------------------------------------

def spawn_army(count, side, w, h):
    rows = int(np.ceil(np.sqrt(count * (h / (w * 0.3)))))
    cols = int(np.ceil(count / rows))
    spacing_y = (h - 40) / max(rows, 1)
    if side == "left":
        x_start = MARGIN_X
        # Denser packing
        spacing_x = min(10, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))
    else:
        x_start = w - MARGIN_X
        spacing_x = -min(10, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))

    positions = np.empty((count, 2), dtype=np.float32)
    for i in range(count):
        r = i // cols
        c = i % cols
        positions[i, 0] = x_start + c * spacing_x + np.random.uniform(-1, 1)
        positions[i, 1] = 20 + r * spacing_y + np.random.uniform(-1, 1)

    cooldowns = np.random.uniform(0, 1.0 / FIRE_RATE, size=count).astype(np.float32)
    return positions, cooldowns


class BulletPool:
    CHUNK = 10000  # Bigger chunks for bigger battles

    def __init__(self):
        self.cap = self.CHUNK
        self.count = 0
        self.pos = np.empty((self.cap, 2), dtype=np.float32)
        self.vel = np.empty((self.cap, 2), dtype=np.float32)
        self.dist = np.empty(self.cap, dtype=np.float32)

    def _grow(self):
        self.cap += self.CHUNK
        self.pos = np.resize(self.pos, (self.cap, 2))
        self.vel = np.resize(self.vel, (self.cap, 2))
        self.dist = np.resize(self.dist, self.cap)

    def add(self, origins, velocities):
        n = len(origins)
        if n == 0: return
        while self.count + n > self.cap:
            self._grow()
        s = self.count
        self.pos[s:s+n] = origins
        self.vel[s:s+n] = velocities
        # Reset distance
        self.dist[s:s+n] = 0.0
        self.count += n

    def update(self, dt):
        if self.count == 0: return
        n = self.count
        # Vectorized update
        displacement = self.vel[:n] * dt
        self.pos[:n] += displacement
        self.dist[:n] += np.sqrt(displacement[:, 0]**2 + displacement[:, 1]**2)

        # Bounds check + range check
        # We can be slightly looser here since rendering handles OOB gracefully
        keep = (
            (self.dist[:n] < BULLET_RANGE) &
            (self.pos[:n, 0] > -50) & (self.pos[:n, 0] < WIDTH + 50) &
            (self.pos[:n, 1] > -50) & (self.pos[:n, 1] < HEIGHT + 50)
        )
        kept = int(np.sum(keep))
        if kept < n:
            self.pos[:kept] = self.pos[:n][keep]
            self.vel[:kept] = self.vel[:n][keep]
            self.dist[:kept] = self.dist[:n][keep]
            self.count = kept


def grid_collide(bullet_pool, target_pos, target_alive, hit_radius):
    # Same spatial hash logic
    n_bullets = bullet_pool.count
    n_targets = len(target_pos)
    if n_bullets == 0 or n_targets == 0:
        return np.zeros(n_targets, dtype=bool)

    alive_indices = np.where(target_alive)[0]
    if len(alive_indices) == 0:
        return np.zeros(n_targets, dtype=bool)

    alive_pos = target_pos[alive_indices]
    r2 = hit_radius * hit_radius

    grid = {}
    tcx = (alive_pos[:, 0] / CELL_SIZE).astype(np.int32)
    tcy = (alive_pos[:, 1] / CELL_SIZE).astype(np.int32)
    for i in range(len(alive_indices)):
        key = (int(tcx[i]), int(tcy[i]))
        if key not in grid:
            grid[key] = []
        grid[key].append(i)

    bpos = bullet_pool.pos[:n_bullets]
    bcx = (bpos[:, 0] / CELL_SIZE).astype(np.int32)
    bcy = (bpos[:, 1] / CELL_SIZE).astype(np.int32)

    bullet_hit = np.zeros(n_bullets, dtype=bool)
    target_hit_local = np.zeros(len(alive_indices), dtype=bool)

    # We iterate bullets because usually N_bullets < N_targets (or comparable)
    # and spatial lookup is fast.
    for bi in range(n_bullets):
        if bullet_hit[bi]: continue
        cx, cy = int(bcx[bi]), int(bcy[bi])
        bx, by = float(bpos[bi, 0]), float(bpos[bi, 1])
        
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                cell = grid.get((cx + dx, cy + dy))
                if not cell: continue
                for ti in cell:
                    if target_hit_local[ti]: continue
                    tx, ty = float(alive_pos[ti, 0]), float(alive_pos[ti, 1])
                    if (bx - tx)**2 + (by - ty)**2 < r2:
                        bullet_hit[bi] = True
                        target_hit_local[ti] = True
                        break
                if bullet_hit[bi]: break

    kept = int(n_bullets - np.sum(bullet_hit))
    if kept < n_bullets:
        keep_mask = ~bullet_hit
        bullet_pool.pos[:kept] = bullet_pool.pos[:n_bullets][keep_mask]
        bullet_pool.vel[:kept] = bullet_pool.vel[:n_bullets][keep_mask]
        bullet_pool.dist[:kept] = bullet_pool.dist[:n_bullets][keep_mask]
        bullet_pool.count = kept

    hit_full = np.zeros(n_targets, dtype=bool)
    hit_full[alive_indices[target_hit_local]] = True
    return hit_full


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("DOT ARMY BATTLE (PIXEL BUFFER EDITION)  —  ↑/↓ massive army size")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("monospace", 18, bold=True)
    big_font = pygame.font.SysFont("monospace", 48, bold=True)

    army_size = INITIAL_ARMY_SIZE
    paused = False
    battle_over = False
    winner = ""

    # Pre-allocate background buffer
    # Array shape: (width, height, 3)
    base_buffer = np.zeros((WIDTH, HEIGHT, 3), dtype=np.uint8)
    base_buffer[:, :] = BG_COLOR_ARR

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
        dt = min(dt, 0.05)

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

        if not paused and not battle_over:
            g_alive_count = int(np.sum(g_alive))
            r_alive_count = int(np.sum(r_alive))

            if g_alive_count == 0 or r_alive_count == 0:
                battle_over = True
                winner = "GREEN" if g_alive_count > 0 else "RED" if r_alive_count > 0 else "DRAW"
            else:
                # -- Logic (identical to previous script) --
                g_alive_idx = np.where(g_alive)[0]
                r_alive_idx = np.where(r_alive)[0]

                g_mean_x = np.mean(g_pos[g_alive_idx, 0])
                r_mean_x = np.mean(r_pos[r_alive_idx, 0])
                
                # Advance
                if r_mean_x - g_mean_x > ADVANCE_UNTIL:
                    g_pos[g_alive_idx, 0] += DOT_SPEED * dt
                    r_pos[r_alive_idx, 0] -= DOT_SPEED * dt

                # Fire Green
                g_cd[g_alive_idx] -= dt
                fire_mask = g_alive_idx[g_cd[g_alive_idx] <= 0]
                if len(fire_mask) > 0:
                    g_cd[fire_mask] = (1.0 / FIRE_RATE) + np.random.uniform(-0.5, 0.5, size=len(fire_mask))
                    targets = r_pos[np.random.choice(r_alive_idx, size=len(fire_mask))]
                    origins = g_pos[fire_mask].copy()
                    dirs = targets - origins
                    lengths = np.maximum(np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2), 1e-6)
                    dirs /= lengths[:, None]
                    dirs += np.random.uniform(-0.05, 0.05, size=dirs.shape)
                    g_bullets.add(origins, dirs * BULLET_SPEED)

                # Fire Red
                r_cd[r_alive_idx] -= dt
                fire_mask = r_alive_idx[r_cd[r_alive_idx] <= 0]
                if len(fire_mask) > 0:
                    r_cd[fire_mask] = (1.0 / FIRE_RATE) + np.random.uniform(-0.5, 0.5, size=len(fire_mask))
                    targets = g_pos[np.random.choice(g_alive_idx, size=len(fire_mask))]
                    origins = r_pos[fire_mask].copy()
                    dirs = targets - origins
                    lengths = np.maximum(np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2), 1e-6)
                    dirs /= lengths[:, None]
                    dirs += np.random.uniform(-0.05, 0.05, size=dirs.shape)
                    r_bullets.add(origins, dirs * BULLET_SPEED)

                g_bullets.update(dt)
                r_bullets.update(dt)

                # Collision
                # Use slightly larger hit radius than 1px to make hits actually register visually well
                hit_r = grid_collide(g_bullets, r_pos, r_alive, 3.0)
                r_alive[hit_r] = False
                hit_g = grid_collide(r_bullets, g_pos, g_alive, 3.0)
                g_alive[hit_g] = False

        # --- PIXEL BUFFER RENDERING ---
        
        # 1. Start with fresh background
        # copying is faster than fill usually for numpy arrays if contiguous
        frame_buffer = base_buffer.copy()

        # Helper to draw points
        def draw_points(positions, color_arr):
            if len(positions) == 0: return
            # Cast to int
            px = positions[:, 0].astype(int)
            py = positions[:, 1].astype(int)
            
            # Filter valid (bounds check)
            mask = (px >= 0) & (px < WIDTH) & (py >= 0) & (py < HEIGHT)
            px = px[mask]
            py = py[mask]
            
            # Set pixels
            frame_buffer[px, py] = color_arr

        # Draw living dots
        if np.any(g_alive):
            draw_points(g_pos[g_alive], GREEN_TEAM)
        if np.any(r_alive):
            draw_points(r_pos[r_alive], RED_TEAM)

        # Draw bullets (also 1px)
        if g_bullets.count > 0:
            draw_points(g_bullets.pos[:g_bullets.count], GREEN_BULLET)
        if r_bullets.count > 0:
            draw_points(r_bullets.pos[:r_bullets.count], RED_BULLET)

        # 2. Blit the array to screen
        pygame.surfarray.blit_array(screen, frame_buffer)

        # --- HUD (drawn on top of the pixel buffer) ---
        g_count = int(np.sum(g_alive))
        r_count = int(np.sum(r_alive))
        fps = clock.get_fps()

        # Simple HUD
        hud_lines = [
            f"FPS: {fps:5.1f} (Pixel Mode)",
            f"Army: {army_size}/side ({army_size*2} total)", 
            f"Green: {g_count} | Red: {r_count}"
        ]
        
        for i, line in enumerate(hud_lines):
            text = font.render(line, True, HUD_COLOR)
            screen.blit(text, (10, 8 + i * 22))

        if battle_over:
            msg = f"{winner} WINS!"
            text = big_font.render(msg, True, (255, 255, 255))
            screen.blit(text, (WIDTH//2 - text.get_width()//2, HEIGHT//2))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
