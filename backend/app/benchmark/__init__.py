"""LoreLock Raw vs. Verified Benchmark & Telemetry exports."""

from backend.app.benchmark.runner import (
    BenchmarkSuiteResult,
    ComparisonBenchmarkRunner,
    ComparisonMode,
    ComparisonTurnResult,
    RawBaselineResult,
)
from backend.app.benchmark.scenarios import (
    PRESET_SCENARIOS,
    PresetScenario,
    get_preset_scenario,
)
from backend.app.benchmark.telemetry import (
    DashboardMetrics,
    ModeComparisonSummary,
    compute_dashboard_metrics,
    summarize_repair_counts,
)

__all__ = [
    "PRESET_SCENARIOS",
    "BenchmarkSuiteResult",
    "ComparisonBenchmarkRunner",
    "ComparisonMode",
    "ComparisonTurnResult",
    "DashboardMetrics",
    "ModeComparisonSummary",
    "PresetScenario",
    "RawBaselineResult",
    "compute_dashboard_metrics",
    "get_preset_scenario",
    "summarize_repair_counts",
]
