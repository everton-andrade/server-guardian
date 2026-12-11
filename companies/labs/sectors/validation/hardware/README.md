# Guardian Labs — estabilidade de hardware

Execute a partir da raiz do projeto, em Linux, com Python 3.11 ou posterior,
QEMU x86_64 e uma imagem de teste Debian CLI desligada. O manifesto do Labs
deve apontar para um QCOW2 de laboratório, seed somente leitura, chave SSH e
known_hosts fixado para o encaminhamento local. A conta de laboratório
`tester` deve ter sudo, systemd, python3, iproute2, dmsetup e home em /home/tester. Para USB e óptico use um kernel genérico com os drivers do barramento e do armazenamento. O clone executa a bateria em multi-user.target.
Reserve um diretório temporário com espaço para o overlay. O destino do
relatório deve ser novo.

```sh
python3 -m companies.labs.sectors.validation.hardware \
  --manifest /caminho/para/lab.json --vm fresh-debian-cli \
  --scratch /dev/shm --output "$HOME/guardian-hardware-001"
```

O módulo inicia um clone temporário, usa a API fictícia com 100 pedidos e
observa a topologia pelo sysfs do Debian. Os periféricos são exclusivamente
virtuais. Nenhuma unidade do computador do operador é entregue à VM.
Os dispositivos de gestão e de boot ficam fora do catálogo. A execução para
quando uma verificação falha. Uma interrupção encerra o processo do clone e
descarta o overlay. O SHA-256 da imagem é comparado no encerramento normal ou
na interrupção tratada.

Abra **relatorio.html** para ler os resultados e **resultado.json** para
inspecionar os inventários e as verificações. “Recuperação confirmada” exige
que o Debian observe a perda e a volta do dispositivo ou do marcador da mídia.
“Consulta sem credencial bloqueada” descreve apenas a resposta HTTP 401 da
API de teste. Os testes são discretos, antes, durante e depois da falha.
Um ensaio inconclusivo requer investigação. O desaparecimento de hardware
sozinho não demonstra comprometimento.

O teste de erro de leitura alterna um dispositivo sintético de 4 KiB entre os alvos zero e error do device-mapper. Ele verifica o código EIO e a recuperação por leitura.

A emulação do leitor usa o protocolo virtual ATAPI e dois marcadores de mídia;
não reproduz propriedades ópticas específicas de CD e DVD. Para afirmar que
um modelo físico está homologado, registre modelo e revisão, versão do
firmware, kernel, driver e um teste funcional físico equivalente.

Ao concluir os ciclos, a bancada reinicia o clone, confere a troca do boot ID,
abre nova sessão SSH, verifica novamente os dois marcadores de armazenamento
e os dispositivos recuperados, e repete a leitura e a restauração dos pedidos.
A unidade da API e a escolha do modo texto existem apenas no overlay.

Acrescente `--multiplacas` para instalar simultaneamente 4 adaptadores de
vídeo, 3 NICs de teste, 5 adaptadores de som, 2 entradas USB, 2 discos USB,
2 dispositivos de entropia e 2 leitores ópticos. Uma NIC separada mantém a
gestão. Cada desconexão tem um alvo fixo; o Debian precisa observar os pares
e a API precisa preservar o acesso autorizado e recusar pedidos sem credencial.
O ensaio mede a enumeração dos pares. O uso de uma saída de áudio ou vídeo
por uma aplicação depende também da configuração da sessão gráfica.

Para conferir também o isolamento dos arquivos enquanto a peça está ausente,
use o conteúdo de `access_probe.py` na entrada padrão do Python do convidado,
executado com `sudo -u nobody python3 -`. A sonda confirma a leitura de um
arquivo público e tenta apenas abrir a cópia de pedidos e a credencial da
fixture. Grava exclusivamente os estados acessível, recusado ou inconclusivo.
Amostre o inventário imediatamente antes e depois para associar a observação
à mesma ausência.
