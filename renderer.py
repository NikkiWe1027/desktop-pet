"""参数化角色渲染引擎 —— 皮肤即数据，改皮肤不改代码。

用 Pillow 程序化绘制软萌桌面宠物，3x 超采样抗锯齿，零外部图片素材。
每个皮肤由 skins/<id>/manifest.json 定义配色、耳朵、花纹与性格台词。
"""
import math
import os
from PIL import Image, ImageDraw

SS = 3                 # 超采样倍数
SIZE = 180             # 逻辑画布边长
CANVAS = SIZE * SS

_AVATAR_CACHE = {}


def _load_avatar(manifest):
    """加载皮肤目录内的 avatar.png 立绘（透明底），带缓存。"""
    skin_dir = manifest.get("_dir")
    if not skin_dir:
        return None
    path = os.path.join(skin_dir, "avatar.png")
    if not os.path.exists(path):
        return None
    if path not in _AVATAR_CACHE:
        _AVATAR_CACHE[path] = Image.open(path).convert("RGBA")
    return _AVATAR_CACHE[path]


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _sc(v):
    return int(round(v * SS))


def _ellipse(d, box, fill, outline=None, width=1):
    d.ellipse([_sc(x) for x in box], fill=fill,
              outline=outline, width=max(1, _sc(width)) if outline else 0)


def _poly(d, pts, fill, outline=None, width=1):
    d.polygon([(_sc(x), _sc(y)) for x, y in pts], fill=fill)
    if outline:
        d.line([(_sc(x), _sc(y)) for x, y in pts] + [(_sc(pts[0][0]), _sc(pts[0][1]))],
               fill=outline, width=max(1, _sc(width)), joint="curve")


def _line(d, pts, fill, width=1, joint="curve"):
    d.line([(_sc(x), _sc(y)) for x, y in pts], fill=fill,
           width=max(1, _sc(width)), joint=joint)


def _arc(d, box, start, end, fill, width=1):
    d.arc([_sc(x) for x in box], start, end, fill=fill, width=max(1, _sc(width)))


def _round_rect(d, box, radius, fill, outline=None, width=1):
    d.rounded_rectangle([_sc(x) for x in box], radius=_sc(radius), fill=fill,
                        outline=outline, width=max(1, _sc(width)) if outline else 0)


