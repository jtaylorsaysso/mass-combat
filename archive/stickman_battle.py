#!/usr/bin/env python3
"""
STICKMAN ARMY BATTLE
====================
Green vs Red army - now with tiny animated pixel stickmen!
Using pygame.Surface.blits() for optimized batch rendering of sprites.

Press UP/DOWN to change army size. Press R to restart. SPACE to pause.
"""

import sys
import time
import numpy as np
import pygame

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1280, 800
BG_COLOR = (20, 20, 30)  # Slightly brighter BG for sprites
FPS_CAP = 60

# Army layout
MARGIN_X = 80
ARMY_GAP = 200

# Stickman settings
# Sprite size: 5x9 pixels (tiny but visible)
SPRITE_W, SPRITE_H = 5, 9
HIT_RADIUS = 4
HP = 1

# Bullet settings
BULLET_SPEED = 400.0
BULLET_RADIUS = 2
FIRE_RATE = 1.0     
FIRE_JITTER = 0.5
BULLET_RANGE = 900.0

# Movement
DOT_SPEED = 35.0
ADVANCE_UNTIL = 180

# Collision grid
CELL_SIZE = 20

# Starting army size
INITIAL_ARMY_SIZE = 1500  # Conservative start for sprites
MIN_ARMY = 100
MAX_ARMY = 5000
ARMY_STEP = 100

# Colors
GREEN_TEAM = (0, 255, 60)
RED_TEAM = (255, 40, 30)
GREEN_BULLET = (150, 255, 150)
RED_BULLET = (255, 150, 130)
HUD_COLOR = (200, 200, 200)

# ---------------------------------------------------------------------------
# SPRITE GENERATION
# ---------------------------------------------------------------------------

def create_stickman_sprites(color):
    """
    Generate tiny 5x9 pixel art stickmen surfaces.
    Returns dictionary: {'idle', 'run1', 'run2', 'shoot'}
    """
    # Color palette
    c = color
    # Head color (slightly lighter/different to pop?) -> allow same for now
    h = (255, 255, 255) if sum(color) < 400 else (0, 0, 0) # Face/Visor
    
    # 5x9 grid logic
    # Row 0-2: Head (3x3 circle-ish)
    # Row 3-5: Body (1px vertical) + Arms
    # Row 6-8: Legs

    def make_surf(pixels):
        path_surf = pygame.Surface((SPRITE_W, SPRITE_H), pygame.SRCALPHA)
        for y, row in enumerate(pixels):
            for x, char in enumerate(row):
                if char == '#':
                    path_surf.set_at((x, y), c)
                elif char == 'o':
                    path_surf.set_at((x, y), h)
        return path_surf

    # Patterns
    # .: empty
    # #: body color
    # o: face/visage
    
    idle_pattern = [
        " .###.",  # Head
        " .#o#.",
        " .###.",
        " ..#..",  # Neck
        " .###.",  # Arms (down)
        " ..#..",  # Body
        " ..#..",  # Body
        " .#.#.",  # Legs (neutral)
        " .#.#."
    ]

    run1_pattern = [
        " .###.",
        " .#o#.",
        " .###.",
        " ..#..",
        " #.#..",  # Arms (swinging)
        " ..#..",
        " ..#..",
        " ..#..",  # Legs (left back, right fwd)
        " #...#"   # Wide stance
    ]

    run2_pattern = [
        " .###.",
        " .#o#.",
        " .###.",
        " ..#..",
        " ..#.#",  # Arms (swinging opposite)
        " ..#..",
        " ..#..",
        " ..#..",  # Legs (left fwd, right back)
        " #...#"   
    ]
    
    shoot_pattern = [
        " .###.",
        " .#o#.",
        " .###.",
        " ..#..",
        " ...##",  # Arm raised to shoot (right)
        " ..#..",
        " ..#..",
        " .#.#.",
        " .#.#."
    ]

    return {
        'idle': make_surf(idle_pattern),
        'run1': make_surf(run1_pattern),
        'run2': make_surf(run2_pattern),
        'shoot': make_surf(shoot_pattern),
    }

# ---------------------------------------------------------------------------
# HELPERS (Physics same as dot_battle.py)
# ---------------------------------------------------------------------------

