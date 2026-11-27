import jwt
from datetime import datetime, timedelta
from fastapi import Header, HTTPException, Depends
from typing import Optional
from dotenv import load_dotenv
import os


load_dotenv()


SECRET_KEY =  os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")

# Создание токена (Token)
def create_access_token(user_id: int):
    expire = datetime.now() + timedelta(minutes=int(ACCESS_TOKEN_EXPIRE_MINUTES))
    # Payload  Кладём сюда ID юзера и время смерти токена.
    to_encode = {"user_id": user_id, "exp": expire}
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

#-------------------Проверка пропуска (Dependency)----------------------
async def get_current_user_id(authorization: Optional[str] = Header(None)):
    # --------------------Если фронтенд вообще не прислал авторизацию------------
    if not authorization:
        raise HTTPException(status_code=401, detail="Вы не авторизованы (нет заголовка)")
    
    try:
#----------------------------------------забираем сам токен------------------------------
        print(f"DEBUG: {authorization=}")
        token = authorization.split(" ")[1]
 #----------------------------------------- Расшифровываем-----------------------------------------
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("user_id")
        
        if user_id is None:
            raise HTTPException(status_code=401, detail="Невалидный токен (нет ID)")
        return user_id

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Сессия истекла, войдите заново")
    # except Exception:
    #     raise HTTPException(status_code=401, detail="Ошибка авторизации")
