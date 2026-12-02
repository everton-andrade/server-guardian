Este programa nunca foi testado em ambiente real e desconheço as consequências que podem surgir.

O objetivo é criar um programa capaz de endurecer um sistema operacional automaticamente e é voltado para usuários que não querem configurar manualmente a segurança de seu próprio PC ou servidor.

O projeto ainda está em fase de implementação e não deve ser utilizado para fins pessoais ou profissionais.

# Server Guardian

**Atualização de 02/12/2026:** Debian 13 com GNOME e Debian 13 CLI concluídos nos respectivos escopos testados. Consulte [versões disponíveis por sistema](docs/VERSOES-DISPONIVEIS.md), [instalação Debian CLI](docs/DEBIAN-CLI-TESTADO.md), [como abrir o painel](docs/DEBIAN-GUI-TESTADO.md) e a [pré-release para download](https://github.com/everton-andrade/server-guardian/releases/tag/piloto-20261202-base-unificada). Debian e Ubuntu compartilham o código; a homologação completa desta base no Ubuntu permanece pendente.


A fila ativa tem quatro perfis, nesta ordem: **Debian 13 com GNOME, Debian 13 CLI, Ubuntu Server 24.04 LTS e Ubuntu Desktop 24.04 LTS**. Todos usarão a [mesma base de código congelada](docs/BASE-UNIFICADA.md); a situação de validação é registrada separadamente por perfil.

Comece pelo [guia de testes](TESTAR.md). A [homologação histórica do catálogo 1.2.0](docs/RESULTADOS-HOMOLOGACAO-1.2.0.md) cobre cinco controles e não representa validação do pacote atual inteiro nos quatro perfis ativos. A base é destinada ao piloto acompanhado.

Para Debian 13, consulte o [guia de adaptação e instalação](docs/DEBIAN.md). Diagnóstico local: `python3 guardian-platform.py`.

Central de eventos no Debian pelo terminal: [consultas, filtros e confirmação autenticada](docs/CENTRAL-DE-EVENTOS-CLI.md).

Central de eventos no Debian com interface gráfica: [ativação, painel e desativação](docs/CENTRAL-DE-EVENTOS.md). Usa o canal assinado existente para observar eventos e orientar a revisão humana. Não aplica bloqueios automáticos.

Fora da fila ativa, o histórico do Rocky Linux 10.3 mantém testes nativos dos dois papéis, cinco controles sysctl, grupos, reboot e rollback. Veja o [relatório da rodada](docs/RESULTADOS-ROCKY.md), o [guia Rocky](docs/ROCKY.md) e a [matriz reproduzível de testes](docs/ROCKY-TESTES.md). A pendência de recibos 1.2.0 foi resolvida pela rodada completa de homologação do catálogo. Senhas e outros blocos adicionais permanecem experimentais.

Para o teste com participantes, comece pelo [piloto assistido](PILOTO.md).

Comece pelo [primeiro ciclo funcional](INICIO-RAPIDO.md).

Escolha os blocos com `python3 guardian-blocos.py listar`. Veja [impactos, seleção e execução](docs/BLOCOS.md).

Persistência e verificação após reboot dos controles: [guia operacional](hardening/PERSISTENCIA.md).

Inventário e diagnóstico local: `python3 guardian.py`. Distribuição: [GitHub Actions e Releases](hardening/GITHUB.md).

O executor declarativo de sysctl, o lote com piloto e a recuperação local estão no [guia de controles](hardening/CONTROLES.md). Para contribuir com hardening, use o [modelo de contribuição](controls/CONTRIBUTING.md).

Para criar um controle desta família, use `python3 tools/contribute_control.py new --help`. A contribuição contém metadados e justificativa; aplicação, autorização, backup e rollback ficam no executor comum. A manutenção do núcleo e a contribuição de um controle são revisões separadas. O guia explica testes isolados, conflitos de recurso, versionamento e medição real do Lynis.

O [caso de contribuição externa](hardening/CONTRIBUICOES.md) registra as dificuldades encontradas, os conflitos e os limites da medição.

Para testar cada controle a partir de uma VM nova, consulte a [qualificação independente](lab/INDEPENDENCIA.md): base imutável, persistência após reboot, recuperação, verificações de aplicação e grupos. O guia distingue evidências de laboratório, testes locais e controles experimentais ainda bloqueados.

API de referência sem cadastro: [instalação, contratos e testes de aplicação](lab/reference_api/README.md). Inclui PostgreSQL, pagamentos simulados e relatórios HTML/JSON.

Avaliação real do controller Ubuntu com OpenSCAP: [resultados e pendências](docs/RESULTADOS-OPENSCAP.md), [escopo dos blocos experimentais](docs/OPENSCAP-LAB.md).

## Laboratório Vagrant v0.3

Para instalar o controle de hardlinks no Debian ou Ubuntu Server, consulte [Instalação, execução e rollback](hardening/INSTALAR.md).

The original Vagrant bootstrap combines the validated **v0.2 DNSSEC/DoT bootstrap**
and the **module 00 read-only Controller–Agent proof of concept**. The instructions
in this section describe that bootstrap. Current hardening is installed separately
through `hardening/install.sh` and uses the approved declarative catalog described above.

## Requirements on the Linux host

- Vagrant with the libvirt provider, OpenSSH, Python 3 with `venv`, and network
  access to install the Python dependencies.
- Use a new directory for this bundle, separate from the v0.2 working VM.
- The lab is **not suitable for production**: it uses the existing `vagrant`
  SSH account rather than a restricted Agent principal/forced SSH command.

## Automated clean deployment

From the **host**, in the extracted bundle directory:

```bash
chmod +x lab.sh
./lab.sh up
```

This command performs:

1. `vagrant up` (DNSSEC/DoT bootstrap, dependency installation and validation).
2. Installs the Python Agent in `/home/vagrant/.sg00-venv` (fourth provisioner).
3. Initializes a **persistent controller identity outside the shared folder**:
   `~/.local/state/sg00-controller-lab-v03/`.
4. Syncs **only the Controller public identity** to the Agent through Vagrant rsync.
5. Initializes an Agent identity in
   `/home/vagrant/.local/state/server-guardian-agent/`, refusing to overwrite
   existing identities or enroll a different Controller.
6. Retrieves the VM's public SSH host key over Vagrant's established bootstrap
   SSH session and pins it to the local `bootstrap/known_hosts` file.
7. Executes one read-only signed inventory request and validates the signed reply.

**No private key should be written inside `/vagrant` or a Git repository.**
Controller private keys remain on the host and Agent private keys remain inside
its local unshared home directory. Do not commit the local `bootstrap/` folder;
it contains public identity and host-key trust state specific to your lab.

## Existing Vagrant VM

To deploy onto an already running *v0.3* lab without recreating its VM:

```bash
./lab.sh provision
```

The command ends with a new signed audit over SSH. The VM's network
provisioner commits its snapshot after local DNSSEC and DoT checks. The
Controller-side audit verifies connectivity separately.

If the VM has already been provisioned and only Controller enrollment remains:

```bash
./lab.sh bootstrap
./lab.sh audit
```

## Repeatability checks

```bash
./lab.sh audit
./lab.sh audit
vagrant reload --no-provision
./lab.sh audit
```

Each audit creates a new signed request with a fresh nonce. The Agent's SQLite
anti-replay registry remains on its persistent disk across restart. The tests
in `sg-module00-controller-agent-v0.1/tests` include rejection cases.

To compare an unchanged source tree and a candidate without starting a VM,
run the following with Python from an environment containing the Module 00
dependencies:

```bash
python tests/check_upgrade.py /path/to/original /path/to/candidate
```

The check creates temporary state with the original code, verifies signed
audits across versions, checks replay protection and evidence continuity, and
recovers an interrupted fixture transaction. The Vagrant and SSH acceptance
checks run separately.

### Network recovery in the VM

If provisioning reports a pending network recovery and SSH is unavailable,
open the VM console. Inspect the snapshot shown by the provisioner. To retry
restoring that snapshot, run the following inside the VM as root:

```bash
/var/lib/server-guardian-vagrant-v02/rollback.sh /path/to/reported/snapshot
```

The rollback reports success after applying the restored configuration locally
and checking the resolver service and default route. Confirm SSH separately
from the Controller before resuming work.

Local code checks (host):

```bash
bash -n lab.sh provisioning/04-agent.sh
ruby -c Vagrantfile
cd sg-module00-controller-agent-v0.1
PYTHONPATH=. python3 -m pytest -q tests
```

## Security and recovery restrictions

- **Bootstrap trust limitation:** The first SSH host-key enrollment relies on
  Vagrant's local bootstrap SSH channel. It is *not* independently authenticated
  for use over an untrusted network. For production, host key enrollment must
  be independently verified. No `ssh-keyscan` auto-trust is used.
- SSH commands run only the fixed read-only Agent entrypoint; request handling
  accepts only the `audit` operation, with the `general` profile and no arguments.
  Nonetheless, `vagrant` SSH itself has broader powers; do not describe this
  demo as containing arbitrary SSH sessions.
- Existing Controller/Agent identities or SSH host keys are **never silently
  replaced**. If enrollment fails, review the mismatch instead of deleting
  keys or state folders. Destroying a lab VM intentionally destroys its Agent
  identity; a fresh VM needs a fresh lab directory or explicit authorized
  re-enrollment.
- Re-running `./lab.sh bootstrap` does not replace a matching identity. It may
  reinstall host Python dependencies; package versions are constrained but
  **not locked with hashes**, therefore this is a lab proof of concept only.
- To avoid losing the already working v0.2 machine, run this in a **separate
  directory**. Do not run `vagrant destroy` in the original lab.
- All v0.2 network changes are **lab-specific**. The actual Server Guardian
  Agent never autonomously changes customer DNS or network settings.

## Files

- `Vagrantfile`: DNS and Agent provisioner sequence.
- `provisioning/01-network.sh`, `02-dependencies.sh`, `03-validation.sh`:
  unchanged v0.2 base provisioning.
- `provisioning/04-agent.sh`: install Agent Python runtime under `vagrant`.
- `sg-module00-controller-agent-v0.1/`: isolated Module 00 implementation.
- `tools/lab.py`: host-side enrollment, trust pinning and execution.
- `lab.sh`: convenient single-command entry point.

## Status

Shell/Ruby/Python syntax has been checked and 12 Module 00 unit tests passed in
this construction environment. Full `vagrant up` and live SSH integration have
**not** been run here and must be checked on the user's host.

Acompanhamento da frota e exportação de manutenção: [guia de operação](hardening/FROTA.md).

Controles declarativos, contribuição e recuperação local: [guia](hardening/CONTROLES.md). Estado das 14 etapas: [entrega estrutural](hardening/ESTRUTURA-14.md).

Piloto de contexto para IA e explicações determinísticas: [guia gerado](docs/generated/PILOTO.md). Execute `python3 guardian-dev.py --help`.

Fluxo operacional integrado: [instalação, aprovação e recuperação](hardening/OPERACAO.md).

Testes com saída compacta e seleção conservadora: [experimento e comandos](intelligence/TESTES-COMPACTOS.md).

Instalação versionada e recuperação de atualização: [guia](hardening/ATUALIZAR.md).

Preparação/importação USG sem alterar o SO: `python3 guardian-usg.py preparar`. Consulte [limites e fluxo offline](docs/USG-INTEGRACAO.md).
