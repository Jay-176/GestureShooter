"""
vision.py – Hand-tracking engine using OpenCV + MediaPipe.

Camera capture and MediaPipe processing run on a **background thread** so
the game loop is never blocked waiting for a frame.  The main thread calls
``get_latest_data()`` to instantly retrieve the most recent results.
"""

import math
import threading
import cv2
import mediapipe as mp


class HandTracker:
    """Threaded hand-tracker that delivers the latest data without blocking."""

    def __init__(self, camera_index: int = 0, min_detection_conf: float = 0.7,
                 min_tracking_conf: float = 0.7, pinch_threshold: float = 0.05):
        # MediaPipe setup
        self._mp_hands = mp.solutions.hands
        self._hands = self._mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=min_detection_conf,
            min_tracking_confidence=min_tracking_conf,
        )

        # OpenCV webcam
        self._cap = cv2.VideoCapture(camera_index)
        self._pinch_threshold = pinch_threshold

        # Shared state (protected by a lock)
        self._lock = threading.Lock()
        self._latest_frame = None   # RGB numpy array
        self._latest_x = None       # normalised 0-1
        self._latest_y = None
        self._latest_shooting = False

        # Background thread
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ #
    #  Background capture loop                                            #
    # ------------------------------------------------------------------ #
    def _capture_loop(self):
        """Continuously grab frames and process hands until stopped."""
        INDEX_TIP = 8
        THUMB_TIP = 4

        while self._running:
            success, frame = self._cap.read()
            if not success:
                continue

            # Mirror for natural feel
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self._hands.process(rgb)

            nx, ny, shooting = None, None, False

            if results.multi_hand_landmarks:
                lm = results.multi_hand_landmarks[0].landmark
                ix, iy = lm[INDEX_TIP].x, lm[INDEX_TIP].y
                tx, ty = lm[THUMB_TIP].x, lm[THUMB_TIP].y
                distance = math.hypot(ix - tx, iy - ty)
                nx, ny = ix, iy
                shooting = distance < self._pinch_threshold

            with self._lock:
                self._latest_frame = rgb
                self._latest_x = nx
                self._latest_y = ny
                self._latest_shooting = shooting

    # ------------------------------------------------------------------ #
    #  Public API (called from the main / game-loop thread)               #
    # ------------------------------------------------------------------ #
    def get_latest_data(self):
        """Return the most recent (frame_rgb, norm_x, norm_y, is_shooting).

        This call is **non-blocking** — it simply reads the latest values
        produced by the background thread.

        Returns (None, None, None, False) before the first frame is ready.
        """
        with self._lock:
            return (
                self._latest_frame,
                self._latest_x,
                self._latest_y,
                self._latest_shooting,
            )

    def release(self):
        """Stop the background thread and release camera resources."""
        self._running = False
        self._thread.join(timeout=2.0)
        if self._cap.isOpened():
            self._cap.release()
        cv2.destroyAllWindows()
