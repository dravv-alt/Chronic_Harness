import re
from datetime import datetime


def verified(field, item, req):
    """Independently check the narrow synthetic grammar, date, value and unit."""
    if not item.source or not item.date or not item.quote:
        return False
    if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", item.source):
        return False
    if datetime.fromisoformat(item.date) > req.effective:
        return False
    if field == "dizziness":
        return (item.status, item.value, item.quote) in {
            ("EXPLICIT_ABSENCE", "NO", "Patient denies dizziness"),
            ("SUPPORTED", "YES", "Dizziness: present"),
            ("NOT_ASSESSED", None, "Dizziness was not assessed")}
    grammar, unit = {
        "blood_pressure": (r"BP: (\d{2,3}/\d{2,3}) mmHg", "mmHg"),
        "arrival_time": (r"Arrival time: ((?:[01]\d|2[0-3]):[0-5]\d)", None),
        "pulse": (r"Pulse: (\d{1,3}) bpm", "bpm"),
    }[field]
    match = re.fullmatch(grammar, item.quote)
    return bool(match and item.status == "SUPPORTED" and item.unit == unit
                and item.value == match[1])
