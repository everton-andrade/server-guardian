"""Provider ports. The supplied simulator has no payment network or fiscal validity."""
from dataclasses import dataclass
import hashlib
from typing import Protocol


@dataclass(frozen=True)
class Charge:
    reference:str
    amount:int
    currency:str
    status:str
    paid_at:str|None=None


class Payments(Protocol):
    mode:str
    def create(self, key:str, amount:int)->Charge:...
    def lookup(self, reference:str)->Charge:...


class Fiscal(Protocol):
    mode:str
    def issue(self, key:str, charge:Charge)->dict:...


class Sandbox:
    """Persistent deterministic receipts, only for isolated synthetic demonstrations."""
    mode='simulation'
    def __init__(self,store):
        self.store=store
        with store.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS sandbox_charges(reference TEXT PRIMARY KEY,amount INTEGER NOT NULL,status TEXT NOT NULL,paid_at TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS sandbox_documents(id TEXT PRIMARY KEY,charge TEXT NOT NULL UNIQUE)')

    def create(self,key,amount):
        reference='sim-'+hashlib.sha256(key.encode()).hexdigest()
        with self.store.transaction() as db:
            db.execute("INSERT OR IGNORE INTO sandbox_charges VALUES(?,?,'pending',NULL)",(reference,amount))
            row=db.execute('SELECT * FROM sandbox_charges WHERE reference=?',(reference,)).fetchone()
            if row['amount']!=amount:raise ValueError('Idempotency key reused for different amount')
            return self._charge(row)

    @staticmethod
    def _charge(row):return Charge(row['reference'],row['amount'],'BRL',row['status'],row['paid_at'])

    def lookup(self,reference):
        with self.store.transaction() as db:
            row=db.execute('SELECT * FROM sandbox_charges WHERE reference=?',(reference,)).fetchone()
            if row is None:raise ValueError('Unknown simulated charge')
            return self._charge(row)

    def settle(self,reference,paid_at):
        with self.store.transaction() as db:
            if db.execute("UPDATE sandbox_charges SET status='paid',paid_at=? WHERE reference=? AND status='pending'",(paid_at,reference)).rowcount!=1:
                if self.lookup_status(db,reference)!='paid':raise ValueError('Unknown simulated charge')

    @staticmethod
    def lookup_status(db,reference):
        row=db.execute('SELECT status FROM sandbox_charges WHERE reference=?',(reference,)).fetchone()
        return row['status'] if row else None

    def issue(self,key,charge):
        identifier='SEM-VALIDADE-FISCAL-'+hashlib.sha256(key.encode()).hexdigest()
        if charge.status!='paid':raise ValueError('Only paid charges have simulated documents')
        with self.store.transaction() as db:
            db.execute('INSERT OR IGNORE INTO sandbox_documents VALUES(?,?)',(identifier,charge.reference))
        return dict(status='simulated',reference=identifier,fiscal_validity=False)
