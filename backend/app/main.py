from fastapi import APIRouter, FastAPI

from app.api import documents, health, projects

# Use plain function names, so the frontend calls getReadiness() and not a long generated name.
app = FastAPI(title="PlanSense AI", generate_unique_id_function=lambda route: route.name)

api = APIRouter(prefix="/api/v1")
api.include_router(health.router)
api.include_router(projects.router)
api.include_router(documents.router)
app.include_router(api)
