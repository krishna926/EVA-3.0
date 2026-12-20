import os
import base64
import io
import requests
from pathlib import Path
from dotenv import load_dotenv

# Load local .env before modules read environment variables.
load_dotenv()

from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import select, text
from pypdf import PdfReader
from passlib.context import CryptContext
from authlib.integrations.starlette_client import OAuth
from .db import Base, engine, SessionLocal
from .models import User, Chat, Message
from .ai import chat, vision, speech, transcribe_audio, analyze_document

BASE=Path(__file__).resolve().parent.parent
Base.metadata.create_all(engine)

# Add preference columns to existing Neon databases without deleting user data.
with engine.begin() as connection:
    connection.execute(text("""
        ALTER TABLE eva_users
        ADD COLUMN IF NOT EXISTS preferred_language VARCHAR(16) NOT NULL DEFAULT 'en',
        ADD COLUMN IF NOT EXISTS ai_response_style VARCHAR(16) NOT NULL DEFAULT 'detailed',
        ADD COLUMN IF NOT EXISTS elevenlabs_voice_id VARCHAR(128) NOT NULL DEFAULT '',
        ADD COLUMN IF NOT EXISTS speaking_speed DOUBLE PRECISION NOT NULL DEFAULT 1.0,
        ADD COLUMN IF NOT EXISTS auto_speak_responses BOOLEAN NOT NULL DEFAULT FALSE,
        ADD COLUMN IF NOT EXISTS high_contrast BOOLEAN NOT NULL DEFAULT FALSE,
        ADD COLUMN IF NOT EXISTS reduce_motion BOOLEAN NOT NULL DEFAULT FALSE,
        ADD COLUMN IF NOT EXISTS font_scale DOUBLE PRECISION NOT NULL DEFAULT 1.0,
        ADD COLUMN IF NOT EXISTS consent_save_conversations BOOLEAN NOT NULL DEFAULT TRUE,
        ADD COLUMN IF NOT EXISTS consent_save_transcripts BOOLEAN NOT NULL DEFAULT FALSE,
        ADD COLUMN IF NOT EXISTS consent_save_documents BOOLEAN NOT NULL DEFAULT FALSE
    """))
app=FastAPI(title="EVA")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET","CHANGE_ME"), https_only=os.getenv("COOKIE_SECURE","false").lower()=="true", same_site="lax")
app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")
tpl=Jinja2Templates(directory=BASE/"templates")
pwd=CryptContext(schemes=["bcrypt"],deprecated="auto")

# OAuth uses the signed Starlette session for state/nonce protection.
oauth=OAuth()
oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    client_kwargs={"scope":"openid email profile"},
)

def dbdep():
    db=SessionLocal()
    try: yield db
    finally: db.close()

def render(req,name,**kw): return tpl.TemplateResponse(request=req,name=name,context={"request":req,**kw})
def who(req,db): return db.get(User,req.session["uid"]) if req.session.get("uid") else None

@app.get("/health")
def health(): return {"status":"ok","app":"EVA"}

