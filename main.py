"""AI 桌面陪伴 · 免费核心 + 亲密度成长 + 托盘自启 + 陪伴卡片 + 可选 LLM
纯 Win32 分层透明置顶窗口 + Pillow 绘制，零第三方 GUI 依赖。

交互：
  左键拖动 = 挪位置
  双击     = 摸摸头（亲密度 +5 / 台词 / 爱心 / 可能升级）
  右键     = 菜单（摸摸 / 切角色 / 聊两句 / 陪伴卡片 / 陪伴日记 / 自启 / 重置 / 退出）
  托盘右键 = 同一个菜单
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import random
import sys
import threading
import time

from PIL import Image, ImageDraw, ImageFont

import brain
import desktop
from renderer import draw_pet, draw_pet_illustration

BASE = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
SKINS_DIR = os.path.join(BASE, "skins")
DATA_DIR = os.path.join(BASE, "data")
# 体型档位：窗口尺寸 / 立绘边长 / 立绘坐标 / 气泡字号
SIZE_PRESETS = {
    "S":  {"label": "小",   "w": 300, "h": 250, "pet": 150, "px": 75, "py": 78,  "font": 13},
    "M":  {"label": "中",   "w": 380, "h": 340, "pet": 220, "px": 80, "py": 105, "font": 15},
    "L":  {"label": "大",   "w": 460, "h": 430, "pet": 300, "px": 80, "py": 118, "font": 16},
    "XL": {"label": "特大", "w": 540, "h": 510, "pet": 380, "px": 80, "py": 125, "font": 17},
}
W, H = 380, 340
PET_SIZE = 220
PET_X, PET_Y = 80, 105
BUBBLE_FONT = None

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

# Python 3.13 便携版 wintypes 缺以下结构体，自定义补齐
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte)]


WNDCLASSW = desktop.WNDCLASSW

# 显式声明关键 API 参数/返回类型，避免 64 位指针截断
kernel32.GetModuleHandleW.restype = wt.HMODULE
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.CreatePopupMenu.restype = wt.HMENU
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wt.HWND, ctypes.c_void_p]
user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.SetCapture.argtypes = [wt.HWND]
user32.ReleaseCapture.argtypes = []
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wt.UINT]
user32.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT),
                                       ctypes.POINTER(wt.SIZE), wt.HDC, ctypes.POINTER(wt.POINT),
                                       wt.DWORD, ctypes.POINTER(BLENDFUNCTION), wt.DWORD]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowW.restype = wt.HWND
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.POINTER(BITMAPINFO), wt.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteObject.restype = wt.BOOL

WM_LLM_RESULT = 0x0800 + 30   # 后台 LLM 线程回传结果
WM_LLM_THINK = 0x0800 + 31    # 开始思考提示

# ---------- 加载皮肤 ----------
def load_skins():
    skins = {}
    if not os.path.isdir(SKINS_DIR):
        return skins
    for name in sorted(os.listdir(SKINS_DIR)):
        path = os.path.join(SKINS_DIR, name, "manifest.json")
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                m = json.load(f)
            m["_dir"] = os.path.dirname(path)
            skins[m["id"]] = m
    return skins


def get_font(size):
    for p in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
              "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------- 气泡绘制 ----------
def wrap_text(text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        test = cur + ch
        if font.getlength(test) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def draw_bubble(img, text, font):
    d = ImageDraw.Draw(img)
    lines = wrap_text(text, font, W - 70)
    line_h = 26
    pad_x, pad_y = 16, 12
    tw = max(font.getlength(ln) for ln in lines)
    bw = min(W - 30, tw + pad_x * 2)
    bh = len(lines) * line_h + pad_y * 2
    x0, y0 = (W - bw) / 2, 12
    x1, y1 = x0 + bw, y0 + bh
    d.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=(255, 255, 255, 245),
                        outline=(210, 200, 195, 255), width=2)
    d.polygon([(W / 2 - 8, y1 - 1), (W / 2 + 8, y1 - 1), (W / 2, y1 + 12)],
              fill=(255, 255, 255, 245))
    for i, ln in enumerate(lines):
        d.text((x0 + pad_x, y0 + pad_y + i * line_h), ln, font=font,
               fill=(70, 58, 52, 255))


# ---------- 位图 -> BGRA -> UpdateLayeredWindow ----------
class Layered:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.dc = gdi32.CreateCompatibleDC(None)
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = W
        bmi.bmiHeader.biHeight = -H
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0
        self.bits = ctypes.c_void_p()
        self.bmp = gdi32.CreateDIBSection(self.dc, ctypes.byref(bmi), 0,
                                          ctypes.byref(self.bits), None, 0)
        self.old = gdi32.SelectObject(self.dc, self.bmp)

    def resize(self, w, h):
        """重建 DIBSection 以匹配新的窗口尺寸"""
        gdi32.SelectObject(self.dc, self.old)
        gdi32.DeleteObject(self.bmp)
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0
        self.bits = ctypes.c_void_p()
        self.bmp = gdi32.CreateDIBSection(self.dc, ctypes.byref(bmi), 0,
                                          ctypes.byref(self.bits), None, 0)
        self.old = gdi32.SelectObject(self.dc, self.bmp)

    def present(self, img):
        r, g, b, a = img.convert("RGBA").split()
        bgra = Image.merge("RGBA", (b, g, r, a)).tobytes()
        ctypes.memmove(self.bits, bgra, len(bgra))
        pt = wt.POINT(0, 0)
        size = wt.SIZE(W, H)
        blend = BLENDFUNCTION()
        blend.BlendOp = 0
        blend.BlendFlags = 0
        blend.SourceConstantAlpha = 255
        blend.AlphaFormat = 1  # AC_SRC_ALPHA
        # pptDst 传 None：只更新内容，不改窗口位置，否则每帧都会把窗口拽回 (0,0)
        user32.UpdateLayeredWindow(self.hwnd, None, None,
                                   ctypes.byref(size), self.dc, ctypes.byref(pt),
                                   0, ctypes.byref(blend), 0x00000002)


# ---------- 状态 ----------
class State:
    def __init__(self):
        self.skins = load_skins()
        self.skin_id = "mochi" if "mochi" in self.skins else (list(self.skins)[0] if self.skins else None)
        self.mem = brain.load_memory()
        self.cfg = brain.load_config()
        self.mood = "idle"
        self.mood_until = 0
        self.bubble = ""
        self.bubble_until = 0
        self.frame = 0
        self.dragging = False
        self.drag_off = (0, 0)
        self.idle_ticks = 0
        self.started_at = time.time()
        self.last_company_ts = time.time()
        self.layered = None
        self.hwnd = None
        self.tray_ico = os.path.join(DATA_DIR, "tray.ico")
        self.llm_result = None
        self.size = "M"
        self.custom_pet = 220


ST = State()


def preset_from_pet(pet):
    """由任意立绘边长推导整套窗口尺寸（与四档预设同一套比例）"""
    pet = max(100, min(600, int(pet)))
    # 参照 M 档 pet220 -> 窗口380x340, px80, py105 的比例
    w = int(round(pet * 380 / 220))
    h = int(round(pet * 340 / 220))
    px = int(round(pet * 80 / 220))
    py = int(round(pet * 105 / 220))
    font = max(12, min(18, int(round(pet / 15))))
    return {"label": f"自定义 {pet}px", "w": w, "h": h, "pet": pet,
            "px": px, "py": py, "font": font}


def apply_size(key):
    """把全局尺寸变量切换到指定档位或自定义尺寸"""
    global W, H, PET_SIZE, PET_X, PET_Y, BUBBLE_FONT
    if isinstance(key, (int, float)):
        p = preset_from_pet(key)
        ST.size = "CUSTOM"
        ST.custom_pet = p["pet"]
    else:
        p = SIZE_PRESETS.get(key, SIZE_PRESETS["M"])
        ST.size = key if key in SIZE_PRESETS else "M"
        ST.custom_pet = p["pet"]
    W, H = p["w"], p["h"]
    PET_SIZE = p["pet"]
    PET_X, PET_Y = p["px"], p["py"]
    BUBBLE_FONT = get_font(p["font"])


def save_pos():
    """把当前窗口位置写入配置"""
    if not ST.hwnd:
        return
    r = wt.RECT()
    user32.GetWindowRect(ST.hwnd, ctypes.byref(r))
    ST.cfg["pos"] = [r.left, r.top]
    brain.save_config(ST.cfg)


def clamp_pos(x, y):
    """限制窗口不致完全拖出屏幕（留出 60px 可抓区域）"""
    sw = user32.GetSystemMetrics(0)
    sh = user32.GetSystemMetrics(1)
    x = max(-(W - 60), min(sw - 60, x))
    y = max(0, min(sh - 60, y))
    return x, y


def set_size(size_key, feedback=True):
    """运行时切换体型：更新窗口、重建画布、保存偏好"""
    apply_size(size_key)
    # 存配置：预设存档位名，自定义存像素数值
    ST.cfg["size"] = ST.custom_pet if ST.size == "CUSTOM" else ST.size
    brain.save_config(ST.cfg)
    if ST.hwnd:
        # SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE
        user32.SetWindowPos(ST.hwnd, 0, 0, 0, W, H, 0x0002 | 0x0004 | 0x0010)
        if ST.layered:
            ST.layered.resize(W, H)
        px, py = ST.cfg.get("pos") or (300, 200)
        x, y = clamp_pos(px, py)
        user32.SetWindowPos(ST.hwnd, 0, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)
        render()
    if feedback:
        label = f"自定义 {ST.custom_pet}px" if ST.size == "CUSTOM" else SIZE_PRESETS[ST.size]["label"]
        say(f"换个体型～{label}刚好好", "happy", 3.0)


def custom_size_dialog():
    """弹出输入窗，让用户输入任意立绘像素大小"""
    cur = ST.custom_pet
    val = desktop.input_dialog("自定义大小", "输入宠物大小（100 ~ 600 之间的数字，单位 px）：\n\n推荐：150 小 / 220 中 / 300 大 / 380 特大", str(cur))
    if val is None:
        return
    try:
        pet = int(float(val.strip()))
    except ValueError:
        desktop.info_dialog("自定义大小", "请输入有效数字～")
        return
    pet = max(100, min(600, pet))
    set_size(pet)


# ---------- 窗口过程 ----------
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


def say(text, mood=None, seconds=4.5):
    ST.bubble = text
    ST.bubble_until = time.time() + seconds
    if mood:
        ST.mood = mood
        ST.mood_until = time.time() + seconds


def check_upgrade(prev_lv):
    if ST.mem.get("level", 1) > prev_lv:
        say(brain.level_up_phrase(ST.mem["level"]), "love", 6.0)
        return True
    return False


def refresh_tray():
    """重新生成托盘图标（跟随当前皮肤）"""
    if not ST.hwnd:
        return
    skin = ST.skins.get(ST.skin_id)
    if not skin:
        return
    avatar = os.path.join(skin["_dir"], "avatar.png")
    if os.path.isfile(avatar):
        try:
            desktop.make_ico(avatar, ST.tray_ico)
            desktop.tray_add(ST.hwnd, ST.tray_ico, f"{skin['name']} · Lv{ST.mem['level']} {brain.level_title(ST.mem['level'])}")
        except Exception:
            pass


def pat():
    prev = ST.mem.get("level", 1)
    ST.mem["pat_count"] = ST.mem.get("pat_count", 0) + 1
    brain.add_affinity(ST.mem, 5)
    ST.idle_ticks = 0
    if not check_upgrade(prev):
        say(brain.pick_phrase(ST.skins[ST.skin_id], "pat", ST.mem), "love", 4.0)
    refresh_tray()


def switch_skin(sid):
    if sid not in ST.skins:
        return
    ST.skin_id = sid
    ST.mood = "happy"
    ST.mood_until = time.time() + 2.5
    say(f"我是{ST.skins[sid]['name']}，{ST.skins[sid]['tagline']}", "happy", 4.0)
    refresh_tray()


def _llm_worker(text):
    """后台线程调 LLM，结果通过自定义消息回主线程，不卡界面"""
    try:
        reply = brain.llm_reply(ST.skins[ST.skin_id], text, ST.mem, ST.cfg)
        ST.llm_result = reply
    except Exception:
        ST.llm_result = None
    if ST.hwnd:
        user32.PostMessageW(ST.hwnd, WM_LLM_RESULT, 0, 0)


def start_chat():
    """弹出聊天输入窗，输入后异步请求 LLM；无 Key 自动回退本地台词"""
    text = desktop.input_dialog("跟它聊两句", f"想对 {ST.skins[ST.skin_id]['name']} 说点什么？", "")
    if not text or not text.strip():
        return
    text = text.strip()
    ST.idle_ticks = 0
    ST.llm_last_text = text
    if not ST.cfg.get("api_key"):
        # 无 Key：本地兜底 + 引导
        reply = brain.pick_phrase(ST.skins[ST.skin_id], "talk", ST.mem) if "talk" in ST.skins[ST.skin_id]["phrases"] \
            else brain.pick_phrase(ST.skins[ST.skin_id], "idle", ST.mem)
        say(reply + "（填 config.json 的 api_key 可解锁真聊天）", "talk", 6.0)
        return
    say("嗯……让我想想", "talk", 3.0)
    threading.Thread(target=_llm_worker, args=(text,), daemon=True).start()


def make_card():
    """生成陪伴卡片存到桌面"""
    try:
        desk = os.path.join(os.path.expanduser("~"), "Desktop")
        if not os.path.isdir(desk):
            desk = BASE
        name = ST.skins[ST.skin_id]["name"]
        phrase = ST.bubble or brain.pick_phrase(ST.skins[ST.skin_id], "idle", ST.mem)
        out = os.path.join(desk, f"陪伴卡片_{name}_{time.strftime('%Y%m%d')}.png")
        desktop.make_company_card(ST.skins[ST.skin_id], ST.mem, phrase, out)
        say(f"陪伴卡片存好啦，去桌面看～", "happy", 5.0)
    except Exception as e:
        say("卡片生成失败了……", "surprised", 3.5)


def show_diary():
    """陪伴日记：累计、等级、近 7 天"""
    mem = ST.mem
    lv = mem.get("level", 1)
    lines = [
        f"陪伴日记 · {ST.skins[ST.skin_id]['name']}",
        "",
        f"亲密度 Lv{lv} {brain.level_title(lv)}（{mem.get('affinity', 0)} 分）",
        f"{brain.level_perk(lv)}",
        f"累计：{brain.company_days(mem)} 天 / {brain.total_hours(mem)} 小时 / 摸摸头 {mem.get('pat_count', 0)} 次",
        "",
        "近 7 天陪伴（分钟）：",
    ]
    daily = mem.get("daily", {})
    for i in range(6, -1, -1):
        day = time.strftime("%Y-%m-%d", time.localtime(time.time() - i * 86400))
        mins = round(daily.get(day, 0) / 60)
        lines.append(f"  {day}   {mins} 分钟")
    desktop.info_dialog("陪伴日记", "\n".join(lines))


def toggle_autostart():
    enable = not desktop.is_autostart()
    desktop.set_autostart(enable)
    ST.cfg["autostart"] = enable
    brain.save_config(ST.cfg)
    say("开机自动陪你啦～" if enable else "好，开机就不打扰你了", "talk", 3.5)


def show_menu(hwnd):
    menu = user32.CreatePopupMenu()
    items = [("摸摸头", 101)]
    for i, (sid, m) in enumerate(ST.skins.items()):
        flag = 0x00000008 if sid == ST.skin_id else 0  # MF_CHECKED
        items.append((f"切换：{m['name']}（{m['species']}）", 200 + i, flag))
    items += [
        ("聊两句", 303, 0),
        ("生成陪伴卡片", 304, 0),
        ("陪伴日记 / 亲密度", 305, 0),
        ("开机自启" + (" ✓" if desktop.is_autostart() else ""), 306, 0),
    ]
    for i, (key, p) in enumerate(SIZE_PRESETS.items()):
        flag = 0x00000008 if ST.size == key else 0
        items.append((f"体型：{p['label']}", 400 + i, flag))
    items.append((f"自定义大小…（当前 {ST.custom_pet}px）", 410,
                  0x00000008 if ST.size == "CUSTOM" else 0))
    items += [
        ("立刻说一句", 301, 0),
        ("重置记忆", 302, 0),
        ("退出", 999, 0),
    ]
    for item in items:
        label, cid = item[0], item[1]
        flag = item[2] if len(item) > 2 else 0
        user32.AppendMenuW(menu, flag, cid, label)
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    user32.TrackPopupMenu(menu, 0, pt.x, pt.y, 0, hwnd, None)
    user32.DestroyMenu(menu)


def on_command(cid):
    if cid == 101:
        pat()
    elif cid == 301:
        scene = brain.decide_scene(ST.mem, ST.idle_ticks)
        say(brain.pick_phrase(ST.skins[ST.skin_id], scene, ST.mem), "talk", 4.5)
    elif cid == 302:
        if os.path.exists(brain.MEMORY_FILE):
            os.remove(brain.MEMORY_FILE)
        ST.mem = brain.load_memory()
        say("嗯……好像有什么被清零了", "surprised", 3.5)
        refresh_tray()
    elif cid == 303:
        start_chat()
    elif cid == 304:
        make_card()
    elif cid == 305:
        show_diary()
    elif cid == 306:
        toggle_autostart()
    elif 400 <= cid < 400 + len(SIZE_PRESETS):
        set_size(list(SIZE_PRESETS)[cid - 400])
    elif cid == 410:
        custom_size_dialog()
    elif cid == 999:
        shutdown()
    elif 200 <= cid < 200 + len(ST.skins):
        sid = list(ST.skins)[cid - 200]
        switch_skin(sid)


def shutdown():
    brain.on_close(ST.mem, ST.started_at)
    desktop.tray_remove(ST.hwnd)
    user32.PostQuitMessage(0)


def wndproc(hwnd, msg, wparam, lparam):
    if msg == 0x0201:  # WM_LBUTTONDOWN
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        rect = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        ST.drag_off = (pt.x - rect.left, pt.y - rect.top)
        ST.dragging = True
        user32.SetCapture(hwnd)
        return 0
    elif msg == 0x0202:  # WM_LBUTTONUP
        if ST.dragging:
            ST.dragging = False
            user32.ReleaseCapture()
            save_pos()  # 记住拖到的位置
        return 0
    elif msg == 0x0203:  # WM_LBUTTONDBLCLK
        pat()
        return 0
    elif msg == 0x0204:  # WM_RBUTTONUP
        show_menu(hwnd)
        return 0
    elif msg == 0x0200:  # WM_MOUSEMOVE
        if ST.dragging:
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            x, y = clamp_pos(pt.x - ST.drag_off[0], pt.y - ST.drag_off[1])
            user32.SetWindowPos(hwnd, 0, x, y, 0, 0, 0x0001 | 0x0004)  # NOSIZE | NOACTIVATE
        return 0
    elif msg == 0x0111:  # WM_COMMAND
        on_command(wparam & 0xFFFF)
        return 0
    elif msg == desktop.TRAY_MSG:  # 托盘回调
        ev = lparam & 0xFFFF
        if ev in (0x0205, 0x0203):  # WM_RBUTTONUP / WM_LBUTTONDBLCLK
            show_menu(hwnd)
        return 0
    elif msg == WM_LLM_RESULT:
        reply = ST.llm_result
        ST.llm_result = None
        if reply:
            brain.remember_talk(ST.mem, ST.llm_last_text, reply)
            say(reply, "talk", 6.0)
        else:
            fallback = brain.pick_phrase(ST.skins[ST.skin_id], "idle", ST.mem)
            say(fallback, "talk", 4.5)
        return 0
    elif msg == 0x0113:  # WM_TIMER
        ST.frame += 1
        ST.idle_ticks += 1
        now = time.time()
        if ST.mood != "idle" and now > ST.mood_until:
            ST.mood = "idle"
        if ST.bubble and now > ST.bubble_until:
            ST.bubble = ""
        # 每 10 秒累计陪伴时长（写入日记 + 每 60 秒 +1 亲密度）
        if now - ST.last_company_ts >= 10:
            secs = int(now - ST.last_company_ts)
            ST.last_company_ts = now
            prev = ST.mem.get("level", 1)
            up, lv = brain.add_company_seconds(ST.mem, secs)
            if up:
                say(brain.level_up_phrase(lv), "love", 6.0)
                refresh_tray()
        # 主动关心事件（深夜 / 久坐，带冷却）
        care = brain.care_event(ST.mem, ST.idle_ticks, ST.frame)
        if care and not ST.bubble:
            say(brain.pick_phrase(ST.skins[ST.skin_id], care, ST.mem), "talk", 5.0)
        # 定时碎碎念
        if not ST.dragging and ST.frame % 130 == 0 and not ST.bubble:
            scene = brain.decide_scene(ST.mem, ST.idle_ticks)
            say(brain.pick_phrase(ST.skins[ST.skin_id], scene, ST.mem), "talk", 4.5)
        render()
        return 0
    elif msg == 0x0010:  # WM_CLOSE
        shutdown()
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def render():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    skin = ST.skins[ST.skin_id]
    pet = draw_pet_illustration(skin, mood=ST.mood, frame=ST.frame, size=PET_SIZE)
    if pet is None:
        pet = draw_pet(skin, mood=ST.mood, frame=ST.frame, size=PET_SIZE)
    img.alpha_composite(pet, (PET_X, PET_Y))
    if ST.bubble:
        draw_bubble(img, ST.bubble, BUBBLE_FONT)
    ST.layered.present(img)


def main():
    apply_size(ST.cfg.get("size", "M"))  # 恢复上次体型（档位名或自定义 px）
    desktop.enable_dpi_awareness()  # 必须在创建窗口前
    hinst = kernel32.GetModuleHandleW(None)
    global _WNDPROC_REF
    _WNDPROC_REF = WNDPROC(wndproc)  # 全局保活，防止回调被 GC
    wc = WNDCLASSW()
    wc.lpfnWndProc = ctypes.cast(_WNDPROC_REF, ctypes.c_void_p)
    wc.hInstance = hinst
    wc.lpszClassName = "NikiDesktopPet"
    wc.style = 0x0002 | 0x0001 | 0x0008  # HREDRAW | VREDRAW | DBLCLKS
    user32.RegisterClassW(ctypes.byref(wc))
    ex_style = 0x00080000 | 0x00000008 | 0x00000080  # LAYERED | TOPMOST | TOOLWINDOW
    saved_pos = ST.cfg.get("pos") or (300, 200)
    init_x, init_y = clamp_pos(saved_pos[0], saved_pos[1])
    hwnd = user32.CreateWindowExW(ex_style, "NikiDesktopPet", "DesktopPet",
                                  0x80000000, init_x, init_y, W, H, None, None, hinst, None)
    ST.hwnd = hwnd
    ST.layered = Layered(hwnd)
    user32.ShowWindow(hwnd, 5)  # SW_SHOW
    user32.SetTimer(hwnd, 1, 55, None)

    # 按 config 同步开机自启
    if ST.cfg.get("autostart") and not desktop.is_autostart():
        desktop.set_autostart(True)
    refresh_tray()

    prev = ST.mem.get("level", 1)
    ST.mem, scene, hours = brain.on_open(ST.mem)
    if not check_upgrade(prev):
        say(brain.pick_phrase(ST.skins[ST.skin_id], scene, ST.mem, hours), "greeting", 5.0)
    refresh_tray()
    render()

    msg = wt.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


if __name__ == "__main__":
    main()
