# Escolha seu teste

| Ordem | Você quer… | Guia |
|---|---|---|
| 1 | Criar uma VM com Vagrant | [Laboratório Vagrant](docs/TESTE-VAGRANT.md) |
| 2 | Usar somente uma máquina, inclusive Debian 13 GUI | [Primeiro teste local](docs/TESTE-UMA-MAQUINA.md) |
| 3 | Acompanhar várias máquinas pelo Controller | [Teste de frota](docs/TESTE-VARIAS-MAQUINAS.md) |

Você pode ir direto ao caminho 2 ou 3. **Vagrant não é requisito para instalar ou testar localmente.**

Em cada guia, execute um bloco por vez e confira o resultado antes de continuar. Se uma etapa falhar, conserve a mensagem e os arquivos. Uma reinicialização pendente ou uma falha de assinatura não equivale a conclusão.

O primeiro teste local usa os comandos assinados do broker já existente. A instalação dos papéis Controller e Agent e o painel são apresentados no caminho de frota. Isso evita exigir SSH e várias identidades antes de você conseguir testar um único ajuste no próprio computador.

Os resultados históricos e seus limites estão em [homologação do catálogo](docs/RESULTADOS-HOMOLOGACAO-1.2.0.md). O relatório que acompanha cada entrega informa exatamente o que foi executado naquela revisão.
