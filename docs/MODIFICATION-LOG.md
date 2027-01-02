# ROCKY AI — 修改与备份记录

本文件记录 V2.1.1 自主开发阶段对项目文件的所有修改。
规则: 每次修改前先备份(文件级, 带时间戳目录), 修改后记录路径/时间/原因/哈希。
备份根目录: `D:\work\rocky-backups\<时间戳>\`

---

## 2026-01-01 阶段A 基线

- V2.1 提交: 40341d7 (main), tag v2.0 -> bb2f59e
- 受控文件数: 84
- 测试基线: 74 个全绿
- 明曦源目录数据自 V2.0 后未变化(AngelConfig 16:54:53 / CombatConfig 16:54:53 / LadderMatchConfig 16:54:53 / MxMicroClient.config 17:36:40)
- 客户端进程已退出, %TEMP%\MingXi\4.6.7 目录为空(日志退出即删, 已记录于 V2.0 报告)

---
## 
20270101-182107
 V2.1.1 类型化模型脱敏修复

- 路径: models/item.py
- 修改时间: 2027-01-01 18:21:07
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本来自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182107\models__item.py
- 修改前 SHA256: 57B651F1FACB149F8F60FE6C00D7B048A3C905EB56B5FC54DD10FF9B285C692D
- 当前 SHA256: 33664F3D4D78240259E926B29C1F4D4684F43FB1456046D897A828E3F8FC4CD6

- 路径: models/spirit.py
- 修改时间: 2027-01-01 18:21:07
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本来自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182107\models__spirit.py
- 修改前 SHA256: 3DD50DBDAB075B84654F7A7858A2E78D4BB0160F08BAAD1610E727C95B15C898
- 当前 SHA256: 0C12B14DD66A088E17FA275039F04F5E969FC2906B0E6283A5D8390714D530F1

- 路径: models/skill.py
- 修改时间: 2027-01-01 18:21:07
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本来自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182107\models__skill.py
- 修改前 SHA256: B75DB098AA10AD8FD560D73870CC34A527FC140F86E993253B8607D6443BE30E
- 当前 SHA256: 6F50B8539EA7F4BA29B18EBEA3F715A40A99D77E9C8DE93FE4FB6B42340143A2

- 路径: models/combat_rule.py
- 修改时间: 2027-01-01 18:21:07
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本来自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182107\models__combat_rule.py
- 修改前 SHA256: FD8E478A7291C60FD9A8A51F0FE5CC3FD4AF081486F5A9DB1B9FBD374C8E621F
- 当前 SHA256: 5D34C02CD9A8045EC8B252A19831E2B6C333DC2A4AB27425632EA8FBC5DAA84F

- 路径: parser/angel_parser.py
- 修改时间: 2027-01-01 18:21:07
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本来自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182107\parser__angel_parser.py
- 修改前 SHA256: 255DA57C8C864E2F2FD6C977F2B1FE4126A5F53F565F17092006F2DD34671C34
- 当前 SHA256: A32BA668EE06C208B39FC892CF380546F4138C2D40D2BBF821729BBF35CE2744

- 路径: xmlvalue.py
- 修改时间: 2027-01-01 18:21:07
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本来自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182107\xmlvalue.py
- 修改前 SHA256: 74443CA546551FFE258B64E52D2142FF99E170FBAB1F572B50F546E572A6D65D
- 当前 SHA256: D0D801DABA5AE3EE948B65794E47BF9E54BF56EE6BB2B172082CE268CA472278

---

## 
20270101-182117
 V2.1.1 类型化模型脱敏修复

- 路径: models/item.py
- 修改时间: 2027-01-01 18:21:17
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本取自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182117\models__item.py
- 修改前 SHA256: E88EA0AD99313415030FEDDB90563DC0697AE48435E24801A7C20771007047DA
- 当前 SHA256: 33664F3D4D78240259E926B29C1F4D4684F43FB1456046D897A828E3F8FC4CD6
- git blob 校验: 一致(逐字节)

- 路径: models/spirit.py
- 修改时间: 2027-01-01 18:21:17
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本取自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182117\models__spirit.py
- 修改前 SHA256: F2D72B8CC134702F04F25A45AC207F864E60F2CDDB7403E29A4602DED94702EA
- 当前 SHA256: 0C12B14DD66A088E17FA275039F04F5E969FC2906B0E6283A5D8390714D530F1
- git blob 校验: 一致(逐字节)

- 路径: models/skill.py
- 修改时间: 2027-01-01 18:21:17
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本取自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182117\models__skill.py
- 修改前 SHA256: 981BEF7492F4A4014457E0118EA64D72A71783E5E9D661423624F67F0B90E6E8
- 当前 SHA256: 6F50B8539EA7F4BA29B18EBEA3F715A40A99D77E9C8DE93FE4FB6B42340143A2
- git blob 校验: 一致(逐字节)

- 路径: models/combat_rule.py
- 修改时间: 2027-01-01 18:21:17
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本取自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182117\models__combat_rule.py
- 修改前 SHA256: 8C235B2C9CD52E29F8197BDA907F04F45BB9DAB2E830DAC979531154C34D4306
- 当前 SHA256: 5D34C02CD9A8045EC8B252A19831E2B6C333DC2A4AB27425632EA8FBC5DAA84F
- git blob 校验: 一致(逐字节)

- 路径: parser/angel_parser.py
- 修改时间: 2027-01-01 18:21:18
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本取自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182117\parser__angel_parser.py
- 修改前 SHA256: B6EEA6CF676D11EB2CBCDDB31D68CE1880AE63DA3149D94D2803E93BF9683BD4
- 当前 SHA256: A32BA668EE06C208B39FC892CF380546F4138C2D40D2BBF821729BBF35CE2744
- git blob 校验: 一致(逐字节)

- 路径: xmlvalue.py
- 修改时间: 2027-01-01 18:21:18
- 原因: V2.1.1 类型化模型脱敏缺口修复(修改前版本取自 git HEAD 40341d7)
- 备份: D:\work\rocky-backups\20270101-182117\xmlvalue.py
- 修改前 SHA256: EA66E9AB4987B5A069D86A5C74DE98468C3DAC7B231E03D21F23AE8661A94BF1
- 当前 SHA256: D0D801DABA5AE3EE948B65794E47BF9E54BF56EE6BB2B172082CE268CA472278
- git blob 校验: 一致(逐字节)

---

## 2027-01-01 19:00 V2.1.1 阶段总结

- 阶段: A(工作区/备份机制) B(V2.1.1 修复) C(数据结构分析) D(数据接入) E(Battle State) F(识别与推荐) G(战术分析) H(验证与打包)
- 测试: 74 -> 125 全绿
- 修复的真实缺陷 4 个: 类型化模型绕过脱敏 / 多词敏感词匹配不上 / 目录索引对通用行失效 / 逐值完整性验证缺失
- 新增模块 9 个: log_parser, datasource, battle_state, catalog, recognizer, recommender, analyst, mingxi_data_dictionary, battle_demo
- 新增文档 7 份: V2.1.1-修复报告, 数据接入方案, BattleState数据模型, 战术分析模块进展报告, 明曦数据结构分析, 未完成任务清单, 本记录
- 交付包: rocky_ai-deliverable-v2.1.1.zip (V2.0/V2.1 包保留未动)
- Git: 本地已提交, 按要求未推送 GitHub
- 备份目录: D:\work\rocky-backups\<时间戳>\ (逐字节, git blob 校验)
- 明曦源目录全程只读; 独立副本在 D:\work\rocky-original-data\
---

## 2027-01-01 19:25 V2.1.1 收尾增量(非阻塞任务 N1 / N3)

- 新增 indexer.py: 本地 SQLite 检索索引(rows + fields 叶子值 + meta), 41 张表 / 38373 行可查;
  实测: 按 spirit_conf.SpiritDes.id=3262 查得 弥迹辛西娅; 字段路径保留原始名
- 新增 battle/schema.py: Battle State 契约 JSON Schema + 标准库轻量校验器
- 新增 tests/test_indexer.py(10 个用例), 测试总数 125 -> 135 全绿
- .gitignore 增加 data/snapshots/ 与 data/index/(均为可再生产物)
- 交付包重新生成: rocky_ai-deliverable-v2.1.1.zip
- Git: 本地提交, 仍**未推送**
---

## 2027-01-01 19:40 V2.1.2 修复任务书

### 修改文件(修改前 SHA256 -> 修改后 SHA256, 前 12 位)

| 文件 | 修改前 | 修改后 | 改动 |
|---|---|---|---|
| battle/catalog.py | 20DA1C7BA492 | 6D025446F41A | 索引改 id->records[]; 新增 AmbiguousRecordError / duplicate_report / 日志 |
| battle/recognizer.py | 4D7879F99123 | 941F973C2A99 | 观测支持 status/buffs; 重复 ID 显式标注歧义 |
| battle/recommender.py | C7082E6C42B7 | 2D636B0577F5 | judge_availability 三态判定; 分组; recommend_groups; 排除原因 |
| battle/analyst.py | ABD606ADEC61 | C536277726E5 | 按可用性分组输出; 无确认可用时不选首选; 简报补 turn_order |
| battle_demo.py | 8B25934FC6F0 | 633BB92CC8F5 | 重写为独立演示环境(双方精灵/异常状态/三组技能/置信度) |
| README.md | 39CAD3C5A733 | CE5DD905A43D | 测试数量统一到 178; 新增 V2.1.2 小节 |
| docs/V2.1.1-修复报告.md | 9A774055465D | CCBFB6F5ECC4 | 更正 125->135; 顶部加更正说明 |
| docs/V2.1-修复报告.md | (未改内容, 加历史口径标注) | - | 标注 74 为 V2.1 历史值 |
| docs/未完成任务清单.md | (未改内容) | - | CI 项 125 -> 178 |

### 新增文件

| 文件 | 字节 | SHA256 前 12 位 |
|---|---:|---|
| duplicate_report.py | 3451 | 86C0747D4B67 |
| tests/test_catalog_duplicates.py | 5781 | 86D6C2A57BFC |
| tests/test_availability.py | 7071 | 81C03FB00780 |
| tests/test_demo.py | 3351 | 7DF52A7500BF |
| docs/V2.1.2-修复报告.md | 5456 | 5BF94DD547C7 |
| docs/V2.1.2-重复ID诊断报告.md | 2754 | 4B4FE8ABCBE9 |
| docs/V2.1.2-推荐器可用性规则.md | 3426 | 88F4FFCEA14E |
| docs/V2.1.2-演示运行说明.md | 3842 | FC6A4861BC46 |
| NOTICE-数据说明.txt | 1019 | 9A66BC76E36C |

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 178 tests, 178 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0, 14.333 s)
- 完整日志: data/parsed/test_run_v212.txt
- 增量: V2.1.1 的 135 -> 178 (新增 43: catalog_duplicates 23 / availability 13 / demo 7)
- 既有 135 个测试全部保留, 未删除、未跳过、未降低断言

### 关键事实校验

- 精灵: 原始记录 6435 / 不同 ID 6433 / 重复 ID 2 (1712, 11627, 均完全相同)
- 技能: 原始记录 4077 / 重复 ID 6, 其中 5 对内容不同(旧字典索引会吞掉这 5 条)
- 装备 / 道具: 无重复
- 真实数据 JSONL 记录总数 38273 不变

### 交付与备份

- 交付包: D:\work\rocky-ai-deliverable-v2.1.2.zip
- 大小: 3036700 字节 (2.9 MiB)
- SHA256: 瑙佸寘澶栨枃浠?D:\work\rocky-ai-deliverable-v2.1.2.sha256 (閬垮厤鑷寚, 鍝堝笇鍦ㄦ墦鍖呭畬鎴愬悗璁＄畻)
- 历史包保留: rocky_ai-deliverable.zip / rocky_ai-deliverable-v2.1.zip / rocky_ai-deliverable-v2.1.1.zip
- 备份目录: D:\work\rocky-backups\20270101-v212-190347 (8 个修改前文件, git blob 逐字节校验)
- 明曦原始数据: 4 个文件哈希未变(只读)
- Git: 本地提交, **未推送 GitHub**; 交付包含第三方原始数据副本, 已在 NOTICE-数据说明.txt 标注勿公开发布
---

## 2027-01-01 19:35 V2.1.3 重复技能歧义修复

### 修改文件(修改前 SHA256 -> 修改后 SHA256, 前 12 位; 修改前版本取自 git HEAD)

| battle/catalog.py | 6D025446F41A | 8A55400D2BA6 |
| battle/recognizer.py | 941F973C2A99 | 20485E670406 |
| docs/MODIFICATION-LOG.md | 2B4C531BADAA | AA7EE884F86A |
| duplicate_report.py | (new) | 75175E72081C |
| README.md | CE5DD905A43D | 6C673728D2BE |

### 新增文件

| 文件 | SHA256 前 12 位 |
|---|---|
| tests/test_skill_duplicates.py | 44C3E9FED7B4 |
| docs/V2.1.3-重复技能歧义修复报告.md | D9E5156C28D1 |

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 200 tests, 200 通过 / 0 失败 / 0 跳过 / 0 错误
- 增量: V2.1.2 的 178 -> 200 (新增 22)
- 既有 178 个测试全部保留, 未删除、未跳过、未降低断言

### 重复技能处理结果(真实数据)

- 技能表 4077 条记录 / 4071 个不同 ID / 6 组重复, 全部记录可查
- 188 冲突字段 power(25 vs 60); 1317 / 1335 / 1579 冲突字段 description;
  1358 冲突字段 description + power(125 vs 100) + speed(7 vs 9); 1356 完全相同(等价记录)
- 单值接口 get_skill() / skill() 对重复 ID 抛 AmbiguousRecordError, 不再静默取第一条
- catalog.skills 改为受控视图: 重复 ID 的 [id] 与 .get(id) 均抛异常
- recognizer.static_skill(): 冲突字段标 UNKNOWN 并写明冲突取值; 一致字段照填;
  观测到的技能 ID 与当前 PP 保留; 完全相同的重复识别为等价记录

### 交付

- 交付包: D:\work\rocky-ai-deliverable-v2.1.3.zip
- SHA256: 瑙佸寘澶栨枃浠?D:\work\rocky-ai-deliverable-v2.1.3.sha256
- 历史包保留: rocky_ai-deliverable.zip / rocky_ai-deliverable-v2.1.zip /
  rocky_ai-deliverable-v2.1.1.zip / rocky-ai-deliverable-v2.1.2.zip
- 备份目录: D:\work\rocky-backups\20270101-v213-191811 (4 个修改前文件, git blob 逐字节校验)
- 明曦原始数据: 4 个文件哈希未变(只读)
- Git: 本地提交, 未推送 GitHub
---

## 2027-01-01 20:21 V2.1.4 精灵重复 ID 安全访问 / 目录映射接口一致性

基线: V2.1.3 (git HEAD 29803fe, main, 与 origin/main 同步)
备份目录: D:\work\rocky-backups\20270101-v214-202116\ (4 个修改前文件, git blob 逐字节校验一致)

### 修改文件(修改前 SHA256 -> 修改后 SHA256; 修改前版本取自 git HEAD 29803fe 的 blob)

| 文件 | 修改前 | 修改后 | 改动 |
|---|---|---|---|
| battle/catalog.py | 8A55400D2BA6B5A82E92683D30EB29806A9262B0B7F0F1D410CE70A76813D25F | A87FE8B92E130100320754D239784C0C79CADEB2E7E529F30B8185519A4E8E10 | SingleRecordView 由 dict 子类改为 collections.abc.Mapping; spirits / skills / equipment / items 四类目录统一受控只读视图; 新增 get_equipment_by_id / get_items_by_id; AmbiguousRecordError 增加 detail 参数; 单值接口缺失语义写进方法注释 |
| battle/recognizer.py | 20485E67040623F653058FE02A6F79D8B9264EE8B7ABF2D3BF5609D38D584707 | B6759166E83196720D6D343984AFB8442CA37E60D84EA54FDAAFEEE6BD28B22B | static_spirit 改三态(唯一 / 等价重复 / 冲突逐字段比较, 冲突字段标 UNKNOWN 并在 note 记录冲突取值); 新增静态方法 _resolve_field / _fill_spirit; _build_spirit 改观测优先(精灵 ID / 等级 / HP / 最大 HP / PP / 状态 / buff / 技能 ID / 当前技能 PP 一律以观测为准, 保留静态歧义 note) |
| README.md | 4D2F9D7A2D97DC0632A0EDC68C0D842B4C2AC6B4E00E97582FE0C422CC309913 | 071612A9D5EE116B7ABC605EA30AC6EF1DFE3F585924B90ECFD5C054CA1973AB | 测试数 200 -> 233; 目录结构补 battle/ 与 models/battle_state.py; 新增"V2.1.4 变更"小节与"API 说明(静态目录访问契约)"章节(skill() 缺失返回 None 与 get_skill() 缺失抛 KeyError 的差异写明; 受控视图六类操作语义写明) |
| docs/MODIFICATION-LOG.md | 59E436FBE4C54F0B14C37FA0889227B9430817D823A7186F2A3B6EA840731D2C | (自指: 本文件自身哈希见包外 SHA256 文件) | 追加 V2.1.4 条目与收尾提交说明 |

### 新增文件

| 文件 | 字节 | SHA256 |
|---|---:|---|
| tests/test_spirit_view.py | 12315 | A0D0941DE7812ED91AD922FC78A9B040E3CEFBEECD7BD0E4CDB1D8AC30B99FFF |
| docs/V2.1.4-修复报告.md | 13826 | 00573F9AC20FBCFC8ACCB920D6EA17B035455565A1100005CE08EF1D0E6A6FDA |
| docs/V2.1.4-目录访问路径审计.md | 8420 | E06DAB272E3F08F266FE3B9CC9CFB67236AA820C552777FE73BE2197D4C95382 |
| docs/V2.1.4-精灵重复ID诊断报告.md | 5753 | F2CCA7A4390EC0D2C1A6576D5B0E184498990C5726871A140DFC88C62F684687 |
| data/parsed/test_run_v214.txt | 37832 | 488FEA5FD890FA25386A5A76535528FB4BCF37D85516685722F29AC66C23E353 |

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 233 tests in 7.737s, 233 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0)
- 增量: V2.1.3 的 200 -> 233 (新增 33: SpiritViewTest 12 / StaticSpiritTest 7 /
  SkillApiCompatibilityTest 4 / RealDataRegressionTest 10)
- 既有 200 个测试全部保留, 未删除、未跳过、未降低断言
- 完整日志: data/parsed/test_run_v214.txt

### 关键事实校验(实际运行)

- 精灵: 原始记录 6435 / 不同 ID 6433 / 重复 ID 2 组(1712 相邻重复, 11627 隔行重复,
  两组逐字段全等); 技能: 原始记录 4077 / 重复 ID 6 组; 装备 / 道具 0 重复
- 真实数据 JSONL 记录总数 38273 不变(41 张表)
- battle_demo.py --save 输出与 V2.1.3 一致: confirmed=2 unknown=1 excluded=2 total=5;
  首选 1198 F088重炮 power=256.20 置信度 0.60; 备选 10001 睡眠
- 明曦 4 个原始文件 SHA256 未变(只读):
  MxMicroClient.config 54C0C64B7CF6ACDDF4857931FF92F8AF9EF9289AFADCEBAE6255932B0F52BF04
  AngelConfig.xml    3707930F7F33A118A096E79494B5D90F106EF2141BDE6ED100A71B26E3F9DDC3
  CombatConfig.xml   5036545500F7CE612703B14F25D7F92F87E86D615ABA6AC0FD0A4ACB817B16E1
  LadderMatchConfig.xml F83FC427733E17C4CACC238A93B21E82859341CAB06781A192BAC9DA3B49075F

### 访问路径审计结论

- 审计全部 30 个非测试 Python 文件; 生产代码中不存在任何通过普通字典访问
  绕过重复 ID 歧义检查的路径
- 目录视图取用点仅 3 处, 全部安全: recognizer.py 的 get_spirits_by_id / get_skills_by_id /
  catalog.equipment.get()
- 详见 docs/V2.1.4-目录访问路径审计.md

### 交付与备份

- 交付包: D:\work\rocky-ai-deliverable-v2.1.4.zip
- SHA256: 写包外文件 D:\work\rocky-ai-deliverable-v2.1.4.sha256 (避免自指, 打包完成后计算)
- 历史包保留: rocky_ai-deliverable.zip / rocky_ai-deliverable-v2.1.zip /
  rocky_ai-deliverable-v2.1.1.zip / rocky-ai-deliverable-v2.1.2.zip /
  rocky-ai-deliverable-v2.1.3.zip
- 备份目录: D:\work\rocky-backups\20270101-v214-202116 (4 个修改前文件, git blob 逐字节校验)
- 明曦原始数据: 4 个文件哈希未变(全程只读)
- Git: 首次提交后已经用户授权推送到 GitHub(详见下方「GitHub 上传」小节)
### 收尾提交(交付包纳入 packages/, 单独提交)

- 本轮代码/测试/文档改动为第一个提交; 交付包与 README 交付包索引行为第二个提交
- packages/rocky-ai-deliverable-v2.1.4.zip 已攳录到仓库; packages/SHA256SUMS.txt 追加本包条目
- README 的交付包索引表追加了本包行(字节数与 SHA256 前 16 位)
- 包内 README 的索引表**不含本包自身条目**(避免自指): 包的 SHA256 以包外文件
  D:/work/rocky-ai-deliverable-v2.1.4.sha256 为准
- 包内 README 的哈希为首个提交时的 071612A9D5EE116B7ABC605EA30AC6EF1DFE3F585924B90ECFD5C054CA1973AB,
  仓库中的 README 在第二个提交中又加了一行索引, 故与包内番本不同(预期行为, 与 V2.1.3 包一致)
### GitHub 上传(用户授权后执行)

- 仓库: https://github.com/yaoyaoming485-creator/rocky-ai-data-parser (公开)
- 分支: main 从 29803fe 推进到 fa1d074 (推送前本地领先 2 个提交)
- 标签: 新建注释标签 v2.1.4 -> daad4bb (与 v2.0 / v2.1.1 / v2.1.2 / v2.1.3 的锚定规则一致:
  标签指向当版代码与文档提交, 不包含后续的「交付包纳入 packages/」提交)
- 远端回验(从 origin/main 取 blob 重算 SHA256):
  packages/rocky-ai-deliverable-v2.1.4.zip = 3,082,319 字节,
  SHA256 54B220724BF12579EF27B542DFB7A466DF2E0F263F65B2F1BCF7C103DB0B1E6A, 与 D:\work 下的交付包逐字节一致
- 远端 packages/SHA256SUMS.txt 的 v2.1.4 行与实际哈希一致
- 推送后本地与 origin/main 同步(工作区干净, ahead/behind 0/0)
- 仓库仍为公开, 包含明曤客户端原始数据副本与 6 个交付包;
  本轮未改动这一状态, 仅按用户指令推送了本轮代码
- 说明: 交付包内容对应标签 v2.1.4 (daad4bb) 所指的代码快照, 不含本次推送记录;
  上传记录以仓库中的 docs/MODIFICATION-LOG.md 为准

---

---

## 2027-01-02 V3.0 第一阶段: 官方公开资料调查 + 采集系统 + 知识库骨架

基线: V2.1.4 (提交 daad4bb, 标签 v2.1.4) | 分支: v3.0-public-data

### 新增模块

| 文件 | 字节 | SHA256 前 16 位 |
|---|---:|---|
| sources/__init__.py | 467 | 5B1A301A6D85274E |
| sources/official_sites.py | 5963 | 1DBB7383809CC700 |
| sources/page_discovery.py | 2570 | 98E55AF7C9BAE2FD |
| sources/public_page_reader.py | 6468 | 67A736F7A68C637F |
| sources/source_registry.py | 3989 | AE71391FA872AD6D |
| sources/source_parser.py | 12749 | CC0632AEF8394C5F |
| sources/collector.py | 20355 | 93A896443A7812FA |
| knowledge/__init__.py | 489 | 71FC3A51C5CA44F6 |
| knowledge/rule_evidence.py | 3568 | 48052F31D981DA1E |
| knowledge/conflict_resolver.py | 5685 | 48F26E2449D3A298 |
| knowledge/pet_database.py | 9566 | 5AA9B6854A45B0CF |
| knowledge/skill_database.py | 7329 | DEE4E68B3323479F |
| knowledge/type_chart.py | 5747 | A514AE99FB6E9AD3 |
| knowledge/status_database.py | 3254 | E4D7FB4463A7C6C0 |
| knowledge/weather_database.py | 3915 | 2C87985F42D63615 |
| knowledge/equipment_database.py | 3046 | 6CD2E87A52D4A6BF |
| knowledge_report.py | 8364 | 1C3674B549E7A7D0 |
| tests/test_public_sources.py | 18579 | 6260353FDCB59430 |
| docs/V3.0-第一阶段报告.md | 13777 | EB44F1B9055A08F4 |

### 采集产物(结构化数据 + 来源登记)

| 文件 | 字节 | 行数 | SHA256 前 16 位 |
|---|---:|---:|---|
| data/external/source_registry.jsonl | 133312 | 233 | 6E0BB9A7BFB07198 |
| data/external/official_pets.jsonl | 2613155 | 4262 | 84AB8E48A0F611D6 |
| data/external/official_skills.jsonl | 2415758 | 2860 | EBC565EF5120A66E |
| data/external/official_type_relations.jsonl | 29058 | 39 | 442D88F7FD727403 |
| data/external/official_battle_rules.jsonl | 174558 | 310 | CA6FCAE083874FC0 |
| data/external/official_status_effects.jsonl | 751209 | 983 | 2F8DFB12D4E75035 |
| data/external/official_weather_effects.jsonl | 837278 | 1048 | 57F87DD9D78BB914 |
| data/parsed/test_run_v300.txt | 44034 | - | D0EEE99A7CBFF82F |

### 修改文件

| 文件 | 修改前 | 修改后 | 改动 |
|---|---|---|---|
| README.md | 38DC0711A9C8B627 | FD79EBEF4F36417E | 补 sources/ 与 knowledge/ 目录说明; 测试数 233 -> 282; 新增 V3.0 章节 |
| .gitignore | 4D2F9D7A2D97DC06 | DBB596EC667A9C19 | 新增 data/external/source_snapshots/ (原始快照不入库) |
| docs/MODIFICATION-LOG.md | C1890CD7146465D4 | (自指) | 追加本条目 |

### 采集来源(233 页)

| 等级 | 站点 | 页数 |
|---|---|---:|
| A | 洛克王国官网更新速递(roco.qq.com .../m8584/...) + 公告列表 | 13 |
| C | 洛克小册子 roco.dvg.cn (精灵/技能/详情) | 219 |
| C | 4399 news.4399.com (宠物大全 / 旧版相克表 / 新版相克表) | 1 |

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 282 tests in 8.172s, 282 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0)
- 增量: V2.1.4 的 233 -> 282 (新增 49, 全部离线, 不依赖官网在线)
- 既有 233 个测试全部保留, 未删除、未跳过、未降低断言
- 完整日志: data/parsed/test_run_v300.txt

### 关键事实校验(实际运行)

- 精灵: 客户端 6433 / 公开资料覆盖编号 2312 (35.9%) / 其中双属性 723 / 名称交叉验证 真冲突 4
- 原始字段语义: 2312 只可比对精灵上, sm=精力 2311 匹配, wg=物攻 2310, fy=物防 2310,
  sd=速度 2310, mg=魔攻 2311, mk=魔防 2311; mspeed 仍未定
- 技能: 客户端 4071 / 公开资料覆盖编号 2857 (70.2%); 技能 188 公开资料威力 60(客户端 25 与 60 冲突)
- 属性克制: 旧版(带表头)18 系别 / 新版 21 系别, 可比对 16, 克制集合一致 15, 倍率 UNKNOWN
- 状态/天气: 客户端 13 种状态 + 26 条天气规则; 外部证据 983 / 1048 条
- 原始 JSONL 仍 38273 行, 明曦 4 个原始文件 SHA256 未变
- 备份: 本阶段新增文件全部为新建, 未改动任何既有生产代码, 无需覆盖式备份
- Git: 分支 v3.0-public-data, 本阶段提交 029d390(feat: V3.0 第一阶段), 已推送到 origin/v3.0-public-data; main 仍在 a69f64b(未改), 旧标签与历史未动

---

## 2027-01-02 V3.0.1 补丁: 采集可靠性与知识合并修复

基线: V3.0 第一阶段(029d390 / 83300a2) | 分支: v3.0-public-data

### 修改文件(修改前 -> 修改后, SHA256 前 16 位)

| 文件 | 修改前 | 修改后 | 改动 |
|---|---|---|---|
| sources/public_page_reader.py | 67A736F7A68C637F | 9595E3FDA8CE0AAB | 恢复 TLS 验证; 只允许 HTTPS; 重定向逐跳校验域名; 校验最终 URL; 拒绝时给明确原因 |
| sources/official_sites.py | 1DBB7383809CC700 | E9BCCDF9B0291281 | site_by_url 改用 urlparse().hostname 精确匹配 |
| sources/collector.py | 93A896443A7812FA | 083B0D1A8785F39A | 离线重放加载来源登记表 + 快照哈希校验; 分页来源追溯; 字符集登记改为实际值 |
| knowledge/type_chart.py | A514AE99FB6E9AD3 | 9658AC5482126A03 | relation() 新增 UNKNOWN 边界(攻击/防御属性未覆盖 -> UNKNOWN) |
| knowledge/conflict_resolver.py | 48F26E2449D3A298 | 2DB895B8D2EB3637 | 新增 Candidate / OverrideRecord; 多条 override 互相冲突 -> UNKNOWN; 持久化覆盖仓库 |
| knowledge/skill_database.py | DEE4E68B3323479F | 08401442AB10F4C3 | 加载 override; 客户端全部重复记录参与冲突比较; 外部多来源合并/标冲突; 学习关系分级 |
| knowledge/pet_database.py | 5AA9B6854A45B0CF | 022EB69578A1ACD2 | 新增 stats_fields(); 元素/种族值证据合并与冲突标记 |
| battle/analyst.py | C536277726E507A9 | 494977C78633255B | 文案改为“语义已由公开资料确证”并指向 knowledge/pet_database.py |
| battle/catalog.py | A87FE8B92E130100 | 511A0D2BAE2EFA90 | 注释更新(语义确证情况) |

### 新增文件

| 文件 | 字节 | SHA256 前 16 位 |
|---|---:|---|
| tests/test_v301_reliability.py | 22966 | FC116422ADB31878 |
| data/parsed/test_run_v301.txt | 50368 | 557D62390802E212 |
| data/parsed/knowledge_coverage_v301.json | 13331 | 926EB3473FEBCB55 |
| data/external/verified_overrides.jsonl | 0 | E3B0C44298FC1C14 |
| data/external/verified_overrides.README.md | 963 | 7F8551314D399638 |

### 采集产物重新生成(来源与字符集修正后)

| 文件 | 修改前 | 修改后 |
|---|---|---|
| data/external/source_registry.jsonl | 6E0BB9A7BFB07198 | A312D874613322A6 |
| data/external/official_pets.jsonl | 84AB8E48A0F611D6 | 1FE33A9932DBABAE |
| data/external/official_skills.jsonl | EBC565EF5120A66E | FAA46766C98F7C3A |
| data/external/official_type_relations.jsonl | 442D88F7FD727403 | 88F3E99112B709B6 |
| data/external/official_battle_rules.jsonl | CA6FCAE083874FC0 | B47D1A4CA445B88F |
| data/external/official_status_effects.jsonl | 2F8DFB12D4E75035 | 0814D164B1E153DA |
| data/external/official_weather_effects.jsonl | 57F87DD9D78BB914 | 9E820B6AA8AF6EC1 |

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 330 tests in 18.969s, 330 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0)
- 增量: V3.0 的 282 -> 330 (新增 48, 全部离线)
- 既有 282 个测试全部保留, 未删除、未跳过、未降低断言
- 完整日志: data/parsed/test_run_v301.txt

### 实测验证

- 来源追溯抽查: 14668 条来源条目, 与 source_registry.jsonl 逐字段一致 14668 (100%), 不一致 0
- 字符集分布: utf-8 217 页 / gb18030 16 页
- SSL 与重定向: 白名单通过 / 非白名单拒绝 / 后缀伪装拒绝 / 非 HTTPS 拒绝 / 重定向外站拒绝 / HTTPS 降级拒绝 / 白名单内重定向通过
- 离线重放: exit=0, 产物与在线采集逐项一致(精灵 3712 / 技能 2860 / 相克 39 / 规则 310 / 状态 983 / 天气 1048 / 登记 233)
- 离线模式网络请求数: 0
- 原始数据: tables jsonl 仍 38273 行; SpiritSkillDes 仍 4077 行; 明曦 4 个原始文件 SHA256 未变
- battle_demo.py --save: exit=0, 输出与 V3.0 一致

### 备份与 Git

- 备份: D:\work\rocky-backups\v301-20270102-211359 (11 个修改前文件 + 清单, 逐字节校验)
- Git: 分支 v3.0-public-data; main 未修改; 旧标签与历史未动
- 原始页面快照继续 gitignore, 未进仓库; 未收录整站镜像/图片/账号令牌

---

## 2027-01-02 V3.1 真实战局输入 MVP(截图 -> 识别 -> 人工确认 -> BattleState)

基线: V3.0.1 (提交 9f31d4f) | 分支: v3.1-battle-observation

### 修改文件(修改前 -> 修改后, SHA256 前 16 位)

| 文件 | 修改前 | 修改后 | 改动 |
|---|---|---|---|
| models/battle_state.py | 1A6A0B9202902F7F | 080170D9429987E9 | Field 新增 status/confidence/confirmed_by_user/source/candidates; to_dict() 形状不变(向后兼容); 新增 to_observation_dict() |
| .gitignore | DBB596EC667A9C19 | BD290677448596D9 | 新增 data/observations/(截图与会话存档不入库) |

### 新增文件

| 文件 | 字节 | SHA256 前 16 位 |
|---|---:|---|
| observation/__init__.py | 536 | DEBEEA39870C9E69 |
| observation/screenshot_reader.py | 16791 | A2B692379EFF17E4 |
| observation/battle_parser.py | 16943 | 83C45C319A0DE77B |
| observation/field_confidence.py | 9046 | 6D261872D9E062A3 |
| observation/manual_input.py | 3001 | AC0D1801CDF3B0B7 |
| observation/observation_validator.py | 5463 | D64D834AD82A680C |
| observation/battle_session.py | 19842 | D09790A9D959C08E |
| ui/dashboard/__init__.py | 28 | 1978CADECA58EA0E |
| ui/dashboard/server.py | 14666 | 7A35F4E21D6DAC83 |
| ui/dashboard/static/index.html | 3144 | 57ECFD5A52192C06 |
| ui/dashboard/static/app.js | 11630 | 4929C08D9600B2C7 |
| ui/dashboard/static/style.css | 3744 | 767856881BC207ED |
| battle_dashboard.py | 1168 | F6E26483D395B2F3 |
| tests/test_observation.py | 25852 | 8FF9FF48A968552F |
| data/parsed/test_run_v31.txt | 57315 | EDFEA041878BA135 |
| docs/samples/v3.1-示例截图.png | 1357 | F0210E9C620202BD |
| docs/samples/v3.1-识别结果.json | 49846 | C1E2D19659390EA2 |
| docs/samples/v3.1-BattleState.json | 24154 | 022D1A2AB0A9B95A |

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 387 tests in 32.498s, 387 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0)
- 增量: V3.0.1 的 330 -> 387 (新增 57, 全部离线)
- 既有 330 个测试全部保留, 未删除、未跳过、未降低断言
- 完整日志: data/parsed/test_run_v31.txt

### 实测验证

- 面板端到端: python -m ui.dashboard.server 真实启动，首页 200；会话、上传、确认均通过
- 识别结果: 我方 喵喵 置信度 0.95, HP 90/120, 技能 1 条; 敌方面板 None(无坐标文本, 已写明原因)
- OCR 后端: null=True sidecar=True tesseract=False(本机未装 tesseract, 项目仍正常启动, 不伪造识别结果)
- 原始数据: tables jsonl 仍 38273 行; SpiritSkillDes 仍 4077 行; 明曦 4 个原始文件 SHA256 未变
- 截图目录 data/observations/ 已 gitignore, 未进仓库; 未收集账号/令牌/个人数据

### 备份与 Git

- 备份: 本轮主要为新增文件; 被修改的 models/battle_state.py 与 .gitignore 已记录修改前哈希(上表)
- Git: 分支 v3.1-battle-observation; main 未修改; 旧标签与历史未动
- 推送目标: origin/v3.1-battle-observation(不合并 main)

---

## 2027-01-02 V3.2 明曦只读实时数据通道探测器

基线: V3.1 (提交 907123b) | 分支: v3.2-mingxi-data-channel

### 新增文件

| 文件 | 字节 | SHA256 前 16 位 |
|---|---:|---|
| tools/__init__.py | 60 | 1F0B8CFA863B2C07 |
| tools/mingxi_probe/__init__.py | 642 | 26BAF074DB375216 |
| tools/mingxi_probe/paths.py | 1612 | 6E7E6559E6480412 |
| tools/mingxi_probe/config_probe.py | 5162 | A3CF17F5B02172C1 |
| tools/mingxi_probe/file_monitor.py | 6988 | 9AAAC4716D05B180 |
| tools/mingxi_probe/uia_probe.py | 8266 | 95F00A0EC4A93A1A |
| tools/mingxi_probe/uia_dump.ps1 | 4149 | 11496F86473924C4 |
| tools/mingxi_probe/uia_selftest.ps1 | 1904 | E5D6A1EE504C6330 |
| tools/mingxi_probe/report.py | 8122 | 34EED13CE35F1526 |
| tools/mingxi_probe/__main__.py | 2250 | 9E936D1FCC0E110D |
| tools/run_mingxi_probe.ps1 | 1678 | A78242754E035305 |
| tests/test_mingxi_probe.py | 13106 | 53D63137F6EAD5B4 |
| data/probe/mingxi_probe_report.json | 25823 | C34DC0F496C3C02E |
| data/parsed/test_run_v32.txt | 60292 | BA6AFAE5383EB279 |

### 修改文件

| 文件 | 修改前 | 修改后 | 改动 |
|---|---|---|---|
| README.md | 38DC0711A9C8B627 | (本轮更新) | 补 V3.2 章节与目录说明; 测试数 387 -> 412 |
| docs/MODIFICATION-LOG.md | F24B9F418516C8AD | (自指) | 追加 V3.2 条目 |

### 实测结果(本机)

- 明曦客户端: **本机未安装**(无进程、无注册表项、无安装目录), 仅剩 2026-01-01 的数据目录
- 控制面: UIA 管道自检通过(自建窗口读到 16 个控件), 并在本机枚举到 11 个真实顶层窗口; 明曦窗口 0 个
- 配置项实测: isCombatRecordEnabled=false, combatRecordFlags=10617352(0xA20208, 置位 bit 3/9/17/21/23), isWatcherEnabled=true, watcherModeFlags=3(bit 0/1), isReplayOnly=false
- 文件监测: 20 秒窗口, 0 事件; 目录共 9 个文件(1 配置 + 3 静态 XML + 5 PNG 素材缓存), 疑似战斗记录/回放文件 0 个
- 结论: 本机不存在可读的明曦实时战局数据出口

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 412 tests in 16.652s, 412 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0)
- 增量: V3.1 的 387 -> 412 (新增 25, 全部离线)
- 既有 387 个测试全部保留, 未删除、未跳过、未降低断言
- 完整日志: data/parsed/test_run_v32.txt

### 安全边界

- 不使用截图/OCR/图像识别; 不读进程内存; 不注入; 不 Hook; 不修改明曦文件; 不输出账号/密码/Token
- SafetyTest 以源码断言固化这些约束(不得出现 ReadProcessMemory / ImageGrab / SetWindowsHookEx / pytesseract 等)

### 备份与 Git

- 备份: 本轮为纯新增模块, 无需覆盖式备份; 既有生产代码未修改
- Git: 分支 v3.2-mingxi-data-channel; main 未修改; 旧标签与历史未动
- 推送目标: origin/v3.2-mingxi-data-channel(不合并 main)

---

## 2027-01-02 V3.3 论坛知识库与天梯实战数据建设

- 基线: V3.2 提交 42f6117 (分支 v3.2-mingxi-data-channel)
- 本轮分支: v3.3-community-knowledge (从 v3.2-mingxi-data-channel 新建)
- main 与历史标签未修改; 未覆盖任何历史提交
- 备份目录: D:\work\rocky-backups\v33-20270103-000102

### 备份文件(修改前的版本)

| 文件 | 备份路径 | 修改前 SHA256 |
|---|---|---|
| README.md | D:\work\rocky-backups\v33-20270103-000102\README.md | DE37E7C37B7EF131EDDA38D6DB00898751583E49C4EDC53FC0731583C2A71F10 |
| .gitignore | D:\work\rocky-backups\v33-20270103-000102\.gitignore | BD290677448596D9368134725A3289DFA0C376D256FD7B606F7358391DCD63C6 |
| sources/official_sites.py | D:\work\rocky-backups\v33-20270103-000102\sources__official_sites.py | E9BCCDF9B0291281620B0087DB06E9F70D90A586453850FB51A724D09BCB6999 |

### 新增文件

| 文件 | 字节 | SHA256 |
|---|---|---|
| sources/forum_sites.py | 2660 | 5B077A42E8599E6D662DF8F8B727B7E1766CA129AD36B70657D893976B52862E |
| sources/discuz_reader.py | 7109 | C63E38EA1213D7088C2233DF0E620DBBAD0666D544768D706DECB2AB78AFE646 |
| sources/forum_parser.py | 10627 | 97D40AFA39CAE8654FC2E0B26C34A36652454E55C02B07D9B1C383AF063661B4 |
| sources/forum_collector.py | 6716 | 8DD2EAA3AC37C2954A5735D87FE9A5644C106C8C7FCE39C696DC31967466A78B |
| sources/community_video.py | 9255 | F5AC7089E9664EA794799679DD0B82B6F83B1724CB0B480C25E30E41202A80EB |
| knowledge/community_schema.py | 4402 | 85383DB32931C8F8502AC0E3C262B40C3A7F2E47EBA6A58A3CBF52BB661AA2A8 |
| knowledge/community_extractor.py | 19882 | 06973E9550B2479EDFC437B90276C5578F18BE96C625AECFC96450851DA1CBE2 |
| knowledge/community_registry.py | 9745 | D114ABBC8607E0389918A2329993748C21DE7AD6E819E53AC041CCFB295612BB |
| knowledge/community_query.py | 6845 | FFF86A9B4E465DAD6871478453E6E2F0A81BD5B687C14AF9B6AD068E94CDBFB3 |
| tools/collect_community.py | 8893 | 9098F57C1427A22FE304D48F9441CAD460657288B28D8C19E675382A78FB6CAB |
| tests/test_community.py | 41198 | BEF844F1F2A3B3E5D56753A43A19F657E43D214D187541A7C819205DD42F4257 |
| docs/V3.3社区知识库说明.md | 10559 | E256B1485FDC57B4C567F209BB190C1B534B967F0E31C66546EDE2408C1369A0 |
| docs/V3.3论坛采集报告.md | 7761 | 1647E71B79E56FFCB32DCBEFB15447D770C09C22D87CF694FEF3157AE7B905D7 |
| docs/实战案例标注规范.md | 3624 | 9BADB787D2C78B2CD1E67B5421E85FC9CAA3E0EBAC1FB7179AD2D191A5F00828 |
| docs/实战案例标注模板.json | 893 | 7C28B1A40627BE4B60486D5D69A0593DEA1E5453C0A0D75E755C240759C37EC2 |
| data/parsed/test_run_v33.txt | 66625 | 3B0BABEDA552D6FE786B2A903AB0D7D33B0C2BE42813F56048D568D901B29488 |
| data/community/forum_threads.jsonl | 13228 | E1E7C93D016E9D318DA20F682477F10BAB5756556F945C67EC3E5C93C8DC7BCF |
| data/community/forum_posts.jsonl | 994023 | 0367032278F680967B7655CF0CB3DB730B5DB6FC4269B06D1342A5CD44D067AD |
| data/community/skill_facts.jsonl | 6038700 | 3E184863A2C9240BFCFC99D65261401111C7602056A1FA39C824F04509611BF2 |
| data/community/spirit_facts.jsonl | 1194756 | BF2576EBE0BC52C2C252FC432BDB173378BC3C0522D08A285A8504091CF6CA9E |
| data/community/battle_rules.jsonl | 592704 | 5B9F6387C7A7C5CD9A7DAD5B388EA9EDBF2B200267DCF258B8256F35DF690ACC |
| data/community/patch_history.jsonl | 95776 | 80859B07C6F6521FE33BB0EA980DC177AE3B3184DF53524A77449F33C9D06F72 |
| data/community/ladder_rotation.jsonl | 7144 | 686AA567A60BD67719F6346CE29299E3F65A906580283EABFB65936FC692525A |
| data/community/video_registry.jsonl | 3555 | E89A4E285DB0B98549377485A13547903A1785F49EE0264AE397E1FE5CDE92AB |
| data/community/battle_samples.jsonl | 0 | E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855 |
| data/community/collection_summary.json | 4515 | 0B189CBE8E96A98FC040C0A15FBFC3935D5FBFFF657EAACDEEC5D1C8730F5DE7 |

### 修改文件

| 文件 | 修改前 | 修改后 | 字节 |
|---|---|---|---|
| README.md | DE37E7C37B7EF131EDDA38D6DB00898751583E49C4EDC53FC0731583C2A71F10 | DC8D5C209465262F1C0850A253457F2758C00E251A5DD48417D59A1A52B76FF8 | 23472 |
| .gitignore | BD290677448596D9368134725A3289DFA0C376D256FD7B606F7358391DCD63C6 | 4D5F01B46DB9B71B5FDFC57EAF3BDAF65A341C78B4987DE7360A29B1E54F0934 | 1031 |
| sources/official_sites.py | E9BCCDF9B0291281620B0087DB06E9F70D90A586453850FB51A724D09BCB6999 | 9AF86832CD82E77E90A94A699D4B91A87BB7EDBDA3C7DF5B3A329DF33A7ACAC3 | 7604 |

### 本轮实现要点

- 论坛采集: Discuz! X3 公开页面, 同主机请求间隔 >= 2 秒, 超时 30 秒, 失败重试 2 次, 原始快照落 data/community/cache/(gitignored)
- 来源等级按作者身份逐条判定(A/B/C/UNKNOWN); 位于官方论坛不自动升 A
- 数值必须有上下文关键词: 关键词在前直接定类, 数值在前按前后 6 字最近关键词定类, 否则记 numeric_ambiguous + UNKNOWN
- 技能版本历史按发表日期分组: 同日差异算冲突, 跨日期差异算版本调整; 旧值不删除, 生效日期不明填 UNKNOWN
- 冲突事实全部保留并标记 conflict, 不覆盖、不删除
- 手游(《洛克王国：世界》)资料在抽取入口整层排除
- B 站只取公开元数据与字幕; UP 主按 uid 隔离; 无字幕或无时间证据不生成回合样本
- 现有推荐公式未修改, V3.0/V3.1/V3.2 行为未变

### 实测结果(本机)

- 分类页 5 页, 发现主题 199 个, 版主 8 位
- 采集主题 18 个 / 446 个楼层(重点主题 6 个 + 近期主题 12 个)
- 事实 9075 条: skill_name 1171 / skill_effect 1178 / pp 1144 / speed 1178 / power 698 / duration 625 / numeric_ambiguous 132 / 精灵类 1077 / 战斗规则 436 / 天梯 7
- 来源等级(按楼层): A 2 / B 320 / C 124 / UNKNOWN 0
- 技能版本历史 77 条; 冲突 8 组(全部保留)
- B 站视频 7 个: 6 个元数据实采 + 1 个 metadata_fallback; 全部无公开字幕, 回合样本 0 条
- 标题与任务书不一致 2 处已如实记录: tid=166455 实际为『游戏回合末后的特殊胜利结算』, tid=152843 用『&』而非『与』

### 测试

- 命令: python -m unittest discover -s tests -t . -v
- 结果: Ran 460 tests, 460 通过 / 0 失败 / 0 跳过 / 0 错误 (exit=0)
- 增量: V3.2 的 412 -> 460 (新增 48, 全部离线, 不访问论坛与 B 站)
- 既有 412 个测试全部保留, 未删除、未跳过、未降低断言
- 完整日志: data/parsed/test_run_v33.txt

### 安全边界

- 只读公开页面; 不登录、不绕验证码、不改访问控制; 不注入、不 Hook、不读进程内存; 不用截图/OCR
- 不提交整站镜像: 原始快照在 gitignored 目录, 仓库内只保留结构化字段、来源链接与证据摘要
- 抓取失败记录错误, 不静默当成功

### Git

- 分支: v3.3-community-knowledge; main 未修改; 旧标签与历史未动
- 推送目标: origin/v3.3-community-knowledge(不合并 main)
