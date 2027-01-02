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
        battle_state.py  BattleState 统一数据模型
      battle/
        catalog.py     静态目录(精灵/技能/装备/道具索引, 受控只读视图)
        recognizer.py  观测 + 静态目录 -> BattleState
        recommender.py 技能推荐(可用性三态判定)
        analyst.py     战术分析与 UNKNOWN 说明
        schema.py      Battle State 契约与轻量校验器
      sources/          公开资料采集(V3.0): 站点登记 / 页面读取 / 来源注册 / 结构解析 / 采集器
      knowledge/        知识库(V3.0): 精灵 / 技能 / 属性克制 / 状态 / 天气 / 装备 / 证据 / 冲突解决
      observation/      真实战局输入(V3.1): 截图读取 / 识别解析 / 字段置信度 / 人工录入 / 校验 / 战斗会话
      ui/dashboard/      网页战局面板(V3.1, 纯标准库)
      tools/           只读工具(V3.2): mingxi_probe 明曦数据通道探测器 + 一键脚本
      sources/forum_*.py   论坛采集(V3.3): 站点登记 / Discuz 只读抓取 / 页面解析 / 主题采集
      sources/community_video.py  B 站公开元数据与字幕(V3.3)
      knowledge/community_*.py   社区知识(V3.3): 事实模型 / 抽取 / 登记与版本历史 / 查询接口
      tools/collect_community.py 社区知识采集流水线(V3.3)
      tests/           460 个单元测试(V2.0 35 + V2.1 39 + V2.1.1 61 + V2.1.2 43 + V2.1.3 22 + V2.1.4 33 + V3.0 49 + V3.0.1 48 + V3.1 57 + V3.2 25 + V3.3 48)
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

## 13. V2.1.4 变更(精灵重复 ID 安全访问 / 映射接口一致性)

| 项 | V2.1.3 | V2.1.4 |
|---|---|---|
| 测试 | 200 个 | **233 个**(233 通过 / 0 失败 / 0 跳过) |
| `catalog.spirits` | 普通字典 `{id: 第一条}` | 受控只读视图, 重复 ID 读取抛歧义异常 |
| `SingleRecordView` | `dict` 子类, `keys()`/`values()`/`items()` 漏掉歧义 ID | `collections.abc.Mapping`, 全部不同 ID 一致可见 |
| `values()` / `items()` | 静默漏掉歧义 ID | 遇歧义整体抛 `AmbiguousRecordError` |
| `catalog.equipment` / `catalog.items` | 普通字典 | 同样改为受控视图 |
| `static_spirit()` | 重复时取第一条 | 三态: 唯一 / 等价重复 / 冲突逐字段(冲突字段 UNKNOWN) |
| 观测与静态 | 未明确优先级 | **观测优先**, 静态歧义不覆盖 HP / 等级 / PP 等观测值 |
| 技能双接口 | 语义差异未写进文档 | 差异写进 README / API 文档 / 方法注释, 并加测试锁定 |

新增文档: docs/V2.1.4-修复报告.md, docs/V2.1.4-目录访问路径审计.md, docs/V2.1.4-精灵重复ID诊断报告.md。

---

## 14. API 说明(静态目录访问契约)

### 14.1 静态目录 `MingXiCatalog`

`battle/catalog.py` 提供四类静态目录(精灵 / 技能 / 装备 / 道具), 索引结构统一为 `id -> records[]`,
**全部原始记录按源顺序保留**, 单值接口不做静默选择:

| 接口 | ID 不存在 | ID 重复 | 说明 |
|---|---|---|---|
| `catalog.get_spirit(id)` | `KeyError` | `AmbiguousRecordError` | 精灵单值查询 |
| `catalog.get_skill(id)` | `KeyError` | `AmbiguousRecordError` | 技能单值查询 |
| `catalog.skill(id)` | **`None`** | `AmbiguousRecordError` | 技能单值查询(兼容名), **缺失返回 None 而不是 KeyError, 与 `get_skill()` 有意不同** |
| `catalog.get_spirits_by_id(id)` | `[]` | 返回全部记录 | 取全量原始记录 |
| `catalog.get_skills_by_id(id)` | `[]` | 返回全部记录 | 取全量原始记录 |
| `catalog.get_equipment_by_id(id)` | `[]` | 返回全部记录 | V2.1.4 新增 |
| `catalog.get_items_by_id(id)` | `[]` | 返回全部记录 | V2.1.4 新增 |
| `catalog.spirit_first(id)` | `None` | 返回第一条 | **显式**取第一条, 调用方自行承担歧义 |
| `catalog.spirit_ambiguity(id)` | `None` | 返回诊断字典 | 重复诊断(count / identical / differing_fields) |
| `catalog.skill_ambiguity(id)` | `None` | 返回诊断字典 | 重复诊断 |

