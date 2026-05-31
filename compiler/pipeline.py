"""
Compiler Pipeline — Main Orchestrator

Coordinates all 5 stages of the compilation pipeline:
  Stage 1 (Lexer): Intent Extraction
  Stage 2 (Parser): System Design
  Stage 3 (CodeGen): Schema Generation
  Stage 4 (Linker): Cross-Layer Consistency
  Stage 5 (Optimizer): Refinement

Tracks metrics across all stages and handles failures gracefully.
"""

import json
import time
import logging
from typing import Optional
from dataclasses import dataclass, field

from schemas.intent import IntentGraph
from schemas.architecture import AppArchitecture
from schemas.app_config import CompiledApp, CompilationMetrics
from llm.client import GroqClient
from compiler.stage1_lexer import run_lexer
from compiler.stage2_parser import run_parser
from compiler.stage3_codegen import run_codegen
from compiler.stage4_linker import run_linker, ConsistencyReport
from compiler.stage5_optimizer import run_optimizer
from validation.validator import validate_compiled_app
from validation.repair import RepairEngine

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Complete result from the compilation pipeline."""
    success: bool
    compiled_app: Optional[CompiledApp] = None
    intent: Optional[IntentGraph] = None
    architecture: Optional[AppArchitecture] = None
    consistency_report: Optional[ConsistencyReport] = None
    metrics: Optional[CompilationMetrics] = None
    error: Optional[str] = None
    stage_reached: int = 0

    def to_dict(self) -> dict:
        result = {
            "success": self.success,
            "stage_reached": self.stage_reached,
            "error": self.error,
        }
        if self.compiled_app:
            result["compiled_app"] = json.loads(self.compiled_app.model_dump_json())
        if self.intent:
            result["intent"] = json.loads(self.intent.model_dump_json())
        if self.architecture:
            result["architecture"] = json.loads(self.architecture.model_dump_json())
        if self.consistency_report:
            result["consistency_report"] = {
                "is_consistent": self.consistency_report.is_consistent,
                "checks_performed": self.consistency_report.checks_performed,
                "errors_found": self.consistency_report.errors_found,
                "warnings_found": self.consistency_report.warnings_found,
                "issues": [
                    {
                        "severity": i.severity,
                        "layer": i.layer,
                        "description": i.description,
                        "fix_suggestion": i.fix_suggestion,
                    }
                    for i in self.consistency_report.issues
                ],
            }
        if self.metrics:
            result["metrics"] = json.loads(self.metrics.model_dump_json())
        return result


class CompilerPipeline:
    """
    Main compiler pipeline orchestrator.

    Runs all 5 stages sequentially, tracking metrics and handling
    failures with the repair engine.
    """

    def __init__(self, groq_api_key: Optional[str] = None):
        self.client = GroqClient()
        self.repair_engine = RepairEngine(self.client)

    def compile(
        self,
        user_prompt: str,
        on_stage_update: Optional[callable] = None,
    ) -> PipelineResult:
        """
        Run the full compilation pipeline on a user prompt.

        Args:
            user_prompt: Natural language application description
            on_stage_update: Optional callback(stage_num, stage_name, status)

        Returns:
            PipelineResult with all outputs and metrics
        """
        logger.info(f"Starting compilation pipeline for prompt: {user_prompt[:100]}...")
        start_time = time.time()
        stage_latencies = {}
        total_retries = 0
        total_repairs = 0
        all_llm_metrics = []

        def notify(stage: int, name: str, status: str):
            if on_stage_update:
                on_stage_update(stage, name, status)

        result = PipelineResult(success=False)

        try:
            # ---------------------------------------------------------------
            # Stage 1: LEXER — Intent Extraction
            # ---------------------------------------------------------------
            notify(1, "Lexer", "running")
            stage_start = time.time()
            try:
                intent, metrics = run_lexer(self.client, user_prompt)
                result.intent = intent
                result.stage_reached = 1
                all_llm_metrics.append(metrics)
                stage_latencies["stage1_lexer"] = (time.time() - stage_start) * 1000
                total_retries += metrics.retries
                notify(1, "Lexer", "complete")
            except Exception as e:
                notify(1, "Lexer", "failed")
                result.error = f"Stage 1 (Lexer) failed: {str(e)}"
                logger.error(result.error)
                return result

            # ---------------------------------------------------------------
            # Stage 2: PARSER — System Design
            # ---------------------------------------------------------------
            notify(2, "Parser", "running")
            stage_start = time.time()
            try:
                architecture, metrics = run_parser(self.client, intent)
                result.architecture = architecture
                result.stage_reached = 2
                all_llm_metrics.append(metrics)
                stage_latencies["stage2_parser"] = (time.time() - stage_start) * 1000
                total_retries += metrics.retries
                notify(2, "Parser", "complete")
            except Exception as e:
                notify(2, "Parser", "failed")
                result.error = f"Stage 2 (Parser) failed: {str(e)}"
                logger.error(result.error)
                return result

            # ---------------------------------------------------------------
            # Stage 3: CODE GENERATOR — Schema Generation
            # ---------------------------------------------------------------
            notify(3, "CodeGen", "running")
            stage_start = time.time()
            try:
                db_schema, api_schema, ui_schema, auth_schema, codegen_metrics = (
                    run_codegen(self.client, architecture)
                )
                result.stage_reached = 3
                all_llm_metrics.extend(codegen_metrics)
                stage_latencies["stage3_codegen"] = (time.time() - stage_start) * 1000
                for m in codegen_metrics:
                    total_retries += m.retries
                notify(3, "CodeGen", "complete")
            except Exception as e:
                notify(3, "CodeGen", "failed")
                result.error = f"Stage 3 (CodeGen) failed: {str(e)}"
                logger.error(result.error)
                return result

            # ---------------------------------------------------------------
            # Stage 4: LINKER — Cross-Layer Consistency
            # ---------------------------------------------------------------
            notify(4, "Linker", "running")
            stage_start = time.time()
            try:
                consistency_report = run_linker(db_schema, api_schema, ui_schema, auth_schema)
                result.consistency_report = consistency_report
                result.stage_reached = 4
                stage_latencies["stage4_linker"] = (time.time() - stage_start) * 1000
                notify(4, "Linker", "complete")
            except Exception as e:
                notify(4, "Linker", "failed")
                result.error = f"Stage 4 (Linker) failed: {str(e)}"
                logger.error(result.error)
                return result

            # ---------------------------------------------------------------
            # Stage 5: OPTIMIZER — Refinement
            # ---------------------------------------------------------------
            notify(5, "Optimizer", "running")
            stage_start = time.time()
            try:
                assumptions = [a.assumption for a in intent.assumptions]
                compiled_app, opt_metrics = run_optimizer(
                    self.client, db_schema, api_schema, ui_schema, auth_schema,
                    consistency_report, assumptions
                )
                result.stage_reached = 5
                all_llm_metrics.extend(opt_metrics)
                stage_latencies["stage5_optimizer"] = (time.time() - stage_start) * 1000
                for m in opt_metrics:
                    total_retries += m.retries
                notify(5, "Optimizer", "complete")
            except Exception as e:
                notify(5, "Optimizer", "failed")
                # Even if optimizer fails, we can still produce output
                logger.warning(f"Stage 5 (Optimizer) failed: {e}. Assembling without optimization.")
                compiled_app = CompiledApp(
                    app_name=ui_schema.app_name,
                    app_description=f"AI-compiled application: {ui_schema.app_name}",
                    db_schema=db_schema,
                    api_schema=api_schema,
                    ui_schema=ui_schema,
                    auth_schema=auth_schema,
                    assumptions=[a.assumption for a in intent.assumptions],
                    warnings=[f"Optimizer stage failed: {str(e)}"],
                )

            # ---------------------------------------------------------------
            # Final Validation
            # ---------------------------------------------------------------
            validation_result = validate_compiled_app(compiled_app)
            if not validation_result.is_valid:
                logger.warning(f"Final validation found {len(validation_result.errors)} errors. Attempting repair...")
                try:
                    compiled_app, repair_metrics = self.repair_engine.repair_compiled_app(
                        compiled_app, validation_result
                    )
                    total_repairs += 1
                    if repair_metrics:
                        all_llm_metrics.extend(repair_metrics)
                except Exception as e:
                    logger.warning(f"Repair failed: {e}. Proceeding with current output.")
                    compiled_app.warnings.append(f"Validation repair failed: {str(e)}")

            # ---------------------------------------------------------------
            # Compile Metrics
            # ---------------------------------------------------------------
            total_elapsed = (time.time() - start_time) * 1000
            total_tokens = sum(m.total_tokens for m in all_llm_metrics)
            total_cost = sum(m.cost_usd for m in all_llm_metrics)

            compiled_app.compilation_metrics = CompilationMetrics(
                total_latency_ms=total_elapsed,
                stage_latencies_ms=stage_latencies,
                total_tokens_used=total_tokens,
                total_retries=total_retries,
                repairs_performed=total_repairs,
                estimated_cost_usd=round(total_cost, 6),
            )

            result.compiled_app = compiled_app
            result.metrics = compiled_app.compilation_metrics
            result.success = True

            logger.info(
                f"Compilation complete! "
                f"{total_elapsed:.0f}ms | "
                f"{total_tokens} tokens | "
                f"${total_cost:.4f} | "
                f"{total_retries} retries | "
                f"{total_repairs} repairs"
            )

        except Exception as e:
            result.error = f"Pipeline error: {str(e)}"
            logger.error(result.error, exc_info=True)

        return result
