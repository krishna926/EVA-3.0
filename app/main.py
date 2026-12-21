import os, base64
from pathlib import Path
from urllib.parse import urlsplit
from dotenv import load_dotenv

# Load local .env before modules read environment variables.
load_dotenv()

from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.concurrency import run_in_threadpool
from sqlalchemy import select
from passlib.context import CryptContext
from authlib.integrations.starlette_client import OAuth
from .db import Base, engine, SessionLocal
from .models import User, Chat, Message
from .ai import chat, vision, speech, transcribe, video_analysis, format_document

BASE=Path(__file__).resolve().parent.parent
Base.metadata.create_all(engine)
app=FastAPI(title="EVA")
SESSION_SECRET = os.getenv("SESSION_SECRET")
if not SESSION_SECRET:
    if os.getenv("VERCEL"):
        raise RuntimeError("SESSION_SECRET must be configured in Vercel Environment Variables.")
    SESSION_SECRET = base64.urlsafe_b64encode(os.urandom(48)).decode("ascii")
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, https_only=os.getenv("COOKIE_SECURE", "true" if os.getenv("VERCEL") else "false").lower()=="true", same_site="lax")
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

def audio_uri(text):
    audio, error = speech(text)
    return ("data:audio/wav;base64," + base64.b64encode(audio).decode("ascii"), None) if audio else (None, error)

def allowed_audio_mime(upload):
    return (upload.content_type or "").split(";", 1)[0].strip().lower()

def workspace_route(prompt):
    """Resolve explicit, safe navigation intents for the website workspace."""
    text=" ".join((prompt or "").lower().strip().split()).strip(" .!?")
    aliases={
        "/dashboard":("open dashboard","go to dashboard","show dashboard","open home","go home"),
        "/vision":("open vision","go to vision","open eva vision","open image analyzer","open image analysis"),
        "/video":("open video","go to video","open video intelligence"),
        "/hearing":("open hearing","go to hearing","open hearing tools"),
        "/captions":("open captions","go to captions","open live captions"),
        "/write":("open document writer","go to document writer","open voice document writer"),
        "/settings":("open settings","go to settings","open preferences"),
        "/profile":("open profile","go to profile","open my profile"),
        "/chat":("open chat","go to chat","open ai assistant","talk to eva","start live voice")
    }
    for path, phrases in aliases.items():
        if text in phrases:
            return path
    return None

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
    if len(password)<10: return render(req,"auth.html",mode="register",error="Password must be at least 10 characters.")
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
    # Keep the OAuth start and callback on the same canonical host. Starting
    # on a Vercel preview/alias host but returning to the production callback
    # loses the host-only session cookie and causes the first sign-in attempt
    # to fail state validation.
    callback_host=urlsplit(redirect_uri).netloc
    if callback_host and req.url.netloc.lower()!=callback_host.lower():
        canonical_origin=f"{urlsplit(redirect_uri).scheme}://{callback_host}"
        return RedirectResponse(f"{canonical_origin}/auth/google",status_code=307)
    return await oauth.google.authorize_redirect(req,redirect_uri,prompt="select_account")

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
    except Exception as exc:
        # Keep OAuth diagnostics in deployment logs; never expose tokens or secrets in the browser.
        print(f"Google OAuth callback error: {type(exc).__name__}: {str(exc)[:500]}")
        return render(req,"auth.html",mode="login",error="Google sign-in could not be completed on this attempt. Please try again once. If it repeats, check the Vercel function log for the exact OAuth error.")

@app.post("/logout")
def logout(req:Request): req.session.clear(); return RedirectResponse("/",303)

