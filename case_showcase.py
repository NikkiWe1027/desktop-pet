"""生成定制案例对比图：上传照片 → 专属动漫宠物，可直接作接单宣传素材。
用法：python case_showcase.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "custom_case.png")


def font(px, bold=False):
    p = "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"
    return ImageFont.truetype(p, px) if os.path.exists(p) else ImageFont.load_default()


def fit(im, box):
    im = im.copy()
    im.thumbnail(box, Image.LANCZOS)
    return im


def main():
    W, H = 980, 560
    im = Image.new("RGB", (W, H), (255, 250, 244))
    d = ImageDraw.Draw(im)
    d.text((52, 38), "把自家主子，养成桌面陪伴", font=font(36, True), fill=(74, 59, 51))
    d.text((54, 90), "上传一张照片  →  生成专属动漫立绘  →  装进桌面宠物", font=font(17), fill=(150, 126, 110))
    d.line((52, 132, W - 52, 132), fill=(238, 224, 210), width=2)

    custom = os.path.join(BASE, "skins", "custom_团子")
    # 左：原照片
    photo = fit(Image.open(os.path.join(custom, "source_photo.jpg")).convert("RGB"), (340, 340))
    d.rounded_rectangle((52, 162, 432, 522), radius=20, fill=(255, 255, 255), outline=(240, 228, 216), width=2)
    im.paste(photo, (52 + (380 - photo.width) // 2, 172 + (340 - photo.height) // 2))

    # 箭头
    d.text((452, 320), "→", font=font(48, True), fill=(232, 133, 58))

    # 右：专属宠物立绘
    av = fit(Image.open(os.path.join(custom, "avatar.png")).convert("RGBA"), (340, 340))
    d.rounded_rectangle((548, 162, 928, 522), radius=20, fill=(255, 255, 255), outline=(240, 228, 216), width=2)
    im.paste(av, (548 + (380 - av.width) // 2, 172 + (340 - av.height) // 2), av)

    # 标签
    d.rounded_rectangle((72, 182, 172, 216), radius=12, fill=(74, 59, 51))
    d.text((92, 189), "上传照片", font=font(16, True), fill=(255, 255, 255))
    d.rounded_rectangle((568, 182, 700, 216), radius=12, fill=(232, 133, 58))
    d.text((586, 189), "专属宠物「团子」", font=font(16, True), fill=(255, 255, 255))

    d.text((52, 532), "保留原猫毛色 / 花纹 / 配饰 · 专属性格与台词 · 可拖拽、摸摸头、定时碎碎念",
           font=font(14), fill=(170, 145, 130))
    im.save(OUT)
    print("saved:", OUT, im.size)


if __name__ == "__main__":
    main()
