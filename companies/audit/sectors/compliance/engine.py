"""One observation snapshot, ordered independent reviews, explicit alerts."""
from collections import Counter
from datetime import datetime,timezone
import hashlib
import json
from .catalog import ORDER,TITLES,inventory
from ..debian_security.engine import observe


def alert(code,message,severity='warning'):
    return dict(code=code,severity=severity,message=message)


def evaluate(profile,snapshot):
    source=inventory(profile);findings={f['id']:f for f in snapshot.get('findings',[])};rows=[]
    for requirement in source['requirements']:
        support=[findings[i] for i in requirement['supporting_findings'] if i in findings]
        status='not_evaluated'
        observed=[f for f in support if f['status'] in ('ok_observed','attention','manual_required')] if snapshot.get('supported') is True else []
        if observed:status='attention_observed' if any(f['status']=='attention' for f in observed) else 'partial_observation'
        rows.append(dict(requirement,assessment=status,observations=support,evidence_required='Revisar requisito integral, escopo, parâmetros e evidência independente. Observações locais não encerram este requisito.'))
    alerts=[alert('COVERAGE_INCOMPLETE','Este perfil não foi homologado integralmente; nenhum requisito é automaticamente declarado conforme.')]
    if profile=='cis-l2':
        alerts+=[alert('CIS_VERSION_GAP','Inventário comunitário v1.0.0; página CIS lista Debian 13 v1.1.0. Revisar diferenças antes de afirmar cobertura.'),alert('CIS_SCANNER_NOT_EXECUTED','Não foi executado OpenSCAP com datastream Debian 13 qualificado. Não usar o datastream Ubuntu arquivado nem remediação automática.')]
    elif profile=='stig':alerts.append(alert('STIG_BENCHMARK_UNVERIFIED','Não foi confirmado benchmark DISA aplicável ao Debian 13 na consulta. Não substituir por Ubuntu/RHEL nem declarar não aplicável por ausência de evidência.'))
    elif profile=='nist-high':alerts.append(alert('NIST_IMPLEMENTATION_REQUIRED','370 controles selecionados no OSCAL oficial; faltam implantação, parâmetros organizacionais, escopo e avaliação das evidências. High não é um script de hardening.'))
    elif profile=='pci':alerts.append(alert('PCI_SCOPE_REQUIRED','Definir ambiente de dados de cartão, fluxos, terceiros e responsabilidades. Os 12 grupos de revisão não são todos os sub-requisitos; falta avaliação completa.'))
    else:alerts.append(alert('ISO_LICENSE_AND_EVIDENCE_REQUIRED','Revisar texto normativo licenciado, escopo do SGSI, risco, declaração de aplicabilidade e evidências. Esta revisão não reproduz todos os controles nem certifica a organização.'))
    if not snapshot.get('supported'):alerts.append(alert('HOST_SCOPE_UNVERIFIED','Coleta fora do Debian 13 previsto ou indisponível: observações não qualificam este perfil.'))
    counts=dict(Counter(r['assessment'] for r in rows))
    return dict(profile=profile,title=TITLES[profile],status='blocked' if profile=='stig' else 'partial',source={k:v for k,v in source.items() if k!='requirements'},requirements=rows,summary=counts,alerts=alerts,certified=False,compliance_score=None)


def run_sequence(selected=None,*,collect=observe,evaluator=evaluate,on_progress=None):
    requested=list(ORDER) if selected is None else list(selected)
    if not requested or len(set(requested))!=len(requested) or any(p not in ORDER for p in requested):raise ValueError('Selecione perfis conhecidos sem duplicação')
    selected=[p for p in ORDER if p in requested];collection_error=None
    try:snapshot=collect()
    except Exception as exc:
        collection_error=type(exc).__name__;snapshot=dict(supported=False,findings=[],mode='read_only')
    results=[]
    for number,profile in enumerate(selected,1):
        if on_progress:on_progress('started',number,profile,None)
        try:result=evaluator(profile,snapshot)
        except Exception as exc:
            result=dict(profile=profile,title=TITLES[profile],status='error',requirements=[],summary={},alerts=[alert('PROFILE_ERROR','Falha '+type(exc).__name__+'; perfil não concluído. Próximo perfil continuará.','error')],certified=False,compliance_score=None)
        if collection_error:result['alerts'].append(alert('COLLECTION_ERROR','Coleta local falhou: '+collection_error+'. Nenhum sucesso presumido.','error'))
        results.append(result)
        if on_progress:on_progress('finished',number,profile,result['status'])
    raw=json.dumps(snapshot,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    return dict(schema='sg.compliance.sequence.v1',created=datetime.now(timezone.utc).isoformat(),order=selected,profiles=results,alerts=[dict(profile=p['profile'],**a) for p in results for a in p['alerts']],observation_sha256=hashlib.sha256(raw).hexdigest(),observation_snapshot=snapshot,mode='read_only',external_transmission=False,system_mutations=0,certified=False,compliance_score=None,status='completed_with_alerts',scope='Local partial review, not full benchmark execution, independent attestation, signed Agent evidence or native persistence/rollback acceptance')
