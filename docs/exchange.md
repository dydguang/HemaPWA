# Lab export and local terminology · 检验导出与术语组件

## FHIR R4 collection

In **Records → FHIR R4**, an owner or administrator can download the selected patient's confirmed lab rows across all dates and admissions. The authenticated endpoint is `GET /api/patients/{patient_id}/export.fhir.json`. It returns `application/fhir+json`. There is no remote upload, import or synchronization.

| Source | R4 field | Behavior |
| --- | --- | --- |
| Selected record | Patient | Fresh UUID per export, no demographics or application ID |
| Confirmed lab row | Observation | References the temporary Patient. Pending drafts are excluded |
| Test label and optional code | code.text and code.coding | Local namespace only. No inferred LOINC code |
| Numeric result | valueQuantity | Stored unit text, no unit conversion or UCUM assertion. Missing or nonfinite numbers use dataAbsentReason |
| Measurement date | effectiveDateTime | Naive timestamps use calendar date only. Offset-aware times retain offset. Invalid dates are omitted |
| Laboratory release status | status | Unknown. App review does not establish the source lab's release status |

Reference ranges, flags, attachments, diagnoses and notes are outside this format. Retained dates, units and custom test labels can contain sensitive data. This file is **not anonymous**. Test with fictional inputs only.

仅所有者或管理员可使用此导出。文件覆盖该患者全部住院周期和日期，不受当前显示筛选限制。临时标识符每次变化，不能用来跨文件匹配患者。保留日期与自定义检验名称，不能视为脱敏。此功能只做单向导出，未验证医院接入或地区实施规范。

The [R4 Bundle](https://hl7.org/fhir/R4/bundle.html) and [Observation](https://hl7.org/fhir/R4/observation.html) definitions describe the underlying resources. The browser test parses the downloaded example with fhir.resources 6.1.0. This checks model structure only.

## Standalone Python package

With Python 3.10+ in a fresh virtual environment, run from the repository root:

~~~sh
python -m pip install ./backend
~~~

~~~python
from hema_terms import normalize_lab, normalize_drug, normalize_diagnosis

assert normalize_lab("Hb")["code"] == "HGB"
assert normalize_lab("血红蛋白")["code"] == "HGB"
assert normalize_lab("custom test")["code"] is None
assert normalize_diagnosis("summary")["code"] is None
~~~

The distribution is hemapwa-terms. It installs only the hema_terms module and has no runtime dependencies. No API, network call or database is needed at runtime. This is a small local dictionary. Diagnosis matching cannot interpret negation, timing or uncertainty. A suggested default unit never establishes a measurement's actual unit.

术语包独立运行，不需要启动患者管理系统。内部编码仅用于本项目。未命中返回空编码。诊断关键词不能判断否定、既往史或疑似状态，结果需人工核对。
