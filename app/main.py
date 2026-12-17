#!/usr/bin/env python3
"""
Ghaith Tools Suite 3.1 — جناح أدوات صيانة الهواتف الكامل
من تطوير غيث طالب.
لوحة تحكم + كتالوج أدوات + أدوات مدمجة أصلية + سجل صيانة
+ فحص تحديثات + نظام ترخيص خاص.
لا يحتوي على أدوات طرف ثالث ولا يتجاوز ترخيص أي برنامج؛
المستخدم يضيف أدواته التي يملكها قانونياً.
"""
import base64
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from tkinter import filedialog, messagebox, ttk

import license_core

APP_NAME = "Ghaith Tools Suite"
APP_VERSION = "3.1.0"
APP_AUTHOR = "غيث طالب"
CATEGORIES = ["الكل", "المفضلة", "سامسونج", "شاومي", "هواوي", "آيفون", "أدوات عامة"]
ACCENTS = {"أحمر": "#e94560", "أزرق": "#3a86ff", "أخضر": "#2ec4b6",
           "بنفسجي": "#8338ec", "برتقالي": "#fb8500"}
TRIAL_DAYS = 14
LICENSE_PUBLIC_KEY = bytes.fromhex(
    "fa39dd82ca7a023dcfb4fab9a289b6b79b67a4b06fbb8976a6cff2c2b228e3a6")

BG = "#12141c"
PANEL = "#1b1e2a"
CARD = "#232737"
TEXT = "#f2f3f7"
MUTED = "#9aa3b8"
GREEN = "#4caf50"
YELLOW = "#ffc107"

# كتالوج بداية: أدوات رسمية/معروفة، المستخدم يعيّن مسار نسخته أو يزور الموقع الرسمي
DEFAULT_CATALOG = [
    {"name": "Samsung Smart Switch", "category": "سامسونج",
     "desc": "نقل البيانات والنسخ الاحتياطي والتحديث الرسمي",
     "url": "https://www.samsung.com/us/support/owners/app/smart-switch"},
    {"name": "Frija", "category": "سامسونج",
     "desc": "تحميل السوفتوير الرسمي لأجهزة سامسونج",
     "url": "https://github.com/SlackingVeteran/frija"},
    {"name": "Odin3", "category": "سامسونج",
     "desc": "تفليش السوفتوير الرسمي لأجهزة سامسونج",
     "url": ""},
    {"name": "Xiaomi MiFlash", "category": "شاومي",
     "desc": "تفليش الروم الرسمي لأجهزة شاومي",
     "url": "https://xiaomiflashtool.com/"},
    {"name": "SP Flash Tool", "category": "أدوات عامة",
     "desc": "تفليش أجهزة ميدياتك بالسوفتوير الرسمي",
     "url": "https://spflashtool.com/"},
    {"name": "QPST / QFIL", "category": "أدوات عامة",
     "desc": "أدوات كوالكوم الرسمية للصيانة والتفليش",
     "url": "https://www.qualcomm.com/"},
    {"name": "HiSuite", "category": "هواوي",
     "desc": "إدارة ونسخ احتياطي وتحديث أجهزة هواوي رسمياً",
     "url": "https://consumer.huawei.com/en/support/hisuite/"},
    {"name": "Apple Devices / iTunes", "category": "آيفون",
     "desc": "استعادة وتحديث ونسخ احتياطي للآيفون رسمياً",
     "url": "https://support.apple.com/itunes"},
    {"name": "3uTools", "category": "آيفون",
     "desc": "إدارة ملفات ومعلومات أجهزة آبل",
     "url": "https://www.3u.com/"},
    {"name": "ADB & Fastboot", "category": "أدوات عامة",
     "desc": "أدوات أندرويد الرسمية من غوغل للتشخيص",
     "url": "https://developer.android.com/tools/releases/platform-tools"},
]


def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    folder = os.path.join(base, "GhaithToolsSuite")
    os.makedirs(folder, exist_ok=True)
    return folder


def resource_path(*parts):
    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, *parts)


def hardware_id():
    raw = ""
    if sys.platform.startswith("win"):
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"SOFTWARE\Microsoft\Cryptography")
            raw = winreg.QueryValueEx(key, "MachineGuid")[0]
        except OSError:
            raw = ""
    if not raw:
        raw = f"{platform.node()}-{uuid.getnode()}"
    digest = hashlib.sha256(raw.encode()).hexdigest().upper()[:16]
    return "-".join(digest[i:i + 4] for i in range(0, 16, 4))


class JsonStore:
    def __init__(self, filename, default):
        self.path = os.path.join(app_dir(), filename)
        self.default = default
        self.data = self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return json.loads(json.dumps(self.default))

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)


def parse_version(v):
    parts = []
    for piece in str(v).strip().lstrip("v").split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def imei_valid(imei):
    """التحقق من صحة رقم IMEI بخوارزمية Luhn (تشخيص فقط)."""
    digits = "".join(ch for ch in str(imei) if ch.isdigit())
    if len(digits) != 15:
        return False, "يجب أن يتكون IMEI من 15 رقماً"
    total = 0
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    if total % 10 == 0:
        return True, "رقم IMEI صحيح البنية ✓"
    return False, "رقم IMEI غير صحيح (فشل فحص Luhn)"


def file_hashes(path):
    md5, sha = hashlib.md5(), hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            md5.update(chunk)
            sha.update(chunk)
    return md5.hexdigest(), sha.hexdigest()


