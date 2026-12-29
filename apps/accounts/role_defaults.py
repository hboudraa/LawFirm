"""الأدوار الافتراضية. تُزرع بهجرة بيانات ويمكن للمدير تعديل غير الأساسي منها."""
from apps.core.rbac import ACTIONS, CONFIDENTIAL


def _all(module, actions=None):
    acts = actions or [a for a, _ in ACTIONS]
    return {f"{module}.{a}" for a in acts}


CRUD = ["view", "add", "change", "delete"]
CRUDP = CRUD + ["print"]
RW = ["view", "add", "change"]

ROLE_DEFAULTS = {
    "manager": {
        "name": "مدير المكتب",
        "full_access": True,
        "scope_assigned_only": False,
        "perms": set(),
    },
    "lead_lawyer": {
        "name": "المحامي الرئيسي",
        "full_access": False,
        "scope_assigned_only": False,
        "perms": (
            _all("clients") | _all("cases") | _all("hearings") | _all("documents")
            | _all("finance") | _all("expenses") | _all("tasks")
            | _all("reports", ["view", "print", "export"]) | {CONFIDENTIAL}
        ),
    },
    "collaborator": {
        "name": "محامٍ متعاون",
        "full_access": False,
        "scope_assigned_only": True,
        "perms": (
            _all("clients", ["view"]) | _all("cases", ["view", "change"])
            | _all("hearings", RW) | _all("documents", ["view"]) | _all("tasks", RW)
        ),
    },
    "assistant": {
        "name": "مساعد محامٍ",
        "full_access": False,
        "scope_assigned_only": True,
        "perms": (
            _all("clients", ["view", "add"]) | _all("cases", ["view", "add"])
            | _all("hearings", ["view", "add"]) | _all("documents", RW + ["print"])
            | _all("tasks", RW)
        ),
    },
    "secretary": {
        "name": "سكرتير المكتب",
        "full_access": False,
        "scope_assigned_only": False,
        "perms": (
            _all("clients", RW) | _all("cases", RW) | _all("hearings", RW)
            | _all("documents", RW + ["print"]) | _all("finance", ["view"]) | _all("tasks", RW)
        ),
    },
    "accountant": {
        "name": "مسؤول المحاسبة والتسيير",
        "full_access": False,
        "scope_assigned_only": False,
        "perms": (
            _all("clients", ["view"]) | _all("cases", ["view"]) | _all("finance")
            | _all("expenses") | _all("reports", ["view", "print", "export"])
        ),
    },
    "custom": {
        "name": "مستخدم مخصص",
        "full_access": False,
        "scope_assigned_only": False,
        "perms": set(),
    },
}
