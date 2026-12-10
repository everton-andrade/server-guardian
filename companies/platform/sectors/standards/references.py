"""Reference metadata is separate from verified, executable benchmark mappings."""

BLOCKS=('kernel','access','network','maintenance','logs','storage','applications','governance')
IMPACTS=('kernel_diagnostics','file_workflows','shared_ipc','authentication','network_access','restart_services','reboot')
REFERENCES={
 'guardian':dict(name='Guardian Debian baseline',version='1.2.0',profile='existing catalog',kind='internal_baseline',status='mapped',os='debian:13',official=False),
 'cis-l1':dict(name='CIS Debian 13',version='1.1.0',profile='Level 1',kind='technical_benchmark',status='exact_benchmark_unverified',os='debian:13',official=False),
 'cis-l2':dict(name='CIS Debian 13',version='1.1.0',profile='Level 2',kind='technical_benchmark',status='exact_benchmark_unverified',os='debian:13',official=False),
 'stig':dict(name='DISA STIG for the selected OS',version=None,profile=None,kind='technical_benchmark',status='availability_and_mapping_unverified',os=None,official=False),
 'nist-high':dict(name='NIST SP 800-53',version='Rev. 5',profile='High requested; scope to validate',kind='framework',status='manual_reference_only',os=None,official=False),
 'pci':dict(name='PCI DSS',version='4.0.1',profile='customer scope required',kind='sector_requirement',status='manual_reference_only',os=None,official=False),
 'iso27001':dict(name='ISO/IEC 27001',version='2022',profile='customer ISMS scope',kind='management_system',status='manual_reference_only',os=None,official=False),
 'iso27002':dict(name='ISO/IEC 27002',version='2022',profile='control guidance',kind='guidance',status='manual_reference_only',os=None,official=False),
 'sector-obligations':dict(name='Customer legal/regulatory/contractual obligations',version=None,profile=None,kind='mandatory_scope_review',status='legal_scope_required',os=None,official=False),
}
MODES={
 'recommended':dict(label='Recomendado',primary='guardian',additional=[],blocks=['kernel'],accepted_impacts=[]),
 'reinforced':dict(label='Reforçado',primary='cis-l2',additional=['guardian'],blocks=['kernel','access','network','maintenance','logs'],accepted_impacts=[]),
 'custom':dict(label='Personalizado',primary='guardian',additional=[],blocks=['kernel'],accepted_impacts=[]),
}


def catalog():
    # The existing validated control catalog remains authoritative.
    from companies.platform import controls
    impacts={'SG-03-KPTR':['kernel_diagnostics'],'SG-03-DMESG':['kernel_diagnostics'],'SG-03-HARDLINKS':['file_workflows'],'SG-03-FIFOS':['shared_ipc'],'SG-03-SUID-DUMPS':['kernel_diagnostics']}
    rules=[]
    for c in controls().controls:
        rules.append(dict(id=c.id,source='guardian',resource=c.parameter,value=c.desired,control=c.id,block='kernel',impacts=impacts[c.id],mandatory=False))
    return dict(schema='sg.standards.catalog.v1',references=REFERENCES,modes=MODES,blocks=BLOCKS,impacts=IMPACTS,rules=rules,certified=False,external_benchmark_implementation=False)
