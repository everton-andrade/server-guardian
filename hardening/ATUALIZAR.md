# Instalação e atualização local transacional

O instalador novo gerencia código e ambientes Python do Controller e do Agent, separadamente do estado. Ele não instala nem altera SSH, sudoers, resolver DNSSEC, banco da aplicação ou o broker privilegiado. A instalação do broker continua em hardening/install.sh. O cadastro de confiança segue OPERACAO.md/FROTA.md.

O ZIP gerado por package.sh inclui release-manifest.json, com hashes de todos os arquivos. Isso detecta divergência do conteúdo, não prova autoria: verifique o ZIP com artifact_sign.py e uma chave pública obtida por canal confiável quando houver distribuição assinada. A chave privada de release permanece fora do pacote.

No Controller ou na conta dedicada ao transporte do Agent, descompacte o pacote e execute:

```bash
python3 guardian-install.py --prefix "$HOME/.local/share/guardian-controller" install --source "$PWD" --role controller
python3 guardian-install.py --prefix "$HOME/.local/share/guardian-agent" install --source "$PWD" --role agent
```

Use somente a linha correspondente ao papel instalado. Requer Linux, Python >=3.10 com venv, pelo menos 512 MiB livres e acesso ao PyPI. O instalador verifica os arquivos e as permissões do prefixo, cria um ambiente isolado, instala as dependências e executa verificações de importação/CLI antes de ativar. --wheelhouse permite instalação offline com wheels compatíveis, incluindo build dependencies. Não aceita migração de papel no mesmo prefixo. Execuções concorrentes são bloqueadas.

Aponte o comando SSH previamente autorizado para `PREFIX/current/venv/bin/python -m sg00.agent --state CAMINHO_PRIVADO_DO_ESTADO`. Não acrescente privilégios administrativos à conta para esse fim. Confira as identidades antes do enrollment. A inicialização explícita usa o módulo existente:

```bash
PREFIX/current/venv/bin/python -m sg00.provision controller-init --state CAMINHO_PRIVADO_DO_CONTROLLER
PREFIX/current/venv/bin/python -m sg00.provision agent-init --state CAMINHO_PRIVADO_DO_AGENT --controller-public IDENTIDADE_PUBLICA_VERIFICADA.json
```

São comandos para máquinas/papéis diferentes. O estado do Agent, identidades, replay e evidências deve ficar fora de current/releases. Não inicialize novamente uma identidade existente. Execute o fluxo guardian-ops.py com o Python em current/venv e o código em current/src. A conferência de SSH e autorização no broker continua explícita.

## Atualizar e recuperar

Verifique a origem da nova distribuição, descompacte em outro diretório e repita install com o mesmo prefixo e papel. O código anterior fica disponível e o estado externo permanece intacto. Uma repetição da mesma distribuição é idempotente. Não são aplicadas migrações do banco nem rollback automático de dados.

```bash
python3 guardian-install.py --prefix PREFIX diagnosticar
python3 guardian-install.py --prefix PREFIX status
python3 guardian-install.py --prefix PREFIX recover
python3 guardian-install.py --prefix PREFIX rollback
```

recover desfaz uma ativação interrompida usando o journal persistente; rollback ativa o código anterior depois de conferir o mesmo contrato de estado e executar seu health check. Atualizações pendentes precisam de recover antes de outra troca. Uma instalação sem versão anterior não oferece rollback, mas uma ativação inicial interrompida pode ser removida. Releases incompletas não são ativadas.

O contrato inicial é sg00-state-v1. A igualdade desse identificador é uma declaração de compatibilidade, não prova de compatibilidade de migrações futuras. Mudanças de schema exigem revisão e ensaios próprios; não altere o identificador apenas para contornar uma recusa. Não faça limpeza de versões antigas até concluir a validação operacional. O instalador não coordena processos Agent já em execução: programe janela sem operações e confirme a auditoria assinada depois da troca.

Os testes de filesystem e de instalação em diretórios novos não equivalem a homologação de uma imagem Ubuntu/Debian recém-instalada. A aceitação completa com reboot, hardening e instalação inicial em cada sistema permanece uma etapa distinta, documentada conforme os ensaios efetivamente executados.

Ensaio reproduzível local: `python3 lab/install_local_acceptance.py --source /pacote/descompactado/server-guardian --output /diretorio/novo/de/ensaio`. Exige internet para preparar os ambientes. Não executa hardening nem SSH.
