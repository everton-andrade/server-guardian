# Bloco USG — preparação sem auditoria

23/11/2026. Escopo: Controller Ubuntu24.04 amd64. Não executar usg audit/fix, não alterar SO, não emitir nota/conformidade. Este documento é especificação, não implementação concluída.

Fontes oficiais consultadas:
- https://documentation.ubuntu.com/security/compliance/usg/cis-audit/ — audit cis_level1_server, HTML/XML em /var/lib/usg.
- https://documentation.ubuntu.com/security/compliance/usg/cis-benchmarks/ — perfis Level1/2 Server/Workstation; pacote usg-benchmarks-1.
- https://documentation.ubuntu.com/security/compliance/usg/cis-customize/ — generate-tailoring, variáveis, seleção de regras, audit/fix com tailoring-file.
- https://documentation.ubuntu.com/security/compliance/usg/cis-comply/ — fix altera sistema.

Entregas preparáveis sem executar auditoria:
1. Adaptador USG de descoberta/planejamento, somente com comando permitido, argumentos separados, timeout, lock e identidade do executor. Descoberta na máquina-alvo fica pendente até autorização de coleta.
2. Contrato versionado para fonte, SO, arquitetura, versão USG/benchmark/perfil, tailoring/hash, tempos, exit code, identidade do alvo e hash do XML bruto. Ausência de campo fica desconhecida, nunca presumida.
3. Importador XML/XCCDF com namespaces e identificação explícita da estrutura suportada, rejeitando DTD/entidades, expansão e tamanho excessivo. Preservar resultados originais; estrutura desconhecida gera erro de importação, não conformidade.
4. Fixtures sintéticos rotulados (não saída Canonical): pass/fail/error/unknown/notchecked/notapplicable/notselected/informational/fixed e relatórios incompletos. Validar com arquivo real posterior antes de declarar integração USG qualificada.
5. Armazenamento de XML imutável e comparação de execuções. Comparar somente identidades/perfis/versões/tailoring compatíveis; se diferirem, explicitar mudança de escopo.
6. Relatórios HTML/JSON: separar resultado do scanner, exceção aprovada, progresso e lacuna de evidência. Não inventar score CIS nem converter score Lynis em conformidade.
7. Catálogo semântico próprio por família: SSH, contas/PAM, sudo, permissões, firewall, serviços, logs/auditd, integridade/AppArmor, sysctl, montagens/boot. IDs oficiais e valores só entram a partir do benchmark disponível e verificado; preservar termos de uso.
8. Plano de dependências e conflitos por recurso/chave. Não sobrescrever login.defs inteiro ao recuperar uma chave. Considerar criação/remoção de pacotes, estado/enabled de serviços, ACL/xattrs e edição externa.
9. Contratos de correção por família: aplicabilidade, pré-condição, backup, verificação sintática, aplicação atômica quando possível, pós-condição, recuperação, reboot e testes de aplicação. Executor ainda não suportado fica bloqueado.
10. Preparação de tailoring sem inventar IDs: modelo de decisões e validação; mapear somente ao tailoring gerado por versão instalada. Toda exclusão exige motivo e aparece no relatório; excluir não transforma falha em aprovação.
11. Proteção de acesso: ensaios de sintaxe SSH/PAM/firewall, sessão alternativa, recuperação temporizada, checkpoint próprio e verificação de conexão nova. Snapshot é mecanismo do laboratório, não rollback universal do produto.
12. Jornada humana: preparar, explicar pendências, importar resultado, visualizar plano, aprovar por hash. One-liner futuro inicia fluxo guiado; não concede execução arbitrária nem aplica perfil inteiro silenciosamente.
13. Testes offline de importação, versões incompatíveis, duplicatas, falhas de processo, XML malicioso, plano desatualizado, recursos concorrentes e ausência de segredos. Sem USG/Pro/VM: não marcar auditoria real como aprovada.
14. CI e documentação no GitHub. Reutilizar autorização, assinatura, evidências e broker existentes; parser não recebe root. Marcar preflight, imported_unverified, simulation, qualified_lab e production como escopos distintos.

Portões posteriores obrigatórios: vincular Pro privadamente, confirmar benchmark/perfil real, capturar primeira auditoria somente-leitura, validar parser com XML real, ensaiar correções individualmente em clone, reboot/rollback e aplicação, depois combinação. SSH/PAM/firewall/montagens/boot permanecem bloqueados para execução automática até esses ensaios.

Não reimplementar o mecanismo de hardening do USG. Avaliar sobreposição com os cinco controles mantidos e25 experimentais antes de criar novos controles. Não executar usg fix fora de uma integração privilegiada revisada; aprovação de plano não cria rollback inexistente.
