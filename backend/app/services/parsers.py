import re
from typing import Any

import httpx

from app.config import get_settings
from app.services.terminology import normalize_drug, normalize_lab


LAB_PATTERNS = {
    "WBC": [r"(?:WBC|白细胞(?:计数)?|白细胞数|白血球|white\s*blood\s*cell(?:s)?)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(10\^?9/L|×10\^?9/L|x10\^?9/L|G/L)?"],
    "HGB": [r"(?:HGB|Hb|血红蛋白|血色素|hemoglobin)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(g/L)?"],
    "PLT": [r"(?:PLT|血小板(?:计数)?|血小板数|platelet(?:s)?)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(10\^?9/L|×10\^?9/L|x10\^?9/L|G/L)?"],
    "NEUT#": [r"(?:NEUT#|NEUT\s*#|NEUT\s*ABS|ANC|中性粒细胞(?:绝对值|计数|数)?|中性粒细胞绝对计数|中性粒细胞数|neutrophil(?:s)?\s*(?:absolute|abs|count)?)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(10\^?9/L|×10\^?9/L|x10\^?9/L|G/L)?"],
    "NEUT%": [r"(?:NEUT%|NEUT\s*%|NEU%|中性粒细胞(?:百分比|比例|比率|%)|中性粒细胞百分率|neutrophil(?:s)?\s*%)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(%)?"],
    "CRP": [r"(?:CRP|C反应蛋白|C-反应蛋白|c\s*reactive\s*protein)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(mg/L)?"],
    "PCT": [r"(?:PCT|降钙素原|procalcitonin)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(ng/mL|μg/L|ug/L)?"],
    "ALT": [r"(?:ALT|丙氨酸氨基转移酶|谷丙转氨酶|alanine\s*aminotransferase)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(U/L)?"],
    "AST": [r"(?:AST|天门冬氨酸氨基转移酶|天冬氨酸氨基转移酶|谷草转氨酶|aspartate\s*aminotransferase)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(U/L)?"],
    "TBIL": [r"(?:TBIL|T-BIL|总胆红素|胆红素总量|total\s*bilirubin)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(μmol/L|umol/L)?"],
    "CREA": [r"(?:CREA|Cr|CRE|肌酐|血肌酐|creatinine)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(μmol/L|umol/L)?"],
}

LAB_PLAUSIBLE_RANGES = {
    "WBC": (0, 300),
    "HGB": (0, 250),
    "PLT": (0, 2000),
    "NEUT#": (0, 300),
    "NEUT%": (0, 100),
    "CRP": (0, 500),
    "PCT": (0, 200),
    "ALT": (0, 5000),
    "AST": (0, 5000),
    "TBIL": (0, 1000),
    "CREA": (0, 3000),
}

LAB_PATTERNS.update(
    {
        "ALB": [r"(?:ALB|白蛋白|清蛋白|Albumin)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(g/L)?"],
        "BUN": [r"(?:BUN|UREA|尿素氮|尿素|blood\s*urea\s*nitrogen)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(mmol/L)?"],
        "UA": [r"(?:UA|URIC|尿酸|uric\s*acid)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(μmol/L|umol/L)?"],
        "Na": [r"(?:\bNa\+?\b|钠|血钠|sodium)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(mmol/L)?"],
        "K": [r"(?:\bK\+?\b|钾|血钾|potassium)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(mmol/L)?"],
        "Cl": [r"(?:\bCl-?\b|氯|血氯|chloride)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(mmol/L)?"],
        "Ca": [r"(?:\bCa(?:2\+)?\b|钙|血钙|calcium)[^\d<>-]*([<>]?\d+(?:\.\d+)?)\s*(mmol/L)?"],
    }
)

LAB_PLAUSIBLE_RANGES.update(
    {
        "ALB": (0, 80),
        "BUN": (0, 80),
        "UA": (0, 2000),
        "NA": (80, 200),
        "K": (1, 10),
        "CL": (60, 140),
        "CA": (0.5, 5),
    }
)

