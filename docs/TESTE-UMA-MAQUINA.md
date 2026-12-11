# Primeiro teste em uma máquina Debian 13

Abra **Iniciar Guardian** na pasta extraída. No terminal, a mesma entrada é **bash guardian-iniciar.sh**. Use a conta que você usa normalmente no computador. O assistente chama sudo quando precisa de permissão administrativa.

| Escolha | O que você verá |
|---|---|
| 1 · Conferir meu computador | Distribuição, kernel e valores atuais. Pode sair depois de ler. |
| 2 · Iniciar um ajuste | Instalação do componente, se necessária, e vínculo com uma identidade local. Cada autorização aparece na tela. |
| 2 · Revisar | Valor atual e proposta para restringir a exposição de endereços do kernel. Isso pode afetar ferramentas de depuração. Enter volta ao menu. Se já estiver protegido, o teste termina com uma leitura assinada. |
| 2 · Voltar após reiniciar | O assistente encontra a transação, consulta o broker e mostra se a configuração persistiu. Você pode pedir a restauração do valor anterior. |
| 2 · Voltar após restaurar e reiniciar | O assistente confere o valor original e o recibo de restauração. |
| 0 · Sair | Fecha o assistente. Você pode retomar com a mesma conta. |

## Onde estão os resultados?

Os recibos ficam em `~/.local/state/server-guardian/primeiro-teste`. No gerenciador de arquivos, use Ctrl+H para ver pastas ocultas. Guarde a identidade e a transação nessa pasta. Para pedir ajuda, envie a mensagem exibida e a versão do sistema. Mantenha a pasta de identidade privada.

## Se algo der errado

- **O lançador abre como texto.** Abra um terminal na pasta que contém o arquivo e digite `bash guardian-iniciar.sh`.
- **Dependência faltando.** O diagnóstico precisa de Python 3. A instalação do componente verifica a biblioteca de criptografia e pode solicitar acesso aos repositórios Debian.
- **O sudo pede uma senha.** Digite a senha da sua conta. Os caracteres ficam ocultos enquanto você digita.
- **Outro Controller já está inscrito, ou a assinatura divergiu.** Interrompa a operação e recupere a identidade original. Preserve o journal, as chaves e os recibos.
- **O reboot está pendente.** Salve seu trabalho, reinicie pelo Debian e abra de novo o assistente. Escolha 2.
- **Uma aplicação apresentou problemas.** Volte à opção 2 para consultar a transação e revisar o rollback. Se o broker detectar conflito, preserve a mensagem para suporte.
