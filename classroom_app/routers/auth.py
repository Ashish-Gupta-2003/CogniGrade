from datetime import timedelta, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Form, status, Response
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import logging
import os

from classroom_app.config import settings
from classroom_app.database import get_db
from classroom_app.models.users import User
from classroom_app.utils.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user_from_cookie,
)
from classroom_app.utils.validators import validate_email, validate_password

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"))

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, db: Session = Depends(get_db)):
    try:
        # Check if user is already logged in
        user = await get_current_user_from_cookie(request, db)
        if user:
            # User is already logged in, redirect to dashboard
            return RedirectResponse(url="/dashboard", status_code=303)

        # User is not logged in, show login page
        response = templates.TemplateResponse("login.html", {"request": request, "user": None})
        # Prevent caching of login page
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    except Exception as e:
        logger.error(f"Error rendering login page: {str(e)}", exc_info=True)
        return templates.TemplateResponse("login.html", {"request": request, "user": None, "error": "An error occurred"})

@router.post("/login")
async def login(
    request: Request,
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
    remember: bool = Form(False),
    db: Session = Depends(get_db)
):
    try:
        if not email or not password:
            return templates.TemplateResponse(
                "login.html", 
                {
                    "request": request, 
                    "error": "Please fill in all fields", 
                    "user": None,
                    "email": email,
                    "remember": remember
                }
            )

        # Normalize email
        email = email.lower().strip()
        
        # Get user and verify password
        user = db.query(User).filter(User.email == email).first()
        if not user:
            logger.warning(f"Login attempt failed: User not found for email {email}")
            return templates.TemplateResponse(
                "login.html", 
                {
                    "request": request, 
                    "error": "Incorrect email or password", 
                    "user": None,
                    "email": email,
                    "remember": remember
                }
            )
            
        if not verify_password(password, user.hashed_password):
            logger.warning(f"Login attempt failed: Invalid password for user {email}")
            return templates.TemplateResponse(
                "login.html", 
                {
                    "request": request, 
                    "error": "Incorrect email or password", 
                    "user": None,
                    "email": email,
                    "remember": remember
                }
            )

        # Update last login time
        user.last_login = datetime.now(timezone.utc)
        db.commit()

        # Create access token
        access_token_expires = timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 7 if remember else settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
        access_token = create_access_token(
            data={"sub": str(user.id)}, 
            expires_delta=access_token_expires
        )

        # Create response with cookie
        response = RedirectResponse(url="/dashboard", status_code=303)
        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            max_age=60*60*24*7 if remember else settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            path="/",
            secure=settings.COOKIE_SECURE,
            domain=settings.COOKIE_DOMAIN,
            samesite=settings.COOKIE_SAMESITE
        )

        logger.info(f"User {user.email} logged in successfully")
        return response

    except Exception as e:
        logger.error(f"Login error: {str(e)}", exc_info=True)
        return templates.TemplateResponse(
            "login.html", 
            {
                "request": request, 
                "error": "An unexpected error occurred. Please try again later.", 
                "user": None
            }
        )

@router.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request, db: Session = Depends(get_db)):
    """Render the signup page"""
    try:
        # Check if user is already logged in
        user = await get_current_user_from_cookie(request, db)
        if user:
            # User is already logged in, redirect to dashboard
            return RedirectResponse(url="/dashboard", status_code=303)

        # User is not logged in, show signup page
        response = templates.TemplateResponse("signup.html", {"request": request, "user": None})
        # Prevent caching of signup page
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    except Exception as e:
        logger.error(f"Error rendering signup page: {str(e)}", exc_info=True)
        return templates.TemplateResponse("signup.html", {"request": request, "user": None, "error": "An error occurred"})

@router.post("/signup")
async def signup(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    is_professor: bool = Form(False),
    db: Session = Depends(get_db)
):
    try:
        # Validate required fields
        if not all([full_name, email, password, confirm_password]):
            return templates.TemplateResponse(
                "signup.html", 
                {
                    "request": request, 
                    "error": "Please fill in all fields", 
                    "user": None,
                    "full_name": full_name,
                    "email": email,
                    "is_professor": is_professor
                }
            )

        # Normalize input
        email = email.lower().strip()
        full_name = full_name.strip()

        # Validate email format
        if not validate_email(email):
            return templates.TemplateResponse(
                "signup.html", 
                {
                    "request": request, 
                    "error": "Invalid email format", 
                    "user": None,
                    "full_name": full_name,
                    "email": email,
                    "is_professor": is_professor
                }
            )

        # Check password match
        if password != confirm_password:
            return templates.TemplateResponse(
                "signup.html", 
                {
                    "request": request, 
                    "error": "Passwords do not match", 
                    "user": None,
                    "full_name": full_name,
                    "email": email,
                    "is_professor": is_professor
                }
            )

        # Validate password strength
        is_valid, error_msg = validate_password(password)
        if not is_valid:
            return templates.TemplateResponse(
                "signup.html", 
                {
                    "request": request, 
                    "error": error_msg, 
                    "user": None,
                    "full_name": full_name,
                    "email": email,
                    "is_professor": is_professor
                }
            )

        # Check if email already exists
        if db.query(User).filter(User.email == email).first():
            return templates.TemplateResponse(
                "signup.html", 
                {
                    "request": request, 
                    "error": "Email already registered", 
                    "user": None,
                    "full_name": full_name,
                    "email": email,
                    "is_professor": is_professor
                }
            )

        # Create new user
        try:
            hashed_password = get_password_hash(password)
            user = User(
                email=email,
                hashed_password=hashed_password,
                full_name=full_name,
                is_professor=is_professor
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        except Exception as e:
            logger.error(f"Database error during user creation: {str(e)}", exc_info=True)
            db.rollback()
            return templates.TemplateResponse(
                "signup.html",
                {
                    "request": request,
                    "error": "An error occurred while creating your account. Please try again.",
                    "user": None
                }
            )

        # Create access token and login user
        access_token = create_access_token(
            data={"sub": str(user.id)},
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        response = RedirectResponse(url="/dashboard", status_code=303)
        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            path="/",
            secure=settings.COOKIE_SECURE,
            domain=settings.COOKIE_DOMAIN,
            samesite=settings.COOKIE_SAMESITE
        )

        logger.info(f"New user registered successfully: {user.email}")
        return response

    except Exception as e:
        logger.error(f"Signup error: {str(e)}", exc_info=True)
        return templates.TemplateResponse(
            "signup.html",
            {
                "request": request,
                "error": "An unexpected error occurred. Please try again later.",
                "user": None
            }
        )

@router.get("/check-session")
async def check_session(request: Request, db: Session = Depends(get_db)):
    """Check if the current session is valid"""
    user = await get_current_user_from_cookie(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired")
    return {"status": "ok"}

@router.get("/logout")
async def logout(request: Request):
    """Handle user logout by deleting the access token cookie and clearing session"""
    response = RedirectResponse(url="/auth/login?message=You have been logged out", status_code=303)
    
    # Ensure the cookie is deleted by setting multiple deletion approaches
    response.delete_cookie(key="access_token", path="/")
    response.set_cookie(
        key="access_token",
        value="",
        max_age=0,
        path="/",
        expires="Thu, 01 Jan 1970 00:00:00 GMT"
    )
    
    # Clear any cached data
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response
