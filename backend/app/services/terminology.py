"""Backwards-compatible imports for the web application."""
from .hema_terms import (DIAGNOSIS_TERMS, DRUG_TERMS, LAB_TERMS, normalize_diagnosis,
                         normalize_drug, normalize_lab, public_terminology)

__all__ = ["normalize_lab", "normalize_drug", "normalize_diagnosis", "public_terminology",
           "LAB_TERMS", "DRUG_TERMS", "DIAGNOSIS_TERMS"]