CUSTOM_LAB_RE = re.compile(
    r"CUSTOM_LAB\s*:\s*name=([^;]+);\s*value=([<>]?\d+(?:\.\d+)?);\s*unit=([^;]*)",
    flags=re.IGNORECASE,
)

CHEMO_REGIMENS = {
    "VDCP": ["长春新碱", "柔红霉素/伊达比星", "环磷酰胺", "泼尼松/地塞米松"],
    "VP": ["长春新碱", "泼尼松"],
    "DA": ["柔红霉素/去甲氧柔红霉素", "阿糖胞苷"],
    "IA": ["伊达比星", "阿糖胞苷"],
    "Hyper-CVAD": ["环磷酰胺", "长春新碱", "多柔比星", "地塞米松", "甲氨蝶呤", "阿糖胞苷"],
}

SUPPORTIVE_TYPES = {
    "升白细胞": ["升白", "升白细胞", "升白针", "G-CSF", "粒细胞集落刺激因子", "非格司亭", "瑞白", "聚乙二醇重组人粒细胞刺激因子"],
    "输红细胞": ["输红细胞", "红细胞悬液", "悬浮红细胞", "洗涤红细胞"],
    "输血小板": ["输血小板", "单采血小板", "机采血小板", "血小板1治疗量", "血小板2治疗量"],
    "促血小板生成": ["罗普司亭", "TPO", "艾曲泊帕", "海曲泊帕"],
    "免疫球蛋白": ["丙种球蛋白", "静注人免疫球蛋白", "IVIG"],
}

MEDICATIONS = {
    "chemotherapy": ["阿糖胞苷", "柔红霉素", "去甲氧柔红霉素", "伊达比星", "高三尖杉酯碱", "地西他滨", "阿扎胞苷", "维奈克拉", "长春新碱", "环磷酰胺", "泼尼松", "地塞米松"],
    "supportive": [
        "甲氨蝶呤",
        "亚叶酸钙",
        "粒细胞集落刺激因子",
        "G-CSF",
        "非格司亭",
        "瑞白",
        "罗普司亭",
        "TPO",
        "艾曲泊帕",
        "海曲泊帕",
        "美司钠",
        "丙种球蛋白",
        "升白",
        "输红细胞",
        "红细胞悬液",
        "输血小板",
        "单采血小板",
    ],
    "antibiotic": [
        "美罗培南",
        "亚胺培南西司他丁",
        "亚胺培南",
        "比阿培南",
        "头孢哌酮舒巴坦",
        "哌拉西林他唑巴坦",
        "头孢他啶",
        "头孢吡肟",
        "氨曲南",
        "万古霉素",
        "替考拉宁",
        "利奈唑胺",
        "达托霉素",
        "左氧氟沙星",
        "莫西沙星",
        "阿米卡星",
        "替加环素",
        "多黏菌素B",
        "伏立康唑",
        "泊沙康唑",
        "伊曲康唑",
        "氟康唑",
        "卡泊芬净",
        "米卡芬净",
        "两性霉素B",
        "脂质体两性霉素B",
        "阿昔洛韦",
        "更昔洛韦",
        "缬更昔洛韦",
        "膦甲酸钠",
        "奥司他韦",
        "恩替卡韦",
        "替诺福韦",
    ],
}

