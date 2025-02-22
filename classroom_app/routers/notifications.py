from fastapi import APIRouter, Request, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import os

from classroom_app.database import get_db
from classroom_app.models.notifications import Notification
from classroom_app.models.classes import Classroom, Enrollment, Role, EnrollmentStatus
from classroom_app.models.users import User
from classroom_app.utils.security import get_current_user_required

router = APIRouter(tags=["notifications"])
templates = Jinja2Templates(directory=os.path.join("classroom_app", "templates"))

@router.get("/notifications")
async def get_notifications(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    notifications = (
        db.query(Notification)
        .filter(Notification.recipient_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return templates.TemplateResponse("notifications.html", {"request": request, "user": current_user, "notifications": notifications})

@router.get("/notifications/count")
async def get_unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    count = db.query(Notification).filter(Notification.recipient_id == current_user.id, Notification.read == False).count()
    return {"count": count}

@router.post("/notifications/{notification_id}/read")
async def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification or notification.recipient_id != current_user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    
    notification.read = True
    db.commit()
    
    if notification.action_url:
        return RedirectResponse(url=notification.action_url, status_code=303)
    return RedirectResponse(url="/notifications", status_code=303)

@router.post("/notifications/read-all")
async def mark_all_as_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    db.query(Notification).filter(Notification.recipient_id == current_user.id, Notification.read == False).update({"read": True})
    db.commit()
    return RedirectResponse(url="/notifications", status_code=303)

@router.post("/invite-student")
async def invite_student(
    class_id: int,
    email: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
    if not classroom or classroom.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    student = db.query(User).filter(User.email == email, User.is_professor == False).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    existing_enrollment = db.query(Enrollment).filter(
        Enrollment.student_id == student.id,
        Enrollment.classroom_id == classroom.id
    ).first()
    
    if existing_enrollment:
        if existing_enrollment.status == EnrollmentStatus.ACCEPTED:
            raise HTTPException(status_code=400, detail="Student already enrolled")
        elif existing_enrollment.status == EnrollmentStatus.PENDING:
            raise HTTPException(status_code=400, detail="Invitation already pending")
        else:
            existing_enrollment.status = EnrollmentStatus.PENDING
            db.commit()
    else:
        new_enrollment = Enrollment(
            student_id=student.id,
            classroom_id=classroom.id,
            status=EnrollmentStatus.PENDING
        )
        db.add(new_enrollment)
        db.commit()
    
    notification = Notification(
        type="class_invitation",
        title="Class Invitation",
        message=f"{current_user.full_name} has invited you to join {classroom.name}",
        sender_id=current_user.id,
        recipient_id=student.id,
        classroom_id=classroom.id,
        action_url=f"/enrollments/respond/{classroom.id}",
        created_at=datetime.now(timezone.utc)
    )
    db.add(notification)
    db.commit()
    
    return {"status": "success", "message": "Invitation sent"}
