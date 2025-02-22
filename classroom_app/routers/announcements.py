from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import os

from classroom_app.database import get_db
from classroom_app.models.classes import Classroom, Announcement, Enrollment
from classroom_app.models.users import User
from classroom_app.utils.security import get_current_user_required

router = APIRouter(tags=["announcements"])
templates = Jinja2Templates(directory=os.path.join("classroom_app", "templates"))

@router.get("/classes/{class_id}/announcements")
async def view_announcements(
    class_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Class not found")
    announcements = db.query(Announcement).filter(
        Announcement.classroom_id == class_id
    ).order_by(Announcement.created_at.desc()).all()
    return templates.TemplateResponse(
        "announcements.html",
        {"request": request, "user": current_user, "classroom": classroom, "announcements": announcements}
    )

@router.post("/classes/{class_id}/announcements")
async def post_announcement(
    class_id: int,
    request: Request,
    content: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Class not found")
    # Only professor (owner) or TA can post announcements.
    is_ta = db.query(Enrollment).filter(
        Enrollment.classroom_id == class_id,
        Enrollment.student_id == current_user.id,
        Enrollment.status == "accepted",
        Enrollment.role == "ta"
    ).first()
    if classroom.owner_id != current_user.id and not is_ta:
        raise HTTPException(status_code=403, detail="Not authorized to post announcements")
    
    announcement = Announcement(
        content=content,
        classroom_id=class_id,
        author_id=current_user.id
    )
    db.add(announcement)
    db.commit()
    return RedirectResponse(url=f"/classes/{class_id}/announcements", status_code=303)
