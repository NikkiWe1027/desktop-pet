"""打包交付：PyInstaller 打单文件 exe + 外部 skins/ + 说明，产出解压双击即玩的 zip。

用法：python pack_release.py
产物：release/桌面陪伴_v1.zip（内含 exe + skins/ + config.json + 使用说明.txt）

设计：skins/ 不封进 exe，留在同级外部目录 —— 换皮肤 / 装定制包不用重新打包。
"""
import os
import shutil
import subprocess
import sys
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
RELEASE = os.path.join(BASE, "release")
BUILD = os.path.join(RELEASE, "_build")
DIST = os.path.join(RELEASE, "_dist")
APP_NAME = "桌面陪伴"

README_TXT = """桌面陪伴 · 使用说明
========================================

【启动】双击「桌面陪伴.exe」即可，无需安装 Python 或任何环境。

【怎么玩】
  左键拖动   = 挪位置
  双击       = 摸摸头（涨亲密度，可能升级解锁新台词）
  右键       = 菜单（摸摸 / 切角色 / 聊两句 / 陪伴卡片 / 陪伴日记 / 开机自启 / 退出）
  托盘右键   = 同一个菜单

【换皮肤 / 装定制宠物】
  把皮肤文件夹（含 avatar.png + manifest.json）放进 skins/ 目录，
  重启程序，右键「切换」即可看到。定制皮肤包同理，丢进去就行。

【解锁 AI 真聊天（可选）】
  用记事本打开 config.json，填入 api_key（兼容 OpenAI 格式，可填 DeepSeek / 通义 / 智谱等）：
    "api_key": "你的密钥",
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-chat"
  不填也能完整体验：本地记忆、亲密度、主动关心、陪伴卡片全部离线可用。

【数据】记忆存在 data/memory.json，可备份；「重置记忆」会清空它。

【开机自启】右键菜单「开机自启」一键开关。
"""


def main():
    try:
        import PyInstaller  # noqa
    except ImportError:
        print("请先安装：pip install pyinstaller")
        sys.exit(1)

    os.makedirs(RELEASE, exist_ok=True)
    for d in (BUILD, DIST):
        if os.path.isdir(d):
            shutil.rmtree(d)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile", "--noconsole", "--clean",
        "--name", APP_NAME,
        "--distpath", DIST, "--workpath", BUILD,
        "--specpath", BUILD,
        "--paths", BASE,
        os.path.join(BASE, "main.py"),
    ]
    print("执行打包：", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=BASE)

    exe_src = os.path.join(DIST, APP_NAME + ".exe")
    if not os.path.isfile(exe_src):
        raise RuntimeError("打包未生成 exe")

    # 组装交付目录
    stage = os.path.join(RELEASE, APP_NAME)
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    shutil.copy2(exe_src, os.path.join(stage, APP_NAME + ".exe"))
    # 只拷贝交付必需文件，忽略抠图前的原始白底大图与临时 data
    keep = {"avatar.png", "manifest.json", "source_photo.jpg"}
    shutil.copytree(os.path.join(BASE, "skins"), os.path.join(stage, "skins"),
                    ignore=lambda d, names: [n for n in names
                                             if os.path.isfile(os.path.join(d, n)) and n not in keep])
    shutil.copy2(os.path.join(BASE, "config.json"), os.path.join(stage, "config.json"))
    with open(os.path.join(stage, "使用说明.txt"), "w", encoding="utf-8") as f:
        f.write(README_TXT)

    # 打 zip
    zip_path = os.path.join(RELEASE, f"{APP_NAME}_v1.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(stage):
            for fn in files:
                full = os.path.join(root, fn)
                z.write(full, os.path.relpath(full, RELEASE))
    print("交付 zip：", zip_path, f"({os.path.getsize(zip_path)/1024/1024:.1f} MB)")
    print("解压目录：", stage)


if __name__ == "__main__":
    main()
