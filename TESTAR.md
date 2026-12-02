# Começar os testes do Server Guardian

Use primeiro uma **VM descartável Ubuntu Server 24.04**, com acesso ao console. O Controller pode ficar em outra VM; o Agent e o broker ficam no alvo. Os testes não precisam de conta bancária, serviços pagos ou cadastro em APIs externas.

## Obter o código

No GitHub, abra **Code** e use o método de acesso já configurado em seu computador. Quem usa a CLI do GitHub pode executar:

```sh
gh repo clone everton-andrade/server-guardian
cd server-guardian
```

Se o repositório estiver privado, o participante precisa ter acesso concedido pelo proprietário. `gh auth login` configura a autenticação da CLI quando necessário. Não use a senha da conta GitHub como senha de uma operação Git.

Para quem já tem um clone na branch principal, primeiro conserve suas alterações locais e confira `git status`; depois atualize com `git pull --ff-only`.

## Preparar o Controller

No Ubuntu Server 22.04/24.04 ou Debian 13:

```sh
sudo apt-get update
sudo apt-get install -y python3-venv openssh-client
python3 guardian-platform.py
python3 guardian-install.py --prefix "$HOME/.local/share/sg-controller" install --source "$PWD" --role controller
```

No Rocky Linux 10.3, siga as dependências DNF do [guia Rocky](docs/ROCKY.md). Rocky 9, Ubuntu 20.04, RHEL e AlmaLinux não são alvos liberados por esta homologação. O instalador pode obter as dependências Python pela internet ou usar o wheelhouse documentado nos guias.

O clone Git pode ser usado diretamente como origem do instalador. Para um ZIP obtido em **Actions → Test and package → Artifacts → server-guardian**, confira `SHA256SUMS` e extraia a pasta antes de instalar. O arquivo **Code → Download ZIP** do GitHub é uma cópia do fonte; ele não é o mesmo pacote validado com manifesto interno.

## Completar o primeiro ciclo

Siga o [primeiro ciclo funcional](INICIO-RAPIDO.md) para criar as identidades, preparar o Agent/broker e fixar a confiança SSH. Esta preparação ainda exige acompanhamento técnico e não tem senha ou login padrão.

O roteiro termina com auditoria assinada, plano do controle `SG-03-KPTR`, aplicação aprovada pelo operador, reboot, verificação, rollback e novo reboot quando solicitado. `pending_reboot` é uma pendência; não deve ser tratado como conclusão.

Para a interface do participante, siga [UI do cliente](docs/UI-CLIENTE.md) e o [piloto assistido](PILOTO.md). Os relatórios têm leitura humana em HTML e saída para automação em JSON. A instalação dos papéis, por si só, não autoriza alterações no alvo.

## Limites do teste

Os cinco controles catalogados são o escopo integrado desta base. Senhas, firewall, SSH e outros experimentos não se tornam funções de produção por aparecerem no código. O resultado de laboratório não certifica CIS, segurança máxima ou compatibilidade de todas as aplicações do cliente.

Antes de aplicar em uma carga diferente, configure verificações próprias da aplicação e do banco no grupo. O Guardian recupera suas configurações de hardening; não deve apagar pedidos nem restaurar automaticamente o banco da aplicação. Guarde chaves e estado fora das releases e conserve os relatórios de cada operação.

O estado da homologação e os comandos para repeti-la ficam no relatório correspondente da entrega. A publicação de uma tag/release assinada é uma etapa própria; um artefato de testes não deve ser apresentado como release comercial.

## Aplicar em etapas, blocos ou seleção completa

Veja [os três modos de aplicação do hardening](docs/MODOS-DE-EXECUCAO.md).
`guardian-executar.py` reutiliza o executor aprovado e registra relatórios HTML/JSON;
reboot pendente ou recuperação incerta não são tratados como sucesso.
