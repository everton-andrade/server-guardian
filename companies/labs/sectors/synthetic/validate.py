"""Relational and accounting invariants, independent of Faker's output labels."""
from collections import defaultdict
from .model import Profile
from .schema import FIELDS,integer

from .schema import SECTOR_TABLES as TABLES


def validate(data):
    errors=[]
    def require(value,message):
        if not value:errors.append(message)
    if not isinstance(data,dict) or data.get('schema')!='sg.lab.dataset.v1' or data.get('synthetic') is not True:raise ValueError('Synthetic dataset schema required')
    p=Profile(data['company'],data['sector'],data['records'],data['seed']);tables=data['tables']
    if not isinstance(tables,dict) or set(tables)!=TABLES[p.sector]:raise ValueError('Unexpected sector tables')
    indices={}
    for name,rows in tables.items():
        if not isinstance(rows,list) or len(rows)>p.records*4:raise ValueError('Invalid table size')
        for row in rows:
            if not isinstance(row,dict) or set(row)!=set(FIELDS[name].split()):raise ValueError('Unexpected table fields')
            for field,value in row.items():
                if integer(field):
                    if type(value) is not int:raise ValueError('Integer amounts/quantities required')
                elif not isinstance(value,str) or len(value)>512:raise ValueError('Bounded text fields required')
        indices[name]={r['id']:r for r in rows}
        require(len(indices[name])==len(rows),'duplicate id in '+name)
        for row in rows:
            require(row.get('company')==p.company and isinstance(row['id'],str) and row['id'].startswith(p.company+':'),'company isolation in '+name)
            for key,value in row.items():
                if key.endswith(('_cents','_units')) or key in ('quantity','material_per_unit'):
                    require(type(value) is int,'integer amount/quantity in '+name)
    def refs(table,field,target):
        for row in tables[table]:require(row[field] in indices[target],f'{table}.{field} missing reference')
    def total(rows,field):return sum(row[field] for row in rows)
    require(len(tables['parties'])==p.records,'party count')
    for party in tables['parties']:require(party['email'].endswith('@'+p.company+'.test'),'reserved email domain')
    if p.sector=='banking':
        refs('accounts','party','parties');refs('transfers','source','accounts');refs('transfers','target','accounts');refs('entries','account','accounts');refs('entries','transfer','transfers')
        per_transfer=defaultdict(list);per_account=defaultdict(int)
        for entry in tables['entries']:per_transfer[entry['transfer']].append(entry);per_account[entry['account']]+=entry['amount_cents']
        for tx in tables['transfers']:
            entries=per_transfer[tx['id']]
            require(tx['amount_cents']>0 and tx['source']!=tx['target'],'positive distinct transfer')
            require(len(entries)==2 and {(e['account'],e['amount_cents']) for e in entries}=={(tx['source'],-tx['amount_cents']),(tx['target'],tx['amount_cents'])},'balanced transfer')
        for account in tables['accounts']:require(account['balance_cents']==account['opening_cents']+per_account[account['id']] and account['balance_cents']>=0,'account balance')
        require(total(tables['accounts'],'balance_cents')==total(tables['accounts'],'opening_cents'),'money conservation')
    elif p.sector in ('commerce','ecommerce'):
        refs('orders','party','parties');refs('order_lines','order','orders');refs('order_lines','product','products')
        sold=defaultdict(int);totals=defaultdict(int)
        for line in tables['order_lines']:
            require(line['quantity']>0 and line['unit_cents']>0,'positive sale');sold[line['product']]+=line['quantity'];totals[line['order']]+=line['quantity']*line['unit_cents']
        for order in tables['orders']:require(order['total_cents']==totals[order['id']],'order total')
        for product in tables['products']:require(product['stock_units']==product['opening_units']-sold[product['id']] and product['stock_units']>=0,'product stock')
    elif p.sector=='industry':
        refs('materials','supplier','parties');refs('batches','material','materials');used=defaultdict(int)
        for batch in tables['batches']:
            require(batch['produced_units']>0 and batch['material_per_unit']>0 and batch['consumed_units']==batch['produced_units']*batch['material_per_unit'],'material consumption');used[batch['material']]+=batch['consumed_units']
        for material in tables['materials']:require(material['stock_units']==material['opening_units']-used[material['id']] and material['stock_units']>=0,'material stock')
    elif p.sector=='public':
        refs('commitments','budget','budgets');refs('commitments','supplier','parties');refs('payments','commitment','commitments');spent=defaultdict(int);paid=defaultdict(int)
        for payment in tables['payments']:require(payment['amount_cents']>0,'positive payment');paid[payment['commitment']]+=payment['amount_cents']
        for commitment in tables['commitments']:
            require(0<=commitment['paid_cents']<=commitment['liquidated_cents']<=commitment['committed_cents'],'public expenditure stages')
            require(commitment['paid_cents']==paid[commitment['id']],'payment total');spent[commitment['budget']]+=commitment['committed_cents']
        for budget in tables['budgets']:require(budget['remaining_cents']==budget['authorized_cents']-spent[budget['id']] and budget['remaining_cents']>=0,'budget limit')
    if p.sector not in ('banking','commerce','industry','public'):
        from .extended_validation import validate_extra
        validate_extra(data,require)
    return dict(schema='sg.lab.dataset.validation.v1',status='passed' if not errors else 'failed',company=p.company,sector=p.sector,rows=sum(map(len,tables.values())),errors=errors,scope='Synthetic relational/arithmetic checks; no customer application or OS qualification')