@app.get("/",response_class=HTMLResponse)
def home(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/dashboard",303) if u else render(req,"landing.html")

@app.get("/register",response_class=HTMLResponse)
def regpage(req:Request): return render(req,"auth.html",mode="register",error=None)
@app.post("/register")
def register(req:Request,email:str=Form(...),name:str=Form(...),password:str=Form(...)):
    if len(password)<8: return render(req,"auth.html",mode="register",error="Password must be at least 8 characters.")
    with SessionLocal() as db:
        email=email.lower().strip()
        if db.scalar(select(User).where(User.email==email)): return render(req,"auth.html",mode="register",error="Email already registered.")
        u=User(email=email,name=name.strip(),password_hash=pwd.hash(password)); db.add(u); db.commit(); db.refresh(u); req.session["uid"]=u.id
    return RedirectResponse("/dashboard",303)

@app.get("/login",response_class=HTMLResponse)
def loginpage(req:Request): return render(req,"auth.html",mode="login",error=None)
@app.post("/login")
def login(req:Request,email:str=Form(...),password:str=Form(...)):
    with SessionLocal() as db:
        u=db.scalar(select(User).where(User.email==email.lower().strip()))
        if not u or not pwd.verify(password,u.password_hash): return render(req,"auth.html",mode="login",error="Incorrect email or password.")
        req.session["uid"]=u.id
    return RedirectResponse("/dashboard",303)

@app.get("/auth/google")
async def google_login(req:Request):
    if not os.getenv("GOOGLE_CLIENT_ID") or not os.getenv("GOOGLE_CLIENT_SECRET"):
        return render(req,"auth.html",mode="login",error="Google Sign-In is not configured yet. Please use email and password.")
    redirect_uri=os.getenv("GOOGLE_REDIRECT_URI") or str(req.url_for("google_callback"))
    return await oauth.google.authorize_redirect(req,redirect_uri)

@app.get("/auth/google/callback",name="google_callback")
async def google_callback(req:Request):
    try:
        token=await oauth.google.authorize_access_token(req)
        profile=token.get("userinfo")
        if not profile:
            profile=await oauth.google.userinfo(token=token)
        email=(profile.get("email") or "").lower().strip()
        if not email or not profile.get("email_verified"):
            return render(req,"auth.html",mode="login",error="Google did not provide a verified email address.")
        name=(profile.get("name") or email.split("@")[0]).strip()[:100]
        with SessionLocal() as db:
            user=db.scalar(select(User).where(User.email==email))
            if not user:
                # Random password hash prevents password login unless the user later sets one.
                user=User(email=email,name=name,password_hash=pwd.hash(os.urandom(32).hex()))
                db.add(user)
                db.commit()
                db.refresh(user)
            req.session.clear()
            req.session["uid"]=user.id
        return RedirectResponse("/dashboard",303)
    except Exception:
        # Do not expose provider tokens or internal exception details to the browser.
        return render(req,"auth.html",mode="login",error="Google Sign-In failed. Please try again or use email and password.")

@app.post("/logout")
def logout(req:Request): req.session.clear(); return RedirectResponse("/",303)

@app.get("/dashboard",response_class=HTMLResponse)
def dashboard(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        chats=db.scalars(select(Chat).where(Chat.user_id==u.id).order_by(Chat.id.desc()).limit(12)).all()
        providers={
            "gemini": bool(os.getenv("GEMINI_API_KEY")),
            "elevenlabs": bool(os.getenv("ELEVENLABS_API_KEY") and (u.elevenlabs_voice_id or os.getenv("ELEVENLABS_VOICE_ID"))),
            "database": bool(os.getenv("DATABASE_URL")),
            "google": bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")),
        }
        return render(req,"dashboard.html",user=u,chats=chats,providers=providers)

@app.get("/chat",response_class=HTMLResponse)
def chatpage(req:Request,cid:int|None=None):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        c=db.get(Chat,cid) if cid else None
        if c and c.user_id!=u.id: raise HTTPException(404)
        msgs=db.scalars(select(Message).where(Message.chat_id==c.id).order_by(Message.id)).all() if c else []
        auto_audio = None
        if u.auto_speak_responses and msgs and msgs[-1].role == "assistant":
            audio = speech(
                msgs[-1].content,
                voice_id=u.elevenlabs_voice_id or os.getenv("ELEVENLABS_VOICE_ID"),
                speed=u.speaking_speed or 1.0,
            )
            if isinstance(audio, bytes):
                auto_audio = base64.b64encode(audio).decode("ascii")
        return render(req,"chat.html",user=u,chat=c,messages=msgs,auto_audio=auto_audio)

@app.post("/chat")
def send(req:Request,prompt:str=Form(...),cid:str|None=Form(None)):
    # HTML hidden inputs submit an empty string for a new conversation.
    # Parse only positive integer chat IDs; never let an empty value become a 422 error.
    raw_cid=(cid or "").strip()
    chat_id=int(raw_cid) if raw_cid.isdigit() and int(raw_cid)>0 else None
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        c=db.get(Chat,chat_id) if chat_id else None
        if c and c.user_id!=u.id: raise HTTPException(404)

        # Respect the account's conversation-storage choice. With consent off,
        # answer in this request without writing the prompt or reply to Neon.
        if not u.consent_save_conversations:
            existing = db.scalars(
                select(Message).where(Message.chat_id==c.id).order_by(Message.id).limit(12)
            ).all() if c else []
            history = [{"role":m.role,"content":m.content} for m in existing]
            answer = chat(prompt,history,language=u.preferred_language,style=u.ai_response_style)
            ephemeral = list(existing) + [
                {"role":"user","content":prompt},
                {"role":"assistant","content":answer},
            ]
            auto_audio = None
            if u.auto_speak_responses:
                audio = speech(answer,voice_id=u.elevenlabs_voice_id or os.getenv("ELEVENLABS_VOICE_ID"),speed=u.speaking_speed or 1.0)
                if isinstance(audio,bytes):
                    auto_audio = base64.b64encode(audio).decode("ascii")
            return render(req,"chat.html",user=u,chat=c,messages=ephemeral,auto_audio=auto_audio)

        if not c:
            c=Chat(user_id=u.id,title=prompt[:70]); db.add(c); db.commit(); db.refresh(c)
        history=db.scalars(select(Message).where(Message.chat_id==c.id).order_by(Message.id.desc()).limit(12)).all()
        db.add(Message(chat_id=c.id,role="user",content=prompt)); db.commit()
        answer=chat(prompt,[{"role":m.role,"content":m.content} for m in reversed(history)],language=u.preferred_language,style=u.ai_response_style)
        db.add(Message(chat_id=c.id,role="assistant",content=answer)); db.commit()
        return RedirectResponse(f"/chat?cid={c.id}",303)

@app.get("/vision",response_class=HTMLResponse)
def visionpage(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"vision.html",user=u,result=None,error=None)
@app.post("/vision",response_class=HTMLResponse)
async def visionpage_post(req:Request,image:UploadFile=File(...),question:str=Form("Describe this image.")):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        raw=await image.read()
        if len(raw)>8*1024*1024: return render(req,"vision.html",user=u,result=None,error="Image limit is 8 MB.")
        if image.content_type not in ("image/jpeg","image/png","image/webp"): return render(req,"vision.html",user=u,result=None,error="Use JPG, PNG or WEBP.")
        return render(req,"vision.html",user=u,result=vision(raw,image.content_type,question),error=None)


@app.get("/hearing",response_class=HTMLResponse)
def hearing_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"hearing.html",user=u,result=None,error=None)

@app.post("/hearing",response_class=HTMLResponse)
async def hearing_upload(req:Request,audio:UploadFile=File(...)):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        raw=await audio.read()
        allowed={"audio/mpeg","audio/mp3","audio/wav","audio/x-wav","audio/mp4","audio/webm","audio/ogg","audio/flac"}
        mime=audio.content_type or "application/octet-stream"
        if not raw: return render(req,"hearing.html",user=u,result=None,error="Choose an audio file first.")
        if len(raw)>20*1024*1024: return render(req,"hearing.html",user=u,result=None,error="Audio files must be 20 MB or smaller.")
        if mime not in allowed: return render(req,"hearing.html",user=u,result=None,error="Use MP3, WAV, M4A, WEBM, OGG or FLAC audio.")
        result=transcribe_audio(raw,mime)
        return render(req,"hearing.html",user=u,result=result,error=None)

@app.get("/stt")
@app.get("/captions")
def hearing_alias(): return RedirectResponse("/hearing",303)

@app.get("/files",response_class=HTMLResponse)
def files_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"files.html",user=u,result=None,error=None)

