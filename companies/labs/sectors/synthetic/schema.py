"""Closed table contracts; identifiers cannot be supplied as executable SQL."""
FIELDS={
 'parties':'id company name email',
 'accounts':'id company party opening_cents balance_cents',
 'transfers':'id company source target amount_cents',
 'entries':'id company transfer account amount_cents',
 'products':'id company name price_cents opening_units stock_units',
 'orders':'id company party total_cents status',
 'order_lines':'id company order product quantity unit_cents',
 'materials':'id company supplier opening_units stock_units',
 'batches':'id company material produced_units material_per_unit consumed_units status',
 'budgets':'id company description authorized_cents remaining_cents',
 'commitments':'id company budget supplier committed_cents liquidated_cents paid_cents',
 'payments':'id company commitment amount_cents',
}
REFERENCES={'accounts':{'party':'parties'},'transfers':{'source':'accounts','target':'accounts'},'entries':{'transfer':'transfers','account':'accounts'},'orders':{'party':'parties'},'order_lines':{'order':'orders','product':'products'},'materials':{'supplier':'parties'},'batches':{'material':'materials'},'commitments':{'budget':'budgets','supplier':'parties'},'payments':{'commitment':'commitments'}}


def integer(field):return field.endswith(('_cents','_units')) or field in ('quantity','material_per_unit','yield_per_unit')

FIELDS.update({
 'shipments':'id company party packages_units freight_cents status',
 'shipment_events':'id company shipment sequence_units status',
 'settlements':'id company order captured_cents refunded_cents',
 'deliveries':'id company order status',
 'service_contracts':'id company party ceiling_cents spent_cents',
 'service_jobs':'id company contract hours_units hourly_cents total_cents',
 'plots':'id company party area_units',
 'harvests':'id company plot yield_per_unit harvested_units sold_units stock_units',
 'appointments':'id company patient slot fee_cents status',
 'health_charges':'id company appointment amount_cents paid_cents',
 'classes':'id company capacity_units enrolled_units',
 'enrollments':'id company student class_id tuition_cents paid_cents',
 'policies':'id company holder premium_cents insured_cents paid_claims_cents',
 'claims':'id company policy claimed_cents paid_cents',
 'projects':'id company client budget_cents spent_cents planned_units completed_units',
 'activities':'id company project quantity_units unit_cents total_cents',
 'meters':'id company party opening_units current_units price_cents',
 'bills':'id company meter consumed_units amount_cents paid_cents',
 'social_projects':'id company received_cents spent_cents balance_cents',
 'donations':'id company project donor amount_cents',
 'social_expenses':'id company project amount_cents',
})
REFERENCES.update({
 'shipments':{'party':'parties'},'shipment_events':{'shipment':'shipments'},
 'settlements':{'order':'orders'},'deliveries':{'order':'orders'},
 'service_contracts':{'party':'parties'},'service_jobs':{'contract':'service_contracts'},
 'plots':{'party':'parties'},'harvests':{'plot':'plots'},
 'appointments':{'patient':'parties'},'health_charges':{'appointment':'appointments'},
 'enrollments':{'student':'parties','class_id':'classes'},'policies':{'holder':'parties'},'claims':{'policy':'policies'},
 'projects':{'client':'parties'},'activities':{'project':'projects'},'meters':{'party':'parties'},'bills':{'meter':'meters'},
 'donations':{'project':'social_projects','donor':'parties'},'social_expenses':{'project':'social_projects'},
})
SECTOR_TABLES={
 'banking':{'parties','accounts','transfers','entries'},'commerce':{'parties','products','orders','order_lines'},
 'industry':{'parties','materials','batches'},'public':{'parties','budgets','commitments','payments'},
 'logistics':{'parties','shipments','shipment_events'},'ecommerce':{'parties','products','orders','order_lines','settlements','deliveries'},
 'services':{'parties','service_contracts','service_jobs'},'agro':{'parties','plots','harvests'},
 'healthcare':{'parties','appointments','health_charges'},'education':{'parties','classes','enrollments'},
 'insurance':{'parties','policies','claims'},'construction':{'parties','projects','activities'},
 'utilities':{'parties','meters','bills'},'nonprofit':{'parties','social_projects','donations','social_expenses'},
}
