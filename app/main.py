from fastapi import FastAPI

from app.api.routes import aggregates, patterns

app = FastAPI(title="Urban Traffic API", version="1.0.0")

app.include_router(aggregates.router)
app.include_router(patterns.router)
