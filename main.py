from contextlib import asynccontextmanager

from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse
import uvicorn
from router import db_router as rt
from fastapi.middleware.cors import CORSMiddleware
from router import engine, Base
from router import UserORM



@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

app = FastAPI(lifespan=lifespan)

#--------------------------------корсы с разрешением локальных сетей как дома так и колледжа-----------------------------
local_network_regex = (
    r"^https?://("
    r"localhost|"
    r"127\.0\.0\.1|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
    r")(:\d+)?$"
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=local_network_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)





app.include_router(rt)

#возвращает нам нашу html страничку если мы просто перейдём на наш айпи:8000
@app.get('/',response_class=HTMLResponse)
def main() -> HTMLResponse:
    with open("index.html",'r',encoding="utf-8") as file:
        return file.read()



























































if __name__ == '__main__':
    uvicorn.run(app)