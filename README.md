# ROCKY AI — 本地数据解析引擎 (Data Parser)

V2.0 第一阶段目标: 读取明曦微端 4.6.7 的本地数据文件, 完成**数据读取 / 结构识别 / 标准化**,
为 ROCKY AI 提供稳定、合规的数据接口。

本阶段**不实现任何自动游戏操作**。

---

## 1. 环境要求

* Python 3.10 及以上(仅使用标准库, 无第三方依赖)
* 实测环境: CPython 3.12.14 (Windows x64)

测试用标准库 unittest, 无需 pytest; 但测试同样可以在装了 pytest 的环境里直接跑。

---

## 2. 目录结构

    rocky_ai/
      data/
        raw/          明曦原始文件的只读副本(解析只针对副本进行)
        parsed/       解析产物(数据字典 / 表结构报告 / 规则 / 配置 / 标准化 JSONL / 完整性报告)
      parser/
        angel_parser.py    AngelConfig.xml 解析(26 张表)
        combat_parser.py   CombatConfig.xml 解析(26 条环境规则)
        config_parser.py   MxMicroClient.config 解析(键名 + 类型 + 脱敏)
        ladder_parser.py   LadderMatchConfig.xml 解析(排位赛配置)
        xmlio.py           XML 读取层(分段读取 / 整体读取 / 容器体检)
        redaction.py       脱敏工具(账号标识 / 令牌 / 个人信息)
      models/
        spirit.py      SpiritDes / spiritSkinDes / PropertyDes
        skill.py       SpiritSkillDes / talentDes
        item.py        Item
        combat_rule.py CombatRule
      tests/           200 个单元测试(V2.0 35 + V2.1 39 + V2.1.1 61 + V2.1.2 43 + V2.1.3 22)
      xmlvalue.py      递归 XML -> JSON 转换器(V2.1)
      integrity.py     只读复制 + SHA256 + 完整性报告
      bench_xmlio.py   分段/整体读取的等价性与内存实测(V2.1)
      field_loss_report.py  V2.0 字段丢失量化(V2.1)
      main.py          流水线入口

> 说明: 需求给出的结构中, 第四个源文件 LadderMatchConfig.xml 没有对应的解析器位置,
> 因此补充了 parser/ladder_parser.py; 另外补充了 parser/xmlio.py(读取层) 与
> parser/redaction.py(脱敏) 两个被多个解析器共用的模块。

---

## 3. 运行

    cd rocky_ai
    python main.py

可选参数:

    python main.py --source <明曦 MxMicroClient 目录>   # 默认 %APPDATA%\Tencent\MingXi\MxMicroClient
    python main.py --raw  <ROCKY 副本目录>               # 默认 data/raw
    python main.py --out  <输出目录>                     # 默认 data/parsed
    python main.py --no-copy                             # 跳过复制, 直接解析已有副本
    python main.py --no-jsonl                            # 跳过逐表 JSONL 导出

跑测试:

    python -m unittest discover -s tests -t .

---

## 4. 输出说明

