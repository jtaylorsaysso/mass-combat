"""
UI RENDERING — HUD and victory screen.
======================================
"""

import numpy as np
import pygame

from config import WIDTH, HEIGHT, HUD_COLOR


def draw_hud(screen, font, clock, army_size, green_army, red_army):
    """Draw the top-left status HUD."""
    lines = [
        f"FPS: {clock.get_fps():5.1f} | Strategy Mode",
        f"Size: {army_size} (G: {green_army.alive_count()} vs R: {red_army.alive_count()})",
        f"Fled: G: {green_army.fled_count} vs R: {red_army.fled_count}",
        "Grunts(M)|Snipers(L)|Rushers(S)",
        "",
        "Morale (by Division):"
    ]
    
    # Draw text
    y = 10
    for line in lines:
        surf = font.render(line, True, HUD_COLOR)
        screen.blit(surf, (10, y))
        y += 20
        
    draw_morale_bars(screen, green_army, red_army, y + 5)


def draw_morale_bars(screen, green_army, red_army, y_start):
    """Draw visual morale bars for each division."""
    from config import NUM_DIVISIONS, COMPANIES_PER_DIVISION, SQUADS_PER_COMPANY, BREAK_THRESHOLD
    
    bar_width = 100
    bar_height = 12
    x_green = 20
    x_red = 140
    
    for div_id in range(NUM_DIVISIONS):
        # Calculate division morale (mean of squads)
        start_company = div_id * COMPANIES_PER_DIVISION
        end_company = start_company + COMPANIES_PER_DIVISION
        start_squad = start_company * SQUADS_PER_COMPANY
        end_squad = end_company * SQUADS_PER_COMPANY
        
        green_morale = np.mean(green_army.squad_morale[start_squad:end_squad])
        red_morale = np.mean(red_army.squad_morale[start_squad:end_squad])
        
        y = y_start + div_id * (bar_height + 4)
        
        # Green bar
        pygame.draw.rect(screen, (50, 50, 50), (x_green, y, bar_width, bar_height))
        g_col = (0, 255, 0) if green_morale >= BREAK_THRESHOLD else (255, 100, 0)
        pygame.draw.rect(screen, g_col, (x_green, y, int(bar_width * green_morale), bar_height))
        
        # Red bar
        pygame.draw.rect(screen, (50, 50, 50), (x_red, y, bar_width, bar_height))
        r_col = (255, 50, 50) if red_morale >= BREAK_THRESHOLD else (255, 100, 0)
        pygame.draw.rect(screen, r_col, (x_red, y, int(bar_width * red_morale), bar_height))


def draw_victory(screen, big_font, winner):
    """Draw the winner announcement in the centre of the screen."""
    msg = f"{winner} WINS!"
    t = big_font.render(msg, True, (255, 255, 255))
    screen.blit(t, (WIDTH // 2 - t.get_width() // 2, HEIGHT // 2))
