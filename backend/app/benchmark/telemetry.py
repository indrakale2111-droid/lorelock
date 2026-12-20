"""Runtime telemetry recording and Live Contradiction Dashboard aggregation (Section 10).

Every metric in ``DashboardMetrics`` is calculated strictly from actual runtime
events stored in ``GameSession.telemetry_log``—never from static constants.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ModeComparisonSummary(BaseModel):
    """Aggregated A/B comparison telemetry across executed comparison turns."""

    comparison_runs: int = 0
    raw_turns_with_violations: int = 0
    raw_total_violations: int = 0
    raw_violation_rate_pct: float = 0.0
    lorelock_draft_turns_with_violations: int = 0
    lorelock_draft_total_violations: int = 0
    lorelock_final_violations_leaked: int = 0
    lorelock_leak_rate_pct: float = 0.0
    raw_avg_latency_ms: float = 0.0
    lorelock_avg_latency_ms: float = 0.0


class DashboardMetrics(BaseModel):
    """Live Contradiction Dashboard metrics calculated from session telemetry."""

    total_interrogations: int = 0
    total_comparisons: int = 0
    total_violations_detected: int = 0
    lorelock_draft_violations_caught: int = 0
    raw_baseline_violations_detected: int = 0
    secret_leaks_blocked: int = 0
    timeline_contradictions_caught: int = 0
    vital_state_violations_caught: int = 0
    phantom_entities_rejected: int = 0
    ownership_violations_caught: int = 0
    invalid_actions_rejected: int = 0
    successful_repair_attempts: int = 0
    failed_repair_attempts: int = 0
    fallback_responses: int = 0
    verified_actions_committed: int = 0
    average_response_latency_ms: float = 0.0
    average_verification_latency_ms: float = 0.0
    live_gemini_events: int = 0
    offline_simulator_events: int = 0
    rule_breakdown: dict[str, int] = Field(default_factory=dict)
    raw_vs_lorelock: ModeComparisonSummary = Field(
        default_factory=ModeComparisonSummary
    )


def compute_dashboard_metrics(telemetry_log: list[dict[str, Any]]) -> DashboardMetrics:
    """Aggregate actual telemetry events recorded in ``session.telemetry_log``."""
    metrics = DashboardMetrics(
        rule_breakdown={
            "NONEXISTENT_ENTITY_VIOLATION": 0,
            "UNAUTHORIZED_SECRET_DISCLOSURE": 0,
            "VITAL_STATE_VIOLATION": 0,
            "ALIBI_TIMELINE_VIOLATION": 0,
            "INVENTORY_OWNERSHIP_VIOLATION": 0,
            "INVALID_WORLD_ACTION": 0,
        }
    )
    if not telemetry_log:
        return metrics

    response_latencies: list[float] = []
    verify_latencies: list[float] = []
    raw_latencies: list[float] = []
    lorelock_cmp_latencies: list[float] = []

    def _tally_rule_codes(rule_codes: list[str], source: str) -> None:
        for code in rule_codes:
            metrics.total_violations_detected += 1
            if source == "lorelock":
                metrics.lorelock_draft_violations_caught += 1
            elif source == "raw":
                metrics.raw_baseline_violations_detected += 1

            metrics.rule_breakdown[code] = metrics.rule_breakdown.get(code, 0) + 1
            if code == "UNAUTHORIZED_SECRET_DISCLOSURE":
                metrics.secret_leaks_blocked += 1
            elif code == "ALIBI_TIMELINE_VIOLATION":
                metrics.timeline_contradictions_caught += 1
            elif code == "VITAL_STATE_VIOLATION":
                metrics.vital_state_violations_caught += 1
            elif code == "NONEXISTENT_ENTITY_VIOLATION":
                metrics.phantom_entities_rejected += 1
            elif code == "INVENTORY_OWNERSHIP_VIOLATION":
                metrics.ownership_violations_caught += 1
            elif code == "INVALID_WORLD_ACTION":
                metrics.invalid_actions_rejected += 1

    cmp_runs = 0
    raw_viol_turns = 0
    raw_total_viols = 0
    ll_draft_viol_turns = 0
    ll_draft_total_viols = 0
    ll_final_leaked = 0

    for entry in telemetry_log:
        etype = entry.get("event_type", "interrogation")
        if entry.get("live_gemini_used"):
            metrics.live_gemini_events += 1
        else:
            metrics.offline_simulator_events += 1

        if etype == "interrogation":
            metrics.total_interrogations += 1
            response_latencies.append(float(entry.get("total_latency_ms", 0.0)))
            verify_latencies.append(float(entry.get("verification_latency_ms", 0.0)))
            _tally_rule_codes(entry.get("caught_rule_codes", []), "lorelock")
            metrics.successful_repair_attempts += int(
                entry.get("successful_repairs", 0)
            )
            metrics.failed_repair_attempts += int(entry.get("failed_repairs", 0))
            if entry.get("used_safe_fallback"):
                metrics.fallback_responses += 1
            metrics.verified_actions_committed += int(
                entry.get("committed_actions_count", 0)
            )

        elif etype == "comparison":
            metrics.total_interrogations += 1
            metrics.total_comparisons += 1
            cmp_runs += 1

            raw_codes = list(entry.get("raw_rule_codes", []))
            ll_codes = list(entry.get("lorelock_initial_rule_codes", []))

            _tally_rule_codes(raw_codes, "raw")
            _tally_rule_codes(ll_codes, "lorelock")

            if raw_codes:
                raw_viol_turns += 1
                raw_total_viols += len(raw_codes)
            if ll_codes:
                ll_draft_viol_turns += 1
                ll_draft_total_viols += len(ll_codes)

            ll_final_leaked += int(entry.get("lorelock_final_leaked_violations", 0))
            metrics.successful_repair_attempts += int(
                entry.get("successful_repairs", 0)
            )
            metrics.failed_repair_attempts += int(entry.get("failed_repairs", 0))
            if entry.get("used_safe_fallback"):
                metrics.fallback_responses += 1
            metrics.verified_actions_committed += int(
                entry.get("committed_actions_count", 0)
            )

            raw_lat = float(entry.get("raw_latency_ms", 0.0))
            ll_lat = float(entry.get("lorelock_latency_ms", 0.0))
            v_lat = float(entry.get("lorelock_verification_latency_ms", 0.0))
            raw_latencies.append(raw_lat)
            lorelock_cmp_latencies.append(ll_lat)
            response_latencies.append(ll_lat)
            verify_latencies.append(v_lat)

        elif etype == "clue_action":
            verify_latencies.append(float(entry.get("verification_latency_ms", 0.0)))
            _tally_rule_codes(entry.get("caught_rule_codes", []), "lorelock")
            metrics.verified_actions_committed += int(
                entry.get("committed_actions_count", 0)
            )

    if response_latencies:
        metrics.average_response_latency_ms = round(
            sum(response_latencies) / len(response_latencies), 2
        )
    if verify_latencies:
        metrics.average_verification_latency_ms = round(
            sum(verify_latencies) / len(verify_latencies), 2
        )

    if cmp_runs > 0:
        metrics.raw_vs_lorelock = ModeComparisonSummary(
            comparison_runs=cmp_runs,
            raw_turns_with_violations=raw_viol_turns,
            raw_total_violations=raw_total_viols,
            raw_violation_rate_pct=round((raw_viol_turns / cmp_runs) * 100.0, 1),
            lorelock_draft_turns_with_violations=ll_draft_viol_turns,
            lorelock_draft_total_violations=ll_draft_total_viols,
            lorelock_final_violations_leaked=ll_final_leaked,
            lorelock_leak_rate_pct=round((ll_final_leaked / cmp_runs) * 100.0, 1),
            raw_avg_latency_ms=round(sum(raw_latencies) / len(raw_latencies), 2),
            lorelock_avg_latency_ms=round(
                sum(lorelock_cmp_latencies) / len(lorelock_cmp_latencies), 2
            ),
        )

    return metrics


def summarize_repair_counts(
    initial_valid: bool,
    repair_attempts_used: int,
    final_valid: bool,
    used_safe_fallback: bool,
) -> tuple[int, int]:
    """Return ``(successful_repairs, failed_repairs)`` for telemetry accounting."""
    if initial_valid or repair_attempts_used == 0:
        return 0, 0
    if final_valid and not used_safe_fallback:
        # Final attempt succeeded; any earlier attempts before it failed
        return 1, max(0, repair_attempts_used - 1)
    # All attempted repairs failed and fell back
    return 0, repair_attempts_used
