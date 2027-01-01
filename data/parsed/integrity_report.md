# ROCKY AI 数据完整性检查报告

- 生成时间: 2027-01-01T18:13:42.268688+08:00
- 原始数据目录: 明曦客户端数据目录(只读)
- ROCKY 副本目录: D:\work\rocky_ai\data\raw
- 数据版本: 4.6.7
- 文件总数: 4  校验通过: 4  不一致: 0
- 全部哈希一致: True

## 文件明细

| 源文件 | 字节 | 修改时间 | 属性 | 源 SHA256 | 副本 SHA256 | 一致 |
|---|---:|---|---|---|---|---|
| MxMicroClient.config | 1798 | 2027-01-01T17:36:40.700993+08:00 | ARCHIVE | 54c0c64b7cf6acddf4857931ff92f8af9ef9289afadcebae6255932b0f52bf04 | 54c0c64b7cf6acddf4857931ff92f8af9ef9289afadcebae6255932b0f52bf04 | 是 |
| config/AngelConfig.xml | 10538203 | 2027-01-01T16:54:53.682334+08:00 | HIDDEN | 3707930f7f33a118a096e79494b5d90f106ef2141bde6ed100a71b26e3f9ddc3 | 3707930f7f33a118a096e79494b5d90f106ef2141bde6ed100a71b26e3f9ddc3 | 是 |
| config/CombatConfig.xml | 3452 | 2027-01-01T16:54:53.442825+08:00 | ARCHIVE | 5036545500f7ce612703b14f25d7f92f87e86d615aba6ac0fd0a4acb817b16e1 | 5036545500f7ce612703b14f25d7f92f87e86d615aba6ac0fd0a4acb817b16e1 | 是 |
| config/LadderMatchConfig.xml | 121469 | 2027-01-01T16:54:53.507447+08:00 | ARCHIVE | f83fc427733e17c4cacc238a93b21e82859341cab06781a192bac9da3b49075f | f83fc427733e17c4cacc238a93b21e82859341cab06781a192bac9da3b49075f | 是 |

## 只读策略声明

- 源文件仅以 rb 模式打开, 未以任何方式写入明曦原始目录。
- 所有解析均在 data/raw 的副本上进行。
- 未读取游戏进程内存, 未注入/Hook, 未解析私有二进制协议。

## 解析统计

- tables: 26
- table_rows_total: 38273
- combat_rules: 26
- client_config_keys: 78
- jsonl_rows: 38273
- xml_reader_mode: segmented
- xml_segment_count: 26
- xml_max_segment_bytes: 3674656
- xml_binary_separator_count: 26
