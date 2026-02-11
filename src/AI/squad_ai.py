"""
Squad-level AI: morale tracking and breaking.
"""
import numpy as np
from config import (
    NUM_SQUADS, UNITS_PER_SQUAD,
    BREAK_THRESHOLD, RALLY_THRESHOLD,
    CASUALTY_DRAIN_RATE, BASE_RECOVERY_RATE
)


def update_morale(army, dt):
    """
    Update morale for all squads based on casualties and recovery.
    
    Phase 2A: Simple casualty-based drain + base recovery.
    """
    # Calculate casualties since last update
    casualties = army.squad_casualties_since_last_check()
    
    # Morale drain from casualties
    casualty_rate = casualties / UNITS_PER_SQUAD  # 0.0 to 1.0
    morale_drain = casualty_rate * CASUALTY_DRAIN_RATE * dt
    
    # Base recovery
    morale_recovery = BASE_RECOVERY_RATE * dt
    
    # Apply changes
    army.squad_morale -= morale_drain
    army.squad_morale += morale_recovery
    
    # Clamp to [0, 1]
    army.squad_morale = np.clip(army.squad_morale, 0.0, 1.0)


def check_breaking_and_rallying(army):
    """
    Check for breaking (morale < 0.3) AND rallying (morale > 0.5).
    """
    from config import FLEEING, IDLE
    
    for squad_id in range(NUM_SQUADS):
        current_morale = army.squad_morale[squad_id]
        
        # Check breaking
        if current_morale < BREAK_THRESHOLD:
            s = army.squad_slice(squad_id)
            alive_in_squad = army.alive[s]
            # Set all alive units in this squad to FLEEING
            # Only affect units that are not already fleeing (to avoid resetting state redundantly)
            # Actually, just set all to fleeing is fine
            army.state[s][alive_in_squad] = FLEEING
            
        # Check rallying (only if currently fleeing)
        elif current_morale > RALLY_THRESHOLD:
            s = army.squad_slice(squad_id)
            alive_in_squad = army.alive[s]
            # Get units in this squad that are fleeing
            is_fleeing = army.state[s] == FLEEING
            # Reset them to IDLE (rejoin fight)
            if np.any(is_fleeing):
                army.state[s][is_fleeing & alive_in_squad] = IDLE