@app.post("/files",response_class=HTMLResponse)
async def files_upload(req:Request,document:UploadFile=File(...),question:str=Form("Summarize this document and list its key points.")):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        raw=await document.read()
        if not raw: return render(req,"files.html",user=u,result=None,error="Choose a document first.")
        if len(raw)>12*1024*1024: return render(req,"files.html",user=u,result=None,error="Documents must be 12 MB or smaller.")
        filename=(document.filename or "").lower()
        try:
            if filename.endswith(".pdf") or document.content_type=="application/pdf":
                reader=PdfReader(io.BytesIO(raw))
                extracted="\n".join(page.extract_text() or "" for page in reader.pages)
            elif filename.endswith(".txt") or (document.content_type or "").startswith("text/"):
                extracted=raw.decode("utf-8",errors="replace")
            else:
                return render(req,"files.html",user=u,result=None,error="For now, upload a PDF or plain-text (.txt) document.")
            result=analyze_document(extracted,question,u.preferred_language,u.ai_response_style)
            return render(req,"files.html",user=u,result=result,error=None)
        except Exception:
            return render(req,"files.html",user=u,result=None,error="EVA could not read this document. Check that it is a valid PDF or text file.")

@app.get("/describe")
@app.get("/screen")
def vision_alias(): return RedirectResponse("/vision",303)

