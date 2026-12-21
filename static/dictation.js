(()=> {
 const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR)return;
 const targets=[...document.querySelectorAll('textarea:not(#eva-prompt),input[type="text"]')].filter(el=>!el.disabled&&!el.readOnly);
 targets.forEach((field)=>{
   if(field.dataset.voiceReady)return;field.dataset.voiceReady='1';
   const button=document.createElement('button');button.type='button';button.className='button-ghost eva-dictate-button';button.textContent='🎙 Speak';button.setAttribute('aria-label','Dictate into this field');
   button.style.marginTop='6px';button.style.fontSize='0.85rem';
   field.insertAdjacentElement('afterend',button);
   let recognition=null;
   button.addEventListener('click',()=>{
     if(recognition){try{recognition.stop();}catch(_){}}
     recognition=new SR();recognition.lang='en-IN';recognition.continuous=false;recognition.interimResults=false;
     button.disabled=true;button.textContent='Listening…';
     recognition.onresult=(event)=>{
       const spoken=event.results[0][0].transcript.trim();
       if(spoken){const start=field.selectionStart??field.value.length,end=field.selectionEnd??field.value.length;field.value=field.value.slice(0,start)+(field.value?' ':'')+spoken+field.value.slice(end);field.dispatchEvent(new Event('input',{bubbles:true}));}
     };
     recognition.onerror=(event)=>{button.textContent=event.error==='not-allowed'?'Allow microphone':'Try again';};
     recognition.onend=()=>{button.disabled=false;if(button.textContent==='Listening…')button.textContent='🎙 Speak';};
     try{recognition.start();}catch(_){button.disabled=false;button.textContent='🎙 Speak';}
   });
 });
})();