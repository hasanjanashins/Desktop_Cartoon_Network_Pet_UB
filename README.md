# Desktop_Cartoon_Network_Pet_UB (`Desktop-CartoonPet_CN`)

Animated transparent desktop buddies for **Linux** (plus cross-platform support for **macOS & Windows**) featuring **Doraemon**, **Shin Chan**, **Ninja Hattori**, **Chhota Bheem**, **Keymon Ache**, and **Mighty Raju**.

Summon your favorite cartoon buddies onto your desktop with **zero window frame, zero titlebar, zero square outline, and zero drop shadow**, complete with 3D front/back sprites, cel-shaded power animations, cursor-dodge reactions, and a dark-mode Control Panel UI.

---

## Included Characters & Signature Powers

| Character | Short Command | CLI Name | Signature Power Animation |
| :--- | :--- | :--- | :--- |
| **Doraemon** *(default)* | `doraemon` | `doraemon` | **Bamboo-Copter** (spinning rotor + 4D pocket sparkles) |
| **Shin Chan** | `shinchan` | `shinchan` | **Chocobi Boogie** (playful wiggle + Chocobi stars) |
| **Ninja Hattori** | `hattori` | `ninjahattori` | **Shuriken Storm** (spinning steel shurikens + cyan wind trails) |
| **Chhota Bheem** | `bheem` | `chhotabheem` | **Laddoo Power** (floating golden laddoos + power aura) |
| **Keymon Ache** | `keymon` | `keymonache` | **Toyland Magic** (blue schoolbag buddy + Toyland stars & orbs) |
| **Mighty Raju** | `raju` | `mightyraju` | **Mighty Watch Punch** (cyan watch ring + superhero impact star) |

---

## Installation & Quick Start — Linux (Recommended)

### 1. Clone the repository
```bash
git clone https://github.com/hasanjanashins/Desktop_Cartoon_Network_Pet_UB.git
cd Desktop_Cartoon_Network_Pet_UB
```

### 2. Install short commands & check dependencies
[`run_cartoons.sh`](./run_cartoons.sh) checks for Python 3 GTK3 + Cairo + Pillow bindings (and installs missing system packages on Debian/Ubuntu via `apt`), then installs short commands into `~/.local/bin`:

```bash
chmod +x run_cartoons.sh cartoon_pets.py
./run_cartoons.sh --install
source ~/.bashrc
```

*(On **Fedora**: `sudo dnf install python3-gobject python3-cairo gtk3 gdk-pixbuf2 python3-pillow xrandr`. On **Arch**: `sudo pacman -S python-gobject python-cairo gtk3 gdk-pixbuf2 python-pillow xorg-xrandr`.)*

### 3. Run the Cartoon Pets
```bash
# Summon all 6 cartoon buddies + Control Panel UI
pets

# Summon a single character
doraemon
shinchan
hattori
bheem
keymon
raju

# Stop all running Cartoon Pets
pets-stop
```

### Useful Options
```bash
# Floating sprites only (hide the Control Panel window)
pets --no-panel

# Enable interactive drag, double-click power, and right-click dismiss
pets --interactive

# Launch directly without installing symlinks
python3 cartoon_pets.py --all --detach
python3 cartoon_pets.py doraemon shinchan --detach
python3 cartoon_pets.py --stop
```

---

## Features

- **Pure Transparent Floating Overlays**:
  - Uses GTK3 32-bit RGBA visuals with click-through (`GDK_BACKEND=x11` automatically enabled on Wayland + XWayland sessions).
  - Always on top, hidden from Dock/taskbar/Alt+Tab, and never steals keyboard focus unless `--interactive` is enabled.
- **Dark-Mode Control Panel UI (`cartoon_pets.py`)**:
  - Toggle each of the 6 characters on/off individually, click **⚡ Power** to trigger their signature animation on demand, adjust movement speed (`0.5×`–`2.0×`), or toggle **Interactive Drag** live.
- **3D Front & Back Sprites (`assets/`)**:
  - Each character includes animated front (`<name>.gif`) and back (`<name>_back.gif`) pixel-art sprites that switch automatically and scale with perspective depth (`0.78×` near the top to `1.12×` near the bottom).
- **Cursor Proximity Dodge & Power Moves (`cartoon_vfx.py`)**:
  - Moving your cursor near a pet in click-through mode triggers its signature 4×-supersampled cartoon power animation before it darts away.
- **Independent State & Logs**:
  - PID files and logs are stored in `~/.local/state/cartoon-pets/` (`cartoon-pets.pid` and `cartoon-pets.log`).

---

## Alternative Cross-Platform Install (macOS & Windows)

This repository also includes cross-platform overlay scripts (`main.py`, `mac_overlay.py`, `win_overlay.py`) via [`install.sh`](./install.sh) (macOS/Linux) and [`install-windows.ps1`](./install-windows.ps1) / [`install-windows.bat`](./install-windows.bat) (Windows 10/11).

### macOS
```bash
git clone https://github.com/hasanjanashins/Desktop_Cartoon_Network_Pet_UB.git
cd Desktop_Cartoon_Network_Pet_UB
chmod +x install.sh
./install.sh
source ~/.zshrc

spawn-all
stop-all
```

### Windows 10 / 11
```powershell
git clone https://github.com/hasanjanashins/Desktop_Cartoon_Network_Pet_UB.git
cd Desktop_Cartoon_Network_Pet_UB
powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
```
*(Or double-click `install-windows.bat`.)* Then open a **new** PowerShell or Command Prompt window and run:
```powershell
spawn-doraemon
spawn-shinchan
spawn-ninjahattori
spawn-chhotabheem
spawn-keymonache
spawn-mightyraju
spawn-all
stop-all
```

---

## Uninstall

### Remove `run_cartoons.sh` short commands (Linux)
```bash
./run_cartoons.sh --uninstall
```

### Remove `install.sh` / `install-windows.ps1` installation
```bash
# Linux / macOS
./install.sh --uninstall
```
```powershell
# Windows PowerShell
powershell -ExecutionPolicy Bypass -File .\install-windows.ps1 -Uninstall
```

---

## Project Structure

```text
Desktop_Cartoon_Network_Pet_UB/
├── cartoon_pets.py           # Standalone multi-pet GTK3 engine, Control Panel UI & short-command CLI
├── cartoon_vfx.py            # 6-character registry, 4x-supersampled cartoon power VFX & compositing
├── run_cartoons.sh           # Linux dependency checker & short-command installer (pets, doraemon, etc.)
├── main.py                   # Alternative cross-platform single-pet launcher (Linux/macOS/Windows)
├── mac_overlay.py            # Native macOS AppKit/Cocoa transparent overlay backend
├── win_overlay.py            # Native Windows Win32 layered-window transparent overlay backend
├── pet_animations.py         # BehaviorDirector & cel-shaded animation routines for main.py
├── pet_config.py             # JSON configuration defaults & validation for main.py
├── activity_monitor.py       # Keyboard/mouse idle monitor & 5cm border mode for main.py
├── x11_overlay.py            # Linux X11/XWayland click-through helper for main.py
├── install.sh                # Cross-platform Linux & macOS installer for main.py
├── install-windows.ps1       # Windows 10/11 PowerShell installer for main.py
├── install-windows.bat       # Windows Command Prompt installer wrapper
├── config.example.json       # Example JSON configuration
├── requirements.txt          # Linux Python dependencies
├── requirements-macos.txt    # macOS Python dependencies
├── requirements-windows.txt  # Windows Python dependencies
├── tests/                    # Unit tests (132 tests)
└── assets/                   # Animated front & back pixel-art GIFs for all 6 cartoon buddies
```
