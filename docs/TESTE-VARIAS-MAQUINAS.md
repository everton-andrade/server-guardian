# Caminho 3 — várias máquinas

[Voltar à escolha](../README.md#escolha-como-você-quer-testar) · [Testar primeiro uma máquina](TESTE-UMA-MAQUINA.md)

**Controller** é a máquina de onde você acompanha os testes. **Agent** é o componente instalado em cada máquina acompanhada. O **broker** executa somente as operações privilegiadas autorizadas. O Controller decide qual máquina ou grupo será atendido.

## Primeiro: um administrador prepara as conexões

A preparação inicial da frota ainda não é um assistente automático. Se você não tem familiaridade com SSH, peça ao responsável pelas máquinas que conclua esta parte. Depois você poderá usar os grupos e relatórios preparados.

| Onde | O que precisa ficar pronto | Como conferir |
|---|---|---|
| Controller | Papel instalado, identidade privada e pasta de operações | Os comandos de ajuda abrem e a identidade existente é conservada |
| Cada destino | Agent, broker e autorização do Controller | A identidade pública corresponde à máquina cadastrada |
| Conexões | Chaves SSH verificadas, auditoria separada de operação | Uma auditoria assinada termina sem erro |
| Grupo | Destinos e verificações das aplicações | Auditoria e verificações iniciais passam antes de planejar |

Siga a [preparação administrativa detalhada](PRIMEIRO-CICLO-FROTA.md) e a [referência de conexões e grupos](../hardening/FROTA.md). Não use uma regra `NOPASSWD:ALL` para facilitar a instalação do Agent.

**Já fez o teste local?** Conserve sua identidade e seu pin. O broker já inscrito não aceita outra identidade silenciosamente. A passagem para frota deve reutilizar a identidade autorizada de forma planejada ou usar destinos novos; não apague o estado para contornar um conflito.

## Depois: primeiro ciclo acompanhado

Comece com **um único destino piloto**:

1. Abra a operação do grupo e execute a auditoria.
2. Leia o relatório e resolva qualquer conexão ou verificação que falhe.
3. Prepare um controle e confira o impacto e a máquina escolhida.
4. Aprove o plano apresentado pelo programa.
5. Quando indicado, reinicie somente o destino piloto pelo acesso administrativo.
6. Verifique o resultado; só depois avance para outra máquina.
7. Teste a recuperação, reinicie quando indicado e confira a restauração.

Os comandos completos estão na referência administrativa. Os modos [passo a passo, blocos e completo](MODOS-DE-EXECUCAO.md) reutilizam o executor e suas verificações. Falhas pausam a execução para revisão; não há autorização para forçar uma alteração sobre um conflito.

## Usar o painel

Após preparar grupos e autenticação, use o [painel do Controller](../hardening/FROTA.md#painel-do-controller). O login é criado pelo administrador; não existe senha padrão. Mantenha o acesso em loopback ou por túnel SSH conforme o guia. O cadastro web usa conexões já preparadas e não instala automaticamente Agents novos.

Abra o HTML do relatório para leitura; guarde o JSON para automação e os recibos para recuperação. Configure verificações das aplicações e do banco do seu ambiente: o Guardian não deve restaurar automaticamente dados de clientes como se fossem configurações de hardening.

Não execute a preparação Vagrant em máquinas de clientes. O bootstrap de laboratório e a instalação de uma frota são caminhos diferentes.