class License:
    def __init__(self, settings):
        self.settings = settings
        key = settings.data.get("license_key", "")
        self.payload = self.check(key)[0] if key else None

    @staticmethod
    def check(key):
        try:
            prefix, payload_b64, sig_b64 = key.strip().split(".")
            if prefix != "GTS1":
                return None, "صيغة المفتاح غير صحيحة"
            pad = lambda s: s + "=" * (-len(s) % 4)
            payload_raw = base64.urlsafe_b64decode(pad(payload_b64))
            signature = base64.urlsafe_b64decode(pad(sig_b64))
            payload = json.loads(payload_raw.decode("utf-8"))
        except Exception:
            return None, "صيغة المفتاح غير صحيحة"
        if not license_core.verify(signature, payload_raw, LICENSE_PUBLIC_KEY):
            return None, "المفتاح غير صالح (توقيع غير صحيح)"
        if payload.get("hwid") not in ("*", hardware_id()):
            return None, "هذا المفتاح مخصص لجهاز آخر"
        expiry = payload.get("expiry", "lifetime")
        if expiry != "lifetime":
            try:
                if datetime.date.today() > datetime.date.fromisoformat(expiry):
                    return None, f"انتهى الترخيص بتاريخ {expiry}"
            except ValueError:
                return None, "تاريخ انتهاء غير صالح في المفتاح"
        return payload, None

    def activate(self, key):
        payload, err = self.check(key)
        if err:
            return err
        self.settings.data["license_key"] = key.strip()
        self.settings.save()
        self.payload = payload
        return None

    def trial_days_left(self):
        first = self.settings.data.get("first_run")
        if not first:
            first = datetime.date.today().isoformat()
            self.settings.data["first_run"] = first
            self.settings.save()
        elapsed = (datetime.date.today() - datetime.date.fromisoformat(first)).days
        return TRIAL_DAYS - elapsed

    @property
    def active(self):
        return self.payload is not None or self.trial_days_left() > 0

    def status_text(self):
        if self.payload:
            expiry = self.payload.get("expiry", "lifetime")
            when = "مدى الحياة" if expiry == "lifetime" else f"حتى {expiry}"
            return (f"مفعّل ✓ {self.payload.get('edition','Pro')} — "
                    f"{self.payload.get('name','')} ({when})")
        left = self.trial_days_left()
        return (f"نسخة تجريبية — باقي {left} يوم" if left > 0
                else "انتهت الفترة التجريبية — فعّل التطبيق للمتابعة")


