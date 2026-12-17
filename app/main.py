#!/usr/bin/env python3
"""
Ghaith Tools Suite — مدير ومشغّل أدوات صيانة الهواتف
من تطوير غيث طالب. يدير الأدوات التي يملكها المستخدم قانونياً
ويشغّلها من مكان واحد. لا يحتوي على أدوات طرف ثالث.
الإصدار 2.0: شعار وألوان، أيقونات أدوات، فحص تحديثات، نظام ترخيص خاص.
"""
import base64
import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import threading
import tkinter as tk
import urllib.parse
import urllib.request
import uuid
import webbrowser
from tkinter import filedialog, messagebox, ttk

import license_core

APP_NAME = "Ghaith Tools Suite"
APP_VERSION = "2.0.0"
APP_AUTHOR = "غيث طالب"
CATEGORIES = ["الكل", "المفضلة", "سامسونج", "شاومي", "هواوي", "آيفون", "أدوات عامة"]
ACCENTS = {"أحمر": "#e94560", "أزرق": "#3a86ff", "أخضر": "#2ec4b6",
           "بنفسجي": "#8338ec", "برتقالي": "#fb8500"}
TRIAL_DAYS = 14
# مفتاح التحقق العام لتراخيص هذا التطبيق (المفتاح الخاص عند البائع فقط)
LICENSE_PUBLIC_KEY = bytes.fromhex(
    "fa39dd82ca7a023dcfb4fab9a289b6b79b67a4b06fbb8976a6cff2c2b228e3a6")

BG = "#12141c"
PANEL = "#1b1e2a"
CARD = "#232737"
TEXT = "#f2f3f7"
MUTED = "#9aa3b8"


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


