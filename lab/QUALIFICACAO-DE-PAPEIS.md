# Homologação de papéis em VMs descartáveis

O ensaio mede o efeito dos controles publicados em `sg-controls catalog` na máquina cliente e verifica se o serviço volta a funcionar depois de reiniciar e desfazer as alterações. Cada manifesto `lab.json` deve apontar para uma única VM descartável de Labs com SSH em loopback, chave de host fixada, usuário `tester` e sudo de laboratório. O roteiro usa Debian 13 com XFCE, Ubuntu Server 24.04 e Ubuntu 24.04 com o metapacote ubuntu-desktop-minimal e GDM.

Para preparar a sessão GNOME em uma VM Ubuntu cloud descartável de nome `sg-ubuntu-desktop`, execute `sh lab/fixtures/ubuntu-desktop-qualification.sh` **dentro da VM**, como usuário de laboratório. O script instala pacotes oficiais e habilita o login automático de teste.

## Ciclo do sistema

Execute na raiz do repositório em uma bancada com as dependências do projeto e a VM iniciada. O terceiro argumento identifica o relatório a gravar. Substitua os caminhos para seus manifestos privados.

```sh
export PYTHONPATH=lab:tools:sg-module00-controller-agent-v0.1
python3 lab/role_cycle.py /caminho/ubuntu-server/lab.json ubuntu-server servidor.json
python3 lab/role_receipts.py /caminho/ubuntu-server/lab.json recibos-servidor.zip
```

Use `debian-desktop` ou `ubuntu-desktop` para as estações e mantenha uma sessão gráfica do usuário de teste aberta. O ciclo instala o hardening do commit HEAD, cria uma API local com 100 registros fictícios e verifica os cinco controles. Para cada valor divergente aplica o controle, confere o recibo assinado, reinicia, relê o estado, executa rollback e reinicia de novo. A exportação verifica as assinaturas dentro da VM e compara os recibos com o catálogo e com o valor original de cada controle.

O ensaio reserva a porta local 18766 e os diretórios de teste do usuário. Use um overlay novo a cada execução. Com sessão gráfica configurada, a prova de navegador exige uma janela com o título exclusivo do arquivo aberto. XFCE usa NetSurf. GNOME usa Epiphany, Xorg e o chaveiro de sessão. Para repetir apenas uma medição gráfica ou de energia, execute:

```sh
python3 lab/role_desktop.py /caminho/ubuntu-desktop/lab.json desktop.json
python3 lab/role_suspend.py /caminho/ubuntu-desktop/lab.json energia.json
```

## Controller e Agent em máquinas diferentes

Com a árvore de código instalada pelo ciclo nas duas VMs e as dependências Python de sg00 disponíveis ao usuário de teste, execute:

```sh
python3 lab/role_agent_pair.py /caminho/ubuntu-server/lab.json /caminho/debian-desktop/lab.json 20533 agent.json
```

O Controller assina o pedido dentro do Ubuntu Server. Um túnel SSH no laboratório resolve o isolamento de rede entre VMs QEMU. O Agent aceita a chave de transporte exclusivamente para o comando de auditoria. O Controller fixa a chave de host e valida a assinatura da resposta. O relatório público registra o resultado. As identidades privadas permanecem nas máquinas.

O teste da API usa HTTP local e SQLite. O teste de suspensão exige que o monitor QEMU observe o estado suspenso e que o sistema volte com o mesmo identificador de inicialização. Uma sessão automática em VM comprova que o desktop iniciou. Login interativo, periféricos e suspensão em hardware físico exigem evidências próprias.

## Espera de rede e chaveiro persistente no Ubuntu

Quando a base cloud passa a usar NetworkManager como parte da instalação do desktop, a imagem pode conservar uma espera do serviço de rede anterior. O primeiro boot do ensaio registrou 120 segundos de espera por uma interface já atribuída ao NetworkManager. O adaptador opcional `lab/fixtures/ubuntu-desktop-network-wait.sh` verifica o timeout no journal, a propriedade da interface, a rota e o serviço substituto antes de remover a espera antiga na VM de laboratório. O comando de reversão na VM é `sudo systemctl enable systemd-networkd-wait-online.service`.

O ensaio adicional `lab/role_gdm_login.py` usa uma conta nova sem sudo, o teclado da VM e a tela real de login. Ele precisa do Tesseract no host e de uma tela de login em inglês. A medição exige abrir o chaveiro com a sessão autenticada, reiniciar a VM, entrar novamente, ler o mesmo registro fictício e apagá-lo. A senha temporária fica fora dos relatórios.
