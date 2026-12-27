"""Exercise the evidence gate using pytest XML and deliberately broken reports."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

CHECK = Path(__file__).parents[1] / "tools/check_test_evidence.py"
MODULES = {
    "governance": (
        "tests.security.test_policy_watch",
        "tests.autonomy.test_federated_listener",
        "tests.security.test_distributed_policy",
        "tests.security.test_federated_tokens",
        "tests.autonomy.test_managed_governance",
        "tests.security.test_governance_journal",
        "tests.security.test_governance_report",
        "tests.security.test_managed_policy",
    ),
    "capacity": (
        "tests.task_management.test_queue_capacity",
        "tests.task_management.test_queue_budget",
        "tests.operations.test_tenant_capacity",
    ),
    "resilience": (
        "tests.autonomy.test_listener_resilience",
        "tests.error.test_breaker_resilience",
        "tests.error.test_retry_resilience",
        "tests.task_management.test_executor_resilience",
    ),
    "contracts": (
        "tests.test_http_contract",
        "tests.test_request_contracts",
        "tests.autonomy.test_request_fields",
    ),
    "identity": (
        "tests.security.test_access_token",
        "tests.security.test_access_policy",
        "tests.autonomy.test_enterprise_server",
    ),
    "applications": (
        "tests.test_bot_cli",
        "tests.test_bot_engine",
        "tests.autonomy.test_invoice_guardrails",
        "tests.operations.test_operations_console",
        "tests.designer.test_server",
        "tests.connect.test_credentials",
    ),
    "durable": (
        "tests.durable.test_governance_console",
        "tests.durable.test_governance_recovery",
        "tests.durable.test_policy_changes",
        "tests.durable.test_policy_authority",
        "tests.durable.test_policy_nodes",
        "tests.durable.test_assurance_failover",
        "tests.durable.test_assurance_restore",
        "tests.durable.test_assurance_gate",
        "tests.durable.test_assurance_partition",
        "tests.durable.test_assurance_rolling",
        "tests.durable.test_connection_capacity",
        "tests.durable.test_capacity_burst",
        "tests.broker.test_fleet_rotation",
        "tests.monitoring.test_resume",
        "tests.durable.test_conditional",
        "tests.durable.test_custody",
        "tests.durable.test_failover",
        "tests.durable.test_rollback",
        "tests.durable.test_graph",
        "tests.durable.test_registry",
        "tests.durable.test_operations",
        "tests.durable.test_installation",
        "tests.state.test_database_integrity",
        "tests.test_sqlite_integrity",
        *(
            f"tests.durable.{path.stem}"
            for path in sorted(
                Path(__file__).with_name("durable").glob("test_guard*.py")
            )
        ),
    ),
}


REQUIRED_CASES = {
    "governance": (
        (
            "tests.security.test_policy_watch",
            "test_compare_shows_exact_changes_and_order",
        ),
        (
            "tests.security.test_policy_watch",
            "test_dashboard_propagates_outage[current]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_dashboard_propagates_outage[report]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_dashboard_redacts_detects_drift_and_counts_live_expiry",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[array]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[bad_tenant]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[boolean_expiry]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[boolean_version]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[depth]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[duplicate_grant]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[duplicate_rule]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[duplicate_subject]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[duplicate_tenant]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[empty]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[extra]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[grants]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[method]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[nan]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[path]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[rules]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[scope]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[unknown_key]",
        ),
        (
            "tests.security.test_policy_watch",
            "test_load_rejects_malformed_snapshot[zero_version]",
        ),
        ("tests.security.test_policy_watch", "test_load_round_trip_and_size_boundary"),
        (
            "tests.security.test_policy_watch",
            "test_offboard_removes_every_client_and_preserves_unrelated_grants",
        ),
        ("tests.security.test_policy_watch", "test_tenant_mismatch_rejected_before_io"),
        (
            "tests.autonomy.test_federated_listener",
            "test_federated_reviewer_and_live_policy",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_each_check_pulls_and_only_decisions_record",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_expiry_during_acknowledgement[150]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_expiry_during_acknowledgement[200]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_foreign_simulation_cannot_use_local_grant",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_foreign_tenant_rejected_before_io",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_invalid_snapshot_denied_before_evidence",
        ),
        ("tests.security.test_distributed_policy", "test_missing_evidence_denies"),
        ("tests.security.test_distributed_policy", "test_no_cache_on_failure"),
        (
            "tests.security.test_distributed_policy",
            "test_review_failure_recorded_as_preflight_denial",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_simulation_parity_without_io[grant0-assignment0-True]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_simulation_parity_without_io[grant1-None-False]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_simulation_parity_without_io[grant2-assignment2-False]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_simulation_parity_without_io[grant3-assignment3-False]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_simulation_parity_without_io[grant4-assignment4-False]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_simulation_parity_without_io[grant5-assignment5-False]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_stale_or_failed_acknowledgement[1]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_stale_or_failed_acknowledgement[False]",
        ),
        (
            "tests.security.test_distributed_policy",
            "test_stale_or_failed_acknowledgement[result2]",
        ),
        (
            "tests.security.test_federated_tokens",
            "test_explicit_binding_and_live_revocation",
        ),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change0]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change1]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change2]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change3]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change4]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change5]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change6]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change7]"),
        ("tests.security.test_federated_tokens", "test_invalid_configuration[change8]"),
        ("tests.security.test_federated_tokens", "test_mislabelled_issuer"),
        ("tests.security.test_federated_tokens", "test_rotate_only_selected_issuer"),
        (
            "tests.security.test_federated_tokens",
            "test_untrusted_input_never_reaches_status_provider",
        ),
        (
            "tests.autonomy.test_managed_governance",
            "test_listener_full_journal_blocks_approval_and_preserves_evidence",
        ),
        (
            "tests.autonomy.test_managed_governance",
            "test_listener_rejects_foreign_policy_without_cross_tenant_evidence",
        ),
        (
            "tests.autonomy.test_managed_governance",
            "test_listener_requires_independent_review",
        ),
        (
            "tests.security.test_governance_journal",
            "test_journal_pseudonyms_survive_restart",
        ),
        (
            "tests.security.test_governance_journal",
            "test_journal_rejects_configuration_drift",
        ),
        (
            "tests.security.test_governance_journal",
            "test_journal_rejects_invalid_inputs",
        ),
        ("tests.security.test_governance_journal", "test_journal_rejects_schema_drift"),
        ("tests.security.test_governance_journal", "test_journal_rejects_store_loss"),
        (
            "tests.security.test_governance_journal",
            "test_journal_retention_and_capacity",
        ),
        ("tests.security.test_governance_journal", "test_journal_serializes_capacity"),
        (
            "tests.security.test_governance_report",
            "test_report_only_aggregates_retained_decisions",
        ),
        (
            "tests.security.test_governance_report",
            "test_unavailable_journal_never_reports_empty",
        ),
        (
            "tests.security.test_managed_policy",
            "test_change_during_review_denies[False]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_change_during_review_denies[True]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_competing_replacements_install_one_version",
        ),
        ("tests.security.test_managed_policy", "test_exact_identity_route_and_scope"),
        (
            "tests.security.test_managed_policy",
            "test_expiry_during_record_blocks_dispatch",
        ),
        (
            "tests.security.test_managed_policy",
            "test_independent_assignment_rechecked[None]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_independent_assignment_rechecked[assignment1]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_independent_assignment_rechecked[assignment2]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_independent_assignment_rechecked[assignment3]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_independent_assignment_rechecked[assignment4]",
        ),
        (
            "tests.security.test_managed_policy",
            "test_journal_exception_denies_without_disclosing_details",
        ),
        (
            "tests.security.test_managed_policy",
            "test_one_grant_must_satisfy_every_condition",
        ),
        ("tests.security.test_managed_policy", "test_rejects_invalid_configuration"),
        (
            "tests.security.test_managed_policy",
            "test_replacement_is_monotonic_and_atomic",
        ),
        (
            "tests.security.test_managed_policy",
            "test_review_flag_only_for_verified_assignment",
        ),
    ),
    "capacity": (
        (
            "tests.task_management.test_queue_capacity",
            "test_cancellation_and_direct_assignment_release_exactly_one_slot",
        ),
        (
            "tests.task_management.test_queue_capacity",
            "test_warm_miss_avoids_heap_scan_and_new_work_rechecks_capabilities",
        ),
        (
            "tests.task_management.test_queue_capacity",
            "test_type_cache_is_bounded_and_status_restoration_invalidates_it",
        ),
        ("tests.task_management.test_queue_budget", "test_selective_poll_budget"),
        (
            "tests.operations.test_tenant_capacity",
            "test_weighted_concurrent_requests_share_only_host_tenant",
        ),
        (
            "tests.operations.test_tenant_capacity",
            "test_health_concurrency_and_rate_are_independent",
        ),
    ),
    "resilience": (
        ("tests.autonomy.test_listener_resilience", "test_overload_and_recovery"),
        (
            "tests.autonomy.test_listener_resilience",
            "test_deadline_interrupts_partial_body",
        ),
        ("tests.autonomy.test_listener_resilience", "test_stalled_tls_recovers"),
        (
            "tests.autonomy.test_listener_resilience",
            "test_shutdown_blocks_restart_until_callback_returns",
        ),
        (
            "tests.error.test_breaker_resilience",
            "test_probe_exception_reopens_and_releases_capacity",
        ),
        (
            "tests.error.test_breaker_resilience",
            "test_late_success_cannot_close_a_new_probe_window",
        ),
        ("tests.error.test_retry_resilience", "test_backoff_boundaries"),
        (
            "tests.error.test_retry_resilience",
            "test_unrepresentable_sleep_does_not_replay",
        ),
        (
            "tests.task_management.test_executor_resilience",
            "test_bounded_lazy_worker_and_concurrent_duplicates",
        ),
        (
            "tests.task_management.test_executor_resilience",
            "test_stop_interrupts_default_dependency_wait",
        ),
        (
            "tests.task_management.test_executor_resilience",
            "test_restart_during_discovery_does_not_reassign_old_task",
        ),
    ),
    "contracts": (
        ("tests.test_request_contracts", "test_request_boundary[local]"),
        ("tests.test_request_contracts", "test_request_boundary[enterprise]"),
        ("tests.test_request_contracts", "test_request_boundary[designer]"),
        ("tests.test_request_contracts", "test_request_boundary[web]"),
        ("tests.test_request_contracts", "test_request_boundary[platform]"),
        (
            "tests.test_request_contracts",
            "test_enterprise_field_denials_precede_admission",
        ),
        ("tests.test_request_contracts", "test_local_body_and_auth_before_dispatch"),
    ),
    "identity": (
        (
            "tests.autonomy.test_enterprise_server",
            "test_bound_identity_and_live_revocation",
        ),
        (
            "tests.autonomy.test_enterprise_server",
            "test_decision_denials_leave_pending_and_review_is_attributed",
        ),
        (
            "tests.autonomy.test_enterprise_server",
            "test_actor_binding_and_changed_permission",
        ),
        (
            "tests.autonomy.test_enterprise_server",
            "test_revocation_at_body_boundary_blocks_mutation",
        ),
    ),
    "applications": (
        ("tests.autonomy.test_invoice_guardrails", "test_manual_then_payment"),
        (
            "tests.autonomy.test_invoice_guardrails",
            "test_amendment_requires_fresh_review",
        ),
    ),
    "durable": (
        (
            "tests.durable.test_governance_console",
            "test_console_review_and_offboarding",
        ),
        ("tests.durable.test_governance_console", "test_watch_stops_on_first_drift"),
        ("tests.durable.test_governance_recovery", "test_governance_recovery"),
        (
            "tests.durable.test_policy_changes",
            "test_concurrent_approval_rejects_stale_base",
        ),
        (
            "tests.durable.test_policy_changes",
            "test_exact_publication_rejection_and_replay",
        ),
        ("tests.durable.test_policy_changes", "test_expiry_and_cleanup"),
        (
            "tests.durable.test_policy_changes",
            "test_reject_unsafe_assignment_and_inputs",
        ),
        ("tests.durable.test_policy_changes", "test_restricted_logins_and_self_review"),
        (
            "tests.durable.test_policy_changes",
            "test_runtime_login_cannot_operate_after_assignment",
        ),
        (
            "tests.durable.test_policy_changes",
            "test_sql_checks_session_even_with_inherited_permissions",
        ),
        (
            "tests.durable.test_policy_changes",
            "test_sql_rejects_invalid_drafts_without_changing_policy",
        ),
        ("tests.durable.test_policy_authority", "test_binding_and_snapshot_validation"),
        ("tests.durable.test_policy_authority", "test_concurrent_publish_and_capacity"),
        (
            "tests.durable.test_policy_authority",
            "test_reject_preexisting_authority_and_invalid_snapshot",
        ),
        (
            "tests.durable.test_policy_authority",
            "test_runtime_privileges_and_retention",
        ),
        ("tests.durable.test_policy_nodes", "test_revocation_across_running_nodes"),
        (
            "tests.durable.test_assurance_failover",
            "test_candidate_receipt_mismatch_prevents_promotion",
        ),
        (
            "tests.durable.test_assurance_restore",
            "test_restore_copy_verified_again_before_start",
        ),
        ("tests.durable.test_assurance_gate", "test_complete_lab_evidence"),
        (
            "tests.durable.test_assurance_partition",
            "test_stale_writes_invalidate_partition_result[renew_task]",
        ),
        (
            "tests.durable.test_assurance_rolling",
            "test_rolling_refuses_lost_incumbent_during_startup",
        ),
        ("tests.durable.test_connection_capacity", "test_bound_and_drain"),
        ("tests.durable.test_connection_capacity", "test_worker_session_reuse"),
        (
            "tests.durable.test_connection_capacity",
            "test_reset_restores_session_defaults",
        ),
        (
            "tests.durable.test_connection_capacity",
            "test_cleanup_preserves_uncertain_outcome",
        ),
        ("tests.durable.test_capacity_burst", "test_two_process_capacity[fresh]"),
        ("tests.durable.test_capacity_burst", "test_two_process_capacity[pooled]"),
        ("tests.durable.test_installation", "test_upgrade_rolls_back_ddl_and_history"),
        ("tests.durable.test_installation", "test_schema_drift_rejected[future]"),
        (
            "tests.state.test_database_integrity",
            "test_independent_writers_have_one_winner[set]",
        ),
        (
            "tests.state.test_database_integrity",
            "test_failed_write_rolls_back_row_and_version",
        ),
        (
            "tests.test_sqlite_integrity",
            "test_invalid_store_unchanged[partial-versions]",
        ),
        (
            "tests.durable.test_guarded",
            "test_concurrent_review_and_resume_dispatch_once",
        ),
        ("tests.durable.test_guarded", "test_expired_approval_requires_a_new_request"),
        (
            "tests.durable.test_guard_processes",
            "test_new_process_can_consume_persistent_review[resume]",
        ),
        (
            "tests.durable.test_guard_processes",
            "test_new_process_can_consume_persistent_review[race]",
        ),
    ),
}


def _run(profile: str, report: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECK), profile, str(report)],
        capture_output=True,
        text=True,
        timeout=10,
    )


def _report(profile: str = "applications") -> ET.Element:
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", failures="0", errors="0", skipped="0")
    for module in MODULES[profile]:
        ET.SubElement(suite, "testcase", classname=module, name="test_example")
    for module, name in REQUIRED_CASES[profile]:
        ET.SubElement(suite, "testcase", classname=module, name=name)
    suite.set("tests", str(len(suite)))
    return root


@pytest.mark.parametrize("profile", MODULES)
def test_every_required_module_must_match_exactly(tmp_path: Path, profile: str) -> None:
    report = tmp_path / "results.xml"
    root = _report(profile)
    ET.ElementTree(root).write(report)
    assert _run(profile, report).returncode == 0
    for module in MODULES[profile]:
        root = _report(profile)
        for case in root[0]:
            if case.get("classname") == module:
                case.set("classname", "other." + module)
        ET.ElementTree(root).write(report)
        result = _run(profile, report)
        assert result.returncode == 1 and module in result.stderr
    for module, name in REQUIRED_CASES[profile]:
        root = _report(profile)
        for case in root[0]:
            if case.get("name") == name:
                case.set("classname", "other." + module)
        ET.ElementTree(root).write(report)
        result = _run(profile, report)
        assert result.returncode == 1 and name in result.stderr


@pytest.mark.parametrize(
    "content",
    [
        None,
        "",
        "<",
        "<testsuites/>",
        "<testsuite/>",
        "<other/>",
        "<!DOCTYPE testsuites><testsuites/>",
        '<testsuites><testsuite tests="0" errors="0" '
        'skipped="0" failures="0"/></testsuites>',
    ],
)
def test_reject_missing_or_invalid_report(tmp_path: Path, content: str | None) -> None:
    report = tmp_path / "results.xml"
    if content is not None:
        report.write_text(content, encoding="utf-8")
    result = _run("applications", report)
    assert result.returncode == 1 and "Traceback" not in result.stderr


@pytest.mark.parametrize("outcome", ["failure", "error", "skipped"])
@pytest.mark.parametrize("summary_only", [True, False])
def test_reject_nonpassing_even_with_all_modules(
    tmp_path: Path, outcome: str, summary_only: bool
) -> None:
    root = _report()
    if summary_only:
        root[0].set("skipped" if outcome == "skipped" else outcome + "s", "1")
    else:
        ET.SubElement(root[0][0], outcome)
    report = tmp_path / "results.xml"
    ET.ElementTree(root).write(report)
    assert _run("applications", report).returncode == 1


@pytest.mark.parametrize(
    "attribute,value",
    [
        ("tests", "0"),
        ("tests", "NaN"),
        ("tests", "99"),
        ("errors", ""),
        ("name", " "),
        ("classname", "tests.test_bot_cli_shadow"),
        ("classname", "tests.test_bot_cli.TestFake"),
        ("status", "skipped"),
        ("result", "failed"),
    ],
)
def test_reject_malformed_evidence(tmp_path: Path, attribute: str, value: str) -> None:
    root = _report()
    node = root[0] if attribute in ("tests", "errors") else root[0][0]
    node.set(attribute, value)
    report = tmp_path / "results.xml"
    ET.ElementTree(root).write(report)
    assert _run("applications", report).returncode == 1


def test_real_pytest_report(tmp_path: Path) -> None:
    for module in MODULES["applications"]:
        source = tmp_path.joinpath(*module.split(".")).with_suffix(".py")
        source.parent.mkdir(parents=True, exist_ok=True)
        names = [
            "test_example",
            *(
                name
                for owner, name in REQUIRED_CASES["applications"]
                if owner == module
            ),
        ]
        source.write_text(
            "".join(f"def {name}(): assert 1 + 1 == 2\n" for name in names),
            encoding="utf-8",
        )
    report = tmp_path / "results.xml"
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", f"--junitxml={report}"],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
    assert _run("applications", report).returncode == 0


@pytest.mark.parametrize(
    "level,key,value",
    [
        ("root", "tests", "0"),
        ("root", "result", "skipped"),
        ("suite", "status", "failed"),
        ("case", "result", "error"),
        ("case", "skipped", "true"),
    ],
)
def test_reject_conflicting_outcomes(
    tmp_path: Path, level: str, key: str, value: str
) -> None:
    root = _report()
    node = {"root": root, "suite": root[0], "case": root[0][0]}[level]
    node.set(key, value)
    report = tmp_path / "results.xml"
    ET.ElementTree(root).write(report)
    assert _run("applications", report).returncode == 1
