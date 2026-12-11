# Localizar dispositivo e alerta USB

**USB · Platform.** Consulta local pelo menu Debian.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["USB-010 · Consultar a topologia"]
    N010 --> N020
    N020["USB-020 · Revisar o alerta"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| USB-010 · Consultar a topologia | Platform | Portas expostas pelo sistema | Dispositivos identificáveis na máquina | 020 |
| USB-020 · Revisar o alerta | Platform | Topologia e registros disponíveis | Indicação ao operador conforme a evidência disponível | Fim |

## Implementação e roteiro

- [companies/platform/sectors/interface/usb_status.py](../../companies/platform/sectors/interface/usb_status.py)
- [guardian-iniciar.sh](../../guardian-iniciar.sh)
