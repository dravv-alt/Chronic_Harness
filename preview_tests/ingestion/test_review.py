import json
from contextlib import closing
import pytest
from chronic_preview.contracts import DEMO
from chronic_preview.csv_import import HEADER,candidates
from chronic_preview.ingestion import manual,commit_review
from chronic_preview.pdf_import import candidate
from chronic_preview.vault import Vault
from ..vault.test_vault import owner

line = "w1,1,steps,2025-01-01T08:00:00Z,2025-01-01T09:00:00Z,2025-01-02T00:00:00Z,5000,1"
csv = (HEADER+"\n"+line).encode()


def test_approval():
    with closing(DEMO.gateway()) as gw:
        vault = Vault(gw,owner)
        with pytest.raises(PermissionError):
            candidates(csv)
        item, = candidates(csv,consent=True)
        with pytest.raises(PermissionError):
            commit_review(vault,item,"unconfirmed")
        assert not vault.measurements()
        assert commit_review(vault,item,item.review_id) == "COMMITTED"
        assert vault.measurements()[0].source.locator == "row 2"
        data = dict(zip(HEADER.split(","),line.split(",")))
        data.update(schema_version="1",revision=1)
        assert manual(json.dumps(data).encode(),consent=True).event.assertion == "patient"
        with pytest.raises(ValueError):
            manual(json.dumps(dict(data,actor="doctor")).encode(),consent=True)


@pytest.mark.parametrize("bad",[b"steps,1",csv+b",doctor",csv.replace(b"5000",b"=SUM(A1)"),
    csv.replace(b"steps",b"medication"),csv.replace(b"5000",b"1.5"),csv[:-1]+b"kg"])
def test_reject(bad):
    with pytest.raises(ValueError):
        candidates(bad,consent=True)


def test_pdf():
    from io import BytesIO
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    pdf = PdfWriter()
    page = pdf.add_blank_page(width=900,height=200)
    font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),
        NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):
        DictionaryObject({NameObject("/F1"):font})})
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 9 Tf 10 100 Td (SYNTHETIC {line}) Tj ET".encode())
    page[NameObject("/Contents")]=content
    buf = BytesIO()
    pdf.write(buf)
    c = candidate(buf.getvalue(),consent=True)
    assert c.event.components == (5000,) and c.event.source.locator.startswith("page 1")
    assert c.event.verification == "candidate"
