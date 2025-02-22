from sqlalchemy.orm import Session
from classroom_app.models.classes import Enrollment, Role

def verify_user_access(user, classroom_id: int, allowed_roles: list[Role], db: Session) -> bool:
    """
    Verify if a user has access to a classroom with the specified roles.
    
    Args:
        user: The user to check access for
        classroom_id: The ID of the classroom
        allowed_roles: List of roles that are allowed access
        db: Database session
        
    Returns:
        bool: True if user has access, False otherwise
    """
    if not user:
        return False
        
    enrollment = db.query(Enrollment).filter(
        Enrollment.student_id == user.id,
        Enrollment.classroom_id == classroom_id,
        Enrollment.status == "accepted"
    ).first()
    
    if not enrollment:
        return False
        
    return enrollment.role in allowed_roles
