# Gesture Shooter 🚀

A real-time, gesture-controlled space arcade game built with Python. This project bridges computer vision and game development, allowing players to pilot a spaceship and shoot down asteroids using only their hand movements via a webcam.

## 🎮 Features
* **Real-Time Hand Tracking:** Uses MediaPipe and OpenCV to track the user's index finger for precise 1:1 ship movement.
* **Gesture Controls:** Detects a "pinch" gesture (distance between thumb and index finger) to trigger shooting and navigate the UI menus.
* **Picture-in-Picture (PiP) Overlay:** Displays a live, mirrored webcam feed in the top corner of the screen for visual feedback.
* **State Machine Architecture:** Fully integrated `MENU`, `PLAYING`, `PAUSED`, and `GAMEOVER` states.
* **Dual-Input Support:** Menus can be navigated using either hand gestures or a standard computer mouse.

## 🛠️ Tech Stack
* **Python 3.x**
* **OpenCV:** For webcam video capture and image processing.
* **MediaPipe:** For high-performance, lightweight hand landmark detection.
* **Pygame:** For the 2D game engine, sprite rendering, collision detection, and audio mixing.

## 🚀 Installation & Setup
1. Clone the repository: `git clone https://github.com/yourusername/gesture-shooter.git`
2. Install dependencies: `pip install -r requirements.txt`
3. Run the game: `python main.py`
*(Note: On the first launch, the asset manager will automatically download the necessary open-source sprites and audio files).*

## 🕹️ How to Play
1. Step back so your hand is clearly visible in the webcam.
2. Move your **Index Finger** to guide the spaceship across the screen.
3. **Pinch** your thumb and index finger together to fire your lasers or click menu buttons.
