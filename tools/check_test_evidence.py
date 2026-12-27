"""Check pytest --junitxml for required passing modules and named cases."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_REPORT_BYTES = 16 * 1024 * 1024

MODULES = {
    "governance": {
        "tests.security.test_policy_watch",
        "tests.autonomy.test_federated_listener",
        "tests.security.test_distributed_policy",
        "tests.security.test_federated_tokens",
        "tests.autonomy.test_managed_governance",
        "tests.security.test_governance_journal",
        "tests.security.test_governance_report",
        "tests.security.test_managed_policy",
    },
    "capacity": {
        "tests.task_management.test_queue_capacity",
        "tests.task_management.test_queue_budget",
        "tests.operations.test_tenant_capacity",
    },
    "resilience": {
        "tests.task_management.test_executor_resilience",
        "tests.error.test_retry_resilience",
        "tests.error.test_breaker_resilience",
        "tests.autonomy.test_listener_resilience",
    },
    "contracts": {
        "tests.test_http_contract",
        "tests.test_request_contracts",
        "tests.autonomy.test_request_fields",
    },
    "identity": {
        "tests.security.test_access_token",
        "tests.security.test_access_policy",
        "tests.autonomy.test_enterprise_server",
    },
    "applications": {
        "tests.test_bot_cli",
        "tests.test_bot_engine",
        "tests.autonomy.test_invoice_guardrails",
        "tests.operations.test_operations_console",
        "tests.designer.test_server",
        "tests.connect.test_credentials",
    },
    "durable": {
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
        "tests.durable.test_registry",
        "tests.durable.test_graph",
        "tests.durable.test_operations",
        "tests.durable.test_installation",
        "tests.state.test_database_integrity",
        "tests.test_sqlite_integrity",
        "tests.durable.test_guard_authority",
        "tests.durable.test_guard_processes",
        "tests.durable.test_guard_step",
        "tests.durable.test_guard_trace",
        "tests.durable.test_guarded",
        "tests.durable.test_guarded_plan",
    },
}

REQUIRED_CASES = {
    "governance": {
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
    },
    "capacity": {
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
    },
    "resilience": {
        (
            "tests.autonomy.test_listener_resilience",
            "test_shutdown_blocks_restart_until_callback_returns",
        ),
        (
            "tests.task_management.test_executor_resilience",
            "test_restart_during_discovery_does_not_reassign_old_task",
        ),
        (
            "tests.error.test_breaker_resilience",
            "test_probe_exception_reopens_and_releases_capacity",
        ),
        (
            "tests.autonomy.test_listener_resilience",
            "test_deadline_interrupts_partial_body",
        ),
        (
            "tests.error.test_breaker_resilience",
            "test_late_success_cannot_close_a_new_probe_window",
        ),
        ("tests.autonomy.test_listener_resilience", "test_stalled_tls_recovers"),
        ("tests.error.test_retry_resilience", "test_backoff_boundaries"),
        (
            "tests.task_management.test_executor_resilience",
            "test_bounded_lazy_worker_and_concurrent_duplicates",
        ),
        (
            "tests.error.test_retry_resilience",
            "test_unrepresentable_sleep_does_not_replay",
        ),
        (
            "tests.task_management.test_executor_resilience",
            "test_stop_interrupts_default_dependency_wait",
        ),
        ("tests.autonomy.test_listener_resilience", "test_overload_and_recovery"),
    },
    "contracts": {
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
    },
    "identity": {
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
    },
    "applications": {
        ("tests.autonomy.test_invoice_guardrails", "test_manual_then_payment"),
        (
            "tests.autonomy.test_invoice_guardrails",
            "test_amendment_requires_fresh_review",
        ),
    },
    "durable": {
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
    },
}


def _passing_cases(report: Path) -> set[tuple[str, str]]:
    with report.open("rb") as stream:
        data = stream.read(MAX_REPORT_BYTES + 1)
    if len(data) > MAX_REPORT_BYTES or b"<!DOCTYPE" in data or b"\0" in data:
        raise ValueError("expected pytest UTF-8 XML up to 16 MiB without a DTD")
    root = ET.fromstring(data.decode("utf-8"))
    if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
        raise ValueError("expected a single pytest suite")
    suite = root[0]
    # Only accept the default pytest xunit2 shape. A second source of
    # outcomes or counts can contradict an otherwise successful report.
    allowed = {
        "name",
        "tests",
        "errors",
        "failures",
        "skipped",
        "time",
        "timestamp",
        "hostname",
    }
    if root.attrib.keys() - {"name"} or suite.attrib.keys() - allowed:
        raise ValueError("unexpected pytest summary attributes")
    if any((text or "").strip() for text in (root.text, suite.text, suite.tail)):
        raise ValueError("unexpected pytest summary text")
    if not len(suite) or suite.get("tests") != str(len(suite)):
        raise ValueError("empty suite or inconsistent test count")
    for counter in ("skipped", "failures", "errors"):
        if suite.get(counter) != "0":
            raise ValueError(f"expected {counter}=0")

    # Default pytest XML emits empty testcase elements for passes. Reject
    # unexpected outcome tags even if the summary claims a clean run.
    passed = set()
    for case in suite:
        module, name = case.get("classname", ""), case.get("name", "")
        if case.tag != "testcase" or not module.strip() or not name.strip():
            raise ValueError("expected a named pytest case")
        if (
            len(case)
            or case.attrib.keys() - {"classname", "name", "time"}
            or (case.text or "").strip()
            or (case.tail or "").strip()
        ):
            raise ValueError("nonpassing or unexpected testcase content")
        passed.add((module, name))
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=MODULES)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        passed = _passing_cases(args.report)
    except (OSError, ET.ParseError, ValueError) as exc:
        print(f"Invalid {args.profile} evidence: {exc}", file=sys.stderr)
        return 1
    missing = MODULES[args.profile] - {module for module, _ in passed}
    missing.update(
        f"{module}.{name}" for module, name in REQUIRED_CASES[args.profile] - passed
    )
    if missing:
        print("Missing passing evidence:", ", ".join(sorted(missing)), file=sys.stderr)
        return 1
    print(f"{args.profile}: {len(passed)} distinct passing tests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
