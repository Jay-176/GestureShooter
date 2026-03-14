"""
sprites.py – Pygame sprite classes for the space shooter.

Sprites load image assets from the ``assets/`` directory using
``.convert_alpha()`` for proper transparency without colorkeys.
If an asset file cannot be loaded, sprites fall
back to procedural drawing.
"""

import os
import random
import math
import pygame

# ------------------------------------------------------------------ #
#  Constants                                                          #
# ------------------------------------------------------------------ #
SCREEN_W, SCREEN_H = 800, 600

# Asset directory (sibling to this file)
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(_SCRIPT_DIR, "assets")

# Colours (R, G, B)
CLR_SHIP_BODY   = (0, 200, 255)
CLR_SHIP_ACCENT = (0, 120, 200)
CLR_SHIP_FLAME  = (255, 130, 0)
CLR_LASER       = (0, 255, 180)

# Power-up laser colours
CLR_LASER_POWER      = (255, 80, 255)
CLR_LASER_POWER_GLOW = (255, 80, 255, 60)

# Crate colours
CLR_CRATE_BODY   = (255, 200, 50)
CLR_CRATE_STRIPE = (220, 160, 30)
CLR_CRATE_ICON   = (255, 255, 255)

# Asteroid palette
_ASTEROID_COLOURS = [
    (140, 140, 140),
    (170, 160, 150),
    (120, 115, 110),
    (160, 155, 165),
]

POWERUP_DURATION_MS = 5000  # 5 seconds of triple-spread


# ------------------------------------------------------------------ #
#  Helpers                                                            #
# ------------------------------------------------------------------ #

def _load_alpha(filename: str, size: tuple | None = None):
    """Load *filename* from ASSET_DIR with native transparency."""
    path = os.path.join(ASSET_DIR, filename)
    try:
        # Strictly use .convert_alpha() without .set_colorkey()
        img = pygame.image.load(path).convert_alpha()
        if size:
            img = pygame.transform.scale(img, size)
        return img
    except Exception:
        return None