EXTRA_RELEVANT_MEDICATIONS = {
    "chemotherapy": [
        "长春新碱", "环磷酰胺", "柔红霉素", "伊达比星", "阿糖胞苷", "甲氨蝶呤", "地塞米松", "泼尼松",
        "维奈克拉", "氟马替尼", "伊马替尼", "达沙替尼", "奥雷巴替尼", "贝林妥欧单抗", "奥妥珠单抗",
    ],
    "supportive": [
        "输红细胞", "红细胞悬液", "悬浮红细胞", "洗涤红细胞", "输血小板", "单采血小板", "机采血小板",
        "血小板治疗量", "血浆", "冷沉淀", "升白", "瑞白", "G-CSF", "非格司亭", "聚乙二醇重组人粒细胞刺激因子",
        "罗普司亭", "TPO", "艾曲泊帕", "海曲泊帕", "免疫球蛋白", "丙种球蛋白", "IVIG",
    ],
    "antibiotic": [
        "美罗培南", "亚胺培南西司他丁", "亚胺培南", "比阿培南", "头孢哌酮舒巴坦", "哌拉西林他唑巴坦",
        "头孢他啶", "头孢吡肟", "氨曲南", "万古霉素", "替考拉宁", "利奈唑胺", "达托霉素",
        "左氧氟沙星", "莫西沙星", "阿米卡星", "替加环素", "多黏菌素B", "伏立康唑", "泊沙康唑",
        "伊曲康唑", "氟康唑", "卡泊芬净", "米卡芬净", "两性霉素B", "脂质体两性霉素B",
        "阿昔洛韦", "更昔洛韦", "缬更昔洛韦", "膦甲酸钠", "奥司他韦", "恩替卡韦", "替诺福韦",
    ],
}

DATE_RE = r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?)"
DATETIME_RE = re.compile(r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?)(?:\s*(\d{1,2})[:：时](\d{1,2})?)?")
TEMP_RE = re.compile(r"体温[^\d]{0,8}(\d{2}(?:\.\d)?)\s*℃?")
MICRO_RE = re.compile(r"(血培养|尿培养|痰培养|咽拭子|导管培养).{0,30}?(阳性|阴性|检出|未检出)?(.{0,30})")


def parse_document(document_type: str, text: str) -> tuple[str, dict[str, Any]]:
    if document_type == "lab_report":
        parser_name, payload = "lab_rule_parser_v2", parse_lab_report(text)
    elif document_type == "order_sheet":
        parser_name, payload = "order_medication_rule_parser_v2", parse_order_sheet(text)
    elif document_type in {"admission_note", "progress_note", "discharge_summary"}:
        parser_name, payload = "llm_timeline_only_v1", structure_note_timeline_with_llm(document_type, text)
    else:
        parser_name, payload = "llm_note_structuring_v1", structure_note_with_llm(document_type, text)
    return parser_name, normalize_payload_terminology(payload)


def normalize_payload_terminology(payload: dict[str, Any]) -> dict[str, Any]:
    for lab in payload.get("labs") or []:
        if not isinstance(lab, dict) or not lab.get("item_name"):
            continue
        original = lab["item_name"]
        term = normalize_lab(original)
        lab["item_name"] = term["name"]
        lab["standard_code"] = term["code"]
        lab["standard_name"] = term["display_name"]
        lab["unit"] = lab.get("unit") or term["default_unit"]
        if str(original).strip() != str(lab["item_name"]).strip():
            lab["original_item_name"] = original

    for group in ("treatments", "antibiotics"):
        for item in payload.get(group) or []:
            if not isinstance(item, dict) or not item.get("drug_name"):
                continue
            original = item["drug_name"]
            term = normalize_drug(original)
            item["drug_name"] = term["name"]
            item["standard_code"] = term["code"]
            item["standard_name"] = term["name"] if term["code"] else None
            item["category"] = item.get("category") or term["category"]
            item["support_type"] = item.get("support_type") or term["support_type"]
            if str(original).strip() != str(item["drug_name"]).strip():
                item["original_drug_name"] = original
            for component in item.get("components") or []:
                if isinstance(component, dict) and component.get("drug_name"):
                    component_term = normalize_drug(component["drug_name"])
                    component["standard_code"] = component_term["code"]
                    component["drug_name"] = component_term["name"]
    return payload


