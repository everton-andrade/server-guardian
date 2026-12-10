import json
import sqlite3
from uuid import uuid4
import pytest
from control_catalog import Catalog, load
from control_migration import Migration
from persistent_sysctl import Configuration, PersistentTransactions
from sysctl_engine import Transactions
from p2_signed_policy import Denied


class Kernel:
    def __init__(self, value): self.value, self.writes = value, []
    def read(self): return self.value
    def write(self, value): self.writes.append(value); self.value = value


@pytest.fixture
def case(tmp_path):
    c = Catalog().lookup('SG-03-KPTR')
    old = load(dict(c.declaration, version='1.1.0'))
    (tmp_path / 'etc/sysctl.d').mkdir(parents=True, mode=0o755)
    f = Configuration(old, tmp_path, False)
    db = sqlite3.connect(':memory:')
    t = Transactions(db); p = PersistentTransactions(t)
    source, target = str(uuid4()), str(uuid4())
    io = Kernel(1)
    p.execute(old, source, old.binding('a'*64, 1), 'apply', 'boot1', io, 1, f)
    boot = str(uuid4())
    m = Migration(t)
    approved = m.plan(source, target, c, boot, io, f)
    io.writes.clear()
    yield m, approved, c, boot, io, f, p
    db.close()


def test_handoff_retains_original_backup_and_supports_real_rollback(case):
    m, plan, c, boot, io, f, p = case
    old = m.txs.row(plan['source'])
    result = m.apply(plan, c, boot, io, f, lambda body: body)
    assert result['plan'] == plan and not io.writes
    assert m.txs.row(plan['source']) == dict(old, phase='migrated')
    assert m.txs.row(plan['target'])['original'] == 1
    assert m.apply(plan, c, boot, io, f, lambda body: pytest.fail('signed twice')) == result
    r = p.execute(c, plan['target'], plan['binding'], 'status', str(uuid4()), io, config=f)
    assert r['persistence']['verified_after_reboot']
    r = p.execute(c, plan['target'], plan['binding'], 'rollback', boot, io, config=f)
    assert r['phase'] == 'restored' and io.value == 1 and f.read() is None
    with pytest.raises(Denied):
        p.execute(load(json.loads(old['declaration'])), plan['source'], old['binding'], 'rollback', boot, io, config=f)


@pytest.mark.parametrize('change', ['runtime','file','backup','boot','target','desired'])
def test_stale_or_changed_plan_never_hands_off(case, change):
    m, plan, c, boot, io, f, p = case
    if change == 'runtime': io.value = 0
    if change == 'file': f.path.write_text('operator edit\n')
    if change == 'backup':
        m.db.execute('UPDATE control_changes SET original=0 WHERE id=?',(plan['source'],)); m.db.commit()
    if change == 'boot': boot = str(uuid4())
    if change == 'target': plan = dict(plan, target=plan['source'])
    if change == 'desired': c = load(dict(c.declaration, desired=0))
    with pytest.raises(Denied): m.apply(plan, c, boot, io, f, lambda body: body)
    assert m.txs.row(plan['source'])['phase'] == 'applied' and not io.writes


def test_signing_failure_preserves_predecessor(case):
    m, plan, c, boot, io, f, p = case
    def signer(body): raise OSError('signing interrupted')
    with pytest.raises(OSError): m.apply(plan, c, boot, io, f, signer)
    assert m.txs.row(plan['target']) is None
    assert m.txs.row(plan['source'])['phase'] == 'applied'


def test_commit_failure_rolls_back_entire_handoff(case):
    m, plan, c, boot, io, f, p = case
    m.db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON control_events BEGIN SELECT RAISE(ABORT,'interrupted'); END")
    with pytest.raises(sqlite3.IntegrityError): m.apply(plan, c, boot, io, f, lambda body: body)
    assert m.txs.row(plan['target']) is None
    assert m.txs.row(plan['source'])['phase'] == 'applied' and not io.writes
