from fastapi import APIRouter, Depends, HTTPException, status, Request, Form, File, UploadFile
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel
import os
import shortuuid
import logging

from classroom_app.database import get_db
from classroom_app.models.classes import Classroom, Enrollment, Assignment, Submission, Announcement, Role, EnrollmentStatus, Exam, AssignmentStatus
from classroom_app.models.users import User
from classroom_app.utils.security import get_current_user_required

def parse_datetime(dt_str: str) -> datetime:
    """Parse datetime string to datetime object with UTC timezone."""
    try:
        # datetime-local input comes in format: YYYY-MM-DDTHH:mm
        dt = datetime.strptime(dt_str, '%Y-%m-%dT%H:%M')
        dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError) as e:
        raise ValueError(f"Invalid datetime format: {dt_str}. Expected format: YYYY-MM-DDTHH:mm") from e

logger = logging.getLogger(__name__)
router = APIRouter(tags=["classes"])
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"))

class EnrollmentCreate(BaseModel):
    role: str = Role.STUDENT  # "student" or "ta"

class AssignmentCreate(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: Optional[str] = None
    points_possible: Optional[int] = None

class SubmissionCreate(BaseModel):
    content: str

class GradeSubmission(BaseModel):
    grade: int
    feedback: Optional[str] = None

class AnnouncementCreate(BaseModel):
    title: str
    content: str

class ExamCreate(BaseModel):
    title: str
    description: Optional[str] = None
    exam_date: Optional[str] = None
    duration_minutes: Optional[int] = None
    points_possible: Optional[int] = None

@router.get("/dashboard")
async def dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    if current_user.is_professor:
        teaching_courses = db.query(Classroom).filter(Classroom.owner_id == current_user.id).all()
        enrolled_courses = []
    else:
        enrolled_courses = db.query(Enrollment).filter(
            Enrollment.student_id == current_user.id,
            Enrollment.status == EnrollmentStatus.ACCEPTED,
            Enrollment.role == Role.STUDENT
        ).all()
        ta_enrollments = db.query(Enrollment).filter(
            Enrollment.student_id == current_user.id,
            Enrollment.status == EnrollmentStatus.ACCEPTED,
            Enrollment.role == Role.TA
        ).all()
        teaching_courses = [enrollment.classroom for enrollment in ta_enrollments]

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": current_user,
        "enrolled_courses": enrolled_courses,
        "teaching_courses": teaching_courses
    })

@router.get("/classes/create")
async def create_class_page(
    request: Request,
    current_user: User = Depends(get_current_user_required)
):
    try:
        if not current_user.is_professor:
            return RedirectResponse(url="/dashboard", status_code=303)
        return templates.TemplateResponse("create_class.html", {"request": request, "user": current_user})
    except Exception as e:
        logger.error(f"Error loading create class page: {str(e)}", exc_info=True)
        return templates.TemplateResponse("create_class.html", {
            "request": request,
            "user": current_user,
            "error": "An error occurred while loading the page"
        })