@app.get("/dashboard",response_class=HTMLResponse)
def dashboard(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        chats=db.scalars(select(Chat).where(Chat.user_id==u.id).order_by(Chat.id.desc()).limit(12)).all()
        return render(req,"dashboard.html",user=u,chats=chats)

@app.get("/chat",response_class=HTMLResponse)
def chatpage(req:Request,cid:int|None=None):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        c=db.get(Chat,cid) if cid else None
        if c and c.user_id!=u.id: raise HTTPException(404)
        msgs=db.scalars(select(Message).where(Message.chat_id==c.id).order_by(Message.id)).all() if c else []
        return render(req,"chat.html",user=u,chat=c,messages=msgs)

@app.post("/chat")
def send(req:Request,prompt:str=Form(...),cid:str|None=Form(None)):
    # HTML hidden inputs submit an empty string for a new conversation.
    # Parse only positive integer chat IDs; never let an empty value become a 422 error.
    raw_cid=(cid or "").strip()
    route=workspace_route(prompt)
    if route:
        return RedirectResponse(route + ("#live-voice" if route == "/chat" else ""),303)
    chat_id=int(raw_cid) if raw_cid.isdigit() and int(raw_cid)>0 else None
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        c=db.get(Chat,chat_id) if chat_id else None
        if c and c.user_id!=u.id: raise HTTPException(404)
        if not c:
            c=Chat(user_id=u.id,title=prompt[:70])
            db.add(c)
            db.commit()
            db.refresh(c)
        conversation_id=c.id
        history=db.scalars(select(Message).where(Message.chat_id==conversation_id).order_by(Message.id.desc()).limit(12)).all()
        history_data=[{"role":m.role,"content":m.content} for m in reversed(history)]
        db.add(Message(chat_id=conversation_id,role="user",content=prompt))
        db.commit()
    # Do not hold a PostgreSQL connection while waiting for Gemini.
    answer=chat(prompt,history_data)
    with SessionLocal() as db:
        db.add(Message(chat_id=conversation_id,role="assistant",content=answer))
        db.commit()
    return RedirectResponse(f"/chat?cid={conversation_id}",303)


@app.post("/api/chat")
async def live_chat_api(req:Request):
    try:
        payload=await req.json()
        prompt=str(payload.get("prompt","")).strip()
        raw_cid=str(payload.get("cid") or "").strip()
    except Exception:
        return JSONResponse({"error":"Invalid chat request."},status_code=400)
    if not prompt or len(prompt)>6000:
        return JSONResponse({"error":"Message must contain 1 to 6000 characters."},status_code=400)
    route=workspace_route(prompt)
    if route:
        return JSONResponse({"action":route,"cid":None})
    chat_id=int(raw_cid) if raw_cid.isdigit() and int(raw_cid)>0 else None
    with SessionLocal() as db:
        u=who(req,db)
        if not u:
            return JSONResponse({"error":"Please sign in again."},status_code=401)
        conversation=db.get(Chat,chat_id) if chat_id else None
        if conversation and conversation.user_id!=u.id:
            raise HTTPException(404)
        if not conversation:
            conversation=Chat(user_id=u.id,title=prompt[:70])
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
        conversation_id=conversation.id
        history=db.scalars(select(Message).where(Message.chat_id==conversation_id).order_by(Message.id.desc()).limit(12)).all()
        history_data=[{"role":x.role,"content":x.content} for x in reversed(history)]
        db.add(Message(chat_id=conversation_id,role="user",content=prompt))
        db.commit()
    answer=await run_in_threadpool(chat,prompt,history_data)
    with SessionLocal() as db:
        db.add(Message(chat_id=conversation_id,role="assistant",content=answer))
        db.commit()
    return JSONResponse({"answer":answer,"cid":conversation_id})

@app.get("/vision",response_class=HTMLResponse)
def visionpage(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"vision.html",user=u,result=None,error=None)
@app.post("/vision",response_class=HTMLResponse)
async def visionpage_post(req:Request,image:UploadFile=File(...),question:str=Form("Describe this image.")):
    with SessionLocal() as db:
        user=who(req,db)
    if not user: return RedirectResponse("/login",303)
    raw=await image.read()
    if not raw or len(raw)>8*1024*1024:
        return render(req,"vision.html",user=user,result=None,error="Image must be non-empty and no larger than 8 MB.")
    mime=(image.content_type or "").split(";",1)[0].strip().lower()
    if mime not in ("image/jpeg","image/png","image/webp"):
        return render(req,"vision.html",user=user,result=None,error="Use JPG, PNG or WEBP.")
    result=await run_in_threadpool(vision,raw,mime,question)
    if result.startswith(("Gemini API error","Gemini is not configured","Could not connect")):
        return render(req,"vision.html",user=user,result=None,error=result)
    # Return the visual analysis immediately. Gemini TTS runs only after an explicit request.
    return render(req,"vision.html",user=user,result=result,error=None)


@app.post("/api/transcribe")
async def transcribe_api(req:Request,audio:UploadFile=File(...)):
    with SessionLocal() as db:
        if not who(req,db): return JSONResponse({"error":"Please sign in again."},status_code=401)
    allowed={"audio/webm","audio/ogg","audio/wav","audio/x-wav","audio/mpeg","audio/mp4","audio/aac"}
    mime=allowed_audio_mime(audio)
    if mime not in allowed:
        return JSONResponse({"error":"Unsupported audio format. Please try recording again."},status_code=415)
    raw=await audio.read()
    if not raw or len(raw)>15*1024*1024:
        return JSONResponse({"error":"Recording is empty or exceeds 15 MB."},status_code=413)
    transcript=await run_in_threadpool(transcribe,raw,mime)
    if transcript.startswith(("Gemini ","Could not connect")):
        return JSONResponse({"error":transcript},status_code=502)
    return JSONResponse({"transcript":transcript})

@app.get("/video",response_class=HTMLResponse)
def video_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"video.html",user=u,result=None,error=None)

