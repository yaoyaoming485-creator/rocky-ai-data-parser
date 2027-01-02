"""来源站点登记表: 每个被采集的公开站点都必须在这里登记。

来源等级(任务书定义):
    A —— 经典洛克王国官方页游网站 / 官方公告 / 官方更新说明;
    B —— 其他明确属于官方发布渠道的公开资料;
    C —— 社区与资料站整理, 只能补充与交叉验证, 不能覆盖 A 级。

硬约束:
    * game != "classic" 的站点(例如《洛克王国:世界》手游)与经典页游数据不得混用;
    * 每个站点必须写清采集入口, 采集器只允许访问本表登记的域名。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

LEVEL_A = "A"
LEVEL_B = "B"
LEVEL_C = "C"

GAME_CLASSIC = "classic"


@dataclass(frozen=True)
class Site:
    """一个被采集的公开站点。"""

    site_id: str
    name: str
    base_url: str
    source_level: str
    kind: str
    description: str
    entry_paths: Tuple[str, ...] = ()
    game: str = GAME_CLASSIC

    def url(self, path: str = "") -> str:
        if not path:
            return self.base_url
        return self.base_url.rstrip("/") + "/" + path.lstrip("/")

    def query(self, qs: str) -> str:
        """拼接查询串(不是路径段)。"""
        sep = "&" if "?" in self.base_url else "?"
        return self.base_url + sep + qs


SITES: Dict[str, Site] = {
    "official_home": Site(
        site_id="official_home",
        name="洛克王国官方网站(经典页游)",
        base_url="https://17roco.qq.com/",
        source_level=LEVEL_A,
        kind="site_home",
        description="经典洛克王国官网首页。站点导航为 Flash, DOM 里没有栏目链接, 需通过公告频道进入。",
        entry_paths=("webplat/info/news_version3/397/11016/11018/m8583/list_1.shtml",),
    ),
    "official_news_index": Site(
        site_id="official_news_index",
        name="洛克新闻列表(官方)",
        base_url="https://roco.qq.com/webplat/info/news_version3/397/11016/11018/m8583/",
        source_level=LEVEL_A,
        kind="channel_index",
        description="官方公告频道首页, 列出更新速递条目。",
        entry_paths=("list_1.shtml",),
    ),
    "official_update_brief": Site(
        site_id="official_update_brief",
        name="洛克王国更新速递(官方公告)",
        base_url="https://roco.qq.com/webplat/info/news_version3/397/11016/11018/m8584/",
        source_level=LEVEL_A,
        kind="article",
        description="每周更新速递, 含本周参赛系别、禁赛宠物列表、场景与活动说明。是属性(系别)归属的官方级证据来源之一。",
    ),
    "dvg_skills": Site(
        site_id="dvg_skills",
        name="洛克小册子 - 技能数据(C 级资料站)",
        base_url="https://roco.dvg.cn/skills.php",
        source_level=LEVEL_C,
        kind="skill_list",
        description="按系别(sx=1..21, 与客户端 PropertyDes 的 21 项一一对应)与类型(lx=1..3)分页列出技能, 字段含编号/名称/系别/类型/威力/PP/速度/效果。编号与客户端技能 ID 同源。",
        entry_paths=("sx=1", "sx=21", "lx=1", "lx=2", "lx=3"),
    ),
    "dvg_skill_detail": Site(
        site_id="dvg_skill_detail",
        name="洛克小册子 - 技能详情(C 级资料站)",
        base_url="https://roco.dvg.cn/skill_info.php",
        source_level=LEVEL_C,
        kind="skill_detail",
        description="单技能详情页, 含威力/PP/速度/效果与拥有该技能的精灵清单。",
    ),
    "dvg_spirits": Site(
        site_id="dvg_spirits",
        name="洛克小册子 - 宠物图鉴(C 级资料站)",
        base_url="https://roco.dvg.cn/spirits.php",
        source_level=LEVEL_C,
        kind="spirit_list",
        description="按系别分页列出精灵, 字段含编号/名称/系别(sx)/组别(zb)/精力/物攻/物防/速度/魔攻/魔防。编号与客户端精灵 ID 同源。",
        entry_paths=("sx=1", "sx=21", "zb=32"),
    ),
    "dvg_spirit_detail": Site(
        site_id="dvg_spirit_detail",
        name="洛克小册子 - 宠物详情(C 级资料站)",
        base_url="https://roco.dvg.cn/spirit_info.php",
        source_level=LEVEL_C,
        kind="spirit_detail",
        description="单精灵详情页, 含种族值/极限值/进化链/获取方式/参考性格/参考配招。",
    ),
    "p4399_pets": Site(
        site_id="p4399_pets",
        name="4399 - 洛克王国宠物大全(C 级社区站)",
        base_url="https://news.4399.com/luoke/luokechongwu/",
        source_level=LEVEL_C,
        kind="spirit_list",
        description="第三方社区站宠物大全, 详情页 URL 路径含系别拼音, 可作为属性归属的交叉验证。",
    ),
    "forum_category": Site(
        site_id="forum_category",
        name="洛克王国官方论坛 - 攻略分类页",
        base_url="https://17roco.gamebbs.qq.com/forum.php?mod=forumdisplay&fid=40",
        source_level=LEVEL_A,
        kind="forum_category",
        description="Discuz 论坛版块分类页(fid=40)。列表页只是入口; 每个帖子的来源等级要按作者身份单独判定, 不能因为在官方论坛就升为 A 级。",
        entry_paths=("fid=40&filter=typeid&typeid=8",),
    ),
    "forum_thread": Site(
        site_id="forum_thread",
        name="洛克王国官方论坛 - 主题详情页",
        base_url="https://17roco.gamebbs.qq.com/forum.php?mod=viewthread",
        source_level=LEVEL_A,
        kind="forum_topic",
        description="Discuz 主题页, 含楼层(作者 / 时间 / 正文)。版主团或官方账号发布算 A 级, 普通玩家攻略算 C 级, 无法判定作者身份算 UNKNOWN。",
    ),
    "p4399_typechart": Site(
        site_id="p4399_typechart",
        name="4399 - 洛克王国属性相克表(C 级社区站)",
        base_url="https://news.4399.com/luoke/xk/",
        source_level=LEVEL_C,
        kind="type_chart",
        description="第三方社区站属性相克表, 用于建立 attack->defense 关系表。",
    ),
}


#: 采集器允许访问的域名白名单(防止误采无关站点)。
#: V3.0.1: 判定规则是"精确匹配或真子域(必须带 . 前缀)", 后缀伪装会被拒绝。
ALLOWED_HOSTS = ("17roco.qq.com", "roco.qq.com", "roco.dvg.cn", "news.4399.com",
                "17roco.gamebbs.qq.com")


def get_site(site_id: str) -> Site:
    """按 id 取站点; 未登记的站点直接报错, 防止采集未登记来源。"""
    if site_id not in SITES:
        raise KeyError(f"未登记的站点: {site_id}; 请先在 sources/official_sites.py 登记")
    return SITES[site_id]


def site_by_url(url: str) -> Site:
    """按 URL 反查站点。

    V3.0.1: 用 urllib.parse.urlparse(url).hostname 做**精确域名匹配**,
    不再用 "主机名出现在 URL 字符串里" 这种包含判断
    (那会让 https://17roco.qq.com.evil.example/ 被误判成官方站点)。
    """
    import urllib.parse

    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if not host:
        raise KeyError("URL 没有主机名: {}".format(url))
    for site in SITES.values():
        site_host = urllib.parse.urlparse(site.base_url).hostname or ""
        site_host = site_host.lower()
        if not site_host:
            continue
        if host == site_host or host.endswith("." + site_host):
            return site
    raise KeyError("URL 不属于任何已登记站点: {}".format(url))


__all__ = ["Site", "SITES", "LEVEL_A", "LEVEL_B", "LEVEL_C", "GAME_CLASSIC",
           "ALLOWED_HOSTS", "get_site", "site_by_url"]
