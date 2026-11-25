"""Read-only dashboard entry point; does not talk to privileged services."""
from __future__ import annotations

import sys

from rich.console import Console

from ..adapters.json_fixture import load_dashboard
from ..models.dashboard import DashboardDataError
from ..models.inventory import InventoryDataError
from ..adapters.inventory_json import load_inventory
from ..views.inventory import print_inventory
from ..views.dashboard import print_dashboard
from ..adapters.security_json import load_security
from ..models.security import SecurityDataError
from ..views.security import print_security
from ..models.comparison import compare
from ..views.comparison import print_comparison
from ..adapters.history_json import load_history
from ..models.history import HistoryDataError
from ..views.history import print_history
from ..adapters.license_json import load_license
from ..models.license import LicenseDataError
from ..views.license import print_license
from ..reports.json_export import export_report, report_payload, ReportExportError
from ..adapters.self_check import check_fixtures
from ..views.inventory_assurance import print_inventory_assurance
from ..adapters.lynis_json import load_lynis
from ..models.lynis import LynisDataError
from ..views.lynis import print_lynis
from ..views.e2e import print_e2e
from ..adapters.sg07_analysis import load_sg07_analysis, SG07AnalysisError
from ..views.sg07_analysis import print_sg07_analysis
from ..models.integration_check import assess_readiness
from ..views.integration_check import print_integration_check
from ..adapters.evidence_status import load_evidence_status, EvidenceStatusError
from ..views.evidence_status import print_evidence_status
from ..models.e2e_plan import build_e2e_plan
from ..views.e2e_plan import print_e2e_plan
from ..adapters.verification_result import load_verification_result, VerificationResultError
from ..views.verification_result import print_verification_result
from ..models.audit_overview import build_audit_overview
from ..views.audit_overview import print_audit_overview
from ..models.audit_session import AuditSessionService
from ..views.audit_session import print_audit_session

from ..adapters.native_sources import NativeSources
from ..models.live_readiness import ReadinessService
from ..views.live_readiness import print_live_readiness

from .arguments import (build_parser, DEFAULT_FIXTURE, DEFAULT_INVENTORY,
                        DEFAULT_SECURITY, DEFAULT_BEFORE, DEFAULT_AFTER,
                        DEFAULT_HISTORY, DEFAULT_LICENSE, DEFAULT_LYNIS)
from .navigation import NavigationMenu, MenuAction
from ..adapters.source_contract_json import load_source_contract
from ..models.source_contract import SourceContractError
from ..views.source_contract import print_source_contract

