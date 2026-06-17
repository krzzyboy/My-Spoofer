import tkinter as tk
from tkinter import messagebox
import subprocess
import threading
import json
import os
import datetime

SAVE_FILE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "serials_saved.json")
ORIGINAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "serials_original.json")

# ── Mobo spoof profiles ───────────────────────────────────────────────────────
# Each profile is a list of (flag, value) tuples passed to AMIDEWINx64.exe.
# Special value tokens:
#   "__KEEP__"   = read from live scan, don't change
#   "__UUID__"   = set to the standard Gigabyte-default UUID
#   "__RAND_MSI_BS__" = keep MSI prefix, randomize suffix
#   "__RAND_STR__"    = random alphanumeric string (ASRock BS)
#   "__SPACES22__"    = 22 space characters (ASRock BV/BT/BLC)

STANDARD_UUID = "03000200040005000006000700080009"

MOBO_PROFILES = {
    "Gigabyte": {
        "label": "Gigabyte",
        "commands": [
            ("/IVN", "American Megatrends Inc."),
            ("/SM",  "Gigabyte Technology Co., Ltd."),
            ("/SP",  "__KEEP_PRODUCT__"),
            ("/SV",  "Default string"),
            ("/SS",  "Default string"),
            ("/SU",  "__UUID__"),
            ("/SK",  "Default string"),
            ("/SF",  "__KEEP_FAMILY__"),
            ("/BM",  "Gigabyte Technology Co., Ltd."),
            ("/BP",  "__KEEP_PRODUCT__"),
            ("/BV",  "x.x"),
            ("/BS",  "Default string"),
            ("/BT",  "Default string"),
            ("/BLC", "Default string"),
            ("/CM",  "Default string"),
            ("/CV",  "Default string"),
            ("/CS",  "Default string"),
            ("/CA",  "Default string"),
            ("/CSK", "Default string"),
            ("/PSN", "To Be Filled By O.E.M."),
            ("/PAT", "To Be Filled By O.E.M."),
            ("/PPN", "To Be Filled By O.E.M."),
            ("/OS",  "Default string"),
            ("/SCO", "Default string"),
        ]
    },
    "ASRock": {
        "label": "ASRock",
        "commands": [
            ("/IVN", "American Megatrends Inc."),
            ("/SM",  "ASRock"),
            ("/SP",  "__KEEP_PRODUCT__"),
            ("/SV",  "To Be Filled By O.E.M."),
            ("/SS",  "To Be Filled By O.E.M."),
            ("/SU",  "__UUID__"),
            ("/SK",  "To Be Filled By O.E.M."),
            ("/SF",  "To Be Filled By O.E.M."),
            ("/BM",  "ASRock"),
            ("/BP",  "__KEEP_PRODUCT__"),
            ("/BV",  "__SPACES22__"),
            ("/BS",  "__RAND_STR__"),
            ("/BT",  "__SPACES22__"),
            ("/BLC", "__SPACES22__"),
            ("/CM",  "To Be Filled By O.E.M."),
            ("/CV",  "To Be Filled By O.E.M."),
            ("/CS",  "To Be Filled By O.E.M."),
            ("/CA",  "To Be Filled By O.E.M."),
            ("/CSK", "To Be Filled By O.E.M."),
            ("/PSN", "To Be Filled By O.E.M."),
            ("/PAT", "To Be Filled By O.E.M."),
            ("/PPN", "To Be Filled By O.E.M."),
            ("/OS",  "To Be Filled By O.E.M."),
            ("/SCO", "To Be Filled By O.E.M."),
        ]
    },
    "MSI": {
        "label": "MSI",
        "commands": [
            ("/IVN", "American Megatrends International, LLC."),
            ("/SM",  "Micro-Star International Co., Ltd."),
            ("/SP",  "__KEEP_PRODUCT__"),
            ("/SV",  "1.0"),
            ("/SS",  "To Be Filled By O.E.M."),
            ("/SU",  "__UUID__"),
            ("/SK",  "To Be Filled By O.E.M."),
            ("/SF",  "To Be Filled By O.E.M."),
            ("/BM",  "Micro-Star International Co., Ltd."),
            ("/BP",  "__KEEP_PRODUCT__"),
            ("/BV",  "1.0"),
            ("/BS",  "__RAND_MSI_BS__"),
            ("/BT",  "To be filled by O.E.M."),
            ("/BLC", "To be filled by O.E.M."),
            ("/CM",  "Micro-Star International Co., Ltd."),
            ("/CV",  "1.0"),
            ("/CS",  "To Be Filled By O.E.M."),
            ("/CA",  "To Be Filled By O.E.M."),
            ("/CSK", "To Be Filled By O.E.M."),
            ("/PSN", "To Be Filled By O.E.M."),
            ("/PAT", "To Be Filled By O.E.M."),
            ("/PPN", "To Be Filled By O.E.M."),
            ("/OS",  "To Be Filled By O.E.M."),
            ("/SCO", "To Be Filled By O.E.M."),
        ]
    },
}

# ── Data fetching ─────────────────────────────────────────────────────────────

def run_ps(cmd):
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=15
        )
        return result.stdout.strip()
    except Exception:
        return ""

def get_disk_serials():
    out = run_ps("Get-PhysicalDisk | ForEach-Object { $_.FriendlyName + '|||' + ($_.SerialNumber -join '') }")
    results = []
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||", 1)
            results.append((p[0].strip() or "Unknown", p[1].strip() or "Unknown"))
    return results

def get_cpu_info():
    out = run_ps("Get-CimInstance Win32_Processor | ForEach-Object { $_.Name + '|||' + $_.SerialNumber + '|||' + $_.PartNumber }")
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||")
            name   = p[0].strip() if len(p) > 0 else "Unknown"
            serial = p[1].strip() if len(p) > 1 else "Unknown"
            part   = p[2].strip() if len(p) > 2 else "Unknown"
            for bad in ("none","","default string","to be filled by o.e.m."):
                if serial.lower() == bad: serial = "Unknown"
                if part.lower() == bad:   part   = "Unknown"
            return name, serial, part
    return "Unknown", "Unknown", "Unknown"

