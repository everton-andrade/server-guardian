# OpenSCAP no laboratório Ubuntu

Este bloco avalia e endurece uma cópia isolada do controller Ubuntu 24.04. O scanner é OpenSCAP 1.3.9 e o conteúdo é ComplianceAsCode 0.1.82, perfil `xccdf_org.ssgproject.content_profile_cis_level1_server`. O perfil referencia CIS Ubuntu 24.04 v1.0.0, de 2024-08-26. Não é execução do Canonical USG, certificação CIS ou avaliação da versão mais recente do benchmark.

## Escopo dos executores

Os quatro arquivos `lab/scap_*_trial.py` são ferramentas experimentais de mantenedor. Exigem root e `--lab`, guardam recuperação em diretórios privados `/var/lib/sg-scap-*` e não entram no catálogo de execução privilegiada do produto. A instalação normal não aplica estes blocos. Não os execute em uma máquina cliente: a qualificação atual usa a topologia NAT do laboratório, seus serviços e sua identidade SSH previamente confiável.

| Arquivo | Contrato e recursos |
|---|---|
| scap_block_trial.py | apply/verify/rollback; sysctl fora dos recursos do broker, módulos de filesystem não usados, journald, sudo, SSH, umask/timeout e /dev/shm. Recusa baseline de montagem incompatível com sua recuperação. |
| scap_access_block_trial.py | apply/verify/rollback/verify-restored; nftables, criptografia SSH via configuração do OpenSSH, pwquality, cron/at. Exige firewall inicialmente vazio e rota NAT qualificada. |
| scap_log_modes_trial.py | apply/verify/rollback; remove permissões para outros em logs regulares elegíveis; não altera conteúdo, dono ou grupo. Recusa rotação, symlink, ACL ou metadados divergentes. |
| scap_service_shell_trial.py | apply/verify/rollback; restringe shell de login de postgres, preservando UID/GID, diretório e propriedade dos dados. |

Os quatro executores compartilham private_journal.py para gravação atômica e privada do journal. O primeiro também compartilha utilitários de arquivos com o de acesso; copie as dependências para a mesma pasta ao ensaiar. Instale previamente as dependências do Ubuntu e valide a sintaxe antes de qualquer aplicação. A ordem ensaiada foi base, acesso, permissões de logs e shell de serviço. Não houve alteração da criptografia, autorização Ed25519, replay, assinaturas ou broker existentes.

## Procedimento de ensaio

1. Desligar a base mais avançada, criar overlay/checkpoint privado e impedir execução simultânea das duas identidades clonadas. Conservar imagem-base e chave SSH fora do repositório.
2. Obter o conteúdo na [release oficial](https://github.com/ComplianceAsCode/content/releases/tag/v0.1.82), conferir SHA512 publicado e extrair `ssg-ubuntu2404-ds.xml`. Registrar SHA256 do datastream, versão do scanner e perfil. Não executar automaticamente scripts de remediação do datastream.
3. Executar o mesmo perfil antes/depois, sem tailoring para esconder falhas:

```bash
sudo oscap xccdf eval \
  --profile xccdf_org.ssgproject.content_profile_cis_level1_server \
  --results avaliacao.xml --report avaliacao.html \
  ssg-ubuntu2404-ds.xml
```

O código 2 significa avaliação com não conformidades. Conservar erro/unknown como resultado próprio; nunca converter em aprovação. Arquivos XML/HTML podem revelar usuários, caminhos e rede: mantenha-os privados.

4. Antes de cada bloco, criar checkpoint recuperável e comprovar SSH, API, SQL e leitura/escrita de referência. Preparar recuperação temporizada por systemd e acesso ao console. Iniciar aplicação de firewall em unidade destacada, com resultado e código de saída em arquivos root privados. Confirmar em NOVA conexão SSH; só cancelar a recuperação após verificações funcionais. Não cancelar timer em `finally` se aplicação ou verificação falhou.
5. Reiniciar; executar `verify` e aceitação da aplicação. Executar `rollback`, reiniciar e conferir arquivos, metadados, serviços e regras anteriores, além da aplicação. O bloco de acesso usa `verify-restored` nessa etapa. Reaplicar e repetir o reboot/verificação antes de promover a nova base.
6. Reavaliar com o mesmo datastream/perfil, registrar transições por regra e erros. Preservar o estado final endurecido e a base anterior separadamente.

Não há comando único seguro para aplicar estes quatro experimentos em um servidor desconhecido. O firewall permite SSH somente da origem NAT 10.0.2.2, não publica a API para outras máquinas e possui saída restrita. Precisará de parâmetros de rede e qualificação por workload antes de distribuição. A política cron/at e as limitações de shell também precisam de revisão para serviços de clientes.

## Limites da recuperação

Rollback de configuração restaura somente recursos do bloco e recusa mudanças externas. O bloco de firewall não desinstala nftables; o rollback integral de pacote foi exercitado separadamente por restauração da VM. Permissões de logs não são uma política completa de rotação: logs futuros precisam de configuração própria. Restaurar checkpoint de VM reverte também dados e identidade; o ensaio isolado não autoriza descartar transações de clientes.

O PostgreSQL continuou respondendo SELECT, dump de esquema e operações da API com shell nologin. Isso não comprova scripts administrativos externos; usar comandos explícitos com `sudo -u postgres` em vez de login interativo dessa conta.

Os resultados consolidados e as pendências por regra estão em RESULTADOS-OPENSCAP.md e no JSON correspondente. A importação pelo `guardian-usg.py` preserva proveniência `imported_unverified` e `usg_version=not_used`; o importador não concede homologação automaticamente.
