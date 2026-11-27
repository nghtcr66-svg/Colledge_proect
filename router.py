#---------------------------------------Импорты(imports)---------------------------------------------------------------
import os

from dotenv import load_dotenv
from sqlalchemy import select, URL
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from typing import Annotated
from fastapi import Depends, APIRouter, HTTPException, status
from pydantic import BaseModel
from pydantic import Field
from typing import Optional
from sqlalchemy import String
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
import hashlib
from auth import create_access_token,get_current_user_id
#---------------------------------------------------------------------------------------------------------------


load_dotenv()



#-----------------------------------------------------схемы(schemas)--------------------------------------------

# ваще хз это кастыль какой-то надо это удалить будет
class UserAddSchema(BaseModel):
    name: str = Field(max_length=12)
    password: str = Field(max_length=18)
    code_frase: str = Field(max_length=14)



# создаем класс юзер с именем айди и паролем с аннотацией(опр типом данных)
class UserSchema(UserAddSchema):
    id: int


class TaskAddSchema(BaseModel):
    text: str
    is_private: bool
    password: str


class TaskSchema(TaskAddSchema):
    task_id: int



class Base(DeclarativeBase):
    pass


class UserORM(Base):
    __tablename__ =  'Users'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(20))
    password: Mapped[str] = mapped_column(String(18))
    code_frase: Mapped[str] = mapped_column(String())

class TasksORM(Base):
    __tablename__ = 'Tasks'

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column()
    text: Mapped[str] = mapped_column()
    is_private: Mapped[bool] = mapped_column()
    path: Mapped[str] = mapped_column()
    passwd: Mapped[Optional[str]]  




#-----------------------------------------------------------------------------------------------------------------







#------------------------------------базы даных и соединения(bd and connections)-----------------------------------------
url = f"postgresql+asyncpg://{os.getenv("USRNAME")}:{os.getenv("DB_PASSWORD")}@{os.getenv("HOST")}:5432/database"



db_router = APIRouter(prefix='/api', tags=['database'])

# --------------------------тут мы базу создаем-------------------------------
engine = create_async_engine(url, echo=True, pool_pre_ping=True,pool_recycle=300)




# ----------------------------тут мы сессию делаем-------------------------------
my_session = async_sessionmaker(engine, expire_on_commit=False)


# expire_on_commit = True будет сразу закрывать ввод после коммита
# и следующий запрос в сессии будет новым(отдельным)


async def get_session():
    async with my_session() as session:
        yield session



# session:Session_Dep делает сессию как зависимость и к ней теперь
# можно просто обращаться без with
Session_Dep = Annotated[AsyncSession, Depends(get_session)]



#-------------------------------------------------------------------------------------------------------------------------









#---------------------------------------------функции(functions)--------------------------------------------------------

async def get_task_path(task_id:int, uid:int, session: Session_Dep):
    r = await session.execute(select(UserORM).filter_by(id=uid))
    uf = r.scalar_one_or_none()
    frase = uf.code_frase + str(uid) + str(task_id)
    sha_256_hash = hashlib.sha256()
    sha_256_hash.update(frase.encode('utf-8'))
    hex_path = sha_256_hash.hexdigest()
    return hex_path




async def check_if_user_is_exist(name: str,session: Session_Dep):
    request = await session.execute(select(UserORM).filter_by(name=name))
    if request.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="пользователь с таким именем уже существует. Пожалуйста, измените имя на другое.")




#------------------------------------------------------------------------------------------------------------------------









#-------------------------------------------запросы API(API requests)-----------------------------------------------------

@db_router.get('/restart_database')
async def setup_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    return {'status':'ok'}



# тут новый заказ в бд добавляется и нужно с сессией работать
@db_router.post('/tasks/create_task')
async def add_task(data: TaskAddSchema,
                    sesion: Session_Dep,
                    uid: int = Depends(get_current_user_id)):
    new_order = TasksORM(
        user_id = uid,
        text = data.text,
        is_private = data.is_private,
        path = "",
        passwd = data.password
    )
    sesion.add(new_order)
    #отправляет изменения в бд, чтобы она дала айди, но не коммитит, чтобы мы продолжили вносить изменения
    await sesion.flush()
    new_order.path = await get_task_path(new_order.id,uid,sesion)
    await sesion.commit()
    return {'status': 'ok','path':new_order.path}





@db_router.post("/users/create_user")
async def create_user(data: UserAddSchema, session: Session_Dep):
    await check_if_user_is_exist(name=data.name,session=session)
    new_user = UserORM(
        name=data.name,
        password=data.password,
        code_frase=data.code_frase
    )
    session.add(new_user)
    await session.commit()
    print(f"\nDEBUG JBT: {create_access_token(new_user.id)}")
    return {'status': 'ok', 'token': create_access_token(new_user.id),"user_name": new_user.name}





@db_router.post('/users/user_enters')
async def autorisation(session: Session_Dep, name: str, password: str):
    result = await session.execute(select(UserORM).filter_by(name=name, password=password))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="пользователь не найден")
    print(f"\nDEBUG JBT: {create_access_token(user.id)}")
    return {"token": create_access_token(user.id)}




#чтобы бд возвращала тупо джсон надо вызвать scalar_one_or_none()
@db_router.get("/tasks/{task_path}")
async def get_task_by_path(session:Session_Dep,task_path:str,uid: int = Depends(get_current_user_id), password: str = ""):
    result = await session.execute(select(TasksORM).filter_by(path=task_path))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="заметка не найдена")
    if task.is_private:
        if task.user_id == uid or task.passwd == password:
            return{"status":"ok","text":task.text}
        else:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="ты не должен это видеть")
    if not task.is_private:
        return {"status":"ok","text":task.text}




#-----------------------------------------------------------------------------------------------------------------------