def parse_lab_report(text: str) -> dict[str, Any]:
    labs = []
    warnings = []
    for item_name, patterns in LAB_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if not match:
                continue
            raw_value = match.group(1)
            unit = match.group(2) if len(match.groups()) >= 2 else None
            value = _to_float(raw_value)
            abnormal_flag = "flagged" if raw_value.startswith(("<", ">")) else _lab_abnormal_flag(item_name, value)
            if abnormal_flag == "suspicious":
                warnings.append(f"{item_name}={value} looks outside the plausible range; please verify OCR decimal point/unit before confirming.")
            labs.append(
                {
                    "item_name": item_name,
                    "value": value,
                    "unit": unit,
                    "reference_range": None,
                    "abnormal_flag": abnormal_flag,
                    "measured_at": _first_date(text),
                }
            )
            break

    for match in CUSTOM_LAB_RE.finditer(text):
        item_name = match.group(1).strip()
        raw_value = match.group(2).strip()
        unit = match.group(3).strip() or None
        if not item_name or any(lab.get("item_name") == item_name for lab in labs):
            continue
        labs.append(
            {
                "item_name": item_name,
                "value": _to_float(raw_value),
                "unit": unit,
                "reference_range": None,
                "abnormal_flag": "flagged" if raw_value.startswith(("<", ">")) else None,
                "measured_at": _first_date(text),
            }
        )

    return {
        "labs": labs,
        "timeline_events": [
            {"event_type": "lab_report", "event_date": _first_date(text), "title": "检验单", "details": {"items": len(labs)}}
        ],
        "warnings": warnings if labs else ["No common hematology/infection indicators were extracted. Please add manually or tune parser rules."],
    }


def parse_order_sheet(text: str) -> dict[str, Any]:
    treatments = []
    antibiotics = []

    for regimen, components in CHEMO_REGIMENS.items():
        if regimen.lower() not in text.lower() and f"{regimen}方案".lower() not in text.lower():
            continue
        order_line = _line_containing(text, regimen) or text[:300]
        order_meta = _order_meta(order_line, text)
        parsed_components = _components_after_label(text) or [{"drug_name": name, "dose": None, "day": None} for name in components]
        treatments.append(
            {
                "drug_name": f"{regimen}方案",
                "regimen_name": regimen,
                "components": parsed_components,
                "dose": None,
                "route": None,
                "frequency": _extract_frequency(order_line),
                "start_date": _first_date(order_line) or _first_date(text),
                "end_date": _date_after_label(order_line, "实际停用日期") or _date_after_label(text, "实际停用日期"),
                "planned_end_date": _date_after_label(order_line, "预计结束日期") or _date_after_label(text, "预计结束日期"),
                "actual_end_date": _date_after_label(order_line, "实际停用日期") or _date_after_label(text, "实际停用日期"),
                "stop_reason": _text_after_label(order_line, "停用原因") or _text_after_label(text, "停用原因"),
                "category": "chemotherapy_regimen",
                "support_type": None,
                "note": order_line,
                **order_meta,
            }
        )

    manual_regimen = _text_after_label(text, "化疗方案")
    if manual_regimen and not any(item.get("regimen_name") and item.get("regimen_name") in manual_regimen for item in treatments):
        regimen = manual_regimen.replace("方案", "").strip()
        order_meta = _order_meta(text, text)
        treatments.append(
            {
                "drug_name": manual_regimen,
                "regimen_name": regimen,
                "components": _components_after_label(text),
                "dose": None,
                "route": None,
                "frequency": _extract_frequency(text),
                "start_date": _first_date(text),
                "end_date": _date_after_label(text, "实际停用日期"),
                "planned_end_date": _date_after_label(text, "预计结束日期"),
                "actual_end_date": _date_after_label(text, "实际停用日期"),
                "stop_reason": _text_after_label(text, "停用原因"),
                "category": "chemotherapy_regimen",
                "support_type": None,
                "note": _text_after_label(text, "备注"),
                **order_meta,
            }
        )

    for category, names in _order_medication_names().items():
        for drug in names:
            if drug not in text:
                continue
            order_line = _line_containing(text, drug)
            order_meta = _order_meta(order_line, text)
            support_type = _supportive_type(drug, order_line) if category == "supportive" else None
            item = {
                "drug_name": drug,
                "regimen_name": None,
                "components": None,
                "dose": _extract_dose(order_line),
                "route": _extract_route(order_line),
                "frequency": _extract_frequency(order_line),
                "start_date": _first_date(order_line) or _first_date(text),
                "end_date": _date_after_label(order_line, "结束日期") or _date_after_label(text, "结束日期"),
                "planned_end_date": _date_after_label(order_line, "预计结束日期") or _date_after_label(text, "预计结束日期"),
                "actual_end_date": _date_after_label(order_line, "实际停用日期") or _date_after_label(text, "实际停用日期") or _date_after_label(order_line, "结束日期") or _date_after_label(text, "结束日期"),
                "stop_reason": _text_after_label(order_line, "停用原因") or _text_after_label(text, "停用原因"),
                "category": category,
                "support_type": support_type,
                "note": None,
                **order_meta,
            }
            if category == "antibiotic":
                antibiotics.append({**item, "indication": None})
            else:
                treatments.append(item)

    treatments = _collapse_regimen_component_drugs(treatments)
    treatments = _dedupe_order_items([item for item in treatments if _is_relevant_treatment_order(item)])
    antibiotics = _dedupe_order_items(antibiotics)

    for item in [*treatments, *antibiotics]:
        _apply_order_status_dates(item)

    return {
        "treatments": treatments,
        "antibiotics": antibiotics,
        "timeline_events": [
            {"event_type": "order_sheet", "event_date": _first_date(text), "title": "医嘱单", "details": {"drugs": len(treatments) + len(antibiotics)}}
        ],
        "warnings": [] if treatments or antibiotics else ["未匹配到血液科管理相关医嘱；仅保留抗感染、输血、化疗/靶向/免疫及关键支持治疗。"],
    }


