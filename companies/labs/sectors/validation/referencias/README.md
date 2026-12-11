# Verificações locais de referência profissional

Execute primeiro na VM Debian 13 CLI e depois na VM gráfica com XFCE e a
sessão de tester ativa. Use clones descartáveis, identidade SSH fixada e a
fixture de 100 pedidos em /opt/guardian-bench/fixture.py, configurada como
guardian-fixture.service. O roteiro de composição do perfil CLI está em
../debian13/README.md e o da estação está em lab/GUARDIAN-TRES-FASES.md.
Conserve as imagens originais. Registre o índice Lynis efetivamente medido
após o reboot e o identificador de boot junto à execução.

Na raiz do checkout dentro da VM, conectado por SSH como tester, execute:

```sh
python3 companies/labs/sectors/validation/referencias/avaliar.py cli > resultado-cli.json
```

Na estação use o argumento `gui`. O coletor consulta o sshd com sudo de
laboratório e usa a identidade local nobody para a verificação de permissões.
Todos os pedidos HTTP têm como destino a fixture em loopback. O conteúdo do
banco e a credencial ficam no convidado. O JSON registra a evidência por ID,
a presença do gerenciador gráfico e do processo de sessão e a identidade
usada na conexão. Confira `ambiente_confirmado` antes de atribuir resultados
à estação gráfica. Um achado indica critério divergente e um resultado
inconclusivo indica falta de medição. O código de saída zero indica que o
coletor produziu um relatório; examine os estados individuais.
