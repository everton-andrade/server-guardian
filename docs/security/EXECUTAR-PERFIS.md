# Revisar CIS, STIG, NIST, PCI e ISO sem parar nos bloqueios

Este bloco acrescenta **avaliação parcial e inventário**, não implementação integral dos perfis. Nenhum comando novo aplica hardening. O fluxo de aplicação Guardian e suas autorizações, identidades, persistência e recuperação permanecem os existentes.

## Um comando

Na pasta do projeto, usando o Python com as dependências já instaladas:

```bash
python3 guardian-profiles.py run --output "$HOME/guardian-perfis-01"
```

A sequência é fixa: CIS Level 2 Server → DISA STIG → NIST High → PCI DSS → ISO/IEC 27001 → ISO/IEC 27002. O programa informa início/fim de cada perfil e alerta sobre pendências. Uma falha de perfil não impede o seguinte; uma falha da coleta fica explícita em todos os perfis. A coleta local é reutilizada uma vez por execução. Não envia dados, instala pacotes, inicia VMs ou serviços, faz reboot, chama IA ou scans pagos.

Abra `relatorio.html`. O resultado para máquinas está em `resultado.json`; alertas ficam também em `alertas.json`; `RESUMO.md` é a síntese humana e `tarefas.json` é um rascunho para distribuir pendências entre responsáveis. Preencher o rascunho não concede conformidade, nem autoriza uma alteração. Guarde os resultados fora do Git: podem conter observações da máquina.

Use uma pasta nova em cada rodada. Código de saída **2** significa sequência concluída com alertas/pendências (inclusive erro de perfil); **1** significa falha do comando/entradas/saída; **0** fica reservado a uma execução sem alertas. As implementações atuais sempre apresentam cobertura incompleta, portanto o resultado esperado é 2. Não confunda esse código com o significado dos códigos de saída do OpenSCAP, que não está sendo invocado.

Para selecionar um subconjunto, ainda na ordem canônica:

```bash
python3 guardian-profiles.py run --profile cis-l2 --profile nist-high --output "$HOME/guardian-perfis-02"
python3 guardian-profiles.py scope
```

`python3 -m companies.audit profiles ...` é uma rota equivalente. `inventory ID` imprime o inventário de um perfil; não executa uma avaliação.

## Escopo real por perfil

| Perfil | Implementado nesta entrega | Limitação/alerta |
|---|---|---|
| CIS Debian 13 L2 Server | 343 itens importados do ComplianceAsCode 0.1.83, incluindo herança L1; quatro vínculos verificados com observações sysctl já existentes | Conteúdo comunitário baseado no benchmark v1.0.0; página CIS lista v1.1.0. Não executa scanner nem comprova os demais itens |
| DISA STIG | Pendência explícita de seleção do benchmark, versão, CPE e checklist | Não foi confirmado benchmark aplicável ao Debian 13 nas fontes consultadas. Não usar Ubuntu/RHEL como substituto, nem concluir que não existe |
| NIST High | 370 controles da seleção oficial OSCAL, incluindo IDs, títulos e parâmetros presentes no catálogo | Inventário e apoio local não implantam requisitos organizacionais, todas as partes dos controles ou parâmetros definidos pela organização |
| PCI DSS 4.0.1 | 12 grupos de tarefas de revisão e vínculos temáticos com observações locais | Não contém todos os sub-requisitos; faltam CDE, dados/fluxos, terceiros, aplicabilidade e avaliação completa |
| ISO/IEC 27001:2022 | Tarefas de revisão das seções 4–10 do SGSI | Não implementa todo o SGSI, Anexo A, emendas, auditoria ou certificação |
| ISO/IEC 27002:2022 | Quatro grupos de tarefas: organizacional, pessoas, físico e tecnológico | Não reproduz nem verifica individualmente os 93 controles; usar texto licenciado e escopo/declaração de aplicabilidade |