def structure_note_with_llm(document_type: str, text: str) -> dict[str, Any]:
    settings = get_settings()
    if settings.llm_endpoint and settings.llm_api_key:
        prompt = _build_note_prompt(document_type, text)
        try:
            response = httpx.post(
                settings.llm_endpoint,
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": "你是血液科病历结构化助手，只输出 JSON。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                },
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")
            return _json_from_text(content)
        except Exception as exc:
            return _fallback_note_payload(document_type, text, f"LLM 调用失败：{exc}")

    return _fallback_note_payload(document_type, text, "未配置 LLM_ENDPOINT/LLM_API_KEY，已生成待确认占位结构。")


def structure_note_timeline_with_llm(document_type: str, text: str) -> dict[str, Any]:
    settings = get_settings()
    if settings.llm_endpoint and settings.llm_api_key:
        prompt = _build_timeline_prompt(document_type, text)
        try:
            response = httpx.post(
                settings.llm_endpoint,
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": "你是血液科病历时间轴整理助手，只输出 JSON。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                },
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")
            return _timeline_only_payload(_json_from_text(content), document_type, text)
        except Exception as exc:
            return _fallback_timeline_payload(document_type, text, f"LLM 调用失败：{exc}")

    return _fallback_timeline_payload(document_type, text, "未配置 LLM_ENDPOINT/LLM_API_KEY，已生成待确认时间轴占位结构。")


def _fallback_note_payload(document_type: str, text: str, warning: str) -> dict[str, Any]:
    fever_match = TEMP_RE.search(text)
    fever_events = []
    if fever_match:
        fever_events.append({"occurred_at": _first_date(text), "temperature_c": _to_float(fever_match.group(1)), "context": _line_containing(text, fever_match.group(1))})

    microbiology_results = []
    for match in MICRO_RE.finditer(text):
        microbiology_results.append({"specimen": match.group(1), "organism": match.group(3).strip() or None, "susceptibility": None, "collected_at": _first_date(text)})

    return {
        "timeline_events": [
            {"event_type": document_type, "event_date": _first_date(text), "title": _document_title(document_type), "details": {"text_excerpt": text[:500]}}
        ],
        "fever_events": fever_events,
        "microbiology_results": microbiology_results,
        "treatments": [],
        "antibiotics": [],
        "warnings": [warning],
    }


