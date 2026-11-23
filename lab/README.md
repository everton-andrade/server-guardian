# Laboratório reutilizável

O laboratório mantém três discos QEMU, uma chave SSH de transporte, identidades Controller/Agent/broker, dois grupos e journals locais. As VMs usadas nesta conversa são Ubuntu 22.04, Ubuntu 24.04 e Debian 13. O código do Controller roda no host do laboratório. Imagens, chaves privadas, bancos e checkpoints pertencem ao estado privado do laboratório.

Na máquina desta conversa, o manifesto está em /workspace/work/vm/lab.json. Execute os comandos na raiz do projeto usando o ambiente Python de testes que já está instalado.

```bash
python3 lab/manage.py --manifest /workspace/work/vm/lab.json status
python3 lab/manage.py --manifest /workspace/work/vm/lab.json up
python3 lab/manage.py --manifest /workspace/work/vm/lab.json check
python3 lab/manage.py --manifest /workspace/work/vm/lab.json down
```

up reutiliza os discos e aguarda SSH com chaves de host fixadas. Chamadas repetidas reconhecem VMs já abertas. down solicita desligamento normal. Uma falha de inicialização conserva os discos e permite verificar status. Nenhum desses comandos baixa imagens ou recria identidades.

O manifesto contém caminhos absolutos para qemu, qemu_img, firmware, library_path opcional, ssh_key, known_hosts e controller. Cada entrada de vms informa name, image, seed, user, port, group e broker_pin. Os grupos descrevem aplicações (dois Ubuntu) e bancos (Debian). Os arquivos de cadastro reais estão ao lado do manifesto e apontam para as identidades fixadas.

## Testes recorrentes

```bash
export PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1
python3 -m pytest -q --import-mode=importlib
python3 lab/smoke.py --manifest /workspace/work/vm/lab.json
python3 tools/fleet.py collect /workspace/work/vm/aplicacoes.json --journal /workspace/work/vm/frota/journal.sqlite
python3 lab/manage.py --manifest /workspace/work/vm/lab.json down --vm noble
python3 tools/fleet.py collect /workspace/work/vm/aplicacoes.json --journal /workspace/work/vm/frota/journal.sqlite
python3 lab/manage.py --manifest /workspace/work/vm/lab.json up --vm noble
python3 tools/fleet.py retry /workspace/work/vm/aplicacoes.json --journal /workspace/work/vm/frota/journal.sqlite
```

smoke instala a revisão atual do broker nas VMs descartáveis, executa status, apply e rollback com autorizações novas, valida os recibos e confirma a restauração do valor inicial. Cada execução grava evidências numa nova pasta results ao lado do manifesto. Em imagens com hardlinks já protegido, o resultado aplicado é compliant. Os testes pytest incluem interrupções antes e depois da restauração, credenciais, permissões, sessões, CSRF, isolamento e persistência de grupos.

## Checkpoints de discos

Com as VMs desligadas, o comando abaixo cria um checkpoint interno de cada disco. O laboratório desta conversa já possui prepared-20261119.

```bash
python3 lab/manage.py --manifest /workspace/work/vm/lab.json snapshot --checkpoint meu-ponto
python3 lab/manage.py --manifest /workspace/work/vm/lab.json restore --checkpoint meu-ponto --confirm
```

restore substitui o estado do disco selecionado pelo checkpoint. O journal no Controller conserva o histórico e precisa ser reconciliado com a VM restaurada, inclusive quanto a evidências e replay. Use restauração somente no laboratório. A conta tester tem sudo administrativo nas VMs descartáveis para provisionamento e injeção de falhas.

## Retomar em outra sessão ou computador

O reaproveitamento depende da permanência dos arquivos do workspace. Após reinício do ambiente, use status e up. Uma substituição que apague o workspace exige recuperar o estado de um backup. Para levar o laboratório completo a outro computador, copie a pasta privada vm com os discos e as identidades e os diretórios de dependências Python apontados por python_dependencies, ajuste os caminhos do manifesto e dos cadastros e use QEMU instalado pelo gerenciador de pacotes. O ZIP de distribuição contém os comandos e testes. Os discos e segredos continuam na pasta privada do laboratório.

Para atualizar os Agents com a revisão atual e executar a falha de grupo completa:

```bash
python3 lab/sync_agent.py --manifest /workspace/work/vm/lab.json
python3 lab/acceptance.py --manifest /workspace/work/vm/lab.json
```

O manifesto do laboratório preparado também registra audit_controller, python_dependencies e agent_state. python_dependencies aponta para as dependências Python compatíveis com a versão de cada VM. agent_state contém o pin público e, para o primeiro provisionamento do Debian neste laboratório, a identidade de teste já gerada. As identidades de Ubuntu permanecem dentro dos discos. sync_agent compara o pin público após a atualização e recusa identidade diferente.

