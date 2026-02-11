"""
Basic smoke tests for module imports and data structure validation.
Run with: python -m pytest tests/ -v
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import numpy as np
import pytest

from config import (
    ARMY_SIZE, NUM_SQUADS, NUM_COMPANIES, NUM_DIVISIONS,
    UNITS_PER_SQUAD, SQUADS_PER_COMPANY, COMPANIES_PER_DIVISION, DIVISIONS_PER_ARMY
)
from src.combat.bullet_pool import BulletPool
from src.combat.collision import grid_collide
from src.entities.unit_stats import UnitStats, STATS


class TestConfig:
    """Test hierarchy size constants are consistent."""

    def test_hierarchy_math(self):
        assert ARMY_SIZE == 800
        assert NUM_SQUADS == 80
        assert NUM_COMPANIES == 16
        assert NUM_DIVISIONS == 4

        assert UNITS_PER_SQUAD * NUM_SQUADS == ARMY_SIZE
        assert SQUADS_PER_COMPANY * NUM_COMPANIES == NUM_SQUADS
        assert COMPANIES_PER_DIVISION * NUM_DIVISIONS == NUM_COMPANIES


class TestUnitStats:
    """Test unit stats are properly defined."""

    def test_stats_exist(self):
        assert hasattr(STATS, 'speed')
        assert hasattr(STATS, 'range')
        assert hasattr(STATS, 'fire_rate')
        assert hasattr(STATS, 'accuracy')
        assert hasattr(STATS, 'bullet_life')

    def test_stats_shape(self):
        """All stat arrays should have 3 entries (one per class)."""
        assert len(STATS.speed) == 3
        assert len(STATS.range) == 3
        assert len(STATS.fire_rate) == 3
        assert len(STATS.accuracy) == 3
        assert len(STATS.bullet_life) == 3

    def test_class_differentiation(self):
        """Verify classes have distinct stats."""
        # Grunt (0), Sniper (1), Rusher (2)
        assert STATS.speed[1] < STATS.speed[0] < STATS.speed[2]  # Sniper slowest, Rusher fastest
        assert STATS.range[0] < STATS.range[1]  # Sniper has longest range
        assert STATS.range[2] < STATS.range[0]  # Rusher has shortest range


class TestBulletPool:
    """Test bullet pool object pooling."""

    def test_init(self):
        bp = BulletPool()
        assert bp.count == 0
        assert bp.cap == BulletPool.CHUNK

    def test_add_bullets(self):
        bp = BulletPool()
        origins = np.array([[100, 100], [200, 200]], dtype=np.float32)
        velocities = np.array([[1, 0], [0, 1]], dtype=np.float32)
        ranges = np.array([500, 500], dtype=np.float32)

        bp.add(origins, velocities, ranges)
        assert bp.count == 2
        assert np.allclose(bp.pos[:2], origins)

    def test_growth(self):
        bp = BulletPool()
        # Add more than CHUNK bullets
        n = BulletPool.CHUNK + 100
        origins = np.random.rand(n, 2).astype(np.float32) * 100
        velocities = np.random.rand(n, 2).astype(np.float32)
        ranges = np.ones(n, dtype=np.float32) * 500

        bp.add(origins, velocities, ranges)
        assert bp.count == n
        assert bp.cap >= n


class TestCollision:
    """Test grid collision detection."""

    def test_no_bullets(self):
        bp = BulletPool()
        targets = np.array([[100, 100]], dtype=np.float32)
        alive = np.array([True])
        hits = grid_collide(bp, targets, alive, hit_radius=5)
        assert len(hits) == 1
        assert not hits[0]

    def test_no_targets(self):
        bp = BulletPool()
        bp.add(
            np.array([[100, 100]], dtype=np.float32),
            np.array([[1, 0]], dtype=np.float32),
            np.array([500], dtype=np.float32)
        )
        targets = np.array([[200, 200]], dtype=np.float32)
        alive = np.array([False])
        hits = grid_collide(bp, targets, alive, hit_radius=5)
        assert len(hits) == 1
        assert not hits[0]

    def test_hit_detection(self):
        bp = BulletPool()
        # Bullet at (100, 100)
        bp.add(
            np.array([[100, 100]], dtype=np.float32),
            np.array([[1, 0]], dtype=np.float32),
            np.array([500], dtype=np.float32)
        )
        # Target at (102, 100) — within hit radius
        targets = np.array([[102, 100]], dtype=np.float32)
        alive = np.array([True])
        hits = grid_collide(bp, targets, alive, hit_radius=5)
        assert hits[0]
        # Bullet should be removed
        assert bp.count == 0