def _fallback_timeline_payload(document_type: str, text: str, warning: str) -> dict[str, Any]:
    return {
        "timeline_events": [
            {"event_type": document_type, "event_date": _first_date(text), "title": _document_title(document_type), "details": {"text_excerpt": text[:500]}}
        ],
        "treatments": [],
        "antibiotics": [],
        "fever_events": [],
        "microbiology_results": [],
        "warnings": [warning],
    }


def _timeline_only_payload(payload: dict[str, Any], document_type: str, text: str) -> dict[str, Any]:
    events = payload.get("timeline_events")
    if not isinstance(events, list) or not events:
        events = _fallback_timeline_payload(document_type, text, "未提取到明确时间轴节点，请人工补充。")["timeline_events"]
    cleaned_events = []
    for event in events:
        if not isinstance(event, dict):
            continue
        title = event.get("title") or event.get("event_type") or _document_title(document_type)
        cleaned_events.append(
            {
                "event_type": event.get("event_type") or document_type,
                "event_date": event.get("event_date"),
                "title": title,
                "details": event.get("details"),
            }
        )
    return {
        "timeline_events": cleaned_events,
        "treatments": [],
        "antibiotics": [],
        "fever_events": [],
        "microbiology_results": [],
        "warnings": payload.get("warnings", []),
    }


def _build_note_prompt(document_type: str, text: str) -> str:
    return f"""请把以下{_document_title(document_type)}结构化为 JSON。
字段必须包含：
- timeline_events: event_type,event_date,title,details
- treatments: drug_name,regimen_name,components,dose,route,frequency,start_date,end_date,planned_end_date,actual_end_date,stop_reason,category,support_type,note
  - 化疗方案请作为一条 treatment：category=chemotherapy_regimen，regimen_name 填方案名，components 为数组，每项含 drug_name,dose,day。
  - 升白细胞、输红细胞、输血小板、免疫球蛋白等支持治疗请放入 treatments：category=supportive，并填写 support_type。
- fever_events: occurred_at,temperature_c,context
- antibiotics: drug_name,dose,route,frequency,start_date,end_date,indication
- microbiology_results: specimen,organism,susceptibility,collected_at
- warnings: string[]

OCR文本：
{text}
"""


def _build_timeline_prompt(document_type: str, text: str) -> str:
    return f"""请把以下{_document_title(document_type)}只整理为诊疗时间轴 JSON。
只允许输出 timeline_events 和 warnings，不要输出 treatments、antibiotics、labs、fever_events、microbiology_results。

timeline_events 每条包含：
- event_type: diagnosis | key_exam | treatment_node | response_assessment | severe_infection | other
- event_date: YYYY-MM-DD；只有年月时可用 YYYY-MM；不明确则 null
- title: 简短标题
- details: 关键证据，保留方案名、疗程周期、关键检查结果、MRD/CR等评估、严重感染经过

重点提取：
1. 何时确诊；
2. 确诊时关键检查结果；
3. 何时治疗、治疗周期及方案；
4. 评估结果；
5. 既往严重感染事件。

OCR文本：
{text}
"""


def _json_from_text(content: str) -> dict[str, Any]:
    import json

    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.replace("json\n", "", 1)
    return json.loads(cleaned)


def _first_date(text: str) -> str | None:
    match = re.search(DATE_RE, text)
    if not match:
        return None
    return match.group(1).replace("年", "-").replace("月", "-").replace("日", "")


def _first_datetime(text: str) -> str | None:
    match = DATETIME_RE.search(text or "")
    if not match:
        return None
    date = match.group(1).replace("年", "-").replace("月", "-").replace("日", "")
    hour = match.group(2)
    minute = match.group(3)
    if hour:
        return f"{date} {int(hour):02d}:{int(minute or 0):02d}"
    return date


def _order_meta(line: str, text: str) -> dict[str, str | None]:
    source = line or text
    return {
        "order_time": _first_datetime(line) or _first_datetime(text),
        "order_type": _extract_order_type(source),
        "order_status": _extract_order_status(source),
    }