def get_baseboard_info():
    out = run_ps("Get-CimInstance Win32_BaseBoard | ForEach-Object { $_.Manufacturer + '|||' + $_.Product + '|||' + $_.SerialNumber }")
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||")
            mfr     = p[0].strip() if len(p) > 0 else "Unknown"
            product = p[1].strip() if len(p) > 1 else ""
            serial  = p[2].strip() if len(p) > 2 else "Default string"
            if not serial or serial.lower() in ("none","","to be filled by o.e.m."): serial = "Default string"
            return mfr, product, serial
    return "Unknown", "", "Default string"

def get_bios_info():
    out = run_ps("Get-CimInstance Win32_BIOS | ForEach-Object { $_.Manufacturer + '|||' + $_.SMBIOSBIOSVersion + '|||' + $_.SerialNumber }")
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||")
            mfr     = p[0].strip() if len(p) > 0 else "Unknown"
            version = p[1].strip() if len(p) > 1 else ""
            serial  = p[2].strip() if len(p) > 2 else "Default string"
            if not serial or serial.lower() in ("none","","to be filled by o.e.m."): serial = "Default string"
            return mfr, version, serial
    return "Unknown", "", "Default string"

def get_smbios_info():
    out = run_ps("Get-CimInstance Win32_ComputerSystemProduct | ForEach-Object { $_.Name + '|||' + $_.UUID }")
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||", 1)
            return p[0].strip() or "Unknown", p[1].strip() or "Unknown"
    return "Unknown", "Unknown"

def get_mac_info():
    results = []
    seen = set()
    out = run_ps("Get-NetAdapter | ForEach-Object { $_.InterfaceDescription + '|||' + $_.MacAddress + '|||' + $_.Status }")
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||")
            name   = p[0].strip() if len(p) > 0 else "Unknown"
            mac    = p[1].strip().upper() if len(p) > 1 else "Unknown"
            status = p[2].strip() if len(p) > 2 else ""
            if mac and mac not in seen:
                seen.add(mac)
                results.append((name, mac, status))
    out = run_ps("Get-CimInstance Win32_NetworkAdapter | Where-Object { $_.Name -like '*Bluetooth*' -and $_.MACAddress } | ForEach-Object { $_.Name + '|||' + $_.MACAddress + '|||' + '' }")
    for line in out.splitlines():
        if "|||" in line:
            p = line.split("|||")
            name = p[0].strip() if len(p) > 0 else "Unknown"
            mac  = p[1].strip().upper() if len(p) > 1 else "Unknown"
            if mac and mac not in seen:
                seen.add(mac)
                results.append((name, mac, ""))
    return results

def fetch_all():
    return {
        "disks":     get_disk_serials(),
        "cpu":       get_cpu_info(),
        "baseboard": get_baseboard_info(),
        "bios":      get_bios_info(),
        "smbios":    get_smbios_info(),
        "mac":       get_mac_info(),
    }

def load_snapshots():
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return []

def save_snapshot(data, label):
    snaps = load_snapshots()
    snaps.append({
        "label":     label,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data":      data
    })
    with open(SAVE_FILE, "w") as f:
        json.dump(snaps, f, indent=2)

