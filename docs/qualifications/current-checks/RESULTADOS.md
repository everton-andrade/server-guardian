# Validação — baterias e VMs Debian 13 (dev.15)

**Baterias implementadas e ciclo pós-reboot concluído em duas instâncias limpas.** Perfis CIS/STIG/NIST/PCI/ISO continuam parciais; os testes não concedem conformidade ou certificação.

## Resultados

| Ambiente | Rápida | Blocos | Intensa | Reboot |
|---|---:|---|---|---|
| Host de desenvolvimento | 68 aprovados | 55 / 45 / 379 / 37 aprovados | 2.084 aprovados, 3 ignorados | Host não reiniciado |
| Debian 13 CLI, após reboot | 68 aprovados | 55 / 45 / 379 / 37 aprovados | 2.085 aprovados, 2 ignorados | Novo UUID de boot confirmado |
| Debian 13 GUI Xfce, antes e após reboot | 68 aprovados em cada fase | 55 / 45 / 379 / 37 em cada fase | 2.085 aprovados, 2 ignorados em cada fase | Novo UUID; sessão gráfica recuperada |

Nenhuma falha/erro nas execuções finais acima. Os números dos blocos incluem guards repetidos: não somar como testes distintos. A diferença de um teste do host para as VMs vem da integração procfs, que estava condicionada à propriedade root do parâmetro; ela executou nas VMs. As duas exclusões restantes são módulos da API de referência que precisam de dependências/contexto PostgreSQL próprios. Esses testes de banco não foram homologados nesta rodada.

Antes do reboot da CLI, a primeira suíte completa encontrou 1 falha e 9 erros de preparação, com 2.075 aprovados. A causa eram duas fixtures criando pastas graváveis pelo grupo sob umask 0002. Corrigidas para declarar0755, passaram 44 casos afetados/guards; depois do reboot, a suíte completa passou integralmente no escopo disponível. Não apresentar aquela primeira execução como aprovada nem relaxar o guard que recusou a pasta insegura.

## Correções e entrega

- Novo `guardian-verify.py`: quick; blocks sequenciais standards/compliance/audit/persistence; intense usa a suíte completa, um caso por vez, sem xdist/fail-fast. Cada bloco conserva resumo, JUnit e logs. Falha de um bloco não oculta os demais e mantém resultado final de falha/inconclusivo.
- Baterias explícitas e coleta de fingerprint funcionam também no ZIP sem Git. O fingerprint usa bytes atuais e inventário validado do manifesto, não presume autenticidade ou autorização. Teste verifica mudança de bytes e recusa caminho fora da fonte.
- Teste de empacotamento preserva verificação Git no checkout e verifica imutabilidade do manifesto/ausência de Git em exportações.
- Dependências de teste centralizadas em `docs/lab/requirements-validation.txt`; `rich` foi necessário para coletar testes de terminal na bancada limpa.
- Fixtures de migração e ponte SaaS declaram diretório seguro; as recusas contra pastas inseguras, backup, rollback, assinaturas e replay permanecem.
- Na preparação da GUI, instalar kernel genérico não alterou automaticamente o kernel escolhido pelo GRUB. Foi corrigida a seleção **apenas na VM descartável**, e o segundo reboot manteve o kernel genérico com sessão real.
- Conferência visual espera janela/título do documento, não uma janela auxiliar GTK de 10x10. Relatório HTML local foi inspecionado no NetSurf após o reboot, mostrando os 13 alertas e cobertura parcial. A captura inicial precoce não foi usada como prova de relatório renderizado.

## VMs e evidência real

Duas instâncias independentes foram criadas sobre a mesma imagem oficial limpa verificada, com discos incrementais e novas identidades SSH/machine-id. A imagem-base foi novamente conferida por checksum e permaneceu inalterada. Isso é provisionamento novo a partir de imagem cloud, não reutilização do estado endurecido de outra VM nem instalação manual por ISO.

A CLI usa kernel cloud; a GUI usa kernel genérico, Xfce/X11/LightDM. Foram observados processos de sessão/gerenciador/painel, display acessível, desktop visível e relatório no navegador. Autologin é fixture exclusiva do laboratório descartável; não foi aplicado a clientes ou incluído como política de segurança do produto.

Os reboots foram feitos dentro das VMs, com retorno por SSH de host key confiável e UUID de boot diferente. Os testes executaram a fonte em virtualenv; não representam nova instalação completa de broker, controle privilegiado real, rollback de hardening, banco PostgreSQL, restauração de cliente, GNOME, áudio, impressão, câmera ou hardware físico. Testes de kernel/SSH/boot que usam fixtures continuam sendo testes com fixtures, mesmo executados dentro de uma VM.

O Guardian não aplicou controles novos de hardening nesta rodada. Pacotes, desktop e seleção de kernel foram mudanças de preparação da bancada. Não confundir reboot do programa com persistência/rollback de uma remediação não executada. Normas organizacionais e seus controles manuais continuam pendentes; os 13 alertas de perfis foram preservados.

## Integridade e espaço

As 181 cápsulas seladas e73 portas entre empresas foram preservadas. Fingerprints de código nas execuções finais pós-reboot de host/VMs correspondem. Resultados anteriores à correção das fixtures ficam identificados como anteriores, sem equipará-los à fonte final. A identidade runtime observada na GUI corresponde à fonte atual. Isso não é atestado independente ou nova assinatura de autorização.

CLI compactada com comparação dos dados virtuais:686.518.272 → 335.388.672 bytes alocados, sem diferença no conteúdo. Também foram removidas somente extrações/ZIPs temporários duplicados, preservando versões de entrega e evidências. As VMs ficam fora do Git e do pacote de fonte; a execução normal dos testes não cria VM ou reinicia o PC.

Sem commit/push, envio de mensagem, serviço de scan/IA pago ou cobrança. A bancada pode ser reutilizada, evitando criar/instalar outra VM em cada alteração. Sem KVM, as suítes intensas em TCG levam vários minutos; use quick durante mudanças pequenas e intense para fechamento.

## Usar

Leia [baterias e preparação](../../lab/BATERIAS-E-REBOOT.md). Com o virtualenv de testes ativo:

```bash
python3 guardian-verify.py --tier quick --output "$HOME/guardian-quick-01"
python3 guardian-verify.py --tier blocks --output "$HOME/guardian-blocks-01"
python3 guardian-verify.py --tier intense --output "$HOME/guardian-intense-01"
```

Cada saída precisa ser uma pasta nova fora do código. `tiers.json` agrega resultados; os subdiretórios conservam os registros completos. As evidências anteriores continuam vinculadas aos próprios runtimes, sem promoção automática a esta qualificação.

Runtime SHA-256: `181fe354cff684a1586c49123d6b2a8829785ead438b22cec75821ee858c3027`.

`native-validation.json` contém o resumo estruturado de escopo, testes, base e reboots. `summary.json`, `junit.xml`, `pytest.log` são a suíte final do host; não atribuir esses registros às VMs. Registros privados originais de VM/SSH/discos não são incorporados ao repositório.