def _extract_order_type(text: str) -> str | None:
    lowered = (text or "").lower()
    if any(keyword in text for keyword in ["长期医嘱", "长期", "长嘱"]) or "long" in lowered:
        return "长期医嘱"
    if any(keyword in text for keyword in ["临时医嘱", "临时", "临嘱"]) or re.search(r"\b(?:st|stat)\b", lowered) or "temporary" in lowered:
        return "临时医嘱"
    return None


def _extract_order_status(text: str) -> str | None:
    lowered = (text or "").lower()
    if any(keyword in text for keyword in ["停止", "停用", "停嘱", "取消", "作废"]) or re.search(r"\b(?:dc|d/c)\b", lowered):
        return "已停止"
    if any(keyword in text for keyword in ["未执行", "暂停"]):
        return "未执行"
    if any(keyword in text for keyword in ["执行", "已执行", "开立", "开始", "新开"]) or any(keyword in lowered for keyword in ["active", "start"]):
        return "执行中"
    return None


def _apply_order_status_dates(item: dict[str, Any]) -> None:
    order_date = str(item.get("order_time") or "")[:10] or None
    if order_date and not item.get("start_date") and item.get("order_status") != "已停止":
        item["start_date"] = order_date
    if order_date and item.get("order_status") == "已停止" and not item.get("actual_end_date"):
        item["actual_end_date"] = order_date
        item["end_date"] = item.get("end_date") or order_date


def _order_medication_names() -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for source in [MEDICATIONS, EXTRA_RELEVANT_MEDICATIONS]:
        for category, names in source.items():
            merged.setdefault(category, [])
            for name in names:
                if name and name not in merged[category]:
                    merged[category].append(name)
    return merged


def _is_relevant_treatment_order(item: dict[str, Any]) -> bool:
    category = str(item.get("category") or "").lower()
    if category in {"chemotherapy", "chemotherapy_regimen"}:
        return True
    if item.get("regimen_name") or item.get("components"):
        return True
    text = f"{item.get('drug_name') or ''} {item.get('support_type') or ''} {item.get('note') or ''}"
    relevant_keywords = [
        "输红", "红细胞", "输血小板", "血小板", "输血", "悬浮红", "单采血小板",
        "升白", "G-CSF", "粒细胞", "瑞白", "罗普司亭", "TPO", "艾曲泊帕", "海曲泊帕",
        "免疫球蛋白", "丙种球蛋白", "IVIG", "化疗", "方案", "靶向", "免疫",
    ]
    return any(keyword.lower() in text.lower() for keyword in relevant_keywords)