def _shade(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def draw_pet(manifest, mood="idle", frame=0, size=SIZE):
    """返回 RGBA Image。mood: idle/happy/sleepy/blush/surprised/love/talk"""
    c = manifest["colors"]
    body = _hex(c["body"])
    belly = _hex(c.get("belly", "#FFFFFF"))
    cheek = _hex(c.get("cheek", "#FF9EB5"))
    outline = _hex(c.get("outline", "#5A4638"))
    accent = _hex(c.get("accent", "#E8853A"))
    ear_in = _hex(c.get("ear_inner", "#FFC9D6"))
    ear_type = manifest.get("ears", "cat")
    pattern = manifest.get("pattern", "none")
    accessory = manifest.get("accessory", "none")

    img = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 呼吸 / 眨眼带来的轻微形变
    bob = math.sin(frame * 0.18) * 1.8 if mood == "idle" else 0
    if mood == "happy":
        bob = -abs(math.sin(frame * 0.35)) * 3.5
    if mood == "sleepy":
        bob = 2.0

    cx, cy = 90, 100 + bob
    bw, bh = 52, 46  # 身体半宽/半高

    # 地面阴影
    _ellipse(d, (cx - 44, 158, cx + 44, 170), (0, 0, 0, 28))

    # 尾巴
    tail_wag = math.sin(frame * 0.25) * 8 if mood in ("idle", "happy") else 0
    if ear_type == "cat":
        _arc(d, (cx + 34, cy + 8, cx + 78, cy + 52), 250, 60, body, 11)
        _arc(d, (cx + 34 + tail_wag * .3, cy + 8, cx + 78 + tail_wag * .3, cy + 52), 250, 60, outline, 0.6)
    elif ear_type == "dog":
        _ellipse(d, (cx + 36 + tail_wag * .4, cy - 14, cx + 62 + tail_wag * .4, cy + 12), body, outline, 1.2)
    else:
        _ellipse(d, (cx + 40, cy + 14, cx + 66, cy + 36), body, outline, 1.2)

    # 耳朵
    if ear_type == "cat":
        for s in (-1, 1):
            ex = cx + s * 30
            _poly(d, [(ex - 15, cy - 34), (ex + s * 6, cy - 66), (ex + 15, cy - 30)], body, outline, 1.3)
            _poly(d, [(ex - 7, cy - 36), (ex + s * 4, cy - 56), (ex + 8, cy - 33)], ear_in)
    elif ear_type == "shiba":
        for s in (-1, 1):
            ex = cx + s * 32
            _poly(d, [(ex - 12, cy - 40), (ex + s * 8, cy - 62), (ex + 13, cy - 28)], body, outline, 1.3)
            _poly(d, [(ex - 5, cy - 38), (ex + s * 5, cy - 53), (ex + 7, cy - 31)], ear_in)
    elif ear_type == "bunny":
        for s in (-1, 1):
            ex = cx + s * 22
            _ellipse(d, (ex - 11, cy - 92, ex + 11, cy - 34), body, outline, 1.3)
            _ellipse(d, (ex - 5, cy - 84, ex + 5, cy - 42), ear_in)
    else:  # bear / round
        for s in (-1, 1):
            ex = cx + s * 34
            _ellipse(d, (ex - 14, cy - 58, ex + 14, cy - 26), body, outline, 1.3)
            _ellipse(d, (ex - 7, cy - 51, ex + 7, cy - 31), ear_in)

    # 身体
    _ellipse(d, (cx - bw, cy - bh + 4, cx + bw, cy + bh + 12), body, outline, 1.5)
    # 肚皮
    _ellipse(d, (cx - 30, cy - 6, cx + 30, cy + 50), belly)

    # 花纹
    if pattern == "tabby":
        for i, ox in enumerate((-18, 0, 18)):
            _arc(d, (cx + ox - 9, cy - 40 + abs(ox) * .3, cx + ox + 9, cy - 24 + abs(ox) * .3),
                 200, 340, accent, 3)
    elif pattern == "spotted":
        for ox, oy, r in ((-22, -30, 5), (-6, -38, 4), (16, -32, 5), (28, -14, 4)):
            _ellipse(d, (cx + ox - r, cy + oy - r, cx + ox + r, cy + oy + r), accent)
    elif pattern == "patch":
        _ellipse(d, (cx - 42, cy - 34, cx - 10, cy - 2), _shade(body, 0.88))

    # 腮红
    blush_on = mood in ("blush", "love", "happy")
    if blush_on:
        _ellipse(d, (cx - 40, cy - 4, cx - 22, cy + 7), cheek)
        _ellipse(d, (cx + 22, cy - 4, cx + 40, cy + 7), cheek)

    # 眼睛
    ey = cy - 12
    blink = (frame % 48) in (0, 1) and mood == "idle"
    if mood == "sleepy" or blink:
        for s in (-1, 1):
            _arc(d, (cx + s * 20 - 9, ey - 5, cx + s * 20 + 9, ey + 7), 15, 165, outline, 2.2)
    elif mood == "happy" or mood == "love":
        for s in (-1, 1):
            _arc(d, (cx + s * 20 - 9, ey - 3, cx + s * 20 + 9, ey + 9), 195, 345, outline, 2.4)
    elif mood == "surprised":
        for s in (-1, 1):
            _ellipse(d, (cx + s * 20 - 7, ey - 8, cx + s * 20 + 7, ey + 8), outline)
            _ellipse(d, (cx + s * 20 - 3, ey - 5, cx + s * 20 + 1, ey - 1), (255, 255, 255, 255))
    else:
        for s in (-1, 1):
            _ellipse(d, (cx + s * 20 - 7, ey - 8, cx + s * 20 + 7, ey + 8), outline)
            _ellipse(d, (cx + s * 20 - 3, ey - 5, cx + s * 20 + 1, ey - 1), (255, 255, 255, 255))
        # 高光
        _ellipse(d, (cx + 20 - 5, ey - 6, cx + 20 - 1, ey - 2), (255, 255, 255, 255))

    # 鼻子 + 嘴
    ny = ey + 13
    _poly(d, [(cx - 4, ny), (cx + 4, ny), (cx, ny + 4)], cheek)
    if mood == "surprised":
        _ellipse(d, (cx - 4, ny + 6, cx + 4, ny + 15), outline)
    elif mood == "sleepy":
        _arc(d, (cx - 6, ny + 4, cx + 6, ny + 10), 15, 165, outline, 1.6)
    elif mood == "talk":
        _ellipse(d, (cx - 6, ny + 5, cx + 6, ny + 15), outline)
        _ellipse(d, (cx - 3, ny + 10, cx + 3, ny + 14), cheek)
    else:
        _arc(d, (cx - 10, ny + 3, cx, ny + 12), 10, 170, outline, 1.8)
        _arc(d, (cx, ny + 3, cx + 10, ny + 12), 10, 170, outline, 1.8)

    # 小爪子
    for s in (-1, 1):
        _ellipse(d, (cx + s * 26 - 10, cy + 32, cx + s * 26 + 10, cy + 50), body, outline, 1.2)

    # 配饰
    if accessory == "scarf":
        _round_rect(d, (cx - 34, cy + 26, cx + 34, cy + 38), 6, accent, outline, 1)
        _poly(d, [(cx + 18, cy + 34), (cx + 30, cy + 34), (cx + 26, cy + 58), (cx + 14, cy + 54)], accent, outline, 1)
    elif accessory == "bow":
        _poly(d, [(cx - 2, cy - 48), (cx - 18, cy - 58), (cx - 18, cy - 38)], accent, outline, 1)
        _poly(d, [(cx + 2, cy - 48), (cx + 18, cy - 58), (cx + 18, cy - 38)], accent, outline, 1)
        _ellipse(d, (cx - 5, cy - 52, cx + 5, cy - 44), _shade(accent, 0.85), outline, 1)
    elif accessory == "crown":
        _poly(d, [(cx - 20, cy - 56), (cx - 20, cy - 70), (cx - 10, cy - 62),
                  (cx, cy - 74), (cx + 10, cy - 62), (cx + 20, cy - 70), (cx + 20, cy - 56)],
              (255, 210, 80), outline, 1.2)

    # 爱心情境
    if mood == "love":
        for i, (hx, hy) in enumerate(((cx + 48, cy - 40 - (frame % 20) * .6), (cx - 50, cy - 30 - (frame % 24) * .5))):
            _heart(d, hx, hy, 7)

    return img.resize((size, size), Image.LANCZOS)


def _heart(d, x, y, r):
    col = (255, 110, 145, 255)
    _ellipse(d, (x - r, y - r * .4, x, y + r * .6), col)
    _ellipse(d, (x, y - r * .4, x + r, y + r * .6), col)
    _poly(d, [(x - r, y + r * .1), (x + r, y + r * .1), (x, y + r * 1.3)], col)


def draw_pet_illustration(manifest, mood="idle", frame=0, size=SIZE):
    """基于 avatar.png 动漫立绘的情绪渲染：呼吸/弹跳/歪头/爱心/腮红/困倦。

    立绘负责「动漫感」，代码负责「活起来」，两者分工。
    没有 avatar.png 时返回 None，由调用方回退到程序化绘制。
    """
    av = _load_avatar(manifest)
    if av is None:
        return None

    # 等比缩放，留出特效空间
    box = int(size * 0.96)
    base = av.copy()
    base.thumbnail((box, box), Image.LANCZOS)
    w, h = base.size

    # 情绪位移与形变
    bob, tilt, scale = 0.0, 0.0, 1.0
    if mood == "idle":
        bob = math.sin(frame * 0.14) * 2.2
        tilt = math.sin(frame * 0.07) * 1.2
        scale = 1.0 + math.sin(frame * 0.14) * 0.012
    elif mood == "happy":
        bob = -abs(math.sin(frame * 0.35)) * 7.0
        tilt = math.sin(frame * 0.35) * 3.0
        scale = 1.03 + math.sin(frame * 0.35) * 0.02
    elif mood == "sleepy":
        bob = 2.0
        scale = 0.98
    elif mood == "love":
        bob = -abs(math.sin(frame * 0.28)) * 4.0
        tilt = math.sin(frame * 0.2) * 2.5
    elif mood == "surprised":
        scale = 1.06
    elif mood == "talk":
        bob = -abs(math.sin(frame * 0.45)) * 3.0

    nw, nh = int(w * scale), int(h * scale)
    if (nw, nh) != (w, h):
        base = base.resize((nw, nh), Image.LANCZOS)
        w, h = nw, nh
    if tilt:
        base = base.rotate(tilt, Image.BICUBIC, expand=True)
        w, h = base.size

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    x = (size - w) // 2
    y = int((size - h) / 2 + 4 + bob)
    canvas.alpha_composite(base, (x, y))

    d = ImageDraw.Draw(canvas, "RGBA")
    # 情绪特效
    if mood == "love":
        for i, (hx, hy) in enumerate(((size * 0.82, size * 0.22 - (frame % 24) * .7),
                                      (size * 0.16, size * 0.30 - (frame % 30) * .5))):
            _heart(d, hx, hy, 8)
    elif mood == "sleepy":
        d.text((size * 0.76, size * 0.18), "z", font=_font(18), fill=(120, 130, 170, 220))
        d.text((size * 0.84, size * 0.10), "z", font=_font(14), fill=(120, 130, 170, 180))
    elif mood == "happy":
        for i in range(3):
            a = frame * 0.25 + i * 2.09
            sx = size / 2 + math.cos(a) * size * 0.42
            sy = size * 0.22 + math.sin(a) * 10
            _sparkle(d, sx, sy, 5)
    elif mood == "surprised":
        _sparkle(d, size * 0.82, size * 0.2, 9)
    return canvas


def _font(px):
    for p in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc"):
        if os.path.exists(p):
            from PIL import ImageFont
            return ImageFont.truetype(p, px)
    from PIL import ImageFont
    return ImageFont.load_default()


def _sparkle(d, x, y, r):
    col = (255, 210, 110, 235)
    d.polygon([(x, y - r), (x + r * .3, y - r * .3), (x + r, y),
               (x + r * .3, y + r * .3), (x, y + r), (x - r * .3, y + r * .3),
               (x - r, y), (x - r * .3, y - r * .3)], fill=col)