def load_original():
    if os.path.exists(ORIGINAL_FILE):
        try:
            with open(ORIGINAL_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return None

def save_original(data):
    with open(ORIGINAL_FILE, "w") as f:
        json.dump({
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data": data
        }, f, indent=2)

def delete_original():
    if os.path.exists(ORIGINAL_FILE):
        os.remove(ORIGINAL_FILE)

# ── Colours / fonts ───────────────────────────────────────────────────────────

BG_DARK   = "#18181b"   # outer window / sidebar
BG_CARD   = "#1f1f23"   # main content panel
BG_PANEL  = "#27272a"   # inner panels / input boxes
BG_TAB_ON = "#7c5cbf"   # active tab
BG_BTN    = "#6d4fb5"   # purple button
BG_GREEN  = "#22c55e"

FG        = "#f4f4f5"
FG_MUT    = "#a1a1aa"
FG_GREEN  = "#4ade80"
FG_RED    = "#f87171"
FG_PURPLE = "#a78bfa"

ACCENT    = "#7c5cbf"
SIDEBAR_W = 52
FONT      = ("Segoe UI", 10)
FONT_SM   = ("Segoe UI", 9)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_HEAD = ("Segoe UI", 13, "bold")
MONO      = ("Consolas",  9)

# ── App ───────────────────────────────────────────────────────────────────────

class App:
    def __init__(self, root):
        self.root = root
        root.title("Serial Checker")
        root.configure(bg=BG_DARK)
        root.geometry("900x560")
        root.resizable(True, True)

        self._live_data    = None
        self._snap_data    = None   # loaded snapshot for HWID tab
        self._spoof_thread = None

        self._build_layout()
        self._show_tab("device")
        self._fetch_live()

    # ── Layout skeleton ───────────────────────────────────────────────────────

    def _build_layout(self):
        # Sidebar
        self.sidebar = tk.Frame(self.root, bg=BG_DARK, width=SIDEBAR_W)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        logo_lbl = tk.Label(self.sidebar, text="◉", bg=BG_DARK, fg=ACCENT,
                            font=("Segoe UI", 20))
        logo_lbl.pack(pady=(14, 20))

        for icon, tip in [("⌂","Home"),("⚙","Settings"),("↺","Refresh"),("▣","Display"),("✦","More")]:
            tk.Label(self.sidebar, text=icon, bg=BG_DARK, fg=FG_MUT,
                     font=("Segoe UI", 13), cursor="hand2").pack(pady=6)

        # Main area
        self.main = tk.Frame(self.root, bg=BG_CARD)
        self.main.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Header bar
        hdr = tk.Frame(self.main, bg=BG_CARD, pady=10, padx=16)
        hdr.pack(fill=tk.X)

        title_f = tk.Frame(hdr, bg=BG_CARD)
        title_f.pack(side=tk.LEFT)
        tk.Label(title_f, text="Serial Checker", bg=BG_CARD, fg=FG,
                 font=FONT_HEAD).pack(side=tk.LEFT)
        self.status_badge = tk.Label(title_f, text="LIVE", bg="#166534", fg="#4ade80",
                                     font=("Segoe UI", 8, "bold"), padx=6, pady=2,
                                     relief=tk.FLAT)
        self.status_badge.pack(side=tk.LEFT, padx=(10, 0))

        user_f = tk.Frame(hdr, bg=BG_CARD)
        user_f.pack(side=tk.RIGHT)
        tk.Label(user_f, text="Serial Checker", bg=BG_CARD, fg=FG_MUT,
                 font=FONT_SM).pack(side=tk.LEFT)

        # Tab bar
        self.tab_bar = tk.Frame(self.main, bg=BG_CARD, padx=16)
        self.tab_bar.pack(fill=tk.X)

        self._tab_btns = {}
        for key, label in [("device","Device"), ("spoofer","Spoofer"), ("hwid","HWID"), ("original","Original")]:
            btn = tk.Label(self.tab_bar, text=label, bg=BG_CARD, fg=FG_MUT,
                           font=FONT, padx=14, pady=7, cursor="hand2")
            btn.pack(side=tk.LEFT)
            btn.bind("<Button-1>", lambda e, k=key: self._show_tab(k))
            self._tab_btns[key] = btn

        sep = tk.Frame(self.main, bg=BG_PANEL, height=1)
        sep.pack(fill=tk.X)

        # Content area
        self.content = tk.Frame(self.main, bg=BG_CARD)
        self.content.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        # Build all tab frames
        self._build_device_tab()
        self._build_spoofer_tab()
        self._build_hwid_tab()
        self._build_original_tab()

    # ── Tab switching ─────────────────────────────────────────────────────────

    def _show_tab(self, key):
        self._active_tab = key
        for k, btn in self._tab_btns.items():
            if k == key:
                btn.config(fg=FG, bg=ACCENT, relief=tk.FLAT)
            else:
                btn.config(fg=FG_MUT, bg=BG_CARD, relief=tk.FLAT)

        self.frame_device.pack_forget()
        self.frame_spoofer.pack_forget()
        self.frame_hwid.pack_forget()
        self.frame_original.pack_forget()

        {"device":   self.frame_device,
         "spoofer":  self.frame_spoofer,
         "hwid":     self.frame_hwid,
         "original": self.frame_original}[key].pack(fill=tk.BOTH, expand=True)

    # ── Device tab ────────────────────────────────────────────────────────────

    def _build_device_tab(self):
        self.frame_device = tk.Frame(self.content, bg=BG_CARD)

        top = tk.Frame(self.frame_device, bg=BG_CARD)
        top.pack(fill=tk.X, pady=(0, 10))

        self._recheck_btn = self._purple_btn(top, "⟳  Recheck", self._fetch_live)
        self._recheck_btn.pack(side=tk.LEFT)

        self._save_btn = self._purple_btn(top, "💾  Save Snapshot", self._save_snapshot, outline=True)
        self._save_btn.pack(side=tk.LEFT, padx=(8, 0))

        self._dev_status = tk.Label(top, text="", bg=BG_CARD, fg=FG_MUT, font=FONT_SM)
        self._dev_status.pack(side=tk.LEFT, padx=12)

        # Two-column card grid
        grid = tk.Frame(self.frame_device, bg=BG_CARD)
        grid.pack(fill=tk.BOTH, expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self._hw_card  = self._info_card(grid, "System Hardware", 0)
        self._win_card = self._info_card(grid, "Network & IDs",   1)

        # Disk card below spanning both
        disk_outer = tk.Frame(self.frame_device, bg=BG_PANEL, padx=1, pady=1)
        disk_outer.pack(fill=tk.X, pady=(8, 0))
        disk_inner = tk.Frame(disk_outer, bg=BG_PANEL)
        disk_inner.pack(fill=tk.X, padx=12, pady=8)
        tk.Label(disk_inner, text="Disk Serials", bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM).pack(anchor=tk.W)
        self._disk_frame = tk.Frame(disk_inner, bg=BG_PANEL)
        self._disk_frame.pack(fill=tk.X, pady=(4, 0))

    def _info_card(self, parent, title, col):
        outer = tk.Frame(parent, bg=BG_PANEL, padx=1, pady=1)
        outer.grid(row=0, column=col, sticky="nsew", padx=(0 if col else 0, 4 if col == 0 else 0), pady=0)
        inner = tk.Frame(outer, bg=BG_PANEL)
        inner.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)
        tk.Label(inner, text=title, bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM).pack(anchor=tk.W, pady=(0, 6))
        rows_frame = tk.Frame(inner, bg=BG_PANEL)
        rows_frame.pack(fill=tk.BOTH, expand=True)
        return rows_frame

    def _card_row(self, parent, label, value, changed=False):
        row = tk.Frame(parent, bg=BG_PANEL)
        row.pack(fill=tk.X, pady=2)
        tk.Label(row, text=label, bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM, width=22, anchor=tk.W).pack(side=tk.LEFT)
        color = FG_RED if changed else FG
        tk.Label(row, text=value, bg=BG_PANEL, fg=color,
                 font=MONO, anchor=tk.E).pack(side=tk.RIGHT)

    def _clear_frame(self, frame):
        for w in frame.winfo_children():
            w.destroy()

    def _render_device(self, d):
        self._clear_frame(self._hw_card)
        self._clear_frame(self._win_card)
        self._clear_frame(self._disk_frame)

        # HW card
        cpu_name, cpu_serial, cpu_part = d.get("cpu", ("Unknown","Unknown","Unknown"))
        bb_mfr, bb_product, bb_serial  = d.get("baseboard", ("Unknown","","Default string"))
        bios_mfr, bios_ver, bios_serial = d.get("bios", ("Unknown","","Default string"))
        sm_name, sm_uuid                = d.get("smbios", ("Unknown","Unknown"))

        self._card_row(self._hw_card, "Motherboard manufacturer:", bb_mfr)
        self._card_row(self._hw_card, "Motherboard model:",        bb_product or "Unknown")
        self._card_row(self._hw_card, "CPU:",                      cpu_name)
        self._card_row(self._hw_card, "System SKU:",               bb_serial)
        self._card_row(self._hw_card, "BIOS manufacturer:",        bios_mfr)
        self._card_row(self._hw_card, "BIOS serial:",              bios_serial)

        # Network/IDs card
        macs = d.get("mac", [])
        self._card_row(self._win_card, "smBIOS name:",   sm_name)
        self._card_row(self._win_card, "UUID:",          sm_uuid)
        self._card_row(self._win_card, "CPU serial:",    cpu_serial)
        self._card_row(self._win_card, "CPU part:",      cpu_part)
        for i, (name, mac, status) in enumerate(macs[:4]):
            self._card_row(self._win_card, f"MAC {i+1}:", mac)

        # Disk rows
        disks = d.get("disks", [])
        if disks:
            for model, serial in disks:
                row = tk.Frame(self._disk_frame, bg=BG_PANEL)
                row.pack(fill=tk.X, pady=1)
                tk.Label(row, text=model, bg=BG_PANEL, fg=FG_MUT,
                         font=FONT_SM, width=30, anchor=tk.W).pack(side=tk.LEFT)
                tk.Label(row, text=serial, bg=BG_PANEL, fg=FG,
                         font=MONO, anchor=tk.E).pack(side=tk.RIGHT)
        else:
            tk.Label(self._disk_frame, text="No disks found", bg=BG_PANEL,
                     fg=FG_MUT, font=FONT_SM).pack(anchor=tk.W)

    # ── Spoofer tab ───────────────────────────────────────────────────────────

    def _build_spoofer_tab(self):
        self.frame_spoofer = tk.Frame(self.content, bg=BG_CARD)

        body = tk.Frame(self.frame_spoofer, bg=BG_CARD)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)

        # Left: change log
        log_outer = tk.Frame(body, bg=BG_PANEL, padx=1, pady=1)
        log_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        log_inner = tk.Frame(log_outer, bg=BG_PANEL)
        log_inner.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

        tk.Label(log_inner, text="Change log", bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM).pack(anchor=tk.W, pady=(0, 6))

        self._log_box = tk.Text(log_inner, bg=BG_PANEL, fg=FG, font=FONT_SM,
                                relief=tk.FLAT, state=tk.DISABLED,
                                height=14, wrap=tk.WORD, padx=4)
        self._log_box.pack(fill=tk.BOTH, expand=True)
        self._log_box.tag_config("ok",  foreground=FG_GREEN)
        self._log_box.tag_config("err", foreground=FG_RED)
        self._log_box.tag_config("mut", foreground=FG_MUT)

        # Bottom: spoof button
        bot_l = tk.Frame(self.frame_spoofer, bg=BG_CARD, pady=10)
        bot_l.pack(fill=tk.X)

        self._spoof_btn = self._purple_btn(bot_l, "SPOOF", self._run_spoof)
        self._spoof_btn.pack(side=tk.LEFT)

        # Right panel: options
        right = tk.Frame(body, bg=BG_PANEL, padx=1, pady=1)
        right.grid(row=0, column=1, sticky="nsew")
        right_inner = tk.Frame(right, bg=BG_PANEL)
        right_inner.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

        # ── Motherboard brand selector ────────────────────────────────────────
        tk.Label(right_inner, text="Motherboard", bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM).pack(anchor=tk.W)

        self._mobo_var = tk.StringVar(value="Select brand...")
        mobo_brands = list(MOBO_PROFILES.keys())
        mobo_om = tk.OptionMenu(right_inner, self._mobo_var, *mobo_brands,
                                command=self._on_mobo_selected)
        mobo_om.config(bg=BG_PANEL, fg=FG, font=FONT_SM, relief=tk.FLAT,
                       activebackground=BG_DARK, highlightthickness=0, bd=0,
                       width=16)
        mobo_om["menu"].config(bg=BG_PANEL, fg=FG, font=FONT_SM)
        mobo_om.pack(anchor=tk.W, pady=(2, 4))

        # Auto-detect hint
        self._detect_lbl = tk.Label(right_inner, text="", bg=BG_PANEL, fg=FG_PURPLE,
                                     font=("Segoe UI", 8), cursor="hand2")
        self._detect_lbl.pack(anchor=tk.W, pady=(0, 10))
        self._detect_lbl.bind("<Button-1>", lambda e: self._auto_detect_mobo())

        sep2 = tk.Frame(right_inner, bg=BG_DARK, height=1)
        sep2.pack(fill=tk.X, pady=(0, 10))

        # Spoof method
        tk.Label(right_inner, text="Spoof method", bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM).pack(anchor=tk.W)

        self._method_var = tk.StringVar(value="Full profile")
        method_om = tk.OptionMenu(right_inner, self._method_var,
                                  "Full profile", "UUID only", "Baseboard serial only")
        method_om.config(bg=BG_PANEL, fg=FG, font=FONT_SM, relief=tk.FLAT,
                         activebackground=BG_DARK, highlightthickness=0, bd=0,
                         width=16)
        method_om["menu"].config(bg=BG_PANEL, fg=FG, font=FONT_SM)
        method_om.pack(anchor=tk.W, pady=(2, 12))

        self._reboot_var = tk.BooleanVar(value=False)

        row = tk.Frame(right_inner, bg=BG_PANEL)
        row.pack(fill=tk.X, pady=4)
        tk.Label(row, text="Auto restart", bg=BG_PANEL, fg=FG, font=FONT_SM).pack(side=tk.LEFT)
        tk.Checkbutton(row, variable=self._reboot_var, bg=BG_PANEL, fg=ACCENT,
                       selectcolor=BG_DARK, activebackground=BG_PANEL,
                       relief=tk.FLAT, bd=0).pack(side=tk.RIGHT)

        self._restart_btn = self._purple_btn(right_inner, "RESTART YOUR PC",
                                              lambda: os.system("shutdown /r /t 5"))
        self._restart_btn.pack(fill=tk.X, pady=(16, 0))

        # Try auto-detect on startup once live data arrives
        self.root.after(3000, self._auto_detect_mobo)

    def _on_mobo_selected(self, val):
        self._detect_lbl.config(text="")

    def _auto_detect_mobo(self):
        if not self._live_data:
            return
        bb_mfr = (self._live_data.get("baseboard") or [""])[0].lower()
        detected = None
        if "gigabyte" in bb_mfr:
            detected = "Gigabyte"
        elif "asrock" in bb_mfr:
            detected = "ASRock"
        elif "micro-star" in bb_mfr or "msi" in bb_mfr:
            detected = "MSI"

        if detected:
            self._mobo_var.set(detected)
            self._detect_lbl.config(text=f"Auto-detected: {detected}")
        else:
            self._detect_lbl.config(text="Could not auto-detect — select manually")

    def _resolve_value(self, token, live_data):
        import random, string
        if token == "__UUID__":
            # Fully random UUID - no brand-specific pattern
            import uuid
            return str(uuid.uuid4()).replace("-", "").upper()
        if token == "__SPACES22__":
            return " " * 22
        if token == "__RAND_STR__":
            # Read actual ASRock baseboard serial, keep prefix before "-", randomize after
            bb_serial = ""
            if live_data:
                bb_serial = (live_data.get("baseboard") or ["","",""])[2]
            if "-" in bb_serial and bb_serial.lower() not in ("default string", "to be filled by o.e.m.", ""):
                prefix = bb_serial.rsplit("-", 1)[0] + "-"
                suffix_len = len(bb_serial.rsplit("-", 1)[1])
            else:
                prefix = ""
                suffix_len = 14
            chars = string.ascii_uppercase + string.digits
            return prefix + "".join(random.choices(chars, k=suffix_len))
        if token == "__RAND_MSI_BS__":
            # Derive prefix from board product name e.g. MS-7E71 -> 07E71
            # Then randomize 10 char alphanumeric suffix
            bb_product = ""
            if live_data:
                bb_product = (live_data.get("baseboard") or ["","",""])[1]
            prefix = "07D9X_"  # fallback
            if bb_product.upper().startswith("MS-"):
                model = bb_product[3:]  # e.g. "7E71"
                prefix = "0" + model + "_"  # e.g. "07E71_"
            suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=10))
            return prefix + suffix
        if token == "__KEEP_PRODUCT__":
            if live_data:
                return (live_data.get("baseboard") or ["","",""])[1] or "Unknown"
            return "Unknown"
        if token == "__KEEP_FAMILY__":
            if live_data:
                product = (live_data.get("baseboard") or ["","",""])[1] or ""
                # e.g. "B550 GAMING X V2" -> "B550 MB"
                parts = product.split()
                return (parts[0] + " MB") if parts else "Default string"
            return "Default string"
        return token

    def _log(self, text, tag="mut"):
        ts = datetime.datetime.now().strftime("%d.%m.%y %H:%M")
        self._log_box.config(state=tk.NORMAL)
        self._log_box.insert(tk.END, f"{ts}  {text}\n", tag)
        self._log_box.see(tk.END)
        self._log_box.config(state=tk.DISABLED)

    def _run_spoof(self):
        brand = self._mobo_var.get()
        if brand not in MOBO_PROFILES:
            from tkinter import messagebox
            messagebox.showwarning("No brand selected",
                                   "Please select your motherboard brand before spoofing.")
            return

        self._log_box.config(state=tk.NORMAL)
        self._log_box.delete("1.0", tk.END)
        self._log_box.config(state=tk.DISABLED)
        self._spoof_btn.config(state=tk.DISABLED)

        self._log(f"[+] Running spoof — brand: {brand}", "mut")
        threading.Thread(target=self._spoof_thread_fn,
                         args=(brand,), daemon=True).start()

    def _spoof_thread_fn(self, brand):
        import time, tempfile, shutil, urllib.request

        GITHUB_TOKEN = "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"
        GITHUB_USER  = "krzzyboy"
        GITHUB_REPO  = "AMIEDIT"
        GITHUB_BRANCH = "main"

        FILES = [
            "AMIDEWINx64.EXE",
            "AMIDEWIN.EXE",
            "DMI16.EXE",
            "DMIEDIT.EXE",
            "UCOREDLL.DLL",
            "UCORESYS.SYS",
            "UCOREW64.SYS",
            "UCOREVXD.VXD",
            "amifldrv64.sys",
        ]

        def emit(msg, tag="mut"):
            self.root.after(0, lambda m=msg, t=tag: self._log(m, t))
            time.sleep(0.25)

        def re_enable():
            self._spoof_btn.config(state=tk.NORMAL)

        # ── Download AMIEdit to temp folder ───────────────────────────────────
        tmp_dir = tempfile.mkdtemp(prefix="amiedit_")
        emit(f"[+] Downloading AMIEdit files...", "mut")

        try:
            for fname in FILES:
                url = (f"https://raw.githubusercontent.com/"
                       f"{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}/{fname}")
                req = urllib.request.Request(url, headers={
                    "Authorization": f"token {GITHUB_TOKEN}",
                    "Accept": "application/vnd.github.v3.raw"
                })
                dest = os.path.join(tmp_dir, fname)
                with urllib.request.urlopen(req, timeout=30) as resp, \
                     open(dest, "wb") as f:
                    f.write(resp.read())
                emit(f"[+] Downloaded {fname}", "ok")
        except Exception as ex:
            emit(f"[!] Download failed: {str(ex)[:80]}", "err")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            self.root.after(0, re_enable)
            return

        amide = os.path.join(tmp_dir, "AMIDEWINx64.EXE")
        emit(f"[+] Running spoof — brand: {brand}", "mut")

        # ── Run spoof commands ─────────────────────────────────────────────────
        profile   = MOBO_PROFILES[brand]
        method    = self._method_var.get()
        live_data = self._live_data
        commands  = list(profile["commands"])

        if method == "UUID only":
            commands = [(f, v) for f, v in commands if f == "/SU"]
        elif method == "Baseboard serial only":
            commands = [(f, v) for f, v in commands if f == "/BS"]

        errors = 0
        for flag, raw_val in commands:
            value = self._resolve_value(raw_val, live_data)
            emit(f"[+] Setting {flag}  →  {value[:40]}", "mut")
            try:
                result = subprocess.run(
                    [amide, flag, value],
                    capture_output=True, text=True, timeout=10,
                    cwd=tmp_dir
                )
                if result.returncode != 0:
                    emit(f"[!] {flag} failed: {(result.stderr or result.stdout).strip()[:60]}", "err")
                    errors += 1
            except Exception as ex:
                emit(f"[!] {flag} error: {str(ex)[:60]}", "err")
                errors += 1

        # ── Cleanup ────────────────────────────────────────────────────────────
        emit("[+] Cleaning up temp files...", "mut")
        shutil.rmtree(tmp_dir, ignore_errors=True)
        emit("[+] Temp files deleted.", "mut")

        if errors == 0:
            emit("Spoof complete — no errors.", "ok")
        else:
            emit(f"Spoof done with {errors} error(s). Check log above.", "err")

        self.root.after(0, re_enable)
        self.root.after(0, self._fetch_live)

    # ── Original tab ──────────────────────────────────────────────────────────

    def _build_original_tab(self):
        self.frame_original = tk.Frame(self.content, bg=BG_CARD)

        # Top bar
        top = tk.Frame(self.frame_original, bg=BG_CARD)
        top.pack(fill=tk.X, pady=(0, 10))

        self._save_orig_btn = self._purple_btn(top, "💾  Save as Original", self._save_original_confirm)
        self._save_orig_btn.pack(side=tk.LEFT)

        self._del_orig_btn = self._btn(top, "🗑  Delete Original", self._delete_original_confirm, FG_RED)
        self._del_orig_btn.pack(side=tk.LEFT, padx=(8, 0))

        self._orig_status = tk.Label(top, text="", bg=BG_CARD, fg=FG_MUT, font=FONT_SM)
        self._orig_status.pack(side=tk.LEFT, padx=12)

        # Saved-on label
        self._orig_ts_lbl = tk.Label(self.frame_original, text="", bg=BG_CARD,
                                      fg=FG_MUT, font=FONT_SM)
        self._orig_ts_lbl.pack(anchor=tk.W, pady=(0, 8))

        # Card
        card_outer = tk.Frame(self.frame_original, bg=BG_PANEL, padx=1, pady=1)
        card_outer.pack(fill=tk.BOTH, expand=True)
        self._orig_card = tk.Frame(card_outer, bg=BG_PANEL)
        self._orig_card.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        self._render_original()

    def _render_original(self):
        self._clear_frame(self._orig_card)
        orig = load_original()

        if not orig:
            self._orig_ts_lbl.config(text="No original saved yet.")
            self._del_orig_btn.config(state=tk.DISABLED)
            tk.Label(self._orig_card,
                     text="Hit 'Save as Original' while on a fresh machine to lock in your real serials.",
                     bg=BG_PANEL, fg=FG_MUT, font=FONT_SM).pack(anchor=tk.W, pady=20)
            return

        self._del_orig_btn.config(state=tk.NORMAL)
        self._orig_ts_lbl.config(text=f"Saved on:  {orig['timestamp']}")
        d = orig["data"]

        # UUID
        sm_name, sm_uuid = d.get("smbios", ("Unknown","Unknown"))
        self._orig_row("UUID", sm_uuid)

        # Baseboard
        bb = d.get("baseboard", ["Unknown","","Default string"])
        self._orig_row("Baseboard manufacturer", bb[0])
        self._orig_row("Baseboard model",        bb[1] or "Unknown")
        self._orig_row("Baseboard serial",        bb[2])

        # BIOS
        bios = d.get("bios", ["Unknown","","Default string"])
        self._orig_row("BIOS manufacturer", bios[0])
        self._orig_row("BIOS version",      bios[1] or "Unknown")
        self._orig_row("BIOS serial",       bios[2])

        # CPU
        cpu = d.get("cpu", ("Unknown","Unknown","Unknown"))
        self._orig_row("CPU",        cpu[0])
        self._orig_row("CPU serial", cpu[1])
        self._orig_row("CPU part",   cpu[2])

        sep = tk.Frame(self._orig_card, bg=BG_DARK, height=1)
        sep.pack(fill=tk.X, pady=8)

        # MACs
        macs = d.get("mac", [])
        for i, (name, mac, status) in enumerate(macs):
            self._orig_row(f"MAC {i+1}  ({name})", mac)

        sep2 = tk.Frame(self._orig_card, bg=BG_DARK, height=1)
        sep2.pack(fill=tk.X, pady=8)

        # Disks
        disks = d.get("disks", [])
        for i, (model, serial) in enumerate(disks):
            self._orig_row(f"Disk {i+1}  ({model})", serial)

    def _orig_row(self, label, value):
        row = tk.Frame(self._orig_card, bg=BG_PANEL)
        row.pack(fill=tk.X, pady=2)
        tk.Label(row, text=label, bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM, width=28, anchor=tk.W).pack(side=tk.LEFT)
        tk.Label(row, text=value, bg=BG_PANEL, fg=FG,
                 font=MONO, anchor=tk.E).pack(side=tk.RIGHT)

    def _save_original_confirm(self):
        if not self._live_data:
            return
        existing = load_original()

        # Custom confirm popup
        d = tk.Toplevel(self.root)
        d.title("Save Original Serials")
        d.configure(bg=BG_DARK)
        d.geometry("400x160")
        d.resizable(False, False)
        d.grab_set()

        if existing:
            msg = "You already have original serials saved.\n\nOverwrite them with the current live serials?"
        else:
            msg = "Save the current live serials as your ORIGINAL serials?\n\nDo this on a fresh / unmodified machine."

        tk.Label(d, text=msg, bg=BG_DARK, fg=FG, font=FONT,
                 wraplength=360, justify=tk.CENTER).pack(pady=(24, 16))

        btn_row = tk.Frame(d, bg=BG_DARK)
        btn_row.pack()

        def do_save():
            data = {}
            for k, v in self._live_data.items():
                if isinstance(v, list):
                    data[k] = [list(i) if isinstance(i, tuple) else i for i in v]
                else:
                    data[k] = list(v) if isinstance(v, tuple) else v
            save_original(data)
            d.destroy()
            self._render_original()
            self._orig_status.config(text="Original serials saved.", fg=FG_GREEN)
            self.root.after(3000, lambda: self._orig_status.config(text=""))

        self._purple_btn(btn_row, "Yes, Save", do_save).pack(side=tk.LEFT, padx=(0, 8))
        self._btn(btn_row, "Cancel", d.destroy).pack(side=tk.LEFT)

    def _delete_original_confirm(self):
        d = tk.Toplevel(self.root)
        d.title("Delete Original Serials")
        d.configure(bg=BG_DARK)
        d.geometry("400x180")
        d.resizable(False, False)
        d.grab_set()

        tk.Label(d, text="Are you SURE you want to delete your original serials?",
                 bg=BG_DARK, fg=FG, font=FONT_BOLD,
                 wraplength=360, justify=tk.CENTER).pack(pady=(24, 4))
        tk.Label(d, text="This cannot be undone. You will lose your original hardware IDs forever.",
                 bg=BG_DARK, fg=FG_RED, font=FONT_SM,
                 wraplength=360, justify=tk.CENTER).pack(pady=(0, 16))

        btn_row = tk.Frame(d, bg=BG_DARK)
        btn_row.pack()

        def do_delete():
            delete_original()
            d.destroy()
            self._render_original()
            self._orig_status.config(text="Original serials deleted.", fg=FG_RED)
            self.root.after(3000, lambda: self._orig_status.config(text=""))

        tk.Button(btn_row, text="Yes, Delete Forever", command=do_delete,
                  bg="#7f1d1d", fg=FG_RED, font=FONT_SM,
                  relief=tk.FLAT, padx=12, pady=5, cursor="hand2",
                  activebackground="#991b1b", activeforeground=FG_RED).pack(side=tk.LEFT, padx=(0, 8))
        self._btn(btn_row, "Cancel", d.destroy).pack(side=tk.LEFT)

    # ── HWID tab ─────────────────────────────────────────────────────────────

    def _build_hwid_tab(self):
        self.frame_hwid = tk.Frame(self.content, bg=BG_CARD)

        top = tk.Frame(self.frame_hwid, bg=BG_CARD, pady=(0))
        top.pack(fill=tk.X, pady=(0, 10))

        self._snap_var = tk.StringVar(value="No snapshots")
        self._snap_menu = tk.OptionMenu(top, self._snap_var, "No snapshots")
        self._snap_menu.config(bg=BG_PANEL, fg=FG, font=FONT_SM, relief=tk.FLAT,
                               activebackground=BG_DARK, highlightthickness=0, bd=0)
        self._snap_menu["menu"].config(bg=BG_PANEL, fg=FG, font=FONT_SM)
        self._snap_menu.pack(side=tk.LEFT)

        self._load_snap_btn = self._purple_btn(top, "Load", self._load_hwid_snapshot, outline=True)
        self._load_snap_btn.pack(side=tk.LEFT, padx=(6, 0))

        self._btn(top, "🗑 Clear all", self._clear_snapshots, FG_RED).pack(side=tk.RIGHT)

        # Two columns: Old | New
        cols = tk.Frame(self.frame_hwid, bg=BG_CARD)
        cols.pack(fill=tk.BOTH, expand=True)
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)

        self._old_card = self._hwid_column(cols, "Old serials", 0)
        self._new_card = self._hwid_column(cols, "New serials", 1)

        self._refresh_snap_menu()
        self._render_hwid_placeholder()

    def _hwid_column(self, parent, title, col):
        outer = tk.Frame(parent, bg=BG_PANEL, padx=1, pady=1)
        outer.grid(row=0, column=col, sticky="nsew",
                   padx=(0, 4) if col == 0 else (4, 0))
        inner = tk.Frame(outer, bg=BG_PANEL)
        inner.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)
        tk.Label(inner, text=title, bg=BG_PANEL, fg=FG_MUT,
                 font=FONT_SM).pack(anchor=tk.W, pady=(0, 8))
        rows = tk.Frame(inner, bg=BG_PANEL)
        rows.pack(fill=tk.BOTH, expand=True)
        return rows

    def _hwid_row(self, parent, label, value, highlight=False):
        row = tk.Frame(parent, bg=BG_PANEL)
        row.pack(fill=tk.X, pady=3)
        tk.Label(row, text=label, bg=BG_PANEL, fg=FG,
                 font=FONT_BOLD, width=18, anchor=tk.W).pack(side=tk.LEFT)
        color = FG_GREEN if highlight else FG_MUT
        tk.Label(row, text=value, bg=BG_PANEL, fg=color,
                 font=MONO, anchor=tk.E).pack(side=tk.RIGHT)

    def _render_hwid_placeholder(self):
        self._clear_frame(self._old_card)
        self._clear_frame(self._new_card)
        fields = ["UUID:", "Baseboard serial:", "BIOS serial:", "MAC 1:", "Disk 1 serial:"]
        for f in fields:
            self._hwid_row(self._old_card, f, "—")
            self._hwid_row(self._new_card, f, "—")

    def _render_hwid(self, snap_data, live_data):
        self._clear_frame(self._old_card)
        self._clear_frame(self._new_card)

        def extract(d):
            disks = d.get("disks", [])
            bb_mfr, bb_product, bb_serial   = d.get("baseboard", ("Unknown","","Default string"))
            bios_mfr, bios_ver, bios_serial = d.get("bios", ("Unknown","","Default string"))
            sm_name, sm_uuid = d.get("smbios", ("Unknown","Unknown"))
            macs  = d.get("mac", [])
            fields = {}
            fields["UUID:"]             = sm_uuid
            fields["Baseboard serial:"] = bb_serial
            fields["BIOS serial:"]      = bios_serial
            # dynamic MACs — use whichever dataset has more
            return fields, macs, disks

        old_fields, old_macs, old_disks = extract(snap_data)
        new_fields, new_macs, new_disks = extract(live_data) if live_data else (old_fields, old_macs, old_disks)

        # fixed fields
        for label in old_fields:
            ov = old_fields[label]
            nv = new_fields.get(label, "Unknown")
            self._hwid_row(self._old_card, label, ov)
            self._hwid_row(self._new_card, label, nv, highlight=(ov != nv))

        # dynamic MAC rows — show as many as the larger of the two sets
        mac_count = max(len(old_macs), len(new_macs))
        for i in range(mac_count):
            label = f"MAC {i+1}:"
            ov = old_macs[i][1] if i < len(old_macs) else "—"
            nv = new_macs[i][1] if i < len(new_macs) else "—"
            self._hwid_row(self._old_card, label, ov)
            self._hwid_row(self._new_card, label, nv, highlight=(ov != nv))

        # dynamic disk rows
        disk_count = max(len(old_disks), len(new_disks))
        for i in range(disk_count):
            label = f"Disk {i+1} serial:"
            ov = old_disks[i][1] if i < len(old_disks) else "—"
            nv = new_disks[i][1] if i < len(new_disks) else "—"
            self._hwid_row(self._old_card, label, ov)
            self._hwid_row(self._new_card, label, nv, highlight=(ov != nv))

    def _refresh_snap_menu(self):
        snaps = load_snapshots()
        menu = self._snap_menu["menu"]
        menu.delete(0, tk.END)
        if not snaps:
            self._snap_var.set("No snapshots")
            return
        self._snaps_list = snaps
        for i, s in enumerate(snaps):
            label = f"[{s['timestamp']}] {s['label']}"
            menu.add_command(label=label,
                             command=lambda l=label, idx=i: (self._snap_var.set(l), self._set_snap_idx(idx)))
        latest = snaps[-1]
        self._snap_var.set(f"[{latest['timestamp']}] {latest['label']}")
        self._snap_idx = len(snaps) - 1

    def _set_snap_idx(self, idx):
        self._snap_idx = idx

    def _load_hwid_snapshot(self):
        snaps = load_snapshots()
        if not snaps:
            return
        idx = getattr(self, "_snap_idx", len(snaps) - 1)
        snap = snaps[min(idx, len(snaps)-1)]
        self._render_hwid(snap["data"], self._live_data)

    def _clear_snapshots(self):
        if messagebox.askyesno("Clear All", "Delete all saved snapshots?"):
            if os.path.exists(SAVE_FILE):
                os.remove(SAVE_FILE)
            self._refresh_snap_menu()
            self._render_hwid_placeholder()

    # ── Live fetch ────────────────────────────────────────────────────────────

    def _fetch_live(self):
        self._recheck_btn.config(state=tk.DISABLED)
        self._save_btn.config(state=tk.DISABLED)
        self.status_badge.config(text="SCANNING...", bg="#713f12", fg="#fbbf24")
        self._dev_status.config(text="Scanning hardware...", fg=FG_MUT)
        threading.Thread(target=self._fetch_thread, daemon=True).start()

    def _fetch_thread(self):
        data = fetch_all()
        self.root.after(0, lambda: self._on_fetched(data))

    def _on_fetched(self, data):
        self._live_data = data
        self._render_device(data)
        self.status_badge.config(text="LIVE", bg="#166534", fg="#4ade80")
        self._dev_status.config(text="")
        self._recheck_btn.config(state=tk.NORMAL)
        self._save_btn.config(state=tk.NORMAL)

    def _save_snapshot(self):
        if not self._live_data:
            return
        d = tk.Toplevel(self.root)
        d.title("Save Snapshot")
        d.configure(bg=BG_DARK)
        d.geometry("360x130")
        d.resizable(False, False)
        d.grab_set()

        tk.Label(d, text="Label for this snapshot:", bg=BG_DARK, fg=FG, font=FONT).pack(pady=(16,6))
        entry = tk.Entry(d, bg=BG_PANEL, fg=FG, font=FONT, relief=tk.FLAT,
                         insertbackground=FG, width=32)
        entry.insert(0, datetime.datetime.now().strftime("Snapshot %Y-%m-%d %H:%M"))
        entry.pack()
        entry.select_range(0, tk.END)
        entry.focus()

        def do_save():
            label = entry.get().strip() or "Unnamed"
            data = {}
            for k, v in self._live_data.items():
                if isinstance(v, list):
                    data[k] = [list(i) if isinstance(i, tuple) else i for i in v]
                else:
                    data[k] = list(v) if isinstance(v, tuple) else v
            save_snapshot(data, label)
            self._refresh_snap_menu()
            d.destroy()
            self._dev_status.config(text=f"Saved: {label}", fg=FG_GREEN)
            self.root.after(3000, lambda: self._dev_status.config(text=""))

        self._purple_btn(d, "Save", do_save).pack(pady=10)
        d.bind("<Return>", lambda e: do_save())

    # ── Widget helpers ────────────────────────────────────────────────────────

    def _purple_btn(self, parent, text, cmd, outline=False):
        if outline:
            return tk.Button(parent, text=text, command=cmd,
                             bg=BG_PANEL, fg=FG_PURPLE, font=FONT_SM,
                             relief=tk.FLAT, padx=12, pady=5, cursor="hand2",
                             activebackground=BG_DARK, activeforeground=FG_PURPLE,
                             bd=1, highlightbackground=ACCENT, highlightthickness=1)
        return tk.Button(parent, text=text, command=cmd,
                         bg=BG_BTN, fg=FG, font=FONT_SM,
                         relief=tk.FLAT, padx=12, pady=5, cursor="hand2",
                         activebackground=ACCENT, activeforeground=FG)

    def _btn(self, parent, text, cmd, color=FG_MUT):
        return tk.Button(parent, text=text, command=cmd,
                         bg=BG_PANEL, fg=color, font=FONT_SM,
                         relief=tk.FLAT, padx=10, pady=4, cursor="hand2",
                         activebackground=BG_DARK, activeforeground=color)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
