"""立绘抠图：从边缘连通区域移除浅色背景，保留角色内部白色区域。
纯 Pillow 实现，无需 numpy / rembg。生成 <skin>/avatar.png 透明底立绘。
"""
import os
from collections import deque
from PIL import Image, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
SKINS = os.path.join(BASE, "skins")
RAW = {
    "mochi": "Japanese_anime_illustration_of_2026-12-23T08-16-17.png",
    "shiba": "Japanese_anime_illustration_of_2026-12-23T08-16-41.png",
    "bunny": "Japanese_anime_illustration_of_2026-12-23T08-17-03.png",
}


def is_bg_like(r, g, b, lo, sat):
    hi = max(r, g, b)
    return hi >= lo and (hi - min(r, g, b)) <= sat


def cutout(src, dst, lo=225, sat=28, corner_clear=None):
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    px = im.load()
    visited = bytearray(w * h)
    q = deque()

    def push(x, y):
        if 0 <= x < w and 0 <= y < h:
            idx = y * w + x
            if not visited[idx]:
                r, g, b, _ = px[x, y]
                if is_bg_like(r, g, b, lo, sat):
                    visited[idx] = 1
                    q.append((x, y))

    # 从四条边播种
    for x in range(w):
        push(x, 0)
        push(x, h - 1)
    for y in range(h):
        push(0, y)
        push(w - 1, y)

    while q:
        x, y = q.popleft()
        px[x, y] = (255, 255, 255, 0)
        push(x + 1, y)
        push(x - 1, y)
        push(x, y + 1)
        push(x, y - 1)

    # 清理角落水印残留（角色外的指定矩形直接透明）
    if corner_clear:
        x0, y0, x1, y1 = corner_clear
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, g, b, _ = px[x, y]
                if is_bg_like(r, g, b, 150, 60):
                    px[x, y] = (255, 255, 255, 0)

    # 收紧到角色包围盒 + 留白，再羽化半透明边缘
    bbox = im.getchannel("A").getbbox()
    if bbox:
        pad = 12
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(w, bbox[2] + pad)
        y1 = min(h, bbox[3] + pad)
        im = im.crop((x0, y0, x1, y1))
    im.save(dst)
    print("cutout:", os.path.basename(os.path.dirname(dst)), "->", im.size, "bbox", bbox)


def main():
    cutout(os.path.join(SKINS, "mochi", RAW["mochi"]),
           os.path.join(SKINS, "mochi", "avatar.png"),
           lo=200, sat=32, corner_clear=(860, 930, 1024, 1024))
    cutout(os.path.join(SKINS, "shiba", RAW["shiba"]),
           os.path.join(SKINS, "shiba", "avatar.png"),
           lo=232, sat=22)
    cutout(os.path.join(SKINS, "bunny", RAW["bunny"]),
           os.path.join(SKINS, "bunny", "avatar.png"),
           lo=232, sat=22)


if __name__ == "__main__":
    main()
