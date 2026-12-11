# Guardian em Vigília · arquivo monitorado

O ensaio usa uma VM descartável Debian 13 CLI, um cliente autorizado que consulta continuamente os 100 pedidos da API SQLite e uma conta SSH com a chave do host previamente fixada. O sistema de arquivos original fica como base somente leitura para o overlay. Guarde os resultados fora do disco da VM. Interrompa a campanha se faltar espaço para reverter a VM ou se o acesso legítimo falhar.

## Medição

1. Inicialize a [API e os 100 pedidos](../../../../../docs/lab/ensaio-debian13/fixture.py) com a conta de laboratório. Confira saúde, autenticação, integridade dos pedidos e uma segunda sessão SSH.
2. Para o ensaio comparativo, use o diretório privado `~/vigilia` do usuário tester. Coloque `collector.py`, `exercise.py`, `fixture.py` e os módulos `event_sensor.py` e `security_events.py` da revisão em teste nesse diretório. O arquivo sintético é `~/vigilia/shadow-ssh/sshd_config`. O sensor o vê dentro de um serviço isolado com `BindReadOnlyPaths=/home/tester/vigilia/shadow-ssh:/etc/ssh`. O SSH administrativo continua usando a configuração real.
3. Agende o coletor com systemd e aguarde uma referência legível. O exercitador altera o conteúdo, remove o arquivo, espera duas amostras e restaura os bytes. A latência local vai da ação até o alerta gravado no Controller de laboratório. O cliente confere o hash dos 100 pedidos durante o ensaio.
4. Repita o mesmo estímulo com o Controller atualizado. Espere um único alerta na transição de legível para indisponível. Reverta a implementação e repita para demonstrar qual comportamento depende da mudança.
5. Confira as unidades após reboot. Meça também com a cadência normal de 60 segundos. Para ensaiar a unidade de usuário de observação imediata, instale o timer normal e acrescente o arquivo sintético à lista de fontes e à unidade por um drop-in exclusivo da bancada. Remover o acionamento imediato deve manter o temporizador ativo.
6. Faça uma coleta independente com a identidade real do Agent, transporte SSH com host fixado e verificação da resposta assinada pelo Controller. Repita a coleta e confira que o alerta continua único.
7. Exporte os resultados, desligue a VM e compare o SHA-256 da imagem original. Os relatórios incluem a recusa HTTP a acessos sem credencial, a disponibilidade da sessão autorizada e os resultados individuais de cada fase.

Uma coleta local do sensor e do banco de alertas mede a latência desses componentes. A medição assinada inclui o transporte e a frequência de consulta usada pelo Controller. Registre essas duas medidas separadamente. Preserve a primeira regressão e quaisquer divergências junto do resultado final.

### Perda breve de permissão

Em um arquivo sintético pertencente à conta de teste, retire temporariamente a permissão de leitura. Observe o estado do sensor sem acionar coletas manuais. Restaure a permissão original e aguarde a cobertura voltar. Só então consulte novamente o Agent por SSH. O resultado esperado contém cobertura atual disponível e um alerta sobre a perda passada. Uma segunda entrega do lote deve conservar o mesmo alerta. O teste termina com a consulta legítima à API e o arquivo restaurado. A resolução de conteúdo comprometido exige revisão humana; a confirmação de leitura de um alerta pelo operador é uma operação separada.

## Rede, identidade e privacidade no Debian CLI

Na VM de laboratório, execute a partir da raiz do código, com o Python
de testes e o mesmo usuário da medição.

```sh
PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1 python3 -m companies.labs.sectors.validation.vigilia.rede_identidade
```

A sonda abre e fecha uma porta TCP efêmera em loopback. Entrega quatro
registros fictícios de recusa ao sensor e depois um quinto. Confere o alerta,
sua deduplicação e a ausência do marcador privado nos dados do sensor e do
Controller. A coleta e a ingestão são locais e chamadas diretamente.
Execute nas três fases do roteiro Response45 e guarde cada JSON junto ao
resultado da API e ao identificador de boot.