# ------------------------------------------------------------------ #
#  Player                                                             #
# ------------------------------------------------------------------ #
class Player(pygame.sprite.Sprite):
    """Spaceship controlled by hand-tracking coordinates."""

    COOLDOWN_MS = 300
    LERP_FACTOR = 0.2
    SHIP_W, SHIP_H = 60, 60

    def __init__(self):
        super().__init__()

        # Load transparent_ship.png
        loaded = _load_alpha("transparent_ship.png", (self.SHIP_W, self.SHIP_H))
        if loaded is not None:
            self.image = loaded
        else:
            self.image = pygame.Surface(
                (self.SHIP_W, self.SHIP_H), pygame.SRCALPHA)
            self._draw_ship_fallback()

        self.rect = self.image.get_rect(
            center=(SCREEN_W // 2, SCREEN_H // 2))
        self.mask = pygame.mask.from_surface(self.image)
        self._last_shot_time = 0

        # Smooth lerp state
        self._fx = float(self.rect.centerx)
        self._fy = float(self.rect.centery)

        # Power-up state
        self.powered_up = False
        self._powerup_end = 0

    # ---- fallback drawing ----------------------------------------- #
    def _draw_ship_fallback(self):
        w, h = self.SHIP_W, self.SHIP_H
        cx = w // 2
        pygame.draw.polygon(self.image, CLR_SHIP_BODY,
                            [(cx, 0), (w - 4, h - 10), (4, h - 10)])
        pygame.draw.polygon(self.image, CLR_SHIP_ACCENT,
                            [(cx, 10), (cx + 8, h - 16), (cx - 8, h - 16)])
        pygame.draw.polygon(self.image, CLR_SHIP_FLAME,
                            [(cx, h), (cx - 7, h - 10), (cx + 7, h - 10)])

    # ---- behaviour ------------------------------------------------ #
    def activate_powerup(self):
        self.powered_up = True
        self._powerup_end = pygame.time.get_ticks() + POWERUP_DURATION_MS

    def update(self, norm_x=None, norm_y=None):
        if norm_x is not None and norm_y is not None:
            target_x = norm_x * SCREEN_W
            target_y = norm_y * SCREEN_H
            self._fx += (target_x - self._fx) * self.LERP_FACTOR
            self._fy += (target_y - self._fy) * self.LERP_FACTOR
            self.rect.centerx = int(self._fx)
            self.rect.centery = int(self._fy)
            self.rect.clamp_ip(pygame.Rect(0, 0, SCREEN_W, SCREEN_H))
            self._fx = float(self.rect.centerx)
            self._fy = float(self.rect.centery)

        if self.powered_up and pygame.time.get_ticks() >= self._powerup_end:
            self.powered_up = False

    def shoot(self):
        now = pygame.time.get_ticks()
        if now - self._last_shot_time < self.COOLDOWN_MS:
            return []
        self._last_shot_time = now
        cx, top = self.rect.centerx, self.rect.top
        if self.powered_up:
            return [
                Laser(cx, top, angle=0,   powered=True),
                Laser(cx, top, angle=-12, powered=True),
                Laser(cx, top, angle=12,  powered=True),
            ]
        return [Laser(cx, top)]


# ------------------------------------------------------------------ #
#  Laser                                                              #
# ------------------------------------------------------------------ #
class Laser(pygame.sprite.Sprite):
    SPEED = 10

    def __init__(self, x: int, y: int, angle: float = 0,
                 powered: bool = False):
        super().__init__()
        colour = CLR_LASER_POWER if powered else CLR_LASER
        glow   = CLR_LASER_POWER_GLOW if powered else (0, 255, 180, 60)
        self.image = pygame.Surface((6, 20), pygame.SRCALPHA)
        pygame.draw.rect(self.image, colour, (1, 0, 4, 20), border_radius=2)
        glow_surf = pygame.Surface((6, 20), pygame.SRCALPHA)
        pygame.draw.rect(glow_surf, glow, (0, 0, 6, 20), border_radius=3)
        self.image.blit(glow_surf, (0, 0))
        self.rect = self.image.get_rect(center=(x, y))

        rad = math.radians(angle)
        self._vx = self.SPEED * math.sin(rad)
        self._vy = -self.SPEED * math.cos(rad)
        self._fx = float(x)

    def update(self, **_):
        self._fx += self._vx
        self.rect.x = int(self._fx)
        self.rect.y += int(self._vy)
        if (self.rect.bottom < 0 or self.rect.right < 0
                or self.rect.left > SCREEN_W):
            self.kill()


# ------------------------------------------------------------------ #
#  Asteroid                                                           #
# ------------------------------------------------------------------ #
class Asteroid(pygame.sprite.Sprite):

    def __init__(self):
        super().__init__()
        self.radius = random.randint(18, 45)
        size = self.radius * 2 + 4

        # load asteroid_rock.png
        loaded = _load_alpha("asteroid_rock.png", (size, size))
        if loaded is not None:
            self.image = loaded
        else:
            self.image = pygame.Surface((size, size), pygame.SRCALPHA)
            self._draw_asteroid_fallback(size)

        x = random.randint(self.radius, SCREEN_W - self.radius)
        self.rect = self.image.get_rect(center=(x, -self.radius))
        self.speed = random.uniform(2.0, 5.0)

    def _draw_asteroid_fallback(self, size):
        cx, cy = size // 2, size // 2
        n = random.randint(8, 12)
        clr = random.choice(_ASTEROID_COLOURS)
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            r = self.radius * random.uniform(0.75, 1.0)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        pygame.draw.polygon(self.image, clr, pts)
        pygame.draw.polygon(self.image, (90, 90, 90), pts, width=2)

    def update(self, **_):
        self.rect.y += int(self.speed)
        if self.rect.top > SCREEN_H:
            self.kill()


# ------------------------------------------------------------------ #
#  Crate (Airdrop)                                                    #
# ------------------------------------------------------------------ #
class Crate(pygame.sprite.Sprite):

    def __init__(self):
        super().__init__()
        self.size = 36
        self.image = pygame.Surface(
            (self.size, self.size), pygame.SRCALPHA)
        self._draw_crate()
        x = random.randint(40, SCREEN_W - 40)
        self.rect = self.image.get_rect(center=(x, -self.size))
        self.speed = 1.8

    def _draw_crate(self):
        s = self.size
        pygame.draw.rect(self.image, CLR_CRATE_BODY,
                         (0, 0, s, s), border_radius=5)
        pygame.draw.line(self.image, CLR_CRATE_STRIPE,
                         (s // 2, 2), (s // 2, s - 2), 3)
        pygame.draw.line(self.image, CLR_CRATE_STRIPE,
                         (2, s // 2), (s - 2, s // 2), 3)
        pygame.draw.circle(self.image, CLR_CRATE_ICON,
                           (s // 2, s // 2), 6)

    def update(self, **_):
        self.rect.y += int(self.speed)
        if self.rect.top > SCREEN_H:
            self.kill()
