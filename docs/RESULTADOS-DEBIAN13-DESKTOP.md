> O ZIP histórico citado neste relatório foi arquivado fora do Git; restaure-o do arquivo local para reproduzir a verificação. Este relatório permanece vinculado à fonte original.

# Debian 13 + GNOME — resultado nativo

O candidato `7f4f17b81fa923a7c94f263b310229f169ffccedf47b034184c3c9a9e0b3329c` passou no modo completo com os cinco controles integrados. O ciclo incluiu três reboots reais, seis pontos de verificação de usuário comum, 42 verificações HTTP/PostgreSQL, persistência, rollback e restauração dos valores nativos após remover as configurações de laboratório.

Passaram editor com salvamento pelo teclado, painel autenticado em modo leitor, arquivos próprios, Python/Git/C/GDB, rede, impressão PDF e saída de áudio emulada. O tom de 1 kHz foi confirmado separadamente nas seis etapas da captura finalizada. Foram verificadas 40 assinaturas de recibos do broker e 28 respostas do Agent.

O [conjunto público de evidências](qualifications/debian13-desktop-20261130.zip) inclui o verificador. Após extrair, execute com um Python que tenha as dependências do projeto:

    python3 verificar-evidencias.py verify evidencias-desktop --project-root /caminho/server-guardian

O pacote corrigido usa Referrer-Policy same-origin; as verificações de Host/Origin/CSRF/permissões continuam. Os testes Python 3.10, 3.12 e 3.13 passaram com 1.670 aprovados e três ignorados em cada versão. As evidências anteriores dos três modos CLI continuam ligadas ao artefato-base próprio; a comparação dos pacotes confirma que o restante do código de execução é idêntico. Não se afirma que os três modos Desktop foram executados novamente.

Este perfil é uma imagem cloud oficial Debian 13 com pacotes oficiais GNOME e kernel genérico, em hardware emulado. Não certifica ISO Desktop, hardware físico, Wi-Fi, Bluetooth, microfone, impressora física, grupos com várias VMs, aplicações de clientes ou conformidade CIS independente. Configurações temporárias foram usadas para provocar alterações reais e foram removidas. O backup/rollback dos controles não restaura bancos de dados da aplicação.

Próximos sistemas: Ubuntu Desktop 24.04, Linux Mint 22.x e Windows 11. Nenhuma publicação no GitHub foi realizada nesta etapa.
