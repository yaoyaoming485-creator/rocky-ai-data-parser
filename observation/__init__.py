"""真实战局输入(V3.1): 截图读取 -> 识别 -> 人工确认 -> BattleState。

边界:
    * 只读用户主动提供的截图, 不读游戏进程内存, 不注入 / Hook;
    * 识别失败时给出明确错误, 绝不伪造识别结果;
    * 没有 OCR 能力时允许用户手动录入, OCR 能力是可选依赖;
    * 截图不上传第三方服务, 也不默认进版本库。
"""

__all__ = ["field_confidence", "screenshot_reader", "battle_parser", "manual_input",
           "observation_validator", "battle_session"]
