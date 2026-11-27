from fleet_groups import bind_group, legacy_id
from orchestrator import Journal


def test_migration_rename_and_equal_names(tmp_path):
    journal = Journal(tmp_path / "db" / "journal.sqlite")
    with journal.connect() as db:
        db.execute("CREATE TABLE fleet_checks(group_name,run_id,phase,time,results)")
        db.execute("INSERT INTO fleet_checks VALUES ('api','r','after','now','[]')")
    path = tmp_path / "group.json"
    group = bind_group(journal, path, {"name":"api"})
    assert group == legacy_id("api")
    assert group == bind_group(journal,path,{"name":"renamed"})
    other = bind_group(journal,tmp_path/"another.json",{"name":"api"})
    assert other != group
    with journal.connect() as db:
        assert db.execute("SELECT run_id FROM fleet_checks WHERE group_id=?", (group,)).fetchall() == [('r',)]
        assert not db.execute("SELECT run_id FROM fleet_checks WHERE group_id=?", (other,)).fetchall()
