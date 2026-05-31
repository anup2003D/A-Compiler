"""
Evaluation Runner — Runs the full evaluation suite across all test prompts.

Executes each prompt through the compiler pipeline, collects metrics,
and generates a summary report.
"""

import json
import time
import logging
from typing import Optional

from compiler.pipeline import CompilerPipeline
from evaluation.dataset import get_all_prompts, get_real_prompts, get_edge_case_prompts
from evaluation.metrics import compute_metrics, format_metrics_report, EvalMetrics

logger = logging.getLogger(__name__)


class EvaluationRunner:
    """Runs evaluation suite across test prompts."""

    def __init__(self):
        self.pipeline = CompilerPipeline()
        self.results: list[dict] = []

    def run_single(self, prompt_data: dict) -> dict:
        """
        Run a single prompt through the pipeline and collect metrics.

        Args:
            prompt_data: Dict with 'id', 'prompt', 'category', 'name'

        Returns:
            Dict with evaluation results
        """
        prompt_id = prompt_data["id"]
        prompt_text = prompt_data["prompt"]
        category = prompt_data.get("category", "unknown")

        logger.info(f"Evaluating [{prompt_id}] {prompt_data.get('name', '')}...")

        start_time = time.time()
        result_data = {
            "id": prompt_id,
            "name": prompt_data.get("name", ""),
            "category": category,
            "edge_type": prompt_data.get("edge_type", ""),
            "prompt": prompt_text,
            "success": False,
            "total_latency_ms": 0,
            "retries": 0,
            "repairs": 0,
            "cost_usd": 0,
            "tokens": 0,
            "stages_completed": 0,
            "error": None,
            "failure_type": None,
        }

        try:
            pipeline_result = self.pipeline.compile(prompt_text)
            elapsed = (time.time() - start_time) * 1000

            result_data["success"] = pipeline_result.success
            result_data["total_latency_ms"] = elapsed
            result_data["stages_completed"] = pipeline_result.stage_reached

            if pipeline_result.metrics:
                result_data["retries"] = pipeline_result.metrics.total_retries
                result_data["repairs"] = pipeline_result.metrics.repairs_performed
                result_data["cost_usd"] = pipeline_result.metrics.estimated_cost_usd
                result_data["tokens"] = pipeline_result.metrics.total_tokens_used

            if not pipeline_result.success:
                result_data["error"] = pipeline_result.error
                result_data["failure_type"] = self._classify_failure(pipeline_result.error)

            # Validate output completeness for successful runs
            if pipeline_result.success and pipeline_result.compiled_app:
                app = pipeline_result.compiled_app
                result_data["output_stats"] = {
                    "db_tables": len(app.db_schema.tables),
                    "api_endpoints": len(app.api_schema.endpoints),
                    "ui_pages": len(app.ui_schema.pages),
                    "auth_roles": len(app.auth_schema.roles),
                    "warnings": len(app.warnings),
                    "assumptions": len(app.assumptions),
                }

        except Exception as e:
            elapsed = (time.time() - start_time) * 1000
            result_data["total_latency_ms"] = elapsed
            result_data["error"] = str(e)
            result_data["failure_type"] = "exception"
            logger.error(f"  [{prompt_id}] Exception: {e}")

        status = "✓" if result_data["success"] else "✗"
        logger.info(
            f"  [{prompt_id}] {status} | "
            f"{result_data['total_latency_ms']:.0f}ms | "
            f"Stage {result_data['stages_completed']}/5"
        )

        self.results.append(result_data)
        return result_data

    def run_all(self, prompts: Optional[list[dict]] = None) -> dict:
        """
        Run evaluation on all prompts (or a subset).

        Returns:
            Dict with 'results' list and 'metrics' summary
        """
        if prompts is None:
            prompts = get_all_prompts()

        logger.info(f"Starting evaluation of {len(prompts)} prompts...")
        self.results = []

        for prompt_data in prompts:
            self.run_single(prompt_data)

        metrics = compute_metrics(self.results)
        report = format_metrics_report(metrics)
        logger.info(f"\n{report}")

        return {
            "results": self.results,
            "metrics": {
                "total_prompts": metrics.total_prompts,
                "successful": metrics.successful,
                "failed": metrics.failed,
                "success_rate": round(metrics.success_rate, 1),
                "success_rate_real": round(metrics.success_rate_real, 1),
                "success_rate_edge": round(metrics.success_rate_edge, 1),
                "avg_latency_ms": round(metrics.avg_latency_ms, 0),
                "p50_latency_ms": round(metrics.p50_latency_ms, 0),
                "p95_latency_ms": round(metrics.p95_latency_ms, 0),
                "avg_retries": round(metrics.avg_retries, 2),
                "avg_repairs": round(metrics.avg_repairs, 2),
                "avg_cost_usd": round(metrics.avg_cost_usd, 4),
                "total_cost_usd": round(metrics.total_cost_usd, 4),
                "avg_tokens": round(metrics.avg_tokens, 0),
                "failure_types": metrics.failure_types,
            },
            "report": report,
        }

    def _classify_failure(self, error: Optional[str]) -> str:
        """Classify the type of failure for metrics."""
        if not error:
            return "unknown"
        error_lower = error.lower()
        if "json" in error_lower or "parse" in error_lower:
            return "json_parse_error"
        elif "validation" in error_lower or "pydantic" in error_lower:
            return "schema_validation"
        elif "rate" in error_lower or "limit" in error_lower:
            return "rate_limited"
        elif "timeout" in error_lower:
            return "timeout"
        elif "token" in error_lower:
            return "token_limit"
        elif "stage 1" in error_lower:
            return "lexer_failure"
        elif "stage 2" in error_lower:
            return "parser_failure"
        elif "stage 3" in error_lower:
            return "codegen_failure"
        elif "stage 4" in error_lower:
            return "linker_failure"
        elif "stage 5" in error_lower:
            return "optimizer_failure"
        return "other"