class App(tk.Tk):
    PAGES = ["🏠 الرئيسية", "🧰 الأدوات", "🔧 أدوات مدمجة",
             "🧾 سجل الصيانة", "⚙ الإعدادات والتفعيل"]

    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("1080x680")
        self.minsize(900, 560)
        self.configure(bg=BG)
        self.settings = JsonStore("settings.json", {
            "accent": "أحمر", "update_url": "", "license_key": "",
            "first_run": "", "recent": []})
        self.accent = ACCENTS.get(self.settings.data.get("accent"), ACCENTS["أحمر"])
        self.license = License(self.settings)
        self.tools_store = JsonStore("tools.json", [])
        if not isinstance(self.tools_store.data, list) or not self.tools_store.data:
            self.tools_store.data = [dict(t, path="", icon="", favorite=False)
                                     for t in DEFAULT_CATALOG]
            self.tools_store.save()
        self.repairs = JsonStore("repairs.json", [])
        if not isinstance(self.repairs.data, list):
            self.repairs.data = []
        self.category = "الكل"
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_tools())
        self._images = []
        self.page_frames = {}
        self._build_ui()
        self.show_page(self.PAGES[0])
        if self.settings.data.get("update_url"):
            self.after(1500, lambda: self.check_updates(silent=True))

    # ---------------- هيكل الواجهة ----------------
    def _build_ui(self):
        header = tk.Frame(self, bg=PANEL, height=68)
        header.pack(fill="x")
        logo_path = resource_path("assets", "logo.png")
        if os.path.isfile(logo_path):
            try:
                logo = tk.PhotoImage(file=logo_path).subsample(10, 10)
                self._images.append(logo)
                tk.Label(header, image=logo, bg=PANEL).pack(side="left", padx=(14, 4), pady=8)
            except tk.TclError:
                pass
        tk.Label(header, text=APP_NAME, bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).pack(side="left", padx=6, pady=16)
        tk.Label(header, text=f"v{APP_VERSION}  •  {APP_AUTHOR}", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10)).pack(side="left", pady=20)
        self.license_badge = tk.Label(
            header, text=self.license.status_text(), bg=CARD,
            fg=GREEN if self.license.payload else YELLOW,
            font=("Segoe UI", 10, "bold"), padx=12, pady=6)
        self.license_badge.pack(side="right", padx=14, pady=16)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        sidebar = tk.Frame(body, bg=PANEL, width=200)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.nav_buttons = {}
        for page in self.PAGES:
            btn = tk.Button(sidebar, text=page, bg=PANEL, fg=TEXT, relief="flat",
                            anchor="w", font=("Segoe UI", 12), padx=16, pady=12,
                            command=lambda p=page: self.show_page(p))
            btn.pack(fill="x")
            self.nav_buttons[page] = btn
        tk.Label(sidebar, text=f"© {APP_AUTHOR}\nجميع الحقوق محفوظة", bg=PANEL,
                 fg=MUTED, font=("Segoe UI", 9), padx=14, pady=12,
                 justify="left").pack(side="bottom", fill="x")

        self.content = tk.Frame(body, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        builders = [self._page_home, self._page_tools, self._page_builtins,
                    self._page_repairs, self._page_settings]
        for page, build in zip(self.PAGES, builders):
            frame = tk.Frame(self.content, bg=BG)
            self.page_frames[page] = frame
            build(frame)

        self.status = tk.Label(self, text="", bg=PANEL, fg=MUTED, anchor="w",
                               font=("Segoe UI", 10), padx=14, pady=6)
        self.status.pack(fill="x", side="bottom")
        self._set_status("جاهز")

    def _set_status(self, text):
        self.status.configure(
            text=f"{text}   •   {self.license.status_text()}   •   © {APP_AUTHOR}")
        self.license_badge.configure(
            text=self.license.status_text(),
            fg=GREEN if self.license.payload else YELLOW)

    def show_page(self, page):
        for name, frame in self.page_frames.items():
            frame.pack_forget()
            self.nav_buttons[name].configure(
                bg=self.accent if name == page else PANEL)
        self.page_frames[page].pack(fill="both", expand=True, padx=16, pady=14)
        if page == self.PAGES[0]:
            self.refresh_home()
        elif page == self.PAGES[1]:
            self.refresh_tools()
        elif page == self.PAGES[3]:
            self.refresh_repairs()

    def _scroll_area(self, parent):
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw", width=760)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return inner

    def _btn(self, parent, text, command, primary=False, **kw):
        return tk.Button(parent, text=text, command=command, relief="flat",
                         bg=self.accent if primary else CARD,
                         fg="white" if primary else TEXT,
                         font=("Segoe UI", 11, "bold" if primary else "normal"),
                         padx=14, pady=7, **kw)

    # ---------------- الرئيسية ----------------
    def _page_home(self, frame):
        tk.Label(frame, text="مرحباً بك في جناح أدواتك", bg=BG, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", pady=(4, 2))
        tk.Label(frame, text="كل أدوات الصيانة التي تملكها، وأدوات مدمجة أصلية، وسجل زبائنك — في مكان واحد.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 16))
        self.home_stats = tk.Frame(frame, bg=BG)
        self.home_stats.pack(fill="x")
        tk.Label(frame, text="تشغيل سريع — المفضلة والأخيرة", bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(22, 8))
        self.home_quick = tk.Frame(frame, bg=BG)
        self.home_quick.pack(fill="x")
        tk.Label(frame, text="إجراءات سريعة", bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(22, 8))
        row = tk.Frame(frame, bg=BG)
        row.pack(fill="x")
        self._btn(row, "🧰 كل الأدوات", lambda: self.show_page(self.PAGES[1]),
                  primary=True).pack(side="left", padx=(0, 8))
        self._btn(row, "🔧 فحص الأجهزة المتصلة", self.builtin_devices).pack(side="left", padx=8)
        self._btn(row, "🧾 سجل الصيانة", lambda: self.show_page(self.PAGES[3])).pack(side="left", padx=8)
        self._btn(row, "🔄 فحص التحديثات", lambda: self.check_updates()).pack(side="left", padx=8)

    def refresh_home(self):
        for child in self.home_stats.winfo_children():
            child.destroy()
        ready = sum(1 for t in self.tools if t.get("path") and os.path.isfile(t["path"]))
        open_repairs = sum(1 for r in self.repairs.data if r.get("status") != "تم التسليم")
        stats = [(str(len(self.tools)), "أداة في الكتالوج"),
                 (str(ready), "أداة جاهزة للتشغيل"),
                 (str(open_repairs), "جهاز قيد الصيانة"),
                 (self.license.status_text().split("—")[0].strip(), "حالة الترخيص")]
        for value, label in stats:
            card = tk.Frame(self.home_stats, bg=CARD, padx=18, pady=14)
            card.pack(side="left", expand=True, fill="x", padx=5)
            tk.Label(card, text=value, bg=CARD, fg=self.accent,
                     font=("Segoe UI", 17, "bold")).pack()
            tk.Label(card, text=label, bg=CARD, fg=MUTED,
                     font=("Segoe UI", 10)).pack()
        for child in self.home_quick.winfo_children():
            child.destroy()
        names = list(dict.fromkeys(
            self.settings.data.get("recent", []) +
            [t["name"] for t in self.tools if t.get("favorite")]))[:8]
        shown = 0
        for name in names:
            tool = next((t for t in self.tools if t["name"] == name), None)
            if tool and tool.get("path") and os.path.isfile(tool["path"]):
                self._btn(self.home_quick, f"▶ {name}",
                          lambda t=tool: self.launch(t)).pack(side="left", padx=4, pady=4)
                shown += 1
        if not shown:
            tk.Label(self.home_quick,
                     text="عيّن مسار أداة من صفحة الأدوات وستظهر هنا للتشغيل السريع.",
                     bg=BG, fg=MUTED, font=("Segoe UI", 11)).pack(anchor="w")

    # ---------------- الأدوات ----------------
    @property
    def tools(self):
        return self.tools_store.data

    def _page_tools(self, frame):
        top = tk.Frame(frame, bg=BG)
        top.pack(fill="x", pady=(0, 10))
        tk.Label(top, text="بحث:", bg=BG, fg=MUTED,
                 font=("Segoe UI", 11)).pack(side="left")
        tk.Entry(top, textvariable=self.search_var, bg=CARD, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 11)
                 ).pack(side="left", fill="x", expand=True, padx=8, ipady=5)
        self._btn(top, "＋ إضافة أداة", self.add_tool_dialog,
                  primary=True).pack(side="left")
        chips = tk.Frame(frame, bg=BG)
        chips.pack(fill="x", pady=(0, 10))
        self.chip_buttons = {}
        for cat in CATEGORIES:
            btn = tk.Button(chips, text=cat, bg=CARD, fg=TEXT, relief="flat",
                            font=("Segoe UI", 10, "bold"), padx=12, pady=5,
                            command=lambda c=cat: self.set_category(c))
            btn.pack(side="left", padx=3)
            self.chip_buttons[cat] = btn
        self.tools_area = self._scroll_area(frame)

    def set_category(self, cat):
        self.category = cat
        self.refresh_tools()

    def visible_tools(self):
        q = self.search_var.get().strip().lower()
        out = []
        for t in self.tools:
            if self.category == "المفضلة" and not t.get("favorite"):
                continue
            if self.category not in ("الكل", "المفضلة") and t.get("category") != self.category:
                continue
            if q and q not in t.get("name", "").lower():
                continue
            out.append(t)
        return out

    def refresh_tools(self):
        if not hasattr(self, "tools_area"):
            return
        for cat, btn in self.chip_buttons.items():
            btn.configure(bg=self.accent if cat == self.category else CARD)
        for child in self.tools_area.winfo_children():
            child.destroy()
        tools = self.visible_tools()
        if not tools:
            tk.Label(self.tools_area, text="لا توجد أدوات مطابقة.",
                     bg=BG, fg=MUTED, font=("Segoe UI", 12), pady=30).pack()
        for tool in tools:
            self._tool_card(tool)

    def _tool_card(self, tool):
        card = tk.Frame(self.tools_area, bg=CARD, padx=14, pady=12)
        card.pack(fill="x", pady=5)
        icon_path = tool.get("icon", "")
        if icon_path and os.path.isfile(icon_path):
            try:
                img = tk.PhotoImage(file=icon_path)
                factor = max(1, img.width() // 44)
                if factor > 1:
                    img = img.subsample(factor, factor)
                self._images.append(img)
                tk.Label(card, image=img, bg=CARD).pack(side="left", padx=(0, 6))
            except tk.TclError:
                pass
        else:
            letter = (tool.get("name", "?")[:1]).upper()
            tk.Label(card, text=letter, bg=self.accent, fg="white", width=3,
                     font=("Segoe UI", 16, "bold"), pady=8).pack(side="left", padx=(0, 6))
        star = "★" if tool.get("favorite") else "☆"
        tk.Button(card, text=star, bg=CARD, fg=YELLOW, relief="flat",
                  font=("Segoe UI", 14), command=lambda: self.toggle_favorite(tool)
                  ).pack(side="left")
        info = tk.Frame(card, bg=CARD)
        info.pack(side="left", fill="x", expand=True, padx=8)
        ready = bool(tool.get("path")) and os.path.isfile(tool["path"])
        tk.Label(info, text=tool.get("name", "بدون اسم"), bg=CARD, fg=TEXT,
                 font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x")
        detail = tool.get("desc") or tool.get("path", "")
        tk.Label(info, text=f"{tool.get('category','أدوات عامة')}  •  "
                            f"{'جاهزة للتشغيل' if ready else 'غير معيّنة بعد'}"
                            f"{'  •  ' + detail if detail else ''}",
                 bg=CARD, fg=GREEN if ready else MUTED,
                 font=("Segoe UI", 10), anchor="w", wraplength=430,
                 justify="left").pack(fill="x")
        if ready:
            self._btn(card, "▶ تشغيل", lambda: self.launch(tool),
                      primary=True).pack(side="right", padx=4)
            self._btn(card, "المجلد", lambda: self.open_folder(tool)).pack(side="right", padx=4)
        else:
            self._btn(card, "تعيين المسار", lambda: self.set_tool_path(tool),
                      primary=True).pack(side="right", padx=4)
            if tool.get("url"):
                self._btn(card, "الموقع الرسمي",
                          lambda u=tool["url"]: webbrowser.open(u)).pack(side="right", padx=4)
        self._btn(card, "حذف", lambda: self.delete_tool(tool)).pack(side="right", padx=4)

    def launch(self, tool):
        if not self.license.active:
            messagebox.showwarning(APP_NAME,
                                   "انتهت الفترة التجريبية.\nفعّل التطبيق من الإعدادات للمتابعة.")
            self.show_page(self.PAGES[4])
            return
        path = tool.get("path", "")
        if not os.path.isfile(path):
            messagebox.showerror(APP_NAME, "ملف الأداة غير موجود في هذا المسار.")
            return
        try:
            subprocess.Popen([path], cwd=os.path.dirname(path))
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"تعذر التشغيل:\n{exc}")
            return
        recent = [tool["name"]] + [n for n in self.settings.data.get("recent", [])
                                   if n != tool["name"]]
        self.settings.data["recent"] = recent[:8]
        self.settings.save()
        self._set_status(f"تم تشغيل: {tool['name']}")

    def open_folder(self, tool):
        folder = os.path.dirname(tool.get("path", ""))
        if folder and os.path.isdir(folder):
            if sys.platform.startswith("win"):
                os.startfile(folder)
            else:
                subprocess.Popen(["xdg-open", folder])

    def set_tool_path(self, tool):
        path = filedialog.askopenfilename(
            title=f"اختر ملف {tool.get('name','الأداة')}",
            filetypes=[("برامج ويندوز", "*.exe"), ("كل الملفات", "*.*")])
        if path:
            tool["path"] = path
            self.tools_store.save()
            self.refresh_tools()
            self._set_status(f"تم تعيين مسار: {tool['name']}")

    def toggle_favorite(self, tool):
        tool["favorite"] = not tool.get("favorite")
        self.tools_store.save()
        self.refresh_tools()

    def delete_tool(self, tool):
        if messagebox.askyesno(APP_NAME, f"حذف «{tool.get('name','')}» من القائمة؟\nلن يُحذف ملف الأداة نفسه."):
            self.tools_store.data = [t for t in self.tools if t is not tool]
            self.tools_store.save()
            self.refresh_tools()

    def add_tool_dialog(self):
        path = filedialog.askopenfilename(
            title="اختر ملف الأداة",
            filetypes=[("برامج ويندوز", "*.exe"), ("كل الملفات", "*.*")])
        if not path:
            return
        name = os.path.splitext(os.path.basename(path))[0]
        win = tk.Toplevel(self)
        win.title("إضافة أداة")
        win.configure(bg=PANEL)
        win.geometry("440x340")
        win.transient(self)
        win.grab_set()
        tk.Label(win, text="اسم الأداة:", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=(16, 4))
        name_var = tk.StringVar(value=name)
        tk.Entry(win, textvariable=name_var, bg=CARD, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 11)).pack(fill="x", padx=16, ipady=5)
        tk.Label(win, text="التصنيف:", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=(14, 4))
        cat_var = tk.StringVar(value="أدوات عامة")
        ttk.Combobox(win, textvariable=cat_var, values=CATEGORIES[2:],
                     state="readonly").pack(fill="x", padx=16)
        icon_var = tk.StringVar(value="")
        tk.Label(win, text="أيقونة الأداة (PNG اختياري):", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=(14, 4))
        row = tk.Frame(win, bg=PANEL)
        row.pack(fill="x", padx=16)
        tk.Entry(row, textvariable=icon_var, bg=CARD, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 10)
                 ).pack(side="left", fill="x", expand=True, ipady=4)
        tk.Button(row, text="اختيار…", bg=CARD, fg=TEXT, relief="flat",
                  command=lambda: icon_var.set(
                      filedialog.askopenfilename(title="اختر أيقونة PNG",
                                                 filetypes=[("صور PNG", "*.png")])
                      or icon_var.get())).pack(side="left", padx=(6, 0))

        def save():
            self.tools.append({
                "name": name_var.get().strip() or name, "path": path,
                "category": cat_var.get(), "icon": icon_var.get().strip(),
                "desc": "", "url": "", "favorite": False})
            self.tools_store.save()
            win.destroy()
            self.refresh_tools()
        tk.Button(win, text="حفظ", bg=self.accent, fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=20, pady=6,
                  command=save).pack(pady=20)

    # ---------------- أدوات مدمجة أصلية ----------------
    def _page_builtins(self, frame):
        tk.Label(frame, text="أدوات مدمجة من تطويرنا — تعمل فوراً بدون أي برنامج خارجي",
                 bg=BG, fg=MUTED, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 14))
        grid = tk.Frame(frame, bg=BG)
        grid.pack(fill="x")
        items = [
            ("📱 فحص أجهزة ADB / Fastboot", "عرض الهواتف المتصلة بوضع التصحيح أو Fastboot",
             self.builtin_adb),
            ("🔌 الأجهزة ومنافذ COM", "عرض أجهزة USB ومنافذ الاتصال المتصلة بالحاسوب",
             self.builtin_devices),
            ("🔢 التحقق من IMEI", "فحص بنية رقم IMEI بخوارزمية Luhn",
             self.builtin_imei),
            ("🧬 بصمة ملف السوفتوير", "حساب MD5 وSHA256 للتأكد من سلامة الملف",
             self.builtin_hash),
            ("🗜️ نسخة احتياطية لمجلد", "ضغط مجلد كامل في ملف ZIP بتاريخ اليوم",
             self.builtin_backup),
            ("💾 معلومات النظام", "نظام التشغيل والمعالج والذاكرة والمساحة",
             self.builtin_system),
            ("🌐 تفريغ ذاكرة DNS", "مسح كاش DNS لحل مشاكل الاتصال والمواقع",
             self.builtin_flush_dns),
            ("🛡️ فحص بروكسي النظام", "عرض إعدادات البروكسي الحالية للقراءة فقط",
             self.builtin_proxy_status),
            ("📄 عرض ملف Hosts", "قراءة ملف hosts للتأكد من عدم وجود توجيهات غريبة",
             self.builtin_hosts_view),
            ("✈️ مجموعة تيليغرام", "فتح رابط مجموعة الدعم المضبوط في الإعدادات",
             self.open_telegram),
        ]
        for i, (title, desc, cmd) in enumerate(items):
            card = tk.Frame(grid, bg=CARD, padx=16, pady=14)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=5, pady=5)
            grid.columnconfigure(i % 2, weight=1)
            tk.Label(card, text=title, bg=CARD, fg=TEXT,
                     font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x")
            tk.Label(card, text=desc, bg=CARD, fg=MUTED,
                     font=("Segoe UI", 10), anchor="w").pack(fill="x", pady=(2, 10))
            self._btn(card, "تشغيل", cmd, primary=True).pack(anchor="w")
        tk.Label(frame, text="النتيجة:", bg=BG, fg=TEXT,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(16, 6))
        self.builtin_output = tk.Text(frame, height=9, bg=PANEL, fg=TEXT,
                                      insertbackground=TEXT, relief="flat",
                                      font=("Consolas", 10), wrap="word")
        self.builtin_output.pack(fill="both", expand=True)

    def _output(self, text):
        self.show_page(self.PAGES[2])
        self.builtin_output.delete("1.0", "end")
        self.builtin_output.insert("1.0", text)

    def _run_async(self, fn):
        def work():
            try:
                result = fn()
            except Exception as exc:
                result = f"حدث خطأ: {exc}"
            self.after(0, lambda: self._output(result))
        threading.Thread(target=work, daemon=True).start()
        self._output("جارٍ التنفيذ…")

    def builtin_adb(self):
        def work():
            lines = []
            for exe, args in (("adb", ["devices", "-l"]),
                              ("fastboot", ["devices"])):
                found = shutil.which(exe)
                if not found:
                    lines.append(f"{exe}: غير مثبت أو غير موجود في PATH.\n"
                                 "حمّل Platform Tools الرسمية من غوغل وأضفها إلى PATH.")
                    continue
                proc = subprocess.run([found] + args, capture_output=True,
                                      text=True, timeout=20)
                lines.append(f"=== {exe} {' '.join(args)} ===\n"
                             f"{proc.stdout.strip() or '(لا توجد أجهزة)'}\n"
                             f"{proc.stderr.strip()}")
            return "\n\n".join(lines)
        self._run_async(work)

    def builtin_devices(self):
        def work():
            if sys.platform.startswith("win"):
                cmd = ["powershell", "-NoProfile", "-Command",
                       "Get-PnpDevice -PresentOnly | Where-Object {$_.Class -in "
                       "@('Ports','USB','AndroidUsbDeviceClass','WPD','Modem')} | "
                       "Select-Object FriendlyName,Class,Status | Format-Table -AutoSize"]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                return proc.stdout.strip() or proc.stderr.strip() or "لا توجد أجهزة ظاهرة."
            proc = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=20)
            return proc.stdout.strip() or "لا توجد أجهزة USB."
        self._run_async(work)

    def builtin_imei(self):
        win = tk.Toplevel(self)
        win.title("التحقق من IMEI")
        win.configure(bg=PANEL)
        win.geometry("420x210")
        win.transient(self)
        win.grab_set()
        tk.Label(win, text="أدخل رقم IMEI (15 رقماً):", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=(18, 6))
        var = tk.StringVar()
        tk.Entry(win, textvariable=var, bg=CARD, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Consolas", 13)).pack(fill="x", padx=16, ipady=6)
        result = tk.Label(win, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 11))
        result.pack(padx=16, pady=12)

        def check():
            ok, msg = imei_valid(var.get())
            result.configure(text=msg, fg=GREEN if ok else self.accent)
        tk.Button(win, text="تحقق", bg=self.accent, fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=20, pady=6,
                  command=check).pack()

    def builtin_hash(self):
        path = filedialog.askopenfilename(title="اختر ملف السوفتوير")
        if not path:
            return

        def work():
            md5, sha = file_hashes(path)
            size = os.path.getsize(path) / (1024 * 1024)
            return (f"الملف: {path}\nالحجم: {size:.2f} MB\n\n"
                    f"MD5:\n{md5}\n\nSHA256:\n{sha}\n\n"
                    "قارن البصمة مع المنشورة في مصدر التحميل للتأكد من سلامة الملف.")
        self._run_async(work)

    def builtin_backup(self):
        folder = filedialog.askdirectory(title="اختر المجلد المراد نسخه احتياطياً")
        if not folder:
            return

        def work():
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
            dest = os.path.join(os.path.dirname(folder.rstrip("/\\")),
                                f"{os.path.basename(folder.rstrip('/'))}-backup-{stamp}.zip")
            count = 0
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, _dirs, files in os.walk(folder):
                    for name in files:
                        full = os.path.join(root, name)
                        zf.write(full, os.path.relpath(full, folder))
                        count += 1
            return f"تم إنشاء النسخة الاحتياطية ✓\n{dest}\nعدد الملفات: {count}"
        self._run_async(work)

    def builtin_system(self):
        def work():
            total, used, free = shutil.disk_usage(os.path.expanduser("~"))
            gb = lambda n: f"{n / (1024 ** 3):.1f} GB"
            return (f"نظام التشغيل: {platform.system()} {platform.release()} "
                    f"({platform.machine()})\n"
                    f"المعالج: {platform.processor() or 'غير معروف'}\n"
                    f"اسم الحاسوب: {platform.node()}\n"
                    f"معرّف الجهاز (Hardware ID): {hardware_id()}\n"
                    f"قرص النظام: الكلي {gb(total)} — المستخدم {gb(used)} — الحر {gb(free)}\n"
                    f"إصدار التطبيق: {APP_NAME} v{APP_VERSION}")
        self._run_async(work)

    def builtin_flush_dns(self):
        def work():
            if sys.platform.startswith("win"):
                proc = subprocess.run(["ipconfig", "/flushdns"],
                                      capture_output=True, text=True, timeout=30)
                return proc.stdout.strip() or proc.stderr.strip()
            for cmd in (["resolvectl", "flush-caches"],
                        ["systemd-resolve", "--flush-caches"]):
                if shutil.which(cmd[0]):
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                    return proc.stdout.strip() or "تم تفريغ ذاكرة DNS ✓"
            return "لا توجد أداة تفريغ DNS متاحة على هذا النظام."
        self._run_async(work)

    def builtin_proxy_status(self):
        def work():
            if sys.platform.startswith("win"):
                import winreg
                try:
                    key = winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
                    enabled = winreg.QueryValueEx(key, "ProxyEnable")[0]
                    server = ""
                    try:
                        server = winreg.QueryValueEx(key, "ProxyServer")[0]
                    except OSError:
                        pass
                    return (f"بروكسي النظام: {'مفعّل' if enabled else 'غير مفعّل'}\n"
                            f"الخادم: {server or '—'}\n\n"
                            "إذا كان مفعّلاً وأنت لم تفعّله، فقد يكون من برنامج آخر؛ "
                            "راجعه من إعدادات ويندوز ← الشبكة ← البروكسي.")
                except OSError as exc:
                    return f"تعذر قراءة إعدادات البروكسي: {exc}"
            proxies = {k: os.environ.get(k, "") for k in
                       ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY")}
            lines = [f"{k} = {v or '—'}" for k, v in proxies.items()]
            return "متغيرات البروكسي:\n" + "\n".join(lines)
        self._run_async(work)

    def builtin_hosts_view(self):
        def work():
            if sys.platform.startswith("win"):
                path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                    "System32", "drivers", "etc", "hosts")
            else:
                path = "/etc/hosts"
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except OSError as exc:
                return f"تعذر قراءة {path}: {exc}"
            active = [ln for ln in content.splitlines()
                      if ln.strip() and not ln.strip().startswith("#")]
            return (f"الملف: {path}\n"
                    f"التوجيهات الفعّالة: {len(active)}\n\n"
                    + ("\n".join(active) if active else "(لا توجد توجيهات فعّالة)")
                    + "\n\nأي توجيه لم تضعه بنفسك يستحق المراجعة.")
        self._run_async(work)

    def open_telegram(self):
        url = self.settings.data.get("telegram_url", "").strip()
        if url:
            webbrowser.open(url)
            self._set_status("تم فتح مجموعة تيليغرام")
        else:
            messagebox.showinfo(APP_NAME,
                                "ضع رابط مجموعة تيليغرام في الإعدادات أولاً.")
            self.show_page(self.PAGES[4])

    # ---------------- سجل الصيانة ----------------
    def _page_repairs(self, frame):
        form = tk.Frame(frame, bg=CARD, padx=14, pady=12)
        form.pack(fill="x", pady=(0, 12))
        self.repair_vars = {}
        fields = [("customer", "اسم الزبون"), ("phone", "رقم الهاتف"),
                  ("device", "الجهاز"), ("problem", "العطل"),
                  ("cost", "الكلفة")]
        for i, (key, label) in enumerate(fields):
            tk.Label(form, text=label, bg=CARD, fg=MUTED,
                     font=("Segoe UI", 10)).grid(row=0, column=i, sticky="w", padx=4)
            var = tk.StringVar()
            tk.Entry(form, textvariable=var, bg=PANEL, fg=TEXT,
                     insertbackground=TEXT, relief="flat", width=17,
                     font=("Segoe UI", 11)).grid(row=1, column=i, padx=4, ipady=4)
            self.repair_vars[key] = var
        self._btn(form, "＋ إضافة", self.add_repair, primary=True).grid(
            row=1, column=len(fields), padx=8)
        self.repairs_area = self._scroll_area(frame)

    def add_repair(self):
        data = {k: v.get().strip() for k, v in self.repair_vars.items()}
        if not data["customer"] or not data["device"]:
            messagebox.showinfo(APP_NAME, "أدخل اسم الزبون والجهاز على الأقل.")
            return
        data.update({"status": "قيد العمل",
                     "date": datetime.date.today().isoformat()})
        self.repairs.data.insert(0, data)
        self.repairs.save()
        for var in self.repair_vars.values():
            var.set("")
        self.refresh_repairs()
        self._set_status("تمت إضافة جهاز إلى سجل الصيانة")

    def refresh_repairs(self):
        if not hasattr(self, "repairs_area"):
            return
        for child in self.repairs_area.winfo_children():
            child.destroy()
        if not self.repairs.data:
            tk.Label(self.repairs_area, text="لا توجد أجهزة في السجل بعد.",
                     bg=BG, fg=MUTED, font=("Segoe UI", 12), pady=30).pack()
            return
        for rec in self.repairs.data:
            card = tk.Frame(self.repairs_area, bg=CARD, padx=14, pady=10)
            card.pack(fill="x", pady=4)
            info = tk.Frame(card, bg=CARD)
            info.pack(side="left", fill="x", expand=True)
            tk.Label(info, text=f"{rec.get('customer','')} — {rec.get('device','')}",
                     bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold"),
                     anchor="w").pack(fill="x")
            tk.Label(info, text=f"العطل: {rec.get('problem','—')}  •  "
                                f"الهاتف: {rec.get('phone','—')}  •  "
                                f"الكلفة: {rec.get('cost','—')}  •  {rec.get('date','')}",
                     bg=CARD, fg=MUTED, font=("Segoe UI", 10), anchor="w").pack(fill="x")
            color = {"قيد العمل": YELLOW, "جاهز": GREEN,
                     "تم التسليم": MUTED}.get(rec.get("status"), MUTED)
            tk.Label(card, text=rec.get("status", ""), bg=CARD, fg=color,
                     font=("Segoe UI", 11, "bold"), padx=8).pack(side="right")
            for status in ("جاهز", "تم التسليم"):
                if rec.get("status") != status:
                    self._btn(card, status,
                              lambda r=rec, s=status: self.set_repair_status(r, s)
                              ).pack(side="right", padx=3)
            self._btn(card, "حذف", lambda r=rec: self.delete_repair(r)).pack(side="right", padx=3)

    def set_repair_status(self, rec, status):
        rec["status"] = status
        self.repairs.save()
        self.refresh_repairs()

    def delete_repair(self, rec):
        if messagebox.askyesno(APP_NAME, "حذف هذا السجل؟"):
            self.repairs.data = [r for r in self.repairs.data if r is not rec]
            self.repairs.save()
            self.refresh_repairs()

    # ---------------- الإعدادات والتفعيل ----------------
    def _page_settings(self, frame):
        def label(text, pady=(16, 4)):
            tk.Label(frame, text=text, bg=BG, fg=TEXT,
                     font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=pady)
        label("لون التطبيق:", pady=(2, 4))
        self.accent_var = tk.StringVar(value=self.settings.data.get("accent", "أحمر"))
        row = tk.Frame(frame, bg=BG)
        row.pack(fill="x")
        for name, color in ACCENTS.items():
            tk.Button(row, text=name, bg=color, fg="white", relief="flat",
                      font=("Segoe UI", 10, "bold"), padx=12, pady=6,
                      command=lambda n=name: self.accent_var.set(n)).pack(side="left", padx=3)
        label("رابط فحص التحديثات (JSON):")
        self.url_var = tk.StringVar(value=self.settings.data.get("update_url", ""))
        tk.Entry(frame, textvariable=self.url_var, bg=CARD, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 10)
                 ).pack(fill="x", ipady=5)
        label("رابط مجموعة تيليغرام للدعم:")
        self.telegram_var = tk.StringVar(
            value=self.settings.data.get("telegram_url", ""))
        tk.Entry(frame, textvariable=self.telegram_var, bg=CARD, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 10)
                 ).pack(fill="x", ipady=5)
        row2 = tk.Frame(frame, bg=BG)
        row2.pack(fill="x", pady=10)
        self._btn(row2, "حفظ الإعدادات", self.save_settings,
                  primary=True).pack(side="left")
        self._btn(row2, "🔄 فحص التحديثات الآن",
                  lambda: self.check_updates(self.url_var.get().strip())
                  ).pack(side="left", padx=8)
        label("الترخيص:")
        self.license_label = tk.Label(frame, text=self.license.status_text(),
                                      bg=BG, fg=MUTED, font=("Segoe UI", 11))
        self.license_label.pack(anchor="w")
        tk.Label(frame, text=f"معرّف جهازك (Hardware ID):  {hardware_id()}",
                 bg=BG, fg=MUTED, font=("Segoe UI", 11)).pack(anchor="w", pady=4)
        tk.Label(frame, text="أرسل هذا المعرّف للبائع عند شراء الترخيص.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w")
        label("مفتاح التفعيل:")
        self.key_text = tk.Text(frame, height=4, bg=CARD, fg=TEXT,
                                insertbackground=TEXT, relief="flat",
                                font=("Consolas", 9), wrap="word")
        self.key_text.pack(fill="x")
        self._btn(frame, "تفعيل", self.activate, primary=True).pack(anchor="w", pady=12)
        tk.Label(frame, text=f"{APP_NAME} v{APP_VERSION} — © {APP_AUTHOR}",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=8)

    def save_settings(self):
        self.settings.data["accent"] = self.accent_var.get()
        self.settings.data["update_url"] = self.url_var.get().strip()
        self.settings.data["telegram_url"] = self.telegram_var.get().strip()
        self.settings.save()
        self.accent = ACCENTS.get(self.accent_var.get(), self.accent)
        self._set_status("تم حفظ الإعدادات (أعد تشغيل التطبيق لتطبيق اللون على كل العناصر)")

    def activate(self):
        err = self.license.activate(self.key_text.get("1.0", "end"))
        if err:
            messagebox.showerror(APP_NAME, err)
        else:
            messagebox.showinfo(APP_NAME, "تم التفعيل بنجاح ✓")
            self.license_label.configure(text=self.license.status_text())
            self._set_status("تم التفعيل")

    def check_updates(self, url=None, silent=False):
        url = (url if url is not None
               else self.settings.data.get("update_url", "")).strip()
        if not url:
            if not silent:
                messagebox.showinfo(APP_NAME, "ضع رابط فحص التحديثات في الإعدادات أولاً.")
            return

        def work():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": APP_NAME})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    info = json.loads(resp.read().decode("utf-8"))
            except Exception as exc:
                if not silent:
                    self.after(0, lambda: messagebox.showerror(
                        APP_NAME, f"تعذر فحص التحديثات:\n{exc}"))
                return
            latest = str(info.get("version", ""))
            if parse_version(latest) > parse_version(APP_VERSION):
                notes, download = info.get("notes", ""), info.get("download_url", "")

                def prompt():
                    if messagebox.askyesno(
                            APP_NAME,
                            f"يتوفر إصدار جديد: {latest}\nإصدارك الحالي: {APP_VERSION}\n\n"
                            f"{notes}\n\nفتح صفحة التحميل؟"):
                        if download:
                            webbrowser.open(urllib.parse.urljoin(url, download))
                self.after(0, prompt)
            elif not silent:
                self.after(0, lambda: messagebox.showinfo(
                    APP_NAME, f"أنت على أحدث إصدار ({APP_VERSION})."))
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    App().mainloop()