def spawn_army(count, side, w, h):
    rows = int(np.ceil(np.sqrt(count * (h / (w * 0.3)))))
    cols = int(np.ceil(count / rows))
    spacing_y = (h - 40) / max(rows, 1)
    if side == "left":
        x_start = MARGIN_X
        spacing_x = min(15, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))
        face_dir = 1
    else:
        x_start = w - MARGIN_X
        spacing_x = -min(15, (w // 2 - ARMY_GAP // 2 - MARGIN_X) / max(cols, 1))
        face_dir = -1

    positions = np.empty((count, 2), dtype=np.float32)
    for i in range(count):
        r = i // cols
        c = i % cols
        positions[i, 0] = x_start + c * spacing_x + np.random.uniform(-4, 4)
        positions[i, 1] = 20 + r * spacing_y + np.random.uniform(-4, 4)

    cooldowns = np.random.uniform(0, 1.0 / FIRE_RATE, size=count).astype(np.float32)
    # Random offset for animation so they don't sync walk
    anim_offsets = np.random.uniform(0, 100, size=count).astype(np.float32)
    
    return positions, cooldowns, anim_offsets, face_dir


class BulletPool:
    CHUNK = 5000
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
        while self.count + n > self.cap: self._grow()
        s = self.count
        self.pos[s:s+n] = origins
        self.vel[s:s+n] = velocities
        self.dist[s:s+n] = 0.0
        self.count += n
    def update(self, dt):
        if self.count == 0: return
        n = self.count
        displacement = self.vel[:n] * dt
        self.pos[:n] += displacement
        self.dist[:n] += np.sqrt(displacement[:, 0]**2 + displacement[:, 1]**2)
        keep = (
            (self.dist[:n] < BULLET_RANGE) &
            (self.pos[:n, 0] > -20) & (self.pos[:n, 0] < WIDTH + 20) &
            (self.pos[:n, 1] > -20) & (self.pos[:n, 1] < HEIGHT + 20)
        )
        kept = int(np.sum(keep))
        if kept < n:
            self.pos[:kept] = self.pos[:n][keep]
            self.vel[:kept] = self.vel[:n][keep]
            self.dist[:kept] = self.dist[:n][keep]
            self.count = kept


def grid_collide(bullet_pool, target_pos, target_alive, hit_radius):
    n_bullets = bullet_pool.count
    n_targets = len(target_pos)
    if n_bullets == 0 or n_targets == 0: return np.zeros(n_targets, dtype=bool)
    alive_indices = np.where(target_alive)[0]
    if len(alive_indices) == 0: return np.zeros(n_targets, dtype=bool)

    alive_pos = target_pos[alive_indices]
    r2 = hit_radius * hit_radius
    grid = {}
    tcx = (alive_pos[:, 0] / CELL_SIZE).astype(np.int32)
    tcy = (alive_pos[:, 1] / CELL_SIZE).astype(np.int32)
    for i in range(len(alive_indices)):
        k = (int(tcx[i]), int(tcy[i]))
        if k not in grid: grid[k] = []
        grid[k].append(i)

    bpos = bullet_pool.pos[:n_bullets]
    bcx = (bpos[:, 0] / CELL_SIZE).astype(np.int32)
    bcy = (bpos[:, 1] / CELL_SIZE).astype(np.int32)
    bullet_hit = np.zeros(n_bullets, dtype=bool)
    target_hit_local = np.zeros(len(alive_indices), dtype=bool)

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
        kmask = ~bullet_hit
        bullet_pool.pos[:kept] = bullet_pool.pos[:n_bullets][kmask]
        bullet_pool.vel[:kept] = bullet_pool.vel[:n_bullets][kmask]
        bullet_pool.dist[:kept] = bullet_pool.dist[:n_bullets][kmask]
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
    pygame.display.set_caption("STICKMAN ARMY BATTLE  —  ↑/↓ army size  |  R restart")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("monospace", 18, bold=True)
    big_font = pygame.font.SysFont("monospace", 48, bold=True)

    # Assets
    green_sprites = create_stickman_sprites(GREEN_TEAM)
    red_sprites = create_stickman_sprites(RED_TEAM)
    
    # Flip red sprites to face left
    for k in red_sprites:
        red_sprites[k] = pygame.transform.flip(red_sprites[k], True, False)

    army_size = INITIAL_ARMY_SIZE
    paused = False
    battle_over = False
    winner = ""

    def reset():
        nonlocal battle_over, winner
        battle_over = False
        winner = ""
        gp, gcd, ganim, gdir = spawn_army(army_size, "left", WIDTH, HEIGHT)
        rp, rcd, ranim, rdir = spawn_army(army_size, "right", WIDTH, HEIGHT)
        g_alive = np.ones(army_size, dtype=bool)
        r_alive = np.ones(army_size, dtype=bool)
        g_state = np.zeros(army_size, dtype=np.int8) # 0: idle, 1: run, 2: shoot
        r_state = np.zeros(army_size, dtype=np.int8)
        
        g_bul = BulletPool()
        r_bul = BulletPool()
        return (gp, gcd, ganim, g_alive, g_state, g_bul, 
                rp, rcd, ranim, r_alive, r_state, r_bul)

    (g_pos, g_cd, g_anim, g_alive, g_state, g_bullets,
     r_pos, r_cd, r_anim, r_alive, r_state, r_bullets) = reset()

    run_timer = 0.0

    running = True
    while running:
        dt = clock.tick(FPS_CAP) / 1000.0
        dt = min(dt, 0.05)
        run_timer += dt * 8.0  # Animation speed

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE: running = False
                elif ev.key == pygame.K_SPACE: paused = not paused
                elif ev.key == pygame.K_r:
                    (g_pos, g_cd, g_anim, g_alive, g_state, g_bullets,
                     r_pos, r_cd, r_anim, r_alive, r_state, r_bullets) = reset()
                elif ev.key == pygame.K_UP:
                    army_size = min(army_size + ARMY_STEP, MAX_ARMY)
                    (g_pos, g_cd, g_anim, g_alive, g_state, g_bullets,
                     r_pos, r_cd, r_anim, r_alive, r_state, r_bullets) = reset()
                elif ev.key == pygame.K_DOWN:
                    army_size = max(army_size - ARMY_STEP, MIN_ARMY)
                    (g_pos, g_cd, g_anim, g_alive, g_state, g_bullets,
                     r_pos, r_cd, r_anim, r_alive, r_state, r_bullets) = reset()

        if not paused and not battle_over:
            g_cnt = int(np.sum(g_alive))
            r_cnt = int(np.sum(r_alive))

            if g_cnt == 0 or r_cnt == 0:
                battle_over = True
                winner = "GREEN" if g_cnt > 0 else "RED" if r_cnt > 0 else "DRAW"
            else:
                # Logic
                g_idx = np.where(g_alive)[0]
                r_idx = np.where(r_alive)[0]

                # Reset states to idle
                g_state[:] = 0
                r_state[:] = 0

                # Move
                g_mean_x = np.mean(g_pos[g_idx, 0])
                r_mean_x = np.mean(r_pos[r_idx, 0])
                
                # Green move
                if r_mean_x - g_mean_x > ADVANCE_UNTIL:
                    g_pos[g_idx, 0] += DOT_SPEED * dt
                    g_state[g_idx] = 1 # RUN

                # Red move
                if r_mean_x - g_mean_x > ADVANCE_UNTIL:
                    r_pos[r_idx, 0] -= DOT_SPEED * dt
                    r_state[r_idx] = 1 # RUN

                # Fire Green
                g_cd[g_idx] -= dt
                fire_g = g_idx[g_cd[g_idx] <= 0]
                if len(fire_g) > 0:
                    g_cd[fire_g] = (1.0 / FIRE_RATE) + np.random.uniform(-0.5, 0.5, size=len(fire_g))
                    g_state[fire_g] = 2 # SHOOT (override run)
                    targets = r_pos[np.random.choice(r_idx, size=len(fire_g))]
                    origins = g_pos[fire_g].copy()
                    # Shoot from head height (y - 2)
                    origins[:, 1] -= 2
                    dirs = targets - origins
                    l = np.maximum(np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2), 1e-6)
                    dirs /= l[:, None]
                    dirs += np.random.uniform(-0.04, 0.04, size=dirs.shape)
                    g_bullets.add(origins, dirs * BULLET_SPEED)

                # Fire Red
                r_cd[r_idx] -= dt
                fire_r = r_idx[r_cd[r_idx] <= 0]
                if len(fire_r) > 0:
                    r_cd[fire_r] = (1.0 / FIRE_RATE) + np.random.uniform(-0.5, 0.5, size=len(fire_r))
                    r_state[fire_r] = 2 # SHOOT
                    targets = g_pos[np.random.choice(g_idx, size=len(fire_r))]
                    origins = r_pos[fire_r].copy()
                    origins[:, 1] -= 2
                    dirs = targets - origins
                    l = np.maximum(np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2), 1e-6)
                    dirs /= l[:, None]
                    dirs += np.random.uniform(-0.04, 0.04, size=dirs.shape)
                    r_bullets.add(origins, dirs * BULLET_SPEED)

                g_bullets.update(dt)
                r_bullets.update(dt)

                hit_r = grid_collide(g_bullets, r_pos, r_alive, HIT_RADIUS)
                r_alive[hit_r] = False
                hit_g = grid_collide(r_bullets, g_pos, g_alive, HIT_RADIUS)
                g_alive[hit_g] = False

        # --- DRAW BATCHING ---
        screen.fill(BG_COLOR)

        # Bullets (simple rects are fastest)
        if g_bullets.count > 0:
            bp = g_bullets.pos[:g_bullets.count].astype(int)
            for i in range(g_bullets.count):
                screen.set_at((bp[i, 0], bp[i, 1]), GREEN_BULLET)
        if r_bullets.count > 0:
            bp = r_bullets.pos[:r_bullets.count].astype(int)
            for i in range(r_bullets.count):
                screen.set_at((bp[i, 0], bp[i, 1]), RED_BULLET)

        # Stickmen
        # Prepare blit lists
        # We need to map state + anim_timer -> sprite
        # states: 0=idle, 1=run, 2=shoot
        
        def batch_render(pos, alive, state, anim_offsets, sprites):
            # Indices for each state
            alive_idx = np.where(alive)[0]
            if len(alive_idx) == 0: return

            p_alive = pos[alive_idx]
            s_alive = state[alive_idx]
            a_alive = anim_offsets[alive_idx]

            # Helper to cast and zip
            def make_blits(sprite, px, py):
                # Cast to int for pygame
                ix = (px - SPRITE_W // 2).astype(int)
                iy = (py - SPRITE_H // 2).astype(int)
                return [(sprite, (x, y)) for x, y in zip(ix, iy)]

            # Idle
            idle_mask = (s_alive == 0)
            if np.any(idle_mask):
                p = p_alive[idle_mask]
                screen.blits(make_blits(sprites['idle'], p[:, 0], p[:, 1]))

            # Shoot
            shoot_mask = (s_alive == 2)
            if np.any(shoot_mask):
                p = p_alive[shoot_mask]
                screen.blits(make_blits(sprites['shoot'], p[:, 0], p[:, 1]))

            # Run (animated)
            run_mask = (s_alive == 1)
            if np.any(run_mask):
                run_p = p_alive[run_mask]
                run_a = a_alive[run_mask]
                
                frames = ((run_timer + run_a) % 2).astype(int)
                
                # Frame 0
                f0_mask = (frames == 0)
                if np.any(f0_mask):
                    p0 = run_p[f0_mask]
                    screen.blits(make_blits(sprites['run1'], p0[:, 0], p0[:, 1]))
                
                # Frame 1
                f1_mask = (frames == 1)
                if np.any(f1_mask):
                    p1 = run_p[f1_mask]
                    screen.blits(make_blits(sprites['run2'], p1[:, 0], p1[:, 1]))

        batch_render(g_pos, g_alive, g_state, g_anim, green_sprites)
        batch_render(r_pos, r_alive, r_state, r_anim, red_sprites)

        # Draw HUD
        hud_lines = [
            f"FPS: {clock.get_fps():5.1f}",
            f"Army: {army_size}/side",
            f"G: {np.sum(g_alive)} | R: {np.sum(r_alive)}"
        ]
        for i, line in enumerate(hud_lines):
            screen.blit(font.render(line, True, HUD_COLOR), (10, 8 + i * 22))

        if battle_over:
            msg = f"{winner} WINS!"
            t = big_font.render(msg, True, (255, 255, 255))
            screen.blit(t, (WIDTH//2 - t.get_width()//2, HEIGHT//2))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
