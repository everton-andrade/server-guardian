"""Monthly sandbox billing with durable retries, reconciliation and scoped reads."""
import calendar
from datetime import date,datetime,timedelta,timezone
import fcntl
import hashlib
import os
from .store import Store
from .providers import Charge


def month_after(day,anchor):
    year=day.year+(day.month==12);month=day.month%12+1
    return date(year,month,min(anchor,calendar.monthrange(year,month)[1]))


def timestamp(day):return datetime.combine(day,datetime.min.time(),timezone.utc)


class Billing:
    def __init__(self,state,accounts,payments,fiscal,clock=None):
        if payments.mode!='simulation':raise ValueError('Live billing is not configured or qualified')
        if fiscal.mode not in ('simulation','not_configured'):raise ValueError('Live fiscal issuance is not configured or qualified')
        self.store=Store(state);self.accounts=accounts;self.payments=payments;self.fiscal=fiscal
        self.clock=clock or (lambda:datetime.now(timezone.utc))

    def now(self):
        value=self.clock()
        if value.tzinfo is None:raise ValueError('Timezone required')
        return value.astimezone(timezone.utc)

    def scope(self,token,organization,admin=False):
        actor=self.accounts.whoami(token)
        if admin and actor['role']!='platform_admin':raise PermissionError('Platform administrator required')
        if actor['role'] not in ('platform_admin','admin'):raise PermissionError('Billing is restricted to administrators')
        if organization is not None:self.accounts.organization(token,organization)
        return actor

    def contract(self,token,organization,amount,machines,starts):
        self.scope(token,organization,True)
        if type(amount) is not int or not 1<=amount<=100_000_000 or type(machines) is not int or not 1<=machines<=10000:raise ValueError('Use integer cents and positive machine limit')
        start=date.fromisoformat(starts)
        if start>self.now().date():raise ValueError('Contract must start today or earlier')
        with self.store.transaction() as db:
            previous=db.execute('SELECT * FROM contracts WHERE organization=?',(organization,)).fetchone()
            if previous:
                if (previous['amount'],previous['machines'],previous['starts'])!=(amount,machines,starts):raise ValueError('Existing contract terms require explicit migration')
            else:
                db.execute('INSERT INTO contracts VALUES(?,?,?,?,?,1)',(organization,amount,machines,starts,start.day))
                self.event(db,organization,None,'sandbox_contract_created')
        return self.status(token,organization)

    def event(self,db,organization,cycle,action):
        db.execute('INSERT INTO events(organization,cycle,action,at) VALUES(?,?,?,?)',(organization,cycle,action,self.now().isoformat()))

    def cancel(self,token,organization):
        self.scope(token,organization,True)
        with self.store.transaction() as db:
            db.execute('UPDATE contracts SET active=0 WHERE organization=?',(organization,))
            self.event(db,organization,None,'renewal_cancelled')
        return self.status(token,organization)

    def status(self,token,organization):
        self.scope(token,organization)
        today=self.now().date()
        with self.store.transaction() as db:
            contract=db.execute('SELECT * FROM contracts WHERE organization=?',(organization,)).fetchone()
            rows=[dict(r) for r in db.execute('SELECT * FROM cycles WHERE organization=? ORDER BY starts DESC LIMIT 100',(organization,))]
        plan='free';limit=None;valid_until=None
        if contract:
            for row in rows:
                start=date.fromisoformat(row['starts']);end=date.fromisoformat(row['ends'])
                # Payment cannot grant dates before its cycle starts or extend old cycles.
                if row['status']=='paid' and start<=today<end+timedelta(days=7):
                    plan='paid' if today<end else 'grace';limit=contract['machines'];valid_until=row['ends'];break
        return dict(schema='sg.commerce.status.v1',mode='simulation',organization=organization,plan=plan,machine_limit=limit,valid_until=valid_until,renewal=bool(contract and contract['active']),cycles=rows,
                    operational_authorization=False,recovery_available=True)

    def _ensure_cycle(self,contract):
        start=date.fromisoformat(contract['starts']);today=self.now().date()
        # Resume in the current calendar month without charging missed historical cycles.
        months=(today.year-start.year)*12+today.month-start.month
        year=start.year+(start.month-1+months)//12;month=(start.month-1+months)%12+1
        candidate=date(year,month,min(contract['anchor'],calendar.monthrange(year,month)[1]))
        if candidate>today:
            month=month-1 or 12;year-=month==12
            candidate=date(year,month,min(contract['anchor'],calendar.monthrange(year,month)[1]))
        if candidate<start:return
        end=month_after(candidate,contract['anchor']);key=hashlib.sha256((contract['organization']+'|'+candidate.isoformat()).encode()).hexdigest()
        with self.store.transaction() as db:
            db.execute("INSERT OR IGNORE INTO cycles(id,organization,starts,ends,amount,status) VALUES(?,?,?,?,?,'queued')",(key,contract['organization'],candidate.isoformat(),end.isoformat(),contract['amount']))

    def _charge(self,cycle):
        try:
            charge=self.payments.create(cycle['id'],cycle['amount']) if not cycle['reference'] else self.payments.lookup(cycle['reference'])
        except (TimeoutError,ConnectionError):
            with self.store.transaction() as db:
                db.execute("UPDATE cycles SET status='reconciling' WHERE id=? AND status!='paid'",(cycle['id'],))
                self.event(db,cycle['organization'],cycle['id'],'provider_outcome_unknown')
            return
        if charge.amount!=cycle['amount'] or charge.currency!='BRL' or not charge.reference or (cycle['reference'] and cycle['reference']!=charge.reference) or charge.status not in ('pending','paid','cancelled'):
            with self.store.transaction() as db:
                db.execute("UPDATE cycles SET status='review' WHERE id=?",(cycle['id'],));self.event(db,cycle['organization'],cycle['id'],'provider_mismatch')
            return
        if charge.status=='paid':
            try:
                paid=datetime.fromisoformat(charge.paid_at)
                if paid.tzinfo is None or paid>self.now():raise ValueError('Invalid payment time')
            except (ValueError,TypeError):raise ValueError('Provider must confirm valid payment time') from None
        with self.store.transaction() as db:
            db.execute('UPDATE cycles SET reference=?,status=?,paid_at=? WHERE id=?',(charge.reference,charge.status,charge.paid_at,cycle['id']))
            if charge.status=='paid':
                db.execute("UPDATE cycles SET fiscal='queued' WHERE id=? AND fiscal='not_due'",(cycle['id'],))
                self.event(db,cycle['organization'],cycle['id'],'payment_confirmed_simulation')

    def _invoice(self,cycle):
        charge=Charge(cycle['reference'],cycle['amount'],'BRL','paid',cycle['paid_at'])
        try:result=self.fiscal.issue(cycle['id'],charge)
        except (TimeoutError,ConnectionError):return
        if result.get('status') not in ('simulated','blocked_configuration') or result.get('fiscal_validity') is not False:raise ValueError('Only explicitly invalid sandbox fiscal documents are supported')
        with self.store.transaction() as db:
            db.execute('UPDATE cycles SET fiscal=?,fiscal_reference=? WHERE id=?',(result['status'],result.get('reference'),cycle['id']))
            self.event(db,cycle['organization'],cycle['id'],'fiscal_'+result['status'])

    def tick(self,token):
        self.scope(token,None,True)
        lockpath=self.store.directory/'worker.lock'
        fd=os.open(lockpath,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'r+') as lock:
            from .store import private
            private(lockpath)
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.store.transaction() as db:contracts=[dict(r) for r in db.execute('SELECT * FROM contracts WHERE active=1')]
            for contract in contracts:
                if self.accounts.organization(token,contract['organization'])['active']:self._ensure_cycle(contract)
            with self.store.transaction() as db:
                cycles=[dict(r) for r in db.execute("SELECT * FROM cycles WHERE status IN ('queued','pending','reconciling') LIMIT 100")]
            for cycle in cycles:
                with self.store.transaction() as db:
                    active=db.execute('SELECT active FROM contracts WHERE organization=?',(cycle['organization'],)).fetchone()['active']
                # Cancellation stops new charge creation; existing charges remain reconcilable.
                if not active and not cycle['reference']:continue
                self._charge(cycle)
            with self.store.transaction() as db:paid=[dict(r) for r in db.execute("SELECT * FROM cycles WHERE status='paid' AND fiscal='queued' LIMIT 100")]
            for cycle in paid:self._invoice(cycle)
        return dict(status='processed',mode='simulation',cycles_checked=len(cycles),fiscal_checked=len(paid))
