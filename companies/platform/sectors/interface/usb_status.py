"""Guardian USB — leia portas e contadores do kernel sem alterar o computador."""
import argparse
import json
from pathlib import Path
import re
import time


def read(path):
    try:
        return "".join(c for c in path.read_text(errors="replace").strip()[:120] if c.isprintable())
    except OSError:
        return None


def inventory(root=Path("/sys/bus/usb/devices")):
    rows = []
    for hub in sorted(root.glob("*:*")):
        for port in sorted(hub.glob("*-port*")):
            match = re.fullmatch(r"(usb\d+|\d+-[\d.]+)-port(\d+)",port.name)
            if not match:
                continue
            parent, index = match.groups()
            route = parent[3:]+"-"+index if parent.startswith("usb") else parent+"."+index
            dev = root/route
            count = read(port/"over_current_count")
            rows.append({"porta":route,"localizacao":read(port/"location"),"painel":read(port/"physical_location/panel"),"conectado":(dev/"idVendor").is_file(),
                         "produto":read(dev/"product"),"fabricante":read(dev/"manufacturer"),
                         "vendor":read(dev/"idVendor"),"modelo":read(dev/"idProduct"),
                         "corrente_declarada":read(dev/"bMaxPower"),"sobrecorrencias":int(count) if count and count.isdecimal() else None})
    return rows


def line(row, previous=None):
    route=row["porta"]
    count=row["sobrecorrencias"]
    current=row["produto"] or (f'{row["vendor"]}:{row["modelo"]}' if row["conectado"] else "nenhum dispositivo enumerado")
    panel = row.get("painel")
    position = f" | painel {panel}" if panel and panel != "unknown" else ""
    power = row.get("corrente_declarada")
    demand = f" | corrente declarada {power}" if power else ""
    prefix=f"USB {route}{position} | {current}{demand}"
    if previous is not None and count is not None and count > previous:
        return f"{prefix} | Novo registro de sobrecorrente. Confira a porta e o cabo. Se houver calor, cheiro ou dano, desligue o computador antes de manusear. O dispositivo listado é o conectado agora."
    if count:
        return f"{prefix} | {count} ocorrência(s) anterior(es). Confira o cabo e o hub dessa rota. Se usa armazenamento, ejete-o antes de desconectar. O dispositivo atual pode ter mudado."
    return f"{prefix} | "+("Nenhum registro no contador." if count == 0 else "Contador indisponível.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--vigiar",action="store_true",help="Comparar contadores a cada 5 segundos até Ctrl+C")
    args=parser.parse_args()
    previous={}
    while True:
        rows=inventory()
        for row in rows:
            row["orientacao"]=line(row,previous.get(row["porta"], {}).get("sobrecorrencias"))
        if args.json:
            print(json.dumps(rows,ensure_ascii=False),flush=True)
        else:
            if not previous:
                print("O número identifica a rota Linux. Quando o gabinete não informa uma etiqueta, compare a lista ao conectar um periférico conhecido em uma porta saudável. Corrente declarada é um dado do dispositivo; a corrente real e a capacidade de carga dependem do hardware.")
            visible = [row["orientacao"] for row in rows if previous.get(row["porta"]) != {k:v for k,v in row.items() if k!="orientacao"}]
            if visible or not previous:
                print("\n".join(visible) or "Portas sem inventário disponível.",flush=True)
        if not args.vigiar:
            return
        previous={row["porta"]:{k:v for k,v in row.items() if k!="orientacao"} for row in rows}
        time.sleep(5)


if __name__=="__main__":
    main()