@app.post("/video",response_class=HTMLResponse)
async def video_page_post(req:Request,video:UploadFile=File(...),question:str=Form("Summarize this video and explain its important events.")):
    with SessionLocal() as db:
        user=who(req,db)
    if not user: return RedirectResponse("/login",303)
    allowed={"video/mp4","video/webm","video/quicktime","video/mpeg"}
    if video.content_type not in allowed:
        return render(req,"video.html",user=user,result=None,error="Please upload MP4, WEBM, MOV or MPEG video.")
    raw=await video.read()
    if not raw or len(raw)>20*1024*1024:
        return render(req,"video.html",user=user,result=None,error="Video must be non-empty and no larger than 20 MB.")
    result=await run_in_threadpool(video_analysis,raw,video.content_type,question)
    if result.startswith(("Gemini API error","Gemini is not configured","Could not connect")):
        return render(req,"video.html",user=user,result=None,error=result)
    # Video results remain text-only; no TTS request is started automatically.
    return render(req,"video.html",user=user,result=result,error=None)


@app.get("/settings",response_class=HTMLResponse)
def settings(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"settings.html",user=u,saved=False)
@app.post("/settings")
def save_settings(req:Request,theme:str=Form("dark"),accent:str=Form("#39d5ff")):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        u.theme=theme if theme in ("dark","light") else "dark"
        u.accent=accent if len(accent)==7 and accent.startswith("#") else "#39d5ff"
        db.commit()
        return render(req,"settings.html",user=u,saved=True)

@app.post("/transcribe",response_class=HTMLResponse)
async def transcribe_audio(req:Request,audio:UploadFile=File(...),cid:str|None=Form(None)):
    raw_cid=(cid or "").strip()
    chat_id=int(raw_cid) if raw_cid.isdigit() and int(raw_cid)>0 else None
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        c=db.get(Chat,chat_id) if chat_id else None
        if c and c.user_id!=u.id: raise HTTPException(404)
        allowed={"audio/mpeg","audio/mp3","audio/wav","audio/x-wav","audio/webm","audio/ogg","audio/mp4","audio/aac","audio/flac"}
        mime=allowed_audio_mime(audio)
        if mime not in allowed:
            return render(req,"chat.html",user=u,chat=c,messages=[],transcribed_text="",notice="Please upload an MP3, WAV, WEBM, OGG, M4A or AAC audio recording.")
        raw=await audio.read()
        if not raw or len(raw)>15*1024*1024:
            return render(req,"chat.html",user=u,chat=c,messages=[],transcribed_text="",notice="Audio must be non-empty and no larger than 15 MB.")
        msgs=db.scalars(select(Message).where(Message.chat_id==c.id).order_by(Message.id)).all() if c else []
        user_for_render=u
        chat_for_render=c
    transcript=await run_in_threadpool(transcribe,raw,mime)
    failed=transcript.startswith(("Gemini API error","Gemini is not configured","Could not connect"))
    return render(req,"chat.html",user=user_for_render,chat=chat_for_render,messages=msgs,transcribed_text="" if failed else transcript,notice=transcript if failed else "Transcription ready. Review the text and press Send.")


@app.get("/write",response_class=HTMLResponse)
def write_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"document.html",user=u,transcript=None,draft=None,audio_uri=None,error=None,confirmed=False)

@app.post("/write/command",response_class=HTMLResponse)
async def write_voice_command(req:Request,instruction:str=Form(...),document_type:str=Form("formal letter")):
    instruction=instruction.strip()
    if not instruction or len(instruction)>6000:
        return RedirectResponse("/write",303)
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
    draft=await run_in_threadpool(format_document,instruction,document_type,"","Prepare a complete, editable draft from the user's spoken instruction. Do not send, submit, or claim the document has been sent.")
    if draft.startswith(("Gemini API error","Gemini is not configured","Could not connect")):
        return render(req,"document.html",user=u,transcript=instruction,draft=None,audio_uri=None,error=draft,confirmed=False,document_type=document_type)
    return render(req,"document.html",user=u,transcript=instruction,draft=draft,audio_uri=None,error=None,confirmed=False,document_type=document_type)