def _collapse_regimen_component_drugs(treatments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    component_names = set()
    has_regimen = False
    for item in treatments:
        if item.get("category") != "chemotherapy_regimen":
            continue
        has_regimen = True
        for component in item.get("components") or []:
            if isinstance(component, dict):
                name = component.get("drug_name")
            else:
                name = str(component)
            if name:
                component_names.add(_normalize_med_name(name))
    if not has_regimen or not component_names:
        return treatments

    collapsed = []
    for item in treatments:
        if item.get("category") == "chemotherapy":
            drug_name = _normalize_med_name(item.get("drug_name"))
            if any(drug_name and (drug_name in component or component in drug_name) for component in component_names):
                continue
        collapsed.append(item)
    return collapsed


def _dedupe_order_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    result = []
    for item in items:
        key = (
            _normalize_med_name(item.get("drug_name") or item.get("regimen_name")),
            _normalize_order_value(item.get("dose")),
            _normalize_order_value(item.get("frequency")),
            _normalize_order_value(item.get("start_date") or item.get("order_time")),
            _normalize_order_value(item.get("category")),
            _normalize_order_value(item.get("order_status")),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _normalize_med_name(value: Any) -> str:
    return re.sub(r"[\s,，;；:：/、()（）\[\]【】]+", "", str(value or "").lower())


def _normalize_order_value(value: Any) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _line_containing(text: str, needle: str) -> str:
    for line in text.splitlines():
        if needle in line:
            return line
    return ""


def _supportive_type(drug: str, line: str) -> str | None:
    haystack = f"{drug} {line}".lower()
    explicit_groups = {
        "输红细胞": ["输红", "红细胞", "悬浮红", "洗涤红"],
        "输血小板": ["输血小板", "血小板治疗量", "单采血小板", "机采血小板"],
        "输血制品": ["血浆", "冷沉淀"],
        "升白细胞": ["升白", "g-csf", "非格司亭", "瑞白", "粒细胞刺激因子"],
        "促血小板生成": ["罗普司亭", "tpo", "艾曲泊帕", "海曲泊帕"],
        "免疫球蛋白": ["免疫球蛋白", "丙种球蛋白", "ivig"],
    }
    for support_type, keywords in explicit_groups.items():
        if any(keyword in haystack for keyword in keywords):
            return support_type
    for support_type, keywords in SUPPORTIVE_TYPES.items():
        if any(keyword.lower() in haystack for keyword in keywords):
            return support_type
    return None


def _date_after_label(text: str, label: str) -> str | None:
    match = re.search(rf"{re.escape(label)}[：:\s]*(\d{{4}}[-/年]\d{{1,2}}[-/月]\d{{1,2}}日?)", text)
    if not match:
        return None
    return match.group(1).replace("年", "-").replace("月", "-").replace("日", "")


def _text_after_label(text: str, label: str) -> str | None:
    match = re.search(rf"{re.escape(label)}[：:\s]*([^；;。,\n]+)", text)
    return match.group(1).strip() if match else None


def _components_after_label(text: str) -> list[dict[str, str | None]] | None:
    match = re.search(r"组成药物[：:\s]*(.*?)(?:；停用原因|；备注|。|$)", text, flags=re.DOTALL)
    if not match:
        return None
    raw = match.group(1).strip()
    if not raw:
        return None
    parts = [part.strip(" ;；\n\t") for part in re.split(r"[\n；;]+", raw) if part.strip(" ;；\n\t")]
    components = []
    for part in parts:
        if re.search(DATE_RE, part) and any(keyword in part for keyword in ["医嘱", "开立", "执行", "停止", "停用"]):
            continue
        dose = _extract_dose(part)
        day_match = re.search(r"\b(d\d+(?:[-,，]\d+)*)\b", part, flags=re.IGNORECASE)
        drug_name = part
        if dose:
            drug_name = drug_name.replace(dose, "")
        if day_match:
            drug_name = drug_name.replace(day_match.group(1), "")
        components.append({"drug_name": drug_name.strip(" ，,;；"), "dose": dose, "day": day_match.group(1) if day_match else None})
    return components or None


def _extract_dose(line: str) -> str | None:
    match = re.search(r"(\d+(?:\.\d+)?\s*(?:mg|g|片|支|U|万U|ml|mL))", line, flags=re.IGNORECASE)
    return match.group(1) if match else None


def _extract_route(line: str) -> str | None:
    for route in ["静滴", "静推", "口服", "皮下注射", "肌注", "外用"]:
        if route in line:
            return route
    return None


def _extract_frequency(line: str) -> str | None:
    match = re.search(r"(qd|bid|tid|qid|q\d+h|qn|st|prn|每日一次|每日二次|每日三次)", line, flags=re.IGNORECASE)
    return match.group(1) if match else None


def _to_float(value: str | None) -> float | None:
    if not value:
        return None
    cleaned = value.replace("<", "").replace(">", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _lab_abnormal_flag(item_name: str, value: float | None) -> str | None:
    if value is None:
        return None
    low, high = LAB_PLAUSIBLE_RANGES.get(item_name.upper(), (None, None))
    if low is not None and (value < low or value > high):
        return "suspicious"
    return None


def _document_title(document_type: str) -> str:
    return {
        "admission_note": "入院记录",
        "progress_note": "病程记录",
        "discharge_summary": "出院小结",
    }.get(document_type, document_type)
