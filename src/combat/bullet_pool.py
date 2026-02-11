"""
BULLET POOL — Object-pooled projectile storage.
================================================
Uses pre-allocated numpy arrays with dynamic growth.
"""

import numpy as np

from config import WIDTH, HEIGHT


class BulletPool:
    CHUNK = 5000

    def __init__(self):
        self.cap = self.CHUNK
        self.count = 0
        self.pos = np.empty((self.cap, 2), dtype=np.float32)
        self.vel = np.empty((self.cap, 2), dtype=np.float32)
        self.dist = np.empty(self.cap, dtype=np.float32)
        self.max_dist = np.empty(self.cap, dtype=np.float32)

    def _grow(self):
        self.cap += self.CHUNK
        self.pos = np.resize(self.pos, (self.cap, 2))
        self.vel = np.resize(self.vel, (self.cap, 2))
        self.dist = np.resize(self.dist, self.cap)
        self.max_dist = np.resize(self.max_dist, self.cap)

    def add(self, origins, velocities, ranges):
        n = len(origins)
        if n == 0:
            return
        while self.count + n > self.cap:
            self._grow()
        s = self.count
        self.pos[s:s + n] = origins
        self.vel[s:s + n] = velocities
        self.max_dist[s:s + n] = ranges
        self.dist[s:s + n] = 0.0
        self.count += n

    def update(self, dt):
        if self.count == 0:
            return
        n = self.count
        disp = self.vel[:n] * dt
        self.pos[:n] += disp
        self.dist[:n] += np.sqrt(disp[:, 0] ** 2 + disp[:, 1] ** 2)

        keep = (
            (self.dist[:n] < self.max_dist[:n])
            & (self.pos[:n, 0] > -50) & (self.pos[:n, 0] < WIDTH + 50)
            & (self.pos[:n, 1] > -50) & (self.pos[:n, 1] < HEIGHT + 50)
        )
        kept = int(np.sum(keep))
        if kept < n:
            self.pos[:kept] = self.pos[:n][keep]
            self.vel[:kept] = self.vel[:n][keep]
            self.dist[:kept] = self.dist[:n][keep]
            self.max_dist[:kept] = self.max_dist[:n][keep]
            self.count = kept
