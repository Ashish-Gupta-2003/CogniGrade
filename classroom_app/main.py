from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import os
import logging

from classroom_app.database import engine, get_db, Base
from classroom_app.routers import auth, classes, enrollments, notifications, announcements, dashboard, files
from classroom_app.utils.security import get_current_user_from_cookie
from classroom_app.config import settings
from classroom_app.models.classes import Classroom, Enrollment
from classroom_app.models.users import User

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    docs_url=None,  # Disable docs in production
    redoc_url=None  # Disable redoc in production
)

# Configure CORS
origins = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Setup static files
static_path = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_path), name="static")

# Setup uploads directory
uploads_path = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(uploads_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=uploads_path), name="uploads")

templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

# Include routers
app.include_router(auth.router)
app.include_router(enrollments.router)
app.include_router(files.router)
app.include_router(classes.router)
app.include_router(notifications.router)
app.include_router(announcements.router)
app.include_router(dashboard.router)

@app.get("/")
async def root(request: Request, db: Session = Depends(get_db)):
    """
    Root route that redirects based on authentication status
    """
    user = await get_current_user_from_cookie(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=303)
    return RedirectResponse(url="/auth/login", status_code=303)

@app.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.PROJECT_VERSION}

# Add custom middleware for request handling
@app.middleware("http")
async def custom_middleware(request: Request, call_next):
    try:
        response = await call_next(request)
        # Add no-cache headers for authenticated routes
        if request.url.path not in ["/static", "/uploads"] and not request.url.path.startswith(("/static/", "/uploads/")):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response
    except Exception as e:
        logger.error(f"Error in middleware: {str(e)}", exc_info=True)
        raise

# Run the application
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("classroom_app.main:app", host="0.0.0.0", port=8000, reload=True)