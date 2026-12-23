"""Windows 系统能力封装：高 DPI、托盘、开机自启、聊天输入窗、陪伴卡片。
纯 ctypes + Pillow，零第三方依赖。
"""
import ctypes
import ctypes.wintypes as wt
import os
import time

from PIL import Image, ImageDraw, ImageFont

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
shell32 = ctypes.windll.shell32
advapi32 = ctypes.windll.advapi32

class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

# 显式声明关键 API，避免 64 位指针截断
kernel32.GetModuleHandleW.restype = wt.HMODULE
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.LoadIconW.argtypes = [wt.HINSTANCE, wt.LPCWSTR]
user32.LoadIconW.restype = wt.HICON
user32.LoadCursorW.argtypes = [wt.HINSTANCE, wt.LPCWSTR]
user32.LoadCursorW.restype = wt.HICON
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.SetFocus.argtypes = [wt.HWND]
user32.SetFocus.restype = wt.HWND
user32.DestroyWindow.argtypes = [wt.HWND]
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]

# ---------- 高 DPI ----------
def enable_dpi_awareness():
    """窗口创建前调用，避免多显示器/缩放下坐标错位"""
    try:
        # -4 = DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return "PerMonitorV2"
    except Exception:
        pass
    try:
        user32.SetProcessDPIAware()
        return "SystemAware"
    except Exception:
        return "None"


# ---------- 开机自启 ----------
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "NikiDesktopPet"


def _exe_path():
    import sys
    if getattr(sys, "frozen", False):  # PyInstaller 打包后
        return sys.executable
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")


def set_autostart(enable):
    advapi32.RegOpenKeyExW.argtypes = [wt.HKEY, wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.POINTER(wt.HKEY)]
    advapi32.RegSetValueExW.argtypes = [wt.HKEY, wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD]
    advapi32.RegCloseKey.argtypes = [wt.HKEY]
    k = wt.HKEY()
    if enable:
        cmd = f'"{_exe_path()}"'
        raw = cmd.encode("utf-8")
        if advapi32.RegOpenKeyExW(0x80000001, RUN_KEY, 0, 0x0002, ctypes.byref(k)) == 0:
            advapi32.RegSetValueExW(k, APP_NAME, 0, 1, ctypes.c_char_p(raw), len(raw) + 1)
            advapi32.RegCloseKey(k)
    else:
        if advapi32.RegOpenKeyExW(0x80000001, RUN_KEY, 0, 0x0002, ctypes.byref(k)) == 0:
            advapi32.RegDeleteValueW.argtypes = [wt.HKEY, wt.LPCWSTR]
            advapi32.RegDeleteValueW(k, APP_NAME)
            advapi32.RegCloseKey(k)


def is_autostart():
    advapi32.RegOpenKeyExW.argtypes = [wt.HKEY, wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.POINTER(wt.HKEY)]
    advapi32.RegQueryValueExW.argtypes = [wt.HKEY, wt.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.POINTER(wt.DWORD)]
    advapi32.RegCloseKey.argtypes = [wt.HKEY]
    k = wt.HKEY()
    if advapi32.RegOpenKeyExW(0x80000001, RUN_KEY, 0, 0x0001, ctypes.byref(k)) == 0:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(2048)
        ret = advapi32.RegQueryValueExW(k, APP_NAME, None, None, ctypes.byref(buf), ctypes.byref(size))
        advapi32.RegCloseKey(k)
        return ret == 0
    return False


# ---------- 托盘图标 ----------
class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
                ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON),
                ("szTip", wt.WCHAR * 128), ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
                ("szInfo", wt.WCHAR * 256), ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64),
                ("dwInfoFlags", wt.DWORD), ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wt.HICON)]


TRAY_MSG = 0x0800 + 20   # WM_APP + 20
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_ICON, NIF_MESSAGE, NIF_TIP = 0x00000002, 0x00000001, 0x00000004


def make_ico(avatar_path, ico_path, size=32):
    """从透明底立绘生成托盘 .ico"""
    im = Image.open(avatar_path).convert("RGBA")
    im.thumbnail((size, size), Image.LANCZOS)
    cv = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cv.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    cv.save(ico_path, format="ICO", sizes=[(size, size)])
    return ico_path


def load_icon(ico_path):
    user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
    user32.LoadImageW.restype = wt.HICON
    return user32.LoadImageW(None, ico_path, 1, 0, 0, 0x00000010 | 0x00000080)  # IMAGE_ICON | LR_LOADFROMFILE


def tray_add(hwnd, icon_path, tip):
    shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = hwnd
    nid.uID = 1
    nid.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP
    nid.uCallbackMessage = TRAY_MSG
    nid.hIcon = load_icon(ico_path)
    nid.szTip = tip[:127]
    return shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))


def tray_update_tip(hwnd, tip):
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = hwnd
    nid.uID = 1
    nid.uFlags = NIF_TIP
    nid.szTip = tip[:127]
    shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))


def tray_remove(hwnd):
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = hwnd
    nid.uID = 1
    shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))


