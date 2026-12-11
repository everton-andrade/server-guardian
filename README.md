# Server Guardian

Confira a segurança do seu Debian 13 e escolha se deseja testar um ajuste. O primeiro diagnóstico lê as configurações atuais sem alterá-las.

[Mapa do projeto](docs/mapa/README.md) · [Encontrar uma pasta](docs/mapa/README.md#pastas) · [Entender uma operação](docs/mapa/README.md#operacoes)

## Comece aqui

1. Baixe o projeto em **Code → Download ZIP** e extraia a pasta inteira. Se já clonou o repositório, abra a pasta do clone.
2. **No Debian com interface gráfica**, abra **Iniciar Guardian** na pasta extraída. Se o gerenciador pedir confirmação, escolha executar o lançador confiável. Se ele abrir como texto, use a opção de terminal abaixo.
3. **Se já está no terminal**, dentro da pasta do projeto digite apenas `bash guardian-iniciar.sh`. Funciona também no Fish. O menu abre na mesma janela.
4. Escolha **1 — Conferir meu computador**. Você verá o sistema, o kernel e os itens conformes ou que merecem revisão. Escolha **0** para sair.

Para experimentar uma mudança real, escolha **2 — Iniciar ou retomar um ajuste de segurança**. O assistente explica o impacto, pede autorização e guarda o recibo. Depois de reiniciar, abra o mesmo arquivo e escolha **2** para conferir ou restaurar. [Guia do primeiro teste e solução de problemas](docs/TESTE-UMA-MAQUINA.md)

## Escolha como você quer testar

| Objetivo | Caminho |
|---|---|
| Testar em seu Debian CLI ou Desktop | [Uma máquina](docs/TESTE-UMA-MAQUINA.md) |
| Criar uma VM com o laboratório Vagrant existente | [Laboratório Vagrant](docs/TESTE-VAGRANT.md) |
| Administrar outras máquinas pelo Controller | [Frota e Agents](docs/TESTE-VARIAS-MAQUINAS.md) |

## Resultados no Debian 13

A referência principal de hardening é Debian 13. O CLI subiu de 66 para **84/100** no Lynis e o XFCE de 63 para 78, depois para **79/100**. Os dois passaram nas oito verificações de acesso e da API. Essas medições pertencem às VMs de referência após reiniciar. [Evidências e limites](docs/qualifications/REFERENCIAS-DEBIAN.md)

Abra **Iniciar Guardian** para testar em seu computador. Para uma frota já cadastrada, o mesmo lançador aceita `--campanha` e encaminha as opções ao executor dos controles assinados. Para reproduzir o hardening ampliado em uma VM preparada, use o modo `--laboratorio` e escolha CLI ou XFCE. [Preparação, aplicação e recuperação](companies/labs/sectors/validation/debian13/README.md)

## Para operadores e colaboradores

- [Execução por etapas, blocos ou seleção completa](docs/MODOS-DE-EXECUCAO.md)
- [Diagnóstico de atualizações, portas, SSH e permissões](docs/saas/DIAGNOSTICO.md)
- [Selecionar perfis de segurança e resolver conflitos](docs/security/PERFIS-E-CONFLITOS.md)
- [Empresas, setores e responsabilidades no código](docs/ARQUITETURA-4-EMPRESAS.md)
- [Dados de laboratório](docs/lab/ASSISTENTE-LOCAL.md) · [Resposta a incidentes](companies/response/README.md) · [Catálogo de cenários](companies/pentest/README.md)
