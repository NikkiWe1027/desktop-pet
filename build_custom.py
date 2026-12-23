"""定制交付流水线：把「定制订单 + 生成的立绘」装配成可安装的专属皮肤包。

用法：
  python build_custom.py 定制单_团子.json 立绘.png
  可选 --open  装配后直接启动桌面宠物验证

流程：
  1. 读订单 JSON（名字/性格/特征/配饰/照片）
  2. 按性格套用台词库，生成专属 manifest.json（台词嵌入宠物名字）
  3. 若传入的立绘是白底/带水印，自动抠图成 avatar.png
  4. 组装到 skins/<id>/，重启桌面宠物即出现专属角色
"""
import json
import os
import sys
import shutil

from cutout import cutout

BASE = os.path.dirname(os.path.abspath(__file__))
SKINS = os.path.join(BASE, "skins")
PERSONA_SRC = {"tsundere": "mochi", "energetic": "shiba",
               "gentle": "bunny", "noble": "mochi"}


def safe_id(name):
    s = "".join(ch for ch in name if ch.isalnum() or ch in "_-")
    return ("custom_" + s) if s else "custom_pet"


def build(order_path, avatar_path=None):
    with open(order_path, "r", encoding="utf-8") as f:
        order = json.load(f)
    if order.get("type") != "desktop-pet-custom-order":
        raise ValueError("不是有效的定制订单文件")

    name = order["name"]
    sid = safe_id(name)
    src = PERSONA_SRC.get(order.get("persona", "tsundere"), "mochi")
    with open(os.path.join(SKINS, src, "manifest.json"), "r", encoding="utf-8") as f:
        base = json.load(f)

    # 专属化：名字、性格、特征、配饰、台词
    manifest = {
        "id": sid,
        "name": name,
        "species": order.get("feature") or base["species"],
        "tagline": f"{name}的专属桌面分身",
        "personality": f"{order.get('persona_label', base['personality'])} · 定制",
        "tier": "custom",
        "colors": base["colors"],
        "ears": base["ears"],
        "pattern": base["pattern"],
        "accessory": order.get("accessory", "none"),
        "phrases": base["phrases"],
    }
    # 让它在问候和久别重逢时喊出名字，更「像它」（各注入一句，不重复）
    if manifest["phrases"].get("greeting"):
        manifest["phrases"]["greeting"] = [f"{name}回来啦～ 今天也想被摸摸"] + manifest["phrases"]["greeting"]
    if manifest["phrases"].get("after_long_absence"):
        manifest["phrases"]["after_long_absence"] = [f"{name}走了好久……我才没有一直盯着门口"] + manifest["phrases"]["after_long_absence"]

    dest = os.path.join(SKINS, sid)
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # 保存客户原图备查
    if order.get("photo"):
        import base64
        raw = order["photo"].split(",", 1)[-1]
        with open(os.path.join(dest, "source_photo.jpg"), "wb") as f:
            f.write(base64.b64decode(raw))

    # 立绘：优先用传入图抠图；否则若有 source_photo 提示需生成
    avatar_out = os.path.join(dest, "avatar.png")
    if avatar_path and os.path.exists(avatar_path):
        im = ImageOpen(avatar_path)
        if im.mode == "RGBA" and im.getchannel("A").getextrema()[0] < 250:
            shutil.copyfile(avatar_path, avatar_out)
            print("立绘已是透明底，直接采用")
        else:
            cutout(avatar_path, avatar_out, lo=225, sat=26)
        print("专属宠物已装配：", dest)
    else:
        print("manifest 已生成，但缺少 avatar.png —— 需先用图生图根据 source_photo.jpg 生成立绘再执行抠图")
    return dest


def ImageOpen(p):
    from PIL import Image
    return Image.open(p)


def pack_skin_zip(skin_dir, out_dir=None):
    """把单个定制皮肤包打成可直接发给客户的 zip"""
    import zipfile
    sid = os.path.basename(skin_dir)
    out_dir = out_dir or os.path.join(BASE, "deliverables")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{sid}_皮肤包.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for fn in ("avatar.png", "manifest.json", "source_photo.jpg"):
            p = os.path.join(skin_dir, fn)
            if os.path.isfile(p):
                z.write(p, os.path.join("skins", sid, fn))
        z.writestr("安装说明.txt",
                   f"把 skins/{sid} 整个文件夹放进桌面宠物程序的 skins/ 目录，\n"
                   "重启程序，右键菜单「切换」即可看到你的专属宠物。\n")
    print("客户交付包：", out)
    return out


def batch(orders_dir="orders", avatars_dir=None):
    """批量交付：orders/ 下放 定制单_*.json 与同名 <订单名>.png 立绘，一键产出多个皮肤包 + 客户 zip"""
    orders_dir = os.path.join(BASE, orders_dir) if not os.path.isabs(orders_dir) else orders_dir
    avatars_dir = avatars_dir or orders_dir
    if not os.path.isdir(orders_dir):
        print("找不到订单目录：", orders_dir)
        return []
    results = []
    for fn in sorted(os.listdir(orders_dir)):
        if not fn.endswith(".json"):
            continue
        order_path = os.path.join(orders_dir, fn)
        stem = os.path.splitext(fn)[0]
        # 匹配同名立绘：<stem>.png 或订单里的 name.png
        avatar = None
        for cand in (os.path.join(avatars_dir, stem + ".png"),):
            if os.path.isfile(cand):
                avatar = cand
                break
        if not avatar:
            try:
                with open(order_path, "r", encoding="utf-8") as f:
                    o = json.load(f)
                cand = os.path.join(avatars_dir, o.get("name", "") + ".png")
                if os.path.isfile(cand):
                    avatar = cand
            except Exception:
                pass
        print(f"--- 处理 {fn} (立绘: {os.path.basename(avatar) if avatar else '缺失'}) ---")
        dest = build(order_path, avatar)
        if avatar:
            results.append(pack_skin_zip(dest))
    print(f"批量完成：{len(results)} 个客户交付包")
    return results


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--batch":
        batch(sys.argv[2] if len(sys.argv) > 2 else "orders")
    elif len(sys.argv) >= 2:
        dest = build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
        if len(sys.argv) > 2:
            pack_skin_zip(dest)
    else:
        print("用法: python build_custom.py 定制单.json [立绘.png]")
        print("  或: python build_custom.py --batch [orders目录]")
        sys.exit(1)
