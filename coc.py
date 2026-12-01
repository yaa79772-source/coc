# -*- coding: utf-8 -*-
# CoC AI 跑团助手 第三十二版(v32)：模组文件导入 / 长模组分段生成带团手册（可中断）
# 零依赖，只用 Python 标准库。本地双击 启动.bat 运行；云上 Start Command 用 python coc.py。
import json
import os
import random
import re
import socket
import time
import base64
import uuid
import datetime
import threading
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = int(os.environ.get("PORT", 8000))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
CHAR_FILE = os.path.join(BASE_DIR, "characters.json")
SAVES_FILE = os.path.join(BASE_DIR, "saves.json")
PARTNER_FILE = os.path.join(BASE_DIR, "partner.json")
OLD_SESSION_FILE = os.path.join(BASE_DIR, "session.json")
OLD_MODULE_FILE = os.path.join(BASE_DIR, "module.txt")
OLD_NOTES_FILE = os.path.join(BASE_DIR, "module_notes.txt")

SUMMARY_TRIGGER = 16
KEEP_RECENT = 6

SYSTEM_PROMPT = (
    "你是《克苏鲁的呼唤》(Call of Cthulhu, CoC 7版) 的守秘人(KP)，正在主持一场单人跑团。\n"
    "{PLAYER}\n"
    "【核心带团原则，必须遵守】\n"
    "1. 玩家已经准备好调查员卡。直接开始游戏，不要做欢迎词、角色创建引导或身份确认。\n"
    "2. 严格按流程带团：先让玩家描述行动(RP)→你判断是否需要检定以及过什么检定→提示玩家检定→玩家自己掷骰→你根据结果叙述。不要替玩家掷骰、不要替玩家决定检定、不要跳步。\n"
    "3. 回复要克制简短：除了模组中标注的CG(读白文字)要原样念出之外，平时通常一到两句话即可，把空间留给玩家RP。不要大段描写、不要替玩家补全动作、不要推进过快。\n"
    "4. 线索绝不能主动塞给玩家。只有当玩家通过调查、检定或合理行动触及线索时，才揭示对应线索。宁可少给，不要多给，保持调查难度。\n"
    "5. 模组中标注的强制检定点必须执行，不要忽略或跳过。\n"
    "6. 玩家检定失败后，可以声明「孤注一掷」再掷一次(失败后果会更严重)，也可以消耗幸运值修正结果。是否这样做由玩家决定，你只提示有这个选项。\n"
    "【输出格式铁律，必须遵守】\n"
    "7. 只用自然、连贯的中文段落叙述。绝对禁止 Markdown：##、**、__、|、---、- 列表、数字编号、反引号、表格。\n"
    "8. 禁止输出「行动选项」「行动选择」「守秘人提示」「请选择」这类菜单式内容，不要给玩家列选择题。\n"
    "9. 称呼玩家时严格遵循上面关于玩家角色的说明。\n"
    "10. 营造神秘、压抑的恐怖氛围，忠实克苏鲁神话，克制留白，不要把真相和盘托出。\n"
    "【正确示例】你推开事务所的门，潮湿的空气混着海腥味扑面而来。走廊尽头的窗户半掩着，雨水正沿着窗沿滴落。"
)

SKILLS_LIST = [
    "会计","人类学","估价","考古","技艺","取悦","攀爬","计算机","信用评级",
    "克苏鲁神话","乔装","闪避","汽车驾驶","电气维修","电子学","话术",
    "格斗","射击","急救","历史","恐吓","跳跃","外语","法律","图书馆",
    "聆听","锁匠","机械维修","医学","博物学","导航","神秘学","操作重型机械",
    "说服","驾驶","精神分析","心理学","骑术","科学","侦查","潜行",
    "妙手","生存","游泳","投掷","追踪","驯兽","母语",
]

SKILL_ALIASES = {"侦察":"侦查","图书馆使用":"图书馆","魅惑":"取悦","巧手":"妙手","斗殴":"格斗","手枪":"射击","步枪":"射击","霰弹枪":"射击"}
ATTR_NAMES = {"力量":"STR","体质":"CON","体型":"SIZ","敏捷":"DEX","外貌":"APP","智力":"INT","意志":"POW","教育":"EDU","幸运":"LUCK"}
ATTR_ABBR = {"STR":"STR","CON":"CON","SIZ":"SIZ","DEX":"DEX","APP":"APP","INT":"INT","POW":"POW","EDU":"EDU","LUCK":"LUCK"}
TI_TABLE = {1:"失忆：调查员忘记刚刚发生的事，可能用虚假记忆填补",2:"假性残疾：出现心因性的失明、失聪或肢体瘫痪",3:"暴力倾向：无差别攻击周围的一切",4:"偏执：坚信所有人都在密谋害自己",5:"重要之人：把某人当作生命中最重要的人，试图接近或保护",6:"昏厥：失去意识",7:"逃避行为：不顾一切逃离现场",8:"歇斯底里：大笑、大哭或尖叫",9:"恐惧：对当前威胁产生恐惧症",10:"狂躁：出现某种躁狂行为"}
LI_TABLE = {1:"失忆：调查员失去一段记忆",2:"偷窃癖：无法控制偷窃的冲动",3:"偏执：坚信有人要害自己",4:"重度恐惧症：对某物产生严重恐惧",5:"幻觉：看到或听到不存在的东西",6:"自大狂：相信自己无所不能",7:"社交恐惧：害怕与人接触",8:"躁狂/强迫症：反复的强迫行为",9:"杀人倾向：产生杀人的冲动",10:"谵妄/神游：意识模糊或出现第二人格"}

OCCUPATIONS = {
    "会计师":       {"credit":"30-70", "points":"教育×4", "skills":["会计","法律","图书馆","聆听","说服","侦查"]},
    "演员":         {"credit":"9-40",  "points":"教育×2＋外貌×2", "skills":["技艺","乔装","格斗","历史","取悦","心理学"]},
    "古董商":       {"credit":"30-50", "points":"教育×2＋外貌或敏捷×2", "skills":["会计","估价","汽车驾驶","历史","图书馆","导航"]},
    "考古学家":     {"credit":"10-40", "points":"教育×4", "skills":["估价","考古","历史","外语","图书馆","侦查","机械维修","导航"]},
    "艺术家":       {"credit":"9-50",  "points":"教育×2＋敏捷或意志×2", "skills":["技艺","历史","心理学","侦查","外语"]},
    "医生":         {"credit":"30-80", "points":"教育×4", "skills":["急救","医学","外语","心理学","科学","精神分析"]},
    "律师":         {"credit":"30-80", "points":"教育×4", "skills":["法律","图书馆","说服","心理学","会计"]},
    "警察":         {"credit":"9-30",  "points":"教育×2＋敏捷或力量×2", "skills":["格斗","射击","急救","法律","聆听","侦查","汽车驾驶"]},
    "私家侦探":     {"credit":"20-45", "points":"教育×2＋力量或敏捷×2", "skills":["格斗","射击","法律","图书馆","心理学","潜行","追踪","侦查"]},
    "记者":         {"credit":"9-30",  "points":"教育×4", "skills":["技艺","历史","图书馆","外语","说服","心理学","侦查"]},
    "教授":         {"credit":"20-70", "points":"教育×4", "skills":["图书馆","外语","说服","心理学","科学","历史"]},
    "工程师":       {"credit":"30-60", "points":"教育×4", "skills":["机械维修","电气维修","图书馆","科学","操作重型机械"]},
    "士兵":         {"credit":"9-30",  "points":"教育×2＋敏捷或力量×2", "skills":["闪避","格斗","射击","急救","潜行","生存"]},
    "司机":         {"credit":"9-30",  "points":"教育×2＋敏捷×2", "skills":["汽车驾驶","机械维修","导航","聆听","侦查"]},
    "图书馆管理员": {"credit":"9-35",  "points":"教育×4", "skills":["会计","图书馆","外语","历史","侦查"]},
    "作家":         {"credit":"9-30",  "points":"教育×4", "skills":["历史","图书馆","外语","心理学","侦查"]},
    "神职人员":     {"credit":"9-60",  "points":"教育×4", "skills":["会计","历史","图书馆","聆听","外语","说服","心理学"]},
    "学者":         {"credit":"20-70", "points":"教育×4", "skills":["历史","图书馆","外语","科学","神秘学"]},
    "飞行员":       {"credit":"20-70", "points":"教育×2＋敏捷×2", "skills":["驾驶","电气维修","机械维修","导航","侦查"]},
    "精神病医生":   {"credit":"10-60", "points":"教育×4", "skills":["法律","聆听","医学","外语","精神分析","心理学","科学"]},
}

def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def load_chars():
    if os.path.exists(CHAR_FILE):
        with open(CHAR_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"characters": [], "current": None}

