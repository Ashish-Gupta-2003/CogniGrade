from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import os
import logging

from classroom_app.database import get_db
from classroom_app.utils.security import get_current_user_from_cookie
from classroom_app.models.classes import Classroom, Enrollment

logger = logging.getLogger(__name__)
router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"))

@router.get("/dashboard")
async def dashboard(request: Request, db: Session = Depends(get_db)):
    """Dashboard route that requires authentication"""
    user = await get_current_user_from_cookie(request, db)
    if not user:
        # If no valid user session, redirect to login with message
        response = RedirectResponse(
            url="/auth/login?message=Please log in to access the dashboard",
            status_code=303
        )
        # Add cache control headers to prevent caching
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    
    try:
        if user.is_professor:
            # Get classes where user is professor
            classes = db.query(Classroom).filter(Classroom.professor_id == user.id).all()
            response = templates.TemplateResponse(
                "dashboard_professor.html",
                {"request": request, "user": user, "classes": classes}
            )
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
            return response
        else:
            # Get classes where user is enrolled
            enrollments = (
                db.query(Enrollment)
                .filter(Enrollment.student_id == user.id)
                .join(Classroom)
                .all()
            )
            classes = [enrollment.classroom for enrollment in enrollments]
            
            if any(enrollment.is_ta for enrollment in enrollments):
                response = templates.TemplateResponse(
                    "dashboard_ta.html",
                    {"request": request, "user": user, "classes": classes}
                )
                response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
                response.headers["Pragma"] = "no-cache"
                response.headers["Expires"] = "0"
                return response
            else:
                response = templates.TemplateResponse(
                    "dashboard_student.html",
                    {"request": request, "user": user, "classes": classes}
                )
                response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
                response.headers["Pragma"] = "no-cache"
                response.headers["Expires"] = "0"
                return response
    except Exception as e:
        logger.error(f"Error in dashboard route: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
