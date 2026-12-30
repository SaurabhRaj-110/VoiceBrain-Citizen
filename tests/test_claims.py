import json
from copy import deepcopy

import pytest

from backend.claims import claims, review
from backend.config import ROOT
from backend.pack import Pack, load_pack


def annotated(pack):
    return [
        dict(
            claim=c,
            annotation=dict(
                reviewer="synthetic-test",
                reviewed="2025-01-01",
                verdict="CONFLICTING"
                if c["role"] == "conflict" and c["field"] == "explain"
                else "SUPPORTED",
                relevant=[True] * len(c["sources"]),
                supports=[True] * len(c["sources"]),
                faithful=True,
                assumptions=False,
                rationale="Synthetic test labels",
            ),
        )
        for c in claims(pack)
    ]


def test_semantic_review():
    p = Pack()
    rows = annotated(p)
    assert review(p, rows)["blocked"] == []
    for verdict in (
        "PARTIALLY_SUPPORTED",
        "UNSUPPORTED",
        "NOT_ESTABLISHED",
        "CONFLICTING",
    ):
        rows[0]["annotation"]["verdict"] = verdict
        assert review(p, rows)["blocked"] == [rows[0]["claim"]["id"]]
    rows[1]["annotation"]["faithful"] = False
    rows[2]["annotation"]["assumptions"] = True
    rows[3]["annotation"]["relevant"][0] = False
    report = review(p, rows)
    assert report["translation_fidelity"] < 1 and report["citation_precision"] < 1
    assert len(report["blocked"]) == 4
    with pytest.raises(ValueError):
        review(p, rows[:-1])
    stale = deepcopy(rows)
    stale[0]["claim"]["sources"][0]["version"] = "unreviewed"
    with pytest.raises(ValueError):
        review(p, stale)


def test_activation_requires_independent_annotations(tmp_path, monkeypatch):
    import shutil

    folder = tmp_path / "data/approved_pack"
    shutil.copytree(ROOT / "data/prayagraj", folder)
    monkeypatch.setattr("backend.pack.ROOT", tmp_path)
    path = folder / "manifest.json"
    data = json.loads(path.read_text("utf8"))
    data["kind"] = "approved"
    for d in data["documents"]:
        d["status"] = "approved"
    path.write_text(json.dumps(data))
    p = Pack(folder)
    with pytest.raises(ValueError):
        load_pack(p.digest)
    annotations = annotated(p)
    target = folder / "reviews.json"
    target.write_text(json.dumps(annotations))
    assert load_pack(p.digest).digest == p.digest
    annotations[0]["annotation"]["assumptions"] = True
    target.write_text(json.dumps(annotations))
    with pytest.raises(ValueError):
        load_pack(p.digest)
