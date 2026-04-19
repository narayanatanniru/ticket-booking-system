from fastapi import FastAPI
from app.routers import auth, users, health

app = FastAPI(title="User Service", version="1.0.0")

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
