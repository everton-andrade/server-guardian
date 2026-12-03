# Referência administrativa — preparar Controller e Agents

Use uma VM de teste e mantenha acesso ao console. O Controller roda na máquina do operador; o Agent e o broker ficam na VM. A edição gratuita pode usar várias VMs. O primeiro controle deste roteiro é KPTR. Não é necessário cadastrar serviços externos.

## 1. Preparar o pacote e o Controller

Descompacte o ZIP em um diretório novo. Confira SHA256SUMS; quando uma distribuição assinada estiver disponível, confira também sua assinatura usando a chave pública obtida por canal confiável. O manifest interno detecta alterações, mas não autentica o autor.

```bash
sudo apt-get update
sudo apt-get install -y python3-venv openssh-client
python3 guardian-install.py --prefix "$HOME/.local/share/sg-controller" install --source "$PWD" --role controller
```

Inicialize a identidade apenas na primeira instalação:

```bash
SGC="$HOME/.local/share/sg-controller/current"
SG_ID="$HOME/.local/state/sg-controller"
"$SGC/venv/bin/python" -m sg00.provision controller-init --state "$SG_ID"
```

Guarde private.key somente no Controller. Copie apenas identity.json para a VM, por canal cuja identidade você conferiu.

## 2. Preparar a VM e conferir a primeira confiança

Pelo console da VM, confira a chave de host com `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. Compare essa impressão digital com a chave que será fixada no known_hosts do Controller; ssh-keyscan sozinho não confirma identidade.

Na VM, o administrador instala python3-venv, python3-cryptography e openssh-server, prepara uma conta exclusiva sem sudo amplo e disponibiliza uma cópia pública do código. Instale o Agent nessa conta usando guardian-install.py com `--role agent`, prefixo próprio e o pacote como --source. Inicialize pelo comando existente:

```bash
PREFIX/current/venv/bin/python -m sg00.provision agent-init \
  --state CAMINHO_PRIVADO_DO_AGENT \
  --controller-public IDENTIDADE_PUBLICA_VERIFICADA_DO_CONTROLLER.json
```

Esse comando recusa sobrescrever uma identidade. Devolva ao Controller somente a identidade pública do Agent. O estado deve ficar fora de current/releases. Confira também o pin público do broker depois do enrollment administrativo.

O administrador instala o broker com `sudo bash hardening/install.sh` e faz o enrollment com `sudo /opt/server-guardian-hardlinks/sg-controls enroll IDENTIDADE_PUBLICA_DO_CONTROLLER.json`. Preserve o JSON público retornado; ele é o broker_pin do grupo.

Configure duas chaves de transporte diferentes: uma para auditoria e outra para o broker. Use authorized_keys com restrict e comandos forçados. A entrada de auditoria deve resolver current uma vez, guardar o caminho absoluto da release e executar seu Python com `-m sg00.agent --state CAMINHO_PRIVADO_DO_AGENT`. Isso evita misturar releases durante uma troca. A entrada do broker deve executar somente `sudo -n /opt/server-guardian-hardlinks/sg-controls broker`. O administrador pode autorizar exclusivamente esse comando exato em sudoers; não conceda NOPASSWD:ALL à conta do Agent. Valide a configuração com visudo antes de instalar uma regra. Os detalhes e formatos estão em hardening/FROTA.md e hardening/CONTROLES.md.

O laboratório automatizado usa uma conta administrativa descartável para provisionamento/injeções. Essa facilidade do laboratório não é recomendação para a conta de produção.

## 3. Cadastrar, auditar e aplicar

Prepare um grupo e registro conforme FROTA.md. Um registro vazio pode ser `{"schema_version":1,"targets":[]}`. Depois:

```bash
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" iniciar /CAMINHO/grupo.json
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" cadastrar
```

O cadastro solicita caminhos e confirma uma auditoria assinada. Configure o bloco hardening do group.json privado com o nome cadastrado, broker_pin, controller_state, ssh_config do transporte do broker e known_hosts. A identidade usada em controller_state deve ser a mesma autorizada no broker.

```bash
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" auditar
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" planejar SG-03-KPTR
```

Leia o plano e copie seu plan_hash. Aplicar exige o hash exato:

```bash
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" aplicar --approve HASH_EXATO
```

Pending_reboot e saída 2 indicam pendência, não sucesso final. Reinicie a VM indicada pelo acesso administrativo, depois execute verificar. Em grupo, repita aplicar com o mesmo plano somente após conferir a piloto.

## 4. Recuperar, atualizar e guardar o resultado

```bash
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" recuperar --confirm
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" verificar
"$SGC/venv/bin/python" "$SGC/src/guardian-ops.py" --state "$HOME/.local/state/sg-operacao-01" relatorio
```

Se a recuperação exigir reboot, faça-o antes da verificação final. Abra result.html; result.json é o resumo para automação. Recuperar hardening não restaura bancos da aplicação. Uma nova manutenção usa outro diretório de operação, conservando as mesmas identidades.

Para atualizar, verifique a nova distribuição, extraia em outro diretório e repita guardian-install.py com o mesmo prefixo e papel. Agende a troca sem operação em andamento. Use status/recover/rollback conforme hardening/ATUALIZAR.md; retorno de código não equivale a downgrade de schema. Depois confirme outra auditoria assinada e as verificações da aplicação.

A instalação e a troca de confiança ainda exigem configuração explícita de SSH e do grupo. Este roteiro entrega um fluxo CLI; não há assistente gráfico de instalação automática.
