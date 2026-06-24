import os
import datetime
import random
import string
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from dotenv import load_dotenv
from database import SessionLocal
from models import User

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def get_user_db(session, telegram_id, username, first_name, last_name):
    user = session.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name
        )
        session.add(user)
        session.commit()
        session.refresh(user)
    return user

def generate_access_code() -> str:
    # 6-digit numeric code
    return ''.join(random.choices(string.digits, k=6))

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    db = SessionLocal()
    get_user_db(db, message.from_user.id, message.from_user.username, message.from_user.first_name, message.from_user.last_name)
    db.close()
    await message.answer(
        "Привет! Чтобы получить доступ к сайту, необходимо оформить подписку.\n"
        "Нажми /subscribe чтобы оплатить 1 звезду.\n"
        "Если подписка уже есть, нажми /mycode для получения кода входа."
    )

@dp.message(Command("subscribe"))
async def cmd_subscribe(message: types.Message):
    prices = [types.LabeledPrice(label="Подписка на 1 месяц", amount=1)]
    await bot.send_invoice(
        chat_id=message.chat.id,
        title="Ежемесячная подписка",
        description="Доступ к закрытому сайту на 30 дней",
        payload="monthly_sub",
        provider_token="", # Оставить пустым для Telegram Stars
        currency="XTR",
        prices=prices,
    )

@dp.pre_checkout_query()
async def pre_checkout_query(pre_checkout_q: types.PreCheckoutQuery):
    await bot.answer_pre_checkout_query(pre_checkout_q.id, ok=True)

@dp.message(F.successful_payment)
async def successful_payment(message: types.Message):
    db = SessionLocal()
    user = db.query(User).filter(User.telegram_id == message.from_user.id).first()
    if user:
        user.is_subscribed = True
        user.subscription_end_date = datetime.datetime.utcnow() + datetime.timedelta(days=30)
        
        # Generate initial code right after payment
        new_code = generate_access_code()
        # Ensure it's unique
        while db.query(User).filter(User.access_code == new_code).first():
            new_code = generate_access_code()
            
        user.access_code = new_code
        user.code_expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=5)
        db.commit()
        
        await message.answer(
            f"Оплата прошла успешно! Теперь у вас есть доступ к сайту.\n"
            f"Ваш код для входа: `{new_code}`\n\n"
            f"Код действителен 5 минут. Позже вы можете запросить новый код командой /mycode",
            parse_mode="Markdown"
        )
    db.close()

@dp.message(Command("mycode"))
async def cmd_mycode(message: types.Message):
    db = SessionLocal()
    user = db.query(User).filter(User.telegram_id == message.from_user.id).first()
    
    if not user or not user.is_subscribed:
        await message.answer("У вас нет активной подписки. Нажмите /subscribe для оформления.")
        db.close()
        return
        
    if user.subscription_end_date and user.subscription_end_date < datetime.datetime.utcnow():
        await message.answer("Срок действия вашей подписки истек. Продлите подписку.")
        db.close()
        return
        
    # Generate new code
    new_code = generate_access_code()
    while db.query(User).filter(User.access_code == new_code).first():
        new_code = generate_access_code()
        
    user.access_code = new_code
    user.code_expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=5)
    db.commit()
    
    await message.answer(
        f"Ваш новый код для входа: `{new_code}`\n"
        f"Он действителен 5 минут.",
        parse_mode="Markdown"
    )
    db.close()

async def start_bot():
    await dp.start_polling(bot)