acceptance confirma auditorias assinadas nos dois grupos, desliga Ubuntu 24.04, confirma que Ubuntu 22.04 conclui sua coleta, religa Ubuntu 24.04 e comprova que retry alcança apenas ela. O teste termina com as VMs ligadas. Use down quando quiser liberar os recursos do laboratório.

## Controles declarativos e recuperação

O laboratório também valida o caminho de contribuição e lote da família sysctl:

```bash
python3 lab/controls_acceptance.py --manifest /workspace/work/vm/lab.json
python3 lab/control_faults.py --manifest /workspace/work/vm/lab.json
```

controls_acceptance percorre o catálogo, altera os parâmetros em VMs descartáveis, valida idempotência, replay, recuperação local e falha da piloto. control_faults injeta interrupção no broker, simula a remoção de uma declaração durante atualização, verifica a exclusão mútua com o executor antigo e testa backup de outro boot. Os scripts restauram os valores iniciais nos cenários de alteração controlada.

Antes de rodar, execute smoke para instalar os arquivos atuais do broker. Os recibos públicos de homologação mantidos no repositório ficam em controls/homologation e podem ser conferidos por tools/validate_homologation.py.

A verificação HTTP do painel está em lab/panel_acceptance.py. Ela usa os usuários sintéticos guardados no diretório privado access e exige o painel em execução. A aplicação HTTP com SQLite pode ser exercitada por lab/application_acceptance.py. Esses testes geram suas evidências em results e reutilizam os mesmos discos e identidades.

Para validar uma contribuição isolada, os scripts controls_acceptance, application_acceptance e control_faults recebem `--control ID`. A aceitação também aceita vários `--control`: homologa cada declaração e exercita a primeira em grupo, incluindo mudança externa após aprovação e falha da piloto. Consulte o [guia de contribuição](../controls/CONTRIBUTING.md).

O script lynis_contribution mede uma declaração ou um conjunto com a mesma fonte e perfil do Lynis, preservando a baseline nativa. Ele exige `--lynis-source CAMINHO` e não deve executar simultaneamente com testes que alterem parâmetros, reiniciem VMs ou configurem serviços. Os arquivos originais e recibos permanecem em results. A reutilização de uma auditoria anterior é explícita e possui verificações de integridade e contexto; não equivale a nova coleta ou à assinatura do auditor pelo broker. O [caso de contribuição](../hardening/CONTRIBUICOES.md) descreve as medidas e os limites.

## Validação persistente 1.1.0

Use deploy_controls.py para instalar o código sem executar hardening. Depois execute persistence_acceptance.py em VMs descartáveis: o script verifica os cinco controles em um par de boots por VM, com baselines explícitas e recibos de aplicação, startup e recuperação. O teste de grupo espera cada reboot antes de avançar. Consulte RESULTADOS-PERSISTENCIA.md e hardening/PERSISTENCIA.md. Não execute esses testes em paralelo sobre as mesmas VMs nem modifique as declarações durante uma rodada.

## Aplicação de referência com PostgreSQL

O [guia da API](reference_api/README.md) descreve instalação nativa, autenticação, ensaios e limites. Após instalar a aplicação em cada VM descartável, o ciclo completo reutiliza os discos e as identidades existentes:

```bash
PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1 python3 lab/api_vm_acceptance.py --manifest /workspace/work/vm/lab.json
```

Esse comando gera dados sintéticos, cria fixtures de sysctl, testa regressão JSON com recuperação da piloto, exercita os cinco controles e avança o grupo de KPTR somente após cada reboot. Depois recupera as configurações, reinicia novamente, verifica dados e novas escritas e ensaia backup lógico em banco separado. Não roda junto com outros testes mutáveis. Uma falha conserva fixtures e recovery.json para diagnóstico; não executar outra rodada por cima de uma recuperação pendente. Os arquivos de headers permanecem no diretório privado reference-api-private, fora dos relatórios públicos.

## Qualificação de instalação inicial

`fresh_install_acceptance.py` baixa imagens oficiais mínimas e cria VMs descartáveis separadas dos discos reutilizáveis. Recebe --artifact (ZIP), --wheelhouse (wheels compatíveis e dependências de build), --base-manifest (caminhos QEMU do laboratório) e --output (diretório novo). Requer rede no host para imagens e repositórios e espaço livre monitorado. Não reutilize um diretório de evidências como aprovação de outra revisão.

As falhas preservam arquivos privados para diagnóstico; antes de outra rodada, desligue apenas a VM desse diretório com manage.py e seu lab.json privado. Os discos de casos aprovados são descartáveis. Exporte somente reports, nunca private. Consulte hardening/RESULTADOS-INSTALACAO-COMPLETA.md para os limites e a matriz executada.
