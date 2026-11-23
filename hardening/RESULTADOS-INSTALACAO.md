# Instalação e atualização — resultados parciais de 20/11/2026

Registro histórico: a matriz posterior com VMs novas está em [RESULTADOS-INSTALACAO-COMPLETA.md](RESULTADOS-INSTALACAO-COMPLETA.md).

Implementado: instalador local transacional para Controller e Agent, ambientes Python por release, verificação de manifest, diagnóstico básico, ativação atômica, journal de troca, recover e rollback de código com verificação de contrato. A assinatura de distribuição continua usando artifact_sign.py, já existente; hashes locais não autenticam a origem.

Regressão: 1.417 testes aprovados, dois conjuntos não executados. Cinco testes novos cobrem interrupção de ativação, primeira instalação interrompida, preservação de arquivo de identidade, rollback/contrato incompatível, alteração de papel, atualização pendente e rejeição de divergência de conteúdo/caminho.

Ensaio real local: instalação em diretórios novos dos dois papéis, criação explícita de identidades novas, autorização do Controller no Agent pelo provisionamento existente, auditoria assinada com evidência verificada, atualização dos dois papéis para artefato B, comparação byte a byte dos hashes de todos os arquivos de estado, nova auditoria, rollback e terceira auditoria. Todos passaram. O artefato B difere na documentação, mantendo o código do protocolo e o contrato de estado: o ensaio não comprova uma migração de schema nem compatibilidade de futuras mudanças de código.

Não houve simulação de transporte SSH nesse ensaio: Controller e Agent se comunicaram por subprocesso local usando os protocolos existentes. As falhas de ativação foram exercitadas em testes de filesystem, não por queda de energia real.

Ainda pendente para concluir o bloco integral: instalação numa imagem limpa de cada Ubuntu/Debian suportado, cadastro SSH de primeira confiança pelo novo caminho, atualização durante uma operação real, e ciclo instalar/cadastrar/auditar/aplicar/reboot/recuperar/atualizar/verificar na mesma rodada. As homologações anteriores de hardening e API não são apresentadas como execução desses novos cenários.

O instalador não altera o broker, DNSSEC, identidades existentes, bancos de clientes ou privilégios SSH. Não foi publicada versão remota, definida chave pública comercial de release nem executada migração de dados. A ativação usa um prefixo exclusivo e mantém estado fora de current/releases. Consulte ATUALIZAR.md antes de executar.
