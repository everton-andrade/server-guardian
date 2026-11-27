"""Composition and UX impact metadata; execution remains in the approved control engine."""

from dataclasses import dataclass
from graphlib import TopologicalSorter, CycleError
import json
from pathlib import Path
from control_catalog import Catalog
from sg00_sysctl_policy import unique_object

DIRECTORY = Path(__file__).resolve().parents[1] / "blocks/catalog.json"
EFFECTS = frozenset(
    "senhas acesso rede servicos diagnostico compartilhamento armazenamento desempenho reboot".split()
)
FIELDS = frozenset(
    "id title controls requires impact effects explanation status".split()
)


@dataclass(frozen=True)
class Selection:
    blocks: tuple
    controls: tuple
    effects: tuple
    blocked: tuple
    owners: dict

    def document(self):
        return dict(
            schema_version=1,
            blocks=list(self.blocks),
            controls=[
                dict(id=c.id, declaration=c.declaration, selected_by=self.owners[c.id])
                for c in self.controls
            ],
            effects=list(self.effects),
            blocked=list(self.blocked),
            executable=not self.blocked and bool(self.controls),
            atomic_bundle=False,
        )


class BlockCatalog:
    def __init__(self, path=DIRECTORY, controls=None):
        self.controls = controls if controls is not None else Catalog()
        source = json.loads(Path(path).read_text(), object_pairs_hook=unique_object)
        if (
            set(source) != {"schema_version", "blocks"}
            or source["schema_version"] != 1
            or not isinstance(source["blocks"], list)
        ):
            raise ValueError("Invalid block catalog")
        self.blocks = {}
        for item in source["blocks"]:
            if not isinstance(item, dict) or set(item) != FIELDS:
                raise ValueError("Unknown or missing block fields")
            if any(
                not isinstance(item[k], str) or not item[k]
                for k in ["id", "title", "impact", "explanation", "status"]
            ):
                raise ValueError("Missing block description")
            if (
                item["id"] in self.blocks
                or item["impact"]
                not in {"direto_usuario", "direto_operador", "indireto_aplicacoes"}
                or item["status"] not in {"catalogado", "experimental"}
            ):
                raise ValueError("Invalid or duplicate block")
            for field in ["requires", "controls", "effects"]:
                values = item[field]
                if (
                    not isinstance(values, list)
                    or any(not isinstance(v, str) for v in values)
                    or len(values) != len(set(values))
                ):
                    raise ValueError("Invalid block references")
            if not item["effects"] or not set(item["effects"]) <= EFFECTS:
                raise ValueError("Explicit user impact is required")
            for control in item["controls"]:
                self.controls.lookup(control)
            self.blocks[item["id"]] = item
        graph = {k: v["requires"] for k, v in self.blocks.items()}
        if any(dep not in graph for deps in graph.values() for dep in deps):
            raise ValueError("Missing block dependency")
        try:
            self.order = tuple(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            raise ValueError("Block dependency cycle") from exc

    def select(self, names, avoid=()):
        if not names or not set(avoid) <= EFFECTS:
            raise ValueError("Select blocks and known impact filters")
        selected = set()

        def visit(name):
            if name not in self.blocks:
                raise ValueError("Unknown block: " + name)
            if name in selected:
                return
            selected.add(name)
            for dep in self.blocks[name]["requires"]:
                visit(dep)

        for name in names:
            visit(name)
        ordered = tuple(k for k in self.order if k in selected)
        effects = sorted({e for k in ordered for e in self.blocks[k]["effects"]})
        if set(effects) & set(avoid):
            raise ValueError(
                "Selected blocks affect excluded areas: "
                + ", ".join(sorted(set(effects) & set(avoid)))
            )
        unique, resources, owners = {}, {}, {}
        for key in ordered:
            for cid in self.blocks[key]["controls"]:
                control = self.controls.lookup(cid)
                resource = control.declaration["resource"]
                if resource in resources and resources[resource] != cid:
                    raise ValueError("Conflicting resource: " + resource)
                resources[resource] = cid
                unique[cid] = control
                owners.setdefault(cid, []).append(key)
        blocked = tuple(k for k in ordered if self.blocks[k]["status"] != "catalogado")
        return Selection(
            ordered, tuple(unique.values()), tuple(effects), blocked, owners
        )
