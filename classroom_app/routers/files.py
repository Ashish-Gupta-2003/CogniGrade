import os
import uuid
import aiofiles
from fastapi import APIRouter, File, UploadFile, Depends, HTTPException, BackgroundTasks, Request
from sqlalchemy.orm import Session
from typing import Optional

from classroom_app.database import get_db
from classroom_app.models.classes import Assignment, Exam, Submission, Role
from classroom_app.models.users import User
from classroom_app.utils.security import get_current_user_required
from classroom_app.utils.auth import verify_user_access

router = APIRouter(prefix="/files", tags=["files"])

UPLOAD_DIRECTORY = "./uploads"
if not os.path.exists(UPLOAD_DIRECTORY):
    os.makedirs(UPLOAD_DIRECTORY)

async def save_upload_file(upload_file: UploadFile, destination: str):
    async with aiofiles.open(destination, "wb") as out_file:
        while content := await upload_file.read(1024):  # read in chunks
            await out_file.write(content)

@router.post("/assignments/{assignment_id}/question-paper")
async def upload_assignment_question_paper(
    assignment_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    # Get assignment and verify access
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    # Only professors and TAs can upload question papers
    if not verify_user_access(current_user, assignment.classroom_id, [Role.PROFESSOR, Role.TA], db):
        raise HTTPException(status_code=403, detail="Not authorized")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIRECTORY, f"question_paper_{file_id}.{ext}")
    
    # Save file in background
    background_tasks.add_task(save_upload_file, file, file_path)
    
    # Update assignment
    assignment.question_paper_path = file_path
    db.commit()
    
    return {"message": "Question paper uploaded successfully"}

@router.post("/assignments/{assignment_id}/marking-scheme")
async def upload_assignment_marking_scheme(
    assignment_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    # Get assignment and verify access
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    # Only professors and TAs can upload marking schemes
    if not verify_user_access(current_user, assignment.classroom_id, [Role.PROFESSOR, Role.TA], db):
        raise HTTPException(status_code=403, detail="Not authorized")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIRECTORY, f"marking_scheme_{file_id}.{ext}")
    
    # Save file in background
    background_tasks.add_task(save_upload_file, file, file_path)
    
    # Update assignment
    assignment.marking_scheme_path = file_path
    db.commit()
    
    return {"message": "Marking scheme uploaded successfully"}

@router.post("/assignments/{assignment_id}/submission")
async def upload_assignment_submission(
    assignment_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    # Get assignment and verify access
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    # Verify student is enrolled in the class
    if not verify_user_access(current_user, assignment.classroom_id, [Role.STUDENT], db):
        raise HTTPException(status_code=403, detail="Not authorized")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIRECTORY, f"submission_{file_id}.{ext}")
    
    # Save file in background
    background_tasks.add_task(save_upload_file, file, file_path)
    
    # Create or update submission
    submission = db.query(Submission).filter(
        Submission.assignment_id == assignment_id,
        Submission.student_id == current_user.id
    ).first()
    
    if submission:
        submission.file_path = file_path
    else:
        submission = Submission(
            assignment_id=assignment_id,
            student_id=current_user.id,
            file_path=file_path
        )
        db.add(submission)
    
    db.commit()
    
    return {"message": "Assignment submitted successfully"}

@router.post("/exams/{exam_id}/question-paper")
async def upload_exam_question_paper(
    exam_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    # Get exam and verify access
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Only professors and TAs can upload question papers
    if not verify_user_access(current_user, exam.classroom_id, [Role.PROFESSOR, Role.TA], db):
        raise HTTPException(status_code=403, detail="Not authorized")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIRECTORY, f"exam_question_{file_id}.{ext}")
    
    # Save file in background
    background_tasks.add_task(save_upload_file, file, file_path)
    
    # Update exam
    exam.question_paper_path = file_path
    db.commit()
    
    return {"message": "Question paper uploaded successfully"}

@router.post("/exams/{exam_id}/marking-scheme")
async def upload_exam_marking_scheme(
    exam_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    # Get exam and verify access
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Only professors and TAs can upload marking schemes
    if not verify_user_access(current_user, exam.classroom_id, [Role.PROFESSOR, Role.TA], db):
        raise HTTPException(status_code=403, detail="Not authorized")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIRECTORY, f"exam_marking_{file_id}.{ext}")
    
    # Save file in background
    background_tasks.add_task(save_upload_file, file, file_path)
    
    # Update exam
    exam.marking_scheme_path = file_path
    db.commit()
    
    return {"message": "Marking scheme uploaded successfully"}

@router.post("/exams/{exam_id}/answer-script")
async def upload_exam_answer_script(
    exam_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_required)
):
    # Get exam and verify access
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Verify student is enrolled in the class
    if not verify_user_access(current_user, exam.classroom_id, [Role.STUDENT], db):
        raise HTTPException(status_code=403, detail="Not authorized")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIRECTORY, f"answer_script_{file_id}.{ext}")
    
    # Save file in background
    background_tasks.add_task(save_upload_file, file, file_path)
    
    # Update exam
    exam.answer_script_path = file_path
    db.commit()
    
    return {"message": "Answer script uploaded successfully"}
