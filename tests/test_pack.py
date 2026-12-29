import json
import shutil

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend.config import ROOT
from backend.pack import Pack, load_pack, sections


def test_pdf(tmp_path):
    path = tmp_path / "source.pdf"
    pdf = PdfWriter()
    page = pdf.add_blank_page(600, 800)
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F 12 Tf 40 740 Td (Facts) Tj 0 -30 Td (Bring a card.) Tj ET")
    page[NameObject("/Contents")] = stream
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {
                    NameObject("/F"): DictionaryObject(
                        {
                            NameObject("/Type"): NameObject("/Font"),
                            NameObject("/Subtype"): NameObject("/Type1"),
                            NameObject("/BaseFont"): NameObject("/Helvetica"),
                        }
                    )
                }
            )
        }
    )
    pdf.write(path)
    assert list(sections(path)) == [(1, ["Facts", "Bring a card."])]


def test_citations(tmp_path, monkeypatch):
    folder = tmp_path / "data/approved_pack"
    monkeypatch.setattr("backend.pack.ROOT", tmp_path)
    shutil.copytree(ROOT / "data/test_fixtures", folder)
    p = Pack(folder)
    assert len(p.evidence["hours"]) == 2
    assert [r.key for r in p.retrieve("I need a reader card")] == ["card"]
    with pytest.raises(ValueError):
        load_pack(p.digest)
    src = folder / "manifest.json"
    data = json.loads(src.read_text("utf-8"))
    data["rules"][0]["refs"][0][3] = "Made up"
    src.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="quotation"):
        Pack(folder)


def test_unreadable(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("Section\f ")
    with pytest.raises(ValueError):
        list(sections(path))
