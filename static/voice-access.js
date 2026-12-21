(() => {
  if (window.__evaGlobalVoiceInstalled) return;
  window.__evaGlobalVoiceInstalled = true;
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const status = document.createElement('div');
  status.id = 'eva-global-voice-status';
  status.setAttribute('role','status'); status.setAttribute('aria-live','assertive');
  status.textContent = 'Hold Ctrl, speak to EVA, then release';
  Object.assign(status.style,{position:'fixed',right:'18px',bottom:'18px',zIndex:'99999',padding:'11px 15px',borderRadius:'12px',background:'#101a2b',color:'#eaf7ff',border:'1px solid #39d5ff',font:'600 13px Inter,sans-serif',boxShadow:'0 8px 28px #0006',maxWidth:'min(88vw,340px)'});
  document.body.appendChild(status);
  let recognition=null,held=false,transcript='',busy=false;
  const speakText=message=>{
    if(!('speechSynthesis' in window)||!message)return;
    window.speechSynthesis.cancel();
    const utterance=new SpeechSynthesisUtterance(message);
    utterance.lang='en-IN';utterance.rate=1.02;
    const voices=window.speechSynthesis.getVoices();
    const voice=voices.find(v=>/en-IN/i.test(v.lang))||voices.find(v=>/^en/i.test(v.lang));
    if(voice)utterance.voice=voice;
    window.speechSynthesis.speak(utterance);
  };
  const sayStatus=(message,speak=false)=>{status.textContent=message;if(speak)speakText(message);};
  const navigateWithAnnouncement=(path,message)=>{
    try{sessionStorage.setItem('eva-voice-announcement',message);}catch(_){}
    location.assign(path);
  };
  try{
    const announcement=sessionStorage.getItem('eva-voice-announcement');
    if(announcement){sessionStorage.removeItem('eva-voice-announcement');sayStatus(announcement,true);}
  }catch(_){}
  const clean=value=>String(value||'').toLowerCase().replace(/[^\p{L}\p{N}\s]/gu,' ').replace(/\s+/g,' ').trim();
  const visible=el=>!!el&&!el.disabled&&el.getAttribute('aria-hidden')!=='true'&&el.getClientRects().length>0;
  const clickNamed=name=>{
    const wanted=clean(name);
    const candidates=[...document.querySelectorAll('button,a,label,[role="button"],input[type="submit"],input[type="file"],select')].filter(visible);
    const target=candidates.find(el=>clean(el.innerText||el.value||el.getAttribute('aria-label')||'')===wanted)
      ||candidates.find(el=>clean(el.innerText||el.value||el.getAttribute('aria-label')||'').includes(wanted));
    if(target){target.click();return true;}return false;
  };
  const readResult=()=>{
    const el=document.querySelector('.answer,#hearing-result,#caption-output,.chat-window')||document.querySelector('main');
    if(el){window.EVAReadAloud(el.innerText);sayStatus('Reading the current result aloud.');return true;}return false;
  };
  async function execute(raw){
    const phrase=clean(raw);if(!phrase){sayStatus('I did not catch that. Hold Ctrl and try again.',true);return;}
    const nav=[
      [/^(open|go to|show|take me to) (the )?(dashboard|home)$/,'/dashboard','Opening dashboard.'],
      [/^(open|go to|show|take me to) (the )?(image analyzer|image analysis|vision|eva vision)$/,'/vision','Opening EVA Vision.'],
      [/^(open|go to|show|take me to) (the )?(eva|eva assistant|chat|ai assistant)$/,'/chat#live-voice','Opening live conversation with EVA.'],
      [/^(open|go to|show|take me to) (the )?(video|video intelligence)$/,'/video','Opening Video Intelligence.'],
      [/^(open|go to|show|take me to) (the )?(hearing|hearing tools)$/,'/hearing','Opening Hearing Tools.'],
      [/^(open|go to|show|take me to) (the )?(captions|live captions)$/,'/captions','Opening Live Captions.'],
      [/^(open|go to|show|take me to) (the )?(settings|preferences)$/,'/settings','Opening settings.'],
      [/^(open|go to|show|take me to) (the )?(profile|my profile)$/,'/profile','Opening your profile.'],
      [/^(open|go to|show|take me to) (the )?(document writer|voice document writer|write)$/,'/write','Opening Voice Document Writer.']
    ];
    const route=nav.find(([pattern])=>pattern.test(phrase));
    if(route){navigateWithAnnouncement(route[1],route[2]);return;}
    if(/^(read|read aloud|speak|describe|explain) (this|the result|the document|the transcript|the page|it)$/.test(phrase)||phrase==='read everything aloud'){
      if(!readResult())sayStatus('There is no result to read on this page.',true);return;
    }
    if(/^(stop speaking|stop reading|be quiet)$/.test(phrase)){if(window.speechSynthesis)window.speechSynthesis.cancel();document.querySelectorAll('audio').forEach(a=>a.pause());sayStatus('Stopped speaking.');return;}
    if(/^(start|turn on) captions$/.test(phrase)){if(clickNamed('Start captions'))sayStatus('Starting live captions.',true);else sayStatus('Start captions is not available on this page.',true);return;}
    if(/^(stop|turn off) captions$/.test(phrase)){if(clickNamed('Stop'))sayStatus('Stopping captions.');else sayStatus('Captions are not running here.',true);return;}
    if(/^(transcribe|transcribe this|transcribe audio)$/.test(phrase)){
      if(location.pathname==='/hearing'){if(clickNamed('Transcribe audio'))sayStatus('Transcribing the selected audio.',true);else sayStatus('Choose an audio file first.',true);return;}
      if(location.pathname==='/video'){const form=document.querySelector('form[method="post"]');const file=form?.querySelector('input[type="file"]');if(file?.files?.length){form.requestSubmit();sayStatus('Starting video analysis and transcription.',true);}else sayStatus('Choose a video file first.',true);return;}
    }
    if(/^(analyze|analyse) (this )?video$/.test(phrase)&&location.pathname==='/video'){
      const form=document.querySelector('form[method="post"]');const file=form?.querySelector('input[type="file"]');
      if(file?.files?.length){form.requestSubmit();sayStatus('Analyzing your video now.',true);}else sayStatus('Please choose a video file first.',true);return;
    }
    if(/^(analyze|analyse) (this )?(image|photo)$/.test(phrase)&&location.pathname==='/vision'){
      const form=document.querySelector('form[method="post"]');const file=form?.querySelector('input[type="file"]');
      if(file?.files?.length){form.requestSubmit();sayStatus('Analyzing your image now.',true);}else sayStatus('Please choose an image first.',true);return;
    }
    if(/^(copy|copy the) (transcript|text)$/.test(phrase)){
      const field=document.querySelector('#hearing-result');
      if(field){try{await navigator.clipboard.writeText(field.value);sayStatus('Transcript copied.',true);}catch(_){sayStatus('Clipboard permission is unavailable.');}return;}
    }
    if(/^(download|download the) (document|file|approved document)$/.test(phrase)){
      const link=[...document.querySelectorAll('a[download]')].find(visible);
      if(link){link.click();sayStatus('Downloading the document.',true);return;}
      sayStatus('There is no approved downloadable document yet. Review and approve the draft first.',true);return;
    }
    if(/^(approve|approve this draft|i approve this draft|confirm this draft)$/.test(phrase)&&location.pathname==='/write'){
      const button=[...document.querySelectorAll('button[type="submit"]')].find(el=>clean(el.value||el.innerText).includes('approve'));
      if(button){sayStatus('Submitting your approval and preparing the download.',true);button.click();return;}
      sayStatus('There is no draft awaiting approval.',true);return;
    }
    if(/^(click|press) (.+)$/.test(phrase)){
      const name=phrase.replace(/^(click|press) /,'');
      if(clickNamed(name)){sayStatus('Activated '+name+'.',true);return;}
      sayStatus('I could not find a control named '+name+'.',true);return;
    }
    if(location.pathname==='/write' && /^(create|write|draft|prepare) /.test(phrase)){
      const type=phrase.includes('email')?'email':phrase.includes('informal letter')?'informal letter':phrase.includes('paragraph')?'paragraph':phrase.includes('notes')?'notes':phrase.includes('form response')?'form response':'formal letter';
      const data=new FormData();data.append('instruction',raw.trim());data.append('document_type',type);
      sayStatus('Preparing your document. This may take a moment.',true);
      try{const response=await fetch('/write/command',{method:'POST',body:data,credentials:'same-origin'});if(!response.ok)throw new Error('Document preparation failed.');const html=await response.text();document.open();document.write(html);document.close();sayStatus('Your draft is ready. Review it before approving or downloading.',true);}
      catch(_){sayStatus('I could not prepare the document. Please try again.',true);}return;
    }
    if(/^(talk to|speak to|start conversation with) eva$/.test(phrase)){navigateWithAnnouncement('/chat#live-voice','Opening live conversation with EVA.');return;}
    // Unmatched speech becomes a spoken conversational turn with EVA instead
    // of ending in a dead-end status message.
    navigateWithAnnouncement('/chat?voicePrompt='+encodeURIComponent(raw),'Opening EVA conversation.');
  }
  function start(){
    if(!SpeechRecognition){sayStatus('Voice control requires Microsoft Edge or Chrome and microphone permission.',true);return;}
    if(held||busy)return;held=true;transcript='';recognition=new SpeechRecognition();recognition.lang='en-IN';recognition.continuous=true;recognition.interimResults=false;
    recognition.onresult=event=>{for(let i=event.resultIndex;i<event.results.length;i++)if(event.results[i].isFinal)transcript+=' '+event.results[i][0].transcript;};
    recognition.onerror=event=>{if(event.error==='not-allowed')sayStatus('Allow microphone access for EVA in browser site settings.',true);else if(event.error!=='no-speech'&&event.error!=='aborted')sayStatus('Voice input error: '+event.error);};
    recognition.onend=async()=>{if(!held){busy=true;const spoken=transcript.trim();if(spoken)await execute(spoken);else sayStatus('No speech detected. Hold Ctrl and try again.');busy=false;recognition=null;}};
    try{recognition.start();sayStatus('Listening. Speak your command, then release Ctrl.');}catch(_){held=false;sayStatus('Could not start the microphone. Try again.',true);}
  }
  function stop(){if(!held)return;held=false;sayStatus('Processing your command.');try{recognition&&recognition.stop();}catch(_){}}
  document.addEventListener('keydown',event=>{if(event.key!=='Control'||event.repeat||event.altKey||event.metaKey||event.shiftKey)return;start();});
  document.addEventListener('keyup',event=>{if(event.key==='Control')stop();});
  window.addEventListener('blur',stop);
  status.addEventListener('click',()=>sayStatus(SpeechRecognition?'Hold Ctrl, speak one command, then release Ctrl.':'Use Microsoft Edge or Chrome and allow microphone access.'));
})();