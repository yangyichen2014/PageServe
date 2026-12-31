# -*- coding: utf-8 -*-
"""Desktop GUI for serving an HTML file or folder on 127.0.0.1.

Run with:  python serve_gui.py   (or double-click serve.cmd)
Visuals are custom-drawn tkinter widgets using the same dark palette as the page.
"""
import ctypes
import os
import queue
import re
import shlex
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from urllib.parse import quote

import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

from serve import DEFAULT_PORT, HOST, Handler, bind_server

if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
FRP_GITHUB_URL = 'https://github.com/fatedier/frp'
SCALE = 1.0


def px(v):
    return max(1, int(round(v * SCALE)))


BG = '#101218'
BG_DEEP = '#0b0d12'
CARD = '#181b24'
CARD_HOVER = '#232836'
CARD_SOFT = '#13161e'
FIELD = '#0f1117'
LINE = '#282d3a'
LINE_SOFT = '#212531'
INK = '#f2eee2'
INK_2 = '#cfcbc0'
MUTED = '#9b978c'
FAINT = '#6f6c64'
ACCENT = '#00a86b'
ACCENT_HOVER = '#00bf7c'
ACCENT_PRESS = '#008e5b'
ACCENT_INK = '#04241a'
DANGER = '#d5283a'
DANGER_HOVER = '#e23c4d'
DANGER_PRESS = '#b51e2f'
FOCUS = '#7aa7ff'
DISABLED_BG = '#1a1d27'
DISABLED_FG = '#565b69'
DISABLED_LINE = '#232733'
TRACK_OFF = '#2c3140'
LOG_BG = '#0b0d12'
LOG_TEXT = '#cfcbc0'
LOG_OK = '#7fe6bb'
LOG_WARN = '#ffd766'
LOG_ERR = '#ff9da6'

RUN_CARD = '#12241e'
RUN_BORDER = '#1f5442'
RUN_DOT = '#00d68f'
RUN_TITLE = '#8fe8c4'
IDLE_DOT = '#5a5f6e'

CUBE_COLORS = (
    ('#d5283a', '#f8f5ec', '#ffd21f'),
    ('#00a86b', '#ffd21f', '#1f5fd6'),
    ('#f8f5ec', '#ff7a1a', '#00a86b'),
)

# style -> (fill, hover, press, text, border, filled)
BUTTON_STYLES = {
    'primary': (ACCENT, ACCENT_HOVER, ACCENT_PRESS, ACCENT_INK, '', True),
    'danger': (DANGER, DANGER_HOVER, DANGER_PRESS, '#ffffff', '', True),
    'secondary': ('#232836', '#2c3245', '#1b1f2b', INK, '#30364a', True),
    'ghost': ('', CARD_HOVER, '#1a1d27', MUTED, '', False),
}


def rounded_rect(canvas, x1, y1, x2, y2, r, **kw):
    r = min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r,
        x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=24, **kw)


class RoundButton(tk.Canvas):
    def __init__(self, parent, text, command, *, font, style='secondary', height=40, width=None, padx=18, radius=10, bg=None):
        self._bg = bg or parent.cget('bg')
        super().__init__(parent, bg=self._bg, highlightthickness=0, bd=0, cursor='hand2', takefocus=0)
        self.command = command
        self.font = font
        self.style = style
        self.height = height
        self.padx = padx
        self.radius = radius
        self.enabled = True
        self._hover = False
        self._pressed = False
        self._text = ''
        self._cw = 0
        self._font_obj = tkfont.Font(font=font)
        self.set_text(text, width=width)
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)
        self.bind('<ButtonPress-1>', self._on_press)
        self.bind('<ButtonRelease-1>', self._on_release)

    @property
    def text(self):
        return self._text

    def set_text(self, text, width=None):
        self._text = text
        if width is None:
            self._cw = max(self._font_obj.measure(text) + 2 * px(self.padx), px(self.height))
        else:
            self._cw = px(width)
        self.configure(width=self._cw, height=px(self.height))
        self._redraw()

    def set_style(self, style):
        self.style = style
        self._redraw()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self._hover = False
        self._pressed = False
        self.configure(cursor='hand2' if self.enabled else '')
        self._redraw()

    def _redraw(self):
        self.delete('all')
        w, h = self._cw, px(self.height)
        fill, hover, press, fg, border, filled = BUTTON_STYLES[self.style]
        if not self.enabled:
            fill, fg = (DISABLED_BG, DISABLED_FG) if filled else (self._bg, FAINT)
            border = DISABLED_LINE if filled else ''
        elif self._pressed:
            fill = press
        elif self._hover:
            fill = hover or fill
        elif not filled:
            fill = self._bg
        rounded_rect(self, 0.5, 0.5, w - 1, h - 1, px(self.radius),
                     fill=fill or self._bg, outline=border or fill or self._bg)
        self.create_text(w / 2.0, h / 2.0, text=self._text, fill=fg, font=self.font)

    def _on_enter(self, _e):
        if self.enabled:
            self._hover = True
            self._redraw()

    def _on_leave(self, _e):
        self._hover = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _e):
        if self.enabled:
            self._pressed = True
            self._redraw()

    def _on_release(self, e):
        if not self.enabled:
            return
        was = self._pressed
        self._pressed = False
        inside = 0 <= e.x <= self._cw and 0 <= e.y <= px(self.height)
        self._redraw()
        if was and inside and self.command:
            self.command()


