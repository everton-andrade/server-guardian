# Testes rápidos, por blocos e intensos

Prepare uma vez um ambiente de desenvolvimento/testes. No Debian, instale previamente `python3-venv` e `git` pelo gerenciador de pacotes: Git é usado por fixtures de teste da suíte completa, mas não é obrigatório para rodar uma bateria explícita de um ZIP. Na pasta do projeto:

```bash
python3 -m venv "$HOME/guardian-test-venv"
"$HOME/guardian-test-venv/bin/pip" install -r docs/lab/requirements-validation.txt
```

Use o Python desse ambiente nos comandos seguintes (ou ative-o com `source "$HOME/guardian-test-venv/bin/activate"`). A lista inclui `rich`, necessário aos testes da interface de terminal. A preparação pode baixar pacotes; a execução normal das baterias não instala dependências automaticamente.

Use o Python que tem as dependências de teste do projeto instaladas. Os comandos abaixo não criam VM, não instalam pacotes nem reiniciam o computador. As saídas devem ficar em pastas novas fora do código.

```bash
python3 guardian-verify.py --tier quick --output "$HOME/guardian-quick-01"
python3 guardian-verify.py --tier blocks --output "$HOME/guardian-blocks-01"
python3 guardian-verify.py --tier intense --output "$HOME/guardian-intense-01"
```

- **quick:** contratos de escolha/perfis, runner e guards existentes. Use durante uma alteração pequena.
- **blocks:** standards → compliance → audit → persistence. Cada bloco termina e registra seu resumo antes do seguinte. Uma falha não esconde resultados dos demais; o resultado final indica falha/inconclusivo.
- **intense:** suíte completa existente; pytest executa um teste por vez, sem paralelismo e sem parar na primeira falha. Não abre um novo processo para cada teste, economizando inicialização. Use para fechar um bloco/release.

`tiers.json` agrega os resultados; cada subpasta conserva o `summary.json`, JUnit e logs completos do runner existente. Testes ignorados continuam explícitos. Bateria de software nunca declara reboot, aplicação de hardening ou rollback nativo aprovados.

## Máquinas limpas e reboot real

A bancada desta rodada cria duas instâncias independentes a partir da imagem oficial Debian 13 verificada: CLI e GUI. Discos incrementais compartilham somente a imagem-base limpa, não o estado modificado de outra máquina. Cada instância recebe identidade SSH e seed próprios, fora do Git. Não compartilhar chaves ou colocar discos no pacote do produto.

Infraestrutura reutilizada: `lab/fresh_install_acceptance.py:prepare_vm`, `lab/manage.py:Lab`, `lab/guest_reboot.py:reboot_guest`. O manifesto de bancada registra imagem, checksum, disco e acesso privado. Não usar as receitas experimentais Ubuntu arquivadas para criar uma suposta qualificação Debian.

Procedimento de mantenedor:

1. Verificar imagem/cache, checksum, espaço e ausência de uso simultâneo do mesmo disco; criar workspace privado com a receita existente. Preparar dependências de teste e uma cópia da fonte atual, sem estado privado do host.
2. CLI primeiro: rodar quick e blocks; analisar falhas e corrigir; registrar ID do boot, versão/runtime e resultados.
3. Reiniciar **somente a VM selecionada**, com `reboot_guest`; exigir novo UUID de boot e retorno do SSH confiável. Repetir as mesmas baterias em pastas novas.
4. GUI depois: instalar desktop e kernel/drivers adequados na segunda VM limpa; confirmar display manager, sessão gráfica e serviços de usuário; repetir o mesmo ciclo de teste/reboot.
5. Executar a suíte intensa sequencial de fechamento, registrando seu ambiente. Resultados do host não são apresentados como testes dentro da VM. Se dependências/recursos impedirem um teste, registrar bloqueio; nunca convertê-lo em aprovação.
6. Para mudanças privilegiadas, acrescentar aplicação/verificação/rollback pelo broker e reboot de recuperação conforme os ensaios existentes; os testes de leitura/perfis não aplicam controles por conta própria.

Reboot sem aplicação de controle comprova continuidade do programa após reiniciar; não comprova persistência de uma remediação que não foi executada. Um desktop instalado e serviço ativo também não substituem um teste de login/sessão; a evidência final precisa declarar o que foi observado.

As VMs novas e logs privados ficam fora do Git. A disponibilidade de KVM, memória, disco e rede afeta a duração; em TCG os boots/instalações são mais lentos. Nunca reiniciar o host de trabalho para simular o reboot de uma VM.

## Cuidados confirmados na bancada dev.15

A GUI desta rodada é Xfce/X11 com LightDM, não GNOME. Ao partir de uma imagem cloud, instalar `linux-image-amd64` pode manter o kernel cloud como primeira opção no GRUB. Confira o kernel efetivamente iniciado e a sessão gráfica; uma correção de seleção de kernel é preparação específica da VM, não uma configuração a aplicar automaticamente a clientes. O autologin usado para automatizar a sessão pertence apenas ao laboratório descartável e não é política do produto.

Fixtures que esperam diretórios protegidos devem declarar permissões explicitamente, sem depender do umask do operador. A bancada usa umask 0002 e confirmou a recusa correta de pastas graváveis pelo grupo; as fixtures corrigidas criam `sysctl.d` com 0755, preservando o guard.

A suíte mínima não prepara PostgreSQL nem o contexto de integração da API de referência. Coleções opcionais ignoradas permanecem explícitas e exigem [a bancada própria da API](../../lab/reference_api/README.md). Não transformar uma exclusão em aprovação de API/banco.

Para evidência visual, espere a janela real do documento com seu título e confira a captura. Um processo de navegador ou uma janela auxiliar de inicialização não prova que o relatório foi desenhado. Reboot real deve continuar sendo registrado separadamente da execução de testes que simulam boot ou kernel.

Para medir uma VM Debian desde a imagem limpa, com base fictícia, API, detecção por replay, aplicação por recibos e dois reboots, use o [protocolo comparativo](ensaio-debian13/PROTOCOLO.md).
