"""
main.py – Gesture Shooter: state-machine game loop with interactive
dual-input menu (Mouse + Gesture), PiP camera overlay, audio, static
space background, visible tracking cursor, and persistent high scores.

Run:  python main.py          (assets auto-downloaded on first launch)
Quit: ESC or close the window
"""

import sys
import os
import json
import random
import cv2
import numpy as np
import pygame

# ---- asset bootstrap (BEFORE pygame.init) ------------------------- #
import asset_manager
asset_manager.download_missing_assets()

from vision import HandTracker
from sprites import (
    Player, Laser, Asteroid, Crate,
    SCREEN_W, SCREEN_H, POWERUP_DURATION_MS,
)

# ------------------------------------------------------------------ #
#  Constants                                                         #
# ------------------------------------------------------------------ #
FPS = 60
FONT_NAME = None

# Colours
HUD_COLOUR      = (0, 255, 180)
GAMEOVER_COLOUR  = (255, 60, 60)
SUB_COLOUR       = (180, 180, 200)
POWERUP_HUD      = (255, 80, 255)
MENU_TITLE_CLR   = (0, 220, 255)
PAUSE_CLR        = (255, 220, 80)
HIGHSCORE_CLR    = (255, 215, 0)

# Button styling
BTN_NORMAL    = (20, 30, 70)
BTN_HOVER     = (50, 70, 150)
BTN_BORDER    = (0, 200, 255)
BTN_HOVER_BDR = (100, 255, 255)
BTN_TEXT_CLR  = (255, 255, 255)
BTN_W, BTN_H  = 280, 54
BTN_GAP       = 22

# Timers
ASTEROID_SPAWN_EVENT = pygame.USEREVENT + 1
ASTEROID_SPAWN_MS    = 800
CRATE_SPAWN_EVENT    = pygame.USEREVENT + 2
CRATE_SPAWN_MS       = 8000

# Screen shake
SCREEN_SHAKE_FRAMES    = 10
SCREEN_SHAKE_INTENSITY = 8

# PiP camera overlay
PIP_W, PIP_H = 160, 120
PIP_X = SCREEN_W - PIP_W - 10       # top-right corner
PIP_Y = 10

# Game states
STATE_MENU       = "MENU"
STATE_PLAYING    = "PLAYING"
STATE_PAUSED     = "PAUSED"
STATE_GAMEOVER   = "GAMEOVER"
STATE_DISPLAY_HI = "DISPLAY_HISCORE"

# High-score file
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
HIGHSCORE_FILE = os.path.join(_SCRIPT_DIR, "highscore.json")


# ------------------------------------------------------------------ #
#  High-score persistence                                            #
# ------------------------------------------------------------------ #
def _load_highscore() -> int:
    try:
        with open(HIGHSCORE_FILE, "r") as f:
            return int(json.load(f).get("high_score", 0))
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        return 0


def _save_highscore(score: int) -> None:
    with open(HIGHSCORE_FILE, "w") as f:
        json.dump({"high_score": score}, f)


# ------------------------------------------------------------------ #
#  Helpers                                                           #
# ------------------------------------------------------------------ #
def _bgr_frame_to_pip(bgr_frame):
    """Convert a raw BGR OpenCV frame into a 160×120 PiP Pygame surface."""
    rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
    rgb = cv2.flip(rgb, 1)                              # mirror
    rgb = cv2.resize(rgb, (PIP_W, PIP_H))
    transposed = np.transpose(rgb, (1, 0, 2))           # (W, H, 3)
    return pygame.surfarray.make_surface(transposed)


def _rgb_frame_to_pip(rgb_frame):
    """Like _bgr_frame_to_pip but input is already RGB (from vision.py).

    vision.py already flips horizontally, so no extra flip needed.
    """
    small = cv2.resize(rgb_frame, (PIP_W, PIP_H))
    transposed = np.transpose(small, (1, 0, 2))
    return pygame.surfarray.make_surface(transposed)


def _try_load_sound(filename: str):
    path = asset_manager.asset_path(filename)
    try:
        return pygame.mixer.Sound(path)
    except Exception:
        return None


def _load_space_bg():
    """Load space_background.png with ``.convert()`` scaled to window."""
    path = asset_manager.asset_path("space_background.png")
    try:
        img = pygame.image.load(path).convert()
        return pygame.transform.scale(img, (SCREEN_W, SCREEN_H))
    except Exception:
        # Procedural fallback: dark void with random stars
        surf = pygame.Surface((SCREEN_W, SCREEN_H))
        surf.fill((6, 6, 18))
        for _ in range(220):
            x, y = random.randint(0, SCREEN_W), random.randint(0, SCREEN_H)
            c = random.randint(150, 255)
            r = random.choice([1, 1, 2])
            pygame.draw.circle(surf, (c, c, c), (x, y), r)
        return surf