@router.post("/classes/create")
async def create_class(
    request: Request,
    name: str = Form(...),
    subject: str = Form(...),
    description: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        if not current_user.is_professor:
            raise HTTPException(status_code=403, detail="Only professors can create classes")

        new_class = Classroom(
            name=name,
            subject=subject,
            description=description,
            class_code=shortuuid.ShortUUID().random(length=6).upper(),
            owner_id=current_user.id,
            created_at=datetime.now(timezone.utc)
        )
        db.add(new_class)
        db.commit()
        db.refresh(new_class)
        
        logger.info(f"Class created: {new_class.name} by {current_user.email}")
        return RedirectResponse(url="/dashboard", status_code=303)
    except Exception as e:
        logger.error(f"Error creating class: {str(e)}", exc_info=True)
        return templates.TemplateResponse("create_class.html", {
            "request": request,
            "user": current_user,
            "error": "An error occurred while creating the class"
        })

@router.get("/classes/join-class")
async def join_class_page(
    request: Request,
    current_user: User = Depends(get_current_user_required)
):
    try:
        if current_user.is_professor:
            return RedirectResponse(url="/dashboard", status_code=303)
        return templates.TemplateResponse("join_class.html", {"request": request, "user": current_user})
    except Exception as e:
        logger.error(f"Error loading join class page: {str(e)}", exc_info=True)
        return templates.TemplateResponse("join_class.html", {
            "request": request,
            "user": current_user,
            "error": "An error occurred while loading the page"
        })

@router.post("/classes/join-class")
async def join_class(
    request: Request,
    class_code: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        classroom = db.query(Classroom).filter(Classroom.class_code == class_code.upper()).first()
        if not classroom:
            return templates.TemplateResponse("join_class.html", {"request": request, "user": current_user, "error": "Invalid class code"})

        existing_enrollment = db.query(Enrollment).filter(
            Enrollment.classroom_id == classroom.id,
            Enrollment.student_id == current_user.id
        ).first()

        if existing_enrollment:
            return templates.TemplateResponse("join_class.html", {"request": request, "user": current_user, "error": "You are already enrolled in this class"})

        enrollment = Enrollment(
            classroom_id=classroom.id,
            student_id=current_user.id,
            role=Role.STUDENT,
            status=EnrollmentStatus.ACCEPTED,
            enrolled_at=datetime.now(timezone.utc)
        )
        db.add(enrollment)
        db.commit()

        logger.info(f"User {current_user.email} joined class {classroom.name}")
        return RedirectResponse(url="/dashboard", status_code=303)
    except Exception as e:
        logger.error(f"Error joining class: {str(e)}", exc_info=True)
        return templates.TemplateResponse("join_class.html", {"request": request, "user": current_user, "error": "An error occurred while joining the class"})

@router.post("/classes/{class_id}/join")
async def join_class_by_id(
    class_id: int,
    enrollment: EnrollmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Class not found")

    existing_enrollment = db.query(Enrollment).filter(
        Enrollment.classroom_id == class_id,
        Enrollment.student_id == current_user.id
    ).first()
    
    if existing_enrollment:
        raise HTTPException(status_code=400, detail="Already enrolled in this class")

    if enrollment.role == Role.TA and not current_user.is_professor:
        owner_permission = classroom.owner_id == current_user.id
        if not owner_permission:
            raise HTTPException(status_code=403, detail="Only professors can directly become TAs")

    new_enrollment = Enrollment(
        student_id=current_user.id,
        classroom_id=class_id,
        role=enrollment.role,
        status=EnrollmentStatus.ACCEPTED if enrollment.role == Role.TA else EnrollmentStatus.PENDING
    )
    db.add(new_enrollment)
    db.commit()
    db.refresh(new_enrollment)
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@router.post("/classes/{class_id}/assignments")
async def create_assignment(
    class_id: int,
    assignment: AssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        logger.debug(f"Received assignment data: {assignment.dict()}")
        logger.debug(f"User ID: {current_user.id}, Is Professor: {current_user.is_professor}")
        
        classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Classroom not found")
        
        if current_user.is_professor:
            if classroom.owner_id != current_user.id:
                logger.warning(f"Professor {current_user.id} attempted to create assignment in class {class_id} owned by {classroom.owner_id}")
                raise HTTPException(status_code=403, detail="Only the professor who owns this class can create assignments")
        else:
            enrollment = db.query(Enrollment).filter(
                Enrollment.classroom_id == class_id,
                Enrollment.student_id == current_user.id,
                Enrollment.status == EnrollmentStatus.ACCEPTED,
                Enrollment.role == Role.TA
            ).first()
            if not enrollment:
                logger.warning(f"User {current_user.id} attempted to create assignment without proper role")
                raise HTTPException(status_code=403, detail="Only professors and TAs can create assignments")

        parsed_due_date = None
        if assignment.due_date:
            try:
                logger.debug(f"Parsing due date: {assignment.due_date}")
                parsed_due_date = parse_datetime(assignment.due_date)
                logger.debug(f"Parsed due date: {parsed_due_date}")
            except ValueError as e:
                logger.error(f"Date parsing error: {str(e)}")
                raise HTTPException(status_code=400, detail=str(e))

        try:
            new_assignment = Assignment(
                title=assignment.title,
                description=assignment.description,
                due_date=parsed_due_date,
                points_possible=assignment.points_possible,
                classroom_id=class_id,
                author_id=current_user.id
            )
            db.add(new_assignment)
            db.commit()
            db.refresh(new_assignment)
            logger.info(f"Successfully created assignment {new_assignment.id} in class {class_id}")
            return new_assignment
        except Exception as e:
            logger.error(f"Database error: {str(e)}")
            db.rollback()
            raise
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Error creating assignment: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"An error occurred while creating the assignment: {str(e)}")

@router.post("/assignments/{assignment_id}/submissions")
async def submit_assignment(
    assignment_id: int,
    content: str = Form(None),
    file: UploadFile = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found")

        enrollment = db.query(Enrollment).filter(
            Enrollment.classroom_id == assignment.classroom_id,
            Enrollment.student_id == current_user.id,
            Enrollment.status == EnrollmentStatus.ACCEPTED,
            Enrollment.role == Role.STUDENT
        ).first()
        if not enrollment:
            raise HTTPException(status_code=403, detail="Only enrolled students can submit assignments")

        file_path = None
        if file:
            upload_dir = f"uploads/assignments/{assignment_id}"
            os.makedirs(upload_dir, exist_ok=True)
            file_name = f"{current_user.id}_{file.filename}"
            file_path = os.path.join(upload_dir, file_name)
            with open(file_path, "wb") as f:
                f.write(await file.read())

        existing_submission = db.query(Submission).filter(
            Submission.assignment_id == assignment_id,
            Submission.student_id == current_user.id
        ).first()
        
        if existing_submission:
            existing_submission.content = content
            existing_submission.file_path = file_path
            existing_submission.status = AssignmentStatus.SUBMITTED
            new_submission = existing_submission
        else:
            new_submission = Submission(
                content=content,
                file_path=file_path,
                assignment_id=assignment_id,
                student_id=current_user.id,
                status=AssignmentStatus.SUBMITTED
            )
        db.add(new_submission)
        db.commit()
        db.refresh(new_submission)
        return new_submission
    except Exception as e:
        logger.error(f"Error submitting assignment: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while submitting the assignment")

@router.post("/submissions/{submission_id}/grade")
async def grade_submission(
    submission_id: int,
    grade_data: GradeSubmission,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        submission = db.query(Submission).filter(Submission.id == submission_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="Submission not found")

        assignment = db.query(Assignment).filter(Assignment.id == submission.assignment_id).first()
        enrollment = db.query(Enrollment).filter(
            Enrollment.classroom_id == assignment.classroom_id,
            Enrollment.student_id == current_user.id,
            Enrollment.status == EnrollmentStatus.ACCEPTED
        ).first()

        if not enrollment or (enrollment.role != Role.TA and not current_user.is_professor):
            raise HTTPException(status_code=403, detail="Only professors and TAs can grade submissions")

        if assignment.points_possible and grade_data.grade > assignment.points_possible:
            raise HTTPException(status_code=400, detail=f"Grade cannot exceed maximum points: {assignment.points_possible}")

        submission.grade = grade_data.grade
        submission.feedback = grade_data.feedback
        submission.graded_by_id = current_user.id
        submission.graded_at = datetime.now(timezone.utc)
        
        db.commit()
        db.refresh(submission)
        return submission
    except Exception as e:
        logger.error(f"Error grading submission: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while grading the submission")

@router.post("/classes/{class_id}/announcements")
async def create_announcement(
    class_id: int,
    announcement: AnnouncementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        logger.debug(f"Starting announcement creation with data: {announcement.dict()}")
        logger.debug(f"Class ID: {class_id}, User ID: {current_user.id}")
        
        classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Classroom not found")
        
        if current_user.is_professor:
            if classroom.owner_id != current_user.id:
                raise HTTPException(status_code=403, detail="Only the professor who owns this class can create announcements")
        else:
            enrollment = db.query(Enrollment).filter(
                Enrollment.classroom_id == class_id,
                Enrollment.student_id == current_user.id,
                Enrollment.status == EnrollmentStatus.ACCEPTED,
                Enrollment.role == Role.TA
            ).first()
            if not enrollment:
                raise HTTPException(status_code=403, detail="Only professors and TAs of this class can create announcements")

        new_announcement = Announcement(
            title=announcement.title,
            content=announcement.content,
            classroom_id=class_id,
            author_id=current_user.id
        )
        
        db.add(new_announcement)
        db.commit()
        db.refresh(new_announcement)
        return new_announcement
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Error creating announcement: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while creating the announcement")

@router.post("/classes/{class_id}/exams")
async def create_exam(
    class_id: int,
    exam: ExamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Class not found")

        enrollment = db.query(Enrollment).filter(
            Enrollment.classroom_id == class_id,
            Enrollment.student_id == current_user.id,
            Enrollment.status == EnrollmentStatus.ACCEPTED
        ).first()

        is_owner = classroom.owner_id == current_user.id
        if not (is_owner or (enrollment and enrollment.role == Role.TA)):
            raise HTTPException(status_code=403, detail="Only professors and TAs can create exams")

        exam_date = parse_datetime(exam.exam_date) if exam.exam_date else None

        new_exam = Exam(
            title=exam.title,
            description=exam.description,
            exam_date=exam_date,
            duration_minutes=exam.duration_minutes,
            points_possible=exam.points_possible,
            classroom_id=class_id,
            author_id=current_user.id,
            created_at=datetime.now(timezone.utc)
        )

        db.add(new_exam)
        db.commit()
        db.refresh(new_exam)

        logger.info(f"Exam created: {new_exam.title} for class {classroom.name} by {current_user.email}")
        return {"id": new_exam.id, "message": "Exam created successfully"}
    except ValueError as e:
        logger.error(f"Error creating exam: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating exam: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while creating the exam")

@router.post("/classes/{class_id}/exams/{exam_id}/upload")
async def upload_exam_file(
    class_id: int,
    exam_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Class not found")

        exam = db.query(Exam).filter(Exam.id == exam_id).first()
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found")

        enrollment = db.query(Enrollment).filter(
            Enrollment.classroom_id == class_id,
            Enrollment.student_id == current_user.id,
            Enrollment.status == EnrollmentStatus.ACCEPTED
        ).first()

        is_owner = classroom.owner_id == current_user.id
        if not (is_owner or (enrollment and enrollment.role == Role.TA)):
            raise HTTPException(status_code=403, detail="Only professors and TAs can upload exam files")

        upload_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads", "exams")
        os.makedirs(upload_dir, exist_ok=True)

        file_ext = os.path.splitext(file.filename)[1]
        unique_filename = f"exam_{exam_id}_{shortuuid.uuid()}{file_ext}"
        file_path = os.path.join(upload_dir, unique_filename)

        with open(file_path, "wb+") as file_object:
            file_object.write(await file.read())

        exam.answer_script_path = f"/uploads/exams/{unique_filename}"
        db.commit()

        logger.info(f"Exam file uploaded for exam {exam.title} by {current_user.email}")
        return {"message": "Exam file uploaded successfully"}
    except Exception as e:
        logger.error(f"Error uploading exam file: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while uploading the exam file")

@router.get("/class/{class_id}")
async def view_class(
    class_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        classroom = db.query(Classroom).filter(Classroom.id == class_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Class not found")

        is_owner = classroom.owner_id == current_user.id
        if is_owner:
            enrollment = None
            is_ta = False
        else:
            enrollment = db.query(Enrollment).filter(
                Enrollment.classroom_id == class_id,
                Enrollment.student_id == current_user.id,
                Enrollment.status == EnrollmentStatus.ACCEPTED
            ).first()
            if not enrollment:
                raise HTTPException(status_code=403, detail="Access denied")
            is_ta = enrollment.role == Role.TA

        announcements = db.query(Announcement).filter(Announcement.classroom_id == class_id).order_by(Announcement.created_at.desc()).all()
        assignments = db.query(Assignment).filter(Assignment.classroom_id == class_id).order_by(Assignment.created_at.desc()).all()
        exams = db.query(Exam).filter(Exam.classroom_id == class_id).order_by(Exam.created_at.desc()).all()
        ta_enrollments = db.query(Enrollment).filter(
            Enrollment.classroom_id == class_id,
            Enrollment.status == EnrollmentStatus.ACCEPTED,
            Enrollment.role == Role.TA
        ).all()
        student_enrollments = db.query(Enrollment).filter(
            Enrollment.classroom_id == class_id,
            Enrollment.status == EnrollmentStatus.ACCEPTED,
            Enrollment.role == Role.STUDENT
        ).all()

        is_teacher = is_owner or is_ta

        # Pass a lambda to retrieve a submission using the current db session
        return templates.TemplateResponse("class.html", {
            "request": request,
            "user": current_user,
            "classroom": classroom,
            "is_teacher": is_teacher,
            "is_ta": is_ta,
            "announcements": announcements,
            "assignments": assignments,
            "exams": exams,
            "ta_enrollments": ta_enrollments,
            "student_enrollments": student_enrollments,
            "get_submission": lambda student_id, assignment_id: get_submission(db, student_id, assignment_id)
        })
    except Exception as e:
        logger.error(f"Error loading class page: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while loading the class page")

@router.get("/assignments/{assignment_id}/submissions/{submission_id}")
async def view_submission(
    assignment_id: int,
    submission_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        submission = db.query(Submission).filter(Submission.id == submission_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="Submission not found")

        assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found")

        classroom = db.query(Classroom).filter(Classroom.id == assignment.classroom_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Class not found")

        is_owner = classroom.owner_id == current_user.id
        if not is_owner:
            enrollment = db.query(Enrollment).filter(
                Enrollment.classroom_id == classroom.id,
                Enrollment.student_id == current_user.id,
                Enrollment.status == EnrollmentStatus.ACCEPTED
            ).first()
            if not enrollment or (enrollment.role != Role.TA and current_user.id != submission.student_id):
                raise HTTPException(status_code=403, detail="Access denied")

        return templates.TemplateResponse("view_submission.html", {
            "request": request,
            "user": current_user,
            "submission": submission,
            "assignment": assignment,
            "classroom": classroom,
            "is_owner": is_owner
        })
    except Exception as e:
        logger.error(f"Error viewing submission: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while viewing the submission")

def get_submission(db: Session, student_id: int, assignment_id: int):
    return db.query(Submission).filter(
        Submission.student_id == student_id,
        Submission.assignment_id == assignment_id
    ).first()

@router.post("/assignments/{assignment_id}/question-paper")
async def upload_question_paper(
    assignment_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found")

        classroom = db.query(Classroom).filter(Classroom.id == assignment.classroom_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Class not found")

        # Fix: Convert IDs to strings for a safe comparison
        is_owner = str(classroom.owner_id) == str(current_user.id)
        if not is_owner:
            enrollment = db.query(Enrollment).filter(
                Enrollment.classroom_id == classroom.id,
                Enrollment.student_id == current_user.id,
                Enrollment.status == EnrollmentStatus.ACCEPTED,
                Enrollment.role == Role.TA
            ).first()
            if not enrollment:
                raise HTTPException(status_code=403, detail="Only professors and TAs can upload question papers")

        # Create directory if it doesn't exist (using an absolute path if needed)
        upload_dir = os.path.join("uploads", "assignments", str(assignment_id))
        os.makedirs(upload_dir, exist_ok=True)

        # Save file with a unique name
        file_ext = os.path.splitext(file.filename)[1]
        unique_filename = f"question_paper_{shortuuid.uuid()}{file_ext}"
        file_path = os.path.join(upload_dir, unique_filename)

        # Write file
        with open(file_path, "wb+") as file_object:
            file_object.write(await file.read())

        # Update assignment with file path
        assignment.question_paper_path = os.path.join("/uploads/assignments", str(assignment_id), unique_filename)
        db.commit()

        return {"message": "Question paper uploaded successfully"}

    except Exception as e:
        logger.error(f"Error uploading question paper: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while uploading the question paper")

@router.post("/assignments/{assignment_id}/marking-scheme")
async def upload_marking_scheme(
    assignment_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    try:
        assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found")

        classroom = db.query(Classroom).filter(Classroom.id == assignment.classroom_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Class not found")

        # Check permissions
        is_owner = classroom.owner_id == current_user.id
        if not is_owner:
            enrollment = db.query(Enrollment).filter(
                Enrollment.classroom_id == classroom.id,
                Enrollment.student_id == current_user.id,
                Enrollment.status == EnrollmentStatus.ACCEPTED,
                Enrollment.role == Role.TA
            ).first()
            if not enrollment:
                raise HTTPException(status_code=403, detail="Only professors and TAs can upload marking schemes")

        # Create directory if it doesn't exist
        upload_dir = os.path.join("uploads", "assignments", str(assignment_id))
        os.makedirs(upload_dir, exist_ok=True)

        # Save file with unique name
        file_ext = os.path.splitext(file.filename)[1]
        unique_filename = f"marking_scheme_{shortuuid.uuid()}{file_ext}"
        file_path = os.path.join(upload_dir, unique_filename)

        # Write file
        with open(file_path, "wb+") as file_object:
            file_object.write(await file.read())

        # Update assignment with file path
        assignment.marking_scheme_path = os.path.join("/uploads/assignments", str(assignment_id), unique_filename)
        db.commit()

        return {"message": "Marking scheme uploaded successfully"}

    except Exception as e:
        logger.error(f"Error uploading marking scheme: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred while uploading the marking scheme")
