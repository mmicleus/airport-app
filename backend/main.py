from fastapi import FastAPI, Request,Body,APIRouter
from config import settings


from contextlib import asynccontextmanager
import httpx
from typing import Annotated
from pydantic import TypeAdapter,AfterValidator

from fastapi.middleware.cors import CORSMiddleware
from utility import validate_datetime
from routers.routes import endpoint_router




@asynccontextmanager
async def lifespan(app:FastAPI):
    # creating a single httpx.AsyncClient object for all http requests
    #this means one single connection for all http requests
    app.state.http_client = httpx.AsyncClient(timeout=10.0)
    yield
    await app.state.http_client.aclose()


app = FastAPI(lifespan=lifespan)

# this will allow request from a different origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    # allow_origins=settings.ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# serving the frontend's static files (the Angular app built into dist/)
app.frontend("/", directory="dist", fallback="index.html")

# adding the router containing all the endpoints to the app
app.include_router(endpoint_router, prefix="/api")