As tarefas PCI/ISO são resumos próprios Guardian, não reprodução dos textos normativos nem checklist oficial. A referência a PCI 4.0.1 é a edição selecionada no projeto, não uma afirmação de revisão integral de todas as suas publicações. NIST SP 800-53 reúne os controles e SP 800-53B trata das baselines: a seleção High importada é a fornecida pelo NIST no OSCAL. O pacote observado tem metadado de versão 5.2.0 e título referindo revisão 5.1.1; esses valores foram preservados, sem declarar que são uma nova revisão normativa criada pelo Guardian.

CIS Workstation é outro perfil. Esta entrega é **Server**, inclusive quando o comando é iniciado em um desktop. Selecionar Server não homologa o Debian GUI nem autoriza remover seus serviços gráficos.

## Resultados não são conformidade

- **Não avaliado:** falta evidência, observação desconhecida, requisito não implementado ou ambiente fora do escopo.
- **Observação parcial:** algum indício local foi coletado; não encerra o requisito.
- **Observação requer atenção:** o coletor encontrou algo que precisa de análise; não equivale à reprovação formal de todo o requisito.
- **Bloqueado:** benchmark/escopo necessário não confirmado.
- **Erro:** falha do perfil; é registrado e a sequência continua.

Nenhum requisito recebe aprovação automática; não há percentual de conformidade ou certificação. Listener local não comprova exposição; SSH configurado não comprova MFA nem segunda sessão; presença de regra/serviço não comprova eficácia. Valor sysctl não comprova configuração persistente, reboot ou rollback. O hash do snapshot é apenas uma impressão local, não assinatura/evidência do Agent.

A execução aqui ocorre em **container Debian 13**. Não representa uma máquina cliente nem homologa kernel próprio, boot, desktop, rede física ou restauração. Nenhuma remediação/reboot foi executado: não há novo rollback nativo a declarar aprovado.

## Como fechar os alertas

1. CIS: obter a edição autorizada v1.1.0, revisar diferenças com o inventário v1.0.0 e qualificar datastream/scanner Debian 13 e regras; não executar remediação em lote no host desconhecido.
2. STIG: confirmar benchmark aplicável e escopo antes de importar checklist. Se não houver, manter pendência ou escolher outra referência explicitamente, sem inventar equivalência.
3. NIST: definir sistema/fronteiras, parâmetros organizacionais, responsáveis e evidências dos controles/partes; verificar efetividade com método apropriado.
4. PCI: delimitar CDE e terceiros; avaliar sub-requisitos da edição selecionada e evidências com responsável competente.
5. ISO: usar texto normativo licenciado, considerar emendas, estabelecer escopo/risco/SoA, implantar processos e revisar evidências. Certificação depende de avaliação própria.

Só promover uma regra ao catálogo executável depois de implementar seu contrato, aplicabilidade, impacto, backup, verificação, rollback e ensaios de persistência. O modo Reforçado do assistente de escolhas **continua bloqueado**: o inventário parcial não valida uma política de aplicação CIS completa. Acesso/PAM/firewall, disco, DNSSEC e sistemas de produção não foram alterados.

## Fontes e manutenção

Fontes consultadas em 10/12/2026: página CIS Debian Linux; catálogo público DISA; OSCAL oficial NIST; página PCI DSS; página ISO 27001. A origem e hashes estão em `companies/audit/sectors/compliance/data/sources.json`. O arquivo fonte ComplianceAsCode foi conferido contra SHA-512 publicado e sua licença BSD está junto aos dados. Os inventários extraídos registram versão e proveniência; as páginas públicas, o arquivo de distribuição e o OSCAL bruto ficaram fora do código.

As consultas não obtiveram todos os textos normativos licenciados. A ausência de resultado numa consulta não comprova ausência no projeto/ecossistema. Atualizar o inventário exige rever a versão e testes; o programa normal não baixa fontes automaticamente nem recebe comandos de benchmark arbitrários.

```bash
python3 guardian-test.py --battery compliance --output "$HOME/guardian-testes-perfis-01"
```

Essa bateria curta inclui os guards de segurança existentes. A regressão completa é exigida antes de distribuir uma nova versão. Scanners, auditorias nativas e rollback real são qualificações diferentes dessa bateria local.