> `skill()` 与 `get_skill()` 的缺失语义差异是**有意保留的兼容行为**(V2.1.4 任务书明确要求
> 不为形式统一而破坏兼容性)。调用 `skill()` 的代码必须判空; 调用 `get_skill()` 的代码必须捕获
> `KeyError`。两者遇到重复 ID 都抛 `AmbiguousRecordError`, 都不会静默取第一条。

### 14.2 受控视图 `catalog.spirits` / `catalog.skills` / `catalog.equipment` / `catalog.items`

四个属性都是 `collections.abc.Mapping` 实现的**只读视图**, 语义统一:

| 操作 | 行为 |
|---|---|
| `view[id]` | 歧义 ID 抛 `AmbiguousRecordError`; 不存在的 ID 抛 `KeyError` |
| `view.get(id)` | 歧义 ID 抛 `AmbiguousRecordError`; 不存在的 ID 返回默认值 |
| `id in view` | 只判断存在性, **不触发单值读取**, 歧义 ID 返回 `True` |
| `len(view)` / `view.keys()` | 覆盖**全部不同 ID**(含歧义 ID) |
| `view.values()` / `view.items()` | 存在歧义 ID 时**整体抛 `AmbiguousRecordError`**(既不静默丢弃, 也不偷偷取第一条) |
| `view.unambiguous_items()` / `view.unambiguous_values()` | 显式知情取用: 只返回无歧义 ID 的记录 |
| `view.ambiguous_ids()` | 返回歧义 ID 列表 |
| 写入操作 | 视图只读, 不提供 `__setitem__` |

需要全部原始记录时, 请用 `get_spirits_by_id()` / `get_skills_by_id()` /
`get_equipment_by_id()` / `get_items_by_id()`。

---

## 15. V3.0 变更(公开资料采集与知识库)

| 项 | V2.1.4 | V3.0 第一阶段 |
|---|---|---|
| 测试 | 233 个 | **282 个**(282 通过 / 0 失败 / 0 跳过) |
| 精灵属性映射 | 客户端无字段可关联, 全部 UNKNOWN | 公开资料建立 **2312 / 6433 = 35.9%** 映射(含 723 只双属性), 其余保持 UNKNOWN |
| 原始属性字段语义 | mg/mk/mspeed/fy/wg/sd/sm 只按原名保留 | 6 个字段语义被公开资料确证(sm=精力 / wg=物攻 / fy=物防 / sd=速度 / mg=魔攻 / mk=魔防), mspeed 仍 UNKNOWN |
| 技能知识 | 仅客户端静态数据 | 公开资料覆盖 **2857 / 4071 = 70.2%** 技能编号, 重复 ID 技能可逐字段对照 |
| 属性克制 | 无 | 旧版相克表(带表头, 方向可确证)18 系别 + 新版 21 系别(只记单元格); **倍率不编造** |
| 异常状态 / 天气 | 仅客户端 13 种状态名 + 26 条天气规则 | 补充 983 条状态证据 / 1048 条天气证据; 机制字段仍 UNKNOWN |
| 冲突处理 | 客户端内部重复 ID 抛歧义异常 | 三层模型 client_static_data + official_data + verified_overrides, 多来源冲突**标记而非覆盖** |
| 采集来源 | 无 | 233 个公开页面(A 级官方 13 / C 级社区 220), 逐页登记 URL/标题/时间/等级/原始哈希 |

新增模块: `sources/`(official_sites / page_discovery / public_page_reader / source_registry /
source_parser / collector)、`knowledge/`(rule_evidence / conflict_resolver / pet_database /
skill_database / type_chart / status_database / weather_database / equipment_database)、
`knowledge_report.py`。

新增文档: docs/V3.0-第一阶段报告.md。

```
# 采集公开资料(联网; 只读公开页面, 不绕过任何限制)
python -m sources.collector --briefs 12

# 离线重放(用已有快照)
python -m sources.collector --offline

# 知识库覆盖率与一致性报告
python knowledge_report.py
```

