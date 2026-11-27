# Rocky: política de senhas independente

Este bloco é um **experimento de laboratório**, separado de firewall e SSH. O alvo é Rocky Linux 10.3, perfil authselect `local`, SELinux Enforcing e política criptográfica DEFAULT. O relatório da entrega registra os ensaios concluídos. Ele permanece bloqueado para execução pelo catálogo de produção.

## Experiência do usuário

A política exige pelo menos **15 caracteres e quatro classes**: maiúsculas, minúsculas, números e símbolos. Inclui conferência de dicionário e limites de repetição/sequência. Vale para novas criações e trocas, inclusive quando feitas pelo root; rotinas de troca automática precisam gerar senhas compatíveis. Recomende um gerenciador de senhas ao operador.

Senhas existentes e seus prazos de validade permanecem como estavam. Este bloco não ativa bloqueio por tentativas, não muda os métodos de login SSH e não altera o perfil authselect. O efeito esperado é uma mensagem de recusa do PAM ao tentar definir uma senha fora da política, seguida de nova tentativa com uma senha adequada.

## Contrato de alteração

O único arquivo criado é `/etc/security/pwquality.conf.d/99-server-guardian-rocky.conf`. O executor confirma `authselect check`, o perfil `local` e a presença de `pam_pwquality.so` nos arquivos gerados. Preserva os links e arquivos do PAM/authselect.

Políticas existentes para os parâmetros gerenciados, opções explícitas de `pam_pwquality`, perfis customizados/SSSD/AD e destinos inesperados exigem revisão. Uma política mais rígida existente não é reduzida automaticamente. O novo arquivo recebe o contexto completo padrão do SELinux antes de ficar visível; a criação atômica recusa um arquivo que apareça depois do plano.

O journal é privado, gravado com o helper compartilhado existente, antes da alteração. A verificação compara conteúdo, permissões, propriedade e atributos, além do estado dos arquivos de origem. Alteração externa bloqueia aplicação/repetição/verificação/rollback conforme a fase, preservando o arquivo para revisão. Uma interrupção depois da criação pode ser recuperada usando o journal preparado. O rollback remove apenas o arquivo gerenciado e confirma a preservação do estado observado.

## Operar no laboratório

Use uma VM descartável com console e checkpoint recuperável. Execute a partir do código extraído completo; a biblioteca Python `cryptography` já é dependência do Guardian e também é necessária ao helper de contexto existente.

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_trial --lab plan
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_trial --lab apply
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_trial --lab verify
```

Reinicie a VM e repita `verify` por uma nova sessão SSH. Para recuperar:

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_trial --lab rollback
```

Reinicie novamente e confirme:

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_trial --lab verify-restored
```

Uma recusa por alteração externa precisa de revisão do conteúdo e do journal; não remova o journal nem sobrescreva a configuração para forçar sucesso. Uma nova rodada após restauração usa uma VM/checkpoint preparado, preservando o journal anterior como evidência.

## Testar o PAM real

O auxiliar abaixo cria a conta temporária `sg-password-trial`, sem login interativo, e recusa uma conta já existente. Ele usa o comando `passwd` em um terminal como root e como usuário sem privilégios, com segredos gerados em memória, sem colocá-los na linha de comando ou no relatório. É exclusivo de laboratório; não o use com contas de clientes.

Antes de aplicar a política:

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_acceptance --lab baseline
```

Depois de aplicar e depois do primeiro reboot:

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_acceptance --lab enforced
```

Depois do rollback e depois do segundo reboot:

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_acceptance --lab restored
```

Ao final:

```sh
sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab.rocky_password_acceptance --lab cleanup
```

A [rodada nativa](RESULTADOS-ROCKY.md) exercitou os dois tipos de troca antes e depois do reboot, junto com a aplicação sintética. O teste confere recusa abaixo do novo mínimo, preservação da senha na recusa, aceitação de senha adequada e retorno ao comportamento original. Confere também a preservação das credenciais das outras contas e os bytes das bases de contas após remover o usuário temporário. Exporta resultados, nunca senhas ou hashes de senha. Isso não testa todos os serviços PAM, login interativo, contas corporativas, aplicações reais ou conformidade CIS completa.

## Integração futura

`guardian-blocos.py` continua mostrando `senhas` como experimental, com impacto direto no usuário. A contribuição validada em VM ainda precisa do contrato de uma família de arquivos no executor autorizado, planejamento por alvo, recibos e integração da interface. Este experimento não cria uma autorização alternativa ao broker.

Faillock, expiração/migração de senhas existentes, domínios corporativos e firewalld ficam em blocos próprios. As regras do firewall e a configuração de DNS permanecem preservadas neste ensaio.
