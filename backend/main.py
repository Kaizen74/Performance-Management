"""
SGAA Backend API Server
FastAPI application for Strategic Goal Alignment Analyzer.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.access import router as access_router
from api.reviews import router as reviews_router
from api.routes import router

app = FastAPI(
    title="Strategic Goal Alignment Analyzer API",
    description="API for analyzing employee goals against organizational strategy",
    version="1.0.0",
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(access_router, prefix="/api")
app.include_router(router, prefix="/api")
app.include_router(reviews_router, prefix="/api")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "Strategic Goal Alignment Analyzer API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "app": "sgaa"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