class Toggle(tk.Canvas):
    def __init__(self, parent, value=True, command=None, bg=None):
        self._bg = bg or parent.cget('bg')
        self._cw, self._ch = px(42), px(24)
        super().__init__(parent, width=self._cw, height=self._ch, bg=self._bg, highlightthickness=0, bd=0, cursor='hand2', takefocus=0)
        self.value = value
        self.command = command
        self.enabled = True
        self.bind('<ButtonRelease-1>', self._on_click)
        self._redraw()

    def _redraw(self):
        self.delete('all')
        w, h = self._cw, self._ch
        if not self.enabled:
            track, knob = ('#1b6e52', '#c9c5ba') if self.value else ('#222633', DISABLED_FG)
        elif self.value:
            track, knob = ACCENT, '#f2eee2'
        else:
            track, knob = TRACK_OFF, MUTED
        rounded_rect(self, 1, 1, w - 1, h - 1, h / 2.0, fill=track, outline='')
        r = h / 2.0 - px(3)
        cx = (w - h / 2.0) if self.value else h / 2.0
        cy = h / 2.0
        self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=knob, outline='')

    def _on_click(self, e):
        if not self.enabled:
            return
        if 0 <= e.x <= self._cw and 0 <= e.y <= self._ch:
            self.toggle()

    def toggle(self):
        if not self.enabled:
            return
        self.value = not self.value
        self._redraw()
        if self.command:
            self.command(self.value)

    def set(self, value):
        self.value = bool(value)
        self._redraw()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self.configure(cursor='hand2' if self.enabled else '')
        self._redraw()


def lan_addresses():
    found = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in found and not ip.startswith('127.') and not ip.startswith('169.254.'):
                found.append(ip)
    except OSError:
        pass
    if not found:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(('8.8.8.8', 80))
                ip = s.getsockname()[0]
                if ip and not ip.startswith('127.'):
                    found.append(ip)
            finally:
                s.close()
        except OSError:
            pass

    def rank(ip):
        if ip.startswith('192.168.'):
            return 0
        if ip.startswith('10.'):
            return 1
        if ip.startswith('172.'):
            return 2
        return 3
    found.sort(key=rank)
    return found


def find_frpc(app_dir):
    frp_dir = os.path.join(app_dir, 'FRP')
    if not os.path.isdir(frp_dir):
        return None
    try:
        entries = {name.lower(): os.path.join(frp_dir, name) for name in os.listdir(frp_dir)}
    except OSError:
        return None
    for name in ('frpc.exe', 'frpc'):
        path = entries.get(name)
        if path and os.path.isfile(path):
            return path
    return None


def parse_frp_token(text):
    text = text.strip()
    if not text:
        return None
    try:
        parts = shlex.split(text, posix=True)
    except ValueError:
        parts = text.split()
    if len(parts) == 1:
        only = parts[0]
        if any(c in only for c in '/\\') or only.lower().endswith('.exe'):
            return None
        return only
    for i, part in enumerate(parts):
        if part == '-t' and i + 1 < len(parts):
            return parts[i + 1]
        if part.startswith('-t=') and len(part) > 3:
            return part[3:]
    return None


class GuiHandler(Handler):
    log_queue = None

    def log_message(self, fmt, *args):
        msg = fmt % args
        tag = 'info'
        m = re.search(r'" (\d{3}) ', msg)
        if m:
            code = int(m.group(1))
            tag = 'ok' if code < 400 else ('warn' if code < 500 else 'err')
        elif 'code 404' in msg or 'code 403' in msg:
            tag = 'warn'
        elif 'code 50' in msg:
            tag = 'err'
        if GuiHandler.log_queue is not None:
            GuiHandler.log_queue.put((time.strftime('%H:%M:%S'), msg, tag))


