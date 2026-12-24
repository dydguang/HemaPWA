import re
from typing import Any


# Internal clinical terminology codes. They are not billing or ICD codes.
LAB_TERMS = {
    "WBC": {"name": "白细胞计数", "aliases": ["WBC", "白细胞", "白细胞计数", "白血球", "white blood cell"], "unit": "10^9/L"},
    "NEUT#": {"name": "中性粒细胞绝对值", "aliases": ["NEUT#", "NEU#", "ANC", "中性粒细胞计数", "中性粒细胞绝对值"], "unit": "10^9/L"},
    "NEUT%": {"name": "中性粒细胞百分比", "aliases": ["NEUT%", "NEU%", "中性粒细胞百分比", "中性粒细胞比率"], "unit": "%"},
    "HGB": {"name": "血红蛋白", "aliases": ["HGB", "HB", "血红蛋白", "血色素", "hemoglobin"], "unit": "g/L"},
    "PLT": {"name": "血小板计数", "aliases": ["PLT", "血小板", "血小板计数", "platelet"], "unit": "10^9/L"},
    "CRP": {"name": "C反应蛋白", "aliases": ["CRP", "C反应蛋白", "C-反应蛋白"], "unit": "mg/L"},
    "PCT": {"name": "降钙素原", "aliases": ["PCT", "降钙素原", "procalcitonin"], "unit": "ng/mL"},
    "ALT": {"name": "丙氨酸氨基转移酶", "aliases": ["ALT", "谷丙转氨酶", "丙氨酸氨基转移酶"], "unit": "U/L"},
    "AST": {"name": "天门冬氨酸氨基转移酶", "aliases": ["AST", "谷草转氨酶", "天门冬氨酸氨基转移酶"], "unit": "U/L"},
    "TBIL": {"name": "总胆红素", "aliases": ["TBIL", "总胆红素"], "unit": "umol/L"},
    "ALB": {"name": "白蛋白", "aliases": ["ALB", "白蛋白", "albumin"], "unit": "g/L"},
    "CREA": {"name": "肌酐", "aliases": ["CREA", "CRE", "肌酐", "creatinine"], "unit": "umol/L"},
    "BUN": {"name": "尿素氮", "aliases": ["BUN", "尿素氮", "尿素"], "unit": "mmol/L"},
    "UA": {"name": "尿酸", "aliases": ["UA", "尿酸"], "unit": "umol/L"},
    "NA": {"name": "钠", "aliases": ["NA", "NA+", "钠", "血钠"], "unit": "mmol/L"},
    "K": {"name": "钾", "aliases": ["K", "K+", "钾", "血钾"], "unit": "mmol/L"},
    "CL": {"name": "氯", "aliases": ["CL", "CL-", "氯", "血氯"], "unit": "mmol/L"},
    "CA": {"name": "钙", "aliases": ["CA", "CA2+", "钙", "血钙"], "unit": "mmol/L"},
}

DRUG_TERMS = {
    "FILGRASTIM": {"name": "非格司亭", "aliases": ["非格司亭", "瑞白", "G-CSF", "粒细胞刺激因子"], "category": "supportive", "support_type": "升白细胞"},
    "PEGFILGRASTIM": {"name": "聚乙二醇化重组人粒细胞刺激因子", "aliases": ["聚乙二醇化重组人粒细胞刺激因子", "长效升白针", "PEG-G-CSF"], "category": "supportive", "support_type": "升白细胞"},
    "ROMIPLOSTIM": {"name": "罗普司亭", "aliases": ["罗普司亭"], "category": "supportive", "support_type": "促血小板生成"},
    "RH-TPO": {"name": "重组人血小板生成素", "aliases": ["重组人血小板生成素", "特比澳", "TPO"], "category": "supportive", "support_type": "促血小板生成"},
    "MEROPENEM": {"name": "美罗培南", "aliases": ["美罗培南", "美平"], "category": "antibiotic"},
    "IMIPENEM": {"name": "亚胺培南西司他丁", "aliases": ["亚胺培南西司他丁", "泰能"], "category": "antibiotic"},
    "PIPERACILLIN_TAZOBACTAM": {"name": "哌拉西林他唑巴坦", "aliases": ["哌拉西林他唑巴坦", "特治星"], "category": "antibiotic"},
    "CEFOPERAZONE_SULBACTAM": {"name": "头孢哌酮舒巴坦", "aliases": ["头孢哌酮舒巴坦", "舒普深"], "category": "antibiotic"},
    "VANCOMYCIN": {"name": "万古霉素", "aliases": ["万古霉素", "稳可信"], "category": "antibiotic"},
    "LINEZOLID": {"name": "利奈唑胺", "aliases": ["利奈唑胺", "斯沃"], "category": "antibiotic"},
    "VORICONAZOLE": {"name": "伏立康唑", "aliases": ["伏立康唑", "威凡"], "category": "antifungal"},
    "POSACONAZOLE": {"name": "泊沙康唑", "aliases": ["泊沙康唑", "诺科飞"], "category": "antifungal"},
    "CASPOFUNGIN": {"name": "卡泊芬净", "aliases": ["卡泊芬净", "科赛斯"], "category": "antifungal"},
    "AMPHOTERICIN_B": {"name": "两性霉素B", "aliases": ["两性霉素B", "脂质体两性霉素B", "安必素"], "category": "antifungal"},
    "ACYCLOVIR": {"name": "阿昔洛韦", "aliases": ["阿昔洛韦"], "category": "antiviral"},
    "GANCICLOVIR": {"name": "更昔洛韦", "aliases": ["更昔洛韦"], "category": "antiviral"},
    "VINCRISTINE": {"name": "长春新碱", "aliases": ["长春新碱", "VCR"], "category": "chemotherapy"},
    "DAUNORUBICIN": {"name": "柔红霉素", "aliases": ["柔红霉素", "DNR"], "category": "chemotherapy"},
    "IDARUBICIN": {"name": "伊达比星", "aliases": ["伊达比星", "IDA"], "category": "chemotherapy"},
    "CYCLOPHOSPHAMIDE": {"name": "环磷酰胺", "aliases": ["环磷酰胺", "CTX"], "category": "chemotherapy"},
    "METHOTREXATE": {"name": "甲氨蝶呤", "aliases": ["甲氨蝶呤", "MTX"], "category": "chemotherapy"},
    "CYTARABINE": {"name": "阿糖胞苷", "aliases": ["阿糖胞苷", "Ara-C"], "category": "chemotherapy"},
    "FLUMATINIB": {"name": "氟马替尼", "aliases": ["氟马替尼"], "category": "targeted"},
    "DASATINIB": {"name": "达沙替尼", "aliases": ["达沙替尼"], "category": "targeted"},
}