@app.post("/write/dictate",response_class=HTMLResponse)
async def write_dictate(req:Request,audio:UploadFile=File(...),document_type:str=Form("formal letter"),recipient:str=Form(""),context:str=Form("")):
    with SessionLocal() as db:
        user=who(req,db)
    if not user: return RedirectResponse("/login",303)
    mime=allowed_audio_mime(audio)
    allowed={"audio/mpeg","audio/mp3","audio/wav","audio/x-wav","audio/webm","audio/ogg","audio/mp4","audio/aac","audio/flac"}
    raw=await audio.read()
    if mime not in allowed or not raw or len(raw)>15*1024*1024:
        return render(req,"document.html",user=user,transcript=None,draft=None,audio_uri=None,error="Upload a supported audio recording up to 15 MB.",confirmed=False)
    transcript=await run_in_threadpool(transcribe,raw,mime)
    if transcript.startswith(("Gemini API error","Could not connect","Gemini is not configured")):
        return render(req,"document.html",user=user,transcript=None,draft=None,audio_uri=None,error=transcript,confirmed=False)
    draft=await run_in_threadpool(format_document,transcript,document_type,recipient,context)
    if draft.startswith(("Gemini API error","Gemini is not configured","Could not connect")):
        return render(req,"document.html",user=user,transcript=transcript,draft=None,audio_uri=None,error=draft,confirmed=False)
    return render(req,"document.html",user=user,transcript=transcript,draft=draft,audio_uri=None,error=None,confirmed=False,document_type=document_type,recipient=recipient,context=context)


@app.post("/write/approve",response_class=HTMLResponse)
async def write_approve(req:Request,content:str=Form(...),approval_audio:UploadFile|None=File(None),approval_text:str=Form("")):
    with SessionLocal() as db:
        user=who(req,db)
    if not user: return RedirectResponse("/login",303)
    content=content.strip()
    if not content or len(content)>12000:
        return render(req,"document.html",user=user,transcript=None,draft=content,audio_uri=None,error="Draft is empty or too long. Please review it.",confirmed=False)
    approved=approval_text.strip().lower() in {"i approve this draft","i approve","approve","ஆம் ஒப்புக்கொள்கிறேன்","சரி ஒப்புக்கொள்கிறேன்","ஒப்புக்கொள்கிறேன்"}
    if approval_audio and approval_audio.filename:
        mime=allowed_audio_mime(approval_audio)
        allowed={"audio/mpeg","audio/mp3","audio/wav","audio/x-wav","audio/webm","audio/ogg","audio/mp4","audio/aac","audio/flac"}
        raw=await approval_audio.read()
        if mime in allowed and raw and len(raw)<=15*1024*1024:
            spoken=(await run_in_threadpool(transcribe,raw,mime)).strip().lower()
            approved=any(phrase in spoken for phrase in ("i approve","i confirm","approve this draft","yes save","ஆம் ஒப்புக்கொள்கிறேன்","சரி ஒப்புக்கொள்கிறேன்","ஒப்புக்கொள்கிறேன்","ஆம் சேமிக்கவும்"))
    if not approved:
        return render(req,"document.html",user=user,transcript=None,draft=content,audio_uri=None,error="Approval was not detected. Nothing has been saved. Please use the approval button or record a clear approval phrase.",confirmed=False)
    encoded=base64.b64encode(content.encode("utf-8")).decode("ascii")
    return render(req,"document.html",user=user,transcript=None,draft=content,audio_uri=None,error=None,confirmed=True,download_uri="data:text/plain;charset=utf-8;base64,"+encoded)


@app.post("/speak")
def speak(req:Request,text:str=Form(...)):
    with SessionLocal() as db:
        if not who(req,db): raise HTTPException(401)
    audio,error=speech(text)
    if error: return HTMLResponse(error,503)
    return Response(audio,media_type="audio/wav",headers={"Content-Disposition":"inline; filename=eva-response.wav"})


@app.get("/captions",response_class=HTMLResponse)
def captions_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"captions.html",user=u)


@app.get("/hearing",response_class=HTMLResponse)
def hearing_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"hearing.html",user=u)


@app.get("/profile",response_class=HTMLResponse)
def profile_page(req:Request):
    with SessionLocal() as db:
        u=who(req,db)
        return RedirectResponse("/login",303) if not u else render(req,"profile.html",user=u,saved=False,error=None)

@app.post("/profile",response_class=HTMLResponse)
def profile_save(req:Request,name:str=Form(...)):
    with SessionLocal() as db:
        u=who(req,db)
        if not u: return RedirectResponse("/login",303)
        clean=name.strip()
        if not clean or len(clean)>100:
            return render(req,"profile.html",user=u,saved=False,error="Name must contain 1 to 100 characters.")
        u.name=clean
        db.commit()
        return render(req,"profile.html",user=u,saved=True,error=None)
