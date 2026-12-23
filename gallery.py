"""生成角色图鉴卡：可直接发小红书 / 作 GitHub 展示页封面。
用法：python gallery.py  ->  输出 gallery.png
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

from renderer import draw_pet, draw_pet_illustration

BASE = os.path.dirname(os.path.abspath(__file__))
SKINS_DIR = os.path.join(BASE, "skins")
OUT = os.path.join(BASE, "gallery.png")


def font(size, bold=False):
    p = "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"
    if os.path.exists(p):
        return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def load_skins():
    out = []
    for name in sorted(os.listdir(SKINS_DIR)):
        p = os.path.join(SKINS_DIR, name, "manifest.json")
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8") as f:
                m = json.load(f)
            m["_dir"] = os.path.dirname(p)
            out.append(m)
    return out


def main():
    skins = load_skins()
    W, H = 900, 240 + len(skins) * 270 + 90
    im = Image.new("RGB", (W, H), (255, 250, 244))
    d = ImageDraw.Draw(im)

    # 顶部标题
    d.text((60, 46), "桌面陪伴 · 角色图鉴", font=font(42, True), fill=(92, 70, 58))
    d.text((62, 108), "给电脑养一只会记得你的小家伙  |  免费核心 3 只", font=font(20), fill=(160, 132, 116))
    d.line((60, 158, W - 60, 158), fill=(235, 220, 208), width=2)

    for i, m in enumerate(skins):
        y = 190 + i * 270
        # 卡片
        d.rounded_rectangle((60, y, W - 60, y + 240), radius=24,
                            fill=(255, 255, 255), outline=(240, 228, 216), width=2)
        # 立绘（优先动漫 avatar.png，回退程序化绘制）
        pet = draw_pet_illustration(m, mood="happy", frame=10, size=210)
        if pet is None:
            pet = draw_pet(m, mood="happy", frame=10, size=210)
        im.paste(pet, (92, y + 18), pet)
        # 名字 + 物种
        x = 340
        d.text((x, y + 34), m["name"], font=font(34, True), fill=(92, 70, 58))
        tag = m["species"] + "  ·  " + m["tier"].upper()
        d.text((x + 110, y + 46), tag, font=font(17), fill=(190, 140, 100))
        d.text((x, y + 86), m["personality"], font=font(18), fill=(140, 116, 100))
        # 台词气泡
        phrase = m["phrases"]["greeting"][0]
        d.rounded_rectangle((x, y + 132, W - 100, y + 208), radius=16, fill=(255, 246, 238))
        d.text((x + 20, y + 152), "「" + phrase + "」", font=font(19), fill=(110, 84, 70))

    d.text((60, H - 56), "双击摸摸头 · 拖到任意位置 · 右键切换角色 · 离线也能陪你",
           font=font(18), fill=(170, 145, 130))
    im.save(OUT)
    print("saved:", OUT, im.size)


if __name__ == "__main__":
    main()
