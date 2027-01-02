"""把公开网页的 HTML 解析成标准结构。

全部为纯函数(HTML 字符串 -> 列表/字典), 可用快照离线测试。

解析目标:
    * 洛克小册子(C 级资料站): 精灵卡片 / 技能卡片 / 精灵详情 / 技能详情;
    * 4399(C 级社区站): 旧版属性相克表(带明确表头) / 新版属性相克表(图片单元格) /
      宠物大全的"名称-系别"对照;
    * 官方更新速递(A 级): 系别名单 / 禁赛宠物 / 天气 / 异常状态 / 战斗规则线索。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sources.public_page_reader import strip_tags

# ---------- 通用 ----------

_CARD_MARK = '<div class="position-relative">'
_ID_RE = re.compile("/(spirit|skill)_info\\.php\\?id=(\\d+)", re.I)


def _cards(html: str) -> List[str]:
    """切出 dvg 的卡片块。

    用标记切分而不是前瞻正则, 否则每页最后一张卡片会被漏掉。
    """
    if _CARD_MARK not in html:
        return []
    return html.split(_CARD_MARK)[1:]


def _element_ids(chunk: str) -> List[int]:
    """从卡片里取系别 id(sx 值)。"""
    ids = []
    for m in re.finditer(r"spirits\.php\?sx=(\d+)", chunk):
        v = int(m.group(1))
        if v not in ids:
            ids.append(v)
    return ids


def _element_names(chunk: str) -> List[str]:
    """从卡片里取系别名。"""
    names = []
    for m in re.finditer(r"spirits\.php\?sx=\d+'[^>]*>.*?<img[^>]*/>([^<]+)</a>", chunk, re.S):
        n = strip_tags(m.group(1)).strip()
        if n and n not in names:
            names.append(n)
    return names


def _stat(chunk: str, label: str) -> Optional[int]:
    m = re.search(label + r"[:：]?\s*(-?\d+)", chunk)
    return int(m.group(1)) if m else None


# ---------- 洛克小册子: 精灵卡片 ----------

STAT_LABELS = {"hp": "精力", "physical_attack": "物攻", "physical_defense": "物防",
               "speed": "速度", "magic_attack": "魔攻", "magic_defense": "魔防"}


def parse_dvg_spirit_cards(html: str) -> List[Dict[str, Any]]:
    """解析精灵列表页卡片。"""
    out = []
    for card in _cards(html):
        m = _ID_RE.search(card)
        if not m or m.group(1).lower() != "spirit":
            continue
        sid = int(m.group(2))
        name_m = re.search(r'/spirit_info\.php\?id=\d+"[^>]*>\s*([^<]+)', card)
        name = strip_tags(name_m.group(1)) if name_m else ""
        group_m = re.search(r'spirits\.php\?zb=(\d+)"[^>]*>.*?/>([^<]+)</a>', card, re.S)
        stats = {}
        for key, label in STAT_LABELS.items():
            stats[key] = _stat(card, label)
        out.append({
            "entity_type": "spirit",
            "entity_id": str(sid),
            "name": name,
            "element_ids": _element_ids(card),
            "element_names": _element_names(card),
            "group_id": int(group_m.group(1)) if group_m else None,
            "group_name": strip_tags(group_m.group(2)) if group_m else "",
            "stats": stats,
        })
    return out


# ---------- 洛克小册子: 技能卡片 ----------

def parse_dvg_skill_cards(html: str) -> List[Dict[str, Any]]:
    """解析技能列表页卡片。"""
    out = []
    for card in _cards(html):
        m = _ID_RE.search(card)
        if not m or m.group(1).lower() != "skill":
            continue
        sid = int(m.group(2))
        name_m = re.search(r'/skill_info\.php\?id=\d+"[^>]*>\s*([^<]+)', card)
        name = strip_tags(name_m.group(1)) if name_m else ""
        type_m = re.search(r"([\u4e00-\u9fa5]{1,3})系(物理|魔法|变化)", card)
        type_text = strip_tags(type_m.group(0)) if type_m else ""
        skill_type = ""
        if type_text.endswith("物理"):
            skill_type = "physical"
        elif type_text.endswith("魔法"):
            skill_type = "magic"
        elif type_text.endswith("变化"):
            skill_type = "status"
        power_txt = re.search(r"威力[:：]\s*(--|\d+)", card)
        pp_m = re.search(r"PP[:：]\s*(--|\d+)", card)
        sp_m = re.search(r"速度[:：]\s*(--|\d+)", card)
        desc_m = re.search(r'<div class="tw-text-gray-500 font-12[^"]*"[^>]*>\s*<span>(.*?)</span>', card, re.S)
        out.append({
            "entity_type": "skill",
            "entity_id": str(sid),
            "name": name,
            "element_ids": _element_ids(card),
            "element_names": _element_names(card),
            "type_text": type_text,
            "skill_type": skill_type,
            "power": None if (not power_txt or power_txt.group(1) == "--") else int(power_txt.group(1)),
            "power_raw": power_txt.group(1) if power_txt else None,
            "pp": None if (not pp_m or pp_m.group(1) == "--") else int(pp_m.group(1)),
            "pp_raw": pp_m.group(1) if pp_m else None,
            "speed": None if (not sp_m or sp_m.group(1) == "--") else int(sp_m.group(1)),
            "speed_raw": sp_m.group(1) if sp_m else None,
            "description": strip_tags(desc_m.group(1)) if desc_m else "",
        })
    return out


# ---------- 洛克小册子: 详情页 ----------

def parse_dvg_skill_detail(html: str) -> Dict[str, Any]:
    """解析技能详情页(补充威力/PP/速度/效果/拥有者)。"""
    out: Dict[str, Any] = {"entity_type": "skill"}
    m = re.search(r"/skill_info\.php\?id=(\d+)", html)
    if m:
        out["entity_id"] = m.group(1)
    nm = re.search(r'<div class="tw-text-gray-500 font-12[^"]*"[^>]*>\s*<span>(.*?)</span>', html, re.S)
    if nm:
        out["description"] = strip_tags(nm.group(1))
    for key, pat in (("power", r"威力[:：]\s*(--|\d+)"), ("pp", r"PP[:：]\s*(--|\d+)"),
                     ("speed", r"速度[:：]\s*(--|\d+)")):
        mm = re.search(pat, html)
        out[key + "_raw"] = mm.group(1) if mm else None
        out[key] = None if (not mm or mm.group(1) == "--") else int(mm.group(1))
    owners = []
    for om in re.finditer(r'/spirit_info\.php\?id=(\d+)"[^>]*>\s*([^<]+)', html):
        owners.append({"spirit_id": om.group(1), "name": strip_tags(om.group(2))})
    out["owners"] = owners
    return out


def parse_dvg_spirit_detail(html: str) -> Dict[str, Any]:
    """解析精灵详情页(种族值/极限/进化链/获取方式/参考配招)。"""
    out: Dict[str, Any] = {"entity_type": "spirit"}
    m = re.search(r"/spirit_info\.php\?id=(\d+)", html)
    if m:
        out["entity_id"] = m.group(1)
    flat = strip_tags(html)
    for key, label in STAT_LABELS.items():
        out.setdefault("stats", {})[key] = _stat(flat, label)
    evo = []
    for em in re.finditer(r"ID[:：]\s*(\d+)", flat):
        evo.append({"spirit_id": em.group(1)})
    out["evolution_chain_ids"] = evo
    for key, label in (("height", "身高"), ("weight", "体重"), ("color", "颜色"),
                       ("habitat", "住处"), ("catch_rate", "捕捉分类"),
                       ("exp_type", "经验类型")):
        vm = re.search(label + r"[:：]\s*([^\s\n]{1,24})", flat)
        out[key] = strip_tags(vm.group(1)) if vm else None
    gm = re.search(r"简介[:：]\s*([^\n]{1,300})", flat)
    out["description"] = gm.group(1).strip() if gm else ""
    return out


# ---------- 4399 属性相克 ----------

def parse_4399_old_type_chart(html: str) -> List[Dict[str, Any]]:
    """解析 4399 旧版属性相克表(带明确表头: 属性 / 攻击效果克制 / 攻击效果抵抗)。"""
    tables = re.findall(r"<table.*?</table>", html, re.S | re.I)
    rows = []
    for table in tables:
        table_rows = []
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S | re.I):
            cells = [strip_tags(c) for c in
                     re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S | re.I)]
            if len(cells) >= 3:
                table_rows.append(cells)
        if any(c and c[0] == "属性" for c in table_rows):
            rows = table_rows
            break
    header_idx = None
    for i, c in enumerate(rows):
        if c and c[0] == "属性":
            header_idx = i
            break
    if header_idx is None:
        return []
    out = []
    for cells in rows[header_idx + 1:]:
        if not cells or not cells[0]:
            continue
        element = cells[0]
        counters = [] if cells[1] in ("-", "") else [x for x in cells[1].split("-") if x]
        resists = [] if cells[2] in ("-", "") else [x for x in cells[2].split("-") if x]
        out.append({
            "entity_type": "type_relation",
            "element": element,
            "counters": counters,
            "resists": resists,
            "semantics": "page_header_verified",
            "semantics_note": "页面表头明确: 第2列=攻击效果克制, 第3列=攻击效果抵抗",
        })
    return out


_NEW_IMG = re.compile(r"images/sx2/([a-z]+)\.gif")


def parse_4399_new_type_chart(html: str) -> List[Dict[str, Any]]:
    """解析 4399 新版属性相克表(图片单元格)。

    页面把每个系别做成 2 行 3 列表: 第 1 行标注"攻击方", 第 2 行标注"被攻击方"。
    页面本身没有文字图例, 因此方向需与旧版表交叉验证;
    这里只按"页面单元格"如实记录, 方向标记由调用方结合验证结论决定。
    """
    out = []
    for table in re.findall(r"<table.*?</table>", html, re.S | re.I):
        rows = []
        for row in re.findall(r"<tr.*?</tr>", table, re.S | re.I):
            cells = [_NEW_IMG.findall(c) for c in
                     re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
            rows.append(cells)
        if len(rows) < 2 or len(rows[0]) < 3 or len(rows[1]) < 3:
            continue
        if len(rows[0][1]) != 1 or len(rows[1][1]) != 1:
            continue
        element = rows[0][1][0]
        out.append({
            "entity_type": "type_relation_observed",
            "element": element,
            "row1_label": "attacker_view",
            "row1_resist": rows[0][0],
            "row1_counter": rows[0][2],
            "row2_label": "defender_view",
            "row2_resist": rows[1][0],
            "row2_counter": rows[1][2],
            "semantics": "page_cell_labels_only",
        })
    return out


# ---------- 4399 宠物大全 ----------

_P4399_PET = re.compile(r'<a[^>]+href="([^"]*luokechongwu/([a-z]+)/[^"]+\.html)"[^>]*>(.*?)</a>', re.S)


def parse_4399_pet_index(html: str) -> List[Dict[str, Any]]:
    """解析宠物大全索引: 取出 (名称, 系别路径段)。"""
    out = []
    seen = set()
    for m in _P4399_PET.finditer(html):
        url = m.group(1)
        seg = m.group(2)
        name = strip_tags(m.group(3)).strip()
        if not name or (name, seg) in seen:
            continue
        seen.add((name, seg))
        out.append({
            "entity_type": "spirit",
            "name": name,
            "element_segment": seg,
            "url": url,
        })
    return out


# ---------- 官方更新速递 ----------

_ELEMENT_NAME = re.compile(r"([\u4e00-\u9fa5]{1,4})系")

STATUS_KEYWORDS = ("中毒", "睡眠", "烧伤", "冰冻", "麻醉",
                   "寄生", "混乱", "死亡", "麻痹", "冻住")
WEATHER_KEYWORDS = ("暴晒", "横雨", "小雨", "雨天", "大雨",
                    "霜冰", "雪天", "高温", "特效气候",
                    "干燥", "晴朗", "雷暴", "伏天", "暗暗")


def parse_official_update_brief(html: str) -> Dict[str, Any]:
    """解析官方更新速递正文, 抽出系别名单、禁赛宠物、天气与异常状态线索。"""
    text = strip_tags(html)
    out: Dict[str, Any] = {"entity_type": "official_brief"}
    out["participating_elements"] = []
    for m in re.finditer(r"参赛系别[:：]\s*([^\n。]+)", text):
        for name in _ELEMENT_NAME.findall(m.group(1)):
            if name not in out["participating_elements"]:
                out["participating_elements"].append(name)
    banned = []
    for m in re.finditer(r"禁赛宠物[:：]\s*([^\n。]+)", text):
        for name in re.split(r"[；，;,\s]+", m.group(1)):
            name = name.strip()
            if name and name not in banned:
                banned.append(name)
    out["banned_spirits"] = banned
    out["status_mentions"] = [w for w in STATUS_KEYWORDS if w in text]
    out["weather_mentions"] = [w for w in WEATHER_KEYWORDS if w in text]
    ev = re.search(r"场景上架\s*([^\n]{0,200})", text)
    out["scene_note"] = ev.group(1).strip() if ev else ""
    return out


__all__ = ["parse_dvg_spirit_cards", "parse_dvg_skill_cards", "parse_dvg_skill_detail",
           "parse_dvg_spirit_detail", "parse_4399_old_type_chart", "parse_4399_new_type_chart",
           "parse_4399_pet_index", "parse_official_update_brief", "STAT_LABELS"]