# ---------- 轻量模态对话框（嵌套消息循环，不冻结主窗口动画） ----------
def _dialog(kind, title, prompt="", default=""):
    """kind='input' 返回输入文本（取消为 None）；kind='info' 仅展示后返回 True。
    在调用线程跑嵌套消息循环，主窗口的 WM_TIMER 仍会被分发，动画不卡。
    """
    hinst = kernel32.GetModuleHandleW(None)
    W, H = (400, 190) if kind == "input" else (440, 320)
    state = {"done": False, "value": None, "edit": None}
    cls = "NikiPetDlg"

    def proc(hwnd, msg, wparam, lparam):
        if msg == 0x0111:  # WM_COMMAND
            cid = wparam & 0xFFFF
            if cid == 1:  # 确定
                if kind == "input" and state["edit"]:
                    buf = ctypes.create_unicode_buffer(512)
                    user32.GetWindowTextW(state["edit"], buf, 512)
                    state["value"] = buf.value
                else:
                    state["value"] = True
                state["done"] = True
                user32.DestroyWindow(hwnd)
                return 0
            elif cid == 2:  # 取消
                state["value"] = None
                state["done"] = True
                user32.DestroyWindow(hwnd)
                return 0
        elif msg == 0x0010:  # WM_CLOSE
            state["done"] = True
            user32.DestroyWindow(hwnd)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    wc = WNDCLASSW()
    wc.lpfnWndProc = ctypes.cast(WNDPROC(proc), ctypes.c_void_p)
    wc.hInstance = hinst
    wc.lpszClassName = cls
    wc.hCursor = user32.LoadCursorW(None, ctypes.c_wchar_p(32512))  # IDC_ARROW
    user32.RegisterClassW(ctypes.byref(wc))

    hwnd = user32.CreateWindowExW(0, cls, title, 0x00C00000 | 0x00080000 | 0x00040000,  # CAPTION|SYSMENU|POPUP
                                  200, 200, W, H, None, None, hinst, None)
    # 静态提示
    static = user32.CreateWindowExW(0, "Static", prompt, 0x50000000 | 0x00000004,  # CHILD|VISIBLE|SS_CENTER
                                    20, 20, W - 40, 60, hwnd, None, hinst, None)
    if kind == "input":
        state["edit"] = user32.CreateWindowExW(
            0x00000200, "Edit", default,  # WS_EX_CLIENTEDGE
            0x50000000 | 0x00000004 | 0x00000080,  # CHILD|VISIBLE|BORDER
            24, 82, W - 48, 34, hwnd, None, hinst, None)
        ok_y = 130
    else:
        ok_y = 240
    user32.CreateWindowExW(0, "Button", "确定", 0x50000000 | 0x00000004,
                           W // 2 - 108, ok_y, 96, 32, hwnd, wt.HMENU(1), hinst, None)
    if kind == "input":
        user32.CreateWindowExW(0, "Button", "取消", 0x50000000 | 0x00000004,
                               W // 2 + 12, ok_y, 96, 32, hwnd, wt.HMENU(2), hinst, None)
    user32.ShowWindow(hwnd, 5)
    if state["edit"]:
        user32.SetFocus(state["edit"])

    msg = wt.MSG()
    while not state["done"] and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    return state["value"]


def input_dialog(title, prompt="", default=""):
    return _dialog("input", title, prompt, default)


def info_dialog(title, text):
    return _dialog("info", title, text)


# ---------- 陪伴卡片出图 ----------
def font(px, bold=False):
    p = "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"
    return ImageFont.truetype(p, px) if os.path.exists(p) else ImageFont.load_default()


def make_company_card(manifest, mem, phrase, out_path):
    """生成可发小红书的陪伴卡片 PNG"""
    import brain
    from renderer import draw_pet_illustration, draw_pet

    W, H = 720, 900
    im = Image.new("RGB", (W, H), (255, 250, 244))
    d = ImageDraw.Draw(im)
    d.text((48, 44), "桌面陪伴日记", font=font(34, True), fill=(74, 59, 51))
    d.text((50, 96), time.strftime("%Y年%m月%d日", time.localtime()), font=font(17), fill=(160, 132, 116))
    d.line((48, 138, W - 48, 138), fill=(238, 224, 210), width=2)

    pet = draw_pet_illustration(manifest, mood="happy", frame=10, size=360)
    if pet is None:
        pet = draw_pet(manifest, mood="happy", frame=10, size=360)
    im.paste(pet, ((W - 360) // 2, 158), pet)

    d.rounded_rectangle((48, 536, W - 48, 636), radius=20, fill=(255, 255, 255),
                        outline=(240, 228, 216), width=2)
    lines, cur = [], ""
    for ch in phrase:
        if font(21).getlength(cur + ch) > W - 140 and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    for i, ln in enumerate(lines[:2]):
        d.text((74, 558 + i * 32), "「" + ln + "」" if i == 0 else ln, font=font(21), fill=(90, 72, 60))

    lv = mem.get("level", 1)
    d.rounded_rectangle((48, 668, W - 48, 830), radius=20, fill=(255, 241, 228))
    d.text((76, 690), f"{manifest.get('name','它')}  ·  Lv{lv} {brain.level_title(lv)}",
           font=font(24, True), fill=(210, 110, 45))
    d.text((76, 736), f"已陪你 {brain.company_days(mem)} 天  ·  累计 {brain.total_hours(mem)} 小时  ·  摸摸头 {mem.get('pat_count',0)} 次",
           font=font(17), fill=(120, 96, 80))
    d.text((76, 776), brain.level_perk(lv), font=font(16), fill=(150, 122, 104))
    d.text((48, 858), "— generated with 桌面陪伴 —", font=font(13), fill=(190, 165, 148))
    im.save(out_path)
    return out_path
