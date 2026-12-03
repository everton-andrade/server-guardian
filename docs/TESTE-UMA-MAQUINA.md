# Caminho 2 — primeiro teste na sua própria máquina

[Voltar à escolha](../README.md#escolha-como-você-quer-testar)

Serve para **Debian 13 com ou sem interface gráfica** e **Ubuntu 24.04**. Não exige Vagrant, outra máquina, conta em serviço externo ou configuração SSH.

Neste caminho, a identidade do Controller e o broker ficam no próprio computador. O primeiro teste não instala um Agent SSH nem configura uma frota. Ele usa os comandos locais assinados que já existem no produto.

**Objetivo:** diagnosticar → revisar um ajuste → aplicar → reiniciar → conferir → restaurar. O ajuste escolhido restringe a exposição de endereços do kernel (`SG-03-KPTR`). Ele pode limitar depuração do kernel e ferramentas de profiling. Revise esse impacto antes de aprovar. Este roteiro não verifica todas as aplicações ou bancos do computador.

## 1. Conseguir o primeiro resultado, sem alterar o sistema

No gerenciador de arquivos, abra a pasta extraída do código e escolha **Abrir no terminal**. Se a entrega contiver outro `server-guardian.zip`, extraia-o primeiro e abra a pasta interna `server-guardian`.

Digite `bash` para usar o mesmo tipo de terminal dos exemplos, inclusive se seu terminal normal usar Fish. Depois copie este bloco:

```bash
bash
```

Agora, na pasta do código:

```bash
pwd
ls guardian.py hardening/install.sh
python3 guardian.py
```

**Você deve ver:** a distribuição, o kernel e uma lista de parâmetros com valor observado e referência. O cabeçalho diz **somente leitura**. Esta etapa não aplica hardening. Os demais valores de referência mostrados pelo diagnóstico não são instruções para aplicar tudo; este roteiro altera somente `SG-03-KPTR`.

**Se não aparecer:** use a seção [Se algo der errado](#se-algo-der-errado). Não avance enquanto `guardian.py` não puder ser encontrado.

## 2. Instalar o componente local

Esta parte exige uma conta administrativa com `sudo`. Sua senha não aparece enquanto é digitada. Se sua conta não estiver autorizada, peça a instalação a um administrador; não é necessário trocar para root nem mudar permissões do programa.

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-cryptography
sudo bash hardening/install.sh
/opt/server-guardian-hardlinks/sg-controls catalog
```

**Você deve ver:** a instalação termina sem erro e o catálogo lista os cinco controles, incluindo `SG-03-KPTR`. A instalação do código ainda não aplica esse ajuste.

Se você já instalou outra revisão, conserve seus dados e sua identidade. O instalador mantém o estado existente. Se o broker já estiver inscrito para outro Controller, a etapa seguinte vai recusar a troca; nesse caso, pare e use a identidade original com acompanhamento técnico.

## 3. Preparar sua pasta privada e conferir a autorização

Continue no mesmo terminal, **como seu usuário normal**. O bloco conserva uma identidade já existente nessa pasta; não gera outra sobre ela.

```bash
umask 077
SG_TESTE="$HOME/.local/state/server-guardian/primeiro-teste"
mkdir -p "$SG_TESTE"
printf '%s\n' "$PWD" > "$SG_TESTE/pasta-do-codigo.txt"
if [ -f "$SG_TESTE/controller/identity.json" ]; then
  printf '%s\n' 'Identidade existente conservada.'
else
  /opt/server-guardian-hardlinks/sg-hardlinks init "$SG_TESTE/controller"
fi
sudo /opt/server-guardian-hardlinks/sg-controls enroll "$SG_TESTE/controller/identity.json" > "$SG_TESTE/servidor.json.tmp" && mv "$SG_TESTE/servidor.json.tmp" "$SG_TESTE/servidor.json"
```

**Você deve ver:** a criação ou conservação da identidade e nenhuma mensagem de erro na inscrição. Guarde essa pasta: ela contém sua identidade privada e os dados do teste. Não envie `private.key` a ninguém.

**Pare se houver conflito de identidade.** Não apague `/var/lib/server-guardian-hardlinks`, chaves ou journals para tentar contornar a recusa.

## 4. Ler o valor atual e preparar a revisão

Use este bloco apenas uma vez para iniciar o teste. Ele recusa sobrescrever uma transação anterior. Se fechar o terminal, recupere as variáveis da etapa 6 e retome a etapa em que parou. A verificação de persistência da etapa 6 só serve depois de aplicar e reiniciar.

```bash
python3 - <<'PY'
from pathlib import Path
from uuid import uuid4
p = Path.home() / '.local/state/server-guardian/primeiro-teste/transacao.txt'
with p.open('x') as f:
    f.write(str(uuid4()) + '\n')
print('Identificador do teste guardado.')
PY
```

Se aparecer `FileExistsError`, você já iniciou esse teste: **pare aqui e retome o existente**, em vez de copiar o próximo bloco para um teste novo.

```bash
SG_TX=$(cat "$SG_TESTE/transacao.txt")
SG_LEITURA=$(printf '%064d' 0)
sudo -v
/opt/server-guardian-hardlinks/sg-controls run status SG-03-KPTR "$SG_TX" --state "$SG_TESTE/controller" --pin "$SG_TESTE/servidor.json" --plan-hash "$SG_LEITURA" > "$SG_TESTE/antes.json.tmp" && mv "$SG_TESTE/antes.json.tmp" "$SG_TESTE/antes.json"
/opt/server-guardian-hardlinks/sg-controls verify "$SG_TESTE/antes.json" --pin "$SG_TESTE/servidor.json" --controller "$SG_TESTE/controller/identity.json" > "$SG_TESTE/leitura-verificada.json"
```

A leitura e sua assinatura precisam ser válidas antes de continuar. O valor de leitura acima não é uma aprovação de alteração.

Prepare a explicação legível do ajuste:

```bash
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.local/state/server-guardian/primeiro-teste'
r = json.loads((p / 'antes.json').read_text())['result']
v = r['value_after']
if type(v) is not int:
    raise SystemExit('Valor não disponível. Pare e guarde o recibo antes.json.')
(p / 'valor-inicial.txt').write_text(str(v) + '\n')
texto = ('PRIMEIRO TESTE LOCAL\n'
         'Controle: restringir exposição de endereços do kernel (SG-03-KPTR).\n'
         f'Valor atual: {v}. Valor proposto: 2.\n'
         'Impacto: pode limitar depuração do kernel e profiling.\n'
         'A configuração é persistente e exige conferência após reiniciar.\n'
         'A restauração deve usar a mesma transação guardada nesta pasta.\n')
(p / 'revisao.txt').write_text(texto)
print(texto)
if v == 2:
    print('JÁ CONFORME: encerre aqui. Não reduza a proteção para provocar um teste.')
else:
    print('Leia o impacto antes de decidir aplicar na etapa 5.')
PY
sha256sum "$SG_TESTE/revisao.txt" | cut -d ' ' -f 1 > "$SG_TESTE/revisao.sha256"
```

**Se o valor já for 2:** a consulta local funcionou e encontrou o ajuste conforme. Guarde `antes.json` e `revisao.txt`; não siga para aplicação e rollback desta transação sem alteração.

**Se o valor for diferente:** confira `revisao.txt`. A identificação dessa revisão será vinculada à autorização assinada. É uma intenção local de um controle, não um plano de grupo nem uma verificação de todas as suas aplicações.

## 5. Aplicar somente depois de revisar

Faça esta etapa apenas se o ajuste for necessário e seu impacto for aceitável. **Não coloque `sudo` antes de todo o comando `run`**: sua identidade deve ser usada pelo seu usuário normal. `sudo -v` autoriza o acesso administrativo local; o broker continua verificando assinatura e autorização.

```bash
SG_HASH=$(cat "$SG_TESTE/revisao.sha256")
SG_ANTES=$(cat "$SG_TESTE/valor-inicial.txt")
sudo -v
/opt/server-guardian-hardlinks/sg-controls run apply SG-03-KPTR "$SG_TX" --state "$SG_TESTE/controller" --pin "$SG_TESTE/servidor.json" --plan-hash "$SG_HASH" --expected "$SG_ANTES" --confirm > "$SG_TESTE/aplicar.json.tmp" && mv "$SG_TESTE/aplicar.json.tmp" "$SG_TESTE/aplicar.json"
/opt/server-guardian-hardlinks/sg-controls verify "$SG_TESTE/aplicar.json" --pin "$SG_TESTE/servidor.json" --controller "$SG_TESTE/controller/identity.json" > "$SG_TESTE/aplicacao-verificada.json"
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.local/state/server-guardian/primeiro-teste'
r = json.loads((p / 'aplicar.json').read_text())['result']
print('Valor observado após aplicar:', r['value_after'])
print('A aplicação ainda precisa da conferência após reinicialização.')
PY
```

**Você deve ver:** valor observado `2`, recibo verificado e nenhum erro de conflito. Se houver erro, não reinicie por obrigação deste roteiro nem repita a aplicação cegamente; consulte a mensagem e a ajuda abaixo. Um código de saída zero desta chamada individual não comprova persistência após reboot.

Salve seus trabalhos e reinicie **esta máquina** quando estiver pronto:

```bash
sudo systemctl reboot
```

## 6. Voltar depois do reboot e conferir

Abra novamente o terminal e entre no Bash. Este bloco também recupera as variáveis se você fechou o terminal; os dados ficam na pasta privada, fora do código.

```bash
bash
```

```bash
SG_TESTE="$HOME/.local/state/server-guardian/primeiro-teste"
SG_TX=$(cat "$SG_TESTE/transacao.txt")
SG_HASH=$(cat "$SG_TESTE/revisao.sha256")
SG_ANTES=$(cat "$SG_TESTE/valor-inicial.txt")
SG_CODIGO=$(cat "$SG_TESTE/pasta-do-codigo.txt")
sudo -v
/opt/server-guardian-hardlinks/sg-controls run status SG-03-KPTR "$SG_TX" --state "$SG_TESTE/controller" --pin "$SG_TESTE/servidor.json" --plan-hash "$SG_HASH" --expected "$SG_ANTES" > "$SG_TESTE/depois-do-reboot.json.tmp" && mv "$SG_TESTE/depois-do-reboot.json.tmp" "$SG_TESTE/depois-do-reboot.json"
/opt/server-guardian-hardlinks/sg-controls verify "$SG_TESTE/depois-do-reboot.json" --pin "$SG_TESTE/servidor.json" --controller "$SG_TESTE/controller/identity.json" > "$SG_TESTE/persistencia-verificada.json"
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.local/state/server-guardian/primeiro-teste'
r = json.loads((p / 'depois-do-reboot.json').read_text())['result']
print('Valor atual:', r['value_after'])
if r.get('persistence', {}).get('verified_after_reboot') is not True:
    raise SystemExit('PENDENTE: a persistência não foi confirmada. Guarde os recibos e pare para revisão.')
print('PASSOU: persistência confirmada após reiniciar.')
PY
python3 "$SG_CODIGO/guardian.py" | tee "$SG_TESTE/diagnostico.txt"
```

**Você deve ver:** `PASSOU: persistência confirmada após reiniciar`. Além desse resultado, confira se suas aplicações continuam funcionando. Se houver pendência, divergência ou erro de assinatura, não apresente a aplicação como concluída.

## 7. Testar a restauração do mesmo ajuste

O rollback usa o identificador e o backup da mesma transação. Depois de outro boot, ele pode restaurar a configuração e solicitar mais uma reinicialização, sem escrever às cegas um valor antigo no kernel.

```bash
sudo -v
/opt/server-guardian-hardlinks/sg-controls run rollback SG-03-KPTR "$SG_TX" --state "$SG_TESTE/controller" --pin "$SG_TESTE/servidor.json" --plan-hash "$SG_HASH" --expected "$SG_ANTES" --confirm > "$SG_TESTE/rollback.json.tmp" && mv "$SG_TESTE/rollback.json.tmp" "$SG_TESTE/rollback.json"
/opt/server-guardian-hardlinks/sg-controls verify "$SG_TESTE/rollback.json" --pin "$SG_TESTE/servidor.json" --controller "$SG_TESTE/controller/identity.json" > "$SG_TESTE/rollback-verificado.json"
```

Se a recuperação falhar ou indicar intervenção manual, pare. Se a configuração foi restaurada e pede reboot, salve seu trabalho e reinicie. Após retornar, repita **apenas as variáveis do bloco de retomada da etapa 6**, e então:

```bash
sudo -v
/opt/server-guardian-hardlinks/sg-controls run status SG-03-KPTR "$SG_TX" --state "$SG_TESTE/controller" --pin "$SG_TESTE/servidor.json" --plan-hash "$SG_HASH" --expected "$SG_ANTES" > "$SG_TESTE/restauracao.json.tmp" && mv "$SG_TESTE/restauracao.json.tmp" "$SG_TESTE/restauracao.json"
/opt/server-guardian-hardlinks/sg-controls verify "$SG_TESTE/restauracao.json" --pin "$SG_TESTE/servidor.json" --controller "$SG_TESTE/controller/identity.json" > "$SG_TESTE/restauracao-verificada.json"
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.local/state/server-guardian/primeiro-teste'
r = json.loads((p / 'restauracao.json').read_text())['result']
if r['phase'] != 'restored' or r.get('persistence', {}).get('restoration_verified_after_reboot') is not True:
    raise SystemExit('PENDENTE: restauração não confirmada após reboot. Guarde os arquivos e peça revisão.')
print('PASSOU: configuração anterior restaurada e conferida após reiniciar.')
PY
```

Se o valor inicial existia somente em memória e não reaparece após reboot, a restauração pode exigir revisão. Não use um comando `sysctl` manual para fazer o teste parecer aprovado.

## Onde estão os resultados?

Na sua pasta pessoal, abra `.local/state/server-guardian/primeiro-teste`. No gerenciador de arquivos, `Ctrl+H` mostra pastas ocultas.

- `revisao.txt`: o ajuste que você revisou.
- `diagnostico.txt`: diagnóstico legível do kernel.
- `antes.json`, `aplicar.json`, `depois-do-reboot.json`, `rollback.json` e `restauracao.json`: recibos para verificação e diagnóstico.
- `controller/`: identidade privada; não compartilhe seu conteúdo.

A pasta contém material privado. Para pedir ajuda, envie a mensagem de erro, a versão do sistema e os recibos necessários; nunca envie `private.key`, senhas ou a pasta completa de identidade. O [painel e os relatórios HTML de grupos](TESTE-VARIAS-MAQUINAS.md) fazem parte do caminho de Controller/Agents.

## Se algo der errado

| Mensagem ou situação | O que fazer |
|---|---|
| `can't open file guardian.py` / arquivo não encontrado | Você está fora da raiz do código. Abra a pasta que contém `guardian.py` e `hardening`. |
| `command not found: python3` | Instale `python3` com um administrador e repita somente o diagnóstico. |
| Erro de sintaxe ao copiar variáveis | Entre em `bash` antes dos blocos. Não copie o símbolo do prompt. |
| Senha não aparece no `sudo` | É normal. Digite a senha da sua conta e pressione Enter. |
| Conta sem autorização `sudo` | Peça a etapa administrativa ao responsável. Não use uma senha encontrada na documentação. |
| `FileExistsError` ao criar a transação | Já existe um teste. Recupere as variáveis e retome a etapa em que parou. A etapa 6 só verifica persistência depois de aplicar e reiniciar. Não substitua seu identificador. |
| Conflito de Controller, pin ou assinatura | Pare e preserve as identidades e os arquivos. Não aceite uma identidade diferente automaticamente. |
| `Resource owned by another transaction` | Existe outra manutenção responsável pelo recurso. Não apague o journal nem force nova aplicação; revise a operação anterior. |
| Divergência de valor, arquivo ou configuração | Guarde o recibo e revise o conflito. Não sobrescreva a configuração externa para avançar. |
| Pendência de reboot | Reinicie quando indicado e faça nova verificação. Pendência não significa sucesso. |
| Programa local funciona, mas não aparece um painel | Este primeiro caminho é por terminal. O painel exige preparar Controller, grupos e login no caminho 3. |

As operações privilegiadas, assinaturas, proteção contra replay e recuperação continuam sendo as do executor existente. Este guia reorganiza o primeiro uso; não representa uma nova homologação nativa em seu computador nem uma medição de pontuação Lynis.
