from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean, Enum
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import shortuuid
import enum
from classroom_app.database import Base

class AssignmentStatus(str, enum.Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    GRADED = "graded"
    LATE = "late"

class EnrollmentStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"

class Role(str, enum.Enum):
    STUDENT = "student"
    TA = "ta"
    PROFESSOR = "professor"

class Classroom(Base):
    __tablename__ = "classrooms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    class_code = Column(String, unique=True, index=True, default=lambda: shortuuid.ShortUUID().random(length=6).upper())
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    owner_id = Column(Integer, ForeignKey("users.id"))
    is_archived = Column(Boolean, default=False)

    # Relationships
    owner = relationship("User", back_populates="owned_classes")
    enrollments = relationship("Enrollment", back_populates="classroom", cascade="all, delete-orphan")
    assignments = relationship("Assignment", back_populates="classroom", cascade="all, delete-orphan")
    announcements = relationship("Announcement", back_populates="classroom", cascade="all, delete-orphan")
    exams = relationship("Exam", back_populates="classroom", cascade="all, delete-orphan")
    materials = relationship("Material", back_populates="classroom", cascade="all, delete-orphan")
    queries = relationship("Query", back_populates="classroom", cascade="all, delete-orphan")

class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    status = Column(Enum(EnrollmentStatus), default=EnrollmentStatus.PENDING)
    role = Column(Enum(Role), default=Role.STUDENT)
    joined_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_accessed = Column(DateTime, nullable=True)

    # Relationships
    student = relationship("User", back_populates="enrollments")
    classroom = relationship("Classroom", back_populates="enrollments")

class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    due_date = Column(DateTime, nullable=True)
    points_possible = Column(Integer, default=100)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    author_id = Column(Integer, ForeignKey("users.id"))
    question_paper_path = Column(String, nullable=True)
    marking_scheme_path = Column(String, nullable=True)
    attachment_path = Column(String, nullable=True)

    # Relationships
    classroom = relationship("Classroom", back_populates="assignments")
    author = relationship("User")
    submissions = relationship("Submission", back_populates="assignment", cascade="all, delete-orphan")

class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=True)
    file_path = Column(String, nullable=True)
    submitted_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    grade = Column(Integer, nullable=True)
    feedback = Column(Text, nullable=True)
    status = Column(Enum(AssignmentStatus), default=AssignmentStatus.PENDING)
    assignment_id = Column(Integer, ForeignKey("assignments.id"))
    student_id = Column(Integer, ForeignKey("users.id"))
    graded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    graded_at = Column(DateTime, nullable=True)

    # Relationships
    assignment = relationship("Assignment", back_populates="submissions")
    student = relationship("User", foreign_keys=[student_id])
    grader = relationship("User", foreign_keys=[graded_by])

class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, onupdate=lambda: datetime.now(timezone.utc))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    author_id = Column(Integer, ForeignKey("users.id"))
    attachment_path = Column(String, nullable=True)

    classroom = relationship("Classroom", back_populates="announcements")
    author = relationship("User")
    comments = relationship("AnnouncementComment", back_populates="announcement", cascade="all, delete-orphan")

class AnnouncementComment(Base):
    __tablename__ = "announcement_comments"
    
    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    announcement_id = Column(Integer, ForeignKey("announcements.id"))
    author_id = Column(Integer, ForeignKey("users.id"))
    
    announcement = relationship("Announcement", back_populates="comments")
    author = relationship("User")

class Exam(Base):
    __tablename__ = "exams"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    exam_date = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, nullable=True)
    points_possible = Column(Integer, default=100)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    author_id = Column(Integer, ForeignKey("users.id"))
    question_paper_path = Column(String, nullable=True)
    marking_scheme_path = Column(String, nullable=True)
    answer_script_path = Column(String, nullable=True)

    classroom = relationship("Classroom", back_populates="exams")
    author = relationship("User")
    results = relationship("ExamResult", back_populates="exam", cascade="all, delete-orphan")

class ExamResult(Base):
    __tablename__ = "exam_results"

    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id"))
    student_id = Column(Integer, ForeignKey("users.id"))
    marks_obtained = Column(Integer, nullable=True)
    feedback = Column(Text, nullable=True)
    graded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    graded_at = Column(DateTime, nullable=True)

    exam = relationship("Exam", back_populates="results")
    student = relationship("User", foreign_keys=[student_id])
    grader = relationship("User", foreign_keys=[graded_by])

class Material(Base):
    __tablename__ = "materials"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    file_path = Column(String, nullable=True)
    link_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    author_id = Column(Integer, ForeignKey("users.id"))
    
    classroom = relationship("Classroom", back_populates="materials")
    author = relationship("User")

class Query(Base):
    __tablename__ = "queries"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    is_public = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    student_id = Column(Integer, ForeignKey("users.id"))
    related_assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=True)
    related_announcement_id = Column(Integer, ForeignKey("announcements.id"), nullable=True)
    related_exam_id = Column(Integer, ForeignKey("exams.id"), nullable=True)
    
    classroom = relationship("Classroom", back_populates="queries")
    student = relationship("User")
    responses = relationship("QueryResponse", back_populates="query", cascade="all, delete-orphan")
    
class QueryResponse(Base):
    __tablename__ = "query_responses"
    
    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    query_id = Column(Integer, ForeignKey("queries.id"))
    author_id = Column(Integer, ForeignKey("users.id"))
    
    query = relationship("Query", back_populates="responses")
    author = relationship("User")