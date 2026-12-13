from pathlib import Path
import pytest
from chronic_preview.device_review import review


@pytest.mark.parametrize("platform,origin",[("android","synthetic.samsung"),("ios","synthetic.apple")])
def test_export(platform,origin):
    raw = Path(f"connectors/examples/{platform}-steps.json").read_bytes()
    for reply,state in [("no","DECLINED"),("APPROVE","IMPORTED")]:
        shown = []
        result = review(raw,platform,origin,"steps",lambda prompt:reply,shown.append)
        assert result["state"] == state
        assert len(shown) == 1 and "5000" in shown[0]
