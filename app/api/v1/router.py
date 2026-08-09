from fastapi import APIRouter

from app.api.v1 import analytics, auth, urls

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(urls.router)
api_router.include_router(analytics.router)
