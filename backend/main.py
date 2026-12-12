from fastapi import FastAPI, Request
from pathlib import Path
from contextlib import asynccontextmanager
import httpx
from typing import Annotated
from fastapi.middleware.cors import CORSMiddleware
from routers.routes import endpoint_router



@asynccontextmanager
async def lifespan(app:FastAPI):
    # creating a single httpx.AsyncClient object for all http requests
    #this means one single connection for all http requests
    app.state.http_client = httpx.AsyncClient(timeout=10.0)
    yield
    await app.state.http_client.aclose()


app = FastAPI(lifespan=lifespan)

# this middleware will prevent the browser from caching the HTML page, so that the frontend always gets the latest version of the Angular app
@app.middleware("http")
async def no_cache_html(request: Request, call_next):
    # pass the request to the app and get the response
    response = await call_next(request)
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.add_middleware(
    # adds the CORS headers to every response, so that the frontend can make requests to the backend from a different origin (localhost:4200)
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    # allow_origins=settings.ALLOWED_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
)


# serving the frontend's static files (the Angular app built into dist/)
FRONTEND_DIR = Path(__file__).parent / "dist"

app.frontend("/", directory=FRONTEND_DIR, fallback="index.html")

# adding the router containing all the endpoints to the app
app.include_router(endpoint_router, prefix="/api")








