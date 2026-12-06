#!/usr/bin/env python3
"""Optional zero-dependency Tkinter GUI for the LocAchievs Fake Game Test Kit.

Features clickable achievement toggles with real PNG icons (color vs grayscale),
playtime controls, one-click watcher test scenarios, live watch_status.json &
watch.log monitoring, .pause / .stop controls, and pipeline verification.
"""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext
except ImportError as exc:
    print(f"Tkinter is not available in this Python environment: {exc}")
    print("Use the CLI instead:  python ach_modifier.py")
    raise SystemExit(1)

from gse_core import (
    CONFIG_PATH,
    apply_toggle_txt,
    count_earned,
    entry_mode,
    export_toggle_txt,
    format_ts,
    is_achievement_earned,
    is_hidden,
    load_config,
    load_playtime,
    load_progress,
    load_schema,
    localized_text,
    mutate_icon_swap,
    mutate_schema_touch,
    read_watcher_summary,
    resolve_paths,
    restore_backups,
    save_config,
    save_playtime,
    save_progress,
    tail_watch_log,
    toggle_schema_localized,
    verify_pipeline,
    write_text_atomic,
)

# Dark palette matching Chronos Sandbox cover art
BG = "#0d1320"
PANEL = "#141d2f"
ROW_BG = "#182338"
ROW_ON = "#15303d"
BORDER = "#24344f"
FG = "#eaf2ff"
FG_DIM = "#8ca1bf"
CYAN = "#38e1f5"
GOLD = "#fcc44e"
GREEN = "#34d48c"
RED = "#eb445c"
PURPLE = "#c77dff"


class ModifierGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cfg = load_config()
        self.paths = resolve_paths(self.cfg)
        self.schema = load_schema(self.paths)
        self.progress = load_progress(self.paths, self.schema)
        self.icon_cache: dict[str, tk.PhotoImage] = {}
        self.row_widgets: dict[str, dict[str, tk.Widget | tk.BooleanVar]] = {}
        self.drip_job: str | None = None
        self.drip_queue: list[str] = []

        self.root.title(f"LocAchievs Modifier — {self.paths.game_name} ({self.paths.appid})")
        self.root.geometry("1040x730")
        self.root.minsize(900, 620)
        self.root.configure(bg=BG)

        self._load_icons()
        self._build_ui()
        self.refresh_achievements()
        self._poll_watcher()

    def _load_icons(self) -> None:
        self.icon_cache.clear()
        for item in self.schema:
            for field in ("icon", "icongray"):
                rel = str(item.get(field, ""))
                if not rel or rel in self.icon_cache:
                    continue
                p = self.paths.steam_settings_dir / rel
                if p.exists():
                    try:
                        img = tk.PhotoImage(file=str(p))
                        # 128x128 -> 32x32 using pure Tk stdlib subsample
                        w = img.width()
                        if w >= 120:
                            img = img.subsample(4, 4)
                        elif w >= 60:
                            img = img.subsample(2, 2)
                        self.icon_cache[rel] = img
                    except tk.TclError:
                        pass

    def _btn(self, parent: tk.Widget, text: str, cmd, *, bg: str = "#1f2e47", fg: str = FG, pad_x: int = 10) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=cmd,
            bg=bg,
            fg=fg,
            activebackground="#2c4163",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=pad_x,
            pady=5,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )

    def _build_ui(self) -> None:
        # Top Header
        header = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        header.pack(fill="x", padx=12, pady=(12, 8))

        left_h = tk.Frame(header, bg=PANEL)
        left_h.pack(side="left", padx=14, pady=10)
        tk.Label(
            left_h,
            text=f"{self.paths.game_name.upper()}  •  APPID {self.paths.appid}",
            bg=PANEL,
            fg=CYAN,
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        self.lbl_path = tk.Label(
            left_h,
            text=f"GSE Target: {self.paths.gse_achievements_path}",
            bg=PANEL,
            fg=FG_DIM,
            font=("Consolas", 8),
        )
        self.lbl_path.pack(anchor="w", pady=(2, 0))

        right_h = tk.Frame(header, bg=PANEL)
        right_h.pack(side="right", padx=14, pady=10)
        self.lbl_prog = tk.Label(
            right_h,
            text="0 / 12  (0.0%)",
            bg=PANEL,
            fg=GOLD,
            font=("Segoe UI", 12, "bold"),
        )
        self.lbl_prog.pack(anchor="e")
        self.prog_canvas = tk.Canvas(right_h, width=220, height=10, bg="#0b101b", highlightthickness=0)
        self.prog_canvas.pack(anchor="e", pady=(4, 0))

        # Action toolbar
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=12, pady=(0, 8))
        self._btn(bar, "Unlock Next", lambda: self._unlock_next(False), bg="#155e4c", fg="#d9fff0").pack(side="left", padx=(0, 5))
        self._btn(bar, "Unlock Random", lambda: self._unlock_next(True), bg="#1c4a6b").pack(side="left", padx=(0, 5))
        self._btn(bar, "Unlock All", self._unlock_all, bg="#204f3f").pack(side="left", padx=(0, 5))
        self._btn(bar, "Lock All (GSE)", self._lock_all, bg="#5a2631").pack(side="left", padx=(0, 12))

        self._btn(bar, "Apply .txt", self._apply_txt).pack(side="left", padx=(0, 5))
        self._btn(bar, "Open .txt", self._open_txt).pack(side="left", padx=(0, 5))
        self._btn(bar, "Reload", self.refresh_achievements).pack(side="left", padx=(0, 12))

        # Playtime inline control
        pt_frame = tk.Frame(bar, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        pt_frame.pack(side="right")
        tk.Label(pt_frame, text="Playtime:", bg=PANEL, fg=FG_DIM, font=("Segoe UI", 9)).pack(side="left", padx=(8, 4))
        self.pt_var = tk.StringVar(value=str(load_playtime(self.paths)))
        tk.Entry(
            pt_frame,
            textvariable=self.pt_var,
            width=7,
            bg="#0b101b",
            fg=FG,
            insertbackground=CYAN,
            relief="flat",
            font=("Consolas", 9),
            justify="right",
        ).pack(side="left", padx=2, pady=4)
        self._btn(pt_frame, "Set", self._set_playtime, pad_x=7).pack(side="left", padx=2, pady=2)
        self._btn(pt_frame, "+15", lambda: self._bump_playtime(15), pad_x=6).pack(side="left", padx=(0, 4), pady=2)

        # Main split area: Left achievements list, Right scenarios & live watcher panel
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        # Left panel (scrollable achievements)
        left_wrap = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        left_wrap.pack(side="left", fill="both", expand=True, padx=(0, 8))

        canvas = tk.Canvas(left_wrap, bg=PANEL, highlightthickness=0)
        sb = tk.Scrollbar(left_wrap, orient="vertical", command=canvas.yview)
        self.list_frame = tk.Frame(canvas, bg=PANEL)
        self.list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        sb.pack(side="right", fill="y")

        # Mouse wheel scrolling
        def _on_wheel(event):
            delta = -1 if getattr(event, "delta", 0) > 0 else 1
            canvas.yview_scroll(delta, "units")

        canvas.bind_all("<MouseWheel>", _on_wheel)

        for idx, item in enumerate(self.schema, start=1):
            key = str(item["name"])
            row = tk.Frame(self.list_frame, bg=ROW_BG, highlightthickness=1, highlightbackground=BORDER)
            row.pack(fill="x", pady=3, padx=2)

            var = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(
                row,
                variable=var,
                command=lambda k=key: self._toggle_one(k),
                bg=ROW_BG,
                activebackground=ROW_BG,
                selectcolor="#0b101b",
                fg=GREEN,
                cursor="hand2",
            )
            cb.pack(side="left", padx=(6, 2))

            icon_lbl = tk.Label(row, bg=ROW_BG, width=34, height=34)
            icon_lbl.pack(side="left", padx=(2, 8), pady=5)
            icon_lbl.bind("<Button-1>", lambda _e, k=key: self._click_toggle(k))

            txt_box = tk.Frame(row, bg=ROW_BG)
            txt_box.pack(side="left", fill="x", expand=True, pady=4)
            txt_box.bind("<Button-1>", lambda _e, k=key: self._click_toggle(k))

            title_str = f"{idx:02d}. {localized_text(item.get('displayName', key))}"
            if is_hidden(item):
                title_str += "   [HIDDEN]"
            lbl_title = tk.Label(
                txt_box,
                text=title_str,
                bg=ROW_BG,
                fg=PURPLE if is_hidden(item) else FG,
                font=("Segoe UI", 9, "bold"),
                anchor="w",
            )
            lbl_title.pack(fill="x")
            lbl_title.bind("<Button-1>", lambda _e, k=key: self._click_toggle(k))

            lbl_desc = tk.Label(
                txt_box,
                text=f"{key}  —  {localized_text(item.get('description', ''))}",
                bg=ROW_BG,
                fg=FG_DIM,
                font=("Segoe UI", 8),
                anchor="w",
            )
            lbl_desc.pack(fill="x")
            lbl_desc.bind("<Button-1>", lambda _e, k=key: self._click_toggle(k))

            lbl_meta = tk.Label(
                row,
                text="LOCKED",
                bg=ROW_BG,
                fg=FG_DIM,
                font=("Consolas", 8),
                width=20,
                anchor="e",
            )
            lbl_meta.pack(side="right", padx=10)

            self.row_widgets[key] = {
                "row": row,
                "cb": cb,
                "var": var,
                "icon": icon_lbl,
                "txt": txt_box,
                "title": lbl_title,
                "desc": lbl_desc,
                "meta": lbl_meta,
                "item": item,
            }

        # Right column: Watcher controls + Scenarios + Log tail
        right_col = tk.Frame(body, bg=BG, width=320)
        right_col.pack(side="right", fill="y")
        right_col.pack_propagate(False)

        # Watcher panel
        wp = tk.Frame(right_col, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        wp.pack(fill="x", pady=(0, 8))
        tk.Label(wp, text="WATCHER MONITOR", bg=PANEL, fg=CYAN, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(8, 4))
        self.lbl_watcher_state = tk.Label(wp, text="Checking...", bg=PANEL, fg=FG_DIM, font=("Consolas", 9, "bold"))
        self.lbl_watcher_state.pack(anchor="w", padx=10)
        self.lbl_watcher_info = tk.Label(wp, text="", bg=PANEL, fg=FG_DIM, font=("Consolas", 8), justify="left", wraplength=295)
        self.lbl_watcher_info.pack(anchor="w", padx=10, pady=(2, 6))

        wbtns = tk.Frame(wp, bg=PANEL)
        wbtns.pack(fill="x", padx=8, pady=(0, 6))
        self._btn(wbtns, "Pause / Resume", self._toggle_pause, pad_x=6).pack(side="left", expand=True, fill="x", padx=2)
        self._btn(wbtns, "Stop Flag", self._send_stop, bg="#5a2631", pad_x=6).pack(side="left", expand=True, fill="x", padx=2)

        wbtns2 = tk.Frame(wp, bg=PANEL)
        wbtns2.pack(fill="x", padx=8, pady=(0, 8))
        self._btn(wbtns2, "Verify Pipeline", self._show_verify, bg="#1d4d6b", pad_x=6).pack(side="left", expand=True, fill="x", padx=2)
        self._btn(wbtns2, "Link Folder...", self._pick_locachievs, pad_x=6).pack(side="left", expand=True, fill="x", padx=2)

        # Scenarios panel
        sp = tk.Frame(right_col, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        sp.pack(fill="x", pady=(0, 8))
        tk.Label(sp, text="WATCHER TEST SCENARIOS", bg=PANEL, fg=GOLD, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(8, 6))

        grid = tk.Frame(sp, bg=PANEL)
        grid.pack(fill="x", padx=8, pady=(0, 8))
        buttons = [
            ("Drip 3 (1/5s)", self._sc_drip, "#1b4d47"),
            ("Burst 3x Fast", self._sc_burst, "#1c4a6b"),
            ("No-op Touch", self._sc_noop, "#293956"),
            ("Edge Unlocks", self._sc_edge, "#5c4619"),
            ("Schema Touch", self._sc_schema, "#293956"),
            ("Localized Dict", self._sc_localized, "#293956"),
            ("Icon Swap", self._sc_icon, "#293956"),
            ("Corrupt JSON", self._sc_corrupt, "#5a2631"),
            ("Reset GSE Only", self._sc_reset_gse, "#4d3048"),
            ("Restore Backups", self._sc_restore, "#1f5a3f"),
        ]
        for i, (label, fn, color) in enumerate(buttons):
            b = self._btn(grid, label, fn, bg=color, pad_x=4)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # Live watch.log tail
        lp = tk.Frame(right_col, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        lp.pack(fill="both", expand=True)
        tk.Label(lp, text="WATCH.LOG (LIVE TAIL)", bg=PANEL, fg=FG_DIM, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.log_box = scrolledtext.ScrolledText(
            lp,
            bg="#090e17",
            fg="#b7c7df",
            font=("Consolas", 8),
            relief="flat",
            wrap="word",
            state="disabled",
            height=10,
        )
        self.log_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        # Status bar
        self.status_var = tk.StringVar(value="Ready.")
        tk.Label(
            self.root,
            textvariable=self.status_var,
            bg="#090e17",
            fg=FG_DIM,
            font=("Consolas", 8),
            anchor="w",
            padx=12,
            pady=4,
        ).pack(fill="x", side="bottom")

    def _set_status(self, msg: str) -> None:
        self.status_var.set(f"[{time.strftime('%H:%M:%S')}] {msg}")

    def refresh_achievements(self) -> None:
        self.schema = load_schema(self.paths)
        self.progress = load_progress(self.paths, self.schema)
        self.pt_var.set(str(load_playtime(self.paths)))

        unlocked, total = count_earned(self.progress, self.schema)
        pct = (unlocked / total * 100.0) if total else 0.0
        self.lbl_prog.configure(text=f"{unlocked} / {total}  ({pct:.1f}%)")
        self.prog_canvas.delete("all")
        fill_w = int(220 * (unlocked / total)) if total else 0
        if fill_w > 0:
            self.prog_canvas.create_rectangle(0, 0, fill_w, 10, fill=GREEN if unlocked == total else CYAN, outline="")

        for item in self.schema:
            key = str(item["name"])
            w = self.row_widgets.get(key)
            if not w:
                continue
            entry = self.progress.get(key, {"earned": False, "earned_time": 0})
            mode = entry_mode(entry)
            earned = mode != "locked"
            bg = ROW_ON if earned else ROW_BG
            w["var"].set(earned)  # type: ignore[union-attr]
            for part in ("row", "cb", "icon", "txt", "title", "desc", "meta"):
                w[part].configure(bg=bg)  # type: ignore[union-attr]
            w["cb"].configure(activebackground=bg)  # type: ignore[union-attr]

            icon_field = "icon" if earned else "icongray"
            rel = str(item.get(icon_field, ""))
            if rel in self.icon_cache:
                w["icon"].configure(image=self.icon_cache[rel], text="")  # type: ignore[union-attr]
            else:
                w["icon"].configure(image="", text="★" if earned else "○", fg=GOLD if earned else FG_DIM)  # type: ignore[union-attr]

            ts = int(entry.get("earned_time", 0) or 0)
            if mode == "normal":
                w["meta"].configure(text=format_ts(ts), fg=GREEN)  # type: ignore[union-attr]
            elif mode == "time-only":
                w["meta"].configure(text=f"time-only\n{format_ts(ts)}", fg=GOLD)  # type: ignore[union-attr]
            elif mode == "earned-only":
                w["meta"].configure(text="earned-only\n(ts=0)", fg=GOLD)  # type: ignore[union-attr]
            else:
                w["meta"].configure(text="LOCKED", fg=FG_DIM)  # type: ignore[union-attr]

    def _click_toggle(self, key: str) -> None:
        var = self.row_widgets[key]["var"]
        var.set(not var.get())  # type: ignore[union-attr]
        self._toggle_one(key)

    def _toggle_one(self, key: str) -> None:
        want = bool(self.row_widgets[key]["var"].get())  # type: ignore[union-attr]
        now = int(time.time())
        self.progress[key] = {"earned": True, "earned_time": now} if want else {"earned": False, "earned_time": 0}
        save_progress(self.paths, self.progress, schema=self.schema)
        self.refresh_achievements()
        self._set_status(f"{'Unlocked' if want else 'Locked'} {key} -> wrote achievements.json & .txt")

    def _unlock_next(self, randomize: bool) -> None:
        locked = [str(it["name"]) for it in self.schema if not is_achievement_earned(self.progress.get(str(it["name"])))]
        if not locked:
            self._set_status("All achievements are already unlocked!")
            return
        pick = random.choice(locked) if randomize else locked[0]
        self.progress[pick] = {"earned": True, "earned_time": int(time.time())}
        save_progress(self.paths, self.progress, schema=self.schema)
        self.refresh_achievements()
        self._set_status(f"Unlocked {pick}")

    def _unlock_all(self) -> None:
        now = int(time.time())
        for it in self.schema:
            self.progress[str(it["name"])] = {"earned": True, "earned_time": now}
        save_progress(self.paths, self.progress, schema=self.schema)
        self.refresh_achievements()
        self._set_status("Unlocked all achievements.")

    def _lock_all(self) -> None:
        for it in self.schema:
            self.progress[str(it["name"])] = {"earned": False, "earned_time": 0}
        save_progress(self.paths, self.progress, schema=self.schema)
        self.refresh_achievements()
        self._set_status("Locked all achievements in GSE Saves.")

    def _set_playtime(self) -> None:
        raw = self.pt_var.get().strip()
        if not raw.isdigit():
            messagebox.showwarning("Invalid playtime", "Enter a non-negative integer for playtime.txt.")
            return
        saved = save_playtime(self.paths, int(raw))
        self._set_status(f"Updated playtime.txt -> {saved}")

    def _bump_playtime(self, delta: int) -> None:
        cur = load_playtime(self.paths)
        saved = save_playtime(self.paths, cur + delta)
        self.pt_var.set(str(saved))
        self._set_status(f"Bumped playtime.txt: {cur} -> {saved}")

    def _apply_txt(self) -> None:
        try:
            res = apply_toggle_txt(self.paths)
        except Exception as exc:
            messagebox.showerror("Apply .txt failed", str(exc))
            return
        self.refresh_achievements()
        self._set_status(f"Applied checklist: {res['unlocked_count']}/{res['total_count']} unlocked (changed={res['changed_json']})")

    def _open_txt(self) -> None:
        if not self.paths.txt_path.exists():
            export_toggle_txt(self.paths, progress=self.progress, schema=self.schema)
        p = str(self.paths.txt_path)
        try:
            if os.name == "nt":
                os.startfile(p)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
            self._set_status(f"Opened {self.paths.txt_path.name}")
        except Exception as exc:
            messagebox.showinfo("Checklist Path", f"Edit this file in any text editor:\n{p}\n\n({exc})")

    # --- Scenarios ---

    def _sc_drip(self) -> None:
        if self.drip_job is not None:
            self.root.after_cancel(self.drip_job)
            self.drip_job = None
            self.drip_queue.clear()
            self._set_status("Cancelled running drip scenario.")
            return
        locked = [str(it["name"]) for it in self.schema if not is_achievement_earned(self.progress.get(str(it["name"])))]
        if not locked:
            self._set_status("No locked achievements left for drip test.")
            return
        self.drip_queue = locked[:3]
        self._run_drip_step()

    def _run_drip_step(self) -> None:
        if not self.drip_queue:
            self.drip_job = None
            self._set_status("Drip scenario complete.")
            return
        key = self.drip_queue.pop(0)
        self.progress[key] = {"earned": True, "earned_time": int(time.time())}
        save_progress(self.paths, self.progress, schema=self.schema)
        self.refresh_achievements()
        rem = len(self.drip_queue)
        self._set_status(f"[Drip] Unlocked {key}" + (f" (next in 5s, {rem} left)" if rem else " (done!)"))
        if self.drip_queue:
            self.drip_job = self.root.after(5000, self._run_drip_step)
        else:
            self.drip_job = None

    def _sc_burst(self) -> None:
        locked = [str(it["name"]) for it in self.schema if not is_achievement_earned(self.progress.get(str(it["name"])))]
        picks = locked[:3]
        if not picks:
            self._set_status("No locked achievements left for burst test.")
            return
        for k in picks:
            self.progress[k] = {"earned": True, "earned_time": int(time.time())}
            save_progress(self.paths, self.progress, schema=self.schema)
            time.sleep(0.12)
        self.refresh_achievements()
        self._set_status(f"[Burst] Rapidly unlocked {len(picks)}: {', '.join(picks)}")

    def _sc_noop(self) -> None:
        save_progress(self.paths, self.progress, sync_txt=False, schema=self.schema)
        os.utime(self.paths.gse_achievements_path, None)
        self._set_status("[No-op] Re-wrote identical JSON + bumped mtime (fingerprint should skip rebuild).")

    def _sc_edge(self) -> None:
        now = int(time.time())
        locked = [str(it["name"]) for it in self.schema if not is_achievement_earned(self.progress.get(str(it["name"])))]
        k1, k2 = (locked[0], locked[1]) if len(locked) >= 2 else (str(self.schema[2]["name"]), str(self.schema[3]["name"]))
        self.progress[k1] = {"earned": False, "earned_time": now}
        self.progress[k2] = {"earned": True, "earned_time": 0}
        save_progress(self.paths, self.progress, schema=self.schema)
        self.refresh_achievements()
        self._set_status(f"[Edge] {k1}=time-only, {k2}=earned-only.")

    def _sc_schema(self) -> None:
        msg = mutate_schema_touch(self.paths)
        self._set_status(f"[Schema] {msg}")

    def _sc_localized(self) -> None:
        msg = toggle_schema_localized(self.paths)
        self.refresh_achievements()
        self._set_status(f"[Schema] {msg}")

    def _sc_icon(self) -> None:
        msg = mutate_icon_swap(self.paths)
        self._load_icons()
        self.refresh_achievements()
        self._set_status(f"[Icon] {msg}")

    def _sc_corrupt(self) -> None:
        self.paths.backup_dir.mkdir(parents=True, exist_ok=True)
        bak = self.paths.backup_dir / "gse_achievements.json.bak"
        if self.paths.gse_achievements_path.exists():
            bak.write_text(self.paths.gse_achievements_path.read_text(encoding="utf-8"), encoding="utf-8")
        write_text_atomic(self.paths.gse_achievements_path, '{"ACH_FIRST_BOOT": {"earned": true, BROKEN_JSON')
        self._set_status("[Corrupt] Wrote invalid JSON! Click 'Restore Backups' when done testing.")

    def _sc_reset_gse(self) -> None:
        self._lock_all()
        save_playtime(self.paths, 0)
        self.pt_var.set("0")
        self._set_status("[Reset GSE] Locked all + playtime=0 in GSE Saves (check union merge preserves progress!).")

    def _sc_restore(self) -> None:
        restored = restore_backups(self.paths)
        bak = self.paths.backup_dir / "gse_achievements.json.bak"
        if bak.exists():
            write_text_atomic(self.paths.gse_achievements_path, bak.read_text(encoding="utf-8"))
            bak.unlink()
            restored.append("GSE achievements.json")
            export_toggle_txt(self.paths)
        self._load_icons()
        self.refresh_achievements()
        self._set_status(f"[Restore] {', '.join(restored)}" if restored else "No active backups to restore.")

    # --- Watcher controls ---

    def _pick_locachievs(self) -> None:
        chosen = filedialog.askdirectory(title="Select your LocAchievs root folder")
        if not chosen:
            return
        self.cfg["locachievs_root"] = str(Path(chosen).resolve())
        save_config(self.cfg, CONFIG_PATH)
        self.paths = resolve_paths(self.cfg)
        self._set_status(f"Linked LocAchievs root: {self.paths.locachievs_root}")
        self._update_watcher_panel()

    def _toggle_pause(self) -> None:
        if not self.paths.pause_flag_path:
            messagebox.showinfo("Not Linked", "Click 'Link Folder...' first to point to your LocAchievs folder.")
            return
        if self.paths.pause_flag_path.exists():
            self.paths.pause_flag_path.unlink()
            self._set_status("Removed .pause flag — watcher resumed.")
        else:
            self.paths.pause_flag_path.write_text(f"paused {time.strftime('%Y-%m-%d %H:%M:%S')}\n", encoding="utf-8")
            self._set_status("Created .pause flag — watcher paused.")
        self._update_watcher_panel()

    def _send_stop(self) -> None:
        if not self.paths.stop_flag_path:
            messagebox.showinfo("Not Linked", "Click 'Link Folder...' first to point to your LocAchievs folder.")
            return
        if messagebox.askyesno("Create .stop flag?", f"Create {self.paths.stop_flag_path} so the watcher exits cleanly?"):
            self.paths.stop_flag_path.write_text(f"stop {time.strftime('%Y-%m-%d %H:%M:%S')}\n", encoding="utf-8")
            self._set_status("Created .stop flag.")
            self._update_watcher_panel()

    def _show_verify(self) -> None:
        checks = verify_pipeline(self.paths)
        lines = [f"[{lvl:<4}] {name}: {detail}" for lvl, name, detail in checks]
        win = tk.Toplevel(self.root)
        win.title("LocAchievs Pipeline Verification")
        win.geometry("760x360")
        win.configure(bg=BG)
        txt = scrolledtext.ScrolledText(win, bg="#090e17", fg=FG, font=("Consolas", 9), relief="flat", wrap="word")
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        for lvl, name, detail in checks:
            tag = lvl
            txt.insert("end", f"[{lvl:<4}] ", tag)
            txt.insert("end", f"{name:<26} {detail}\n")
        txt.tag_config("PASS", foreground=GREEN)
        txt.tag_config("WARN", foreground=GOLD)
        txt.tag_config("FAIL", foreground=RED)
        txt.tag_config("INFO", foreground=CYAN)
        txt.configure(state="disabled")
        self._set_status(f"Verified pipeline ({len(lines)} checks).")

    def _update_watcher_panel(self) -> None:
        ws = read_watcher_summary(self.paths)
        if not ws.get("linked"):
            self.lbl_watcher_state.configure(text="NOT LINKED", fg=FG_DIM)
            self.lbl_watcher_info.configure(text="Run setup_fake_game.py or click 'Link Folder...' to monitor your watcher.")
            return

        if ws["pid_alive"]:
            if ws["pause_flag"]:
                self.lbl_watcher_state.configure(text=f"● PAUSED  (PID {ws['pid']})", fg=GOLD)
            else:
                self.lbl_watcher_state.configure(text=f"● RUNNING (PID {ws['pid']})", fg=GREEN)
        elif ws["stale_pid"]:
            self.lbl_watcher_state.configure(text=f"▲ STALE PID ({ws['pid']})", fg=RED)
        else:
            self.lbl_watcher_state.configure(text="○ STOPPED", fg=FG_DIM)

        st = ws.get("status") or {}
        info_lines = [
            f"Outcome : {st.get('last_outcome', '-')}",
            f"Last run: {st.get('last_run_at', '-')}",
            f"Duration: {st.get('last_duration_seconds', '-')}s",
            f"Flags   : pause={'Y' if ws['pause_flag'] else 'n'}  stop={'Y' if ws['stop_flag'] else 'n'}",
        ]
        self.lbl_watcher_info.configure(text="\n".join(info_lines))

        log_lines = tail_watch_log(self.paths, 18)
        new_text = "\n".join(log_lines) if log_lines else "(watch.log not found yet)"
        self.log_box.configure(state="normal")
        cur_text = self.log_box.get("1.0", "end-1c")
        if cur_text != new_text:
            self.log_box.delete("1.0", "end")
            self.log_box.insert("1.0", new_text)
            self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _poll_watcher(self) -> None:
        self._update_watcher_panel()
        self.root.after(2000, self._poll_watcher)


def main() -> int:
    root = tk.Tk()
    ModifierGUI(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