| 文件 | 内容 |
|---|---|
| data_dictionary.json | 26 张表的字段字典(字段名沿用源文件, 标注是行属性还是子元素) |
| xml_table_structure.md | XML 表结构报告(每张表的记录数、字段结构、脱敏样本) |
| angel_config_structure.json | 机器可读的完整结构 + 样本(全量记录不在此文件) |
| tables/*.jsonl | 标准化后的逐表记录, 每行一条 JSON |
| combat_rules.json | 26 条环境规则的 id + 原始中文描述 + 机械切分的原文片段 |
| client_config.json | 配置键名、数据类型、脱敏后的完整文档、rules 段结构 |
| ladder_match_config.json | 排位赛配置的集合结构与样本 |
| integrity_report.json / .md | 源文件与副本的 SHA256、字节数、修改时间、文件属性、容器格式体检 |
| parse_summary.json | 流水线摘要 |

---

## 5. 安全边界(代码层面强制)

1. **只读**: 源文件仅以二进制只读方式打开; 解析前先复制到 data/raw, 所有解析都针对副本。
2. **不修改明曦原始文件**: 流水线前后对源文件做 SHA256 比对, 测试用例覆盖该约束。
3. **不修改客户端运行配置**: MxMicroClient.config 只读并脱敏输出。
4. **不读取游戏进程内存, 不注入 / Hook, 不解析任何私有二进制协议。**

---

## 6. 已验证的源文件格式细节

* **AngelConfig.xml 不是良构 XML**, 而是
  [0x0B + 2~4 字节二进制头][顶层 XML 元素] 重复 26 段。
  首段二进制头实测为 0B 81 CA 35; 头部夹带 0x01/0x05/0x0F 等 XML 非法控制字符。
  头部的语义(长度 / 校验 / 类型)本次未验证, 因此代码只做剥离与记录, 不做断言。
  该容器形态由 tests/test_angel_parser.py::BinaryContainerTest 锁定。
* **AngelConfig.xml 带 Windows Hidden 属性**, 普通目录遍历看不到它;
  程序与脚本都需要用可见隐藏项的方式读取。
* **CombatConfig.xml / LadderMatchConfig.xml 是常规单根文档**, 无二进制分隔头。
* **MxMicroClient.config 会在客户端运行期间被回写**
  (实测 isMediaMuted / isVipImitationEnabled 由 false 变为 true),
  因此必须以"复制后再解析"的方式取数, 不能直接读源文件。

---

## 7. data/raw/ 说明

`data/raw/` 存放明曦客户端四个数据文件的**逐字节副本**, 已纳入版本库, 便于复现解析结果。

| 文件 | 字节 | SHA256 |
|---|---|---|
| MxMicroClient.config | 1798 | 54c0c64b7cf6acddf4857931ff92f8af9ef9289afadcebae6255932b0f52bf04 |
| config/AngelConfig.xml | 10538203 | 3707930f7f33a118a096e79494b5d90f106ef2141bde6ed100a71b26e3f9ddc3 |
| config/CombatConfig.xml | 3452 | 5036545500f7ce612703b14f25d7f92f87e86d615aba6ac0fd0a4acb817b16e1 |
| config/LadderMatchConfig.xml | 121469 | f83fc427733e17c4cacc238a93b21e82859341cab06781a192bac9da3b49075f |

注意事项:

* 这些副本属于第三方(腾讯《洛克王国》)客户端数据, 本仓库仅作技术分析用途。
* 客户端在本机把 `AngelConfig.xml` 标记为 **Hidden**, git 不保存 DOS 文件属性,
  克隆后该文件不会自动隐藏。
* 每次运行流水线都会重新复制并校验 SHA256, 副本与源文件不一致时完整性报告会标红。
* `__pycache__/` 为可再生的字节码, 不纳入版本库。

---

## 8. V2.1 变更(数据解析器质量修复)

| 项 | V2.0 | V2.1 |
|---|---|---|
| XML 取值 | `setdefault(child.tag, child.text)`, 只取直接子元素文本 | 递归转换(`xmlvalue.py`), 保留全部属性/文本/深层节点, 同名节点转数组 |
| 深层节点 | 深度 ≥3 会被替换成 `_truncated` 标记 | 无深度上限, 不再静默截断 |
| 字段丢失(实测) | 20,594 个信息单元 | 0 (真实文件 38,273 行逐字段校验) |
| XML 读取 | 整体读取, 内存 O(文件总大小) | **分段读取**, 内存 O(单段大小); Python 堆峰值 68.27 MB -> 50.25 MB |
| 测试 | 35 个 | 74 个 |
| 表 / 记录数 | 26 / 38,273 | 26 / 38,273 (不变) |

细节见 [docs/V2.1-修复报告.md](docs/V2.1-修复报告.md)。

---

## 12. 交付包索引 (packages/)

| 包 | 对应版本 / 提交 | 字节 | SHA256 前 16 位 |
|---|---|---:|---|
| rocky_ai-deliverable.zip | 首个发布快照 / bb2f59e | 1,382,686 | 47F487D00D400802 |
| rocky_ai-deliverable-v2.1.zip | V2.1 / 40341d7 | 1,524,476 | F075161C038D03B1 |
| rocky_ai-deliverable-v2.1.1.zip | V2.1.1 / 527a6b2 | 3,007,517 | 46CE1FA443DDADE4 |
| rocky-ai-deliverable-v2.1.2.zip | V2.1.2 / 90461f1 | 3,042,438 | D0852C052E301121 |
| rocky-ai-deliverable-v2.1.3.zip | V2.1.3 / fa8dd8d | 3,050,660 | A7BA9BDFD838E746 |

完整 SHA256 见 packages/SHA256SUMS.txt。

> 包内含明曦客户端原始数据副本(data/raw), 属第三方数据, 仅供本地分析复现;
> 仓库内的 data/raw 同样已公开, 如需收敛请改用本地快照目录(data/snapshots/, 默认 gitignore)。

---

## 11. V2.1.3 变更(重复技能歧义)

| 项 | V2.1.2 | V2.1.3 |
|---|---|---|
| 测试 | 178 个 | **200 个**(200 通过 / 0 失败 / 0 跳过) |
| 重复技能取单条 | 静默取第一条 | get_skill/skill 抛歧义异常; skills 视图受控 |
| 冲突静态字段 | 静默取第一条 | 逐字段判定, 冲突字段标 UNKNOWN 并写明冲突取值 |
| 等价重复 | 未区分 | 完全相同的重复识别为等价记录并保留来源 |

新增文档: docs/V2.1.3-重复技能歧义修复报告.md。

---

## 10. V2.1.2 变更(重复 ID / 可用性过滤 / 独立演示)

| 项 | V2.1.1 | V2.1.2 |
|---|---|---|
| 测试 | 135 个 | **178 个**(178 通过 / 0 失败 / 0 跳过) |
| 精灵重复 ID | 字典索引静默覆盖 | id->records[] 全量保留; 重复时 get_spirit 抛歧义异常 |
| 技能重复 ID | 同上 | 6 个重复 ID(其中 5 对内容不同)全部可查 |
| 推荐器可用性 | 无过滤, 可能推荐 PP=0 的技能 | 三态判定(usable/unknown/unusable)+ 排除原因 |
| 演示 | 基础演练 | 双方精灵/异常状态/三组技能/置信度/UNKNOWN 影响, 无需客户端与网络 |

新增文档: V2.1.2-修复报告.md, V2.1.2-重复ID诊断报告.md,
V2.1.2-推荐器可用性规则.md, V2.1.2-演示运行说明.md。

---

## 9. V2.1.1 变更(自主开发阶段)

| 项 | V2.1 | V2.1.1 |
|---|---|---|
| 测试 | 74 个 | **135 个**(全绿) |
| 类型化模型脱敏 | 绕过脱敏(泄漏) | 统一走脱敏, 9 个回归用例 |
| 多词敏感词 | 匹配不上 | 三层匹配(词元/整词/复数) |
| 逐值完整性验证 | 仅比对键路径 | 独立第二套实现, 38273 行逐值校验 |
| 目录索引 | 通用行取不到字段 | flatten_record 归一化, 已修复(装备 1 -> 136) |
| 解析性能 | 3.42 s(含 profiler) | 脱敏加 LRU 缓存, 全量测试 3.18 s -> 2.22 s |
| 新增模块 | - | log_parser / datasource / battle_state / catalog / recognizer / recommender / analyst / 数据字典器 / 演练脚本 |

新增文档: [V2.1.1-修复报告](docs/V2.1.1-修复报告.md)、[数据接入方案](docs/数据接入方案.md)、
[BattleState数据模型](docs/BattleState数据模型.md)、[战术分析模块进展报告](docs/战术分析模块进展报告.md)、
[明曦数据结构分析](docs/明曦数据结构分析.md)、[未完成任务清单](docs/未完成任务清单.md)、
[备份与修改记录](docs/MODIFICATION-LOG.md)。

复核命令:

    python -m unittest discover -s tests -t .
    python bench_xmlio.py data/raw/AngelConfig.xml --compare
    python bench_xmlio.py data/raw/AngelConfig.xml segmented
    python field_loss_report.py data/raw/AngelConfig.xml