---

## 16. V3.0.1 变更(采集可靠性与知识合并修复)

| 项 | V3.0 第一阶段 | V3.0.1 |
|---|---|---|
| 测试 | 282 个 | **330 个**(330 通过 / 0 失败 / 0 跳过) |
| HTTPS 证书校验 | 被关闭(`CERT_NONE`) | **恢复默认校验**, 不允许关闭 hostname 与证书链校验 |
| 协议 | 未限制 | **只允许 HTTPS**, 禁止降级 |
| 重定向 | 不校验目标 | **每一跳都重新校验域名**, 禁止跳到白名单外与 http |
| 最终 URL | 不校验 | 抓取后校验 `resp.geturl()` |
| 域名判定 | 字符串包含 | `urlparse().hostname` 精确匹配(拒绝后缀伪装) |
| 离线重放 | 找不到快照, 静默空跑 | **从 `source_registry.jsonl` 恢复映射 + 校验快照 SHA256**, 缺失/不一致明确报错, 零网络请求 |
| 分页来源 | 全部记成类别第一页 | **每条记录保留自己那一页的 URL / 标题 / 采集时间 / 原始哈希** |
| 字符集登记 | 写死 utf-8 | 记录**实际用于解码**的字符集(utf-8 217 页 / gb18030 16 页) |
| 属性克制边界 | 未覆盖也返回 normal | 攻击或防御属性未覆盖 -> **UNKNOWN**(神火/神草/神水) |
| verified_overrides | 空壳常量 | **持久化结构 + 真正接入合并路径**, 多条 override 互冲时标 UNKNOWN |
| 客户端重复记录 | 只取第一条 | **全部参与冲突比较** |
| 外部多来源 | 只取第一条 | 同值合并证据, 异值标冲突, 无证据 UNKNOWN |

新增: `tests/test_v301_reliability.py`(48 个离线用例)、
`data/external/verified_overrides.jsonl`(人工核验覆盖, 当前为空) 与其结构说明、
`docs/V3.0.1-采集可靠性与知识合并修复报告.md`。

```
# 离线重放(用已有快照, 不发起网络请求)
python -m sources.collector --offline
```

---

## 17. V3.1 变更(真实战局输入 MVP)

| 项 | V3.0.1 | V3.1 |
|---|---|---|
| 测试 | 330 个 | **387 个**(387 通过 / 0 失败 / 0 跳过) |
| 战局输入 | 无 | 截图读取 -> 识别 -> 人工确认 -> 标准 BattleState |
| 截图格式 | - | PNG / JPG / JPEG(纯标准库识别与解码, 不依赖 Pillow) |
| OCR | - | **可插拔后端**: null / sidecar / tesseract(可选) / callable(测试) |
| 字段状态 | - | observed / confirmed / inferred / unknown / conflict |
| 冲突处理 | - | 用户确认值优先不被覆盖; 异值标 conflict 并保留全部候选与历史 |
| 战斗会话 | - | 独立 session_id, 事件记录(更换/HP/PP/状态/新技能), JSON 导出 |
| 面板 | - | `python battle_dashboard.py` -> http://127.0.0.1:8765/ (八个区域) |

新增文档: docs/V3.1-操作说明.md, docs/V3.1-未解决问题清单.md,
docs/V3.1-真实战局输入MVP交付报告.md; 样例在 docs/samples/。

```
# 启动战局面板
python battle_dashboard.py
```

---

## 18. V3.2 变更(明曦只读实时数据通道探测器)

| 项 | V3.1 | V3.2 |
|---|---|---|
| 测试 | 387 个 | **412 个**(412 通过 / 0 失败 / 0 跳过) |
| 探测入口 | 无 | `tools/mingxi_probe/`: UI Automation 控件树 + 本地文件变化监测 + 配置项只读分析 |
| 截图 / OCR | - | **本阶段不使用**(任务书明令禁止作为数据入口) |
| 进程内存 / 注入 / Hook | - | **均未使用**, 并由 SafetyTest 以源码断言固化 |
| 一键脚本 | - | `tools/run_mingxi_probe.ps1`(自带 Python 探测与校验) |
| JSON 报告 | - | `data/probe/mingxi_probe_report.json` |

**本机实测结论**: 明曦客户端未安装, UIA 无明曦窗口; 但 UIA 读取管道自检通过(自建窗口读出 16 个控件),
配置五项开关全部读到真实值, 两个受监测目录里没有战局数据文件。
详见 docs/V3.2明曦数据通道探测报告.md。