def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    console = Console(no_color=args.no_color)
    if args.live_preflight:
        try:
            imported = NativeSources().load(args.inventory_json, args.sg07_analysis_json)
        except (InventoryDataError, SG07AnalysisError) as exc:
            Console(stderr=True, no_color=True).print(f"Invalid E2E inputs: {exc}")
            return 2
        print_live_readiness(ReadinessService().assess(
            imported.inventory, imported.analysis), console)
        return 0
    if args.source_contract_only or args.source_contract_json is not None:
        if args.source_contract_json is None:
            Console(stderr=True, no_color=True).print("Supply --source-contract-json")
            return 2
        try:
            contract = load_source_contract(args.source_contract_json)
        except SourceContractError as exc:
            Console(stderr=True, no_color=True).print(f"Source contract unavailable: {exc}")
            return 2
        print_source_contract(contract, console)
        return 0
    if args.audit_session:
        if args.inventory_json is None or args.sg07_analysis_json is None:
            Console(stderr=True, no_color=True).print(
                "--audit-session requires --inventory-json and --sg07-analysis-json")
            return 2
        try:
            session = AuditSessionService().load(
                args.inventory_json, args.sg07_analysis_json)
        except (InventoryDataError, SG07AnalysisError) as exc:
            Console(stderr=True, no_color=True).print(f"Audit session unavailable: {exc}")
            return 2
        print_audit_session(session, console)
        return 0
    if args.self_check:
        result = check_fixtures(DEFAULT_FIXTURE.parent)
        console.print(f"SG01_SELF_CHECK={'PASS' if result.successful else 'FAIL'} "
                      f"checks={','.join(result.checks)}")
        if result.failure:
            console.print(f"Failure type: {result.failure}")
        return 0 if result.successful else 2
    if (args.before_json is None) != (args.after_json is None):
        Console(stderr=True, no_color=True).print("Supply both --before-json and --after-json")
        return 2
    try:
        dashboard = load_dashboard(args.fixture)
    except DashboardDataError as exc:
        Console(stderr=True, no_color=True).print(f"Dashboard unavailable: {exc}")
        return 2
    try:
        inventory = load_inventory(args.inventory_json or DEFAULT_INVENTORY,
                                   simulated=args.inventory_json is None)
    except InventoryDataError as exc:
        Console(stderr=True, no_color=True).print(f"Inventory unavailable: {exc}")
        return 2
    try:
        security = load_security(args.security_json or DEFAULT_SECURITY,
                                 simulated=args.security_json is None)
    except SecurityDataError as exc:
        Console(stderr=True, no_color=True).print(f"Security data unavailable: {exc}")
        return 2
    try:
        before = load_security(args.before_json or DEFAULT_BEFORE,
                               simulated=args.before_json is None)
        after = load_security(args.after_json or DEFAULT_AFTER,
                              simulated=args.after_json is None)
    except SecurityDataError as exc:
        Console(stderr=True, no_color=True).print(f"Comparison unavailable: {exc}")
        return 2
    try:
        history = load_history(args.history_json or DEFAULT_HISTORY,
                               simulated=args.history_json is None)
    except HistoryDataError as exc:
        Console(stderr=True, no_color=True).print(f"History unavailable: {exc}")
        return 2
    try:
        license_data = load_license(args.license_json or DEFAULT_LICENSE,
                                    simulated=args.license_json is None)
    except LicenseDataError as exc:
        Console(stderr=True, no_color=True).print(f"License data unavailable: {exc}")
        return 2
    try:
        lynis = load_lynis(args.lynis_json or DEFAULT_LYNIS,
                           simulated=args.lynis_json is None)
    except LynisDataError as exc:
        Console(stderr=True, no_color=True).print(f"Lynis data unavailable: {exc}")
        return 2
    analysis = None
    if args.sg07_analysis_json is not None:
        try:
            analysis = load_sg07_analysis(args.sg07_analysis_json)
        except SG07AnalysisError as exc:
            Console(stderr=True, no_color=True).print(f"SG07 analysis unavailable: {exc}")
            return 2
        lynis = analysis.snapshot
    evidence_status = None
    if args.evidence_status_json is not None:
        try:
            evidence_status = load_evidence_status(args.evidence_status_json)
        except EvidenceStatusError as exc:
            Console(stderr=True, no_color=True).print(f"Evidence status unavailable: {exc}")
            return 2
    verification_result = None
    if args.verification_result_json is not None:
        try:
            verification_result = load_verification_result(args.verification_result_json)
        except VerificationResultError as exc:
            Console(stderr=True, no_color=True).print(f"Verification data unavailable: {exc}")
            return 2
    if args.verification_result_only:
        if verification_result is None:
            Console(stderr=True, no_color=True).print("Supply --verification-result-json")
            return 2
        print_verification_result(verification_result, console)
        return 0
    if args.audit_overview:
        print_audit_overview(build_audit_overview(
            inventory, analysis, verification_result, evidence_status), console)
        return 0
    if args.evidence_status_only:
        if evidence_status is None:
            Console(stderr=True, no_color=True).print("Supply --evidence-status-json")
            return 2
        print_evidence_status(evidence_status, console)
        return 0
    if args.e2e_plan:
        print_e2e_plan(build_e2e_plan(evidence_status), console)
        return 0
    if args.sg07_analysis_only:
        if analysis is None:
            Console(stderr=True, no_color=True).print("Supply --sg07-analysis-json")
            return 2
        print_sg07_analysis(analysis, console)
        return 0
    if args.integration_check:
        print_integration_check(assess_readiness(inventory, analysis), console)
        return 0
    if args.lynis_only:
        print_lynis(lynis, console)
        return 0
    if args.read_only_e2e:
        print_e2e(inventory, lynis, console)
        return 0
    if args.export_json is not None:
        try:
            checksum_path, checksum = export_report(
                args.export_json, report_payload(dashboard, security, history, license_data)
            )
        except ReportExportError as exc:
            Console(stderr=True, no_color=True).print(f"Export unavailable: {exc}")
            return 2
        console.print(f"Presentation JSON created: {args.export_json}", markup=False)
        console.print(f"SHA-256 sidecar: {checksum_path}", markup=False)
        console.print(f"SHA-256: {checksum}")
        console.print("NOT VERIFIED — no digital signature or audit attestation")
        return 0
    if args.sg02_summary:
        print_inventory_assurance(inventory, console)
        return 0
    if args.license_only:
        print_license(license_data, console)
        return 0
    if args.comparison_only:
        print_comparison(compare(before, after), console)
        return 0
    if args.history_only:
        print_history(history, console)
        return 0
    if args.security_only:
        print_security(security, console)
        return 0
    if args.inventory_only:
        print_inventory(inventory, console)
        return 0
    print_dashboard(dashboard, console)
    if args.non_interactive or not sys.stdin.isatty() or not sys.stdout.isatty():
        return 0
    def show_server() -> None:
        for key, value in dashboard.server.items():
            console.print(f"{key}: ", end="")
            console.print(value, markup=False, highlight=False)

    def show_sg07() -> None:
        if analysis is None:
            console.print("SG07 summary unavailable. Use --sg07-analysis-json.")
        else:
            print_sg07_analysis(analysis, console)

    actions = (
        MenuAction("d", "Dashboard", lambda: print_dashboard(dashboard, console)),
        MenuAction("i", "Server information", show_server),
        MenuAction("v", "Inventory", lambda: print_inventory(inventory, console)),
        MenuAction("a", "SG02 coverage", lambda: print_inventory_assurance(inventory, console)),
        MenuAction("r", "Risks & Index", lambda: print_security(security, console)),
        MenuAction("c", "Comparison", lambda: print_comparison(compare(before, after), console)),
        MenuAction("h", "History", lambda: print_history(history, console)),
        MenuAction("l", "License", lambda: print_license(license_data, console)),
        MenuAction("y", "Lynis", lambda: print_lynis(lynis, console)),
        MenuAction("e", "Read-only E2E", lambda: print_e2e(inventory, lynis, console)),
        MenuAction("g", "SG07 summary", show_sg07),
        MenuAction("t", "Readiness", lambda: print_integration_check(
            assess_readiness(inventory, analysis), console)),
        MenuAction("o", "Audit overview", lambda: print_audit_overview(
            build_audit_overview(inventory, analysis, verification_result, evidence_status), console)),
    )
    return NavigationMenu(actions).run(console)