class License:
    """حالة ترخيص التطبيق: مفعّل، أو تجريبي، أو منتهٍ."""

    def __init__(self, settings):
        self.settings = settings
        self.payload = self._read_saved()

    def _read_saved(self):
        key = self.settings.data.get("license_key", "")
        payload, _err = self.check(key) if key else (None, None)
        return payload

    @staticmethod
    def check(key):
        """يرجع (payload, error). يتحقق من التوقيع والجهاز والانتهاء."""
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
            return f"مفعّل ✓  {self.payload.get('edition','Pro')} — {self.payload.get('name','')} ({when})"
        left = self.trial_days_left()
        if left > 0:
            return f"نسخة تجريبية — باقي {left} يوم"
        return "انتهت الفترة التجريبية — فعّل التطبيق للمتابعة"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("1020x650")
        self.minsize(860, 540)
        self.configure(bg=BG)
        self.tools_store = JsonStore("tools.json", [])
        if not isinstance(self.tools_store.data, list):
            self.tools_store.data = []
        self.settings = JsonStore("settings.json", {
            "accent": "أحمر", "update_url": "", "license_key": "", "first_run": ""})
        self.accent = ACCENTS.get(self.settings.data.get("accent"), ACCENTS["أحمر"])
        self.license = License(self.settings)
        self.category = "الكل"
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        self._images = []  # منع حذف صور الأيقونات من الذاكرة
        self._build_ui()
        self.refresh()
        if self.settings.data.get("update_url"):
            self.after(1500, lambda: self.check_updates(silent=True))

    # ---------- UI ----------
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
        tk.Button(header, text="＋ إضافة أداة", bg=self.accent, fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=14, pady=6,
                  command=self.add_tool_dialog).pack(side="right", padx=10, pady=14)
        tk.Button(header, text="⚙ الإعدادات", bg=CARD, fg=TEXT, relief="flat",
                  font=("Segoe UI", 11), padx=12, pady=6,
                  command=self.settings_dialog).pack(side="right", pady=14)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        sidebar = tk.Frame(body, bg=PANEL, width=175)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.cat_buttons = {}
        for cat in CATEGORIES:
            btn = tk.Button(sidebar, text=cat, bg=PANEL, fg=TEXT, relief="flat",
                            anchor="w", font=("Segoe UI", 11), padx=16, pady=10,
                            command=lambda c=cat: self.set_category(c))
            btn.pack(fill="x")
            self.cat_buttons[cat] = btn
        tk.Label(sidebar, text=self.license.status_text(), bg=PANEL,
                 fg="#4caf50" if self.license.payload else "#ffc107",
                 font=("Segoe UI", 9), wraplength=155, justify="left",
                 padx=14, pady=12).pack(side="bottom", fill="x")

        main = tk.Frame(body, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=14, pady=12)
        search_row = tk.Frame(main, bg=BG)
        search_row.pack(fill="x", pady=(0, 10))
        tk.Label(search_row, text="بحث:", bg=BG, fg=MUTED,
                 font=("Segoe UI", 11)).pack(side="left")
        tk.Entry(search_row, textvariable=self.search_var, bg=CARD, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 11)
                 ).pack(side="left", fill="x", expand=True, padx=8, ipady=5)

        canvas = tk.Canvas(main, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(main, orient="vertical", command=canvas.yview)
        self.cards_frame = tk.Frame(canvas, bg=BG)
        self.cards_frame.bind("<Configure>",
                              lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.cards_frame, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.status = tk.Label(self, text="", bg=PANEL, fg=MUTED, anchor="w",
                               font=("Segoe UI", 10), padx=14, pady=6)
        self.status.pack(fill="x", side="bottom")

    def set_category(self, cat):
        self.category = cat
        self.refresh()

    @property
    def tools(self):
        return self.tools_store.data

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

    def refresh(self):
        for cat, btn in self.cat_buttons.items():
            btn.configure(bg=self.accent if cat == self.category else PANEL)
        for child in self.cards_frame.winfo_children():
            child.destroy()
        tools = self.visible_tools()
        if not tools:
            tk.Label(self.cards_frame,
                     text="لا توجد أدوات هنا بعد.\nاضغط «إضافة أداة» واختر ملف الأداة التي تملكها على جهازك.",
                     bg=BG, fg=MUTED, font=("Segoe UI", 12), justify="center",
                     pady=40).pack()
        for tool in tools:
            self._tool_card(tool)
        self.status.configure(
            text=f"{len(self.tools)} أداة مسجلة  •  {self.license.status_text()}  •  © {APP_AUTHOR}")

    def _tool_card(self, tool):
        card = tk.Frame(self.cards_frame, bg=CARD, padx=14, pady=12)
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
        star = "★" if tool.get("favorite") else "☆"
        tk.Button(card, text=star, bg=CARD, fg="#ffc107", relief="flat",
                  font=("Segoe UI", 14), command=lambda: self.toggle_favorite(tool)
                  ).pack(side="left")
        info = tk.Frame(card, bg=CARD)
        info.pack(side="left", fill="x", expand=True, padx=8)
        exists = os.path.isfile(tool.get("path", ""))
        tk.Label(info, text=tool.get("name", "بدون اسم"), bg=CARD, fg=TEXT,
                 font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x")
        tk.Label(info, text=f"{tool.get('category','أدوات عامة')}  •  "
                            f"{'جاهزة' if exists else 'الملف غير موجود — تحقق من المسار'}",
                 bg=CARD, fg="#4caf50" if exists else self.accent,
                 font=("Segoe UI", 10), anchor="w").pack(fill="x")
        tk.Label(info, text=tool.get("path", ""), bg=CARD, fg=MUTED,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x")
        tk.Button(card, text="تشغيل", bg=self.accent, fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=16, pady=6,
                  command=lambda: self.launch(tool)).pack(side="right", padx=4)
        tk.Button(card, text="المجلد", bg=PANEL, fg=TEXT, relief="flat",
                  font=("Segoe UI", 10), padx=10, pady=6,
                  command=lambda: self.open_folder(tool)).pack(side="right", padx=4)
        tk.Button(card, text="حذف", bg=PANEL, fg=MUTED, relief="flat",
                  font=("Segoe UI", 10), padx=10, pady=6,
                  command=lambda: self.delete_tool(tool)).pack(side="right", padx=4)

    # ---------- Actions ----------
    def launch(self, tool):
        if not self.license.active:
            messagebox.showwarning(APP_NAME,
                                   "انتهت الفترة التجريبية.\nفعّل التطبيق من الإعدادات للمتابعة.")
            self.settings_dialog()
            return
        path = tool.get("path", "")
        if not os.path.isfile(path):
            messagebox.showerror(APP_NAME, "ملف الأداة غير موجود في هذا المسار.")
            return
        try:
            subprocess.Popen([path], cwd=os.path.dirname(path))
            self.status.configure(text=f"تم تشغيل: {tool.get('name','')}")
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"تعذر التشغيل:\n{exc}")

    def open_folder(self, tool):
        folder = os.path.dirname(tool.get("path", ""))
        if folder and os.path.isdir(folder):
            if sys.platform.startswith("win"):
                os.startfile(folder)
            else:
                subprocess.Popen(["xdg-open", folder])

    def toggle_favorite(self, tool):
        tool["favorite"] = not tool.get("favorite")
        self.tools_store.save()
        self.refresh()

    def delete_tool(self, tool):
        if messagebox.askyesno(APP_NAME, f"حذف «{tool.get('name','')}» من القائمة؟\nلن يُحذف ملف الأداة نفسه."):
            self.tools_store.data = [t for t in self.tools if t is not tool]
            self.tools_store.save()
            self.refresh()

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
                 relief="flat", font=("Segoe UI", 10)).pack(side="left", fill="x", expand=True, ipady=4)

        def pick_icon():
            chosen = filedialog.askopenfilename(
                title="اختر أيقونة PNG", filetypes=[("صور PNG", "*.png")])
            if chosen:
                icon_var.set(chosen)
        tk.Button(row, text="اختيار…", bg=CARD, fg=TEXT, relief="flat",
                  command=pick_icon).pack(side="left", padx=(6, 0))

        def save():
            self.tools.append({
                "name": name_var.get().strip() or name,
                "path": path,
                "category": cat_var.get(),
                "icon": icon_var.get().strip(),
                "favorite": False,
            })
            self.tools_store.save()
            win.destroy()
            self.refresh()
        tk.Button(win, text="حفظ", bg=self.accent, fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=20, pady=6,
                  command=save).pack(pady=20)

    # ---------- Settings / licence / updates ----------
    def settings_dialog(self):
        win = tk.Toplevel(self)
        win.title("الإعدادات والتفعيل")
        win.configure(bg=PANEL)
        win.geometry("520x560")
        win.transient(self)
        win.grab_set()

        def label(text, pady=(14, 4)):
            tk.Label(win, text=text, bg=PANEL, fg=TEXT,
                     font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=pady)

        label("لون التطبيق:", pady=(16, 4))
        accent_var = tk.StringVar(value=self.settings.data.get("accent", "أحمر"))
        row = tk.Frame(win, bg=PANEL)
        row.pack(fill="x", padx=16)
        for name, color in ACCENTS.items():
            tk.Button(row, text=name, bg=color, fg="white", relief="flat",
                      font=("Segoe UI", 10, "bold"), padx=10, pady=5,
                      command=lambda n=name: accent_var.set(n)).pack(side="left", padx=3)

        label("رابط فحص التحديثات (JSON):")
        url_var = tk.StringVar(value=self.settings.data.get("update_url", ""))
        tk.Entry(win, textvariable=url_var, bg=CARD, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 10)).pack(fill="x", padx=16, ipady=5)
        tk.Button(win, text="فحص التحديثات الآن", bg=CARD, fg=TEXT, relief="flat",
                  font=("Segoe UI", 10), padx=12, pady=5,
                  command=lambda: self.check_updates(url_var.get().strip())
                  ).pack(anchor="w", padx=16, pady=8)

        label("حالة الترخيص:")
        tk.Label(win, text=self.license.status_text(), bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=16)
        tk.Label(win, text=f"معرّف جهازك (Hardware ID):  {hardware_id()}",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", padx=16, pady=4)
        tk.Label(win, text="أرسل هذا المعرّف للبائع عند شراء الترخيص.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16)

        label("مفتاح التفعيل:")
        key_text = tk.Text(win, height=4, bg=CARD, fg=TEXT, insertbackground=TEXT,
                           relief="flat", font=("Consolas", 9), wrap="word")
        key_text.pack(fill="x", padx=16)

        def activate():
            err = self.license.activate(key_text.get("1.0", "end"))
            if err:
                messagebox.showerror(APP_NAME, err, parent=win)
            else:
                messagebox.showinfo(APP_NAME, "تم التفعيل بنجاح ✓", parent=win)
                win.destroy()
                self.refresh()

        btn_row = tk.Frame(win, bg=PANEL)
        btn_row.pack(fill="x", padx=16, pady=16)
        tk.Button(btn_row, text="تفعيل", bg=self.accent, fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=18, pady=6,
                  command=activate).pack(side="left")

        def save_settings():
            self.settings.data["accent"] = accent_var.get()
            self.settings.data["update_url"] = url_var.get().strip()
            self.settings.save()
            self.accent = ACCENTS.get(accent_var.get(), self.accent)
            win.destroy()
            self.refresh()
        tk.Button(btn_row, text="حفظ الإعدادات", bg=CARD, fg=TEXT, relief="flat",
                  font=("Segoe UI", 11), padx=16, pady=6,
                  command=save_settings).pack(side="left", padx=8)

    def check_updates(self, url=None, silent=False):
        url = (url if url is not None else self.settings.data.get("update_url", "")).strip()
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
                notes = info.get("notes", "")
                download = info.get("download_url", "")
                def prompt():
                    if messagebox.askyesno(
                            APP_NAME,
                            f"يتوفر إصدار جديد: {latest}\nإصدارك الحالي: {APP_VERSION}\n\n{notes}\n\nفتح صفحة التحميل؟"):
                        if download:
                            webbrowser.open(urllib.parse.urljoin(url, download))
                self.after(0, prompt)
            elif not silent:
                self.after(0, lambda: messagebox.showinfo(
                    APP_NAME, f"أنت على أحدث إصدار ({APP_VERSION})."))
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    App().mainloop()