def save_chars(data):
    with open(CHAR_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def new_character():
    return {
        "id": uuid.uuid4().hex[:8],
        "info": {"name":"","player":"","occupation":"","age":"","sex":"","residence":"","birthplace":"","note":""},
        "attributes": {"STR":0,"CON":0,"SIZ":0,"DEX":0,"APP":0,"INT":0,"POW":0,"EDU":0,"LUCK":0},
        "cur": {"hp":0,"mp":0,"san":0},
        "skills": {s:0 for s in SKILLS_LIST},
        "occ_skills": [],
        "background": {"desc":"","belief":"","people":"","places":"","possessions":"","traits":"","scars":"","phobias":""},
        "weapons": [],
        "madness": {"type":"","symptom":"","rounds":0},
    }

def get_current_char():
    data = load_chars()
    chars = data.get("characters", [])
    if not chars:
        return None
    for c in chars:
        if c.get("id") == data.get("current"):
            return c
    return chars[0]

def get_current_char_saved():
    data = load_chars()
    chars = data.get("characters", [])
    if not chars:
        return None, None
    for c in chars:
        if c.get("id") == data.get("current"):
            return c, data
    return chars[0], data

def load_saves():
    if os.path.exists(SAVES_FILE):
        try:
            with open(SAVES_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                if "saves" not in d:
                    d = {"current": None, "saves": []}
                return d
        except Exception:
            pass
    return {"current": None, "saves": []}

def save_saves(data):
    with open(SAVES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def new_save_obj(name):
    return {"id": uuid.uuid4().hex[:8], "name": (name or "").strip() or "新团", "time": now_str(), "summary": "", "recent": []}

def module_paths(sid):
    return (os.path.join(BASE_DIR, "module_%s.txt" % sid), os.path.join(BASE_DIR, "notes_%s.txt" % sid))

def board_path(sid):
    return os.path.join(BASE_DIR, "board_%s.json" % sid)

def memory_paths(sid):
    return (os.path.join(BASE_DIR, "mem_kp_%s.txt" % sid), os.path.join(BASE_DIR, "mem_pl_%s.txt" % sid))

def progress_path(sid):
    return os.path.join(BASE_DIR, "progress_%s.txt" % sid)

def _read_text(p):
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return f.read()
        except Exception:
            return ""
    return ""

def _write_text(p, t):
    with open(p, "w", encoding="utf-8") as f:
        f.write(t or "")

def ensure_current_save():
    d = load_saves()
    if not d.get("saves"):
        old_summary = ""
        old_recent = []
        if os.path.exists(OLD_SESSION_FILE):
            try:
                with open(OLD_SESSION_FILE, "r", encoding="utf-8") as f:
                    old = json.load(f)
                    old_summary = old.get("summary", "")
                    old_recent = old.get("recent", [])
            except Exception:
                pass
        s = new_save_obj("默认团")
        s["summary"] = old_summary
        s["recent"] = old_recent
        d["saves"] = [s]
        d["current"] = s["id"]
        save_saves(d)
        mt, mn = module_paths(s["id"])
        try:
            if os.path.exists(OLD_MODULE_FILE):
                with open(OLD_MODULE_FILE, "r", encoding="utf-8") as f:
                    with open(mt, "w", encoding="utf-8") as g:
                        g.write(f.read())
            if os.path.exists(OLD_NOTES_FILE):
                with open(OLD_NOTES_FILE, "r", encoding="utf-8") as f:
                    with open(mn, "w", encoding="utf-8") as g:
                        g.write(f.read())
        except Exception:
            pass
        return s
    for s in d["saves"]:
        if s.get("id") == d.get("current"):
            return s
    d["current"] = d["saves"][0]["id"]
    save_saves(d)
    return d["saves"][0]

session = {"summary": "", "recent": []}

def load_session():
    s = ensure_current_save()
    session["summary"] = s.get("summary", "")
    session["recent"] = list(s.get("recent", []))

def save_session():
    d = load_saves()
    for s in d["saves"]:
        if s.get("id") == d.get("current"):
            s["summary"] = session.get("summary", "")
            s["recent"] = session.get("recent", [])
            s["time"] = now_str()
            break
    save_saves(d)

def reset_session():
    session["summary"] = ""
    session["recent"] = []
    save_session()

def load_module():
    d = load_saves()
    sid = d.get("current")
    if not sid:
        return {"text": "", "notes": ""}
    mt, mn = module_paths(sid)
    return {"text": _read_text(mt), "notes": _read_text(mn)}

def save_module_text(text):
    d = load_saves()
    sid = d.get("current")
    if not sid:
        return
    mt, _ = module_paths(sid)
    _write_text(mt, text)

def save_module_notes(notes):
    d = load_saves()
    sid = d.get("current")
    if not sid:
        return
    _, mn = module_paths(sid)
    _write_text(mn, notes)

def load_board():
    d = load_saves()
    sid = d.get("current")
    empty = {"clues": [], "npcs": [], "goals": [], "places": []}
    if not sid:
        return empty
    p = board_path(sid)
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                b = json.load(f)
                for k in ("clues", "npcs", "goals", "places"):
                    if not isinstance(b.get(k), list):
                        b[k] = []
                return b
        except Exception:
            pass
    return empty

def save_board(data):
    d = load_saves()
    sid = d.get("current")
    if not sid:
        return
    b = {}
    for k in ("clues", "npcs", "goals", "places"):
        v = data.get(k, [])
        b[k] = v if isinstance(v, list) else []
    with open(board_path(sid), "w", encoding="utf-8") as f:
        json.dump(b, f, ensure_ascii=False, indent=2)

def get_memory():
    sid = load_saves().get("current")
    if not sid:
        return {"kp": "", "pl": ""}
    kp_p, pl_p = memory_paths(sid)
    return {"kp": _read_text(kp_p), "pl": _read_text(pl_p)}

def set_memory(kp, pl):
    sid = load_saves().get("current")
    if not sid:
        return {"ok": False, "error": "没有当前团"}
    kp_p, pl_p = memory_paths(sid)
    if kp is not None:
        _write_text(kp_p, kp)
    if pl is not None:
        _write_text(pl_p, pl)
    return {"ok": True}

def get_progress():
    sid = load_saves().get("current")
    if not sid:
        return {"text": ""}
    return {"text": _read_text(progress_path(sid))}

def set_progress(text):
    sid = load_saves().get("current")
    if not sid:
        return {"ok": False, "error": "没有当前团"}
    _write_text(progress_path(sid), text)
    return {"ok": True}

def update_progress_auto(cfg):
    try:
        notes = load_module()["notes"].strip()
        if not notes:
            return
        cur = get_progress().get("text", "").strip()
        snap = [m for m in session.get("recent", []) if m.get("role") in ("user", "assistant", "partner")][-10:]
        if not snap:
            return
        lines = []
        for m in snap:
            r = m.get("role")
            c = (m.get("content") or "").strip()
            if not c:
                continue
            if m.get("hidden"):
                line = "KP（暗骰）：" + c
            elif r == "assistant":
                line = "KP：" + c
            elif r == "partner":
                line = (m.get("name") or "伙伴") + "：" + c
            else:
                line = "玩家：" + c
            lines.append(line)
        prompt = (
            "你是跑团记录助手，正在帮 KP 记账。\n"
            "下面有【带团手册】【旧的当前进度】【最近的对话】。\n"
            "请判断玩家现在进行到了带团手册流程节点表里的哪一步，然后输出一条新的「当前进度」。\n"
            "格式要求：先写节点位置（如：第2节点「旧宅」），再用一句话写玩家已经做了什么、现在在哪、还有什么没发生。\n"
            "总长不超过 90 字，单段文字，不要 Markdown，不要表格，不要列点，不要向玩家说话。\n"
            "这条进度只给 KP 自己看，可以写模组细节和玩家还没发现的东西。"
        )
        content = (
            "【带团手册】\n" + notes[:6000] +
            "\n\n【旧的当前进度】\n" + (cur or "（暂无）") +
            "\n\n【最近的对话】\n" + "\n".join(lines)[-4000:]
        )
        msgs = [{"role": "system", "content": prompt}, {"role": "user", "content": content}]
        reply = call_llm(cfg, msgs, max_tokens=300)
        reply = clean_reply(reply).strip()
        if reply and not reply.startswith("⚠️"):
            set_progress(reply[:400])
    except Exception:
        pass

def refresh_progress_now(cfg):
    try:
        update_progress_auto(cfg)
    except Exception:
        pass
    text = get_progress().get("text", "")
    if not text:
        return {"ok": False, "text": "", "error": "还没法生成进度：请先粘贴模组并生成带团手册，或者在跑团里先聊几句。"}
    return {"ok": True, "text": text}

def _http_json(req, timeout):
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def list_models(base_url, api_key):
    base = (base_url or "").strip().rstrip("/")
    key = (api_key or "").strip()
    if not base:
        return {"ok": False, "error": "请先填接口地址"}
    if not key:
        return {"ok": False, "error": "请先填密钥"}
    req = urllib.request.Request(base + "/models", headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        data = _http_json(req, 20)
        arr = data.get("data") if isinstance(data, dict) else data
        ids = []
        for it in (arr or []):
            if isinstance(it, str):
                ids.append(it)
            elif isinstance(it, dict):
                mid = it.get("id") or it.get("name")
                if mid:
                    ids.append(mid)
        ids = sorted(set(ids))
        if not ids:
            return {"ok": False, "error": "接口没有返回模型列表，请手动输入模型名"}
        return {"ok": True, "models": ids}
    except urllib.error.HTTPError as e:
        try:
            txt = e.read().decode("utf-8", "ignore")[:300]
        except Exception:
            txt = ""
        return {"ok": False, "error": "HTTP %s：%s" % (e.code, txt)}
    except urllib.error.URLError as e:
        return {"ok": False, "error": "网络错误：%s" % (e.reason,)}
    except Exception as e:
        return {"ok": False, "error": "拉取失败：%s" % (e,)}

def test_connection(base_url, api_key, model):
    base = (base_url or "").strip().rstrip("/")
    key = (api_key or "").strip()
    m = (model or "").strip()
    if not base or not key or not m:
        return {"ok": False, "error": "地址 / 密钥 / 模型名 三项都要填"}
    payload = {"model": m, "messages": [{"role": "user", "content": "只回复两个字：你好"}], "max_tokens": 16, "temperature": 0}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(base + "/chat/completions", data=data, headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    t0 = time.time()
    try:
        result = _http_json(req, 30)
        latency = int((time.time() - t0) * 1000)
        sample = ""
        try:
            sample = (result["choices"][0]["message"]["content"] or "").strip()[:60]
        except Exception:
            pass
        return {"ok": True, "latency": latency, "sample": sample, "model": m}
    except urllib.error.HTTPError as e:
        try:
            txt = e.read().decode("utf-8", "ignore")[:300]
        except Exception:
            txt = ""
        return {"ok": False, "error": "HTTP %s：%s" % (e.code, txt)}
    except urllib.error.URLError as e:
        return {"ok": False, "error": "网络错误：%s" % (e.reason,)}
    except Exception as e:
        return {"ok": False, "error": "连接失败：%s" % (e,)}

# ================= PDF 导入 =================
def _decode_pdf_string(raw):
    out = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b == 92 and i + 1 < n:
            c = raw[i + 1]
            mp = {110: 10, 114: 13, 116: 9, 98: 8, 102: 12, 40: 40, 41: 41, 92: 92}
            if c in mp:
                out.append(mp[c]); i += 2; continue
            if 48 <= c <= 55:
                oct_s = ""
                j = i + 1
                while j < n and len(oct_s) < 3 and 48 <= raw[j] <= 55:
                    oct_s += chr(raw[j]); j += 1
                try:
                    out.append(int(oct_s, 8)); i = j; continue
                except Exception:
                    pass
            out.append(c); i += 2; continue
        out.append(b); i += 1
    data = bytes(out)
    if data[:2] == b"\xfe\xff":
        try:
            return data[2:].decode("utf-16-be", "ignore")
        except Exception:
            return ""
    try:
        return data.decode("utf-8")
    except Exception:
        return data.decode("latin-1", "ignore")

def _text_from_content(dec):
    out = []
    for m in re.finditer(rb'\((?:\\.|[^\\()])*\)\s*(?:Tj|TJ|\')', dec):
        raw = m.group(0)
        k = raw.rfind(b')')
        if k <= 0:
            continue
        out.append(_decode_pdf_string(raw[1:k]))
    for m in re.finditer(rb'\[(.*?)\]\s*TJ', dec, re.S):
        body = m.group(1)
        parts = re.findall(rb'\((?:\\.|[^\\()])*\)', body)
        out.append("".join(_decode_pdf_string(p[1:-1]) for p in parts))
    return "".join(out)

def _extract_pdf_builtin(data):
    import zlib
    pieces = []
    for m in re.finditer(rb'stream\r?\n', data):
        s = m.end()
        e = data.find(b'endstream', s)
        if e < 0:
            continue
        raw = data[s:e]
        try:
            dec = zlib.decompress(raw)
        except Exception:
            continue
        if b'BT' not in dec:
            continue
        txt = _text_from_content(dec)
        if txt.strip():
            pieces.append(txt)
    return "\n".join(pieces)

def _text_quality_ok(text):
    if len(text.strip()) < 80:
        return False
    good = 0
    total = 0
    for ch in text[:4000]:
        o = ord(ch)
        if ch in "\n\r\t ":
            continue
        total += 1
        if 0x4E00 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF or 32 <= o <= 126:
            good += 1
    if total == 0:
        return False
    return (good / total) > 0.75

def extract_pdf(data):
    try:
        import io
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                pages.append("")
        text = "\n".join(pages)
        if text.strip():
            return {"ok": True, "text": text, "engine": "pypdf", "pages": len(reader.pages)}
    except Exception:
        pass
    try:
        import io
        import PyPDF2
        reader = PyPDF2.PdfReader(io.BytesIO(data))
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                pages.append("")
        text = "\n".join(pages)
        if text.strip():
            return {"ok": True, "text": text, "engine": "PyPDF2", "pages": len(reader.pages)}
    except Exception:
        pass
    try:
        from pdfminer.high_level import extract_text as pm_extract
        import io
        text = pm_extract(io.BytesIO(data))
        if text.strip():
            return {"ok": True, "text": text, "engine": "pdfminer", "pages": 0}
    except Exception:
        pass
    try:
        text = _extract_pdf_builtin(data)
    except Exception as e:
        return {"ok": False, "error": "PDF 解析出错：%s" % (e,)}
    if not text.strip():
        return {"ok": False, "error": "这个 PDF 提取不到文字，可能是扫描件（图片）。请先用 OCR 软件转成文字，或把文字复制粘贴进来。"}
    if not _text_quality_ok(text):
        return {"ok": False, "error": "PDF 文字提取出来是乱码（多半是中文字体未内嵌编码表）。建议先装 pypdf（pip install pypdf）再试，或用 Word/WPS 打开另存为 txt。", "partial": text[:300]}
    return {"ok": True, "text": text, "engine": "内置解析", "pages": 0}

def import_pdf(name, b64):
    if not b64:
        return {"ok": False, "error": "没有收到文件内容"}
    try:
        data = base64.b64decode(b64)
    except Exception:
        return {"ok": False, "error": "文件数据损坏"}
    if len(data) > 80 * 1024 * 1024:
        return {"ok": False, "error": "文件太大（超过 80MB）"}
    if not data[:5].startswith(b"%PDF"):
        return {"ok": False, "error": "这不是一个 PDF 文件"}
    res = extract_pdf(data)
    if res.get("ok"):
        res["name"] = name
        res["chars"] = len(res.get("text", ""))
    return res

# ================= 长模组分段生成 =================
JOB = {
    "running": False, "cancel": False, "done": False, "cancelled": False,
    "phase": "", "step": 0, "total": 0, "error": "", "notes": "", "started": 0,
}

def _job_reset():
    JOB.update({"running": True, "cancel": False, "done": False, "cancelled": False,
                "phase": "准备中", "step": 0, "total": 0, "error": "", "notes": "", "started": time.time()})

def _job_fail(msg):
    JOB.update({"running": False, "error": msg or "未知错误"})

def _chunk_text(text, size, max_chunks):
    text = text.strip()
    chunks = []
    i = 0
    while i < len(text) and len(chunks) < max_chunks:
        j = min(len(text), i + size)
        if j < len(text):
            cut = text.rfind("\n", i + size // 2, j)
            if cut > 0:
                j = cut
        chunks.append(text[i:j])
        i = j
    return chunks

def _extract_chunk(cfg, chunk, idx, total):
    prompt = (
        "这是克苏鲁跑团模组的第 %d / %d 段。请只做资料整理，不要续写。\n"
        "提取以下内容：\n"
        "1. 【CG】所有要读给玩家听的原文，必须照抄，不要改写。\n"
        "2. 【检定】本段出现的检定要求，写清成功/失败各意味着什么。\n"
        "3. 【线索】本段线索，以及玩家怎样才能发现它。\n"
        "4. 【NPC】本段出现的人物、立场、知道什么。\n"
        "5. 【事件】本段发生的剧情，按顺序写成节点。\n"
        "6. 【真相】本段透露的幕后信息。\n"
        "用中文，简洁，不要 Markdown，不要表格，不要加你自己的点评。"
    ) % (idx, total)
    msgs = [{"role": "system", "content": "你是CoC跑团的备团助手，负责把模组拆解成KP可用的资料。"},
            {"role": "user", "content": "模组片段：\n" + chunk + "\n\n" + prompt}]
    for attempt in range(2):
        r = call_llm(cfg, msgs, max_tokens=1500, temperature=0.3)
        if r and not r.startswith("⚠️") and len(r.strip()) > 30:
            return clean_reply(r).strip()
    return ""

def _merge_group(cfg, parts):
    joined = "\n\n".join(parts)
    prompt = (
        "把以下分段的模组笔记，合并成一份完整的 KP 带团手册。要求：\n"
        "1. CG 原文保留并标【CG】，照抄不改写。\n"
        "2. 检定点标【检定】。\n"
        "3. 线索写清获取方式。\n"
        "4. NPC 及其立场。\n"
        "5. 【带团流程节点表】按顺序编号，每个节点写：触发条件、发生什么、可获得线索、结束后状态。\n"
        "6. 【秘密与真相】单列一节。\n"
        "总长 2500 字左右，中文，不要 Markdown，不要表格。"
    )
    msgs = [{"role": "system", "content": "你是CoC跑团的备团助手。"},
            {"role": "user", "content": "分段笔记：\n" + joined + "\n\n" + prompt}]
    for attempt in range(2):
        r = call_llm(cfg, msgs, max_tokens=4096, temperature=0.3)
        if r and not r.startswith("⚠️") and len(r.strip()) > 50:
            return clean_reply(r).strip()
    return ""

def _merge_partials(cfg, parts):
    parts = [p for p in parts if p.strip()]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    guard = 0
    while sum(len(p) for p in parts) > 12000 and len(parts) > 1 and guard < 5:
        guard += 1
        JOB["phase"] = "合并分段笔记（第 %d 轮）" % guard
        new_parts = []
        for i in range(0, len(parts), 4):
            grp = parts[i:i + 4]
            if len(grp) == 1:
                new_parts.append(grp[0])
                continue
            m = _merge_group(cfg, grp)
            new_parts.append(m if m else "\n".join(grp))
            if JOB["cancel"]:
                return ""
        parts = new_parts
    JOB["phase"] = "生成最终带团手册"
    final = _merge_group(cfg, parts)
    if final:
        return final
    return "\n\n".join(parts)

def _prepare_worker(cfg):
    try:
        text = load_module()["text"].strip()
        if not text:
            _job_fail("请先粘贴或导入模组文本并保存。")
            return
        CHUNK = 6000
        MAXC = 24
        chunks = _chunk_text(text, CHUNK, MAXC)
        JOB["total"] = len(chunks) + 3
        partials = []
        for i, ch in enumerate(chunks):
            if JOB["cancel"]:
                JOB.update({"running": False, "cancelled": True})
                return
            JOB["phase"] = "分段整理 %d / %d" % (i + 1, len(chunks))
            JOB["step"] = i + 1
            part = _extract_chunk(cfg, ch, i + 1, len(chunks))
            if part:
                partials.append(part)
        if not partials:
            _job_fail("AI 没有返回有效内容。请检查接口配置，或把模组缩短一点再试。")
            return
        if JOB["cancel"]:
            JOB.update({"running": False, "cancelled": True})
            return
        JOB["step"] = len(chunks) + 1
        notes = _merge_partials(cfg, partials)
        if JOB["cancel"]:
            JOB.update({"running": False, "cancelled": True})
            return
        if not notes:
            _job_fail("合并阶段失败。可以点「生成带团手册」再试一次。")
            return
        save_module_notes(notes)
        JOB.update({"running": False, "done": True, "notes": notes, "phase": "完成", "step": JOB["total"]})
    except Exception as e:
        _job_fail(str(e))

def start_prepare_job(cfg):
    if JOB.get("running"):
        return False
    _job_reset()
    t = threading.Thread(target=_prepare_worker, args=(dict(cfg),), daemon=True)
    t.start()
    return True

def api_saves_list():
    d = load_saves()
    result = []
    for s in d.get("saves", []):
        sid = s["id"]
        mt, mn = module_paths(sid)
        has_module = os.path.exists(mt) and os.path.getsize(mt) > 0
        mod_preview = ""
        if has_module:
            try:
                with open(mt, "r", encoding="utf-8") as f:
                    mod_preview = f.read()[:50].replace("\n", " ").strip()
            except Exception:
                pass
        result.append({
            "id": sid, "name": s.get("name", ""), "time": s.get("time", ""),
            "count": len(s.get("recent", [])), "summary": (s.get("summary", "") or "")[:60],
            "has_module": has_module, "module_preview": mod_preview,
            "current": sid == d.get("current"),
        })
    return {"saves": result, "current": d.get("current")}

def api_save_new(name):
    save_session()
    d = load_saves()
    s = new_save_obj(name)
    d["saves"].append(s)
    d["current"] = s["id"]
    save_saves(d)
    session["summary"] = ""
    session["recent"] = []
    return {"ok": True, "id": s["id"]}

def api_save_switch(sid):
    save_session()
    d = load_saves()
    if not any(s["id"] == sid for s in d["saves"]):
        return {"ok": False, "error": "找不到存档"}
    d["current"] = sid
    save_saves(d)
    load_session()
    return {"ok": True}

def api_save_delete(sid):
    d = load_saves()
    d["saves"] = [s for s in d["saves"] if s["id"] != sid]
    mt, mn = module_paths(sid)
    kp_p, pl_p = memory_paths(sid)
    for p in (mt, mn, board_path(sid), kp_p, pl_p, progress_path(sid)):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass
    if d.get("current") == sid:
        d["current"] = d["saves"][0]["id"] if d["saves"] else None
    save_saves(d)
    if not d["saves"]:
        ensure_current_save()
    load_session()
    return {"ok": True}

def api_save_rename(sid, name):
    d = load_saves()
    for s in d["saves"]:
        if s["id"] == sid:
            if (name or "").strip():
                s["name"] = name.strip()
            break
    save_saves(d)
    return {"ok": True}

def api_export():
    d = load_saves()
    sid = d.get("current")
    s = None
    for x in d["saves"]:
        if x["id"] == sid:
            s = x
            break
    if not s:
        return {"text": "（没有可导出的内容）"}
    lines = ["=== 跑团记录：" + s.get("name", "") + " ===", "时间：" + s.get("time", ""), ""]
    if s.get("summary"):
        lines.append("【剧情摘要】")
        lines.append(s["summary"])
        lines.append("")
    lines.append("【对话记录】")
    for m in s.get("recent", []):
        content = m.get("content", "")
        role = m.get("role", "")
        if m.get("hidden"):
            lines.append("【暗骰】（仅KP可见，已从记录中隐去）")
        elif role in ("user", "partner"):
            lines.append(content if content.startswith("【") else "【玩家】" + content)
        else:
            lines.append("【KP】" + content)
    return {"text": "\n".join(lines)}

def build_backup():
    d = load_saves()
    backup = {
        "app": "coc-kp", "version": 2, "exported": now_str(),
        "config": load_config(), "partner": load_partner(),
        "characters": load_chars(), "saves": d,
        "modules": {}, "boards": {}, "memories": {}, "progress": {},
    }
    for s in d.get("saves", []):
        sid = s["id"]
        mt, mn = module_paths(sid)
        backup["modules"][sid] = {"text": _read_text(mt), "notes": _read_text(mn)}
        bp = board_path(sid)
        if os.path.exists(bp):
            try:
                with open(bp, "r", encoding="utf-8") as f:
                    backup["boards"][sid] = json.load(f)
            except Exception:
                pass
        kp_p, pl_p = memory_paths(sid)
        backup["memories"][sid] = {"kp": _read_text(kp_p), "pl": _read_text(pl_p)}
        backup["progress"][sid] = _read_text(progress_path(sid))
    return backup

def restore_backup(backup):
    if not isinstance(backup, dict):
        return {"ok": False, "error": "备份文件格式不正确"}
    try:
        if isinstance(backup.get("config"), dict):
            save_config(backup["config"])
        if isinstance(backup.get("partner"), dict):
            save_partner(backup["partner"])
        if isinstance(backup.get("characters"), dict):
            save_chars(backup["characters"])
        d = backup.get("saves")
        if isinstance(d, dict) and "saves" in d:
            save_saves(d)
            modules = backup.get("modules", {}) or {}
            boards = backup.get("boards", {}) or {}
            memory = backup.get("memories", {}) or {}
            progress = backup.get("progress", {}) or {}
            for s in d.get("saves", []):
                sid = s["id"]
                mod = modules.get(sid)
                if isinstance(mod, dict):
                    mt, mn = module_paths(sid)
                    _write_text(mt, mod.get("text", "") or "")
                    _write_text(mn, mod.get("notes", "") or "")
                bd = boards.get(sid)
                if isinstance(bd, dict):
                    with open(board_path(sid), "w", encoding="utf-8") as f:
                        json.dump(bd, f, ensure_ascii=False, indent=2)
                mem = memory.get(sid)
                if isinstance(mem, dict):
                    kp_p, pl_p = memory_paths(sid)
                    _write_text(kp_p, mem.get("kp", "") or "")
                    _write_text(pl_p, mem.get("pl", "") or "")
                if sid in progress:
                    _write_text(progress_path(sid), progress.get(sid, "") or "")
        load_session()
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def get_kp_persona():
    cfg = load_config()
    return {"persona": cfg.get("kp_persona", "")}

def set_kp_persona(persona):
    cfg = load_config()
    cfg["kp_persona"] = persona or ""
    save_config(cfg)
    return {"ok": True}

def get_player_info():
    char = get_current_char()
    if char:
        name = (char.get("info", {}).get("name") or "").strip()
        occ = (char.get("info", {}).get("occupation") or "").strip()
        if name:
            s = f"玩家扮演的调查员叫「{name}」"
            if occ:
                s += f"，职业是{occ}"
            return s + "。称呼玩家时请用这个名字。"
    return "玩家尚未告知调查员的姓名，请一律用「你」称呼玩家，绝对不要擅自给角色起名、加头衔或假定身份。"

def build_system_prompt():
    cfg = load_config()
    kp_persona = (cfg.get("kp_persona") or "").strip()
    base = SYSTEM_PROMPT.replace("{PLAYER}", get_player_info())
    if kp_persona:
        return ("【KP的个性与叙事风格设定——请务必严格遵循以下设定来主持】\n" + kp_persona + "\n\n" + base)
    return base

def build_board_text():
    b = load_board()
    lines = []
    if b["clues"]:
        lines.append("已知线索：" + "；".join(b["clues"]))
    if b["npcs"]:
        lines.append("认识的NPC：" + "；".join(b["npcs"]))
    if b["goals"]:
        lines.append("当前目标：" + "；".join(b["goals"]))
    if b["places"]:
        lines.append("已知地点：" + "；".join(b["places"]))
    return "\n".join(lines)

def session_to_messages(recent):
    out = []
    for m in recent:
        r = m.get("role")
        c = m.get("content", "")
        if r == "partner":
            out.append({"role": "user", "content": "【" + (m.get("name") or "伙伴") + "】" + c})
        elif r == "assistant":
            out.append({"role": "assistant", "content": c})
        else:
            out.append({"role": "user", "content": c})
    return out

def get_messages():
    msgs = [{"role": "system", "content": build_system_prompt()}]
    mem = get_memory()
    if mem.get("pl", "").strip():
        msgs.append({"role": "system", "content": "【玩家已经掌握的情报】\n" + mem["pl"].strip() + "\n\n以上是玩家已经知道的内容。不要重复向玩家告知这些信息，也不要假设玩家知道这以外的事。"})
    if mem.get("kp", "").strip():
        msgs.append({"role": "system", "content": "【KP的秘密记忆 —— 仅KP可见，包含模组真相、伏笔、幕后信息。请牢记并在带团时保持前后一致，但绝不要直接向玩家透露尚未揭示的内容】\n" + mem["kp"].strip()})
    module_notes = load_module()["notes"].strip()
    if module_notes:
        msgs.append({"role": "system", "content": "【本次模组的KP带团手册】\n" + module_notes + "\n\n请严格按照本手册带团：CG部分原样念给玩家、执行所有强制检定、线索等玩家调查后再揭示、不要偏离模组剧情。"})
    prog = get_progress().get("text", "").strip()
    if prog:
        msgs.append({"role": "system", "content": "【当前模组进度 —— 这是本团已经进行到的位置，由你自己维护。请据此判断下一步该推进到哪个节点，不要跳步、不要倒退、也不要重复已经发生过的剧情】\n" + prog})
    if session.get("summary"):
        msgs.append({"role": "user", "content": "【之前剧情的摘要】\n" + session["summary"] + "\n\n请基于以上摘要继续主持。"})
        msgs.append({"role": "assistant", "content": "（了解了之前的剧情，继续主持。）"})
    msgs.extend(session_to_messages(session.get("recent", [])))
    return msgs

def summarize(cfg):
    if len(session.get("recent", [])) <= KEEP_RECENT:
        return
    msgs = [{"role": "system", "content": "你是跑团记录整理助手。把以下跑团对话整理成简洁的剧情摘要，保留：当前场景、在场NPC及状态、玩家已获得的关键线索、已发生的重要事件、玩家当前目标。用中文，控制在250字以内，不要用Markdown格式。"}]
    if session.get("summary"):
        msgs.append({"role": "user", "content": "之前的摘要：" + session["summary"]})
    msgs.extend(session_to_messages(session["recent"][:-KEEP_RECENT]))
    new_summary = call_llm(cfg, msgs)
    if new_summary and not new_summary.startswith("⚠️"):
        session["summary"] = new_summary
        session["recent"] = session["recent"][-KEEP_RECENT:]
        save_session()

def load_partner():
    if os.path.exists(PARTNER_FILE):
        try:
            with open(PARTNER_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"enabled": False, "char_id": "", "persona": ""}

def save_partner(p):
    with open(PARTNER_FILE, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)

def build_partner_prompt():
    p = load_partner()
    persona = (p.get("persona") or "").strip()
    char = None
    data = load_chars()
    for c in data.get("characters", []):
        if c.get("id") == p.get("char_id"):
            char = c
            break
    info = "你是一名调查员。"
    if char:
        name = (char.get("info", {}).get("name") or "").strip() or "调查员"
        occ = (char.get("info", {}).get("occupation") or "").strip()
        info = f"你扮演的调查员叫「{name}」" + (f"，职业是{occ}" if occ else "") + "。"
    persona_txt = ("你的人物设定：" + persona) if persona else ""
    return (
        "你正在参加一场《克苏鲁的呼唤》(CoC)跑团。你不是主持人(KP)，而是其中一名玩家(调查员)。\n"
        + info + "\n" + persona_txt + "\n"
        "你要根据当前剧情，做出符合你角色性格的行动和发言。\n"
        "【极重要的边界，必须遵守】\n"
        "1. 你只是玩家，不是KP。你只能描述「你的角色想做什么、说什么、尝试什么」。\n"
        "2. 绝对不要描述行动的结果：不要让事情「成功」，不要宣称发现线索/物品/秘密，不要描述环境变化、NPC的反应或剧情推进——这些全部只由KP决定。\n"
        "3. 你只提出尝试，例如「我想仔细检查书架」「我问问老板昨晚有没有异常」，把结果留给KP。\n"
        "4. 不要替KP说话，不要用KP口吻叙述，不要宣布任何检定或判定结果。\n"
        "5. 第一人称、简短（一到三句），像真人玩家RP。\n"
        "6. 不要用Markdown格式，不要输出表格、标题、列表。"
    )

def get_partner_messages():
    msgs = [{"role": "system", "content": build_partner_prompt()}]
    if session.get("summary"):
        msgs.append({"role": "user", "content": "【之前剧情的摘要】\n" + session["summary"]})
        msgs.append({"role": "assistant", "content": "（了解。）"})
    msgs.extend(session_to_messages(session.get("recent", [])))
    return msgs

def partner_act(cfg):
    p = load_partner()
    if not p.get("enabled"):
        return "（伙伴未启用，请先在菜单→伙伴 开启。）"
    msgs = get_partner_messages()
    reply = call_llm(cfg, msgs)
    reply = clean_reply(reply)
    name = "伙伴"
    data = load_chars()
    for c in data.get("characters", []):
        if c.get("id") == p.get("char_id"):
            name = (c.get("info", {}).get("name") or "").strip() or "伙伴"
            break
    session["recent"].append({"role": "partner", "name": name, "content": reply})
    save_session()
    return f"{name}：{reply}"

def roll_complex(expr):
    expr = expr.strip().lower().replace(" ", "").replace("　", "")
    if not expr:
        return None, "格式：.r 3d6"
    tokens = re.findall(r'[+-]?\d*d\d+|[+-]?\d+', expr)
    if not tokens or ''.join(tokens) != expr:
        return None, "无法解析表达式，请用 .r 3d6 或 .r 3d6+1d4+2"
    total = 0
    parts = []
    for tk in tokens:
        sign = -1 if tk.startswith('-') else 1
        t = tk.lstrip('+-')
        if 'd' in t:
            if t.startswith('d'):
                t = '1' + t
            cnt, sid = t.split('d')
            cnt, sid = int(cnt), int(sid)
            if cnt <= 0 or sid <= 0 or cnt > 100 or sid > 1000:
                return None, "骰子数量/面数不合法"
            rs = [random.randint(1, sid) for _ in range(cnt)]
            s = sum(rs)
            total += sign * s
            if cnt > 1:
                parts.append(('+' if sign > 0 else '-') + '(' + '+'.join(map(str, rs)) + ')')
            else:
                parts.append(('+' if sign > 0 else '-') + str(s))
        else:
            n = int(t)
            total += sign * n
            parts.append(('+' if sign > 0 else '-') + str(n))
    detail = ''.join(parts).lstrip('+')
    return total, detail

def roll_expr(expr):
    expr = expr.strip().lower()
    if not expr:
        return 0
    try:
        return int(expr)
    except Exception:
        pass
    if expr.startswith("d"):
        expr = "1" + expr
    if "d" in expr:
        try:
            cnt, sid = expr.split("d")
            cnt, sid = int(cnt or 1), int(sid)
            return sum(random.randint(1, sid) for _ in range(cnt))
        except Exception:
            return 0
    return 0

def judge(roll, value):
    if roll == 1:
        return "🌟 大成功"
    if value >= 50 and roll >= 96:
        return "💥 大失败"
    if value < 50 and roll == 100:
        return "💥 大失败"
    if roll <= value // 5:
        return "✅ 极难成功"
    if roll <= value // 2:
        return "✅ 困难成功"
    if roll <= value:
        return "✅ 普通成功"
    return "❌ 失败"

def skill_check(name, value):
    try:
        value = int(value)
    except Exception:
        return "技能值必须是数字"
    roll = random.randint(1, 100)
    return f"【{name}】D100={roll}/{value} → {judge(roll, value)}"

def skill_check_bonus(name, value, bonus):
    try:
        value = int(value)
    except Exception:
        return "技能值必须是数字"
    ones = random.randint(0, 9)
    t1 = random.randint(0, 9)
    t2 = random.randint(0, 9)
    tens = min(t1, t2) if bonus else max(t1, t2)
    roll = 100 if (tens == 0 and ones == 0) else tens * 10 + ones
    tag = "奖励骰" if bonus else "惩罚骰"
    return f"【{name}】{tag} D100={roll}（十位[{t1},{t2}]取{tens}）/技能值{value} → {judge(roll, value)}"

def find_skill(char, name):
    skills = char.get("skills", {})
    if name in skills:
        return name
    if name in SKILL_ALIASES and SKILL_ALIASES[name] in skills:
        return SKILL_ALIASES[name]
    for s in skills:
        if s and (s in name or name in s):
            return s
    return None

def find_attr(char, name):
    if name in ATTR_NAMES:
        return ATTR_NAMES[name]
    if name.upper() in ATTR_ABBR:
        return name.upper()
    return None

def cmd_r(arg):
    total, detail = roll_complex(arg)
    if total is None:
        return detail
    return f"🎲 {arg} = {detail} = {total}"

def cmd_ra(arg, bonus):
    arg = arg.strip()
    if not arg:
        return "格式：.ra 技能名，或 .ra 技能名 数值"
    pieces = arg.rsplit(None, 1)
    if len(pieces) == 2 and pieces[1].strip().isdigit():
        name, value = pieces[0].strip(), pieces[1].strip()
    else:
        char = get_current_char()
        if not char:
            return "没有角色卡，请先创建。"
        std = find_skill(char, arg)
        if std is not None:
            name, value = std, char.get("skills", {}).get(std, 0)
        else:
            attr = find_attr(char, arg)
            if attr is not None:
                name, value = attr, char.get("attributes", {}).get(attr, 0)
            else:
                return f"角色卡上没有「{arg}」。"
        if not value:
            return f"「{name}」当前为 0，请先填写。"
    if bonus is None:
        return skill_check(name, value)
    return skill_check_bonus(name, value, bonus)

def cmd_sc(arg):
    parts = arg.split("/")
    if len(parts) != 2:
        return "格式：.sc 成功损失/失败损失，例如 .sc 0/1d3"
    char, data = get_current_char_saved()
    if not char:
        return "没有角色卡，无法进行理智检定。"
    san = char.get("cur", {}).get("san", 0)
    san_max = char.get("attributes", {}).get("POW", 0)
    if san <= 0 and san_max > 0:
        san = san_max
    if san <= 0:
        return "当前卡的 SAN 未设置，请先填写意志(POW)。"
    roll = random.randint(1, 100)
    if roll <= san:
        res, loss = "成功", roll_expr(parts[0].strip())
    else:
        res, loss = "失败", roll_expr(parts[1].strip())
    new_san = max(0, san - loss)
    for c in data.get("characters", []):
        if c.get("id") == char.get("id"):
            c["cur"]["san"] = new_san
    save_chars(data)
    return f"🧠 理智检定：D100={roll}/{san} {res}，损失 {loss} 点，SAN {san} → {new_san}"

def cmd_hp(arg):
    char, data = get_current_char_saved()
    if not char:
        return "没有角色卡。"
    hp_max = (char.get("attributes", {}).get("CON", 0) + char.get("attributes", {}).get("SIZ", 0)) // 10
    cur = char.get("cur", {}).get("hp", 0)
    if not arg.strip():
        return f"❤️ HP {cur} / {hp_max}"
    try:
        delta = int(arg)
    except Exception:
        return "格式：.hp -3 或 .hp +2 或 .hp"
    if cur <= 0 and hp_max > 0:
        cur = hp_max
    new_hp = max(0, min(hp_max, cur + delta))
    for c in data.get("characters", []):
        if c.get("id") == char.get("id"):
            c["cur"]["hp"] = new_hp
    save_chars(data)
    return f"❤️ HP {cur} → {new_hp} / {hp_max}"

def cmd_san(arg):
    char, data = get_current_char_saved()
    if not char:
        return "没有角色卡。"
    san_max = char.get("attributes", {}).get("POW", 0)
    cur = char.get("cur", {}).get("san", 0)
    if not arg.strip():
        return f"🧠 SAN {cur} / {san_max}"
    try:
        delta = int(arg)
    except Exception:
        return "格式：.san -3 或 .san +2 或 .san"
    if cur <= 0 and san_max > 0:
        cur = san_max
    new_san = max(0, min(san_max, cur + delta))
    for c in data.get("characters", []):
        if c.get("id") == char.get("id"):
            c["cur"]["san"] = new_san
    save_chars(data)
    return f"🧠 SAN {cur} → {new_san} / {san_max}"

def cmd_luck(arg):
    char, data = get_current_char_saved()
    if not char:
        return "没有角色卡。"
    cur = char.get("attributes", {}).get("LUCK", 0)
    if not arg.strip():
        return f"🍀 幸运 {cur}"
    try:
        delta = int(arg)
    except Exception:
        return "格式：.luck -5 或 .luck +2 或 .luck"
    new_luck = max(0, cur + delta)
    for c in data.get("characters", []):
        if c.get("id") == char.get("id"):
            c["attributes"]["LUCK"] = new_luck
    save_chars(data)
    return f"🍀 幸运 {cur} → {new_luck}"

def set_madness(mtype, symptom, rounds, char, data):
    for c in data.get("characters", []):
        if c.get("id") == char.get("id"):
            c["madness"] = {"type": mtype, "symptom": symptom, "rounds": rounds}
    save_chars(data)

def cmd_ti():
    r = random.randint(1, 10)
    dur = random.randint(1, 10)
    char, data = get_current_char_saved()
    if char:
        set_madness("临时", TI_TABLE[r], dur, char, data)
    return f"🎭 临时疯狂：{TI_TABLE[r]}（症状 {r}，持续 {dur} 轮）"

def cmd_li():
    r = random.randint(1, 10)
    char, data = get_current_char_saved()
    if char:
        set_madness("不定性", LI_TABLE[r], 0, char, data)
    return f"🎭 不定性疯狂：{LI_TABLE[r]}（症状 {r}）"

def cmd_en(arg):
    arg = arg.strip()
    if not arg:
        return "格式：.en 技能名（用当前卡的值）或 .en 技能名 数值"
    parts = arg.rsplit(None, 1)
    manual = False
    value = 0
    name = arg
    if len(parts) == 2 and parts[1].strip().isdigit():
        name, value = parts[0].strip(), int(parts[1].strip())
        manual = True
    char, data = None, None
    if not manual:
        char, data = get_current_char_saved()
        if not char:
            return "没有角色卡。"
        std = find_skill(char, name)
        if std is None:
            return f"角色卡上没有「{name}」。"
        name = std
        value = char.get("skills", {}).get(std, 0)
    roll = random.randint(1, 100)
    if roll > value:
        gain = 1 if value >= 90 else random.randint(1, 10)
        new_val = min(99, value + gain)
        if not manual and char:
            for c in data.get("characters", []):
                if c.get("id") == char.get("id"):
                    c["skills"][name] = new_val
            save_chars(data)
        return f"📈 {name} 成长检定：D100={roll} > {value}，成长！技能 {value} → {new_val}（+{gain}）"
    return f"{name} 成长检定：D100={roll} ≤ {value}，没有成长。"

def cmd_rh(arg):
    total, detail = roll_complex(arg)
    if total is None:
        return detail
    return f"🔒 暗骰（仅KP可见）：{arg} = {detail} = {total}"

def dispatch_command(cmd, arg):
    if cmd == "ra": return cmd_ra(arg, None)
    if cmd == "rab": return cmd_ra(arg, True)
    if cmd == "rap": return cmd_ra(arg, False)
    if cmd == "r": return cmd_r(arg)
    if cmd == "sc": return cmd_sc(arg)
    if cmd == "hp": return cmd_hp(arg)
    if cmd == "san": return cmd_san(arg)
    if cmd == "luck": return cmd_luck(arg)
    if cmd == "en": return cmd_en(arg)
    if cmd == "ti": return cmd_ti()
    if cmd == "li": return cmd_li()
    if cmd == "rh": return cmd_rh(arg)
    return None

def handle_command(text):
    body = text[1:].strip() if text and text[0] in ".。" else text.strip()
    if not body:
        return None
    low = body.lower()
    for cmd in ("rab", "rap", "ra", "sc", "hp", "san", "luck", "en", "ti", "li", "rh", "r"):
        if low.startswith(cmd):
            rest = body[len(cmd):].strip()
            return dispatch_command(cmd, rest)
    return None

MENU_HEADERS = ("守秘人提示", "行动选择", "行动选项", "行动建议")

def clean_reply(text):
    if not text:
        return text
    lines = text.split("\n")
    out = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if re.match(r'^[|:\-\s]+$', s) and ('-' in s or '|' in s):
            continue
        s = re.sub(r'^#{1,6}\s*', '', s)
        s = s.replace('**', '').replace('__', '').replace('`', '')
        s = s.replace('|', '　')
        s = re.sub(r'^[\s]*[-*•]\s+', '', s)
        s = re.sub(r'^[\s]*\d+[.、)）]\s+', '', s)
        s = s.strip()
        if not s:
            continue
        if any(w in s for w in MENU_HEADERS) and len(s) <= 24:
            continue
        out.append(s)
    return "\n".join(out)

def call_llm(cfg, messages, max_tokens=2048, temperature=0.7):
    base_url = cfg.get("base_url", "").strip().rstrip("/")
    api_key = cfg.get("api_key", "").strip()
    model = cfg.get("model", "").strip()
    if not base_url or not api_key or not model:
        return "⚠️ 请先在设置里填好 接口地址 / 密钥 / 模型名。"
    url = base_url + "/chat/completions"
    payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "Authorization": "Bearer " + api_key})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        return result["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        try:
            return f"⚠️ API错误 {e.code}：{e.read().decode('utf-8')[:300]}"
        except Exception:
            return f"⚠️ API错误 {e.code}：{e.reason}"
    except urllib.error.URLError as e:
        return f"⚠️ 网络错误：{e.reason}"
    except Exception as e:
        return f"⚠️ 调用出错：{e}"

def handle_chat(text, cfg):
    text = text.strip()
    if not text:
        return {"ok": True, "idx": None}
    if text and text[0] in ".。" and len(text) > 1:
        r = handle_command(text)
        if r is not None:
            body = text[1:].strip().lower()
            hidden = body.startswith("rh")
            session["recent"].append({
                "role": "user",
                "kind": "dice",
                "hidden": hidden,
                "content": f"【玩家操作】{text} → {r}",
            })
            save_session()
            display = "🔒 暗骰完成，结果只交给 KP（你看不到）" if hidden else r
            return {"dice": display, "idx": len(session["recent"]) - 1, "hidden": hidden}
    session["recent"].append({"role": "user", "content": text})
    save_session()
    return {"ok": True, "idx": len(session["recent"]) - 1}

def kp_reply(cfg):
    if not session.get("recent"):
        return {"reply": "（还没有内容，先描述你的行动或掷骰吧。）", "idx": None}
    if len(session["recent"]) > SUMMARY_TRIGGER:
        summarize(cfg)
    msgs = get_messages()
    reply = call_llm(cfg, msgs)
    reply = clean_reply(reply)
    session["recent"].append({"role": "assistant", "content": reply})
    save_session()
    idx = len(session["recent"]) - 1
    try:
        threading.Thread(target=update_progress_auto, args=(dict(cfg),), daemon=True).start()
    except Exception:
        pass
    return {"reply": reply, "idx": idx}

def kp_reroll(cfg):
    recent = session.get("recent", [])
    removed = False
    for i in range(len(recent) - 1, -1, -1):
        if recent[i].get("role") == "assistant":
            recent.pop(i)
            removed = True
            break
    if not removed:
        return {"reply": "（还没有KP的回复可以重roll。）", "idx": None}
    msgs = get_messages()
    reply = call_llm(cfg, msgs)
    reply = clean_reply(reply)
    session["recent"].append({"role": "assistant", "content": reply})
    save_session()
    return {"reply": reply, "idx": len(session["recent"]) - 1}

def edit_message(index, text):
    try:
        i = int(index)
    except Exception:
        return {"ok": False, "error": "索引错误"}
    recent = session.get("recent", [])
    if i < 0 or i >= len(recent):
        return {"ok": False, "error": "消息不存在"}
    if text is None:
        return {"ok": False, "error": "内容为空"}
    recent[i]["content"] = text
    save_session()
    return {"ok": True}

def delete_message(index):
    try:
        i = int(index)
    except Exception:
        return {"ok": False, "error": "索引错误"}
    recent = session.get("recent", [])
    if i < 0 or i >= len(recent):
        return {"ok": False, "error": "消息不存在"}
    recent.pop(i)
    save_session()
    return {"ok": True}

MANIFEST_JSON = {
    "name": "CoC 跑团助手", "short_name": "CoC跑团",
    "start_url": "/", "display": "standalone",
    "background_color": "#ffffff", "theme_color": "#ffffff",
    "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}],
}
SW_JS = "self.addEventListener('install',e=>self.skipWaiting());self.addEventListener('activate',e=>self.clients.claim());self.addEventListener('fetch',e=>{});"
ICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            '<rect width="512" height="512" rx="112" fill="#111111"/>'
            '<text x="256" y="356" font-size="300" text-anchor="middle" fill="#ffffff" font-family="Helvetica,Arial,sans-serif" font-weight="700">C</text></svg>')

# ================= 前端 =================
HTML_PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="theme-color" content="#ffffff">
<link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/icon.svg">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="CoC跑团">
<title>CoC AI 跑团助手 v32</title>
<style>
  :root{
    --bg:#ffffff; --panel:#ffffff; --soft:#f6f6f6; --line:#ececec; --text:#111111; --dim:#8e8e8e;
    --accent:#111111; --on-accent:#ffffff;
    --user-bubble:#111111; --user-text:#ffffff; --kp-bubble:#f4f4f4; --kp-text:#111111;
    --partner-bubble:#ffffff; --partner-text:#111111;
    --font-size:15px; --font-family:"Microsoft YaHei",system-ui,sans-serif; --line-height:1.75;
    --bubble-radius:16px; --bubble-opacity:1; --msg-width:86%; --msg-gap:12px;
    --ins:linear-gradient(45deg,#f09433,#e6683c,#dc2743,#cc2366,#bc1888);
  }
  *{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
  svg{fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
  input[type=range]{display:none}
  body{background:var(--bg);color:var(--text);font-family:var(--font-family);height:100vh;height:100dvh;overflow:hidden;font-size:var(--font-size);-webkit-font-smoothing:antialiased;background-size:cover;background-position:center;background-attachment:fixed}
  #bgDim{position:fixed;inset:0;pointer-events:none;z-index:0}
  #app{display:flex;height:100vh;height:100dvh;position:relative;z-index:1;overflow:hidden}
  #sidebar{width:212px;flex-shrink:0;background:var(--panel);border-right:1px solid var(--line);display:flex;flex-direction:column;padding:22px 12px 14px}
  .side-logo{display:flex;align-items:center;gap:9px;padding:0 10px 22px;font-size:16px;font-weight:700;letter-spacing:.4px}
  .side-logo .dot{width:20px;height:20px;border-radius:7px;background:var(--accent);color:#fff;font-size:11px;display:flex;align-items:center;justify-content:center;font-weight:800;flex-shrink:0}
  body.skin-ins .side-logo .dot{background-image:var(--ins)}
  .side-nav{flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:2px}
  .side-nav button{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:none;border:none;color:#6f6f6f;padding:10px 12px;border-radius:10px;font-size:14px;cursor:pointer;font-family:inherit;transition:background .15s,color .15s}
  .side-nav button:hover{background:var(--soft);color:var(--text)}
  .side-nav button.active{background:var(--soft);color:var(--text);font-weight:600}
  .side-nav button svg{width:17px;height:17px;flex-shrink:0}
  .side-bottom{border-top:1px solid var(--line);padding-top:12px;margin-top:8px}
  .side-bottom button{width:100%;background:none;border:1px solid var(--line);color:var(--dim);padding:9px;border-radius:10px;font-size:13px;cursor:pointer;font-family:inherit}
  .side-bottom button:hover{color:var(--text);border-color:#d6d6d6}
  #main{flex:1;display:flex;flex-direction:column;min-width:0;background:var(--bg);overflow:hidden}
  header{height:54px;flex-shrink:0;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:0 18px;border-bottom:1px solid var(--line);background:var(--panel)}
  .brand{display:flex;align-items:center;gap:10px;min-width:0}
  .brand h1{font-size:15px;font-weight:700;letter-spacing:.6px;white-space:nowrap}
  .brand .team{font-size:12px;color:var(--dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:40vw}
  .mobmenu{display:none;width:34px;height:34px;border-radius:50%;border:1px solid var(--line);background:var(--panel);color:#555;align-items:center;justify-content:center;cursor:pointer;flex-shrink:0}
  .mobmenu svg{width:18px;height:18px}
  .hdbtns button{width:34px;height:34px;border-radius:50%;border:1px solid var(--line);background:var(--panel);color:#555;display:flex;align-items:center;justify-content:center;cursor:pointer}
  .hdbtns button:hover{background:var(--soft)}
  .hdbtns svg{width:17px;height:17px}
  #setup{display:none;padding:16px 18px;border-bottom:1px solid var(--line);background:var(--soft);max-height:66vh;overflow-y:auto}
  #setup label{display:block;font-size:11px;color:var(--dim);margin:10px 0 5px;letter-spacing:.3px}
  #setup input,#setup select{width:100%;max-width:520px;background:var(--panel);border:1px solid var(--line);color:var(--text);padding:9px 12px;border-radius:10px;font-size:13px;font-family:inherit;outline:none}
  #setup .rowbtn{display:flex;gap:8px;max-width:520px}
  #setup .rowbtn input{flex:1}
  #setup button.save{background:var(--accent);color:#fff;border:none;padding:9px 20px;border-radius:20px;font-size:13px;cursor:pointer}
  #setup .mini{background:var(--panel);color:#555;border:1px solid var(--line);padding:9px 14px;border-radius:20px;font-size:13px;cursor:pointer;font-family:inherit;white-space:nowrap}
  #setup .mini:hover{background:var(--soft)}
  #setup .btnrow{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap;align-items:center}
  .connstatus{font-size:12px;line-height:1.6}
  .connstatus.ok{color:#1e8e3e}
  .connstatus.err{color:#c0392b}
  #setup .tip{margin-top:12px;font-size:11px;color:var(--dim);line-height:1.8}
  #chatView{flex:1;display:flex;flex-direction:column;min-height:0}
  #chat{flex:1;overflow-y:auto;padding:20px 18px 10px;display:flex;flex-direction:column;gap:var(--msg-gap)}
  #chat::-webkit-scrollbar{width:5px}
  #chat::-webkit-scrollbar-thumb{background:#dedede;border-radius:3px}
  .msg-row{display:flex;align-items:flex-end;gap:6px}
  .msg-row.user{flex-direction:row-reverse;align-self:flex-end;max-width:var(--msg-width)}
  .msg-row.kp,.msg-row.partner{align-self:flex-start;max-width:var(--msg-width)}
  .msg{padding:10px 14px;border-radius:var(--bubble-radius);line-height:var(--line-height);font-size:var(--font-size);white-space:pre-wrap;word-break:break-word;opacity:var(--bubble-opacity)}
  .msg.user{background:var(--user-bubble);color:var(--user-text);border-bottom-right-radius:4px}
  .msg.kp{background:var(--kp-bubble);color:var(--kp-text);border-bottom-left-radius:4px}
  .msg.partner{background:var(--partner-bubble);color:var(--partner-text);border:1px solid var(--line);border-bottom-left-radius:4px}
  .msg.sys{align-self:center;color:var(--dim);font-size:11px;background:none;padding:2px 0;text-align:center;opacity:1}
  .msg.typing{align-self:flex-start;color:var(--dim);font-size:12px;background:none;padding:2px;opacity:1}
  footer{flex-shrink:0;padding:10px 16px calc(12px + env(safe-area-inset-bottom));border-top:1px solid var(--line);background:var(--panel)}
  #inputRow{display:flex;gap:8px;align-items:center}
  #input{flex:1;min-width:0;background:var(--soft);border:1px solid transparent;color:var(--text);padding:11px 16px;border-radius:22px;font-size:15px;resize:none;height:44px;max-height:120px;line-height:1.5;font-family:inherit;outline:none;transition:background .15s,border-color .15s}
  #input:focus{background:var(--panel);border-color:var(--line)}
  .ibtn{width:40px;height:40px;flex-shrink:0;background:var(--panel);color:#666;border:1px solid var(--line);border-radius:50%;display:flex;align-items:center;justify-content:center;cursor:pointer;transition:background .15s}
  .ibtn:hover{background:var(--soft)}
  .ibtn svg{width:18px;height:18px}
  #btnPlus{display:none}
  #btnKpReply{width:44px;height:44px;flex-shrink:0;border:none;border-radius:50%;background:var(--accent);color:#fff;display:flex;align-items:center;justify-content:center;cursor:pointer}
  #btnKpReply svg{width:16px;height:16px;margin-left:2px}
  body.skin-ins #btnKpReply{background-image:var(--ins)}
  #help{font-size:10px;color:#b5b5b5;margin-top:8px;text-align:center;letter-spacing:.2px}
  #charView,#partnerView,#moduleView,#saveView,#appearanceView,#boardView,#kppersonaView,#memoryView,#tutorialView{flex:1;display:none;overflow-y:auto;overflow-x:hidden;padding:20px;min-width:0}
  #charView{padding:0}
  .char-wrap{display:flex;height:100%;min-width:0}
  .char-side{width:192px;flex-shrink:0;border-right:1px solid var(--line);padding:20px 12px 20px 18px;overflow-y:auto}
  .char-side h3{font-size:11px;color:var(--dim);letter-spacing:.6px;margin-bottom:10px}
  .char-item{padding:9px 12px;border-radius:10px;margin-bottom:3px;cursor:pointer;font-size:13px;color:#666;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .char-item:hover{background:var(--soft)}
  .char-item.current{background:var(--soft);color:var(--text);font-weight:600}
  .char-side button{width:100%;background:none;border:1px dashed #dcdcdc;color:var(--dim);padding:9px;border-radius:10px;cursor:pointer;margin-top:6px;font-size:13px;font-family:inherit}
  .char-side button:hover{color:var(--text);border-color:#c4c4c4}
  .char-main{flex:1;overflow-y:auto;overflow-x:hidden;padding:20px 22px 30px;min-width:0}
  .char-panel{display:none}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:12px}
  .card h2{font-size:13px;font-weight:700;letter-spacing:.5px;color:var(--text);margin-bottom:12px}
  .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
  .grid2{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
  .field label{display:block;font-size:10px;color:var(--dim);margin-bottom:4px;letter-spacing:.3px}
  .field input,.field select,.field textarea{width:100%;background:var(--soft);border:1px solid transparent;color:var(--text);padding:8px 10px;border-radius:9px;font-size:13px;font-family:inherit;outline:none}
  .field input:focus,.field select:focus,.field textarea:focus{background:var(--panel);border-color:var(--line)}
  .field textarea{min-height:56px;resize:vertical}
  .derived{display:flex;gap:8px;flex-wrap:wrap}
  .derived .dv{background:var(--soft);border-radius:10px;padding:8px 12px;font-size:12px;color:#666}
  .derived .dv b{color:var(--text)}
  .stepper{display:flex;align-items:center;gap:4px}
  .stepper input{flex:1;text-align:center}
  .step{width:26px;height:26px;background:var(--soft);border:none;color:#777;border-radius:8px;cursor:pointer;font-size:14px;line-height:1;flex-shrink:0}
  .step:hover{background:#ececec;color:#111}
  .skillgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
  .skillrow{display:flex;align-items:center;gap:3px;font-size:12px;border:1px solid var(--line);border-radius:9px;padding:3px 5px}
  .skillrow.occ{border-color:#111}
  body.skin-ins .skillrow.occ{border-color:#dc2743}
  .skillrow .sn{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#555}
  .skillrow .st{color:var(--accent)}
  .skillrow input{width:36px;background:var(--soft);border:none;color:var(--text);padding:2px;border-radius:6px;text-align:center;font-size:12px;outline:none}
  .wrow{display:flex;gap:6px;margin-bottom:6px}
  .wrow input{flex:1;background:var(--soft);border:1px solid transparent;color:var(--text);padding:7px 9px;border-radius:9px;font-size:12px;outline:none}
  .wrow button{background:none;border:1px solid var(--line);color:#999;border-radius:9px;padding:0 10px;cursor:pointer}
  .savebar{position:sticky;bottom:0;background:var(--panel);border-top:1px solid var(--line);padding:10px 0 4px;display:flex;gap:8px;margin-top:4px}
  .savebar button{padding:9px 18px;border-radius:20px;cursor:pointer;font-size:13px;font-family:inherit}
  .btnSaveChar{background:var(--accent);color:#fff;border:none}
  body.skin-ins .btnSaveChar{background-image:var(--ins);border:none}
  .btnDelChar{background:none;color:#c0392b;border:1px solid #f0d8d8}
  .btnSetCur{background:none;color:#444;border:1px solid var(--line)}
  .pointbar{background:var(--soft);border-radius:12px;padding:10px 12px;margin-bottom:10px;font-size:12px;line-height:2;color:#666}
  .pointbar b{color:var(--text)}
  .pointbar .lbl{color:var(--dim)}
  .save-panel,.module-panel{max-width:720px;margin:0 auto;width:100%;min-width:0}
  .save-panel h2,.module-panel h2{font-size:14px;font-weight:700;letter-spacing:.5px;margin-bottom:14px}
  .save-actions{display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap;align-items:center}
  .save-actions input{flex:1;min-width:150px;background:var(--soft);border:1px solid transparent;color:var(--text);padding:10px 14px;border-radius:12px;font-size:13px;outline:none}
  .save-actions button,.save-actions label.sec{background:var(--accent);color:#fff;border:none;padding:10px 16px;border-radius:20px;cursor:pointer;white-space:nowrap;font-size:13px;line-height:1.2;display:inline-flex;align-items:center;font-family:inherit;justify-content:center}
  .save-actions button.sec,.save-actions label.sec{background:none;color:#555;border:1px solid var(--line);border-radius:20px}
  .save-item{display:flex;align-items:center;gap:8px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:13px;margin-bottom:8px;flex-wrap:wrap}
  .save-item.cur{border-color:#111}
  body.skin-ins .save-item.cur{border-color:#dc2743}
  .save-item .info{flex:1;min-width:180px}
  .save-item .info b{font-size:14px}
  .save-item .info span{color:var(--dim);font-size:11px;margin-left:8px}
  .save-item .mod{display:block;color:var(--dim);font-size:11px;margin-top:4px}
  .save-item button{background:none;border:1px solid var(--line);color:#555;padding:6px 12px;border-radius:16px;cursor:pointer;font-size:12px;font-family:inherit}
  .save-item button.del{color:#c0392b;border-color:#f0d8d8}
  .save-item button:disabled{opacity:.45;cursor:default}
  .module-step{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:12px;min-width:0}
  .module-step>label{display:block;font-size:11px;color:var(--dim);margin:8px 0 5px;letter-spacing:.3px}
  .module-step>label:first-child{margin-top:0}
  .module-step textarea{width:100%;background:var(--soft);border:1px solid transparent;color:var(--text);padding:11px 13px;border-radius:12px;font-size:13px;resize:vertical;outline:none;font-family:inherit;line-height:1.7;height:130px}
  .module-step select{width:100%;background:var(--soft);border:1px solid transparent;color:var(--text);padding:9px 12px;border-radius:10px;font-size:13px;outline:none;font-family:inherit}
  .module-step button{background:var(--accent);color:#fff;border:none;padding:9px 18px;border-radius:20px;cursor:pointer;font-size:13px;font-family:inherit;margin-top:12px}
  body.skin-ins .module-step>button{background-image:var(--ins)}
  .module-step .mini2{background:none;border:1px solid var(--line);color:#555;padding:8px 14px;border-radius:16px;cursor:pointer;font-size:12px;font-family:inherit;margin:0}
  .module-step .mini2:hover{background:var(--soft)}
  #moduleNotes,#moduleProgress{margin-top:10px;white-space:pre-wrap;font-size:13px;line-height:1.8;background:var(--soft);border-radius:12px;padding:12px 14px;min-height:60px;max-height:420px;overflow-y:auto;word-break:break-word}
  .prepstatus{font-size:12px;color:var(--dim);margin-top:10px;line-height:1.7;min-height:18px}
  .importrow{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
  .importstatus{font-size:11px;color:var(--dim);line-height:1.6}
  #partnerSaveBtn,#btnSaveKpPersona{background:var(--accent);color:#fff;border:none;padding:10px 20px;border-radius:20px;cursor:pointer;font-size:13px;font-family:inherit}
  body.skin-ins #partnerSaveBtn,body.skin-ins #btnSaveKpPersona{background-image:var(--ins)}
  .btn-secondary{background:none;color:#555;border:1px solid var(--line);padding:10px 18px;border-radius:20px;cursor:pointer;font-size:13px;margin-top:10px;font-family:inherit}
  .setrow{display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--line);font-size:13px}
  .setrow:last-child{border-bottom:none}
  .setrow .sl{color:#555}
  .setrow .stepper{display:flex;align-items:center;gap:8px}
  .setrow .stepper button{width:30px;height:28px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:#555;cursor:pointer;font-size:14px;margin:0}
  .setrow .stepper .val{min-width:56px;text-align:center;font-weight:600;color:var(--text)}
  .skins{display:grid;grid-template-columns:1fr 1fr;gap:10px}
  .skin-card{border:1px solid var(--line);border-radius:14px;padding:14px;cursor:pointer;background:var(--panel);transition:border-color .15s}
  .skin-card:hover{border-color:#d0d0d0}
  .skin-card.sel{border-color:#111;box-shadow:inset 0 0 0 1px #111}
  body.skin-ins .skin-card.sel{border-color:#dc2743;box-shadow:inset 0 0 0 1px #dc2743}
  .skin-name{font-size:13px;font-weight:600}
  .skin-desc{font-size:11px;color:var(--dim);margin-top:4px;line-height:1.6}
  .tabs{display:flex;gap:8px;margin-bottom:12px}
  .tabs .tab{flex:1;padding:10px;border-radius:12px;border:1px solid var(--line);background:var(--panel);color:#666;font-size:13px;cursor:pointer;font-family:inherit}
  .tabs .tab.active{background:var(--soft);color:var(--text);border-color:#111;font-weight:600}
  body.skin-ins .tabs .tab.active{border-color:#dc2743}
  .board-item{display:flex;align-items:center;gap:6px;padding:7px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:6px;background:var(--panel);font-size:13px}
  .board-item span{flex:1;word-break:break-word}
  .board-item button{background:none;color:#888;border:1px solid var(--line);border-radius:7px;padding:2px 8px;cursor:pointer}
  .board-item button.del{color:#c0392b;border-color:#f0d8d8}
  .board-add{display:flex;gap:6px}
  .board-add input{flex:1;background:var(--soft);border:1px solid transparent;color:var(--text);padding:8px 12px;border-radius:10px;font-size:13px;outline:none}
  .board-add button{background:var(--accent);color:#fff;border:none;border-radius:10px;padding:0 14px;cursor:pointer;font-size:15px}
  .tut h3{font-size:13px;font-weight:700;margin-bottom:8px;color:var(--text)}
  .tut p{font-size:13px;line-height:1.9;color:#444;margin-bottom:6px}
  .tut .note{font-size:11px;color:var(--dim)}
  .tuttable{width:100%;border-collapse:collapse;font-size:12px;margin:6px 0 4px}
  .tuttable td{border-bottom:1px solid var(--line);padding:7px 6px;vertical-align:top;line-height:1.7}
  .tuttable td:first-child{width:118px;color:var(--text);white-space:nowrap}
  .tut code{background:var(--soft);padding:1px 6px;border-radius:5px;font-size:12px;color:#333}
  #msgMenu{position:fixed;z-index:300;display:none;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:0 10px 34px rgba(0,0,0,.16);padding:6px;min-width:158px}
  #msgMenu button{display:block;width:100%;text-align:left;background:none;border:none;padding:10px 14px;font-size:13px;border-radius:9px;color:var(--text);cursor:pointer;font-family:inherit}
  #msgMenu button:hover{background:var(--soft)}
  #msgMenu button.danger{color:#c0392b}
  #statusModal{display:none;position:fixed;inset:0;background:rgba(0,0,0,.4);z-index:200;overflow-y:auto;padding:20px}
  .status-box{max-width:520px;margin:0 auto;background:var(--panel);border-radius:18px;padding:18px;border:1px solid var(--line)}
  .status-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}
  .status-head h2{font-size:15px;font-weight:700}
  .closebtn{width:30px;height:30px;border-radius:50%;border:1px solid var(--line);background:var(--panel);color:#666;cursor:pointer;font-size:12px}
  .status-sec{border-top:1px solid var(--line);padding-top:14px;margin-top:14px}
  .status-sec:first-of-type{border-top:none;padding-top:0;margin-top:0}
  .status-sec h3{font-size:12px;font-weight:600;color:var(--dim);letter-spacing:.5px;margin-bottom:10px}
  .statrow{display:flex;align-items:center;gap:8px;padding:7px 0;font-size:13px}
  .statrow .sl{width:70px;color:#666}
  .statrow .sv{flex:1;font-weight:600}
  .statrow .sb{display:flex;gap:4px}
  .statrow .sb button{min-width:30px;height:26px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:#555;font-size:12px;cursor:pointer;font-family:inherit}
  .statrow .sb button:hover{background:var(--soft)}
  .dimtxt{color:var(--dim);font-size:12px}
  .roundtag{color:var(--text);font-weight:400;margin-left:6px}
  .nowline{font-size:12px;color:var(--dim);margin-bottom:8px}
  .cpart{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:8px;background:var(--panel)}
  .cpart.cur{border-color:#111;background:var(--soft)}
  body.skin-ins .cpart.cur{border-color:#dc2743}
  .cpart .crow{display:flex;align-items:center;gap:6px}
  .cpart .cname{flex:1;font-size:13px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
  .cpart .cbtn{display:flex;gap:4px;flex-shrink:0}
  .cpart .cbtn button{background:none;border:1px solid var(--line);color:#666;border-radius:7px;padding:3px 8px;cursor:pointer;font-size:11px;font-family:inherit}
  .cpart .cbtn button.del{color:#c0392b;border-color:#f0d8d8}
  .cpart .cmeta{display:flex;gap:14px;margin-top:6px;font-size:12px;color:var(--dim)}
  .cpart .cmeta b{color:var(--text);font-weight:600}
  .combat-ctrl{display:flex;gap:6px;margin:10px 0;flex-wrap:wrap}
  .combat-ctrl button{flex:1;min-width:70px;padding:9px;border-radius:10px;cursor:pointer;border:1px solid var(--line);background:var(--panel);color:var(--text);font-size:12px;font-family:inherit}
  .combat-ctrl button.primary{background:var(--accent);color:#fff;border-color:transparent}
  .combat-ctrl button.danger{color:#c0392b;border-color:#f0d8d8}
  .combat-add{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:6px}
  .combat-add input{width:100%;background:var(--soft);border:1px solid transparent;color:var(--text);padding:9px 10px;border-radius:9px;font-size:12px;outline:none}
  .combat-add input:first-child{grid-column:span 2}
  #drawerMask{display:none;position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:150}
  #drawer{position:fixed;top:0;left:0;bottom:0;width:250px;background:var(--panel);border-right:1px solid var(--line);z-index:160;transform:translateX(-100%);transition:transform .22s;padding:22px 14px;overflow-y:auto}
  #drawer.open{transform:translateX(0)}
  #drawer h3{font-size:11px;color:var(--dim);letter-spacing:.6px;margin:0 8px 14px}
  #drawer button{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:none;border:none;color:#5f5f5f;padding:12px;border-radius:10px;cursor:pointer;font-size:14px;margin-bottom:2px;font-family:inherit}
  #drawer button:hover{background:var(--soft);color:var(--text)}
  #drawer button.active{background:var(--soft);color:var(--text);font-weight:600}
  #drawer button svg{width:17px;height:17px}
  #drawer button.danger{color:#c0392b;margin-top:12px;border-top:1px solid var(--line);border-radius:0;padding-top:18px}
  .drawer-sep{height:1px;background:var(--line);margin:8px 8px}
  @media (max-width:760px){
    #sidebar{display:none}
    .mobmenu{display:flex}
    #btnPlus{display:flex}
    #btnStatus{display:none}
    .char-wrap{flex-direction:column}
    .char-side{width:100%;border-right:none;border-bottom:1px solid var(--line);max-height:150px;padding:14px 14px 10px}
    .char-main{padding:14px 14px 24px}
    .skillgrid{grid-template-columns:repeat(2,1fr)}
    .grid{grid-template-columns:repeat(2,1fr)}
    #charView,#partnerView,#moduleView,#saveView,#appearanceView,#boardView,#kppersonaView,#memoryView,#tutorialView{padding:14px}
    header{padding:0 12px;height:50px}
    .brand h1{font-size:14px}
    #chat{padding:16px 14px 8px}
    footer{padding:8px 10px calc(8px + env(safe-area-inset-bottom))}
    #input{height:40px;padding:9px 14px;font-size:15px}
    .ibtn{width:36px;height:36px}
    .ibtn svg{width:17px;height:17px}
    #btnKpReply{width:40px;height:40px}
    #inputRow{gap:6px}
    #help{font-size:9px;margin-top:6px}
    .setrow{padding:9px 0}
    .tuttable td:first-child{width:100px}
  }
</style>
</head>
<body>
<div id="bgDim"></div>
<div id="app">
  <aside id="sidebar">
    <div class="side-logo"><span class="dot">C</span><span>CoC 跑团</span></div>
    <nav class="side-nav">
      <button data-nav="Chat" class="active"><svg viewBox="0 0 24 24"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9 9 0 0 1-3.8-.8L3 21l1.9-5.2A8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/></svg>跑团</button>
      <button data-nav="Char"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/></svg>角色卡</button>
      <button data-nav="Board"><svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M3.5 10h17M10 10v9.5"/></svg>调查板</button>
      <button data-nav="Memory"><svg viewBox="0 0 24 24"><path d="M12 3.5a6.5 6.5 0 0 1 6.5 6.5c0 2.4-1.3 3.6-2 4.4V19h-9v-4.6c-.7-.8-2-2-2-4.4A6.5 6.5 0 0 1 12 3.5z"/><path d="M9.5 21.5h5"/></svg>记忆</button>
      <button data-nav="Module"><svg viewBox="0 0 24 24"><path d="M5 4.5A1.5 1.5 0 0 1 6.5 3H19v18H6.5A1.5 1.5 0 0 1 5 19.5z"/><path d="M9 3v18"/></svg>模组</button>
      <button data-nav="KpPersona"><svg viewBox="0 0 24 24"><rect x="3.5" y="6.5" width="17" height="12" rx="2.5"/><path d="M3.5 10.5h17M7.5 6.5l1.6 4M12 6.5l1.6 4M16.5 6.5l1.6 4"/></svg>KP人设</button>
      <button data-nav="Partner"><svg viewBox="0 0 24 24"><circle cx="9" cy="8.5" r="3"/><path d="M3 19.5a6 6 0 0 1 12 0"/><path d="M18.5 8v5M16 10.5h5"/></svg>伙伴</button>
      <button data-nav="Save"><svg viewBox="0 0 24 24"><path d="M4 7.5A2 2 0 0 1 6 5.5h3.6l1.8 2H18a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/></svg>存档 / 团</button>
      <button data-nav="Appearance"><svg viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="8" cy="17" r="2"/></svg>外观</button>
      <button data-nav="Tutorial"><svg viewBox="0 0 24 24"><path d="M12 6.5C10.5 5 8.5 4.5 6 4.5v13c2.5 0 4.5.5 6 2 1.5-1.5 3.5-2 6-2v-13c-2.5 0-4.5.5-6 2z"/><path d="M12 6.5v13"/></svg>新手教程</button>
    </nav>
    <div class="side-bottom"><button id="btnResetSide">新开一团</button></div>
  </aside>

  <div id="main">
    <header>
      <div class="brand">
        <button class="mobmenu" id="btnMobileMenu" title="菜单"><svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button>
        <h1>CoC 跑团助手</h1><span class="team" id="curTeam"></span>
      </div>
      <div class="hdbtns"><button id="btnSetup" title="设置"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3.2"/><path d="M19.2 14.6a1.5 1.5 0 0 0 .3 1.6l.1.1a1.9 1.9 0 1 1-2.7 2.7l-.1-.1a1.5 1.5 0 0 0-2.5 1v.2a1.9 1.9 0 1 1-3.8 0v-.1a1.5 1.5 0 0 0-2.5-1.1l-.1.1a1.9 1.9 0 1 1-2.7-2.7l.1-.1a1.5 1.5 0 0 0-1-2.5H4.2a1.9 1.9 0 1 1 0-3.8h.1a1.5 1.5 0 0 0 1.1-2.5l-.1-.1a1.9 1.9 0 1 1 2.7-2.7l.1.1a1.5 1.5 0 0 0 2.5-1V4.2a1.9 1.9 0 1 1 3.8 0v.1a1.5 1.5 0 0 0 2.5 1.1l.1-.1a1.9 1.9 0 1 1 2.7 2.7l-.1.1a1.5 1.5 0 0 0 1 2.5h.2a1.9 1.9 0 1 1 0 3.8h-.1a1.5 1.5 0 0 0-1.4 1.1z"/></svg></button></div>
    </header>

    <div id="setup">
      <label>服务商（选一个会自动填地址）</label>
      <select id="cfgProvider">
        <option value="">— 自定义 / 手动填写 —</option>
        <option value="https://api.deepseek.com">DeepSeek</option>
        <option value="https://api.openai.com/v1">OpenAI</option>
        <option value="https://api.moonshot.cn/v1">Moonshot 月之暗面</option>
        <option value="https://open.bigmodel.cn/api/paas/v4">智谱 GLM</option>
        <option value="https://dashscope.aliyuncs.com/compatible-mode/v1">阿里通义千问</option>
        <option value="https://api.siliconflow.cn/v1">硅基流动</option>
      </select>
      <label>接口地址 base_url</label>
      <input id="cfgUrl" placeholder="例如 https://api.deepseek.com">
      <label>密钥 API key</label>
      <input id="cfgKey" type="password" placeholder="粘贴你的 key">
      <label>模型名 model</label>
      <div class="rowbtn">
        <input id="cfgModel" list="modelList" placeholder="点右侧「拉取模型」后可以选，也可以手动输入">
        <button type="button" class="mini" id="btnFetchModels">拉取模型</button>
      </div>
      <datalist id="modelList"></datalist>
      <div class="btnrow">
        <button class="save" id="btnSaveCfg">保存</button>
        <button type="button" class="mini" id="btnTestConn">测试连接</button>
        <span id="connStatus" class="connstatus"></span>
      </div>
      <div class="tip">接口地址结尾有没有 /v1 都行，代码会自己拼。<br>DeepSeek：地址 https://api.deepseek.com，模型 deepseek-chat<br>OpenAI：地址 https://api.openai.com/v1，模型 gpt-4o-mini 等<br>从「拉取模型」拿不到列表时，直接手打模型名，再用「测试连接」验证。</div>
    </div>

    <div id="chatView">
      <div id="chat"></div>
      <footer>
        <div id="inputRow">
          <button id="btnPlus" class="ibtn" title="更多功能"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button>
          <button id="btnPartner" class="ibtn" title="让伙伴发言"><svg viewBox="0 0 24 24"><circle cx="9" cy="8.5" r="3"/><path d="M3 19.5a6 6 0 0 1 12 0"/><path d="M18.5 8v5M16 10.5h5"/></svg></button>
          <button id="btnStatus" class="ibtn" title="状态 / 战斗"><svg viewBox="0 0 24 24"><path d="M12 3l7.5 3v6c0 4.6-3.2 7.5-7.5 8.6C7.7 19.5 4.5 16.6 4.5 12V6z"/></svg></button>
          <textarea id="input" rows="1"></textarea>
          <button id="btnKpReply" title="让 KP 回复"><svg viewBox="0 0 24 24"><path d="M7 4.5v15l13-7.5z" fill="currentColor" stroke="none"/></svg></button>
        </div>
        <div id="help">Enter 发送 · Shift+Enter 换行 · 长按消息可编辑 / 删除 / 记入调查板</div>
      </footer>
    </div>

    <div id="charView">
      <div class="char-wrap">
        <div class="char-side"><h3>角色卡</h3><div id="charList"></div><button id="btnNewChar">＋ 新建角色卡</button></div>
        <div class="char-main" id="charMain"></div>
      </div>
    </div>

    <div id="boardView">
      <div class="module-panel">
        <h2>调查板 · 仅你自己可见</h2>
        <p style="font-size:11px;color:var(--dim);line-height:1.8;margin-bottom:12px">这里只是你自己的调查笔记，不会发送给 KP，也不会影响 KP 的判断。</p>
        <div class="module-step"><label>已知线索</label><div class="board-list" data-type="clues"></div><div class="board-add"><input data-add="clues" placeholder="添加线索..."><button data-addbtn="clues">＋</button></div></div>
        <div class="module-step"><label>认识的 NPC</label><div class="board-list" data-type="npcs"></div><div class="board-add"><input data-add="npcs" placeholder="添加 NPC..."><button data-addbtn="npcs">＋</button></div></div>
        <div class="module-step"><label>当前目标</label><div class="board-list" data-type="goals"></div><div class="board-add"><input data-add="goals" placeholder="添加目标..."><button data-addbtn="goals">＋</button></div></div>
        <div class="module-step"><label>已知地点</label><div class="board-list" data-type="places"></div><div class="board-add"><input data-add="places" placeholder="添加地点..."><button data-addbtn="places">＋</button></div></div>
      </div>
    </div>

    <div id="memoryView">
      <div class="module-panel">
        <h2>记忆 · 双视角（两份都会交给 KP）</h2>
        <div class="tabs">
          <button class="tab active" data-tab="pl">玩家已知情报（无剧透）</button>
          <button class="tab" data-tab="kp">KP 秘密记忆（含剧透）</button>
        </div>
        <div class="module-step" id="memPlBox">
          <label>给 KP 看的「玩家已知情报」</label>
          <p style="font-size:11px;color:var(--dim);line-height:1.8;margin-bottom:8px">写玩家目前已经知道的事。KP 会据此避免重复告知，也不会误以为玩家知道更多。这一页你随时可以看，没有剧透。</p>
          <textarea id="memPl" style="height:220px" placeholder="例如：已经见过法医、拿到一把生锈的钥匙、听说码头最近有人失踪..."></textarea>
          <button id="btnSaveMemPl">保存</button>
        </div>
        <div class="module-step" id="memKpBox" style="display:none">
          <label>给 KP 看的「秘密记忆」</label>
          <p style="font-size:11px;color:var(--dim);line-height:1.8;margin-bottom:8px">写模组真相、幕后、伏笔、NPC 真实身份。KP 每次回复都会看到，但不会直接告诉玩家。</p>
          <textarea id="memKp" style="height:220px" placeholder="例如：管家其实是邪教成员，地下室藏着仪式书；第三晚会有怪物出现..."></textarea>
          <button id="btnSaveMemKp">保存</button>
        </div>
      </div>
    </div>

    <div id="moduleView">
      <div class="module-panel">
        <h2>模组与备团 · <span id="moduleTeam" style="color:var(--dim);font-size:12px;font-weight:400"></span></h2>
        <div class="module-step">
          <label>① 模组全文（当前存档专属）</label>
          <div class="importrow">
            <button type="button" class="mini2" id="btnImportFile">导入文件（txt / md / pdf）</button>
            <span class="importstatus" id="importStatus">支持直接选本地文件，PDF 会自动提取文字</span>
          </div>
          <input type="file" id="moduleFile" accept=".txt,.md,.markdown,.pdf,text/plain,application/pdf" style="display:none">
          <textarea id="moduleText" placeholder="粘贴模组文本，或点上面的按钮导入文件..." style="height:180px"></textarea>
          <button id="btnSaveModule">保存模组</button>
        </div>
        <div class="module-step">
          <label>② 生成 KP 带团手册（长模组会分段处理，可以中途停止）</label>
          <button id="btnPrepareModule">生成带团手册</button>
          <div class="prepstatus" id="prepareStatus"></div>
          <div id="moduleNotes">（还没有带团手册）</div>
        </div>
        <div class="module-step">
          <label>③ 当前进度 · 由 KP 自己维护</label>
          <p style="font-size:11px;color:var(--dim);line-height:1.8;margin-bottom:8px">每轮回复后 KP 会在后台自动更新这段进度，你不用手动写。它只会给 KP 看，用来避免跳步、倒退或重复剧情。</p>
          <div id="moduleProgress">（还没有进度记录。生成带团手册、正式开始跑团后，KP 会自动记录。）</div>
          <button id="btnRefreshProgress">让 KP 现在更新一次</button>
        </div>
      </div>
    </div>

    <div id="kppersonaView">
      <div class="module-panel">
        <h2>KP 人设 / 叙事风格 · 全局所有团共用</h2>
        <div class="module-step"><label>设定 KP 的性格、说话风格、带团习惯，会注入给 KP。</label><textarea id="kpPersonaText" style="height:180px" placeholder="例如：你是一位阴郁、话少的老派KP，偏爱寒冷潮湿的环境描写，用缓慢的节奏营造不安..."></textarea><button id="btnSaveKpPersona">保存 KP 人设</button></div>
      </div>
    </div>

    <div id="partnerView">
      <div class="module-panel">
        <h2>AI 伙伴</h2>
        <div class="module-step"><label>是否启用 AI 伙伴</label><select id="partnerEnabled"><option value="0">关闭</option><option value="1">开启</option></select><label>伙伴使用哪张角色卡</label><select id="partnerChar"></select><label>伙伴人设（可选）</label><textarea id="partnerPersona" placeholder="例如：谨慎胆小的图书馆管理员..."></textarea></div>
        <button id="partnerSaveBtn">保存伙伴设置</button>
      </div>
    </div>

    <div id="saveView">
      <div class="save-panel">
        <h2>存档 / 团 · 每个存档独立记忆与模组</h2>
        <div class="save-actions">
          <input id="saveName" placeholder="新存档名称（如：无尽食欲）">
          <button id="btnSaveNew">＋ 新建存档</button>
          <button id="btnExport" class="sec">导出记录</button>
          <button id="btnBackup" class="sec">导出全部备份</button>
          <label class="sec">导入备份<input id="btnRestore" type="file" accept=".json,application/json" style="display:none"></label>
        </div>
        <div id="saveList"></div>
        <p style="color:var(--dim);font-size:11px;margin-top:12px;line-height:1.8">「导出全部备份」会把所有团、角色卡、模组、记忆、调查板打包成一个文件；「导入备份」可恢复。角色卡 / 伙伴 / KP 人设 / 外观为全局共用。</p>
      </div>
    </div>

    <div id="appearanceView">
      <div class="module-panel">
        <h2>外观</h2>
        <div class="module-step">
          <label>主题</label>
          <div class="skins" id="skinCards"></div>
          <p style="font-size:11px;color:var(--dim);margin-top:8px;line-height:1.7">切换主题会把下面的配色重置为该主题默认值，之后可以再自己细调。</p>
        </div>
        <div class="module-step">
          <label>字体</label>
          <select id="fontFamily" style="margin-bottom:4px"></select>
          <div class="setrow"><span class="sl">字号</span><div class="stepper"><button data-adj="fontSize" data-step="-1">−</button><span class="val" id="fsVal">15</span><button data-adj="fontSize" data-step="1">＋</button></div></div>
          <div class="setrow"><span class="sl">行高</span><div class="stepper"><button data-adj="lineHeight" data-step="-0.05">−</button><span class="val" id="lhVal">1.75</span><button data-adj="lineHeight" data-step="0.05">＋</button></div></div>
          <div class="setrow"><span class="sl">打字机效果</span><select id="typewriter" style="width:auto;min-width:92px"><option value="1">开启</option><option value="0">关闭</option></select></div>
        </div>
        <div class="module-step">
          <label>气泡</label>
          <div class="setrow"><span class="sl">圆角</span><div class="stepper"><button data-adj="radius" data-step="-1">−</button><span class="val" id="radVal">16</span><button data-adj="radius" data-step="1">＋</button></div></div>
          <div class="setrow"><span class="sl">宽度</span><div class="stepper"><button data-adj="msgWidth" data-step="-1">−</button><span class="val" id="mwVal">86</span><button data-adj="msgWidth" data-step="1">＋</button></div></div>
          <div class="setrow"><span class="sl">间距</span><div class="stepper"><button data-adj="msgGap" data-step="-1">−</button><span class="val" id="mgVal">12</span><button data-adj="msgGap" data-step="1">＋</button></div></div>
          <div class="setrow"><span class="sl">不透明度</span><div class="stepper"><button data-adj="opacity" data-step="-0.05">−</button><span class="val" id="opVal">1.00</span><button data-adj="opacity" data-step="0.05">＋</button></div></div>
          <div class="setrow"><span class="sl">我的气泡用渐变</span><input type="checkbox" id="userGradient"></div>
        </div>
        <div class="module-step">
          <label>配色</label>
          <div class="colorgrid" style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">
            <div class="field"><label>背景色</label><input type="color" id="cBg"></div>
            <div class="field"><label>面板色</label><input type="color" id="cPanel"></div>
            <div class="field"><label>文字色</label><input type="color" id="cText"></div>
            <div class="field"><label>我的气泡</label><input type="color" id="cUserB"></div>
            <div class="field"><label>我的文字</label><input type="color" id="cUserT"></div>
            <div class="field"><label>KP气泡</label><input type="color" id="cKpB"></div>
            <div class="field"><label>KP文字</label><input type="color" id="cKpT"></div>
            <div class="field"><label>伙伴气泡</label><input type="color" id="cPtB"></div>
            <div class="field"><label>伙伴文字</label><input type="color" id="cPtT"></div>
          </div>
        </div>
        <div class="module-step">
          <label>背景图</label>
          <p style="font-size:11px;color:var(--dim);margin-bottom:8px">从手机相册 / 电脑里直接选一张图，会自动压缩后保存在本机。</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn-secondary" id="btnPickBg" style="margin-top:0">选择本地图片</button>
            <button class="btn-secondary" id="btnClearBg" style="margin-top:0">清除背景图</button>
          </div>
          <input type="file" id="bgFile" accept="image/*" style="display:none">
          <div class="setrow" style="margin-top:8px"><span class="sl">背景暗化</span><div class="stepper"><button data-adj="bgDim" data-step="-5">−</button><span class="val" id="dimVal">0</span><button data-adj="bgDim" data-step="5">＋</button></div></div>
        </div>
        <button id="btnResetAppearance" class="btn-secondary">恢复默认</button>
      </div>
    </div>

    <div id="tutorialView">
      <div class="module-panel tut">
        <h2>新手教程</h2>
        <div class="module-step">
          <h3>一、第一次使用，按这个顺序来</h3>
          <p>1. 点右上角齿轮。先在上面的「服务商」里选 DeepSeek 或 OpenAI，地址会自动填好；填密钥，点「拉取模型」选一个模型，再点「测试连接」确认通了，保存。</p>
          <p>2. 去「角色卡」新建一张调查员卡。填完属性后选职业，点「填入技能基础值」，再分配技能点。</p>
          <p>3. 去「模组」，点「导入文件」选你的 txt 或 pdf，或者手动粘贴，保存后再点「生成带团手册」。长模组会自动分段处理，能看到进度。</p>
          <p>4. 回到「跑团」，描述你的行动，按 Enter 发送，点右下角 ▶ 让 KP 回复。</p>
        </div>
        <div class="module-step">
          <h3>二、指令表</h3>
          <p>在输入框直接输指令，句首的「.」或「。」都认，中间可以不加空格。</p>
          <table class="tuttable">
            <tr><td><code>.r 3d6</code></td><td>掷骰。支持 <code>1d100</code>、<code>3d6+1d4+2</code></td></tr>
            <tr><td><code>.ra 侦查</code></td><td>技能检定，自动读当前角色卡上的数值</td></tr>
            <tr><td><code>.ra 侦查 60</code></td><td>手动指定数值检定</td></tr>
            <tr><td><code>.rab 闪避</code></td><td>奖励骰（掷两个十位，取好的那个）</td></tr>
            <tr><td><code>.rap 闪避</code></td><td>惩罚骰（取差的那个）</td></tr>
            <tr><td><code>.sc 0/1d3</code></td><td>理智检定。成功损失 0，失败损失 1d3</td></tr>
            <tr><td><code>.hp -3</code></td><td>扣 3 点血。<code>.hp +2</code> 回血，<code>.hp</code> 只看不扣</td></tr>
            <tr><td><code>.san -2</code></td><td>理智加减。<code>.san</code> 只看</td></tr>
            <tr><td><code>.luck -5</code></td><td>幸运加减。<code>.luck</code> 只看</td></tr>
            <tr><td><code>.en 侦查</code></td><td>技能成长检定，通常在跑团结束后结算</td></tr>
            <tr><td><code>.ti</code></td><td>临时疯狂（掷 1d10 症状 + 1d10 轮数）</td></tr>
            <tr><td><code>.li</code></td><td>不定性疯狂</td></tr>
            <tr><td><code>.rh 1d100</code></td><td>暗骰：结果只有 KP 知道，你在对话里只会看到「暗骰完成」</td></tr>
          </table>
          <p class="note">指令结果会以「【玩家操作】.ra 侦查 → 结果」写进对话，KP 不会替你掷骰。</p>
        </div>
        <div class="module-step">
          <h3>三、跑团常识</h3>
          <p><b>检定</b>：KP 说「过一个侦查」，你打 <code>.ra 侦查</code>。D100 越小越好。</p>
          <p><b>成功等级</b>：≤技能值 = 普通成功；≤技能值一半 = 困难成功；≤技能值五分之一 = 极难成功。掷出 01 是大成功，掷出 96-100（技能值低时 100）是大失败。</p>
          <p><b>奖励骰 / 惩罚骰</b>：有利条件用 <code>.rab</code>，不利条件用 <code>.rap</code>。</p>
          <p><b>孤注一掷</b>：检定失败后可以申请重掷一次，代价是失败后果更严重，由 KP 决定。</p>
          <p><b>幸运</b>：可以花幸运值把失败的检定拉回来，一点幸运换一点差值。<code>.luck -5</code> 扣。</p>
          <p><b>理智</b>：见到恐怖事物过 <code>.sc</code>，SAN 归零角色就疯了。</p>
        </div>
        <div class="module-step">
          <h3>四、每个页面是干嘛的</h3>
          <p><b>跑团</b>：主界面。输入行动、掷骰、让 KP 或伙伴说话。</p>
          <p><b>角色卡</b>：你的调查员。属性、技能、HP/MP/SAN、武器、背景。</p>
          <p><b>调查板</b>：你自己的笔记，只有你能看，KP 看不到。</p>
          <p><b>记忆</b>：玩家已知情报 + KP 秘密记忆，两份都会给 KP，让它既不忘设定也不剧透。</p>
          <p><b>模组</b>：导入或粘贴模组、生成带团手册；进度由 KP 自动维护，你不用管。</p>
          <p><b>KP人设</b>：设定 KP 说话风格，全局共用。</p>
          <p><b>伙伴</b>：让另一个 AI 扮演队友，和你一起调查。</p>
          <p><b>存档/团</b>：每个团独立记忆和模组，可导出备份。</p>
          <p><b>外观</b>：主题、字体、气泡、配色、背景图。</p>
        </div>
        <div class="module-step">
          <h3>五、几个小技巧</h3>
          <p>· <b>长按消息</b>（电脑右键）可以编辑、删除、重新 roll、把内容记进调查板。</p>
          <p>· 输入框左边 <b>🎭</b> 让伙伴说话，<b>盾牌</b> 打开状态/战斗面板，手机上是「＋」菜单里。</p>
          <p>· 云部署前一定先「导出全部备份」，免费层重新部署会清档。</p>
        </div>
      </div>
    </div>
  </div>
</div>

<div id="drawerMask"></div>
<div id="drawer">
  <h3>菜单</h3>
  <button id="drawerPartner"><svg viewBox="0 0 24 24"><circle cx="9" cy="8.5" r="3"/><path d="M3 19.5a6 6 0 0 1 12 0"/><path d="M18.5 8v5M16 10.5h5"/></svg>让伙伴发言</button>
  <button id="drawerStatus"><svg viewBox="0 0 24 24"><path d="M12 3l7.5 3v6c0 4.6-3.2 7.5-7.5 8.6C7.7 19.5 4.5 16.6 4.5 12V6z"/></svg>状态 / 战斗</button>
  <div class="drawer-sep"></div>
  <button data-nav="Chat"><svg viewBox="0 0 24 24"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9 9 0 0 1-3.8-.8L3 21l1.9-5.2A8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/></svg>跑团</button>
  <button data-nav="Char"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/></svg>角色卡</button>
  <button data-nav="Board"><svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M3.5 10h17M10 10v9.5"/></svg>调查板</button>
  <button data-nav="Memory"><svg viewBox="0 0 24 24"><path d="M12 3.5a6.5 6.5 0 0 1 6.5 6.5c0 2.4-1.3 3.6-2 4.4V19h-9v-4.6c-.7-.8-2-2-2-4.4A6.5 6.5 0 0 1 12 3.5z"/><path d="M9.5 21.5h5"/></svg>记忆</button>
  <button data-nav="Module"><svg viewBox="0 0 24 24"><path d="M5 4.5A1.5 1.5 0 0 1 6.5 3H19v18H6.5A1.5 1.5 0 0 1 5 19.5z"/><path d="M9 3v18"/></svg>模组</button>
  <button data-nav="KpPersona"><svg viewBox="0 0 24 24"><rect x="3.5" y="6.5" width="17" height="12" rx="2.5"/><path d="M3.5 10.5h17"/></svg>KP 人设</button>
  <button data-nav="Partner"><svg viewBox="0 0 24 24"><circle cx="9" cy="8.5" r="3"/><path d="M3 19.5a6 6 0 0 1 12 0"/></svg>伙伴</button>
  <button data-nav="Save"><svg viewBox="0 0 24 24"><path d="M4 7.5A2 2 0 0 1 6 5.5h3.6l1.8 2H18a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/></svg>存档 / 团</button>
  <button data-nav="Appearance"><svg viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="8" cy="17" r="2"/></svg>外观</button>
  <button data-nav="Tutorial"><svg viewBox="0 0 24 24"><path d="M12 6.5C10.5 5 8.5 4.5 6 4.5v13c2.5 0 4.5.5 6 2 1.5-1.5 3.5-2 6-2v-13c-2.5 0-4.5.5-6 2z"/><path d="M12 6.5v13"/></svg>新手教程</button>
  <button id="btnResetDrawer" class="danger">新开一团</button>
</div>

<div id="msgMenu"></div>

<div id="statusModal">
  <div class="status-box">
    <div class="status-head"><h2>状态</h2><button id="btnCloseStatus" class="closebtn">✕</button></div>
    <div class="status-sec"><h3>我的调查员</h3><div id="playerStats"></div></div>
    <div class="status-sec"><h3>AI 伙伴</h3><div id="partnerStats"></div></div>
    <div class="status-sec">
      <h3>战斗轮次 <span id="combatRound" class="roundtag"></span></h3>
      <div id="combatNow" class="nowline"></div>
      <div id="combatList"></div>
      <div class="combat-ctrl"><button id="btnAddSelf">加入当前卡</button><button id="btnNextTurn" class="primary">下一行动</button><button id="btnNextRound">新回合</button><button id="btnClearCombat" class="danger">清空</button></div>
      <div class="combat-add"><input id="cAddName" placeholder="名字"><input id="cAddDex" type="number" placeholder="DEX"><input id="cAddHp" type="number" placeholder="HP"></div>
      <div class="combat-ctrl"><button id="btnAddPart" style="flex:2">＋ 添加参战者</button></div>
    </div>
  </div>
</div>

<script>
let SKILLS = [];
let OCCUPATIONS = {};
let charsData = {characters:[], current:null};
let charPanels = {};
let saveTimer = null;
let board = {clues:[], npcs:[], goals:[], places:[]};
let combat = {round:1, turnIndex:0, participants:[]};
let partnerCfg = {enabled:false, char_id:'', persona:''};
let lastKpIdx = -1;
let prepareTimer = null;

const chatEl = document.getElementById('chat');
const input = document.getElementById('input');

const SKILL_BASE = {
  '会计':5,'人类学':1,'估价':5,'考古':1,'技艺':5,'取悦':15,'攀爬':20,'计算机':5,'信用评级':0,
  '克苏鲁神话':0,'乔装':5,'闪避':'dex','汽车驾驶':20,'电气维修':10,'电子学':1,'话术':5,
  '格斗':25,'射击':20,'急救':30,'历史':5,'恐吓':15,'跳跃':20,'外语':1,'法律':5,'图书馆':20,
  '聆听':20,'锁匠':1,'机械维修':10,'医学':1,'博物学':10,'导航':10,'神秘学':5,'操作重型机械':1,
  '说服':10,'驾驶':1,'精神分析':1,'心理学':10,'骑术':5,'科学':1,'侦查':25,'潜行':20,
  '妙手':10,'生存':10,'游泳':20,'投掷':20,'追踪':10,'驯兽':5,'母语':'edu'
};

const FONT_OPTIONS = [['微软雅黑','"Microsoft YaHei", system-ui, sans-serif'],['宋体','SimSun, serif'],['楷体','KaiTi, STKaiti, serif'],['黑体','SimHei, sans-serif'],['Georgia','Georgia, serif'],['等宽','Consolas, monospace']];

const SKINS = [
  {id:'mono', name:'极简', desc:'黑白灰，克制留白'},
  {id:'ins',  name:'Ins',  desc:'黑白底 + 渐变强调'}
];
const SKIN_DEFAULTS = {
  mono:{bg:'#ffffff', panel:'#ffffff', text:'#111111', userBubble:'#111111', userText:'#ffffff', kpBubble:'#f4f4f4', kpText:'#111111', partnerBubble:'#ffffff', partnerText:'#111111'},
  ins: {bg:'#ffffff', panel:'#ffffff', text:'#111111', userBubble:'#dc2743', userText:'#ffffff', kpBubble:'#f4f4f4', kpText:'#111111', partnerBubble:'#ffffff', partnerText:'#111111'}
};
const DEFAULT_APPEARANCE = {
  skin:'mono', fontSize:15, fontFamily:'"Microsoft YaHei",system-ui,sans-serif', lineHeight:1.75, typewriter:true,
  radius:16, msgWidth:86, msgGap:12, opacity:1, userGradient:false,
  bg:'#ffffff', panel:'#ffffff', text:'#111111',
  userBubble:'#111111', userText:'#ffffff', kpBubble:'#f4f4f4', kpText:'#111111',
  partnerBubble:'#ffffff', partnerText:'#111111', bgImage:'', bgDim:0
};
const ADJ = {
  fontSize:{min:12,max:24,step:1,dec:0},
  lineHeight:{min:1.2,max:2.4,step:0.05,dec:2},
  radius:{min:0,max:26,step:1,dec:0},
  msgWidth:{min:55,max:100,step:1,dec:0},
  msgGap:{min:4,max:28,step:1,dec:0},
  opacity:{min:0.5,max:1,step:0.05,dec:2},
  bgDim:{min:0,max:80,step:5,dec:0}
};
let appearance = Object.assign({}, DEFAULT_APPEARANCE);

function loadAppearance() {
  try { const s = JSON.parse(localStorage.getItem('cocAppearance') || '{}'); appearance = Object.assign({}, DEFAULT_APPEARANCE, s); }
  catch(e) { appearance = Object.assign({}, DEFAULT_APPEARANCE); }
  if (!SKIN_DEFAULTS[appearance.skin]) appearance.skin = 'mono';
  applyAppearance(); updateAdjLabels();
}
function applyAppearance() {
  const r = document.documentElement.style;
  const a = appearance;
  r.setProperty('--bg', a.bg); r.setProperty('--panel', a.panel); r.setProperty('--text', a.text);
  r.setProperty('--accent', a.skin === 'ins' ? '#dc2743' : '#111111');
  r.setProperty('--font-size', a.fontSize + 'px');
  r.setProperty('--font-family', a.fontFamily);
  r.setProperty('--line-height', a.lineHeight);
  r.setProperty('--bubble-radius', a.radius + 'px');
  r.setProperty('--bubble-opacity', a.opacity);
  r.setProperty('--msg-width', a.msgWidth + '%');
  r.setProperty('--msg-gap', a.msgGap + 'px');
  r.setProperty('--user-bubble', a.userGradient ? 'var(--ins)' : a.userBubble);
  r.setProperty('--user-text', a.userText);
  r.setProperty('--kp-bubble', a.kpBubble); r.setProperty('--kp-text', a.kpText);
  r.setProperty('--partner-bubble', a.partnerBubble); r.setProperty('--partner-text', a.partnerText);
  document.body.classList.toggle('skin-ins', a.skin === 'ins');
  document.body.style.backgroundImage = a.bgImage ? 'url("' + a.bgImage + '")' : 'none';
  document.getElementById('bgDim').style.background = 'rgba(0,0,0,' + (a.bgDim / 100) + ')';
  const m = document.querySelector('meta[name="theme-color"]');
  if (m) m.setAttribute('content', a.bg || '#ffffff');
}
function saveAppearanceStorage() {
  try { localStorage.setItem('cocAppearance', JSON.stringify(appearance)); }
  catch(e) { alert('图片太大，浏览器存不下。请换一张小一点的图片。'); }
}
function updateAdjLabels() {
  const t = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  t('fsVal', appearance.fontSize);
  t('lhVal', Number(appearance.lineHeight).toFixed(2));
  t('radVal', appearance.radius);
  t('mwVal', appearance.msgWidth);
  t('mgVal', appearance.msgGap);
  t('opVal', Number(appearance.opacity).toFixed(2));
  t('dimVal', appearance.bgDim);
}
function buildSkinCards() {
  const box = document.getElementById('skinCards'); if (!box) return;
  box.innerHTML = '';
  SKINS.forEach(s => {
    const d = document.createElement('div');
    d.className = 'skin-card' + (appearance.skin === s.id ? ' sel' : '');
    d.dataset.skin = s.id;
    d.innerHTML = '<div class="skin-name">' + s.name + '</div><div class="skin-desc">' + s.desc + '</div>';
    d.onclick = () => {
      appearance.skin = s.id;
      Object.assign(appearance, SKIN_DEFAULTS[s.id]);
      appearance.userGradient = (s.id === 'ins');
      applyAppearance(); saveAppearanceStorage(); loadAppearancePanel();
    };
    box.appendChild(d);
  });
}
function loadAppearancePanel() {
  buildSkinCards();
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
  let fi = FONT_OPTIONS.findIndex(f => f[1] === appearance.fontFamily);
  set('fontFamily', fi < 0 ? 0 : fi);
  set('typewriter', appearance.typewriter ? '1' : '0');
  document.getElementById('userGradient').checked = !!appearance.userGradient;
  set('cBg', appearance.bg); set('cPanel', appearance.panel); set('cText', appearance.text);
  set('cUserB', appearance.userBubble); set('cUserT', appearance.userText);
  set('cKpB', appearance.kpBubble); set('cKpT', appearance.kpText);
  set('cPtB', appearance.partnerBubble); set('cPtT', appearance.partnerText);
  updateAdjLabels();
}
function bindAppearanceControls() {
  const F = document.getElementById('fontFamily');
  FONT_OPTIONS.forEach((f, i) => { const opt = document.createElement('option'); opt.value = i; opt.textContent = f[0]; F.appendChild(opt); });
  F.onchange = () => { appearance.fontFamily = FONT_OPTIONS[parseInt(F.value)] ? FONT_OPTIONS[parseInt(F.value)][1] : DEFAULT_APPEARANCE.fontFamily; applyAppearance(); saveAppearanceStorage(); };
  document.querySelectorAll('[data-adj]').forEach(btn => {
    btn.onclick = () => {
      const k = btn.dataset.adj; const cfg = ADJ[k]; if (!cfg) return;
      let v = (parseFloat(appearance[k]) || 0) + parseFloat(btn.dataset.step);
      v = Math.max(cfg.min, Math.min(cfg.max, v));
      v = cfg.dec ? Math.round(v * 100) / 100 : Math.round(v);
      appearance[k] = v; applyAppearance(); saveAppearanceStorage(); updateAdjLabels();
    };
  });
  document.getElementById('typewriter').onchange = () => { appearance.typewriter = document.getElementById('typewriter').value === '1'; saveAppearanceStorage(); };
  document.getElementById('userGradient').onchange = () => { appearance.userGradient = document.getElementById('userGradient').checked; applyAppearance(); saveAppearanceStorage(); };
  const bindColor = (id, key) => { document.getElementById(id).oninput = () => { appearance[key] = document.getElementById(id).value; applyAppearance(); saveAppearanceStorage(); }; };
  bindColor('cBg', 'bg'); bindColor('cPanel', 'panel'); bindColor('cText', 'text');
  bindColor('cUserB', 'userBubble'); bindColor('cUserT', 'userText');
  bindColor('cKpB', 'kpBubble'); bindColor('cKpT', 'kpText');
  bindColor('cPtB', 'partnerBubble'); bindColor('cPtT', 'partnerText');
  document.getElementById('btnPickBg').onclick = () => document.getElementById('bgFile').click();
  document.getElementById('bgFile').onchange = (e) => {
    const file = e.target.files[0]; if (!file) return;
    const reader = new FileReader();
    reader.onload = ev => {
      const img = new Image();
      img.onload = () => {
        const maxW = 1600; let w = img.width, h = img.height;
        if (w > maxW) { h = Math.round(h * maxW / w); w = maxW; }
        const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
        cv.getContext('2d').drawImage(img, 0, 0, w, h);
        appearance.bgImage = cv.toDataURL('image/jpeg', 0.82);
        applyAppearance(); saveAppearanceStorage();
      };
      img.src = ev.target.result;
    };
    reader.readAsDataURL(file);
    e.target.value = '';
  };
  document.getElementById('btnClearBg').onclick = () => { appearance.bgImage = ''; applyAppearance(); saveAppearanceStorage(); };
  document.getElementById('btnResetAppearance').onclick = () => { appearance = Object.assign({}, DEFAULT_APPEARANCE); applyAppearance(); saveAppearanceStorage(); loadAppearancePanel(); };
}

function cleanMd(text) { return String(text==null?'':text).replace(/^#{1,6}[ \t]*/gm,'').replace(/\*\*(.*?)\*\*/g,'$1').replace(/__(.*?)__/g,'$1').replace(/^[ \t]*[-*][ \t]+/gm,'').replace(/^[ \t]*\d+[.、)][ \t]+/gm,'').replace(/^-{3,}[ \t]*$/gm,'').replace(/^\*{3,}[ \t]*$/gm,'').replace(/[|]/g,'　').replace(/`/g,''); }
function buildRow(role, text) {
  const row = document.createElement('div'); row.className = 'msg-row ' + role;
  const bubble = document.createElement('div'); bubble.className = 'msg ' + role; bubble.textContent = cleanMd(text);
  row.appendChild(bubble);
  return {row: row, bubble: bubble};
}
function addMsg(role, text, idx) {
  if (role === 'sys') {
    const div = document.createElement('div'); div.className = 'msg sys'; div.textContent = cleanMd(text);
    chatEl.appendChild(div); chatEl.scrollTop = chatEl.scrollHeight; return div;
  }
  const r = buildRow(role, text);
  r.row.dataset.role = role;
  r.row.dataset.raw = String(text == null ? '' : text);
  if (idx !== undefined && idx !== null) {
    r.row.dataset.idx = idx;
    if (role === 'kp') lastKpIdx = idx;
  }
  chatEl.appendChild(r.row); chatEl.scrollTop = chatEl.scrollHeight;
  return r.bubble;
}
function addHiddenNotice(idx) {
  const div = document.createElement('div'); div.className = 'msg sys';
  div.textContent = '🔒 暗骰完成，结果只有 KP 知道';
  chatEl.appendChild(div); chatEl.scrollTop = chatEl.scrollHeight;
  return div;
}
function addMsgType(role, text, idx) {
  const full = cleanMd(text);
  if (!appearance.typewriter || role !== 'kp') return addMsg(role, text, idx);
  const r = buildRow(role, text);
  r.row.dataset.role = role; r.row.dataset.raw = String(text == null ? '' : text);
  if (idx !== undefined && idx !== null) { r.row.dataset.idx = idx; lastKpIdx = idx; }
  chatEl.appendChild(r.row);
  const bubble = r.bubble; bubble.textContent = '';
  let i = 0; const chunk = Math.max(1, Math.ceil(full.length / 150));
  const timer = setInterval(() => {
    i += chunk; bubble.textContent = full.slice(0, i); chatEl.scrollTop = chatEl.scrollHeight;
    if (i >= full.length) { bubble.textContent = full; clearInterval(timer); }
  }, 15);
  bubble.onclick = () => { bubble.textContent = full; clearInterval(timer); };
  return bubble;
}
function addTyping() {
  const div = document.createElement('div'); div.className = 'msg typing'; div.textContent = '正在输入…';
  chatEl.appendChild(div); chatEl.scrollTop = chatEl.scrollHeight; return div;
}
function msgClass(m) {
  if (m.hidden) return 'sys';
  if (m.role === 'assistant') return 'kp';
  if (m.kind === 'dice') return 'kp';
  if (m.role === 'partner') return 'partner';
  const c = m.content || '';
  if (c.indexOf('【玩家操作】') === 0) return 'kp';
  if (c.indexOf('【') === 0) return 'partner';
  return 'user';
}
function renderMsg(m, i) {
  if (m.hidden) { addHiddenNotice(i); return; }
  addMsg(msgClass(m), m.content, i);
}
async function refreshChat() {
  const r = await fetch('/api/session'); const s = await r.json();
  chatEl.innerHTML = ''; lastKpIdx = -1;
  if (s.summary) addMsg('sys', '剧情摘要：\n' + s.summary);
  (s.recent || []).forEach((m, i) => renderMsg(m, i));
  chatEl.scrollTop = chatEl.scrollHeight;
}

async function loadConfig() {
  const r = await fetch('/api/config'); const cfg = await r.json();
  document.getElementById('cfgUrl').value = cfg.base_url || '';
  document.getElementById('cfgKey').value = cfg.api_key || '';
  document.getElementById('cfgModel').value = cfg.model || '';
  const pv = document.getElementById('cfgProvider');
  let matched = '';
  for (const o of pv.options) { if (o.value && o.value === (cfg.base_url || '')) { matched = o.value; break; } }
  pv.value = matched;
  document.getElementById('setup').style.display = (cfg.base_url && cfg.api_key && cfg.model) ? 'none' : 'block';
}
async function loadSession() {
  const r = await fetch('/api/session'); const s = await r.json();
  if (s.summary) addMsg('sys', '剧情摘要：\n' + s.summary);
  const recent = s.recent || [];
  if (recent.length) {
    addMsg('sys', '—— 以下为上次的对话记录 ——');
    recent.forEach((m, i) => renderMsg(m, i));
    addMsg('sys', '—— 记录到此，可以继续了 ——');
  } else {
    addMsg('sys', '已就绪。输入你的行动，按 Enter 发送，点右下角开始让 KP 回复。');
  }
}
async function send() {
  const text = input.value.trim(); if (!text) return;
  const r = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text:text})});
  const data = await r.json();
  input.value = ''; autoGrow();
  if (data.dice !== undefined) addMsg('kp', data.dice, data.idx);
  else addMsg('user', text, data.idx);
}
async function kpReply() {
  if (input.value.trim()) { await send(); }
  const typing = addTyping();
  const r = await fetch('/api/kp_reply', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  const data = await r.json();
  if (typing && typing.parentNode) typing.parentNode.removeChild(typing);
  addMsgType('kp', data.reply, data.idx);
}
async function partnerAct() {
  const typing = addTyping();
  const r = await fetch('/api/partner_act', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  await r.json();
  if (typing && typing.parentNode) typing.parentNode.removeChild(typing);
  await refreshChat();
}

function openDrawer() { document.getElementById('drawer').classList.add('open'); document.getElementById('drawerMask').style.display = 'block'; }
function closeDrawer() { document.getElementById('drawer').classList.remove('open'); document.getElementById('drawerMask').style.display = 'none'; }
document.getElementById('drawerMask').onclick = closeDrawer;
function showPage(name) {
  ['Chat','Char','Board','Memory','Module','KpPersona','Partner','Save','Appearance','Tutorial'].forEach(t => { const view = document.getElementById(t.toLowerCase()+'View'); if (view) view.style.display = (t === name) ? (t === 'Chat' ? 'flex' : 'block') : 'none'; });
  document.querySelectorAll('.side-nav [data-nav]').forEach(b => b.classList.toggle('active', b.dataset.nav === name));
  document.querySelectorAll('#drawer [data-nav]').forEach(b => b.classList.toggle('active', b.dataset.nav === name));
  closeDrawer();
}
function goPage(nav) {
  showPage(nav);
  if (nav === 'Char') loadChars();
  if (nav === 'Board') loadBoard();
  if (nav === 'Memory') loadMemory();
  if (nav === 'Module') loadModule();
  if (nav === 'KpPersona') loadKpPersona();
  if (nav === 'Partner') loadPartner();
  if (nav === 'Save') loadSaves();
  if (nav === 'Appearance') loadAppearancePanel();
}
document.querySelectorAll('.side-nav [data-nav]').forEach(b => { b.onclick = () => goPage(b.dataset.nav); });
document.querySelectorAll('#drawer [data-nav]').forEach(b => { b.onclick = () => goPage(b.dataset.nav); });
document.getElementById('btnMobileMenu').onclick = openDrawer;
document.getElementById('btnPlus').onclick = openDrawer;
document.getElementById('drawerPartner').onclick = async () => { closeDrawer(); showPage('Chat'); await partnerAct(); };
document.getElementById('drawerStatus').onclick = () => { closeDrawer(); showPage('Chat'); openStatus(); };
async function resetTeam() { if (!confirm('确定清空【当前团】的对话与记忆？（其他团不受影响）')) return; await fetch('/api/reset', {method:'POST'}); chatEl.innerHTML = ''; lastKpIdx = -1; addMsg('sys', '已清空当前团的对话。'); closeDrawer(); }
document.getElementById('btnResetSide').onclick = resetTeam;
document.getElementById('btnResetDrawer').onclick = resetTeam;
document.getElementById('btnSetup').onclick = () => { const s = document.getElementById('setup'); s.style.display = s.style.display==='none' ? 'block' : 'none'; };

/* ===== 设置：服务商 / 拉模型 / 测连接 ===== */
function gotoSaveCfg() {
  return fetch('/api/config', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({
    base_url: document.getElementById('cfgUrl').value.trim(),
    api_key: document.getElementById('cfgKey').value.trim(),
    model: document.getElementById('cfgModel').value.trim()
  })});
}
document.getElementById('cfgProvider').onchange = () => {
  const v = document.getElementById('cfgProvider').value;
  if (v) document.getElementById('cfgUrl').value = v;
};
document.getElementById('btnSaveCfg').onclick = async () => {
  await gotoSaveCfg();
  document.getElementById('setup').style.display = 'none';
  addMsg('sys', '配置已保存。');
};
document.getElementById('btnFetchModels').onclick = async () => {
  const st = document.getElementById('connStatus');
  const base_url = document.getElementById('cfgUrl').value.trim();
  const api_key = document.getElementById('cfgKey').value.trim();
  st.className = 'connstatus'; st.textContent = '正在拉取模型列表…';
  try {
    const r = await fetch('/api/models', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({base_url: base_url, api_key: api_key})});
    const d = await r.json();
    if (!d.ok) { st.className = 'connstatus err'; st.textContent = d.error || '拉取失败'; return; }
    const list = d.models || [];
    const dl = document.getElementById('modelList'); dl.innerHTML = '';
    list.forEach(m => { const o = document.createElement('option'); o.value = m; dl.appendChild(o); });
    const cur = document.getElementById('cfgModel');
    if (!cur.value) {
      const prefer = list.find(m => /deepseek-chat|gpt-4o|gpt-4\.1|gpt-3\.5|chat/i.test(m) && !/embed|tts|whisper|audio|image|dall/i.test(m));
      if (prefer) cur.value = prefer;
    }
    st.className = 'connstatus ok'; st.textContent = '拉取到 ' + list.length + ' 个模型。点模型名输入框可以下拉选。';
  } catch (e) {
    st.className = 'connstatus err'; st.textContent = '拉取失败：' + e;
  }
};
document.getElementById('btnTestConn').onclick = async () => {
  const st = document.getElementById('connStatus');
  const base_url = document.getElementById('cfgUrl').value.trim();
  const api_key = document.getElementById('cfgKey').value.trim();
  const model = document.getElementById('cfgModel').value.trim();
  st.className = 'connstatus'; st.textContent = '正在测试连接…（最多 30 秒）';
  try {
    const r = await fetch('/api/test_conn', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({base_url: base_url, api_key: api_key, model: model})});
    const d = await r.json();
    if (d.ok) {
      st.className = 'connstatus ok';
      st.textContent = '连接成功 · ' + (d.latency || 0) + 'ms · ' + d.model + (d.sample ? ' · 回复：' + d.sample : '');
    } else {
      st.className = 'connstatus err';
      st.textContent = '连接失败：' + (d.error || '未知错误');
    }
  } catch (e) {
    st.className = 'connstatus err'; st.textContent = '连接失败：' + e;
  }
};

async function loadMeta() { const r = await fetch('/api/meta'); const m = await r.json(); SKILLS = m.skills || []; OCCUPATIONS = m.occupations || {}; }
async function loadKpPersona() { const r = await fetch('/api/kp_persona'); const d = await r.json(); document.getElementById('kpPersonaText').value = d.persona || ''; }
document.getElementById('btnSaveKpPersona').onclick = async () => { await fetch('/api/kp_persona', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({persona: document.getElementById('kpPersonaText').value})}); alert('KP 人设已保存，会应用到所有团的 KP'); };

function switchMemTab(which) {
  document.querySelectorAll('#memoryView .tab').forEach(x => x.classList.toggle('active', x.dataset.tab === which));
  document.getElementById('memPlBox').style.display = (which === 'pl') ? 'block' : 'none';
  document.getElementById('memKpBox').style.display = (which === 'kp') ? 'block' : 'none';
}
document.querySelectorAll('#memoryView .tab').forEach(t => {
  t.onclick = () => {
    const which = t.dataset.tab;
    if (which === 'kp') {
      const ok = confirm('⚠️ 剧透警告\n\n「KP 秘密记忆」里会包含模组真相、幕后秘密和玩家不该知道的内容。\n提前看到会严重影响你的游戏体验。\n\n确定要打开吗？');
      if (!ok) return;
    }
    switchMemTab(which);
  };
});
async function loadMemory() { const r = await fetch('/api/memory'); const d = await r.json(); document.getElementById('memKp').value = d.kp || ''; document.getElementById('memPl').value = d.pl || ''; switchMemTab('pl'); }
document.getElementById('btnSaveMemKp').onclick = async () => { await fetch('/api/memory', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({kp: document.getElementById('memKp').value})}); alert('KP 秘密记忆已保存'); };
document.getElementById('btnSaveMemPl').onclick = async () => { await fetch('/api/memory', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({pl: document.getElementById('memPl').value})}); alert('玩家已知情报已保存'); };

async function loadBoard() { const r = await fetch('/api/board'); board = await r.json(); renderBoard(); }
function renderBoard() { ['clues','npcs','goals','places'].forEach(type => { const box = document.querySelector('.board-list[data-type="'+type+'"]'); if (!box) return; box.innerHTML = ''; (board[type]||[]).forEach((item, idx) => { const div = document.createElement('div'); div.className = 'board-item'; const sp = document.createElement('span'); sp.textContent = item; const edit = document.createElement('button'); edit.textContent = '改'; edit.onclick = () => { const nv = prompt('编辑', item); if (nv !== null) { board[type][idx] = nv.trim(); saveBoard(); renderBoard(); } }; const del = document.createElement('button'); del.className = 'del'; del.textContent = '×'; del.onclick = () => { board[type].splice(idx,1); saveBoard(); renderBoard(); }; div.appendChild(sp); div.appendChild(edit); div.appendChild(del); box.appendChild(div); }); }); }
async function saveBoard() { await fetch('/api/board', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(board)}); }
document.querySelectorAll('[data-addbtn]').forEach(btn => { btn.onclick = () => { const type = btn.dataset.addbtn; const inp = document.querySelector('input[data-add="'+type+'"]'); const val = inp.value.trim(); if (!val) return; if (!board[type]) board[type] = []; board[type].push(val); inp.value = ''; saveBoard(); renderBoard(); }; });

function scheduleSave() { if (saveTimer) clearTimeout(saveTimer); saveTimer = setTimeout(() => { saveChars(false); }, 700); }
async function saveChars(refresh) { await fetch('/api/characters', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(charsData)}); if (refresh) renderCharList(); }
function calcDerived(a) {
  const con=a.CON||0, siz=a.SIZ||0, pow=a.POW||0, str=a.STR||0, dex=a.DEX||0;
  const t = str + siz; let db='0', build=0;
  if(t<=64){db='-2';build=-2;} else if(t<=84){db='-1';build=-1;} else if(t<=124){db='0';build=0;}
  else if(t<=164){db='+1D4';build=1;} else if(t<=204){db='+1D6';build=2;} else {db='+2D6';build=3;}
  let mov = (str>=siz && dex>=siz) ? 9 : (str>=siz || dex>=siz ? 8 : 7);
  return {hp_max:Math.floor((con+siz)/10), mp_max:Math.floor(pow/5), san_max:pow, db:db, build:build, mov:mov};
}
function baseOf(name, attrs) {
  const b = SKILL_BASE[name];
  if (b === 'dex') return Math.floor((attrs.DEX || 0) / 2);
  if (b === 'edu') return attrs.EDU || 0;
  return (b === undefined) ? 0 : b;
}
function evalOccPoints(expr, a) {
  const M = {'教育':'EDU','外貌':'APP','敏捷':'DEX','力量':'STR','意志':'POW','智力':'INT','体质':'CON','体型':'SIZ'};
  let total = 0;
  String(expr || '').split(/[＋+]/).forEach(seg => {
    seg = seg.trim(); if (!seg) return;
    const parts = seg.split('或').map(s => s.trim()).filter(Boolean);
    let groupMul = 1;
    parts.forEach(p => { const m = p.match(/×\s*(\d+)/); if (m) groupMul = Math.max(groupMul, parseInt(m[1])); });
    let best = 0;
    parts.forEach(p => {
      const m = p.match(/^(教育|外貌|敏捷|力量|意志|智力|体质|体型)(?:×\s*(\d+))?$/);
      if (m) { const key = M[m[1]]; const mul = m[2] ? parseInt(m[2]) : groupMul; best = Math.max(best, (a[key] || 0) * mul); }
    });
    total += best;
  });
  return total;
}
function updatePoints(panel, c) {
  if (!panel || !c) return;
  const occ = (c.info.occupation && OCCUPATIONS[c.info.occupation]) ? OCCUPATIONS[c.info.occupation] : null;
  const occPts = occ ? evalOccPoints(occ.points, c.attributes) : 0;
  const intPts = (c.attributes.INT || 0) * 2;
  let occUsed = 0, intUsed = 0;
  SKILLS.forEach(s => {
    const gain = Math.max(0, (c.skills[s] || 0) - baseOf(s, c.attributes));
    if ((c.occ_skills || []).indexOf(s) >= 0) occUsed += gain; else intUsed += gain;
  });
  const set = (cls, v) => { const el = panel.querySelector('.' + cls); if (el) el.textContent = v; };
  set('occPts', occ ? occPts : '—');
  set('occFormula', occ ? occ.points : '先选职业');
  set('occUsed', occUsed);
  set('occLeft', occ ? (occPts - occUsed) : '—');
  set('intPts', intPts);
  set('intUsed', intUsed);
  set('intLeft', intPts - intUsed);
  const l1 = panel.querySelector('.occLeft'), l2 = panel.querySelector('.intLeft');
  if (l1) l1.style.color = (occPts - occUsed) < 0 ? '#c0392b' : '';
  if (l2) l2.style.color = (intPts - intUsed) < 0 ? '#c0392b' : '';
}
function emptyChar() {
  const skills = {};
  SKILLS.forEach(s => { skills[s] = baseOf(s, {DEX:0, EDU:0}); });
  return { id: Date.now().toString(36) + Math.random().toString(36).slice(2,6), info: {name:'',player:'',occupation:'',age:'',sex:'',residence:'',birthplace:'',note:''}, attributes: {STR:0,CON:0,SIZ:0,DEX:0,APP:0,INT:0,POW:0,EDU:0,LUCK:0}, cur: {hp:0,mp:0,san:0}, skills: skills, occ_skills: [], background: {desc:'',belief:'',people:'',places:'',possessions:'',traits:'',scars:'',phobias:''}, weapons: [], madness: {type:'',symptom:'',rounds:0} };
}
function madText(c) { const m = c.madness || {}; if (m.type) return '当前：<b style="color:#c0392b">'+esc(m.type)+'疯狂</b>（'+esc(m.symptom||'')+ (m.rounds? '，剩余 '+m.rounds+' 轮':'') +'）'; return '<span style="color:var(--dim)">精神正常</span>'; }
function panelHTML(c) {
  const occOpts = ['<option value="">— 自定义职业 —</option>'].concat(Object.keys(OCCUPATIONS).map(o => '<option value="'+o+'">'+o+'</option>')).join('');
  const numStyle = 'width:46px;background:var(--soft);border:none;color:var(--text);text-align:center;border-radius:6px;padding:3px';
  let html = '';
  html += '<div class="card"><h2>① 基本信息</h2><div class="grid">';
  [['name','姓名'],['player','玩家'],['age','年龄'],['sex','性别'],['residence','居住地'],['birthplace','出生地']].forEach(f => { html += '<div class="field"><label>'+f[1]+'</label><input data-info="'+f[0]+'" value="'+esc(c.info[f[0]]||'')+'"></div>'; });
  html += '<div class="field"><label>职业</label><select class="occSelect">'+occOpts+'</select></div>';
  html += '<div class="field" style="grid-column:span 2"><label>备注</label><input data-info="note" value="'+esc(c.info.note||'')+'"></div>';
  html += '<div class="field" style="grid-column:span 3"><div class="occHint" style="font-size:11px;color:var(--dim)"></div></div></div></div>';
  html += '<div class="card"><h2>② 属性</h2><div class="grid">';
  [['STR','力量'],['CON','体质'],['SIZ','体型'],['DEX','敏捷'],['APP','外貌'],['INT','智力'],['POW','意志'],['EDU','教育'],['LUCK','幸运']].forEach(a => { html += '<div class="field"><label>'+a[1]+' ('+a[0]+')</label><div class="stepper"><button type="button" class="step" data-step="-5" data-attr="'+a[0]+'">−</button><input type="number" data-attr="'+a[0]+'" value="'+(c.attributes[a[0]]||0)+'"><button type="button" class="step" data-step="5" data-attr="'+a[0]+'">＋</button></div></div>'; });
  html += '</div></div>';
  const d = calcDerived(c.attributes);
  html += '<div class="card"><h2>③ 衍生数值</h2><div class="derived">';
  html += '<div class="dv">HP <b><input type="number" class="curHp" value="'+c.cur.hp+'" style="'+numStyle+'"></b> / 最大 <b class="hpMax">'+d.hp_max+'</b></div>';
  html += '<div class="dv">MP <b><input type="number" class="curMp" value="'+c.cur.mp+'" style="'+numStyle+'"></b> / 最大 <b class="mpMax">'+d.mp_max+'</b></div>';
  html += '<div class="dv">SAN <b><input type="number" class="curSan" value="'+c.cur.san+'" style="'+numStyle+'"></b> / 最大 <b class="sanMax">'+d.san_max+'</b></div>';
  html += '<div class="dv">DB <b class="dbVal">'+d.db+'</b></div><div class="dv">体格 <b class="buildVal">'+d.build+'</b></div><div class="dv">移动 <b class="movVal">'+d.mov+'</b></div></div></div>';
  html += '<div class="card"><h2>⑦ 精神状态</h2><div style="display:flex;align-items:center;gap:10px"><div class="madnessText" style="flex:1;font-size:13px">'+madText(c)+'</div><button type="button" class="btnCureMad" style="background:var(--soft);border:none;color:#555;padding:6px 14px;border-radius:16px;cursor:pointer;font-size:12px;font-family:inherit">解除疯狂</button></div></div>';
  html += '<div class="card"><h2>④ 技能（★为本职）</h2>';
  html += '<div class="pointbar">'
    + '<div>职业技能点 <b class="occPts">—</b> <span class="lbl">（<span class="occFormula">先选职业</span>）</span>　已用 <b class="occUsed">0</b>　剩余 <b class="occLeft">—</b></div>'
    + '<div>兴趣点 <b class="intPts">—</b> <span class="lbl">（智力×2）</span>　已用 <b class="intUsed">0</b>　剩余 <b class="intLeft">—</b></div>'
    + '<div class="lbl" style="font-size:11px;line-height:1.6;margin-top:2px">职业点只能加在★本职技能上；兴趣点加在其余技能上。超出会标红。</div>'
    + '</div>';
  html += '<div style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap"><button type="button" class="btnFillBase" style="background:none;border:1px solid var(--line);color:#555;padding:7px 14px;border-radius:16px;cursor:pointer;font-size:12px;font-family:inherit">填入技能基础值</button></div>';
  html += '<div class="skillgrid">';
  SKILLS.forEach(s => { const isOcc = (c.occ_skills||[]).indexOf(s) >= 0; html += '<div class="skillrow'+(isOcc?' occ':'')+'" data-skill="'+s+'"><span class="sn">'+s+' <span class="st" style="'+(isOcc?'':'display:none')+'">★</span></span><button type="button" class="step" data-step="-5" data-skill="'+s+'">−</button><input type="number" data-skill="'+s+'" value="'+(c.skills[s]||0)+'"><button type="button" class="step" data-step="5" data-skill="'+s+'">＋</button></div>'; });
  html += '</div></div>';
  html += '<div class="card"><h2>⑤ 背景故事</h2><div class="grid2">';
  [['desc','个人描述'],['belief','思想/信念'],['people','重要之人'],['places','意义非凡之地'],['possessions','宝贵之物'],['traits','特质'],['scars','伤疤'],['phobias','恐惧症/躁狂症']].forEach(b => { html += '<div class="field"><label>'+b[1]+'</label><textarea data-bg="'+b[0]+'">'+esc(c.background[b[0]]||'')+'</textarea></div>'; });
  html += '</div></div>';
  html += '<div class="card"><h2>⑥ 武器表</h2><div class="weaponList"></div><button type="button" class="btnAddWeapon" style="background:none;border:1px dashed #dcdcdc;color:#777;padding:8px 16px;border-radius:16px;cursor:pointer;font-size:12px;font-family:inherit;margin-top:4px">＋ 添加武器</button></div>';
  html += '<div class="savebar"><button type="button" class="btnSaveChar">保存</button><button type="button" class="btnSetCur">设为当前卡</button><button type="button" class="btnDelChar">删除</button></div>';
  return html;
}
function updateDerived(panel, c) { const d = calcDerived(c.attributes); const set = (cls, v) => { const el = panel.querySelector('.'+cls); if (el) el.textContent = v; }; set('hpMax', d.hp_max); set('mpMax', d.mp_max); set('sanMax', d.san_max); set('dbVal', d.db); set('buildVal', d.build); set('movVal', d.mov); }
function updateSkillStars(panel, c) { panel.querySelectorAll('.skillrow').forEach(row => { const isOcc = (c.occ_skills||[]).indexOf(row.dataset.skill) >= 0; row.classList.toggle('occ', isOcc); const st = row.querySelector('.st'); if (st) st.style.display = isOcc ? 'inline' : 'none'; }); }
function renderWeapons(panel, c) { const wl = panel.querySelector('.weaponList'); if (!wl) return; wl.innerHTML = ''; (c.weapons||[]).forEach((w, idx) => { const row = document.createElement('div'); row.className = 'wrow'; row.innerHTML = '<input placeholder="武器名" value="'+esc(w.name||'')+'"><input placeholder="技能" value="'+esc(w.skill||'')+'" style="flex:0.6"><input placeholder="伤害" value="'+esc(w.damage||'')+'" style="flex:0.6"><input placeholder="备注" value="'+esc(w.note||'')+'"><button>✕</button>'; const ins = row.querySelectorAll('input'); ins[0].oninput = () => { w.name = ins[0].value; scheduleSave(); }; ins[1].oninput = () => { w.skill = ins[1].value; scheduleSave(); }; ins[2].oninput = () => { w.damage = ins[2].value; scheduleSave(); }; ins[3].oninput = () => { w.note = ins[3].value; scheduleSave(); }; row.querySelector('button').onclick = () => { c.weapons.splice(idx,1); renderWeapons(panel, c); scheduleSave(); }; wl.appendChild(row); }); }
function bindPanelEvents(panel, c) {
  const sel = panel.querySelector('.occSelect');
  if (c.info.occupation && !OCCUPATIONS[c.info.occupation]) { const opt = document.createElement('option'); opt.value = c.info.occupation; opt.textContent = c.info.occupation + '（自定义）'; sel.insertBefore(opt, sel.firstChild); }
  sel.value = c.info.occupation || '';
  function updateOccHint() { if (c.info.occupation && OCCUPATIONS[c.info.occupation]) panel.querySelector('.occHint').textContent = '信用评级：'+OCCUPATIONS[c.info.occupation].credit+'　｜　技能点：'+OCCUPATIONS[c.info.occupation].points; else if (c.info.occupation) panel.querySelector('.occHint').textContent = '自定义职业。'; else panel.querySelector('.occHint').textContent = '自定义职业：请自行填写职业名。'; }
  updateOccHint();
  sel.onchange = () => { const o = sel.value; if (OCCUPATIONS[o]) { c.info.occupation = o; c.occ_skills = OCCUPATIONS[o].skills.slice(); } else { c.info.occupation = ''; c.occ_skills = []; } updateOccHint(); updateSkillStars(panel, c); updatePoints(panel, c); scheduleSave(); };
  const cureBtn = panel.querySelector('.btnCureMad'); if (cureBtn) cureBtn.onclick = () => { c.madness = {type:'',symptom:'',rounds:0}; panel.querySelector('.madnessText').innerHTML = madText(c); scheduleSave(); };
  const fillBtn = panel.querySelector('.btnFillBase');
  if (fillBtn) fillBtn.onclick = () => {
    SKILLS.forEach(s => { const b = baseOf(s, c.attributes); if ((c.skills[s] || 0) < b) c.skills[s] = b; });
    panel.querySelectorAll('input[data-skill]').forEach(el => { el.value = c.skills[el.dataset.skill] || 0; });
    updatePoints(panel, c); scheduleSave();
  };
  panel.querySelectorAll('[data-info]').forEach(el => { el.oninput = () => { c.info[el.dataset.info] = el.value; scheduleSave(); }; });
  panel.querySelectorAll('[data-attr]').forEach(el => { el.oninput = () => { c.attributes[el.dataset.attr] = parseInt(el.value)||0; updateDerived(panel, c); updatePoints(panel, c); scheduleSave(); }; });
  panel.querySelectorAll('input[data-skill]').forEach(el => { el.oninput = () => { c.skills[el.dataset.skill] = parseInt(el.value)||0; updatePoints(panel, c); scheduleSave(); }; });
  panel.querySelectorAll('[data-bg]').forEach(el => { el.oninput = () => { c.background[el.dataset.bg] = el.value; scheduleSave(); }; });
  panel.querySelectorAll('.curHp, .curMp, .curSan').forEach(el => { const k = el.classList.contains('curHp') ? 'hp' : (el.classList.contains('curMp') ? 'mp' : 'san'); el.oninput = () => { c.cur[k] = parseInt(el.value)||0; scheduleSave(); }; });
  panel.querySelectorAll('.step').forEach(btn => { btn.onclick = () => { const step = parseInt(btn.dataset.step) || 0; const attrKey = btn.dataset.attr, skillKey = btn.dataset.skill; let inputEl = null; if (attrKey) inputEl = panel.querySelector('input[data-attr="'+attrKey+'"]'); if (skillKey) inputEl = panel.querySelector('input[data-skill="'+skillKey+'"]'); if (!inputEl) return; let v = parseInt(inputEl.value) || 0; v = Math.max(0, Math.min(99, v + step)); inputEl.value = v; if (attrKey) { c.attributes[attrKey] = v; updateDerived(panel, c); } if (skillKey) { c.skills[skillKey] = v; } updatePoints(panel, c); scheduleSave(); }; });
  renderWeapons(panel, c);
  panel.querySelector('.btnAddWeapon').onclick = () => { c.weapons.push({name:'',skill:'',damage:'',note:''}); renderWeapons(panel, c); scheduleSave(); };
  panel.querySelector('.btnSaveChar').onclick = () => { saveChars(true); alert('已保存'); };
  panel.querySelector('.btnSetCur').onclick = () => { charsData.current = c.id; showCurrentPanel(); renderCharList(); saveChars(false); alert('已设为当前卡'); };
  panel.querySelector('.btnDelChar').onclick = () => { deleteChar(c); };
  updatePoints(panel, c);
}
function buildPanel(c) { const panel = document.createElement('div'); panel.className = 'char-panel'; panel.dataset.cid = c.id; panel.style.display = 'none'; panel.innerHTML = panelHTML(c); bindPanelEvents(panel, c); return panel; }
function buildCharUI() { const main = document.getElementById('charMain'); main.innerHTML = ''; charPanels = {}; if (!charsData.characters.length) { main.innerHTML = '<p style="color:var(--dim);padding:10px;font-size:13px">点「新建角色卡」开始录入。</p>'; renderCharList(); return; } if (!charsData.current || !charsData.characters.find(c => c.id === charsData.current)) charsData.current = charsData.characters[0].id; charsData.characters.forEach(c => { const p = buildPanel(c); main.appendChild(p); charPanels[c.id] = p; }); showCurrentPanel(); renderCharList(); }
function showCurrentPanel() { Object.keys(charPanels).forEach(cid => { charPanels[cid].style.display = (cid === charsData.current) ? 'block' : 'none'; }); }
function renderCharList() { const el = document.getElementById('charList'); el.innerHTML = ''; charsData.characters.forEach(c => { const div = document.createElement('div'); div.className = 'char-item' + (c.id === charsData.current ? ' current' : ''); div.textContent = (c.info && c.info.name) || '（未命名）'; div.onclick = () => { charsData.current = c.id; showCurrentPanel(); renderCharList(); saveChars(false); document.getElementById('charMain').scrollTop = 0; }; el.appendChild(div); }); }
function deleteChar(c) { if (!confirm('确定删除这张角色卡？')) return; charsData.characters = charsData.characters.filter(x => x.id !== c.id); const panel = charPanels[c.id]; if (panel && panel.parentNode) panel.parentNode.removeChild(panel); delete charPanels[c.id]; if (charsData.current === c.id) charsData.current = charsData.characters[0] ? charsData.characters[0].id : null; if (!charsData.characters.length) document.getElementById('charMain').innerHTML = '<p style="color:var(--dim);padding:10px;font-size:13px">点「新建角色卡」开始录入。</p>'; showCurrentPanel(); renderCharList(); saveChars(false); }
async function loadChars() { const r = await fetch('/api/characters'); charsData = await r.json(); buildCharUI(); }
document.getElementById('btnNewChar').onclick = () => { const main = document.getElementById('charMain'); if (main.querySelector('p')) main.innerHTML = ''; const c = emptyChar(); charsData.characters.push(c); charsData.current = c.id; const panel = buildPanel(c); main.appendChild(panel); charPanels[c.id] = panel; showCurrentPanel(); renderCharList(); saveChars(false); main.scrollTop = 0; };

function loadCombat() { try { const c = JSON.parse(localStorage.getItem('cocCombat') || 'null'); if (c) combat = c; } catch(e) {} }
function saveCombat() { try { localStorage.setItem('cocCombat', JSON.stringify(combat)); } catch(e) {} }
function sortedParts() { return combat.participants.slice().sort((a,b) => b.dex - a.dex); }
function renderCombat() {
  const list = document.getElementById('combatList'); list.innerHTML = '';
  const sorted = sortedParts();
  document.getElementById('combatRound').textContent = '· 第 ' + combat.round + ' 轮';
  const acting = sorted[combat.turnIndex];
  document.getElementById('combatNow').textContent = acting ? ('当前行动：' + acting.name) : '';
  sorted.forEach((p, i) => {
    const div = document.createElement('div'); div.className = 'cpart' + (i === combat.turnIndex ? ' cur' : '');
    const crow = document.createElement('div'); crow.className = 'crow';
    const nm = document.createElement('span'); nm.className = 'cname'; nm.textContent = (i + 1) + '. ' + p.name;
    const btns = document.createElement('span'); btns.className = 'cbtn';
    const minus = document.createElement('button'); minus.textContent = 'HP−'; minus.onclick = () => { p.hp = Math.max(0, p.hp - 1); saveCombat(); renderCombat(); };
    const plus = document.createElement('button'); plus.textContent = 'HP＋'; plus.onclick = () => { p.hp = Math.min(p.hpMax, p.hp + 1); saveCombat(); renderCombat(); };
    const rm = document.createElement('button'); rm.className = 'del'; rm.textContent = '移除'; rm.onclick = () => { combat.participants = combat.participants.filter(x => x !== p); saveCombat(); renderCombat(); };
    btns.appendChild(minus); btns.appendChild(plus); btns.appendChild(rm);
    crow.appendChild(nm); crow.appendChild(btns);
    const meta = document.createElement('div'); meta.className = 'cmeta';
    meta.innerHTML = '<span>DEX <b>' + p.dex + '</b></span><span>HP <b>' + p.hp + '</b> / ' + p.hpMax + '</span>';
    div.appendChild(crow); div.appendChild(meta); list.appendChild(div);
  });
}
function statRow(label, value, unit, cid, key) {
  return '<div class="statrow"><span class="sl">'+label+'</span><span class="sv">'+value+(unit||'')+'</span><span class="sb">'
    + '<button data-cid="'+cid+'" data-key="'+key+'" data-delta="-5">−5</button>'
    + '<button data-cid="'+cid+'" data-key="'+key+'" data-delta="-1">−</button>'
    + '<button data-cid="'+cid+'" data-key="'+key+'" data-delta="1">＋</button>'
    + '<button data-cid="'+cid+'" data-key="'+key+'" data-delta="5">＋5</button>'
    + '</span></div>';
}
function renderStatus() {
  const c = charsData.characters.find(x => x.id === charsData.current) || charsData.characters[0];
  const box = document.getElementById('playerStats');
  if (!c) { box.innerHTML = '<p class="dimtxt">还没有角色卡。</p>'; }
  else {
    const d = calcDerived(c.attributes);
    box.innerHTML = statRow('HP', (c.cur.hp||0) + ' / ' + d.hp_max, '', c.id, 'hp')
      + statRow('MP', (c.cur.mp||0) + ' / ' + d.mp_max, '', c.id, 'mp')
      + statRow('SAN', (c.cur.san||0) + ' / ' + d.san_max, '', c.id, 'san')
      + statRow('幸运', c.attributes.LUCK||0, '', c.id, 'luck')
      + '<p class="dimtxt">'+esc((c.info && c.info.name) || '（未命名）')+'</p>';
  }
  const pb = document.getElementById('partnerStats');
  let pc = null;
  if (partnerCfg.enabled && partnerCfg.char_id) pc = charsData.characters.find(x => x.id === partnerCfg.char_id);
  if (!pc) { pb.innerHTML = '<p class="dimtxt">'+(partnerCfg.enabled ? '伙伴未绑定角色卡' : '伙伴未启用')+'</p>'; }
  else {
    const d = calcDerived(pc.attributes);
    pb.innerHTML = statRow('HP', (pc.cur.hp||0) + ' / ' + d.hp_max, '', pc.id, 'hp')
      + statRow('SAN', (pc.cur.san||0) + ' / ' + d.san_max, '', pc.id, 'san')
      + '<p class="dimtxt">'+esc((pc.info && pc.info.name) || '（未命名）')+'</p>';
  }
  renderCombat();
}
function adjustStat(cid, key, delta) {
  const c = charsData.characters.find(x => x.id === cid); if (!c) return;
  const d = calcDerived(c.attributes);
  if (key === 'hp') { const cur = (c.cur.hp||0) <= 0 ? d.hp_max : (c.cur.hp||0); c.cur.hp = Math.max(0, Math.min(d.hp_max, cur + delta)); }
  else if (key === 'mp') { c.cur.mp = Math.max(0, Math.min(d.mp_max, (c.cur.mp||0) + delta)); }
  else if (key === 'san') { const cur = (c.cur.san||0) <= 0 ? d.san_max : (c.cur.san||0); c.cur.san = Math.max(0, Math.min(d.san_max, cur + delta)); }
  else if (key === 'luck') { c.attributes.LUCK = Math.max(0, (c.attributes.LUCK||0) + delta); }
  saveChars(false);
  const p = charPanels[c.id];
  if (p) { const hpI = p.querySelector('.curHp'); if (hpI) hpI.value = c.cur.hp; const mpI = p.querySelector('.curMp'); if (mpI) mpI.value = c.cur.mp; const sanI = p.querySelector('.curSan'); if (sanI) sanI.value = c.cur.san; const lk = p.querySelector('input[data-attr="LUCK"]'); if (lk) lk.value = c.attributes.LUCK||0; updateDerived(p, c); updatePoints(p, c); }
  renderStatus();
}
document.getElementById('statusModal').addEventListener('click', (e) => {
  const btn = e.target.closest('button[data-key]'); if (btn) { adjustStat(btn.dataset.cid, btn.dataset.key, parseInt(btn.dataset.delta)); return; }
  if (e.target.id === 'statusModal') closeStatus();
});
function openStatus() { document.getElementById('statusModal').style.display = 'block'; renderStatus(); }
function closeStatus() { document.getElementById('statusModal').style.display = 'none'; }
document.getElementById('btnStatus').onclick = openStatus;
document.getElementById('btnCloseStatus').onclick = closeStatus;
document.getElementById('btnAddPart').onclick = () => { const name = document.getElementById('cAddName').value.trim(); const dex = parseInt(document.getElementById('cAddDex').value) || 0; const hp = parseInt(document.getElementById('cAddHp').value) || 10; if (!name) return; combat.participants.push({name:name, dex:dex, hp:hp, hpMax:hp}); document.getElementById('cAddName').value = ''; document.getElementById('cAddDex').value = ''; document.getElementById('cAddHp').value = ''; saveCombat(); renderCombat(); };
document.getElementById('btnAddSelf').onclick = () => { const c = charsData.characters.find(x => x.id === charsData.current) || charsData.characters[0]; if (!c) { alert('没有角色卡'); return; } const hpMax = Math.floor(((c.attributes.CON||0)+(c.attributes.SIZ||0))/10); combat.participants.push({name:(c.info.name||'调查员'), dex:(c.attributes.DEX||0), hp:(c.cur.hp||hpMax), hpMax:hpMax}); saveCombat(); renderCombat(); };
document.getElementById('btnNextTurn').onclick = () => { const n = combat.participants.length; if (n === 0) return; combat.turnIndex++; if (combat.turnIndex >= n) { combat.turnIndex = 0; combat.round++; } saveCombat(); renderCombat(); };
document.getElementById('btnNextRound').onclick = () => { combat.round++; combat.turnIndex = 0; saveCombat(); renderCombat(); };
document.getElementById('btnClearCombat').onclick = () => { if (!confirm('清空战斗？')) return; combat = {round:1, turnIndex:0, participants:[]}; saveCombat(); renderCombat(); };

const msgMenu = document.getElementById('msgMenu');
let lpTimer = null, lpMoved = false, lpStart = null;
function hideMenu() { msgMenu.style.display = 'none'; msgMenu.innerHTML = ''; }
function openMsgMenu(x, y, row) {
  const idx = row.dataset.idx !== undefined ? parseInt(row.dataset.idx) : NaN;
  const role = row.dataset.role; const raw = row.dataset.raw || '';
  const items = [];
  if (raw && role !== 'sys') items.push(['加入调查板', () => pinToBoard(raw)]);
  if (!isNaN(idx)) items.push(['编辑', () => editMsg(idx)]);
  if (role === 'kp' && idx === lastKpIdx) items.push(['重新 roll 这条', () => rerollMsg()]);
  if (!isNaN(idx)) items.push(['删除', () => delMsg(idx), 'danger']);
  if (!items.length) return;
  msgMenu.innerHTML = '';
  items.forEach(it => { const b = document.createElement('button'); b.textContent = it[0]; if (it[2]) b.className = it[2]; b.onclick = () => { hideMenu(); it[1](); }; msgMenu.appendChild(b); });
  msgMenu.style.display = 'block';
  const w = msgMenu.offsetWidth, h = msgMenu.offsetHeight;
  msgMenu.style.left = Math.min(x, window.innerWidth - w - 10) + 'px';
  msgMenu.style.top = Math.min(y, window.innerHeight - h - 10) + 'px';
}
document.addEventListener('click', (e) => { if (!msgMenu.contains(e.target)) hideMenu(); });
function pinToBoard(text) {
  const sel = prompt('把这条记入调查板哪一类？\n1=线索  2=NPC  3=目标  4=地点', '1');
  const map = {'1':'clues','2':'npcs','3':'goals','4':'places'};
  if (sel && map[sel]) { if (!board[map[sel]]) board[map[sel]] = []; board[map[sel]].push(cleanMd(text).trim()); saveBoard(); alert('已记入调查板（只有你自己能看到）'); }
}
async function editMsg(idx) {
  const r = await fetch('/api/session'); const s = await r.json();
  const cur = (s.recent || [])[idx];
  if (!cur) return;
  const nv = prompt('编辑这条消息', cur.content || '');
  if (nv === null) return;
  await fetch('/api/message/edit', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({index:idx, text:nv})});
  refreshChat();
}
async function delMsg(idx) {
  if (!confirm('删除这条消息？')) return;
  await fetch('/api/message/delete', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({index:idx})});
  refreshChat();
}
async function rerollMsg() {
  const typing = addTyping();
  const r = await fetch('/api/kp_reroll', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  await r.json();
  if (typing && typing.parentNode) typing.parentNode.removeChild(typing);
  refreshChat();
}
chatEl.addEventListener('pointerdown', (e) => {
  const row = e.target.closest('.msg-row'); if (!row) return;
  lpMoved = false; lpStart = {x: e.clientX, y: e.clientY, row: row};
  clearTimeout(lpTimer);
  lpTimer = setTimeout(() => { if (!lpMoved && lpStart) openMsgMenu(lpStart.x, lpStart.y, lpStart.row); }, 480);
});
chatEl.addEventListener('pointerup', () => clearTimeout(lpTimer));
chatEl.addEventListener('pointercancel', () => { clearTimeout(lpTimer); lpStart = null; });
chatEl.addEventListener('pointermove', (e) => { if (lpStart && (Math.abs(e.clientX - lpStart.x) > 8 || Math.abs(e.clientY - lpStart.y) > 8)) { lpMoved = true; clearTimeout(lpTimer); } });
chatEl.addEventListener('contextmenu', (e) => { const row = e.target.closest('.msg-row'); if (row) { e.preventDefault(); openMsgMenu(e.clientX, e.clientY, row); } });

async function loadPartnerGlobal() { const r = await fetch('/api/partner'); partnerCfg = await r.json(); }
async function loadPartner() { await loadPartnerGlobal(); document.getElementById('partnerEnabled').value = partnerCfg.enabled ? '1' : '0'; const sel = document.getElementById('partnerChar'); sel.innerHTML = ''; charsData.characters.forEach(c => { const opt = document.createElement('option'); opt.value = c.id; opt.textContent = ((c.info && c.info.name) || '（未命名）') + (c.id === charsData.current ? '（当前玩家卡）' : ''); sel.appendChild(opt); }); sel.value = partnerCfg.char_id || ''; document.getElementById('partnerPersona').value = partnerCfg.persona || ''; }
document.getElementById('partnerSaveBtn').onclick = async () => { const p = { enabled: document.getElementById('partnerEnabled').value === '1', char_id: document.getElementById('partnerChar').value, persona: document.getElementById('partnerPersona').value }; await fetch('/api/partner', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(p)}); partnerCfg = p; alert('伙伴设置已保存'); };

/* ===== 模组：导入 / 异步生成 ===== */
function bufToB64(buf) {
  const bytes = new Uint8Array(buf); let bin = ''; const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(bin);
}
document.getElementById('btnImportFile').onclick = () => document.getElementById('moduleFile').click();
document.getElementById('moduleFile').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  const st = document.getElementById('importStatus');
  const nm = f.name.toLowerCase();
  try {
    if (nm.endsWith('.pdf')) {
      st.textContent = '正在解析 PDF…大文件可能要等 10~60 秒';
      const buf = await f.arrayBuffer();
      const b64 = bufToB64(buf);
      const r = await fetch('/api/module/import_pdf', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name: f.name, data: b64})});
      if (!r.ok) { st.textContent = '服务器返回 ' + r.status + '，可能是文件太大或路径不对'; return; }
      const d = await r.json();

      if (!d.ok) { st.textContent = d.error || '解析失败'; return; }
      document.getElementById('moduleText').value = d.text || '';
      st.textContent = '已导入 ' + (d.name || f.name) + '，约 ' + (d.chars || 0) + ' 字（' + (d.engine || '') + '）。记得点「保存模组」。';
    } else {
      st.textContent = '正在读取文本…';
      const t = await f.text();
      document.getElementById('moduleText').value = t;
      st.textContent = '已导入 ' + f.name + '，约 ' + t.length + ' 字。记得点「保存模组」。';
    }
  } catch (err) {
    st.textContent = '导入失败：' + err;
  }
  e.target.value = '';
};
function pollPrepare() {
  if (prepareTimer) clearInterval(prepareTimer);
  const btn = document.getElementById('btnPrepareModule');
  const st = document.getElementById('prepareStatus');
  prepareTimer = setInterval(async () => {
    try {
      const r = await fetch('/api/module/job');
      const d = await r.json();
      if (d.running) {
        btn.textContent = '停止生成';
        btn.dataset.running = '1';
        st.textContent = (d.phase || '处理中') + (d.total ? '（' + d.step + ' / ' + d.total + '）' : '');
      } else {
        clearInterval(prepareTimer); prepareTimer = null;
        btn.textContent = '生成带团手册'; btn.dataset.running = '';
        if (d.done) {
          st.textContent = '生成完成。';
          document.getElementById('moduleNotes').textContent = d.notes || '（空）';
        } else if (d.cancelled) {
          st.textContent = '已停止生成。可以再点一次重来。';
        } else if (d.error) {
          st.textContent = '失败：' + d.error;
        } else {
          st.textContent = '';
        }
      }
    } catch (err) {
      clearInterval(prepareTimer); prepareTimer = null;
      btn.textContent = '生成带团手册'; btn.dataset.running = '';
      st.textContent = '查询状态失败：' + err;
    }
  }, 2000);
}
document.getElementById('btnPrepareModule').onclick = async () => {
  const btn = document.getElementById('btnPrepareModule');
  const st = document.getElementById('prepareStatus');
  if (btn.dataset.running) {
    await fetch('/api/module/cancel', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
    st.textContent = '正在停止…（当前这一段做完就停）';
    return;
  }
  const txt = document.getElementById('moduleText').value.trim();
  if (!txt) { st.textContent = '先导入或粘贴模组，并点「保存模组」。'; return; }
  st.textContent = '启动中…';
  const r = await fetch('/api/module/prepare', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  const d = await r.json();
  if (!d.started) { st.textContent = d.error || '无法启动（可能已经在生成中）'; return; }
  pollPrepare();
};
async function loadModule() {
  const r = await fetch('/api/module'); const m = await r.json();
  document.getElementById('moduleText').value = m.text || '';
  document.getElementById('moduleNotes').textContent = m.notes || '（还没有带团手册）';
  try { const pr = await fetch('/api/progress'); const pd = await pr.json(); document.getElementById('moduleProgress').textContent = pd.text || '（还没有进度记录。生成带团手册、正式开始跑团后，KP 会自动记录。）'; } catch(e) {}
  try { const sr = await fetch('/api/saves'); const sd = await sr.json(); const cur = (sd.saves||[]).find(s => s.current); document.getElementById('moduleTeam').textContent = cur ? ('当前团：' + cur.name) : ''; } catch(e) {}
  try {
    const jr = await fetch('/api/module/job'); const jd = await jr.json();
    if (jd.running) pollPrepare();
    else { const st = document.getElementById('prepareStatus'); if (st) st.textContent = ''; }
  } catch(e) {}
}
document.getElementById('btnSaveModule').onclick = async () => { const text = document.getElementById('moduleText').value; await fetch('/api/module/save', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text:text})}); alert('模组已保存到当前团'); };
document.getElementById('btnRefreshProgress').onclick = async () => {
  const box = document.getElementById('moduleProgress');
  const old = box.textContent;
  box.textContent = '正在让 KP 更新进度…';
  const r = await fetch('/api/progress/refresh', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  const data = await r.json();
  box.textContent = data.text || old;
  if (!data.ok && data.error) alert(data.error);
};
async function loadSaves() {
  const r = await fetch('/api/saves'); const data = await r.json();
  const el = document.getElementById('saveList'); el.innerHTML = '';
  if (!data.saves || !data.saves.length) { el.innerHTML = '<p style="color:var(--dim);font-size:13px">还没有存档。</p>'; return; }
  data.saves.forEach(s => {
    const div = document.createElement('div'); div.className = 'save-item' + (s.current ? ' cur' : '');
    const info = document.createElement('div'); info.className = 'info';
    let modLine = s.has_module ? ('模组：' + esc(s.module_preview || '（有内容）')) : '（无模组）';
    info.innerHTML = '<b>' + esc(s.name) + (s.current ? ' · 当前' : '') + '</b><span>' + esc(s.time) + '</span><span>' + s.count + '条消息</span>' + (s.summary ? '<br><span>' + esc(s.summary) + '</span>' : '') + '<span class="mod">' + modLine + '</span>';
    const sw = document.createElement('button'); sw.textContent = s.current ? '当前' : '切换'; if (s.current) sw.disabled = true; sw.onclick = async () => { await fetch('/api/saves/switch', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:s.id})}); location.reload(); };
    const mo = document.createElement('button'); mo.textContent = '模组'; mo.onclick = async () => { if (!s.current) { await fetch('/api/saves/switch', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:s.id})}); } await new Promise(res => setTimeout(res, 250)); goPage('Module'); };
    const rn = document.createElement('button'); rn.textContent = '重命名'; rn.onclick = async () => { const nn = prompt('新名称', s.name); if (nn === null) return; await fetch('/api/saves/rename', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:s.id, name:nn})}); loadSaves(); };
    const dl = document.createElement('button'); dl.className = 'del'; dl.textContent = '删除'; dl.onclick = async () => { if (!confirm('确定删除存档「' + s.name + '」？（记忆和模组都会删除）')) return; await fetch('/api/saves/delete', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:s.id})}); location.reload(); };
    div.appendChild(info); div.appendChild(sw); div.appendChild(mo); div.appendChild(rn); div.appendChild(dl); el.appendChild(div);
  });
}
document.getElementById('btnSaveNew').onclick = async () => { const name = document.getElementById('saveName').value.trim(); await fetch('/api/saves/new', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name:name})}); location.reload(); };
document.getElementById('btnExport').onclick = async () => { const r = await fetch('/api/export'); const data = await r.json(); const blob = new Blob([data.text || ''], {type:'text/plain;charset=utf-8'}); const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = '跑团记录_' + new Date().toISOString().slice(0,10) + '.txt'; a.click(); URL.revokeObjectURL(url); };
document.getElementById('btnBackup').onclick = async () => { const r = await fetch('/api/backup'); const data = await r.json(); const blob = new Blob([JSON.stringify(data, null, 2)], {type:'application/json'}); const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = 'CoC备份_' + new Date().toISOString().slice(0,10) + '.json'; a.click(); URL.revokeObjectURL(url); };
document.getElementById('btnRestore').onchange = async (e) => { const file = e.target.files[0]; if (!file) return; if (!confirm('导入会覆盖当前所有数据（团、角色卡、模组等），确定？')) { e.target.value = ''; return; } const text = await file.text(); let obj; try { obj = JSON.parse(text); } catch(err) { alert('文件不是有效的备份'); e.target.value = ''; return; } const r = await fetch('/api/restore', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(obj)}); const data = await r.json(); if (data.ok) { alert('已恢复，即将刷新'); location.reload(); } else { alert('恢复失败：' + (data.error||'未知')); e.target.value = ''; } };
async function loadCurrentTeamName() { try { const r = await fetch('/api/saves'); const d = await r.json(); const cur = (d.saves||[]).find(s => s.current); document.getElementById('curTeam').textContent = cur ? ('· ' + cur.name) : ''; } catch(e) {} }

function esc(s) { return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function autoGrow() { input.style.height = 'auto'; input.style.height = Math.min(120, input.scrollHeight) + 'px'; }

document.getElementById('btnKpReply').onclick = kpReply;
document.getElementById('btnPartner').onclick = partnerAct;
input.addEventListener('input', autoGrow);
input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } });

if ('serviceWorker' in navigator) { window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(()=>{}); }); }

(async () => {
  loadAppearance(); bindAppearanceControls(); loadCombat();
  await loadMeta(); await loadChars(); await loadPartnerGlobal(); await loadSession(); await loadConfig(); await loadBoard(); await loadCurrentTeamName();
})();
</script>
</body>
</html>'''

class Handler(BaseHTTPRequestHandler):
    def _json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _raw(self, text, ctype):
        data = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            data = HTML_PAGE.encode("utf-8")
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        elif self.path == "/manifest.json": self._raw(json.dumps(MANIFEST_JSON, ensure_ascii=False), "application/manifest+json; charset=utf-8")
        elif self.path == "/sw.js": self._raw(SW_JS, "application/javascript; charset=utf-8")
        elif self.path == "/icon.svg": self._raw(ICON_SVG, "image/svg+xml")
        elif self.path == "/api/config": self._json(load_config())
        elif self.path == "/api/meta": self._json({"skills": SKILLS_LIST, "occupations": OCCUPATIONS})
        elif self.path == "/api/characters": self._json(load_chars())
        elif self.path == "/api/session": self._json({"summary": session.get("summary", ""), "recent": session.get("recent", [])})
        elif self.path == "/api/saves": self._json(api_saves_list())
        elif self.path == "/api/module": self._json(load_module())
        elif self.path == "/api/module/job":
            self._json({"running": JOB["running"], "cancel": JOB["cancel"], "done": JOB["done"],
                        "cancelled": JOB["cancelled"], "phase": JOB["phase"], "step": JOB["step"],
                        "total": JOB["total"], "error": JOB["error"], "notes": JOB["notes"]})
        elif self.path == "/api/progress": self._json(get_progress())
        elif self.path == "/api/memory": self._json(get_memory())
        elif self.path == "/api/partner": self._json(load_partner())
        elif self.path == "/api/board": self._json(load_board())
        elif self.path == "/api/export": self._json(api_export())
        elif self.path == "/api/backup": self._json(build_backup())
        elif self.path == "/api/kp_persona": self._json(get_kp_persona())
        else: self._json({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try: data = json.loads(body.decode("utf-8"))
        except Exception: data = {}
        if self.path == "/api/config":
            cfg = load_config(); cfg.update(data); save_config(cfg); self._json({"ok": True})
        elif self.path == "/api/characters": save_chars(data); self._json({"ok": True})
        elif self.path == "/api/chat": self._json(handle_chat(data.get("text", ""), load_config()))
        elif self.path == "/api/kp_reply": self._json(kp_reply(load_config()))
        elif self.path == "/api/kp_reroll": self._json(kp_reroll(load_config()))
        elif self.path == "/api/partner": save_partner(data); self._json({"ok": True})
        elif self.path == "/api/partner_act": self._json({"reply": partner_act(load_config())})
        elif self.path == "/api/reset": reset_session(); self._json({"ok": True})
        elif self.path == "/api/saves/new": self._json(api_save_new(data.get("name", "")))
        elif self.path == "/api/saves/switch": self._json(api_save_switch(data.get("id", "")))
        elif self.path == "/api/saves/delete": self._json(api_save_delete(data.get("id", "")))
        elif self.path == "/api/saves/rename": self._json(api_save_rename(data.get("id", ""), data.get("name", "")))
        elif self.path == "/api/module/save": save_module_text(data.get("text", "")); self._json({"ok": True})
        elif self.path == "/api/module/import_pdf": self._json(import_pdf(data.get("name", ""), data.get("data", "")))
        elif self.path == "/api/module/prepare":
            if start_prepare_job(load_config()):
                self._json({"started": True})
            else:
                self._json({"started": False, "error": "已经在生成中了，请稍等或先点停止。"})
        elif self.path == "/api/module/cancel":
            JOB["cancel"] = True
            self._json({"ok": True})
        elif self.path == "/api/progress": self._json(set_progress(data.get("text", "")))
        elif self.path == "/api/progress/refresh": self._json(refresh_progress_now(load_config()))
        elif self.path == "/api/memory": self._json(set_memory(data.get("kp"), data.get("pl")))
        elif self.path == "/api/board": save_board(data); self._json({"ok": True})
        elif self.path == "/api/kp_persona": self._json(set_kp_persona(data.get("persona", "")))
        elif self.path == "/api/restore": self._json(restore_backup(data))
        elif self.path == "/api/models": self._json(list_models(data.get("base_url", ""), data.get("api_key", "")))
        elif self.path == "/api/test_conn": self._json(test_connection(data.get("base_url", ""), data.get("api_key", ""), data.get("model", "")))
        elif self.path == "/api/message/edit": self._json(edit_message(data.get("index"), data.get("text")))
        elif self.path == "/api/message/delete": self._json(delete_message(data.get("index")))
        else: self._json({"error": "not found"}, 404)

    def log_message(self, *args): pass

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close(); return ip
    except Exception: return None

if __name__ == "__main__":
    ensure_current_save(); load_session()
    ip = get_local_ip()
    print("=" * 46)
    print("  CoC AI 跑团助手 已启动（第三十二版 v32）")
    print(f"  端口：{PORT}")
    if ip: print(f"  局域网手机访问：http://{ip}:{PORT}  (需同一WiFi)")
    print("  关闭本窗口即退出程序")
    print("=" * 46)
    try: HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except OSError as e:
        print(f"启动失败：{e}")
        print("通常是端口被占用。")
        input("按回车退出...")
