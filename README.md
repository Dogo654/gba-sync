# GBA Save Sync

**Automatically sync Game Boy Advance save files between your PC emulator and an ArkOS handheld.**

Play on your computer with VisualBoyAdvance-M (or similar), then continue on your Anbernic / R36S / PowKiddy device running ArkOS — and vice versa — without manually copying files.

---

## Features

- Bidirectional sync of GBA battery saves (`.sav` ↔ `.srm`)
- Automatic detection of the microSD card (EASYROMS partition)
- File watcher: syncs as soon as you save and close the emulator
- Simple dark GUI with status and activity log
- Manual sync buttons (PC → SD / SD → PC / Auto)
- Multi-game support
- Prevents infinite sync loops
- System notifications (optional)

---

## Requirements

- Windows 10/11 (primary target)
- Python 3.9+
- VisualBoyAdvance-M (or any emulator that uses `.sav` files next to the ROM)
- Handheld running **ArkOS** (or similar firmware that stores GBA saves as `.srm` in the `gba` folder)

---

## Installation

1. Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/gba-sync.git
cd gba-sync
```

2. Create a virtual environment and install dependencies:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

3. Configure your paths (see next section).

4. Run the application:

```bash
python main.py
```

Or double-click `Start GBA Sync.bat` after creating it (see below).

---

## Configuration

Copy the example config and edit it:

```bash
copy config.example.json config.json
```

Open `config.json` and change these values:

| Key | Description | Example |
|-----|-------------|---------|
| `pc_rom_dir` | Folder where your ROMs and `.sav` files are located (usually the VBA-M folder) | `C:\\Emulators\\VBA-M` |
| `sd_gba_dir` | Full path to the `gba` folder on the microSD when connected | `F:\\gba` |
| `sd_detect_marker` | Name of the volume/partition to auto-detect (usually `EASYROMS`) | `EASYROMS` |
| `games` | List of games to sync | See below |

### Adding games

Each game entry needs three fields:

```json
{
  "name": "Display name (shown in the GUI)",
  "pc_save": "Exact filename of the .sav file on PC",
  "sd_save": "Exact filename of the .srm file on the SD card"
}
```

**Important:** The filenames must match **exactly** (including spaces, parentheses, accents, etc.).

Example for Pokémon ROMs:

```json
"games": [
  {
    "name": "Pokemon - Emerald Version",
    "pc_save": "Pokemon - Emerald Version.sav",
    "sd_save": "Pokemon - Emerald Version.srm"
  }
]
```

### Finding the correct SD path

1. Insert your microSD into the PC.
2. Open File Explorer.
3. Look for the partition named **EASYROMS** (it may appear as `EASYROMS (F:)`, `EASYROMS (E:)`, etc.).
4. Inside it you should see a folder called `gba`.
5. The full path is usually `F:\gba` or `E:\gba` (note: **not** `F:\EASYROMS\gba`).

If the drive letter changes, the program will try to auto-detect it using the `sd_detect_marker`.

---

## Usage

1. Launch the program and leave the window open.
2. **Playing on PC:**
   - Open the game in VBA-M.
   - Save **in-game** (not only a save state).
   - Close the emulator.
   - The tool will automatically copy the `.sav` to the microSD as `.srm`.
3. Safely eject the microSD and insert it into your handheld.
4. Play and save on the console.
5. Put the microSD back into the PC — the tool detects it and brings the save back to the PC.

### Buttons

| Button | Action |
|--------|--------|
| **Sync Auto** | Compare modification times and keep the newest version |
| **PC → SD** | Force copy all configured saves from PC to microSD |
| **SD → PC** | Force copy all configured saves from microSD to PC |
| **Refresh** | Re-check microSD connection and file status |

---

## Creating a desktop shortcut (optional)

Create a file named `Start GBA Sync.bat` in the project folder with this content:

```bat
@echo off
cd /d "%~dp0"
call venv\Scripts\activate
python main.py
```

Then right-click → **Send to → Desktop (create shortcut)**.

---

## How it works

- **PC side (VBA-M):** Battery saves are stored as `.sav` next to the ROM by default.
- **ArkOS side:** GBA saves are stored as `.srm` inside the `gba` folder on the EASYROMS partition.
- The tool watches both locations. When a save file changes, it copies and renames it to the other side.
- A short cooldown prevents infinite sync loops.

---

## Troubleshooting

**MicroSD not detected**
- Make sure the EASYROMS partition is visible in File Explorer.
- Check that `sd_gba_dir` points to the `gba` folder (e.g. `F:\gba`).
- Try the **Refresh** button.

**Saves not appearing in the game**
- Filenames must match exactly (case, spaces, accents).
- Make sure you saved **in-game**, not only a save state (`.sgm`).
- On ArkOS, confirm the core is mGBA (default).

**Infinite sync messages**
- This should no longer happen in the current version. If it does, close the program and reopen it.

---

## License

MIT License – feel free to use, modify and share.

---

## Credits

Made for the retro handheld community.  
Tested with VisualBoyAdvance-M + ArkOS on Anbernic / R36S style devices.
