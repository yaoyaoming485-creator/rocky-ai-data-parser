"""明曦只读实时数据通道探测器(V3.2)。

只读、不侵入:
    * 只读公开文件与公开 UI Automation 控件树;
    * 不读取游戏进程内存, 不注入, 不 Hook;
    * 不修改明曦的任何文件与配置;
    * 不输出账号、密码、Token 等敏感信息。

子模块:
    paths          明曦相关路径定位
    config_probe   配置项调查(只读)
    file_monitor   本地文件清单快照与变化监测(新增/修改/删除)
    uia_probe      Windows UI Automation 探测
    report         汇总成 JSON 报告
"""

__all__ = ["paths", "config_probe", "file_monitor", "uia_probe", "report"]
