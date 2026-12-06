# -*- coding: utf-8 -*-
"""
lyrics_semantics.py — 逐句理解歌词，给出场景 / 表情 / 动作 / 道具。

纯本地规则引擎，不依赖云服务：
- 先看 config 里显式写的 scenes.mapping / semantics 覆盖；
- 再看场景包自己的 keywords；
- 再按语义类别打分（海、夜、爱、城市、回忆…）；
- 表情/动作按关键词加权，并处理「不 / 没 / 别」等否定；
- 动作和表情互相配合（拥抱→开心，哭→难过，跳→开心）。

返回：
  {
    "scene": "seaside-diorama",
    "expr": "happy",
    "action": "wave",
    "prop": "photo",
    "match": {"scene": "海边", "expr": "开心", "action": "挥手"}
  }
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- 语义词典

SCENE_CATEGORIES = {
    "sea": ["海", "海边", "浪", "沙滩", "潮", "贝壳", "海风", "港口", "船", "蓝"],
    "night": ["夜", "星", "星空", "月", "晚", "灯", "梦", "窗"],
    "fun": ["烟花", "摩天轮", "游乐园", "旋转", "乐园", "灯会", "嘉年华"],
    "love": ["爱", "心动", "喜欢", "甜", "拥抱", "吻", "玫瑰", "心"],
    "park": ["彩虹", "公园", "花", "春天", "晴天", "草地", "风筝", "树"],
    "city": ["城市", "街", "楼", "霓虹", "地铁", "下班", "路口", "人海", "车"],
    "home": ["房间", "家", "床", "桌", "窗台", "沙发", "门口", "厨房"],
    "memory": ["回忆", "照片", "信", "从前", "过去", "旧", "曾经", "记忆"],
}

CATEGORY_SCENE = {
    "sea": "sea",
    "night": "window",
    "fun": "window",
    "love": "room",
    "park": "room",
    "city": "window",
    "home": "room",
    "memory": "wall",
}

EXPR_WORDS = {
    "happy": ["爱", "喜欢", "开心", "快乐", "笑", "甜", "幸福", "温暖", "阳光",
              "美", "梦", "抱", "亲", "吻", "陪", "一起", "彩虹", "希望", "亮",
              "晚霞", "夕阳", "日落", "花", "春天"],
    "sad": ["难过", "伤心", "哭", "泪", "痛", "离开", "再见", "告别", "遗憾",
            "错过", "失去", "孤独", "寂寞", "碎", "冷", "雨", "黑", "远", "忘", "伤"],
    "shy": ["害羞", "脸红", "偷偷", "心跳", "靠近", "想你", "想起", "思念", "喜欢",
            "温柔", "低头", "心动"],
    "surprised": ["突然", "惊", "醒", "炸", "烟花", "亮", "发现", "竟然",
                  "瞬间", "一瞬"],
}

ACTION_WORDS = {
    "walk": ["走", "离开", "出发", "路", "街", "远行", "流浪", "散步", "路过", "走远"],
    "jump": ["跳", "蹦", "舞", "飞", "奔跑", "跑", "旋转", "转圈"],
    "hug": ["抱", "拥", "靠", "依偎", "牵", "握", "搂"],
    "hold": ["拿", "捧", "照片", "相片", "书", "信", "花", "伞", "礼物", "杯"],
    "sit": ["坐", "等", "发呆", "停留", "守候"],
    "wave": ["挥手", "再见", "拜拜", "告别", "送别", "目送"],
}

PROP_WORDS = {
    "photo": ["照片", "相片", "合影"],
    "flower": ["花", "玫瑰", "鲜花"],
    "letter": ["信", "信纸", "明信片"],
    "star": ["星", "星星", "流星"],
    "shell": ["贝壳", "海螺"],
    "heart": ["心", "爱"],
}

NEGATIONS = ("不", "没", "没有", "别", "未", "无", "不再", "从未")

# 短词容易误伤：烟花里的「花」、心跳里的「跳」、开心里的「心」……
EXCLUDE_CONTEXTS = {
    "跳": ["心跳"],
    "花": ["烟花", "浪花", "雪花", "眼花", "花火"],
    "心": ["开心", "关心", "担心", "小心", "中心", "信心", "耐心", "决心", "安心", "用心", "心情"],
    "信": ["相信", "自信", "信心", "信任", "信号"],
    "家": ["大家", "国家", "人家", "专家", "作家", "画家", "科学家"],
    "海": ["人海", "海报"],
    "抱": ["抱歉"],
    "笑": ["嘲笑", "冷笑"],
    "痛": ["痛快"],
}


# ---------------------------------------------------------------- 工具

def _occurs(text: str, word: str) -> list[int]:
    out = []
    i = text.find(word)
    while i >= 0:
        ctx = text[max(0, i - 2):i + len(word) + 2]
        if not any(ex in ctx for ex in EXCLUDE_CONTEXTS.get(word, ())):
            out.append(i)
        i = text.find(word, i + 1)
    return out


def _negated(text: str, idx: int) -> bool:
    prefix = text[max(0, idx - 2):idx]
    return any(n in prefix for n in NEGATIONS)


def _hit(text: str, word: str) -> bool:
    return any(not _negated(text, i) for i in _occurs(text, word))


def _score(text: str, rules: dict, invert_negation: bool = False) -> tuple[dict, dict]:
    scores = {}
    hits = {}
    for label, words in rules.items():
        for w in sorted(words, key=len, reverse=True):
            for idx in _occurs(text, w):
                neg = _negated(text, idx)
                if neg and not invert_negation:
                    continue
                target = label
                if neg and invert_negation:
                    # 开心 → 难过，难过 → 开心
                    if label == "happy":
                        target = "sad"
                    elif label == "sad":
                        target = "happy"
                    elif label == "shy":
                        target = "sad"
                scores[target] = scores.get(target, 0) + len(w) + 1
                hits.setdefault(target, [])
                if target != label:
                    hits[target].append("不" + w)
                else:
                    hits[target].append(w)
    return scores, hits


def _best(scores: dict, order: list[str], default: str) -> str:
    if not scores:
        return default
    return max(order, key=lambda k: scores.get(k, -1))


def analyze(text: str, cfg: dict | None = None, scene_packs: dict | None = None) -> dict:
    text = (text or "").strip()
    cfg = cfg or {}
    scene_packs = scene_packs or {}
    scfg = cfg.get("scenes") or {}
    sem_cfg = cfg.get("semantics") or {}

    # 1) 显式配置：semantics.scene > scenes.mapping > 场景包 keywords
    scene = None
    scene_hit = ""
    for kw, sid in (sem_cfg.get("scene") or {}).items():
        if kw and _hit(text, kw):
            scene, scene_hit = str(sid), kw
            break
    if scene is None:
        for kw, sid in (scfg.get("mapping") or {}).items():
            if kw and _hit(text, kw):
                scene, scene_hit = str(sid), kw
                break
    if scene is None:
        for sid, meta in scene_packs.items():
            for kw in meta.get("keywords") or []:
                if kw and _hit(text, kw):
                    scene, scene_hit = sid, kw
                    break
            if scene:
                break

    # 2) 语义场景打分
    if scene is None:
        scores, hits = _score(text, SCENE_CATEGORIES)
        cat = _best(scores, list(SCENE_CATEGORIES), "")
        if cat:
            scene = CATEGORY_SCENE.get(cat, "room")
            scene_hit = hits.get(cat, [""])[0]
        else:
            scene = scfg.get("default") or "room"

    # 3) 表情
    expr = None
    expr_hit = ""
    for kw, val in (sem_cfg.get("expression") or {}).items():
        if kw and _hit(text, kw):
            expr, expr_hit = str(val), kw
            break
    if expr is None:
        scores, hits = _score(text, EXPR_WORDS, invert_negation=True)
        expr = _best(scores, ["sad", "happy", "shy", "surprised"], "neutral")
        expr_hit = (hits.get(expr) or [""])[0]

    # 4) 动作
    action = None
    action_hit = ""
    for kw, val in (sem_cfg.get("action") or {}).items():
        if kw and _hit(text, kw):
            action, action_hit = str(val), kw
            break
    if action is None:
        scores, hits = _score(text, ACTION_WORDS)
        action = _best(scores, ["wave", "hug", "hold", "jump", "walk", "sit"], "idle")
        action_hit = (hits.get(action) or [""])[0]

    # 5) 动作与表情配合
    if action in ("hug",) and expr == "neutral":
        expr, expr_hit = "happy", "拥抱"
    elif action == "wave" and expr == "neutral":
        expr, expr_hit = "happy", "挥手"
    elif action == "jump" and expr not in ("sad",):
        expr, expr_hit = "happy", "跳跃"
    elif action == "sit" and expr == "neutral":
        expr = "sad" if any(w in text for w in ("等", "守候", "发呆")) else "neutral"

    # 6) 道具
    prop = None
    prop_hit = ""
    for kw, val in (sem_cfg.get("prop") or {}).items():
        if kw and _hit(text, kw):
            prop, prop_hit = str(val), kw
            break
    if prop is None:
        scores, hits = _score(text, PROP_WORDS)
        prop = _best(scores, list(PROP_WORDS), "")
        prop_hit = (hits.get(prop) or [""])[0] if prop else ""
    if prop and action not in ("hold", "hug"):
        # 没有拿/抱的动作时，道具不强行出现
        prop = None
        prop_hit = ""

    return {
        "scene": scene or (scfg.get("default") or "room"),
        "expr": expr or "neutral",
        "action": action or "idle",
        "prop": prop,
        "match": {
            "scene": scene_hit,
            "expr": expr_hit,
            "action": action_hit,
            "prop": prop_hit,
        },
    }
