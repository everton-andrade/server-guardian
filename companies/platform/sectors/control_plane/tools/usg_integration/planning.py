"""Semantic candidates, not official rule IDs or authorized executors."""

from graphlib import TopologicalSorter, CycleError
from .model import digest

FAMILIES = {
    "ssh": [
        "configuration syntax",
        "alternate session",
        "timed recovery",
        "fresh SSH connection",
    ],
    "accounts_pam": [
        "console access",
        "password policy negative tests",
        "privileged recovery",
    ],
    "sudo": ["visudo validation", "preserve broker exact command"],
    "permissions": ["owner/group/mode", "ACL/xattrs backup", "external drift check"],
    "firewall": ["IPv4/IPv6 topology", "SSH allow rule", "timed recovery"],
    "services_packages": [
        "dependency graph",
        "package/service state backup",
        "application checks",
    ],
    "logs_auditd": ["disk capacity", "retention", "event generation", "lost events"],
    "integrity_apparmor": ["trusted baseline", "update lifecycle", "denial review"],
    "sysctl": ["existing signed broker control", "reboot and rollback verification"],
    "mounts_boot": [
        "boot recovery console",
        "filesystem applicability",
        "reboot verification",
    ],
}


def plan(document, candidates):
    resources = set()
    graph = {}
    by_id = {}
    for item in candidates:
        ident = item.get("id", item["resource"])
        needs = item.get("requires", [])
        if (
            not isinstance(ident, str)
            or not ident
            or ident in graph
            or not isinstance(needs, list)
            or any(not isinstance(x, str) for x in needs)
        ):
            raise ValueError("Invalid dependency declaration")
        graph[ident] = needs
        by_id[ident] = item
    if any(x not in graph for needs in graph.values() for x in needs):
        raise ValueError("Missing dependency")
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as e:
        raise ValueError("Dependency cycle") from e
    actions = []
    for ident in order:
        item = by_id[ident]
        family = item["family"]
        resource = item["resource"]
        if (
            family not in FAMILIES
            or not isinstance(resource, str)
            or not resource
            or resource in resources
        ):
            raise ValueError("Unknown family or shared resource conflict")
        resources.add(resource)
        actions.append(
            dict(
                id=ident,
                requires=graph[ident],
                family=family,
                resource=resource,
                prerequisites=FAMILIES[family],
                executable=False,
                blocked_reason="Executor/recovery not qualified for this integration",
                lifecycle=[
                    "precondition",
                    "backup",
                    "syntax",
                    "apply",
                    "verify",
                    "reboot_if_required",
                    "recover",
                    "verify_recovery",
                ],
            )
        )
    body = dict(
        schema_version=1,
        report_id=digest(document),
        actions=actions,
        execution_enabled=False,
    )
    return dict(body, plan_hash=digest(body))


def check_approval(proposal, document, approval):
    body = {k: v for k, v in proposal.items() if k != "plan_hash"}
    if digest(body) != approval or proposal["report_id"] != digest(document):
        raise ValueError("Stale or modified plan")
    return dict(approval_valid=True, execution_enabled=False)


def tailoring_decisions(decisions):
    seen = set()
    for d in decisions:
        if (
            not d.get("id")
            or d["id"] in seen
            or type(d.get("selected")) is not bool
            or not d.get("reason")
        ):
            raise ValueError(
                "Every tailoring decision needs unique ID, selection and reason"
            )
        seen.add(d["id"])
    return dict(
        decisions=decisions,
        binding="pending real generated tailoring",
        executable=False,
    )
