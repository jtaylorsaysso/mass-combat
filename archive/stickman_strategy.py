#!/usr/bin/env python3
"""
STICKMAN STRATEGY BATTLE
========================
Green vs Red army with distinct unit classes:
1. GRUNT:  Average stats, the backbone.
2. SNIPER: Long range, high accuracy, slow fire, hangs back.
3. RUSHER: Fast, short range, inaccurate spray, charges in.

Press UP/DOWN to change army size. R: Restart. SPACE: Pause.
"""

import sys
import time
import numpy as np
import pygame

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1280, 800
BG_COLOR = (20, 20, 30)
FPS_CAP = 60

# Army layout
MARGIN_X = 50
ARMY_GAP = 200

# Sprite settings
SPRITE_W, SPRITE_H = 5, 9
HIT_RADIUS = 4
HP = 1

# Bullet settings (Base)
BULLET_SPEED = 400.0
BULLET_RADIUS = 2

# Collision grid
CELL_SIZE = 20

# Starting army size
INITIAL_ARMY_SIZE = 1000
MIN_ARMY = 100
MAX_ARMY = 3000
ARMY_STEP = 100

# Colors
GREEN_TEAM = (0, 255, 60)
RED_TEAM = (255, 40, 30)
GREEN_BULLET = (150, 255, 150)
RED_BULLET = (255, 150, 130)
HUD_COLOR = (200, 200, 200)

# ---------------------------------------------------------------------------
# CLASS DEFINITIONS
# ---------------------------------------------------------------------------
# ID: 0=Grunt, 1=Sniper, 2=Rusher

class UnitStats:
    def __init__(self):
        # Arrays of length 3 (one for each class ID)
        self.speed = np.array([35.0, 20.0, 70.0], dtype=np.float32)
        self.range = np.array([200.0, 550.0, 50.0], dtype=np.float32) # Advance until this close
        self.fire_rate = np.array([1.0, 0.5, 2.0], dtype=np.float32)
        self.accuracy = np.array([0.04, 0.005, 0.15], dtype=np.float32) # Spread (lower is better)
        self.bullet_life = np.array([900.0, 1500.0, 400.0], dtype=np.float32) # Bullet travel dist

STATS = UnitStats()


# ---------------------------------------------------------------------------
# SPRITE GENERATION
# ---------------------------------------------------------------------------

def create_stickman_sprites(base_color, class_id):
    """
    Generate sprites for a specific class.
    Grunt (0): Standard
    Sniper (1): Darker, hooded?
    Rusher (2): Lighter/Saturated
    """
    c = np.array(base_color, dtype=np.int16)
    
    if class_id == 1: # Sniper
        c = np.clip(c * 0.7, 0, 255).astype(np.uint8) # Darker
        # Add a "scope" pixel?
    elif class_id == 2: # Rusher
        c = np.clip(c * 1.3, 0, 255).astype(np.uint8) # brighter
    else:
        c = c.astype(np.uint8)
    
    color_tup = tuple(c)
    head_color = (255, 255, 255) if sum(c) < 400 else (0, 0, 0)
    
    # Simple patterns for now, could differentiate shapes later
    # Grunt/Rusher share shape, maybe Sniper is prone? (Too hard for 3x5 collision)
    # Let's just use color and maybe weapon pixel
    
    def make_surf(pixels):
        s = pygame.Surface((SPRITE_W, SPRITE_H), pygame.SRCALPHA)
        for y, row in enumerate(pixels):
            for x, char in enumerate(row):
                if char == '#': s.set_at((x, y), color_tup)
                elif char == 'o': s.set_at((x, y), head_color)
                elif char == 'W': # Weapon
                    if class_id == 1: s.set_at((x, y), (50, 50, 50)) # Long gun
                    else: s.set_at((x, y), color_tup)
        return s

    # Patterns (same as before)
    idle = [
        " .###.", " .#o#.", " .###.", " ..#..", " .###.", " ..#..", " ..#..", " .#.#.", " .#.#."
    ]
    run1 = [
        " .###.", " .#o#.", " .###.", " ..#..", " #.#..", " ..#..", " ..#..", " ..#..", " #...#"
    ]
    run2 = [
        " .###.", " .#o#.", " .###.", " ..#..", " ..#.#", " ..#..", " ..#..", " ..#..", " #...#"
    ]
    
    # Shoot: differentiate?
    if class_id == 1: # Sniper: steady aim
        shoot = [
            " .###.", " .#o#.", " .###.", " ..#..", " ...##W", " ..#..", " ..#..", " .#.#.", " .#.#." # W is fake extra length
        ]
    else:
        shoot = [
            " .###.", " .#o#.", " .###.", " ..#..", " ...##", " ..#..", " ..#..", " .#.#.", " .#.#."
        ]

    # Patch patterns for sprite width (W is out of bounds for 5px but let's just ignore W for now in logic, keep simpler)
    # Actually 'W' in col 6 hits index error on 5px width.
    # Reverting to safer pattern
    shoot_safe = [
         " .###.", " .#o#.", " .###.", " ..#..", " ...##", " ..#..", " ..#..", " .#.#.", " .#.#."
    ]

    return {
        'idle': make_surf(idle),
        'run1': make_surf(run1),
        'run2': make_surf(run2),
        'shoot': make_surf(shoot_safe),
    }

# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def spawn_army(count, side, w, h):
    rows = int(np.ceil(np.sqrt(count * (h / (w * 0.3)))))
    cols = int(np.ceil(count / rows))
    spacing_y = (h - 40) / max(rows, 1)
    if side == "left":
        x_start = MARGIN_X
        # Spread out a bit more for tactical movement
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

    # Snipers tend to spawn in back columns if possible (simple heuristic? nah, random is fine)
    # Actually let's just spawn grid and let them sort it out.
    
    for i in range(count):
        r = i // cols
        c = i % cols
        positions[i, 0] = x_start + c * spacing_x + np.random.uniform(-4, 4)
        positions[i, 1] = 20 + r * spacing_y + np.random.uniform(-4, 4)

    cooldowns = np.random.uniform(0, 1.0, size=count).astype(np.float32)
    anim_offsets = np.random.uniform(0, 100, size=count).astype(np.float32)
    
    return positions, cooldowns, anim_offsets, classes


class BulletPool:
    CHUNK = 5000
    def __init__(self):
        self.cap = self.CHUNK
        self.count = 0
        self.pos = np.empty((self.cap, 2), dtype=np.float32)
        self.vel = np.empty((self.cap, 2), dtype=np.float32)
        self.dist = np.empty(self.cap, dtype=np.float32)
        self.max_dist = np.empty(self.cap, dtype=np.float32) # Individual range

    def _grow(self):
        self.cap += self.CHUNK
        self.pos = np.resize(self.pos, (self.cap, 2))
        self.vel = np.resize(self.vel, (self.cap, 2))
        self.dist = np.resize(self.dist, self.cap)
        self.max_dist = np.resize(self.max_dist, self.cap)

    def add(self, origins, velocities, ranges):
        n = len(origins)
        if n == 0: return
        while self.count + n > self.cap: self._grow()
        s = self.count
        self.pos[s:s+n] = origins
        self.vel[s:s+n] = velocities
        self.max_dist[s:s+n] = ranges
        self.dist[s:s+n] = 0.0
        self.count += n

    def update(self, dt):
        if self.count == 0: return
        n = self.count
        disp = self.vel[:n] * dt
        self.pos[:n] += disp
        self.dist[:n] += np.sqrt(disp[:, 0]**2 + disp[:, 1]**2)

        keep = (
            (self.dist[:n] < self.max_dist[:n]) & 
            (self.pos[:n, 0] > -50) & (self.pos[:n, 0] < WIDTH + 50) &
            (self.pos[:n, 1] > -50) & (self.pos[:n, 1] < HEIGHT + 50)
        )
        kept = int(np.sum(keep))
        if kept < n:
            # Compact
            self.pos[:kept] = self.pos[:n][keep]
            self.vel[:kept] = self.vel[:n][keep]
            self.dist[:kept] = self.dist[:n][keep]
            self.max_dist[:kept] = self.max_dist[:n][keep]
            self.count = kept

