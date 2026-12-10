"""Faker labels plus explicit sector rules; monetary values are integer cents."""
import hashlib
from importlib.metadata import version
import random
from .model import Profile


class Generator:
    def __init__(self,profile):
        from faker import Faker
        self.profile=profile
        seed=int.from_bytes(hashlib.sha256(f'{profile.company}|{profile.sector}|{profile.seed}'.encode()).digest()[:8],'big')
        self.fake=Faker('pt_BR');self.fake.seed_instance(seed);self.random=random.Random(seed)

    def key(self,kind,index):return f'{self.profile.company}:{kind}:{index:06}'

    def parties(self):
        return [dict(id=self.key('party',i),company=self.profile.company,name='SIMULADO — '+(self.fake.name() if self.profile.sector in ('healthcare','education') else self.fake.company()),email=f'party-{i}@{self.profile.company}.test') for i in range(self.profile.records)]

    def banking(self,parties):
        accounts=[dict(id=self.key('account',i),company=self.profile.company,party=p['id'],opening_cents=1000000,balance_cents=1000000) for i,p in enumerate(parties)]
        transfers=[];entries=[]
        for i in range(self.profile.records*2):
            source,target=self.random.sample(accounts,2);amount=self.random.randint(100,10000)
            identifier=self.key('transfer',i)
            transfers.append(dict(id=identifier,company=self.profile.company,source=source['id'],target=target['id'],amount_cents=amount))
            source['balance_cents']-=amount;target['balance_cents']+=amount
            for sign,account in [(-1,source),(1,target)]:entries.append(dict(id=self.key('entry',len(entries)),company=self.profile.company,transfer=identifier,account=account['id'],amount_cents=sign*amount))
        return dict(accounts=accounts,transfers=transfers,entries=entries)

    def commerce(self,parties):
        products=[dict(id=self.key('product',i),company=self.profile.company,name='Produto simulado '+str(i),price_cents=self.random.randint(100,20000),opening_units=100,stock_units=100) for i in range(self.profile.records)]
        orders=[];lines=[]
        for i,party in enumerate(parties):
            identifier=self.key('order',i);product=products[i];quantity=self.random.randint(1,10);total=quantity*product['price_cents'];product['stock_units']-=quantity
            orders.append(dict(id=identifier,company=self.profile.company,party=party['id'],total_cents=total,status='paid'))
            lines.append(dict(id=self.key('line',i),company=self.profile.company,order=identifier,product=product['id'],quantity=quantity,unit_cents=product['price_cents']))
        return dict(products=products,orders=orders,order_lines=lines)

    def industry(self,parties):
        materials=[];batches=[]
        for i,party in enumerate(parties):
            material=self.key('material',i);units=self.random.randint(1,40);per_unit=self.random.randint(1,5);consumed=units*per_unit
            materials.append(dict(id=material,company=self.profile.company,supplier=party['id'],opening_units=1000,stock_units=1000-consumed))
            batches.append(dict(id=self.key('batch',i),company=self.profile.company,material=material,produced_units=units,material_per_unit=per_unit,consumed_units=consumed,status='completed'))
        return dict(materials=materials,batches=batches)

    def public(self,parties):
        budgets=[];commitments=[];payments=[]
        for i,party in enumerate(parties):
            identifier=self.key('budget',i);commit=self.key('commitment',i);amount=self.random.randint(10000,100000)
            budgets.append(dict(id=identifier,company=self.profile.company,description='Dotação fictícia '+str(i),authorized_cents=200000,remaining_cents=200000-amount))
            commitments.append(dict(id=commit,company=self.profile.company,budget=identifier,supplier=party['id'],committed_cents=amount,liquidated_cents=amount,paid_cents=amount))
            payments.append(dict(id=self.key('payment',i),company=self.profile.company,commitment=commit,amount_cents=amount))
        return dict(budgets=budgets,commitments=commitments,payments=payments)

    def build(self):
        parties=self.parties();tables=dict(parties=parties)
        if self.profile.sector in ('banking','commerce','industry','public'):tables.update(getattr(self,self.profile.sector)(parties))
        else:
            from .extended import BUILDERS
            tables.update(BUILDERS[self.profile.sector](self,parties))
        return dict(schema='sg.lab.dataset.v1',synthetic=True,company=self.profile.company,sector=self.profile.sector,seed=self.profile.seed,records=self.profile.records,
                    generator=dict(name='Faker',version=version('Faker'),locale='pt_BR',rules='sg.lab.sector.rules.v1'),tables=tables)


def generate(profile):
    if not isinstance(profile,Profile):profile=Profile.read(profile)
    return Generator(profile).build()
