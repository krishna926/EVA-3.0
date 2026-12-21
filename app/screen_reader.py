import base64, os
from typing import Optional
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from .db import SessionLocal
from .models import User
from .ai import vision, speech
BASE=os.path.dirname(os.path.dirname(__file__))
templates=Jinja2Templates(directory=os.path.join(BASE,"templates"))
router=APIRouter()
def enabled(): return os.getenv("EVA_SCREEN_READER_ENABLED","false").lower() in {"1","true","yes","on"}
def current_user(request):
    uid=request.session.get("uid")
    if not uid: return None
    with SessionLocal() as db:
        user=db.get(User,uid)
        if user: db.expunge(user)
        return user
class Frame(BaseModel):
    image_data:str=Field(min_length=100,max_length=3500000)
    mime_type:str=Field(default="image/webp",max_length=40)
    question:str=Field(default="Describe the visible browser page for a person who cannot see it. Read important headings, labels and visible text. Explain clearly without guessing.",max_length=1200)
@router.get("/screen-reader",response_class=HTMLResponse)
def screen_reader(request:Request):
    user=current_user(request)
    if not user: return RedirectResponse("/login",303)
    return templates.TemplateResponse(request=request,name="screen_reader.html",context={"request":request,"user":user,"feature_enabled":enabled()})
@router.post("/api/screen-reader/analyze")
def analyze(request:Request,payload:Frame):
    if not current_user(request): raise HTTPException(401,"Please sign in again.")
    if not enabled(): raise HTTPException(404,"Browser Screen Reader is not enabled.")
    if payload.mime_type not in {"image/webp","image/jpeg","image/png"}: raise HTTPException(415,"Unsupported image format.")
    try: raw=base64.b64decode(payload.image_data,validate=True)
    except Exception: raise HTTPException(400,"Invalid frame data.")
    if not raw or len(raw)>2500000: raise HTTPException(413,"Frame is empty or too large.")
    result=vision(raw,payload.mime_type,payload.question)
    if result.startswith(("Gemini API error","Gemini is not configured","Could not connect")): return JSONResponse({"error":result},status_code=502)
    audio,error=speech(result[:1800])
    return {"answer":result,"audio_base64":base64.b64encode(audio).decode("ascii") if audio else None,"audio_error":error}
