from fastapi import APIRouter, Depends

from app.agents.registry import AGENT_SPECS
from app.api.deps import get_current_user
from app.models.user import User

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
def list_agents(_: User = Depends(get_current_user)):
    return {
        "items": [
            {
                "name": spec.name,
                "title": spec.title,
                "kind": spec.kind,
                "tools": list(spec.tools),
                "description": spec.description,
            }
            for spec in AGENT_SPECS.values()
        ]
    }
