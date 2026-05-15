"""FastAPI application for insurance marketing content compliance review."""
import json
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .models import ReviewRequest, ReviewResponse
from .rag import init_chroma, build_index
from .workflow import review_content
from .config import REGULATIONS_JSON

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize resources on startup."""
    # Initialize ChromaDB
    logger.info("Initializing ChromaDB...")
    init_chroma()

    # Build index if regulations file exists and collection is empty
    if os.path.exists(REGULATIONS_JSON):
        from .rag import _collection
        if _collection is not None and _collection.count() == 0:
            logger.info("Building regulation index from JSON...")
            try:
                count = await build_index(REGULATIONS_JSON)
                logger.info(f"Indexed {count} regulation articles")
            except Exception as e:
                logger.error(f"Failed to build index: {e}")
    else:
        logger.warning(f"Regulations file not found: {REGULATIONS_JSON}")

    yield

    # Cleanup (if needed)
    logger.info("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="Insurance Marketing Content Compliance Review",
    description="AI-powered compliance review system for insurance marketing content",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "compliance-review"}


@app.get("/api/evaluation")
async def get_evaluation():
    """Get evaluation report data."""
    report_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "data", "evaluation_report_full.json",
    )
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="Evaluation report not found. Run evaluation first.")
    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    # Also load test cases for display
    cases_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "data", "test_cases_full.json",
    )
    cases = []
    if os.path.exists(cases_path):
        with open(cases_path, "r", encoding="utf-8") as f:
            cases = json.load(f)

    return {"report": report, "cases": cases}


@app.post("/api/review", response_model=ReviewResponse)
async def review(request: ReviewRequest):
    """Review marketing content for compliance.

    Accepts text and/or image content for compliance review against
    insurance marketing regulations.
    """
    if not request.text and not request.image_base64:
        raise HTTPException(
            status_code=400,
            detail="Either 'text' or 'image_base64' must be provided",
        )

    try:
        result = await review_content(
            text=request.text,
            image_base64=request.image_base64,
            debug=request.debug,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Review failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Review failed: {str(e)}")


# Mount static files for frontend (must be last to avoid catching API routes)
frontend_dir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "frontend",
)
presentation_dir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "presentation",
)
if os.path.isdir(presentation_dir):
    app.mount("/presentation", StaticFiles(directory=presentation_dir, html=True), name="presentation")
if os.path.isdir(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
