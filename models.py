from sqlalchemy import Column, Integer, String, Boolean, DateTime, BigInteger
from database import Base
import datetime

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(BigInteger, unique=True, index=True)
    username = Column(String, nullable=True)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    
    is_subscribed = Column(Boolean, default=False)
    subscription_end_date = Column(DateTime, nullable=True)
    telegram_subscription_id = Column(String, nullable=True)
    
    # Поля для авторизации по коду
    access_code = Column(String(6), nullable=True, unique=True, index=True)
    code_expires_at = Column(DateTime, nullable=True)
    
    # Сессионный токен (UUID). Меняется при каждом новом входе, что выкидывает старые устройства
    session_token = Column(String, nullable=True, unique=True)
