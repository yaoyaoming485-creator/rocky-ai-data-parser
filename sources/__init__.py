"""官方与公开资料采集模块(V3.0 第一阶段)。

职责边界:
    * 只读取公开网页, 不绕过登录/验证码/访问控制;
    * 只保存项目需要的结构化字段、来源链接与必要证据, 不做整站镜像;
    * 原始快照落在 data/external/source_snapshots/(gitignore), 仓库内只留清单。
"""

__all__ = [
    "official_sites",
    "page_discovery",
    "public_page_reader",
    "source_registry",
    "source_parser",
]
