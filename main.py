import customtkinter as ctk
from pathlib import Path
import threading
import time
from datetime import datetime

try:
    from plyer import notification
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False

from sync_engine import SyncEngine


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class GBASyncApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("GBA Save Sync - PC ↔ ArkOS")
        self.geometry("780x620")
        self.minsize(700, 550)

        self.engine = SyncEngine(log_callback=self.log)
        self._monitor_thread = None
        self._stop_monitor = False

        self._build_ui()
        self._update_status()
        self.after(500, self._start_engine)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(16, 8))

        title = ctk.CTkLabel(header, text="GBA Save Sync", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(side="left")

        self.status_label = ctk.CTkLabel(header, text="● Starting...", font=ctk.CTkFont(size=13))
        self.status_label.pack(side="right")

        info_frame = ctk.CTkFrame(self)
        info_frame.pack(fill="x", padx=16, pady=8)

        ctk.CTkLabel(info_frame, text="PC (VBA-M):", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, sticky="w", padx=10, pady=4)
        self.pc_path_label = ctk.CTkLabel(info_frame, text=str(self.engine.get_pc_dir()), anchor="w")
        self.pc_path_label.grid(row=0, column=1, sticky="ew", padx=10, pady=4)

        ctk.CTkLabel(info_frame, text="MicroSD:", font=ctk.CTkFont(weight="bold")).grid(row=1, column=0, sticky="w", padx=10, pady=4)
        self.sd_path_label = ctk.CTkLabel(info_frame, text="Not detected", anchor="w")
        self.sd_path_label.grid(row=1, column=1, sticky="ew", padx=10, pady=4)

        info_frame.columnconfigure(1, weight=1)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=16, pady=8)

        self.btn_sync_auto = ctk.CTkButton(btn_frame, text="Sync Auto", command=self._sync_auto, width=140)
        self.btn_sync_auto.pack(side="left", padx=4)

        self.btn_pc_to_sd = ctk.CTkButton(btn_frame, text="PC → SD", command=self._sync_pc_to_sd, width=110)
        self.btn_pc_to_sd.pack(side="left", padx=4)

        self.btn_sd_to_pc = ctk.CTkButton(btn_frame, text="SD → PC", command=self._sync_sd_to_pc, width=110)
        self.btn_sd_to_pc.pack(side="left", padx=4)

        self.btn_refresh = ctk.CTkButton(btn_frame, text="Refresh status", command=self._update_status, width=130)
        self.btn_refresh.pack(side="right", padx=4)

        games_label = ctk.CTkLabel(self, text="Configured games", font=ctk.CTkFont(size=15, weight="bold"))
        games_label.pack(anchor="w", padx=20, pady=(12, 4))

        self.games_frame = ctk.CTkScrollableFrame(self, height=160)
        self.games_frame.pack(fill="x", padx=16, pady=4)
        self._populate_games()

        log_label = ctk.CTkLabel(self, text="Activity log", font=ctk.CTkFont(size=15, weight="bold"))
        log_label.pack(anchor="w", padx=20, pady=(12, 4))

        self.log_text = ctk.CTkTextbox(self, height=180, font=ctk.CTkFont(family="Consolas", size=12))
        self.log_text.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.log_text.configure(state="disabled")

    def _populate_games(self):
        for widget in self.games_frame.winfo_children():
            widget.destroy()

        for game in self.engine.get_games():
            row = ctk.CTkFrame(self.games_frame, fg_color=("gray90", "gray20"))
            row.pack(fill="x", pady=3, padx=4)

            name = ctk.CTkLabel(row, text=game["name"], anchor="w", font=ctk.CTkFont(size=13))
            name.pack(side="left", padx=10, pady=6)

            pc_exists = (self.engine.get_pc_dir() / game["pc_save"]).exists()
            sd_dir = self.engine.get_sd_dir()
            sd_exists = sd_dir and (sd_dir / game["sd_save"]).exists()

            status = []
            status.append("PC ✓" if pc_exists else "PC ✗")
            status.append("SD ✓" if sd_exists else "SD ✗")

            st_label = ctk.CTkLabel(row, text="  |  ".join(status), font=ctk.CTkFont(size=12))
            st_label.pack(side="right", padx=10)

    def log(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        full = f"[{timestamp}] {message}\n"

        def _append():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", full)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        self.after(0, _append)

        if HAS_PLYER and any(x in message for x in ["✓", "detected", "disconnected", "Error"]):
            try:
                notification.notify(
                    title="GBA Save Sync",
                    message=message,
                    app_name="GBA Sync",
                    timeout=3
                )
            except Exception:
                pass

    def _update_status(self):
        sd_dir = self.engine.get_sd_dir()
        if sd_dir:
            self.sd_path_label.configure(text=str(sd_dir), text_color="#3fb950")
            self.status_label.configure(text="● MicroSD connected", text_color="#3fb950")
        else:
            self.sd_path_label.configure(text="Not detected", text_color="#f85149")
            self.status_label.configure(text="● MicroSD disconnected", text_color="#f85149")

        self.pc_path_label.configure(text=str(self.engine.get_pc_dir()))
        self._populate_games()

    def _start_engine(self):
        self.engine.start_watching()
        self._stop_monitor = False
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
        self.log("Application ready. Keep this window open while playing.")

    def _monitor_loop(self):
        while not self._stop_monitor:
            self.engine.check_sd_connection()
            self.after(0, self._update_status)
            time.sleep(self.engine.config.get("check_interval_seconds", 2))

    def _sync_auto(self):
        self.log("Auto sync started...")
        threading.Thread(target=lambda: self.engine.sync_all("auto"), daemon=True).start()

    def _sync_pc_to_sd(self):
        self.log("Forcing PC → SD...")
        threading.Thread(target=lambda: self.engine.sync_all("pc_to_sd"), daemon=True).start()

    def _sync_sd_to_pc(self):
        self.log("Forcing SD → PC...")
        threading.Thread(target=lambda: self.engine.sync_all("sd_to_pc"), daemon=True).start()

    def on_closing(self):
        self._stop_monitor = True
        self.engine.stop_watching()
        self.destroy()


if __name__ == "__main__":
    app = GBASyncApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()