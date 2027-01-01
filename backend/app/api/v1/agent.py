from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.operations import ChatRequest
from app.services.agent_service import ask_agent

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat")
def chat(payload: ChatRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Identitas pengguna diambil dari token, bukan dari body permintaan.
    return ask_agent(db, user, payload.message)
