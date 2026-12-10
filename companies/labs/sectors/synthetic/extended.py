"""Additional didactic sector models, sharing parties and bounded integer rules."""

def logistics(g,parties):
    shipments=[];events=[]
    for i,p in enumerate(parties):
        identifier=g.key('shipment',i)
        shipments.append(dict(id=identifier,company=g.profile.company,party=p['id'],packages_units=g.random.randint(1,20),freight_cents=g.random.randint(1000,20000),status='delivered'))
        for step,status in enumerate(('received','in_transit','delivered')):events.append(dict(id=g.key('event',len(events)),company=g.profile.company,shipment=identifier,sequence_units=step+1,status=status))
    return dict(shipments=shipments,shipment_events=events)


def ecommerce(g,parties):
    tables=g.commerce(parties);settlements=[];deliveries=[]
    for i,order in enumerate(tables['orders']):
        settlements.append(dict(id=g.key('settlement',i),company=g.profile.company,order=order['id'],captured_cents=order['total_cents'],refunded_cents=0))
        deliveries.append(dict(id=g.key('delivery',i),company=g.profile.company,order=order['id'],status='delivered'))
    return dict(tables,settlements=settlements,deliveries=deliveries)


def services(g,parties):
    contracts=[];jobs=[]
    for i,p in enumerate(parties):
        identifier=g.key('contract',i);hours=g.random.randint(1,40);rate=g.random.randint(1000,10000);total=hours*rate
        contracts.append(dict(id=identifier,company=g.profile.company,party=p['id'],ceiling_cents=500000,spent_cents=total))
        jobs.append(dict(id=g.key('job',i),company=g.profile.company,contract=identifier,hours_units=hours,hourly_cents=rate,total_cents=total))
    return dict(service_contracts=contracts,service_jobs=jobs)


def agro(g,parties):
    plots=[];harvests=[]
    for i,p in enumerate(parties):
        identifier=g.key('plot',i);area=g.random.randint(1,20);yield_units=g.random.randint(100,1000);harvest=area*yield_units;sold=harvest//2
        plots.append(dict(id=identifier,company=g.profile.company,party=p['id'],area_units=area))
        harvests.append(dict(id=g.key('harvest',i),company=g.profile.company,plot=identifier,yield_per_unit=yield_units,harvested_units=harvest,sold_units=sold,stock_units=harvest-sold))
    return dict(plots=plots,harvests=harvests)


def healthcare(g,parties):
    appointments=[];charges=[]
    for i,p in enumerate(parties):
        identifier=g.key('appointment',i);fee=g.random.randint(10000,50000)
        appointments.append(dict(id=identifier,company=g.profile.company,patient=p['id'],slot='2026-01-01T'+f'{8+i%10:02}:00:00'+'Z',fee_cents=fee,status='completed'))
        charges.append(dict(id=g.key('charge',i),company=g.profile.company,appointment=identifier,amount_cents=fee,paid_cents=fee))
    return dict(appointments=appointments,health_charges=charges)


def education(g,parties):
    classes=[];enrollments=[]
    for i,p in enumerate(parties):
        identifier=g.key('class',i);tuition=g.random.randint(10000,100000)
        classes.append(dict(id=identifier,company=g.profile.company,capacity_units=30,enrolled_units=1))
        enrollments.append(dict(id=g.key('enrollment',i),company=g.profile.company,student=p['id'],class_id=identifier,tuition_cents=tuition,paid_cents=tuition))
    return dict(classes=classes,enrollments=enrollments)


def insurance(g,parties):
    policies=[];claims=[]
    for i,p in enumerate(parties):
        identifier=g.key('policy',i);amount=g.random.randint(10000,500000)
        policies.append(dict(id=identifier,company=g.profile.company,holder=p['id'],premium_cents=10000,insured_cents=1000000,paid_claims_cents=amount))
        claims.append(dict(id=g.key('claim',i),company=g.profile.company,policy=identifier,claimed_cents=amount,paid_cents=amount))
    return dict(policies=policies,claims=claims)


def construction(g,parties):
    projects=[];activities=[]
    for i,p in enumerate(parties):
        identifier=g.key('project',i);units=g.random.randint(1,40);cost=g.random.randint(1000,10000);total=units*cost
        projects.append(dict(id=identifier,company=g.profile.company,client=p['id'],budget_cents=1000000,spent_cents=total,planned_units=100,completed_units=units))
        activities.append(dict(id=g.key('activity',i),company=g.profile.company,project=identifier,quantity_units=units,unit_cents=cost,total_cents=total))
    return dict(projects=projects,activities=activities)


def utilities(g,parties):
    meters=[];bills=[]
    for i,p in enumerate(parties):
        identifier=g.key('meter',i);used=g.random.randint(1,1000);price=g.random.randint(1,100)
        meters.append(dict(id=identifier,company=g.profile.company,party=p['id'],opening_units=1000,current_units=1000+used,price_cents=price))
        bills.append(dict(id=g.key('bill',i),company=g.profile.company,meter=identifier,consumed_units=used,amount_cents=used*price,paid_cents=used*price))
    return dict(meters=meters,bills=bills)


def nonprofit(g,parties):
    projects=[];donations=[];expenses=[]
    for i,p in enumerate(parties):
        identifier=g.key('social-project',i);amount=g.random.randint(10000,100000);spent=amount//2
        projects.append(dict(id=identifier,company=g.profile.company,received_cents=amount,spent_cents=spent,balance_cents=amount-spent))
        donations.append(dict(id=g.key('donation',i),company=g.profile.company,project=identifier,donor=p['id'],amount_cents=amount))
        expenses.append(dict(id=g.key('expense',i),company=g.profile.company,project=identifier,amount_cents=spent))
    return dict(social_projects=projects,donations=donations,social_expenses=expenses)


BUILDERS={name:globals()[name] for name in ('logistics','ecommerce','services','agro','healthcare','education','insurance','construction','utilities','nonprofit')}
