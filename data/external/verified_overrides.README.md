# verified_overrides —— 人工核验覆盖(verified_overrides 层)

只有走完**显式核验流程**的取值才能写进这个文件。
C 级外部资料(洛克小册子 / 4399)即使与客户端数据不同, 也**不能**自动升格成核验覆盖;
它们只能作为 external_data 层证据存在。

每行一条 JSON, 字段:

| 字段 | 说明 |
|---|---|
| entity_type | 实体类型, 例如 skill |
| entity_id | 实体 ID, 例如 188 |
| field | 字段名, 例如 power |
| value | 核验后的取值 |
| verified_by | 核验人或核验方式 |
| verified_at | 核验日期(YYYY-MM-DD) |
| evidence_url | 证据 URL 或实战验证记录出处 |
| note | 核验说明 |
| source_level | 证据来源等级, 默认 A |

示例(空文件, 不含真实条目):

    {"entity_type": "skill", "entity_id": "188", "field": "power",
     "value": 60, "verified_by": "...", "verified_at": "YYYY-MM-DD",
     "evidence_url": "https://...", "note": "..."}
