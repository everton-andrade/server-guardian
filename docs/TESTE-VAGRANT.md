# Caminho 1 — laboratório com Vagrant

[Voltar à escolha](../README.md#escolha-como-você-quer-testar) · [Ir direto ao teste local](TESTE-UMA-MAQUINA.md)

Este caminho cria uma VM de laboratório. **Você não precisa dele para testar no Debian que já está instalado.**

## Onde executar

Os primeiros comandos são executados no **computador que hospeda a VM**, na raiz extraída do projeto. O Vagrantfile incluído usa **libvirt** e uma box Ubuntu **22.04** fixada na versão `4.3.12`. Ele não configura VirtualBox automaticamente nem instala uma interface gráfica.

É necessário ter Vagrant, o provedor libvirt, OpenSSH e Python 3 com suporte a `venv`. Os pacotes exatos do provedor dependem do sistema do computador hospedeiro. Antes de continuar, confira:

```bash
vagrant --version
vagrant plugin list
virsh --connect qemu:///system list --all
python3 --version
```

**Resultado esperado:** os comandos de versão funcionam, o plugin `vagrant-libvirt` aparece e o libvirt pode ser consultado. Se não conseguir consultar o libvirt, resolva a instalação/permissões do provedor antes de iniciar o projeto. Não é um erro de hardening.

## Criar e conferir

Use uma pasta nova, separada de qualquer laboratório anterior. Na raiz do código:

```bash
bash lab.sh up
```

**Resultado esperado:** o Vagrant cria a VM, os provisionadores conferem DNSSEC/DoT e o bootstrap termina com uma auditoria assinada. O fluxo recusa substituir silenciosamente identidades ou chaves de host.

Para repetir a auditoria e conferir a reinicialização da VM:

```bash
bash lab.sh audit
vagrant reload --no-provision
bash lab.sh audit
```

O bootstrap antigo prepara DNS e auditoria; não aplica automaticamente o catálogo atual de hardening. Para testar um ajuste **dentro da VM**:

```bash
vagrant ssh
cd /vagrant
```

A partir daí, siga o [teste local](TESTE-UMA-MAQUINA.md), executando suas etapas **dentro dessa VM**. Esse teste usa uma identidade local para o broker e não deve ser confundido com a auditoria Controller–Agent feita no host.

## Parar sem apagar os dados

Saia da sessão da VM e, no computador hospedeiro:

```bash
vagrant halt
```

Para voltar, use `vagrant up` na mesma pasta. Não execute `vagrant destroy` para resolver um erro: ele apaga a VM e sua identidade. O laboratório usa uma conta administrativa Vagrant e é destinado a testes descartáveis.

Se a preparação de DNS informar recuperação pendente, use o console e a [referência de recuperação](VAGRANT-REFERENCIA.md#network-recovery-in-the-vm). Não remova verificações DNSSEC para conseguir avançar.

A referência do bootstrap está [aqui](VAGRANT-REFERENCIA.md). Este update de documentação não representa uma nova execução do Vagrant neste ambiente.
