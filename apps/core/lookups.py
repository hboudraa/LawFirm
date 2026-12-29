"""الجداول المرجعية القابلة للتعديل من الإعدادات."""

REGISTRY = {
    "courts": {"app": "cases", "model": "Court", "title": "المحاكم والجهات القضائية",
               "columns": ["name", "court_type", "wilaya", "is_active"]},
    "case-types": {"app": "cases", "model": "CaseType", "title": "أنواع القضايا",
                   "columns": ["name", "is_active"]},
    "case-stages": {"app": "cases", "model": "CaseStage", "title": "مراحل القضايا",
                    "columns": ["name", "is_active"]},
    "document-types": {"app": "documents", "model": "DocumentType", "title": "أنواع الوثائق",
                       "columns": ["name", "is_active"]},
    "payment-methods": {"app": "finance", "model": "PaymentMethod", "title": "طرق الدفع",
                        "columns": ["name", "is_active"]},
    "expense-categories": {"app": "finance", "model": "ExpenseCategory", "title": "أنواع المصاريف",
                           "columns": ["name", "is_active"]},
    "hearing-types": {"app": "hearings", "model": "HearingType", "title": "أنواع الجلسات",
                      "columns": ["name", "is_active"]},
}
