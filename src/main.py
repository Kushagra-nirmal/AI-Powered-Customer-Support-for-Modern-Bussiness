"""This file contains the main application entry point."""

import asyncio
import os
import sys

if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass
    try:
        import uvicorn.loops.asyncio
        uvicorn.loops.asyncio.asyncio_loop_factory = lambda use_subprocess=False: asyncio.SelectorEventLoop
    except Exception:
        pass

from contextlib import asynccontextmanager

from datetime import datetime
from typing import (
    Any,
    Dict,
)

from dotenv import load_dotenv
from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from langfuse import Langfuse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.interface.router import api_router
from src.mcp_server.mcp_router import router as mcp_router
from src.agent.multi_agent.orchestrator import orchestrator
from src.config.settings import settings
from src.system.rate_limit import limiter
from src.system.logs import logger
from src.system.telemetry import setup_metrics
from src.system.middleware import (
    LoggingContextMiddleware,
    MetricsMiddleware,
)
from src.data.db_manager import db_manager

# Load environment variables
load_dotenv()

# Initialize Langfuse only when valid credentials are provided
_langfuse_pk = os.getenv("LANGFUSE_PUBLIC_KEY", "")
_langfuse_sk = os.getenv("LANGFUSE_SECRET_KEY", "")
if _langfuse_pk and not _langfuse_pk.startswith("dummy") and _langfuse_sk and not _langfuse_sk.startswith("dummy"):
    langfuse = Langfuse(
        public_key=_langfuse_pk,
        secret_key=_langfuse_sk,
        host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
    )
else:
    langfuse = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application startup and shutdown events."""
    logger.info(
        "application_startup",
        project_name=settings.PROJECT_NAME,
        version=settings.VERSION,
        api_prefix=settings.API_V1_STR,
    )
    yield
    logger.info("application_shutdown")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=settings.DESCRIPTION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# Set up Prometheus metrics
setup_metrics(app)

# Add logging context middleware (must be added before other middleware to capture context)
app.add_middleware(LoggingContextMiddleware)

# Add custom metrics middleware
app.add_middleware(MetricsMiddleware)

# Set up rate limiter exception handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# Add validation exception handler
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors from request data.

    Args:
        request: The request that caused the validation error
        exc: The validation error

    Returns:
        JSONResponse: A formatted error response
    """
    # Log the validation error
    logger.error(
        "validation_error",
        client_host=request.client.host if request.client else "unknown",
        path=request.url.path,
        errors=str(exc.errors()),
    )

    # Format the errors to be more user-friendly
    formatted_errors = []
    for error in exc.errors():
        loc = " -> ".join([str(loc_part) for loc_part in error["loc"] if loc_part != "body"])
        formatted_errors.append({"field": loc, "message": error["msg"]})

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation error", "errors": formatted_errors},
    )


# Set up CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router at both /api/v1 and /api so all frontend requests resolve seamlessly
app.include_router(api_router, prefix="/api/v1")
app.include_router(api_router, prefix="/api")

# Include Production-Grade MCP Server endpoints (/mcp, /.well-known/mcp-server)
app.include_router(mcp_router)


@app.post("/api/v1/copilot/run", tags=["copilot"])
@app.post("/api/copilot/run", tags=["copilot"])
async def run_copilot(request: Request):
    """Run the 4-Agent Support Copilot (Planner -> Retriever -> Synthesizer -> Critic)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    query = body.get("query", "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="Missing 'query' parameter")
    return await orchestrator.execute(query=query)

# Static files directory (landing page assets) + React portal build.
# The React app in frontend/ is the only UI; the legacy single-file static
# portal lives in archive/legacy-static-ui/ and is not served.
_static_dir = os.path.join(os.path.dirname(__file__), "static")
_frontend_dist = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist"
)
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")
_assets_dir = os.path.join(_frontend_dist, "assets")
if os.path.isdir(_assets_dir):
    app.mount("/assets", StaticFiles(directory=_assets_dir), name="frontend-assets")


def _portal_response():
    """Serve the built React portal, or the landing page if not built yet."""
    index = os.path.join(_frontend_dist, "index.html")
    if os.path.exists(index):
        return FileResponse(index)
    return FileResponse(os.path.join(_static_dir, "landing.html"))


@app.get("/landing", include_in_schema=False)
@app.get("/landing.html", include_in_schema=False)
async def landing_page():
    """Serve the easy and reliable simple landing page."""
    landing_path = os.path.join(_static_dir, "landing.html")
    if os.path.exists(landing_path):
        return FileResponse(landing_path)
    return _portal_response()


@app.get("/app", include_in_schema=False)
@app.get("/chat", include_in_schema=False)
@app.get("/portal", include_in_schema=False)
@app.get("/console", include_in_schema=False)
async def app_portal():
    """Serve the React customer support chat and operations portal."""
    return _portal_response()


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
async def frontend(request: Request):
    """Serve the clean landing page by default, or the chat/admin app if query ?app=1 is specified."""
    if request.query_params.get("app") in ("1", "true", "chat", "admin"):
        return _portal_response()
    landing_path = os.path.join(_static_dir, "landing.html")
    if os.path.exists(landing_path):
        return FileResponse(landing_path)
    return _portal_response()


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    """Return 204 No Content for favicon requests."""
    return Response(status_code=204)


@app.get("/.well-known/{path:path}", include_in_schema=False)
async def well_known(path: str):
    """Return 204 No Content for browser devtools probes unless it's mcp-server."""
    if path == "mcp-server":
        from src.mcp_server.mcp_router import mcp_capability_discovery
        return await mcp_capability_discovery()
    return Response(status_code=204)


@app.get("/api-info")
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["root"][0])
async def root(request: Request):
    """Root endpoint returning basic API information."""
    logger.info("root_endpoint_called")
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "healthy",
        "environment": settings.ENVIRONMENT.value,
        "swagger_url": "/docs",
        "redoc_url": "/redoc",
    }


@app.get("/health")
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["health"][0])
async def health_check(request: Request) -> Dict[str, Any]:
    """Health check endpoint with environment-specific information.

    Returns:
        Dict[str, Any]: Health status information
    """
    logger.info("health_check_called")

    # Check database connectivity
    db_healthy = await db_manager.health_check()

    response = {
        "status": "healthy" if db_healthy else "degraded",
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT.value,
        "components": {"api": "healthy", "database": "healthy" if db_healthy else "unhealthy"},
        "timestamp": datetime.now().isoformat(),
    }

    # If DB is unhealthy, set the appropriate status code
    status_code = status.HTTP_200_OK if db_healthy else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(content=response, status_code=status_code)
