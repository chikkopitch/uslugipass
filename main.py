import os
import hashlib
import hmac
import urllib.parse
from fastapi import FastAPI, Request, Depends, HTTPException, Response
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

Base.metadata.create_all(bind=engine)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

BOT_TOKEN = os.getenv("BOT_TOKEN")
# Можно добавить логику получения username через API Telegram, но для виджета лучше явно указать
BOT_USERNAME = os.getenv("BOT_USERNAME", "my_bot_username")

@app.on_event("startup")
async def startup_event():
    # Запускаем бота в фоновом режиме (long polling)
    asyncio.create_task(start_bot())

def check_telegram_authorization(data: dict) -> bool:
    if "hash" not in data:
        return False
    check_hash = data["hash"]
    data_check_arr = []
    for key, value in data.items():
        if key != 'hash':
            data_check_arr.append(f'{key}={value}')
    data_check_arr.sort()
    data_check_string = '\n'.join(data_check_arr)
    secret_key = hashlib.sha256(BOT_TOKEN.encode()).digest()
    hash_calc = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return hash_calc == check_hash

@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    # Если уже авторизован, можно сразу редиректить
    telegram_id = request.cookies.get("telegram_id")
    if telegram_id:
        return RedirectResponse(url="/dashboard", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "bot_username": BOT_USERNAME})

@app.get("/auth")
async def auth(request: Request, response: Response, db: Session = Depends(get_db)):
    data = dict(request.query_params)
    if check_telegram_authorization(data):
        telegram_id = int(data.get("id"))
        
        # Находим пользователя в БД (он должен был хотя бы нажать /start в боте)
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            # Создаем запись, если пользователь зашел на сайт раньше, чем в бота
            user = User(
                telegram_id=telegram_id,
                username=data.get("username"),
                first_name=data.get("first_name"),
                last_name=data.get("last_name")
            )
            db.add(user)
            db.commit()

        # Устанавливаем куку (для продакшена лучше JWT с подписью)
        res = RedirectResponse(url="/dashboard", status_code=303)
        res.set_cookie(key="telegram_id", value=str(telegram_id), httponly=True)
        return res
    else:
        raise HTTPException(status_code=403, detail="Invalid auth data")

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, db: Session = Depends(get_db)):
    telegram_id = request.cookies.get("telegram_id")
    if not telegram_id:
        return RedirectResponse(url="/")
    
    user = db.query(User).filter(User.telegram_id == int(telegram_id)).first()
    
    has_access = False
    if user and user.is_subscribed and user.subscription_end_date:
        if user.subscription_end_date > datetime.datetime.utcnow():
            has_access = True
            
    return templates.TemplateResponse(
        "dashboard.html", 
        {"request": request, "has_access": has_access, "user": user, "bot_username": BOT_USERNAME}
    )

@app.get("/logout")
async def logout(response: Response):
    res = RedirectResponse(url="/")
    res.delete_cookie("telegram_id")
    return res
