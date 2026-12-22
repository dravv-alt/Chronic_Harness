"""Only fictional general monitoring is available in this preview."""
from ..analytics import UNITS


def general(name, metric):
    if name != "general" or metric not in UNITS:
        raise PermissionError("outside general pack")
    return dict(unit=UNITS[metric], source="reviewed measurements",
                methods=("summary","baseline","association"),
                template="Review documented days and gaps with the owner.",
                rules=("descriptive only","no clinical thresholds","no generated targets"))
