"""洛克王国官方论坛的站点登记与 URL 构造(V3.3)。

论坛是 Discuz! X3。地址形态:
    分类页  forum.php?mod=forumdisplay&fid=40&filter=typeid&typeid=8[&page=N]
    主题页  forum.php?mod=viewthread&tid=XXXXXX[&page=N]

重要: 论坛是腾讯游戏官方论坛, 但**里面每一个用户发帖都不自动具备官方权威性**。
来源等级按作者身份逐条判定(见 knowledge/community_schema.py 的 LEVEL_* 定义)。
"""

from __future__ import annotations

from typing import Dict, List, Tuple

#: 论坛根地址。
FORUM_BASE = "https://17roco.gamebbs.qq.com/"

#: 版块 fid(游戏服务区)与筛选分类 typeid(攻略)。
CATEGORY_FID = "40"
CATEGORY_TYPEID = "8"

#: 同一主机两次请求的最小间隔(秒), 按任务书要求不小于 2 秒。
MIN_INTERVAL_SECONDS = 2.0

#: 单次请求超时(秒)。
DEFAULT_TIMEOUT = 30

#: 失败重试次数。
DEFAULT_RETRIES = 2


def category_url(page: int = 1, fid: str = CATEGORY_FID,
                 typeid: str = CATEGORY_TYPEID) -> str:
    """分类页地址。"""
    url = (FORUM_BASE + "forum.php?mod=forumdisplay&fid=" + str(fid)
           + "&filter=typeid&typeid=" + str(typeid))
    if page and int(page) > 1:
        url += "&page=" + str(int(page))
    return url


def thread_url(tid: str, page: int = 1) -> str:
    """主题详情页地址。"""
    url = FORUM_BASE + "forum.php?mod=viewthread&tid=" + str(tid)
    if page and int(page) > 1:
        url += "&page=" + str(int(page))
    return url


#: 首批重点主题(任务书指定)。采集前必须先核对标题是否匹配, 不匹配要如实记录。
TARGET_THREADS: Tuple[Dict[str, str], ...] = (
    {"tid": "152843", "expected": "宠物技能与血脉效果解析",
     "note": "版主团测试帖, 宠物技能与血脉效果解析"},
    {"tid": "166550", "expected": "12月31日宠物技能调整公告",
     "note": "官方技能调整公告, 技能版本历史的关键来源"},
    {"tid": "166541", "expected": "洛克王国1月1日更新速递",
     "note": "官方更新速递, 含天梯系别与禁赛宠物"},
    {"tid": "159132", "expected": "天梯助手",
     "note": "天梯规则辅助帖"},
    {"tid": "157483", "expected": "系别助手",
     "note": "系别规则辅助帖"},
    {"tid": "166455", "expected": "特殊胜利结算攻略",
     "note": "战斗规则/结算攻略"},
)

TARGET_TIDS = tuple(item["tid"] for item in TARGET_THREADS)


__all__ = ["FORUM_BASE", "CATEGORY_FID", "CATEGORY_TYPEID", "MIN_INTERVAL_SECONDS",
           "DEFAULT_TIMEOUT", "DEFAULT_RETRIES", "category_url", "thread_url",
           "TARGET_THREADS", "TARGET_TIDS"]
