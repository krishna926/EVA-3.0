import os,base64,requests
MODEL=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
def call(contents):
 key=os.getenv("GEMINI_API_KEY")
 if not key:return "EVA AI is not configured. Add GEMINI_API_KEY to the server environment."
 try:
  r=requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",params={"key":key},json={"contents":contents},timeout=60);r.raise_for_status()
  return r.json()["candidates"][0]["content"]["parts"][0]["text"]
 except Exception as e:return f"AI request failed ({type(e).__name__}). Check server logs and API configuration."
def chat(prompt,history):
 contents=[{"role":"model" if x["role"]=="assistant" else "user","parts":[{"text":x["content"]}]} for x in history]
 contents.append({"role":"user","parts":[{"text":prompt}]})
 return call(contents)
def vision(data,mime,question):
 return call([{"role":"user","parts":[{"text":question},{"inline_data":{"mime_type":mime,"data":base64.b64encode(data).decode()}}]}])
def speech(text):
 key=os.getenv("ELEVENLABS_API_KEY"); voice=os.getenv("ELEVENLABS_VOICE_ID")
 if not key or not voice:return "Configure ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID."
 try:
  r=requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",headers={"xi-api-key":key,"Content-Type":"application/json"},json={"text":text[:4000],"model_id":os.getenv("ELEVENLABS_MODEL_ID","eleven_multilingual_v2")},timeout=60);r.raise_for_status();return r.content
 except Exception as e:return f"Voice request failed ({type(e).__name__})."