# ------------------------------------------------------------------ #
#  Menu button                                                       #
# ------------------------------------------------------------------ #
class _Button:
    """Rectangle-based UI button with hover / active colour states."""

    def __init__(self, text: str, cx: int, cy: int, font):
        self.text = text
        self.rect = pygame.Rect(0, 0, BTN_W, BTN_H)
        self.rect.center = (cx, cy)
        self._font = font
        self.hovered = False

    def draw(self, surface):
        fill = BTN_HOVER if self.hovered else BTN_NORMAL
        border = BTN_HOVER_BDR if self.hovered else BTN_BORDER
        # Filled background
        pygame.draw.rect(surface, fill, self.rect, border_radius=10)
        # Border (thicker when hovered)
        pygame.draw.rect(surface, border, self.rect,
                         width=3 if self.hovered else 2, border_radius=10)
        # Label
        txt = self._font.render(self.text, True, BTN_TEXT_CLR)
        surface.blit(txt, txt.get_rect(center=self.rect.center))

    def contains(self, px: int, py: int) -> bool:
        return self.rect.collidepoint(px, py)


# ------------------------------------------------------------------ #
#  Main                                                              #
# ------------------------------------------------------------------ #
def main():
    pygame.init()
    pygame.mixer.init()

    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Gesture Shooter")
    clock = pygame.time.Clock()

    # Fonts
    font_title = pygame.font.SysFont(FONT_NAME, 64, bold=True)
    font_big   = pygame.font.SysFont(FONT_NAME, 56, bold=True)
    font_med   = pygame.font.SysFont(FONT_NAME, 28)
    font_sm    = pygame.font.SysFont(FONT_NAME, 22)
    font_btn   = pygame.font.SysFont(FONT_NAME, 26, bold=True)

    # ---- static background ---------------------------------------- #
    space_bg = _load_space_bg()

    # ---- audio ----------------------------------------------------- #
    bg_music_path = asset_manager.asset_path("bg_music.mp3")
    if os.path.isfile(bg_music_path):
        try:
            pygame.mixer.music.load(bg_music_path)
            pygame.mixer.music.set_volume(0.4)
            pygame.mixer.music.play(-1)
        except Exception:
            pass

    snd_laser     = _try_load_sound("laser.wav")
    snd_explosion = _try_load_sound("explosion.wav")

    # ---- vision ---------------------------------------------------- #
    tracker = HandTracker()

    # ---- high score ------------------------------------------------ #
    high_score = _load_highscore()

    # ---- menu buttons ---------------------------------------------- #
    cx = SCREEN_W // 2
    by = SCREEN_H // 2 + 10
    btn_new  = _Button("New Game",      cx, by,                          font_btn)
    btn_hi   = _Button("Highest Score", cx, by + BTN_H + BTN_GAP,        font_btn)
    btn_quit = _Button("Quit Game",     cx, by + 2 * (BTN_H + BTN_GAP), font_btn)
    menu_buttons = [btn_new, btn_hi, btn_quit]

    # ---- game state items ------------------------------------------ #
    player = Player()
    all_sprites = pygame.sprite.Group(player)
    lasers    = pygame.sprite.Group()
    asteroids = pygame.sprite.Group()
    crates    = pygame.sprite.Group()
    score = 0
    shake_remaining = 0

    pygame.time.set_timer(ASTEROID_SPAWN_EVENT, ASTEROID_SPAWN_MS)
    pygame.time.set_timer(CRATE_SPAWN_EVENT, CRATE_SPAWN_MS)

    state = STATE_MENU
    _prev_shooting = False

    # ================================================================ #
    #  GAME LOOP                                                       #
    # ================================================================ #
    running = True
    while running:
        mouse_clicked = False

        # ---- events ------------------------------------------------ #
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1: # Left click
                    mouse_clicked = True

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state == STATE_PAUSED:
                        state = STATE_PLAYING
                    else:
                        running = False
                elif event.key == pygame.K_p and state in (
                        STATE_PLAYING, STATE_PAUSED):
                    state = (STATE_PAUSED if state == STATE_PLAYING
                             else STATE_PLAYING)

            elif event.type == ASTEROID_SPAWN_EVENT and state == STATE_PLAYING:
                a = Asteroid()
                asteroids.add(a)
                all_sprites.add(a)

            elif event.type == CRATE_SPAWN_EVENT and state == STATE_PLAYING:
                c = Crate()
                crates.add(c)
                all_sprites.add(c)

        # ---- vision & generic inputs ------------------------------- #
        frame_rgb, nx, ny, is_shooting = tracker.get_latest_data()

        # Edge-detect pinch (rising edge only)
        pinch_triggered = is_shooting and not _prev_shooting
        _prev_shooting = is_shooting

        # Finger position perfectly scaled to Pygame logic screen
        target_x = nx * SCREEN_W if nx is not None else -1
        target_y = ny * SCREEN_H if ny is not None else -1

        # Standard mouse input
        mouse_x, mouse_y = pygame.mouse.get_pos()

        # ============================================================ #
        #  STATE: MENU                                                 #
        # ============================================================ #
        if state == STATE_MENU:
            for btn in menu_buttons:
                hand_hovering = btn.rect.collidepoint(target_x, target_y)
                mouse_hovering = btn.rect.collidepoint(mouse_x, mouse_y)
                btn.hovered = hand_hovering or mouse_hovering

                # Strict click/pinch activation
                if btn.hovered and (is_shooting or mouse_clicked):
                    if btn == btn_new:
                        score = 0
                        asteroids.empty()
                        lasers.empty()
                        crates.empty()
                        
                        all_sprites.empty()
                        all_sprites.add(player)
                        
                        player.rect.center = (SCREEN_W // 2, SCREEN_H // 2)
                        player._fx, player._fy = float(player.rect.centerx), float(player.rect.centery)
                        shake_remaining = 0
                        state = STATE_PLAYING
                    elif btn == btn_hi:
                        high_score = _load_highscore()
                        state = STATE_DISPLAY_HI
                    elif btn == btn_quit:
                        running = False

        # ============================================================ #
        #  STATE: DISPLAY_HISCORE                                      #
        # ============================================================ #
        elif state == STATE_DISPLAY_HI:
            # Revert to Menu on pinch OR any mouse click
            if pinch_triggered or mouse_clicked:
                state = STATE_MENU

        # ============================================================ #
        #  STATE: PLAYING                                              #
        # ============================================================ #
        elif state == STATE_PLAYING:
            player.update(nx, ny)

            if is_shooting:
                new_lasers = player.shoot()
                if new_lasers and snd_laser:
                    snd_laser.play()
                for lsr in new_lasers:
                    lasers.add(lsr)
                    all_sprites.add(lsr)

            lasers.update()
            asteroids.update()
            crates.update()

            # Laser -> Asteroid
            hits = pygame.sprite.groupcollide(
                lasers, asteroids, True, True)
            if hits:
                score += len(hits)
                if snd_explosion:
                    snd_explosion.play()

            # Laser -> Crate (power-up)
            if pygame.sprite.groupcollide(lasers, crates, True, True):
                player.activate_powerup()

            # Asteroid -> Player
            if pygame.sprite.spritecollideany(player, asteroids):
                shake_remaining = SCREEN_SHAKE_FRAMES
                if snd_explosion:
                    snd_explosion.play()
                if score > high_score:
                    high_score = score
                    _save_highscore(high_score)
                state = STATE_GAMEOVER

        # ============================================================ #
        #  STATE: PAUSED                                               #
        # ============================================================ #
        elif state == STATE_PAUSED:
            pass  # sprites frozen

        # ============================================================ #
        #  STATE: GAMEOVER                                             #
        # ============================================================ #
        elif state == STATE_GAMEOVER:
            if pinch_triggered or mouse_clicked:
                state = STATE_MENU

        # ============================================================ #
        #  DRAWING                                                     #
        # ============================================================ #

        # 1) Static space background (bottom layer, every frame)
        render = space_bg.copy()

        # 2) Game sprites
        if state in (STATE_PLAYING, STATE_PAUSED, STATE_GAMEOVER):
            all_sprites.draw(render)

        # 3) HUD
        if state in (STATE_PLAYING, STATE_PAUSED):
            render.blit(font_med.render(
                f"Score: {score}", True, HUD_COLOUR), (16, 12))

            if player.powered_up:
                rem = max(0, player._powerup_end - pygame.time.get_ticks())
                render.blit(font_sm.render(
                    f"POWER-UP  {rem / 1000:.1f}s", True, POWERUP_HUD),
                    (16, 46))

            if nx is None:
                render.blit(font_sm.render(
                    "No hand detected", True, (255, 100, 100)),
                    (16, SCREEN_H - 34))
            else:
                txt = "FIRING" if is_shooting else "Tracking"
                clr = (255, 200, 0) if is_shooting else (100, 255, 100)
                render.blit(font_sm.render(txt, True, clr),
                            (16, SCREEN_H - 34))

        # ---- state overlays ---------------------------------------- #
        if state == STATE_MENU:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 180))
            render.blit(ov, (0, 0))

            t = font_title.render("GESTURE SHOOTER", True, MENU_TITLE_CLR)
            render.blit(t, t.get_rect(
                center=(cx, SCREEN_H // 2 - 80)))

            for btn in menu_buttons:
                btn.draw(render)

        elif state == STATE_DISPLAY_HI:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 200))
            render.blit(ov, (0, 0))

            render.blit(
                font_big.render("HIGHEST SCORE", True, HIGHSCORE_CLR),
                font_big.render("HIGHEST SCORE", True, HIGHSCORE_CLR)
                    .get_rect(center=(cx, SCREEN_H // 2 - 50)))

            sc = font_title.render(str(high_score), True, (255, 255, 255))
            render.blit(sc, sc.get_rect(
                center=(cx, SCREEN_H // 2 + 30)))

            render.blit(
                font_sm.render("Pinch or click mouse to go back",
                               True, SUB_COLOUR),
                font_sm.render("Pinch or click mouse to go back",
                               True, SUB_COLOUR)
                    .get_rect(center=(cx, SCREEN_H // 2 + 100)))

        elif state == STATE_PAUSED:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 140))
            render.blit(ov, (0, 0))

            t = font_big.render("PAUSED", True, PAUSE_CLR)
            render.blit(t, t.get_rect(
                center=(cx, SCREEN_H // 2 - 20)))
            t2 = font_sm.render(
                "Press P to Continue  |  ESC to Quit", True, SUB_COLOUR)
            render.blit(t2, t2.get_rect(
                center=(cx, SCREEN_H // 2 + 30)))

        elif state == STATE_GAMEOVER:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 160))
            render.blit(ov, (0, 0))

            t = font_big.render("GAME OVER", True, GAMEOVER_COLOUR)
            render.blit(t, t.get_rect(
                center=(cx, SCREEN_H // 2 - 50)))

            render.blit(
                font_med.render(f"Score: {score}", True, SUB_COLOUR),
                font_med.render(f"Score: {score}", True, SUB_COLOUR)
                    .get_rect(center=(cx, SCREEN_H // 2)))

            render.blit(
                font_med.render(f"High Score: {high_score}",
                                True, HIGHSCORE_CLR),
                font_med.render(f"High Score: {high_score}",
                                True, HIGHSCORE_CLR)
                    .get_rect(center=(cx, SCREEN_H // 2 + 35)))

            render.blit(
                font_sm.render("Pinch or click mouse to return to Menu",
                               True, SUB_COLOUR),
                font_sm.render("Pinch or click mouse to return to Menu",
                               True, SUB_COLOUR)
                    .get_rect(center=(cx, SCREEN_H // 2 + 80)))

        # ---- Tracking Cursor (MENU and PLAYING states) ------------ #
        if state in (STATE_MENU, STATE_PLAYING) and target_x >= 0:
            pygame.draw.circle(render, (0, 255, 255),
                               (int(target_x), int(target_y)), 8)

        # ---- PiP camera overlay (MENU + PLAYING + HISCORE) -------- #
        if frame_rgb is not None and state in (
                STATE_MENU, STATE_PLAYING, STATE_DISPLAY_HI):
            pip = _rgb_frame_to_pip(frame_rgb)
            pygame.draw.rect(render, (0, 200, 255),
                             (PIP_X - 2, PIP_Y - 2,
                              PIP_W + 4, PIP_H + 4),
                             width=2, border_radius=4)
            render.blit(pip, (PIP_X, PIP_Y))

        # ---- screen shake ------------------------------------------ #
        if shake_remaining > 0:
            dx = random.randint(-SCREEN_SHAKE_INTENSITY,
                                SCREEN_SHAKE_INTENSITY)
            dy = random.randint(-SCREEN_SHAKE_INTENSITY,
                                SCREEN_SHAKE_INTENSITY)
            screen.fill((0, 0, 0))
            screen.blit(render, (dx, dy))
            shake_remaining -= 1
        else:
            screen.blit(render, (0, 0))

        pygame.display.flip()
        clock.tick(FPS)

    # ---- cleanup --------------------------------------------------- #
    tracker.release()
    pygame.mixer.quit()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()