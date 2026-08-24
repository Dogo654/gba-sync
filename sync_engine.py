import json
import shutil
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable, List, Dict

import psutil
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


class SyncEngine:
    def __init__(self, config_path: str = "config.json", log_callback: Optional[Callable] = None):
        self.config_path = Path(config_path)
        self.log = log_callback or print
        self.config = self._load_config()
        self.observer: Optional[Observer] = None
        self.running = False
        self._last_sd_connected = False
        self._pc_watch_path: Optional[Path] = None
        self._sd_watch_path: Optional[Path] = None
        # Prevents infinite loops: files we just synced
        self._ignore_until: Dict[str, float] = {}
        self._ignore_seconds = 4.0  # immunity seconds after a copy

    def _load_config(self) -> dict:
        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_config(self):
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def get_pc_dir(self) -> Path:
        return Path(self.config["pc_rom_dir"])

    def get_sd_dir(self) -> Optional[Path]:
        configured = Path(self.config["sd_gba_dir"])
        if configured.exists():
            return configured

        marker = self.config.get("sd_detect_marker", "EASYROMS")
        for partition in psutil.disk_partitions(all=False):
            try:
                root = Path(partition.mountpoint)
                easyroms = root / marker
                if easyroms.exists() and easyroms.is_dir():
                    gba = easyroms / "gba"
                    if gba.exists():
                        self.config["sd_gba_dir"] = str(gba)
                        return gba
            except (PermissionError, OSError):
                continue
        return None

    def is_sd_connected(self) -> bool:
        return self.get_sd_dir() is not None

    def get_games(self) -> List[Dict]:
        return self.config.get("games", [])

    def _file_mtime(self, path: Path) -> float:
        try:
            return path.stat().st_mtime if path.exists() else 0.0
        except OSError:
            return 0.0

    def _copy_with_retry(self, src: Path, dst: Path, retries: int = 5) -> bool:
        for i in range(retries):
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                # Mark both files to ignore events for a few seconds
                now = time.time()
                self._ignore_until[str(src.resolve())] = now + self._ignore_seconds
                self._ignore_until[str(dst.resolve())] = now + self._ignore_seconds
                return True
            except (PermissionError, OSError) as e:
                if i == retries - 1:
                    self.log(f"Error copying {src.name}: {e}")
                    return False
                time.sleep(0.4)
        return False

    def _should_ignore(self, path: Path) -> bool:
        key = str(path.resolve())
        until = self._ignore_until.get(key, 0)
        if time.time() < until:
            return True
        if key in self._ignore_until:
            del self._ignore_until[key]
        return False

    def sync_game_pc_to_sd(self, game: dict) -> bool:
        pc_dir = self.get_pc_dir()
        sd_dir = self.get_sd_dir()
        if not sd_dir:
            self.log("MicroSD not connected.")
            return False

        pc_save = pc_dir / game["pc_save"]
        sd_save = sd_dir / game["sd_save"]

        if not pc_save.exists():
            self.log(f"Save not found on PC: {pc_save.name}")
            return False

        if self._copy_with_retry(pc_save, sd_save):
            self.log(f"✓ PC → SD: {game['name']}")
            return True
        return False

    def sync_game_sd_to_pc(self, game: dict) -> bool:
        pc_dir = self.get_pc_dir()
        sd_dir = self.get_sd_dir()
        if not sd_dir:
            self.log("MicroSD not connected.")
            return False

        pc_save = pc_dir / game["pc_save"]
        sd_save = sd_dir / game["sd_save"]

        if not sd_save.exists():
            self.log(f"Save not found on SD: {sd_save.name}")
            return False

        if self._copy_with_retry(sd_save, pc_save):
            self.log(f"✓ SD → PC: {game['name']}")
            return True
        return False

    def sync_all(self, direction: str = "auto") -> None:
        sd_dir = self.get_sd_dir()
        if not sd_dir and direction != "pc_to_sd":
            self.log("MicroSD not detected. Cannot sync.")
            return

        pc_dir = self.get_pc_dir()
        prefer_sd = self.config.get("prefer_sd_on_conflict", True)

        for game in self.get_games():
            pc_save = pc_dir / game["pc_save"]
            sd_save = (sd_dir / game["sd_save"]) if sd_dir else None

            pc_mtime = self._file_mtime(pc_save)
            sd_mtime = self._file_mtime(sd_save) if sd_save else 0.0

            if direction == "pc_to_sd":
                if pc_save.exists():
                    self.sync_game_pc_to_sd(game)
            elif direction == "sd_to_pc":
                if sd_save and sd_save.exists():
                    self.sync_game_sd_to_pc(game)
            else:
                if not pc_save.exists() and sd_save and sd_save.exists():
                    self.sync_game_sd_to_pc(game)
                elif pc_save.exists() and (not sd_save or not sd_save.exists()):
                    self.sync_game_pc_to_sd(game)
                elif pc_save.exists() and sd_save and sd_save.exists():
                    if abs(pc_mtime - sd_mtime) < 2:
                        continue
                    if sd_mtime > pc_mtime or (prefer_sd and abs(sd_mtime - pc_mtime) < 60):
                        self.sync_game_sd_to_pc(game)
                    else:
                        self.sync_game_pc_to_sd(game)

    def start_watching(self):
        if self.running:
            return
        self.running = True
        self.observer = Observer()
        handler = _SaveHandler(self)

        pc_dir = self.get_pc_dir()
        if pc_dir.exists():
            self._pc_watch_path = pc_dir
            self.observer.schedule(handler, str(pc_dir), recursive=False)
            self.log(f"Watching PC: {pc_dir}")

        sd_dir = self.get_sd_dir()
        if sd_dir:
            self._sd_watch_path = sd_dir
            self.observer.schedule(handler, str(sd_dir), recursive=False)
            self.log(f"Watching SD: {sd_dir}")
            self._last_sd_connected = True
        else:
            self.log("MicroSD not connected at startup.")

        self.observer.start()
        self.log("Sync engine started.")

    def stop_watching(self):
        self.running = False
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=3)
            self.observer = None
        self.log("Sync engine stopped.")

    def check_sd_connection(self):
        connected = self.is_sd_connected()
        if connected and not self._last_sd_connected:
            self.log("MicroSD detected.")
            if self.observer and self.running:
                sd_dir = self.get_sd_dir()
                if sd_dir and sd_dir != self._sd_watch_path:
                    handler = _SaveHandler(self)
                    self.observer.schedule(handler, str(sd_dir), recursive=False)
                    self._sd_watch_path = sd_dir
            if self.config.get("auto_sync_on_connect", True):
                self.log("Auto-syncing (prioritizing SD)...")
                self.sync_all(direction="sd_to_pc")
        elif not connected and self._last_sd_connected:
            self.log("MicroSD disconnected.")
            self._sd_watch_path = None
        self._last_sd_connected = connected


class _SaveHandler(FileSystemEventHandler):
    def __init__(self, engine: SyncEngine):
        self.engine = engine
        self._last_event = {}

    def on_modified(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path)

        # Ignore if we just synced this file (prevents infinite loop)
        if self.engine._should_ignore(path):
            return

        now = time.time()
        key = str(path)
        if key in self._last_event and now - self._last_event[key] < 1.5:
            return
        self._last_event[key] = now

        pc_dir = self.engine.get_pc_dir()
        sd_dir = self.engine.get_sd_dir()

        for game in self.engine.get_games():
            pc_save = pc_dir / game["pc_save"]
            if path.resolve() == pc_save.resolve() and sd_dir:
                time.sleep(0.7)
                if not self.engine._should_ignore(path):
                    self.engine.sync_game_pc_to_sd(game)
                return

            if sd_dir:
                sd_save = sd_dir / game["sd_save"]
                if path.resolve() == sd_save.resolve():
                    time.sleep(0.5)
                    if not self.engine._should_ignore(path):
                        self.engine.sync_game_sd_to_pc(game)
                    return