"""Create and review declarative contributions without executing hardening."""
import argparse
import json
import re
import sys
from pathlib import Path

from control_catalog import Catalog, DIRECTORY, load
from sg00_sysctl_policy import unique_object


def configuration_review(document, root):
    """Report potential reboot differences; never infer effective file precedence."""
    root = root.resolve()
    files = [root/"etc/sysctl.conf"]
    for directory in ("usr/lib/sysctl.d", "lib/sysctl.d", "usr/local/lib/sysctl.d", "run/sysctl.d", "etc/sysctl.d"):
        files.extend(sorted((root/directory).glob("*.conf")))
    conflicts, limitations, seen = [], [], set()
    for path in files:
        if not path.exists():
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or not resolved.is_file():
            limitations.append("Arquivo fora da árvore ou não regular: "+str(path))
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        try:
            if path.stat().st_size > 256000:
                raise ValueError("arquivo maior que 256 KB")
            for number, line in enumerate(path.read_text().splitlines(), 1):
                content = re.split(r"[#;]", line, maxsplit=1)[0].strip().lstrip("-")
                if "=" not in content:
                    continue
                key, value = (part.strip() for part in content.split("=", 1))
                if key.replace("/", ".") == document["parameter"] and value != str(document["desired"]):
                    conflicts.append(dict(file=str(path), line=number, value=value))
        except (OSError, ValueError) as exc:
            limitations.append(str(path)+": "+str(exc))
    return dict(potential_persistent_conflicts=conflicts, read_issues=limitations,
                interpretation="Leitura de atribuições exatas. Não resolve precedência, curingas, includes ou outros gerenciadores. "
                               "Não altera arquivos. Um controle runtime pode ser desfeito no reboot.")


def review(document, catalog):
    candidate = load(document)
    previous = None
    for installed in catalog.controls:
        if installed.id == candidate.id:
            previous = installed
        elif installed.parameter == candidate.parameter:
            raise ValueError(f"Recurso já declarado por {installed.id}: {candidate.parameter}. "
                             "Atualize o controle existente; não crie outro executor para o mesmo parâmetro.")
    if previous and previous.hash != candidate.hash:
        old = tuple(map(int, previous.declaration["version"].split(".")))
        new = tuple(map(int, candidate.declaration["version"].split(".")))
        if new <= old:
            raise ValueError("Uma alteração exige versão maior que a publicada no catálogo de referência.")
        if previous.parameter != candidate.parameter:
            raise ValueError("Não reutilize o identificador para outro recurso; crie outro controle.")
    return dict(control_id=candidate.id, version=candidate.declaration["version"],
                parameter=candidate.parameter, desired=candidate.desired,
                state="unchanged" if previous and previous.hash == candidate.hash else "review_required",
                control_sha256=candidate.hash,
                next_steps=["Revisar riscos e conflitos com a aplicação e configurações persistentes",
                            "Executar testes comuns e homologação nas versões declaradas",
                            "Revisar recibos e abrir pull request; instalar somente após aprovação"])


def create(args):
    template = DIRECTORY / "templates/sysctl.json.example"
    document = json.loads(template.read_text())
    document.update(control_id=args.id, parameter=args.parameter, resource="sysctl."+args.parameter,
                    desired=args.desired, description=args.description, rationale=args.rationale,
                    risk=args.risk)
    result = review(document, Catalog(args.catalog))
    if result["state"] == "unchanged":
        raise ValueError("Este controle já existe; copie e versione a declaração para propor uma alteração.")
    if args.output.name != args.id+".json":
        raise ValueError("O nome do arquivo deve ser ID_DO_CONTROLE.json")
    # Exclusive creation: an existing contribution is never overwritten.
    with args.output.open("x") as stream:
        stream.write(json.dumps(document, ensure_ascii=False, indent=2)+"\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="Criar uma declaração; não instala nem aplica")
    new.add_argument("--id", required=True)
    new.add_argument("--parameter", required=True)
    new.add_argument("--desired", required=True, type=int)
    new.add_argument("--description", required=True)
    new.add_argument("--rationale", required=True)
    new.add_argument("--risk", required=True, choices=("low", "medium", "high"))
    new.add_argument("--output", required=True, type=Path)
    check = sub.add_parser("check", help="Comparar uma proposta com o catálogo de referência")
    check.add_argument("candidate", type=Path)
    check.add_argument("--sysctl-root", type=Path, help="Inspecionar possíveis divergências persistentes nesta máquina")
    for command in (new, check):
        command.add_argument("--catalog", type=Path, default=DIRECTORY)
    args = parser.parse_args()
    try:
        if args.command == "new":
            result = create(args)
        else:
            if args.candidate.is_symlink() or args.candidate.stat().st_size > 32000:
                raise ValueError("Arquivo de contribuição inválido")
            document = json.loads(args.candidate.read_text(), object_pairs_hook=unique_object)
            if args.candidate.name != document.get("control_id", "")+".json":
                raise ValueError("Nome do arquivo diferente do identificador")
            result = review(document, Catalog(args.catalog))
            if args.sysctl_root:
                result["configuration_review"] = configuration_review(document, args.sysctl_root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, "Contribuição recusada: "+str(exc)+"\n")


if __name__ == "__main__":
    main()
