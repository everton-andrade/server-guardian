import json

import fleet_scheduler as scheduler


def test_schedule_persists_due_time(tmp_path,monkeypatch):
    group=tmp_path/"group.json"
    group.write_text(json.dumps(dict(name="sample",registry="unused.json")))
    calls=[]
    def collect(*args):
        calls.append(args)
        return dict(rounds=[dict(run_id="test")]),True
    monkeypatch.setattr(scheduler,"fleet_document",collect)
    journal=tmp_path/"private"/"journal.sqlite"
    assert len(scheduler.tick([group],journal,60,now=100))==1
    assert scheduler.tick([group],journal,60,now=101)==[]
    group.write_text(json.dumps(dict(name="renamed",registry="unused.json")))
    assert scheduler.tick([group],journal,60,now=120)==[]
    assert len(scheduler.tick([group],journal,60,now=160))==1
    assert len(calls)==2
