from classroom_app.database import Base
from classroom_app.models.users import User, UserSettings, LoginHistory
from classroom_app.models.classes import (
    Classroom, Enrollment, Assignment, Submission, 
    Announcement, AnnouncementComment, Exam, ExamResult,
    Material, Query, QueryResponse,
    AssignmentStatus, EnrollmentStatus, Role
)
from classroom_app.models.notifications import Notification, NotificationType