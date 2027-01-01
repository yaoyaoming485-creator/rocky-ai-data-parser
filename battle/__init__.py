"""ROCKY AI 战斗分析包。

    catalog      明曦静态目录(精灵/技能/装备/天气规则)的索引与查询
    recognizer   把观测数据 + 静态目录组装成统一 Battle State
    recommender  基于**可观测字段**给出技能建议与理由
    analyst      战术简报: 状态摘要 / 未知项 / 建议 / 置信度

边界: 不读取游戏进程内存, 不注入/Hook, 不解析私有协议;
所有结论只来自明曦本地公开数据文件, 缺失即 UNKNOWN。
"""

from __future__ import annotations

__all__ = ["catalog", "recognizer", "recommender", "analyst"]
