"""Explicit invariants for the additional sector examples."""
from collections import defaultdict
from .schema import REFERENCES


def validate_extra(data,require):
    t=data['tables'];sector=data['sector'];index={name:{r['id']:r for r in rows} for name,rows in t.items()}
    for name,rows in t.items():
        for row in rows:
            for field,target in REFERENCES.get(name,{}).items():require(row[field] in index[target],name+'.'+field+' missing reference')
    def summed(table,group,field):
        values=defaultdict(int)
        for row in t[table]:values[row[group]]+=row[field]
        return values
    if sector=='logistics':
        grouped=defaultdict(list)
        for item in t['shipment_events']:grouped[item['shipment']].append(item)
        for shipment in t['shipments']:
            events=sorted(grouped[shipment['id']],key=lambda e:e['sequence_units'])
            require(shipment['packages_units']>0 and shipment['freight_cents']>0,'shipment amounts')
            require([e['status'] for e in events]==['received','in_transit','delivered'] and [e['sequence_units'] for e in events]==[1,2,3] and shipment['status']=='delivered','shipment event order')
    elif sector=='ecommerce':
        captured=summed('settlements','order','captured_cents');refund=summed('settlements','order','refunded_cents')
        for order in t['orders']:require(captured[order['id']]==order['total_cents'] and 0<=refund[order['id']]<=captured[order['id']],'ecommerce settlement')
        for delivery in t['deliveries']:require(delivery['status'] in ('pending','shipped','delivered'),'delivery state')
    elif sector=='services':
        spent=summed('service_jobs','contract','total_cents')
        for job in t['service_jobs']:require(job['hours_units']>0 and job['hourly_cents']>0 and job['total_cents']==job['hours_units']*job['hourly_cents'],'service job total')
        for contract in t['service_contracts']:require(0<=contract['spent_cents']==spent[contract['id']]<=contract['ceiling_cents'],'service contract limit')
    elif sector=='agro':
        for h in t['harvests']:
            area=index['plots'].get(h['plot'],{}).get('area_units',0)
            require(area>0 and h['yield_per_unit']>0 and h['harvested_units']==area*h['yield_per_unit'],'harvest yield')
            require(0<=h['sold_units']<=h['harvested_units'] and h['stock_units']==h['harvested_units']-h['sold_units'],'harvest stock')
    elif sector=='healthcare':
        charged=summed('health_charges','appointment','amount_cents')
        require(len({(a['patient'],a['slot']) for a in t['appointments']})==len(t['appointments']),'duplicate patient appointment')
        for a in t['appointments']:require(a['fee_cents']>0 and a['fee_cents']==charged[a['id']],'appointment charge')
        for c in t['health_charges']:require(0<=c['paid_cents']<=c['amount_cents'],'health charge amount')
    elif sector=='education':
        count=defaultdict(int)
        for e in t['enrollments']:count[e['class_id']]+=1;require(0<=e['paid_cents']<=e['tuition_cents'],'tuition amount')
        for c in t['classes']:require(0<=c['enrolled_units']==count[c['id']]<=c['capacity_units'],'class capacity')
    elif sector=='insurance':
        paid=summed('claims','policy','paid_cents')
        for c in t['claims']:require(0<=c['paid_cents']<=c['claimed_cents'],'claim payment')
        for p in t['policies']:require(p['premium_cents']>0 and 0<=p['paid_claims_cents']==paid[p['id']]<=p['insured_cents'],'policy coverage')
    elif sector=='construction':
        spent=summed('activities','project','total_cents');units=summed('activities','project','quantity_units')
        for a in t['activities']:require(a['quantity_units']>0 and a['unit_cents']>0 and a['total_cents']==a['quantity_units']*a['unit_cents'],'construction activity cost')
        for p in t['projects']:require(0<=p['spent_cents']==spent[p['id']]<=p['budget_cents'] and 0<=p['completed_units']==units[p['id']]<=p['planned_units'],'project limits')
    elif sector=='utilities':
        for b in t['bills']:
            meter=index['meters'].get(b['meter'],{})
            require(b['consumed_units']>=0 and b['consumed_units']==meter.get('current_units',0)-meter.get('opening_units',0),'meter reading')
            require(b['amount_cents']==b['consumed_units']*meter.get('price_cents',0) and 0<=b['paid_cents']<=b['amount_cents'],'utility billing')
    elif sector=='nonprofit':
        received=summed('donations','project','amount_cents');spent=summed('social_expenses','project','amount_cents')
        for row in t['donations']+t['social_expenses']:require(row['amount_cents']>0,'positive donation/expense')
        for p in t['social_projects']:require(p['received_cents']==received[p['id']] and p['spent_cents']==spent[p['id']] and 0<=p['spent_cents']<=p['received_cents'] and p['balance_cents']==p['received_cents']-p['spent_cents'],'nonprofit funds')
