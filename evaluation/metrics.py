"""
Evaluation Metrics — Computes aggregate statistics from evaluation runs.
"""

from typing import Any
from dataclasses import dataclass


@dataclass
class EvalMetrics:
    """Aggregated evaluation metrics."""
    total_prompts: int = 0
    successful: int = 0
    failed: int = 0
    success_rate: float = 0.0
    success_rate_real: float = 0.0
    success_rate_edge: float = 0.0
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    avg_retries: float = 0.0
    avg_repairs: float = 0.0
    avg_cost_usd: float = 0.0
    total_cost_usd: float = 0.0
    avg_tokens: float = 0.0
    failure_types: dict = None

    def __post_init__(self):
        if self.failure_types is None:
            self.failure_types = {}


def compute_metrics(results: list[dict]) -> EvalMetrics:
    """
    Compute aggregate metrics from a list of evaluation results.

    Each result dict should have:
      - success (bool)
      - category (str): "real" or "edge_case"
      - total_latency_ms (float)
      - retries (int)
      - repairs (int)
      - cost_usd (float)
      - tokens (int)
      - error (str, optional)
      - failure_type (str, optional)
    """
    metrics = EvalMetrics()
    metrics.total_prompts = len(results)

    if not results:
        return metrics

    successes = [r for r in results if r.get("success")]
    failures = [r for r in results if not r.get("success")]

    metrics.successful = len(successes)
    metrics.failed = len(failures)
    metrics.success_rate = len(successes) / len(results) * 100

    # Per-category success rates
    real_results = [r for r in results if r.get("category") == "real"]
    edge_results = [r for r in results if r.get("category") == "edge_case"]
    if real_results:
        metrics.success_rate_real = (
            len([r for r in real_results if r.get("success")]) / len(real_results) * 100
        )
    if edge_results:
        metrics.success_rate_edge = (
            len([r for r in edge_results if r.get("success")]) / len(edge_results) * 100
        )

    # Latency stats
    latencies = [r.get("total_latency_ms", 0) for r in results if r.get("success")]
    if latencies:
        latencies.sort()
        metrics.avg_latency_ms = sum(latencies) / len(latencies)
        metrics.p50_latency_ms = latencies[len(latencies) // 2]
        idx_95 = min(int(len(latencies) * 0.95), len(latencies) - 1)
        metrics.p95_latency_ms = latencies[idx_95]

    # Retries and repairs
    retries = [r.get("retries", 0) for r in results]
    repairs = [r.get("repairs", 0) for r in results]
    metrics.avg_retries = sum(retries) / len(retries) if retries else 0
    metrics.avg_repairs = sum(repairs) / len(repairs) if repairs else 0

    # Cost
    costs = [r.get("cost_usd", 0) for r in results]
    tokens = [r.get("tokens", 0) for r in results]
    metrics.avg_cost_usd = sum(costs) / len(costs) if costs else 0
    metrics.total_cost_usd = sum(costs)
    metrics.avg_tokens = sum(tokens) / len(tokens) if tokens else 0

    # Failure type distribution
    for r in failures:
        ft = r.get("failure_type", "unknown")
        metrics.failure_types[ft] = metrics.failure_types.get(ft, 0) + 1

    return metrics


def format_metrics_report(metrics: EvalMetrics) -> str:
    """Format metrics into a human-readable report string."""
    report = [
        "=" * 60,
        "  AI COMPILER — EVALUATION REPORT",
        "=" * 60,
        "",
        f"  Total Prompts:        {metrics.total_prompts}",
        f"  Successful:           {metrics.successful}",
        f"  Failed:               {metrics.failed}",
        f"  Overall Success Rate: {metrics.success_rate:.1f}%",
        f"  Real Prompt Success:  {metrics.success_rate_real:.1f}%",
        f"  Edge Case Success:    {metrics.success_rate_edge:.1f}%",
        "",
        "  --- Performance ---",
        f"  Avg Latency:          {metrics.avg_latency_ms:.0f}ms",
        f"  P50 Latency:          {metrics.p50_latency_ms:.0f}ms",
        f"  P95 Latency:          {metrics.p95_latency_ms:.0f}ms",
        "",
        "  --- Reliability ---",
        f"  Avg Retries/Request:  {metrics.avg_retries:.2f}",
        f"  Avg Repairs/Request:  {metrics.avg_repairs:.2f}",
        "",
        "  --- Cost ---",
        f"  Avg Cost/Request:     ${metrics.avg_cost_usd:.4f}",
        f"  Total Cost:           ${metrics.total_cost_usd:.4f}",
        f"  Avg Tokens/Request:   {metrics.avg_tokens:.0f}",
    ]

    if metrics.failure_types:
        report.append("")
        report.append("  --- Failure Types ---")
        for ft, count in sorted(metrics.failure_types.items(), key=lambda x: -x[1]):
            report.append(f"  {ft}: {count}")

    report.append("")
    report.append("=" * 60)
    return "\n".join(report)