@app.get("/tts",response_class=HTMLResponse)
def tts_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"tts.html",user=u)

@app.get("/settings",response_class=HTMLResponse)
def settings(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        if not u:
            return RedirectResponse("/login",303)
        voices = []
        api_key = os.getenv("ELEVENLABS_API_KEY")
        if api_key:
            try:
                response = requests.get(
                    "https://api.elevenlabs.io/v1/voices",
                    headers={"xi-api-key": api_key},
                    timeout=8,
                )
                response.raise_for_status()
                voices = [
                    {"voice_id": voice["voice_id"], "name": voice["name"]}
                    for voice in response.json().get("voices", [])
                ]
            except Exception:
                voices = []
        return render(req,"settings.html",user=u,saved=False,voices=voices)
@app.post("/settings")
def save_settings(
    req:Request,
    theme:str=Form("dark"),
    accent:str=Form("#39d5ff"),
    preferred_language:str=Form("en"),
    ai_response_style:str=Form("detailed"),
    elevenlabs_voice_id:str=Form(""),
    speaking_speed:float=Form(1.0),
    auto_speak_responses:bool=Form(False),
    high_contrast:bool=Form(False),
    reduce_motion:bool=Form(False),
    font_scale:float=Form(1.0),
    consent_save_conversations:bool=Form(False),
    consent_save_transcripts:bool=Form(False),
    consent_save_documents:bool=Form(False),
):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        u.theme=theme if theme in ("dark","light","system") else "dark"
        u.accent=accent if len(accent)==7 and accent.startswith("#") else "#39d5ff"
        allowed_languages={"en","ta","hi","ml","te","kn","bn","mr","es","fr","de","ja"}
        u.preferred_language=preferred_language if preferred_language in allowed_languages else "en"
        u.ai_response_style=ai_response_style if ai_response_style in ("concise","simple","detailed") else "detailed"
        u.elevenlabs_voice_id=elevenlabs_voice_id.strip()[:128]
        u.speaking_speed=max(0.7,min(1.2,speaking_speed))
        u.auto_speak_responses=auto_speak_responses
        u.high_contrast=high_contrast
        u.reduce_motion=reduce_motion
        u.font_scale=max(0.85,min(1.5,font_scale))
        u.consent_save_conversations=consent_save_conversations
        u.consent_save_transcripts=consent_save_transcripts
        u.consent_save_documents=consent_save_documents
        db.commit()
        voices = []
        api_key = os.getenv("ELEVENLABS_API_KEY")
        if api_key:
            try:
                response = requests.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": api_key}, timeout=8)
                response.raise_for_status()
                voices = [{"voice_id": v["voice_id"], "name": v["name"]} for v in response.json().get("voices", [])]
            except Exception:
                voices = []
        return render(req,"settings.html",user=u,saved=True,voices=voices)

@app.get("/profile",response_class=HTMLResponse)
def profile(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"profile.html",user=u,saved=False,error=None)

@app.post("/profile",response_class=HTMLResponse)
def save_profile(req:Request,name:str=Form(...)):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        clean_name=name.strip()
        if not clean_name or len(clean_name)>100:
            return render(req,"profile.html",user=u,saved=False,error="Enter a name between 1 and 100 characters.")
        u.name=clean_name
        db.commit()
        return render(req,"profile.html",user=u,saved=True,error=None)

@app.post("/speak")
def speak(req:Request,text:str=Form(...)):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: raise HTTPException(401)
        voice_id=u.elevenlabs_voice_id or os.getenv("ELEVENLABS_VOICE_ID")
        speed=u.speaking_speed or 1.0
    result=speech(text,voice_id=voice_id,speed=speed)
    if isinstance(result,str): return HTMLResponse(result,503)
    return Response(result,media_type="audio/mpeg")
