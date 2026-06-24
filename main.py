import os
import uuid
from fastapi import FastAPI, Request, Depends, HTTPException, Response, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
import asyncio
from bot import start_bot
from database import engine, Base, get_db
from sqlalchemy.orm import Session
from models import User
from dotenv import load_dotenv
import datetime

load_dotenv()

# Очищаем базу для тестов, чтобы применились новые поля (в проде использовать Alembic)
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

BOT_USERNAME = os.getenv("BOT_USERNAME", "my_bot_username")

@app.on_event("startup")
async def startup_event():
    # Запускаем бота в фоновом режиме
    asyncio.create_task(start_bot())

@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    # Проверка, авторизован ли пользователь уже
    session_token = request.cookies.get("session_token")
    if session_token:
        return RedirectResponse(url="/dashboard", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "bot_username": BOT_USERNAME})

@app.post("/login")
async def login(request: Request, response: Response, access_code: str = Form(...), db: Session = Depends(get_db)):
    # Ищем пользователя с таким кодом
    user = db.query(User).filter(User.access_code == access_code).first()
    
    if not user:
        return templates.TemplateResponse("login.html", {"request": request, "error": "Неверный код", "bot_username": BOT_USERNAME})
        
    # Проверяем, не истек ли код (5 минут)
    if user.code_expires_at and user.code_expires_at < datetime.datetime.utcnow():
        return templates.TemplateResponse("login.html", {"request": request, "error": "Код истек. Запросите новый в боте командой /mycode", "bot_username": BOT_USERNAME})
        
    # Проверяем, активна ли подписка
    if not user.is_subscribed or (user.subscription_end_date and user.subscription_end_date < datetime.datetime.utcnow()):
        return templates.TemplateResponse("login.html", {"request": request, "error": "Подписка истекла или не оформлена", "bot_username": BOT_USERNAME})
        
    # Код верный! 
    # 1. Генерируем новый сессионный токен (UUID)
    new_session_token = str(uuid.uuid4())
    user.session_token = new_session_token
    # 2. Очищаем код доступа, чтобы его нельзя было использовать дважды
    user.access_code = None
    db.commit()
    
    # 3. Устанавливаем куку сессии
    res = RedirectResponse(url="/dashboard", status_code=303)
    res.set_cookie(key="session_token", value=new_session_token, httponly=True, max_age=2592000) # 30 days
    return res

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, db: Session = Depends(get_db)):
    session_token = request.cookies.get("session_token")
    if not session_token:
        return RedirectResponse(url="/")
    
    user = db.query(User).filter(User.session_token == session_token).first()
    
    # Если пользователя с таким session_token нет, значит он зашел с другого устройства
    # и токен был перезаписан.
    if not user:
        res = RedirectResponse(url="/")
        res.delete_cookie("session_token")
        return res
    
    has_access = False
    if user.is_subscribed and user.subscription_end_date:
        if user.subscription_end_date > datetime.datetime.utcnow():
            has_access = True
            
    return templates.TemplateResponse(
        "dashboard.html", 
        {"request": request, "has_access": has_access, "user": user, "bot_username": BOT_USERNAME}
    )

@app.get("/logout")
async def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    session_token = request.cookies.get("session_token")
    if session_token:
        user = db.query(User).filter(User.session_token == session_token).first()
        if user:
            user.session_token = None
            db.commit()
            
    res = RedirectResponse(url="/")
    res.delete_cookie("session_token")
    return res
