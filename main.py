"""
AI Compiler — FastAPI Backend

Entry point for the web application.
Serves the frontend and exposes API endpoints for:
  - /api/compile — Run the compiler pipeline on a prompt
  - /api/preview/{session_id} — Get the generated app HTML
  - /api/evaluate — Run the evaluation suite
  - /api/evaluate/single — Run a single prompt evaluation
"""

import json
import uuid
import logging
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ai_compiler")

app = FastAPI(
    title="AI Compiler",
    description="Natural Language → Working Application Compiler",
    version="1.0.0",
)

# CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store for generated apps (session_id → HTML)
generated_apps: dict[str, str] = {}
compile_results: dict[str, dict] = {}


# ---- Request/Response Models ----

class CompileRequest(BaseModel):
    prompt: str


class EvalSingleRequest(BaseModel):
    prompt: str
    name: str = "custom"


# ---- API Endpoints ----

@app.post("/api/compile")
async def compile_prompt(request: CompileRequest):
    """
    Run the full compilation pipeline on a natural language prompt.
    Returns the compiled app config + metrics.
    """
    if not request.prompt or len(request.prompt.strip()) < 3:
        raise HTTPException(status_code=400, detail="Prompt must be at least 3 characters")

    try:
        from compiler.pipeline import CompilerPipeline
        from runtime.generator import AppGenerator

        pipeline = CompilerPipeline()
        result = pipeline.compile(request.prompt.strip())

        session_id = str(uuid.uuid4())[:8]
        response = result.to_dict()
        response["session_id"] = session_id

        # Generate runtime app if compilation succeeded
        if result.success and result.compiled_app:
            try:
                generator = AppGenerator(result.compiled_app)
                app_html = generator.generate()
                generated_apps[session_id] = app_html
                response["preview_available"] = True
            except Exception as e:
                logger.error(f"Runtime generation failed: {e}")
                response["preview_available"] = False
                response["preview_error"] = str(e)
        else:
            response["preview_available"] = False

        compile_results[session_id] = response
        return JSONResponse(content=response)

    except Exception as e:
        logger.error(f"Compilation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/preview/{session_id}")
async def get_preview(session_id: str):
    """Return the generated app HTML for preview."""
    if session_id not in generated_apps:
        raise HTTPException(status_code=404, detail="Preview not found. Run compilation first.")
    return HTMLResponse(content=generated_apps[session_id])


@app.post("/api/evaluate/single")
async def evaluate_single(request: EvalSingleRequest):
    """Run a single prompt through evaluation."""
    try:
        from evaluation.runner import EvaluationRunner

        runner = EvaluationRunner()
        result = runner.run_single({
            "id": f"custom_{uuid.uuid4().hex[:6]}",
            "category": "custom",
            "name": request.name,
            "prompt": request.prompt,
        })
        return JSONResponse(content=result)
    except Exception as e:
        logger.error(f"Evaluation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/evaluate")
async def run_evaluation():
    """Run the full evaluation suite (20 prompts). This takes a while."""
    try:
        from evaluation.runner import EvaluationRunner

        runner = EvaluationRunner()
        results = runner.run_all()
        return JSONResponse(content=results)
    except Exception as e:
        logger.error(f"Evaluation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    api_key_set = bool(os.getenv("GROQ_API_KEY"))
    return {
        "status": "ok",
        "groq_api_key_configured": api_key_set,
    }


# ---- Serve Frontend ----

# Mount static files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def serve_frontend():
    """Serve the main frontend page."""
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>AI Compiler</h1><p>Frontend not found. Place index.html in /static/</p>")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