DIAGNOSIS_TERMS = {
    "HEM-BALL": {"name": "B淋巴母细胞白血病/淋巴瘤", "aliases": ["B-ALL", "B ALL", "B淋巴细胞急性淋巴细胞白血病", "B淋巴母细胞白血病"]},
    "HEM-TALL": {"name": "T淋巴母细胞白血病/淋巴瘤", "aliases": ["T-ALL", "T ALL", "T淋巴母细胞白血病"]},
    "HEM-AML": {"name": "急性髓系白血病", "aliases": ["AML", "急性髓系白血病", "急性髓细胞白血病"]},
    "HEM-APL": {"name": "急性早幼粒细胞白血病", "aliases": ["APL", "急性早幼粒细胞白血病"]},
    "HEM-MDS": {"name": "骨髓增生异常肿瘤", "aliases": ["MDS", "骨髓增生异常综合征", "骨髓增生异常肿瘤"]},
    "HEM-MM": {"name": "多发性骨髓瘤", "aliases": ["MM", "多发性骨髓瘤"]},
    "HEM-DLBCL": {"name": "弥漫大B细胞淋巴瘤", "aliases": ["DLBCL", "弥漫大B细胞淋巴瘤"]},
}


def _key(value: Any) -> str:
    return re.sub(r"[\s,，;；:：/、()（）\[\]【】_+-]+", "", str(value or "").casefold())


def _lookup(value: Any, terms: dict[str, dict]) -> tuple[str | None, dict | None]:
    key = _key(value)
    if not key:
        return None, None
    for code, term in terms.items():
        if key == _key(code) or any(key == _key(alias) for alias in term["aliases"]):
            return code, term
    return None, None


def normalize_lab(value: Any) -> dict[str, Any]:
    code, term = _lookup(value, LAB_TERMS)
    return {"code": code, "name": code or str(value or "").strip(), "display_name": term["name"] if term else str(value or "").strip(), "default_unit": term.get("unit") if term else None}


def normalize_drug(value: Any) -> dict[str, Any]:
    code, term = _lookup(value, DRUG_TERMS)
    return {"code": code, "name": term["name"] if term else str(value or "").strip(), "category": term.get("category") if term else None, "support_type": term.get("support_type") if term else None}


def normalize_diagnosis(value: Any) -> dict[str, Any]:
    text = str(value or "").strip()
    for code, term in DIAGNOSIS_TERMS.items():
        for alias in [code, *term["aliases"]]:
            if alias.isascii():
                # Short codes such as MM must not match inside "summary".
                pattern = r"(?<![a-zA-Z0-9])" + r"[ -]*".join(
                    re.escape(part) for part in re.split(r"[ -]+", alias)
                ) + r"(?![a-zA-Z0-9])"
                if re.search(pattern, text, re.IGNORECASE):
                    return {"code": code, "name": term["name"]}
            elif _key(alias) in _key(text):
                return {"code": code, "name": term["name"]}
    return {"code": None, "name": str(value or "").strip()}


def public_terminology() -> dict[str, list[dict[str, Any]]]:
    def rows(terms: dict[str, dict]) -> list[dict[str, Any]]:
        return [{"code": code, **term} for code, term in terms.items()]
    return {"labs": rows(LAB_TERMS), "drugs": rows(DRUG_TERMS), "diagnoses": rows(DIAGNOSIS_TERMS)}
