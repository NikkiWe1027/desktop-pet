"""人格大脑：记忆中枢 + 亲密度成长 + 场景/主动关心决策 + 可选 LLM。

设计原则：零配置、离线、免费也能完整体验；
只有用户填了 config.json 的 api_key 才走云端，保证开箱即用。
"""
import json
import os
import random
import sys
import time

BASE = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
MEMORY_FILE = os.path.join(DATA_DIR, "memory.json")
CONFIG_FILE = os.path.join(BASE, "config.json")

# 等级门槛与称号
LEVELS = [0, 60, 180, 400, 800]
LEVEL_TITLES = ["刚认识", "有点熟了", "贴心小伙伴", "最亲的人", "命中注定"]
LEVEL_PERKS = [
    "会打量你，偶尔碎碎念",
    "解锁撒娇动作与专属称呼",
    "记住你的作息，会主动关心",
    "解锁睡前悄悄话与更多贴贴",
    "解锁全部心意，永远陪着你",
]

DEFAULTS = {
    "first_seen": 0, "last_seen": None, "open_count": 0, "pat_count": 0,
    "total_seconds": 0, "name": "",
    "affinity": 0, "level": 1, "daily": {}, "recent_talk": [], "last_care": 0,
}


def _today():
    return time.strftime("%Y-%m-%d", time.localtime())


def load_memory():
    mem = dict(DEFAULTS)
    mem["first_seen"] = time.time()
    mem["daily"] = {}
    mem["recent_talk"] = []
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                mem.update(json.load(f))
        except Exception:
            pass
    # 兼容旧档：按积分反推等级
    mem["level"] = level_of(mem.get("affinity", 0))
    if not isinstance(mem.get("daily"), dict):
        mem["daily"] = {}
    if not isinstance(mem.get("recent_talk"), list):
        mem["recent_talk"] = []
    return mem


def save_memory(mem):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)


def load_config():
    cfg = {"api_key": "", "base_url": "https://api.openai.com/v1",
           "model": "gpt-4o-mini", "autostart": False, "size": "M", "pos": None}
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def level_of(affinity):
    lv = 1
    for i, th in enumerate(LEVELS):
        if affinity >= th:
            lv = i + 1
    return lv


def level_title(level):
    return LEVEL_TITLES[min(max(level, 1), len(LEVEL_TITLES)) - 1]


def level_perk(level):
    return LEVEL_PERKS[min(max(level, 1), len(LEVEL_PERKS)) - 1]


def add_affinity(mem, delta):
    """加分并返回是否升级（及新等级）"""
    old = mem["level"]
    mem["affinity"] = mem.get("affinity", 0) + delta
    mem["level"] = level_of(mem["affinity"])
    save_memory(mem)
    if mem["level"] > old:
        return True, mem["level"]
    return False, mem["level"]


def add_company_seconds(mem, seconds):
    """累计陪伴时长并记入当日日记，每 60 秒加 1 亲密度"""
    if seconds <= 0:
        return False, mem["level"]
    mem["total_seconds"] = mem.get("total_seconds", 0) + seconds
    d = mem.setdefault("daily", {})
    today = _today()
    d[today] = d.get(today, 0) + seconds
    # 每满 60 秒 +1 亲密度
    gained = seconds // 60
    up, lv = (add_affinity(mem, gained) if gained > 0 else (False, mem["level"]))
    save_memory(mem)
    return up, lv


def company_days(mem):
    return len(mem.get("daily", {}))


def total_hours(mem):
    return round(mem.get("total_seconds", 0) / 3600, 1)


def remember_talk(mem, user_text, reply):
    t = mem.setdefault("recent_talk", [])
    t.append({"t": int(time.time()), "u": user_text[:60], "a": reply[:80]})
    mem["recent_talk"] = t[-6:]
    save_memory(mem)


def on_open(mem):
    """返回 (记忆, 场景key, 小时数)"""
    now = time.time()
    hours = None
    if mem.get("last_seen"):
        hours = int((now - mem["last_seen"]) / 3600)
    mem["open_count"] = mem.get("open_count", 0) + 1
    mem["last_seen"] = now
    add_affinity(mem, 10)
    if hours is not None and hours >= 2:
        return mem, "after_long_absence", hours
    return mem, "greeting", hours


def on_close(mem, started_at):
    add_company_seconds(mem, int(time.time() - started_at))
    mem["last_seen"] = time.time()
    save_memory(mem)


def pick_phrase(manifest, scene, mem, hours=None):
    pool = manifest.get("phrases", {}).get(scene)
    if not pool:
        return "……"
    text = random.choice(pool)
    text = text.replace("{hours}", str(hours) if hours else "好几")
    if mem.get("name") and scene in ("greeting", "after_long_absence"):
        text = f"{mem['name']}，{text}"
    # 亲密度等级加成：Lv3+ 更黏人，Lv5 满级专属
    lv = mem.get("level", 1)
    if scene == "pat" and lv >= 4 and random.random() < 0.4:
        text = "最亲的人……" + text
    elif scene == "greeting" and lv >= 3 and random.random() < 0.35:
        text = "终于等到你啦，" + text
    return text


def care_event(mem, idle_ticks, frame):
    """主动关心事件：带冷却，避免刷屏。返回场景 key 或 None。"""
    now = time.time()
    if now - mem.get("last_care", 0) < 120:  # 2 分钟冷却
        return None
    hour = time.localtime().tm_hour
    if hour >= 23 or hour < 6:
        mem["last_care"] = now
        return "late_night"
    if idle_ticks > 0 and idle_ticks % 8 == 0:
        mem["last_care"] = now
        return "work"
    return None


def decide_scene(mem, idle_ticks):
    """按时间段与状态选一个日常场景（用于定时碎碎念 / 立刻说一句）"""
    hour = time.localtime().tm_hour
    if hour >= 23 or hour < 6:
        return "late_night"
    if idle_ticks >= 60:
        return "work"
    return "idle"


def level_up_phrase(level):
    """升级庆祝台词"""
    return [
        f"哇……我们好像更熟了！Lv{level} {level_title(level)}～",
        f"亲密度升到 Lv{level} 啦，{level_perk(level)}",
    ][level % 2]


def llm_reply(manifest, user_text, mem, cfg=None):
    """云端对话增强。未配置 api_key 返回 None，由本地规则兜底。
    注入性格、亲密度、陪伴天数、称呼与最近对话摘要，实现「它记得你」。
    """
    cfg = cfg or load_config()
    api_key = cfg.get("api_key", "")
    if not api_key:
        return None
    import urllib.request
    base_url = cfg.get("base_url") or "https://api.openai.com/v1"
    model = cfg.get("model") or "gpt-4o-mini"
    user_name = mem.get("name") or "你"
    lv = mem.get("level", 1)
    days = company_days(mem)
    hours = total_hours(mem)
    recent = mem.get("recent_talk", [])[-4:]
    history = "".join(f"用户说：{r['u']}；我回：{r['a']}\n" for r in recent)
    persona = (
        f"你是{manifest.get('name')}，{manifest.get('species')}，{manifest.get('personality')}。"
        f"用户叫{user_name}，你们认识{days}天、累计陪伴{hours}小时，当前亲密度等级Lv{lv}（{level_title(lv)}）。"
        f"最近对话：{history or '暂无'}"
        f"以第一人称、口语化、不超过35字、带点小性格地回应，适当体现记得对方与亲密度，不要啰嗦。"
    )
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": persona},
                     {"role": "user", "content": user_text}],
        "max_tokens": 100,
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=payload,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