class App:
    def __init__(self, root):
        self.root = root
        self.server = None
        self.url = ''
        self.lan_url = ''
        self.lan_ips = lan_addresses()
        self.log_queue = queue.Queue()
        self._placeholder = True
        GuiHandler.log_queue = self.log_queue

        self.frp_procs = []
        self.frp_events = queue.Queue()
        self.frp_status_label = None
        try:
            os.makedirs(os.path.join(APP_DIR, 'FRP'), exist_ok=True)
        except OSError:
            pass
        self.frp_bin = find_frpc(APP_DIR)

        self.ui_family = self._pick_family(('Microsoft YaHei UI', 'Microsoft YaHei', 'Segoe UI', 'Tahoma'))
        self.mono_family = self._pick_family(('Cascadia Mono', 'Consolas', 'Courier New'))

        self.font_title = self._ui(18, bold=True)
        self.font_sub = self._ui(11)
        self.font_label = self._ui(12, bold=True)
        self.font_body = self._ui(12)
        self.font_body_bold = self._ui(13, bold=True)
        self.font_small = self._ui(11)
        self.font_entry = self._ui(13)
        self.font_port = self._mono(14, bold=True)
        self.font_btn = self._ui(13)
        self.font_btn_bold = self._ui(13, bold=True)
        self.font_mono = self._mono(12)
        self.font_log = self._mono(12)

        root.title('本地 HTML 预览服务器')
        root.configure(bg=BG)
        root.minsize(px(640), px(560))

        self.file_var = tk.StringVar(value=self._default_file())
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))

        self._set_icon()
        self._build_ui()
        self._center()
        root.protocol('WM_DELETE_WINDOW', self._on_close)
        root.after(120, self._drain_log)

    def _ui(self, size, bold=False):
        return (self.ui_family, -px(size), 'bold' if bold else 'normal')

    def _mono(self, size, bold=False):
        return (self.mono_family, -px(size), 'bold' if bold else 'normal')

    def _pick_family(self, candidates):
        available = set(tkfont.families(self.root))
        for name in candidates:
            if name in available:
                return name
        return 'TkDefaultFont'

    def _default_file(self):
        candidate = os.path.join(APP_DIR, 'index.html')
        return candidate if os.path.isfile(candidate) else ''

    def _set_icon(self):
        img = tk.PhotoImage(width=52, height=52)
        cell, gap, pad = 12, 3, 5
        for r in range(3):
            for c in range(3):
                x = pad + c * (cell + gap)
                y = pad + r * (cell + gap)
                img.put(CUBE_COLORS[r][c], to=(x, y, x + cell, y + cell))
        self.root.iconphoto(True, img)
        self._icon = img

    def _center(self):
        self.root.update_idletasks()
        w = max(px(700), self.root.winfo_reqwidth())
        h = self.root.winfo_reqheight()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        wx, wy = 0, 0
        try:
            class _RECT(ctypes.Structure):
                _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]
            rect = _RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                wx, wy = rect.left, rect.top
                sw, sh = rect.right - rect.left, rect.bottom - rect.top
        except Exception:
            pass
        w = min(w, sw)
        h = min(h, max(px(480), sh - px(36)))
        x = wx + max(0, (sw - w) // 2)
        y = wy + max(0, (sh - h - px(36)) // 3)
        self.root.geometry('%dx%d+%d+%d' % (w, h, x, y))

    def _lan_hint_text(self):
        if self.lan_ips:
            return '本机局域网 IP  ' + ', '.join(self.lan_ips)
        return '未检测到局域网 IP'

    def _make_entry(self, parent, textvariable, font, width=None, justify='left'):
        return tk.Entry(
            parent, textvariable=textvariable, font=font, width=width or 20, justify=justify,
            bg=FIELD, fg=INK, insertbackground=INK, insertwidth=px(2),
            relief='flat', bd=0, highlightthickness=1, highlightbackground=LINE, highlightcolor=FOCUS,
            disabledbackground=FIELD, disabledforeground=FAINT,
            selectbackground='#2b3a5c', selectforeground=INK,
        )

    def _build_logo(self, parent):
        size = px(46)
        pad = px(6)
        gap = px(3)
        cell = (size - 2 * pad - 2 * gap) // 3
        total = cell * 3 + gap * 2
        off = (size - total) // 2
        c = tk.Canvas(parent, width=size, height=size, bg=BG, highlightthickness=0, bd=0)
        rounded_rect(c, 1, 1, size - 1, size - 1, px(13), fill='#1b1f2a', outline=LINE)
        for r in range(3):
            for col in range(3):
                x = off + col * (cell + gap)
                y = off + r * (cell + gap)
                c.create_rectangle(x, y, x + cell - 1, y + cell - 1, fill=CUBE_COLORS[r][col], outline='')
        return c

    def _build_ui(self):
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill='both', expand=True, padx=px(24), pady=px(14))
        main.columnconfigure(0, weight=1)

        # header
        header = tk.Frame(main, bg=BG)
        header.grid(row=0, column=0, sticky='ew', pady=(0, px(10)))
        self._build_logo(header).pack(side='left')
        titles = tk.Frame(header, bg=BG)
        titles.pack(side='left', padx=(px(12), 0))
        tk.Label(titles, text='本地 HTML 预览服务器', bg=BG, fg=INK, font=self.font_title).pack(anchor='w')
        tk.Label(titles, text='把 HTML 文件托管到本机，可选局域网访问与 FRP 穿透', bg=BG, fg=MUTED, font=self.font_sub).pack(anchor='w', pady=(px(2), 0))

        # source card: file + port + auto-open + LAN
        src = tk.Frame(main, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        src.grid(row=1, column=0, sticky='ew')
        src.columnconfigure(1, weight=1)

        tk.Label(src, text='HTML 文件', bg=CARD, fg=INK_2, font=self.font_label).grid(
            row=0, column=0, sticky='w', padx=(px(18), 0), pady=(px(12), px(8)))
        self.file_entry = self._make_entry(src, self.file_var, self.font_entry)
        self.file_entry.grid(row=0, column=1, sticky='ew', padx=px(4), pady=(px(10), px(6)), ipady=px(9))
        self.file_entry.bind('<Return>', self._on_enter)
        self.browse_btn = RoundButton(src, '浏览…', self._browse, font=self.font_btn, style='secondary', height=40, radius=9)
        self.browse_btn.grid(row=0, column=2, sticky='e', padx=(px(8), px(16)), pady=(px(10), px(6)))

        sep = tk.Frame(src, bg=LINE_SOFT, height=1)
        sep.grid(row=1, column=0, columnspan=3, sticky='ew', padx=px(18))

        tk.Label(src, text='端口', bg=CARD, fg=INK_2, font=self.font_label).grid(
            row=2, column=0, sticky='w', padx=(px(18), 0), pady=(px(10), px(12)))

        port_row = tk.Frame(src, bg=CARD)
        port_row.grid(row=2, column=1, columnspan=2, sticky='ew', padx=px(4), pady=(px(10), px(12)))

        self.minus_btn = RoundButton(port_row, '−', lambda: self._step_port(-1), font=self.font_btn_bold, style='secondary', height=36, width=38, padx=0, radius=9)
        self.minus_btn.pack(side='left')
        self.port_entry = self._make_entry(port_row, self.port_var, self.font_port, width=6, justify='center')
        self.port_entry.pack(side='left', padx=px(8), ipady=px(7))
        self.port_entry.bind('<Return>', self._on_enter)
        validate = (self.root.register(lambda p: p == '' or (p.isdigit() and len(p) <= 5)), '%P')
        self.port_entry.configure(validate='key', validatecommand=validate)
        self.plus_btn = RoundButton(port_row, '+', lambda: self._step_port(1), font=self.font_btn_bold, style='secondary', height=36, width=38, padx=0, radius=9)
        self.plus_btn.pack(side='left')
        tk.Label(port_row, text='1–65535', bg=CARD, fg=FAINT, font=self.font_small).pack(side='left', padx=(px(10), 0))

        auto_box = tk.Frame(port_row, bg=CARD)
        auto_box.pack(side='right')
        self.auto_toggle = Toggle(auto_box, value=True, bg=CARD)
        self.auto_toggle.pack(side='left')
        self.auto_label = tk.Label(auto_box, text='启动后自动打开浏览器', bg=CARD, fg=INK_2, font=self.font_body, cursor='hand2')
        self.auto_label.pack(side='left', padx=(px(8), 0))
        self.auto_label.bind('<Button-1>', lambda _e: self.auto_toggle.toggle())

        sep2 = tk.Frame(src, bg=LINE_SOFT, height=1)
        sep2.grid(row=3, column=0, columnspan=3, sticky='ew', padx=px(18))
        lan_row = tk.Frame(src, bg=CARD)
        lan_row.grid(row=4, column=0, columnspan=3, sticky='ew', padx=(px(18), px(16)), pady=(px(10), px(12)))
        self.lan_toggle = Toggle(lan_row, value=False, bg=CARD)
        self.lan_toggle.pack(side='left')
        self.lan_label = tk.Label(lan_row, text='允许局域网访问（192.168.x.x）', bg=CARD, fg=INK_2, font=self.font_body, cursor='hand2')
        self.lan_label.pack(side='left', padx=(px(8), 0))
        self.lan_label.bind('<Button-1>', lambda _e: self.lan_toggle.toggle())
        self.lan_hint = tk.Label(lan_row, text=self._lan_hint_text(), bg=CARD, fg=FAINT, font=self.font_small)
        self.lan_hint.pack(side='right')

        next_row = 2
        self._build_frp_card(main, next_row)
        next_row += 1

        # actions
        actions = tk.Frame(main, bg=BG)
        actions.grid(row=next_row, column=0, sticky='ew', pady=(px(12), px(10)))
        self.toggle_btn = RoundButton(actions, '启动服务', self.toggle, font=self.font_btn_bold, style='primary', height=42, width=128)
        self.toggle_btn.pack(side='left')
        self.open_btn = RoundButton(actions, '在浏览器中打开', self.open_browser, font=self.font_btn, style='secondary', height=42, width=150)
        self.open_btn.pack(side='left', padx=(px(10), 0))
        self.open_btn.set_enabled(False)
        self.copy_btn = RoundButton(actions, '复制地址', self.copy_url, font=self.font_btn, style='secondary', height=42, width=104)
        self.copy_btn.pack(side='left', padx=(px(10), 0))
        self.copy_btn.set_enabled(False)

        # status card
        self.status_card = tk.Frame(main, bg=CARD, highlightthickness=1, highlightbackground=LINE, highlightcolor=LINE)
        self.status_card.grid(row=next_row + 1, column=0, sticky='ew', pady=(0, px(10)))
        self._status_inner = tk.Frame(self.status_card, bg=CARD)
        self._status_inner.pack(fill='x', padx=px(16), pady=px(10))
        self.status_dot = tk.Canvas(self._status_inner, width=px(12), height=px(12), bg=CARD, highlightthickness=0, bd=0)
        self._dot_id = self.status_dot.create_oval(px(1), px(1), px(11), px(11), fill=IDLE_DOT, outline='')
        self.status_dot.pack(side='left', anchor='n', pady=(px(4), 0))
        self._status_right = tk.Frame(self._status_inner, bg=CARD)
        self._status_right.pack(side='left', fill='x', expand=True, padx=(px(10), 0))
        self._status_row1 = tk.Frame(self._status_right, bg=CARD)
        self._status_row1.pack(fill='x')
        self.status_title = tk.Label(self._status_row1, text='未启动', bg=CARD, fg=INK_2, font=self.font_body_bold)
        self.status_title.pack(side='left')
        self.status_text = tk.Label(self._status_row1, text='选择 HTML 文件与端口后点击「启动服务」', bg=CARD, fg=MUTED, font=self.font_body)
        self.status_text.pack(side='left', padx=(px(12), 0))
        self._status_row2 = tk.Frame(self._status_right, bg=CARD)
        self._lan_prefix = tk.Label(self._status_row2, text='局域网', bg=CARD, fg=MUTED, font=self.font_small)
        self._lan_prefix.pack(side='left')
        self.status_lan = tk.Label(self._status_row2, text='', bg=CARD, fg=INK_2, font=self.font_mono)
        self.status_lan.pack(side='left', padx=(px(12), 0))

        # log card
        log_card = tk.Frame(main, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        log_card.grid(row=next_row + 2, column=0, sticky='nsew')
        main.rowconfigure(next_row + 2, weight=1)
        log_card.columnconfigure(0, weight=1)
        log_card.rowconfigure(1, weight=1)

        head = tk.Frame(log_card, bg=CARD)
        head.grid(row=0, column=0, sticky='ew', padx=(px(16), px(10)), pady=(px(8), px(6)))
        tk.Label(head, text='访问日志', bg=CARD, fg=INK_2, font=self.font_label).pack(side='left')
        self.clear_btn = RoundButton(head, '清空', self.clear_log, font=self.font_small, style='ghost', height=28, width=60, radius=8)
        self.clear_btn.pack(side='right')

        wrap = tk.Frame(log_card, bg=LOG_BG, highlightthickness=1, highlightbackground='#1c2029')
        wrap.grid(row=1, column=0, sticky='nsew', padx=px(16), pady=(0, px(12)))
        scroll_style = ttk.Style(self.root)
        scroll_style.theme_use('clam')
        scroll_style.configure(
            'Dark.Vertical.TScrollbar', troughcolor=LOG_BG, background='#262c3b', bordercolor=LOG_BG,
            darkcolor='#262c3b', lightcolor='#262c3b', arrowcolor=MUTED, arrowsize=px(9), width=px(10), relief='flat',
        )
        scroll_style.map('Dark.Vertical.TScrollbar', background=[('active', '#39415a')], arrowcolor=[('active', INK_2)])
        self.log_scroll = ttk.Scrollbar(wrap, orient='vertical', style='Dark.Vertical.TScrollbar')
        self.log_scroll.pack(side='right', fill='y')
        self.log_text = tk.Text(
            wrap, bg=LOG_BG, fg=LOG_TEXT, bd=0, relief='flat', highlightthickness=0, height=6,
            wrap='word', font=self.font_log, padx=px(12), pady=px(10),
            state='disabled', cursor='arrow', insertwidth=0,
            selectbackground='#2b3a5c', selectforeground=INK,
            yscrollcommand=self.log_scroll.set,
        )
        self.log_scroll.configure(command=self.log_text.yview)
        self.log_text.pack(side='left', fill='both', expand=True)

        for name, color in (
            ('time', FAINT), ('ok', LOG_OK), ('warn', LOG_WARN), ('err', LOG_ERR),
            ('muted', MUTED), ('info', LOG_TEXT), ('placeholder', FAINT),
        ):
            self.log_text.tag_configure(name, foreground=color)
        self.log_text.configure(state='normal')
        self.log_text.insert('end', '等待请求…', ('placeholder',))
        self.log_text.configure(state='disabled')

    def _build_frp_card(self, main, row):
        card = tk.Frame(main, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        card.grid(row=row, column=0, sticky='ew')

        head = tk.Frame(card, bg=CARD)
        head.pack(fill='x', padx=px(18), pady=(px(10), px(6)))
        tk.Label(head, text='FRP 内网穿透', bg=CARD, fg=INK_2, font=self.font_label).pack(side='left')
        tk.Label(
            head, text='已检测到 FRP 文件' if self.frp_bin else '未检测到 FRP 文件',
            bg=CARD, fg=FAINT if self.frp_bin else LOG_WARN, font=self.font_small,
        ).pack(side='left', padx=(px(10), 0))
        sw = tk.Frame(head, bg=CARD)
        sw.pack(side='right')
        self.frp_toggle = Toggle(sw, value=False, bg=CARD, command=self._on_frp_toggle)
        self.frp_toggle.pack(side='left')
        self.frp_switch_label = tk.Label(
            sw, text='启用 FRP 穿透', bg=CARD, fg=INK_2 if self.frp_bin else FAINT, font=self.font_body,
            cursor='hand2' if self.frp_bin else '',
        )
        self.frp_switch_label.pack(side='left', padx=(px(8), 0))
        self.frp_switch_label.bind('<Button-1>', lambda _e: self.frp_toggle.toggle())

        form = tk.Frame(card, bg=CARD)
        form.pack(fill='x', padx=px(18), pady=(0, px(6)))
        self.frp_token_var = tk.StringVar()
        self.frp_token_entry = None
        self.frp_link = None
        if self.frp_bin:
            tk.Label(form, text='令牌或命令', bg=CARD, fg=MUTED, font=self.font_small).pack(side='left')
            self.frp_token_entry = self._make_entry(form, self.frp_token_var, self.font_entry, width=12)
            self.frp_token_entry.pack(side='left', fill='x', expand=True, padx=(px(6), px(10)), ipady=px(7))
            self.frp_token_entry.bind('<Return>', self._on_enter)
            tk.Label(form, text='可粘贴  ./frpc -t 令牌', bg=CARD, fg=FAINT, font=self.font_small).pack(side='left')
        else:
            tk.Label(
                form, text='请将 frpc 放入程序目录的 FRP 文件夹后重启本程序',
                bg=CARD, fg=MUTED, font=self.font_small,
            ).pack(side='left')
            link = tk.Label(form, text='GitHub 下载 frp ↗', bg=CARD, fg=FOCUS, font=self.font_small, cursor='hand2')
            link.pack(side='right')
            link.bind('<Button-1>', lambda _e: webbrowser.open(FRP_GITHUB_URL))
            link.bind('<Enter>', lambda _e: link.configure(fg='#a9c4ff'))
            link.bind('<Leave>', lambda _e: link.configure(fg=FOCUS))
            self.frp_link = link

        foot = tk.Frame(card, bg=CARD)
        foot.pack(fill='x', padx=px(18), pady=(0, px(8)))
        if self.frp_bin:
            tk.Label(foot, text='令牌由服务商后台提供，隧道在服务商后台配置', bg=CARD, fg=FAINT, font=self.font_small).pack(side='left')
        self.frp_status_label = tk.Label(
            foot, text='未启用' if self.frp_bin else '未检测到 FRP 文件',
            bg=CARD, fg=MUTED if self.frp_bin else LOG_WARN, font=self.font_small,
        )
        self.frp_status_label.pack(side='right')
        self.frp_toggle.set_enabled(bool(self.frp_bin))

    def _on_frp_toggle(self, value):
        if self.frp_status_label is None or self.server is not None:
            return
        self.frp_status_label.configure(text='已启用，随服务启动' if value else '未启用', fg=MUTED)

    def _set_frp_status(self, kind, text):
        if self.frp_status_label is None:
            return
        if kind == 'connected':
            self.frp_status_label.configure(text=text, fg=LOG_OK)
        elif kind == 'pending':
            self.frp_status_label.configure(text=text, fg=LOG_WARN)
        elif kind == 'failed':
            self.frp_status_label.configure(text=text, fg=LOG_ERR)
        else:
            self.frp_status_label.configure(text=text, fg=MUTED if self.frp_bin else LOG_WARN)

    def _read_frp_token(self):
        token = parse_frp_token(self.frp_token_var.get())
        if not token or any(ch.isspace() for ch in token):
            messagebox.showerror('FRP 配置无效', '请填写 FRP 令牌，或直接粘贴启动命令（如  ./frpc -t 令牌）。', parent=self.root)
            return None
        return token

    def _start_frp(self, token):
        self._set_frp_status('pending', '正在启动 FRP…')
        try:
            flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
            self.frp_procs = []
            proc = self._spawn_frpc(token, flags)
            self.frp_procs.append(('frpc', proc))
            self._log('FRP 已启动  frpc -t ' + token, 'info')
        except OSError as e:
            self._stop_frp()
            self._log('FRP 启动失败：%s' % e, 'err')
            self._set_frp_status('failed', '启动失败，详见日志')
            messagebox.showerror('FRP 启动失败', '无法启动 FRP 程序：\n%s' % e, parent=self.root)

    def _spawn_frpc(self, token, flags):
        exe = self.frp_bin
        proc = subprocess.Popen(
            [exe, '-t', token], cwd=os.path.dirname(exe), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding='utf-8', errors='replace', creationflags=flags,
        )
        threading.Thread(target=self._pump_process, args=(proc,), daemon=True).start()
        return proc

    def _pump_process(self, proc):
        try:
            for line in iter(proc.stdout.readline, ''):
                line = line.strip()
                if not line:
                    continue
                low = line.lower()
                tag = 'muted'
                if 'success' in low:
                    tag = 'ok'
                elif 'error' in low or 'failed' in low or 'panic' in low:
                    tag = 'err'
                elif 'warn' in low:
                    tag = 'warn'
                self.log_queue.put((time.strftime('%H:%M:%S'), '[frpc] ' + line, tag))
                if 'login to server success' in low:
                    self.frp_events.put(('pending', '已登录服务器，正在建立隧道…'))
                elif 'start error' in low or 'login to server failed' in low:
                    self.frp_events.put(('failed', '连接失败，详见日志'))
                elif 'success' in low and ('start proxy' in low or ('proxy' in low and 'start' in low) or 'running' in low):
                    self.frp_events.put(('connected', '已连接，隧道已启动'))
        except Exception:
            pass
        if any(p is proc for _n, p in self.frp_procs) and proc.poll() is not None:
            self.frp_events.put(('failed', 'FRP 已退出，详见日志'))

    def _stop_frp(self):
        procs, self.frp_procs = self.frp_procs, []
        for _name, proc in procs:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass
        for _name, proc in procs:
            try:
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        if procs:
            self._log('FRP 已停止', 'muted')
        try:
            while True:
                self.frp_events.get_nowait()
        except queue.Empty:
            pass
        if self.frp_status_label is not None:
            self._set_frp_status('idle', '未启动' if self.frp_bin else '未检测到 FRP 文件')

    def _step_port(self, delta):
        text = self.port_var.get().strip()
        value = int(text) if text.isdigit() else DEFAULT_PORT
        self.port_var.set(str(max(1, min(65535, value + delta))))

    def _browse(self):
        current = self.file_var.get().strip()
        initial = os.path.dirname(current) if current and os.path.isdir(os.path.dirname(current)) else APP_DIR
        path = filedialog.askopenfilename(
            parent=self.root,
            title='选择 HTML 文件',
            initialdir=initial,
            filetypes=[('HTML 文件', '*.html *.htm'), ('所有文件', '*.*')],
        )
        if path:
            self.file_var.set(path.replace('\\', '/'))

    def _on_enter(self, _event):
        if self.server is None:
            self.toggle()

    def toggle(self):
        if self.server is None:
            self.start()
        else:
            self.stop()

    def start(self):
        target = self.file_var.get().strip().strip('"')
        if not target:
            messagebox.showwarning('缺少文件', '请先选择或填写 HTML 文件路径。', parent=self.root)
            return
        path = os.path.abspath(target)
        if os.path.isfile(path):
            directory = os.path.dirname(path)
            url_path = '/' + quote(os.path.basename(path))
        elif os.path.isdir(path):
            directory, url_path = path, '/'
        else:
            messagebox.showerror('路径不存在', '找不到文件或目录：\n%s' % path, parent=self.root)
            return

        port_text = self.port_var.get().strip()
        if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
            messagebox.showerror('端口无效', '端口必须是 1–65535 之间的整数。', parent=self.root)
            return
        port = int(port_text)

        frp_token = None
        if self.frp_bin and self.frp_toggle.value:
            frp_token = self._read_frp_token()
            if frp_token is None:
                return
        lan_on = self.lan_toggle.value
        bind_host = '0.0.0.0' if lan_on else HOST
        try:
            server = bind_server(directory, port, handler_class=GuiHandler, host=bind_host)
        except OSError as e:
            self._log('启动失败：端口 %d 不可用（%s）' % (port, e), 'err')
            messagebox.showerror('端口不可用', '无法在 %s:%d 上启动服务：\n%s\n\n请换一个端口后重试。' % (bind_host, port, e), parent=self.root)
            return

        self.server = server
        self.url = 'http://%s:%d%s' % (HOST, port, url_path)
        self.lan_url = ''
        if lan_on and self.lan_ips:
            self.lan_url = 'http://%s:%d%s' % (self.lan_ips[0], port, url_path)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        self._log('服务已启动  ' + self.url, 'ok')
        if lan_on:
            if self.lan_url:
                self._log('局域网访问  ' + self.lan_url, 'info')
            else:
                self._log('已监听 0.0.0.0，但未检测到局域网 IP', 'warn')
        self._log('目录  ' + directory, 'muted')
        self._apply_status(True)
        self.toggle_btn.set_text('停止服务')
        self.toggle_btn.set_style('danger')
        self.open_btn.set_enabled(True)
        self.copy_btn.set_enabled(True)
        self.copy_btn.set_text('复制地址')
        self._set_inputs_enabled(False)
        if frp_token is not None:
            self._start_frp(frp_token)

        if self.auto_toggle.value:
            threading.Thread(target=webbrowser.open, args=(self.url,), daemon=True).start()

    def stop(self):
        self._stop_frp()
        server, self.server = self.server, None
        if server is not None:
            server.shutdown()
            server.server_close()
            self._log('服务已停止，端口已释放', 'muted')
        self.url = ''
        self.lan_url = ''
        self._apply_status(False)
        self.toggle_btn.set_text('启动服务')
        self.toggle_btn.set_style('primary')
        self.open_btn.set_enabled(False)
        self.copy_btn.set_enabled(False)
        self._set_inputs_enabled(True)

    def _apply_status(self, running):
        if running:
            card, border, dot, title_fg = RUN_CARD, RUN_BORDER, RUN_DOT, RUN_TITLE
            title, text, font, text_fg = '运行中', self.url, self.font_mono, INK
        else:
            card, border, dot, title_fg = CARD, LINE, IDLE_DOT, INK_2
            title, text, font, text_fg = '未启动', '选择 HTML 文件与端口后点击「启动服务」', self.font_body, MUTED
        self.status_card.configure(bg=card, highlightbackground=border, highlightcolor=border)
        for w in (self._status_inner, self.status_dot, self._status_right, self._status_row1,
                  self._status_row2, self.status_title, self.status_text, self._lan_prefix, self.status_lan):
            w.configure(bg=card)
        self.status_dot.itemconfigure(self._dot_id, fill=dot)
        self.status_title.configure(text=title, fg=title_fg)
        self.status_text.configure(text=text, fg=text_fg, font=font)
        if running and self.lan_url:
            self.status_lan.configure(text=self.lan_url)
            self._status_row2.pack(fill='x', pady=(px(4), 0))
        else:
            self._status_row2.pack_forget()

    def _set_inputs_enabled(self, enabled):
        state = 'normal' if enabled else 'disabled'
        self.file_entry.configure(state=state)
        self.port_entry.configure(state=state)
        self.browse_btn.set_enabled(enabled)
        self.minus_btn.set_enabled(enabled)
        self.plus_btn.set_enabled(enabled)
        self.auto_toggle.set_enabled(enabled)
        self.lan_toggle.set_enabled(enabled)
        if self.frp_bin:
            self.frp_token_entry.configure(state=state)
            self.frp_toggle.set_enabled(enabled)

    def open_browser(self):
        if self.url:
            threading.Thread(target=webbrowser.open, args=(self.url,), daemon=True).start()

    def copy_url(self):
        if not self.url:
            return
        target = self.lan_url if (self.lan_toggle.value and self.lan_url) else self.url
        self.root.clipboard_clear()
        self.root.clipboard_append(target)
        self.copy_btn.set_text('已复制')
        self.root.after(1300, self._restore_copy_label)

    def _restore_copy_label(self):
        if self.server is not None:
            self.copy_btn.set_text('复制地址')

    def clear_log(self):
        self.log_text.configure(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.insert('end', '等待请求…', ('placeholder',))
        self.log_text.configure(state='disabled')
        self._placeholder = True

    def _log(self, message, tag='info'):
        self.log_queue.put((time.strftime('%H:%M:%S'), message, tag))

    def _drain_log(self):
        try:
            while True:
                kind, text = self.frp_events.get_nowait()
                self._set_frp_status(kind, text)
        except queue.Empty:
            pass
        entries = []
        try:
            while True:
                entries.append(self.log_queue.get_nowait())
        except queue.Empty:
            pass
        if entries:
            t = self.log_text
            t.configure(state='normal')
            if self._placeholder:
                t.delete('1.0', 'end')
                self._placeholder = False
            for ts, msg, tag in entries:
                t.insert('end', ts + '  ', ('time',))
                t.insert('end', msg + '\n', (tag,))
            total = int(t.index('end-1c').split('.')[0])
            if total > 400:
                t.delete('1.0', '%d.0' % (total - 300))
            t.see('end')
            t.configure(state='disabled')
        self.root.after(120, self._drain_log)

    def _on_close(self):
        self.stop()
        self.root.destroy()


def _enable_dpi():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _apply_dark_titlebar(root):
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        flag = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(flag), ctypes.sizeof(flag)) == 0:
                break
    except Exception:
        pass


def main():
    global SCALE
    _enable_dpi()
    root = tk.Tk()
    try:
        SCALE = min(3.0, max(1.0, root.winfo_fpixels('1i') / 96.0))
    except Exception:
        SCALE = 1.0
    App(root)
    _apply_dark_titlebar(root)
    root.mainloop()


if __name__ == '__main__':
    main()
