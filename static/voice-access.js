(() => {
  if (window.__evaGlobalVoiceInstalled) return;
  window.__evaGlobalVoiceInstalled = true;
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const status = document.createElement('div');
  status.id = 'eva-global-voice-status';
  status.setAttribute('role', 'status');
  status.setAttribute('aria-live', 'polite');
  status.textContent = 'Hold Ctrl to speak to EVA';
  Object.assign(status.style, {position:'fixed',right:'18px',bottom:'18px',zIndex:'99999',padding:'10px 14px',borderRadius:'12px',background:'#101a2b',color:'#eaf7ff',border:'1px solid #39d5ff',font:'600 13px Inter,sans-serif',boxShadow:'0 8px 28px #0006',maxWidth:'min(88vw,320px)'});
  document.body.appendChild(status);
  let recognition = null, held = false, transcript = '', busy = false;
  const sayStatus = value => { status.textContent = value; };
  const clean = value => value.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu,' ').replace(/\s+/g,' ').trim();
  window.EVAReadAloud = async text => {
    const value = String(text || '').trim(); if (!value) return;
    try {
      const form = new FormData(); form.append('text', value.slice(0,12000));
      const response = await fetch('/speak',{method:'POST',body:form,credentials:'same-origin'});
      if (!response.ok) throw new Error('TTS unavailable');
      const audio = new Audio(URL.createObjectURL(await response.blob()));
      audio.onended = () => URL.revokeObjectURL(audio.src); await audio.play();
    } catch (_) {
      if ('speechSynthesis' in window) { window.speechSynthesis.cancel(); window.speechSynthesis.speak(new SpeechSynthesisUtterance(value)); }
      else sayStatus('Voice playback is not supported in this browser.');
    }
  };
  async function execute(raw) {
    const phrase = clean(raw);
    if (!phrase) { sayStatus('I did not catch that. Hold Ctrl and try again.'); return; }
    if (/^(open|go to|show|take me to) (the )?(image analyzer|image analysis|vision|eva vision)$/.test(phrase)) {
      sayStatus('Opening EVA Vision. Upload an image and EVA can describe it aloud.'); location.assign('/vision'); return;
    }
    if (/^(open|go to|show|take me to) (the )?(eva|eva assistant|chat|ai assistant)$/.test(phrase) || /^(talk to|speak to|start conversation with) eva$/.test(phrase)) {
      sayStatus('Opening live conversation with EVA.'); location.assign('/chat#live-voice'); return;
    }
    const routes = [
      [/^(open|go to|show|take me to) (the )?(dashboard|home)$/,'/dashboard'],
      [/^(open|go to|show|take me to) (the )?(video|video intelligence)$/,'/video'],
      [/^(open|go to|show|take me to) (the )?(hearing|hearing tools)$/,'/hearing'],
      [/^(open|go to|show|take me to) (the )?(captions|live captions)$/,'/captions'],
      [/^(open|go to|show|take me to) (the )?(settings|preferences)$/,'/settings'],
      [/^(open|go to|show|take me to) (the )?(profile|my profile)$/,'/profile'],
      [/^(open|go to|show|take me to) (the )?(document writer|voice document writer|write)$/,'/write']
    ];
    const match = routes.find(([pattern]) => pattern.test(phrase));
    if (match) { sayStatus('Opening ' + match[1].slice(1) + '.'); location.assign(match[1]); return; }
    if (/^(read|speak|explain|describe) (this|the image|the result|it)$/.test(phrase) || /^(read it aloud|explain this image aloud|describe this image aloud)$/.test(phrase)) {
      const answer = document.querySelector('.answer');
      if (answer) { sayStatus('EVA is describing the result aloud.'); await window.EVAReadAloud(answer.innerText); }
      else sayStatus('Open EVA Vision and upload an image first.');
      return;
    }
    if (/^(stop speaking|stop reading|be quiet)$/.test(phrase)) {
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
      document.querySelectorAll('audio').forEach(a => a.pause()); sayStatus('Voice playback stopped.'); return;
    }
    sayStatus('Sending your request to EVA.');
    location.assign('/chat?voicePrompt=' + encodeURIComponent(raw.trim()) + '#live-voice');
  }
  function start() {
    if (!SpeechRecognition) { sayStatus('Voice control needs Microsoft Edge or Chrome with microphone permission.'); return; }
    if (held || busy) return;
    held = true; transcript = ''; recognition = new SpeechRecognition();
    recognition.lang = 'en-IN'; recognition.continuous = true; recognition.interimResults = false;
    recognition.onresult = event => { for (let i=event.resultIndex;i<event.results.length;i++) if(event.results[i].isFinal) transcript += ' ' + event.results[i][0].transcript; };
    recognition.onerror = event => { if(event.error==='not-allowed') sayStatus('Allow microphone access for EVA in Edge site settings.'); else if(event.error!=='no-speech'&&event.error!=='aborted') sayStatus('Voice input: '+event.error); };
    recognition.onend = async () => {
      if (!held) { busy=true; const spoken=transcript.trim(); if(spoken) await execute(spoken); else sayStatus('No speech detected. Hold Ctrl and try again.'); busy=false; recognition=null; }
    };
    try { recognition.start(); sayStatus('Listening… release Ctrl when you finish'); }
    catch (_) { held=false; sayStatus('Could not start microphone. Try again.'); }
  }
  function stop() { if(!held)return; held=false; sayStatus('Processing your voice command…'); try{recognition&&recognition.stop();}catch(_){} }
  document.addEventListener('keydown',event=>{
    if(event.key!=='Control'||event.repeat||event.altKey||event.metaKey||event.shiftKey)return;
    const el=event.target;if(el&&(el.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)))return;start();
  });
  document.addEventListener('keyup',event=>{if(event.key==='Control')stop();});
  window.addEventListener('blur',stop);
  status.addEventListener('click',()=>sayStatus(SpeechRecognition?'Hold Ctrl, speak a command, then release Ctrl.':'Use Microsoft Edge or Chrome and allow microphone access.'));
})();