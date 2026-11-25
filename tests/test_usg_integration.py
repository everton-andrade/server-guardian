"""Offline contracts; synthetic examples are never official benchmark evidence."""

import json
from pathlib import Path
import pytest
from tools.usg_integration.model import Provenance, RESULTS
from tools.usg_integration.parser import parse
from tools.usg_integration.adapter import Adapter
from tools.usg_integration.store import Store, compare
from tools.usg_integration.planning import plan, check_approval, tailoring_decisions
from tools.usg_integration.report import render

RAW = (Path(__file__).parent / "fixtures/usg/synthetic.xml").read_bytes()
P = Provenance(*(["unknown"] * 7), origin="simulation")


def test_exact_outcomes():
    d = parse(RAW, P)
    assert {r["result"] for r in d["rules"]} == RESULTS
    assert not d["qualification"]


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"<a>",
        b"<!DOCTYPE a><a/>",
        b'<!ENTITY x "a">',
        RAW.decode().encode("utf-16"),
        b"<TestResult/>",
        RAW.replace(b"<result>pass</result>", b"<result>invalid</result>"),
        RAW.replace(b'idref="synthetic-fail"', b'idref="synthetic-pass"'),
        RAW.replace(b"<target>synthetic-machine</target>", b""),
    ],
)
def test_bad_xml(raw):
    with pytest.raises((ValueError, UnicodeError)):
        parse(raw, P)


def test_persistence_rollback_drift(tmp_path):
    s = Store(tmp_path)
    one = parse(RAW, P)
    a = s.put(RAW, one)
    raw = RAW.replace(b"<result>fail</result>", b"<result>pass</result>")
    two = parse(raw, P)
    b = s.put(raw, two)
    s.close()
    s = Store(tmp_path)
    assert s.active_id() == b
    with pytest.raises(ValueError):
        s.rollback(a)
    assert s.rollback(b) == one
    assert s.get(b) == two
    s.db.execute("UPDATE reports SET raw=? WHERE id=?", (b"corrupt", a))
    s.db.commit()
    with pytest.raises(ValueError):
        s.get()
    s.close()


def test_comparison_scopes():
    a = parse(RAW, P)
    b = json.loads(json.dumps(a))
    b["provenance"]["target"] = "other"
    with pytest.raises(ValueError):
        compare(a, b)
    assert compare(a, a) == []


def test_plan_conflict_and_stale_approval():
    d = parse(RAW, P)
    candidate = dict(family="ssh", resource="/etc/ssh/sshd_config")
    with pytest.raises(ValueError):
        plan(d, [candidate, candidate])
    p = plan(d, [candidate])
    assert not check_approval(p, d, p["plan_hash"])["execution_enabled"]
    p["actions"][0]["resource"] = "edited"
    with pytest.raises(ValueError):
        check_approval(p, d, p["plan_hash"])


def test_report_and_tailoring(tmp_path):
    d = parse(RAW, P)
    d["rules"][0]["id"] = "<script>alert(1)</script>"
    render(d, tmp_path / "report")
    assert "<script>" not in (tmp_path / "report/result.html").read_text()
    with pytest.raises(ValueError):
        tailoring_decisions([dict(id="x", selected=False)])
    with pytest.raises(ValueError):
        Provenance(*(["unknown"] * 7), origin="qualified_lab")


def test_no_privileged_commands():
    with pytest.raises(ValueError):
        Adapter().command("fix")
    with pytest.raises(ValueError):
        Adapter().command("audit", profile="; reboot")
    assert not Adapter().command("audit")["executable"]


def test_private_state_directory(tmp_path):
    tmp_path.chmod(0o755)
    with pytest.raises(ValueError, match="private"):
        Store(tmp_path)
    tmp_path.chmod(0o700)
    (tmp_path / "usg.sqlite").symlink_to(tmp_path / "outside")
    with pytest.raises(ValueError, match="Symlink"):
        Store(tmp_path)


def test_dependency_order_and_blockers():
    d = parse(RAW, P)
    a = dict(id="a", family="ssh", resource="ssh", requires=["b"])
    b = dict(id="b", family="permissions", resource="config")
    assert [x["id"] for x in plan(d, [a, b])["actions"]] == ["b", "a"]
    with pytest.raises(ValueError, match="Missing"):
        plan(d, [a])
    b["requires"] = ["a"]
    with pytest.raises(ValueError, match="cycle"):
        plan(d, [a, b])


def test_interrupted_database_transaction(tmp_path):
    import subprocess
    import sys

    s = Store(tmp_path)
    d = parse(RAW, P)
    ident = s.put(RAW, d)
    s.close()
    child = subprocess.run(
        [
            sys.executable,
            "-c",
            'import sqlite3,sys,os; db=sqlite3.connect(sys.argv[1]); db.execute("BEGIN IMMEDIATE"); db.execute("DELETE FROM reports"); os._exit(75)',
            str(tmp_path / "usg.sqlite"),
        ]
    )
    assert child.returncode == 75
    s = Store(tmp_path)
    assert s.active_id() == ident and s.get() == d
    s.close()


def test_oversized_xml_rejected():
    from tools.usg_integration.parser import LIMIT

    with pytest.raises(ValueError, match="oversized"):
        parse(b"x" * (LIMIT + 1), P)