# (Optional: Re-use Grid Collide from stickman_battle, it's generic enough)
def grid_collide(bullet_pool, target_pos, target_alive, hit_radius):
    # Same logic...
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
        bullet_pool.max_dist[:kept] = bullet_pool.max_dist[:n_bullets][kmask]
        bullet_pool.count = kept

    hit_full = np.zeros(n_targets, dtype=bool)
    hit_full[alive_indices[target_hit_local]] = True
    return hit_full


# ---------------------------------------------------------------------------
# MAIN logic
# ---------------------------------------------------------------------------

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("STICKMAN STRATEGY  —  Stats: Grunt(50%) avg | Sniper(25%) far | Rusher(25%) fast")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("monospace", 18, bold=True)
    big_font = pygame.font.SysFont("monospace", 48, bold=True)

    # Generate sprite sets for each class
    # Team -> Class -> Sprites
    g_sprites = {
        0: create_stickman_sprites(GREEN_TEAM, 0),
        1: create_stickman_sprites(GREEN_TEAM, 1),
        2: create_stickman_sprites(GREEN_TEAM, 2),
    }
    r_sprites = {
        0: create_stickman_sprites(RED_TEAM, 0),
        1: create_stickman_sprites(RED_TEAM, 1),
        2: create_stickman_sprites(RED_TEAM, 2),
    }
    # Flip red
    for cid in r_sprites:
        for k in r_sprites[cid]:
            r_sprites[cid][k] = pygame.transform.flip(r_sprites[cid][k], True, False)

    army_size = INITIAL_ARMY_SIZE
    paused = False
    battle_over = False
    winner = ""

    def reset():
        nonlocal battle_over, winner
        battle_over = False
        winner = ""
        # Left
        lp, lcd, lanim, lclass = spawn_army(army_size, "left", WIDTH, HEIGHT)
        lalive = np.ones(army_size, dtype=bool)
        lstate = np.zeros(army_size, dtype=np.int8)
        lbul = BulletPool()
        
        # Right
        rp, rcd, ranim, rclass = spawn_army(army_size, "right", WIDTH, HEIGHT)
        ralive = np.ones(army_size, dtype=bool)
        rstate = np.zeros(army_size, dtype=np.int8)
        rbul = BulletPool()
        
        return (lp, lcd, lanim, lclass, lalive, lstate, lbul,
                rp, rcd, ranim, rclass, ralive, rstate, rbul)

    (l_pos, l_cd, l_anim, l_cls, l_alive, l_state, l_bul,
     r_pos, r_cd, r_anim, r_cls, r_alive, r_state, r_bul) = reset()

    run_timer = 0.0

    running = True
    while running:
        dt = clock.tick(FPS_CAP) / 1000.0
        dt = min(dt, 0.05)
        run_timer += dt * 8.0

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE: running = False
                elif ev.key == pygame.K_SPACE: paused = not paused
                elif ev.key == pygame.K_r:
                    (l_pos, l_cd, l_anim, l_cls, l_alive, l_state, l_bul,
                     r_pos, r_cd, r_anim, r_cls, r_alive, r_state, r_bul) = reset()
                elif ev.key == pygame.K_UP:
                    army_size = min(army_size + ARMY_STEP, MAX_ARMY)
                    (l_pos, l_cd, l_anim, l_cls, l_alive, l_state, l_bul,
                     r_pos, r_cd, r_anim, r_cls, r_alive, r_state, r_bul) = reset()
                elif ev.key == pygame.K_DOWN:
                    army_size = max(army_size - ARMY_STEP, MIN_ARMY)
                    (l_pos, l_cd, l_anim, l_cls, l_alive, l_state, l_bul,
                     r_pos, r_cd, r_anim, r_cls, r_alive, r_state, r_bul) = reset()

        if not paused and not battle_over:
            l_cnt = int(np.sum(l_alive))
            r_cnt = int(np.sum(r_alive))

            if l_cnt == 0 or r_cnt == 0:
                battle_over = True
                winner = "GREEN" if l_cnt > 0 else "RED" if r_cnt > 0 else "DRAW"
            else:
                # --- LOGIC ---
                l_idx = np.where(l_alive)[0]
                r_idx = np.where(r_alive)[0]

                # Reset states
                l_state[:] = 0
                r_state[:] = 0

                # Centers of mass
                l_mean_x = np.mean(l_pos[l_idx, 0])
                r_mean_x = np.mean(r_pos[r_idx, 0])
                dist_centers = r_mean_x - l_mean_x

                # --- Update Green (Left) ---
                # Vectorized stats lookup
                l_active_cls = l_cls[l_idx]
                l_spd = STATS.speed[l_active_cls]
                l_rng = STATS.range[l_active_cls]
                
                # Move logic: Advance if (enemy center - my x) > range? 
                # Simplification: Advance if distance between army centers > my range
                # This makes Snipers stop early, Rusher run late.
                # Problem: Individual pos matters.
                # Better: Advance if (r_mean_x - my_x) > my_range
                
                l_dist_to_mean = r_mean_x - l_pos[l_idx, 0]
                move_mask_l = l_dist_to_mean > l_rng
                
                # Apply move
                # Need to map move_mask back to full array indices to update pos
                # move_mask is boolean array matching l_idx size
                movers_l = l_idx[move_mask_l]
                if len(movers_l) > 0:
                    # Re-lookup speed for just movers
                    s = STATS.speed[l_cls[movers_l]]
                    l_pos[movers_l, 0] += s * dt
                    l_state[movers_l] = 1 # Run

                # Fire logic (Green)
                l_cd[l_idx] -= dt
                can_fire = l_idx[l_cd[l_idx] <= 0]
                if len(can_fire) > 0:
                    classes = l_cls[can_fire]
                    rates = STATS.fire_rate[classes]
                    accs = STATS.accuracy[classes]
                    ranges = STATS.bullet_life[classes]
                    
                    # Reset CD
                    l_state[can_fire] = 2 # Shoot
                    l_cd[can_fire] = (1.0 / rates) + np.random.uniform(-0.2, 0.2, size=len(can_fire))

                    # Targets
                    targets = r_pos[np.random.choice(r_idx, size=len(can_fire))]
                    origins = l_pos[can_fire].copy()
                    origins[:, 1] -= 2
                    
                    dirs = targets - origins
                    d_len = np.maximum(np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2), 1e-6)
                    dirs /= d_len[:, None]
                    
                    # Accuracy spread
                    spread_x = np.random.uniform(-1, 1, size=len(can_fire)) * accs
                    spread_y = np.random.uniform(-1, 1, size=len(can_fire)) * accs
                    dirs[:, 0] += spread_x
                    dirs[:, 1] += spread_y
                    
                    # Add bullets
                    l_bul.add(origins, dirs * BULLET_SPEED, ranges)

                # --- Update Red (Right) ---
                r_active_cls = r_cls[r_idx]
                r_spd = STATS.speed[r_active_cls]
                r_rng = STATS.range[r_active_cls]

                r_dist_to_mean = r_pos[r_idx, 0] - l_mean_x
                move_mask_r = r_dist_to_mean > r_rng
                
                movers_r = r_idx[move_mask_r]
                if len(movers_r) > 0:
                    s = STATS.speed[r_cls[movers_r]]
                    r_pos[movers_r, 0] -= s * dt
                    r_state[movers_r] = 1
                
                r_cd[r_idx] -= dt
                can_fire_r = r_idx[r_cd[r_idx] <= 0]
                if len(can_fire_r) > 0:
                    classes = r_cls[can_fire_r]
                    rates = STATS.fire_rate[classes]
                    accs = STATS.accuracy[classes]
                    ranges = STATS.bullet_life[classes]
                    
                    r_state[can_fire_r] = 2
                    r_cd[can_fire_r] = (1.0 / rates) + np.random.uniform(-0.2, 0.2, size=len(can_fire_r))
                    
                    targets = l_pos[np.random.choice(l_idx, size=len(can_fire_r))]
                    origins = r_pos[can_fire_r].copy()
                    origins[:, 1] -= 2
                    
                    dirs = targets - origins
                    d_len = np.maximum(np.sqrt(dirs[:, 0]**2 + dirs[:, 1]**2), 1e-6)
                    dirs /= d_len[:, None]
                    
                    spread_x = np.random.uniform(-1, 1, size=len(can_fire_r)) * accs
                    spread_y = np.random.uniform(-1, 1, size=len(can_fire_r)) * accs
                    dirs[:, 0] += spread_x
                    dirs[:, 1] += spread_y
                    
                    r_bul.add(origins, dirs * BULLET_SPEED, ranges)

                # Physics
                l_bul.update(dt)
                r_bul.update(dt)

                hit_r = grid_collide(l_bul, r_pos, r_alive, HIT_RADIUS)
                r_alive[hit_r] = False
                hit_l = grid_collide(r_bul, l_pos, l_alive, HIT_RADIUS)
                l_alive[hit_l] = False

        # --- DRAWING ---
        screen.fill(BG_COLOR)

        # Draw bullets
        if l_bul.count > 0:
            bp = l_bul.pos[:l_bul.count].astype(int)
            for i in range(l_bul.count):
                screen.set_at((bp[i, 0], bp[i, 1]), GREEN_BULLET)
        if r_bul.count > 0:
            bp = r_bul.pos[:r_bul.count].astype(int)
            for i in range(r_bul.count):
                screen.set_at((bp[i, 0], bp[i, 1]), RED_BULLET)

        # Draw Stickmen (complex batching by Class AND State)
        
        def render_team(pos, alive, state, classes, anim, sprite_set):
            # We iterate 3 classes * 3 states = 9 batches max
            alive_idx = np.where(alive)[0]
            if len(alive_idx) == 0: return

            p = pos[alive_idx]
            s = state[alive_idx]
            c = classes[alive_idx]
            a = anim[alive_idx]

            # Helpers
            def blit_batch(mask, sprite_key, cls_id):
                if not np.any(mask): return
                subset_p = p[mask]
                
                # Get sprite for this class
                spr = sprite_set[cls_id][sprite_key]
                
                ix = (subset_p[:, 0] - SPRITE_W // 2).astype(int)
                iy = (subset_p[:, 1] - SPRITE_H // 2).astype(int)
                screen.blits([(spr, (x, y)) for x, y in zip(ix, iy)])

            for cid in [0, 1, 2]: # Grunt, Sniper, Rusher
                cls_mask = (c == cid)
                
                # Idle
                mask = cls_mask & (s == 0)
                blit_batch(mask, 'idle', cid)
                
                # Shoot
                mask = cls_mask & (s == 2)
                blit_batch(mask, 'shoot', cid)
                
                # Run (Animated)
                mask = cls_mask & (s == 1)
                if np.any(mask):
                    # Filter down
                    run_p = p[mask]
                    run_a = a[mask]
                    frames = ((run_timer + run_a) % 2).astype(int)
                    
                    # Frame 0
                    f0 = (frames == 0)
                    if np.any(f0):
                        # Use sub-indices relative to mask? No, complex.
                        # Re-select from top is easier but slower.
                        # Optimization: Just loop over frames?
                        # Let's do:
                        mask0 = mask & (( (run_timer + a) % 2 ).astype(int) == 0)
                        blit_batch(mask0, 'run1', cid)
                        
                        mask1 = mask & (( (run_timer + a) % 2 ).astype(int) == 1)
                        blit_batch(mask1, 'run2', cid)

        render_team(l_pos, l_alive, l_state, l_cls, l_anim, g_sprites)
        render_team(r_pos, r_alive, r_state, r_cls, r_anim, r_sprites)

        # HUD
        hud_lines = [
            f"FPS: {clock.get_fps():5.1f} | Strategy Mode",
            f"Size: {army_size} (G: {np.sum(l_alive)} vs R: {np.sum(r_alive)})",
            "Grunts(M)|Snipers(L)|Rushers(S)"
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
