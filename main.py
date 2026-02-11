#!/usr/bin/env python3
"""
STICKMAN RTS WARGAME — Main Entry Point
========================================
Modular refactor of stickman_strategy.py.
Press UP/DOWN to change army size. R: Restart. SPACE: Pause. ESC: Quit.
"""

import sys
import pygame
import numpy as np

from config import (
    WIDTH, HEIGHT, BG_COLOR, FPS_CAP,
    INITIAL_ARMY_SIZE, MIN_ARMY, MAX_ARMY, ARMY_STEP,
    GREEN_TEAM, RED_TEAM, GREEN_BULLET, RED_BULLET,
    HIT_RADIUS,
)
from src.entities.unit_stats import create_stickman_sprites
from src.entities.army import Army
from src.combat.collision import grid_collide
from src.AI.unit_ai import update_army
from src.rendering.rendering import render_bullets, render_team
from src.rendering.ui_rendering import draw_hud, draw_victory


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(
        "STICKMAN STRATEGY  —  Stats: Grunt(50%) avg | Sniper(25%) far | Rusher(25%) fast"
    )
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("monospace", 18, bold=True)
    big_font = pygame.font.SysFont("monospace", 48, bold=True)

    # ------------------------------------------------------------------
    # Sprite sets: team colour × class ID
    # ------------------------------------------------------------------
    g_sprites = {cid: create_stickman_sprites(GREEN_TEAM, cid) for cid in (0, 1, 2)}
    r_sprites = {cid: create_stickman_sprites(RED_TEAM, cid) for cid in (0, 1, 2)}
    # Flip red team sprites to face left
    for cid in r_sprites:
        for k in r_sprites[cid]:
            r_sprites[cid][k] = pygame.transform.flip(r_sprites[cid][k], True, False)

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------
    army_size = INITIAL_ARMY_SIZE
    paused = False
    battle_over = False
    winner = ""

    def reset():
        nonlocal battle_over, winner
        battle_over = False
        winner = ""
        green = Army(army_size, "left", WIDTH, HEIGHT)
        red = Army(army_size, "right", WIDTH, HEIGHT)
        return green, red

    green, red = reset()
    run_timer = 0.0

    # ------------------------------------------------------------------
    # Game loop
    # ------------------------------------------------------------------
    running = True
    while running:
        dt = clock.tick(FPS_CAP) / 1000.0
        dt = min(dt, 0.05)
        run_timer += dt * 8.0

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
                    green, red = reset()
                elif ev.key == pygame.K_UP:
                    army_size = min(army_size + ARMY_STEP, MAX_ARMY)
                    green, red = reset()
                elif ev.key == pygame.K_DOWN:
                    army_size = max(army_size - ARMY_STEP, MIN_ARMY)
                    green, red = reset()

        # --- Update ---
        if not paused and not battle_over:
            g_cnt = green.alive_count()
            r_cnt = red.alive_count()

            if g_cnt == 0 or r_cnt == 0:
                battle_over = True
                winner = "GREEN" if g_cnt > 0 else "RED" if r_cnt > 0 else "DRAW"
            else:
                # --- Morale Updates (Phase 2) ---
                from src.AI import squad_ai
                
                # Update morale drain/recovery
                squad_ai.update_morale(green, dt)
                squad_ai.update_morale(red, dt)
                
                # Check for breaking/rallying
                squad_ai.check_breaking_and_rallying(green)
                squad_ai.check_breaking_and_rallying(red)

                # --- Unit AI ---
                update_army(green, red, dt)
                update_army(red, green, dt)

                # --- Physics ---
                green.bullets.update(dt)
                red.bullets.update(dt)

                # --- Collision ---
                hit_r = grid_collide(green.bullets, red.pos, red.alive, HIT_RADIUS)
                red.alive[hit_r] = False
                hit_l = grid_collide(red.bullets, green.pos, green.alive, HIT_RADIUS)
                green.alive[hit_l] = False

                # --- Remove Fled Units ---
                def remove_fled(army):
                    if army.alive_count() == 0: return
                    fled = (
                        (army.pos[:, 0] < -50) | (army.pos[:, 0] > WIDTH + 50) |
                        (army.pos[:, 1] < -50) | (army.pos[:, 1] > HEIGHT + 50)
                    ) & army.alive
                    army.fled_count += np.sum(fled)
                    army.alive[fled] = False
                
                remove_fled(green)
                remove_fled(red)

        # --- Draw ---
        screen.fill(BG_COLOR)

        render_bullets(screen, green.bullets, GREEN_BULLET)
        render_bullets(screen, red.bullets, RED_BULLET)
        render_team(screen, green, g_sprites, run_timer)
        render_team(screen, red, r_sprites, run_timer)

        draw_hud(screen, font, clock, army_size, green, red)
        if battle_over:
            draw_victory(screen, big_font, winner)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
