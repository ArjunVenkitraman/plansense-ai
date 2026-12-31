from fastapi import APIRouter, Depends, FastAPI

from app.api import auth, documents, health, projects, team
from app.api.deps import get_current_user, refuse_other_websites

# Use plain function names, so the frontend calls getReadiness() and not a long generated name.
app = FastAPI(title="PlanSense AI", generate_unique_id_function=lambda route: route.name)

api = APIRouter(prefix="/api/v1", dependencies=[Depends(refuse_other_websites)])
api.include_router(health.router)
api.include_router(auth.router)

# Everything here needs a signed-in person, even if a new route forgets to ask for one.
signed_in = APIRouter(dependencies=[Depends(get_current_user)])
signed_in.include_router(projects.router)
signed_in.include_router(documents.router)
signed_in.include_router(team.router)
api.include_router(signed_in)

app.include_router(api)
