"""StartupConnect AI chat endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models import ChatSession, InnovationProject, User
from app.schemas import ChatIn, ChatSessionIn
from app.services.assistant import SUGGESTED_QUESTIONS, answer
from app.services.llm.provider import get_llm

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


def _msg(m) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "citations": m.citations or [], "meta": m.meta or {},
            "created_at": m.created_at.isoformat()}


def _own(db: Session, user: User, sid: int) -> ChatSession:
    s = db.get(ChatSession, sid)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    return s


@router.get("/status")
def status():
    llm = get_llm()
    return {"llm_available": llm.available(), "provider": llm.name, "external": llm.is_external,
            "suggested_questions": SUGGESTED_QUESTIONS}


@router.get("/sessions")
def sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": s.id, "title": s.title, "project_id": s.project_id, "created_at": s.created_at.isoformat(),
             "message_count": len(s.messages)}
            for s in db.scalars(select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.id.desc()))]


@router.post("/sessions", status_code=201)
def new_session(body: ChatSessionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = body.project_id or user.active_project_id
    if pid:
        p = db.get(InnovationProject, pid)
        if not p or p.user_id != user.id:
            raise HTTPException(404, "Project not found")
    s = ChatSession(user_id=user.id, project_id=pid, title=body.title or "New conversation")
    db.add(s)
    db.commit()
    return {"id": s.id, "title": s.title, "project_id": s.project_id, "messages": []}


@router.get("/sessions/{sid}")
def get_session(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _own(db, user, sid)
    return {"id": s.id, "title": s.title, "project_id": s.project_id, "messages": [_msg(m) for m in s.messages]}


@router.post("/sessions/{sid}/messages")
def post_message(sid: int, body: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _own(db, user, sid)
    if len(s.messages) > 400:
        raise HTTPException(400, "This conversation is too long; start a new one")
    m = answer(db, user, s, body.message, body.project_id)
    return _msg(m)


@router.delete("/sessions/{sid}")
def delete_session(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, user, sid))
    db.commit()
    return {"deleted": sid}