```
# 一键探测(Windows)
powershell -NoProfile -ExecutionPolicy Bypass -File tools\run_mingxi_probe.ps1 -WatchSeconds 30

# 或直接用 Python
python -m tools.mingxi_probe --watch 30
```

---

## 19. V3.3 变更(社区知识库与天梯实战数据)

| 项 | V3.2 | V3.3 |
|---|---|---|
| 测试 | 412 个 | **460 个**(460 通过 / 0 失败 / 0 跳过) |
| 社区来源 | 无 | 洛克王国官方论坛(Discuz! X3)公开页面 + B 站公开元数据/字幕 |
| 事实模型 | - | 每条事实带来源等级(A/B/C/UNKNOWN)、URL、楼层、作者、发表/编辑时间、证据片段、原文 SHA256 |
| 技能版本历史 | - | `patch_history.jsonl`: 旧值/新值并列保存, 生效日期不明填 UNKNOWN, 冲突并存 |
| 天梯数据 | - | `ladder_rotation.jsonl`: 参赛系别与禁赛宠物(本轮 7 条, 全部来自 A 级官方公告) |
| 推荐公式 | - | **未修改**(本版只提供查询接口, 不动现有推荐逻辑) |
| 实战回合样本 | - | `battle_samples.jsonl`: B 站公开字幕不可得, 本轮 0 条, 走人工标注规范 |

**关键口径**: 论坛是官方论坛, 但**每个用户发帖都不自动具备官方权威性**, 等级按作者身份逐条判定;
数字没有上下文关键词就记 `numeric_ambiguous` + UNKNOWN, 绝不因为出现过就当成 PP/威力/先手值;
《洛克王国：世界》手游资料在抽取入口整层排除。

本轮实测: 5 个分类页 / 199 个主题 / 采集 18 个主题 / 446 个楼层 / 9075 条事实
(A 级 2 楼层, B 级 320, C 级 124) / 77 条版本历史 / 8 组冲突 / 7 个视频。
详见 docs/V3.3论坛采集报告.md 与 docs/V3.3社区知识库说明.md。

```
# 采集社区知识(会真实访问论坛, 同主机间隔 >= 2 秒)
python tools/collect_community.py --watch-pages 5 --extra-threads 12

# 只用本地快照重放(不触网)
python tools/collect_community.py --watch-pages 5 --extra-threads 12 --offline
```

---

## 12. 交付包索引 (packages/)

| 包 | 对应版本 / 提交 | 字节 | SHA256 前 16 位 |
|---|---|---:|---|
| rocky_ai-deliverable.zip | 首个发布快照 / bb2f59e | 1,382,686 | 47F487D00D400802 |
| rocky_ai-deliverable-v2.1.zip | V2.1 / 40341d7 | 1,524,476 | F075161C038D03B1 |
| rocky_ai-deliverable-v2.1.1.zip | V2.1.1 / 527a6b2 | 3,007,517 | 46CE1FA443DDADE4 |
| rocky-ai-deliverable-v2.1.2.zip | V2.1.2 / 90461f1 | 3,042,438 | D0852C052E301121 |
| rocky-ai-deliverable-v2.1.3.zip | V2.1.3 / fa8dd8d | 3,050,660 | A7BA9BDFD838E746 |
| rocky-ai-deliverable-v2.1.4.zip | V2.1.4 / daad4bb | 3,082,319 | 54B220724BF12579 |
| rocky-ai-deliverable-v3.0.zip | V3.0 第一阶段 / v3.0-public-data | 17,911,890 | 3B6ED2C89B3F4159 |
| rocky-ai-deliverable-v3.0.1.zip | V3.0.1 补丁 / v3.0-public-data | 18,042,835 | 0E4E934231A8DAAE |
| rocky-ai-deliverable-v3.1.zip | V3.1 真实战局输入 MVP / v3.1-battle-observation | 18,110,072 | C2908418E3325971 |
| rocky-ai-deliverable-v3.2.zip | V3.2 明曦数据通道探测器 / v3.2-mingxi-data-channel | 18,156,781 | FD8E878AFDF08727 |
| rocky-ai-deliverable-v3.3.zip | V3.3 论坛知识库与天梯实战数据 / v3.3-community-knowledge | 18,843,290 | 2968C7154F8978BB |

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
