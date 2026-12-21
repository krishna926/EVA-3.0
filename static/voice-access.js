(() => {
  if (window.__evaGlobalVoiceInstalled) return;
  window.__evaGlobalVoiceInstalled = true;
  if (!document.querySelector('#main-content')) return;

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const button = document.createElement('button');
  button.id = 'eva-global-voice-button';
  button.type = 'button';
  button.textContent = '🎙 EVA Voice';
  button.setAttribute('aria-label', 'Start voice control for EVA');
  button.setAttribute('aria-pressed', 'false');
  Object.assign(button.style, {
    position: 'fixed', right: '18px', bottom: '18px', zIndex: '99999',
    padding: '13px 18px', borderRadius: '999px', background: '#10243a',
    color: '#eaf7ff', border: '1px solid #39d5ff', font: '600 13px Inter,sans-serif',
    boxShadow: '0 8px 28px #0006', cursor: 'pointer'
  });
  const languagePicker = document.createElement('select');
  languagePicker.id = 'eva-global-voice-language';
  languagePicker.setAttribute('aria-label', 'Voice recognition language');
  [
    ['en-IN', 'English'],
    ['ta-IN', 'தமிழ்'],
    ['hi-IN', 'हिन्दी']
  ].forEach(([value, label]) => {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = label;
    languagePicker.appendChild(option);
  });
  try {
    const savedLanguage = localStorage.getItem('eva-global-voice-language');
    if (savedLanguage && ['en-IN', 'ta-IN', 'hi-IN'].includes(savedLanguage)) languagePicker.value = savedLanguage;
  } catch (_) {}
  Object.assign(languagePicker.style, {
    position: 'fixed', right: '148px', bottom: '18px', zIndex: '99999',
    width: '104px', padding: '12px 8px', borderRadius: '999px',
    background: '#10243a', color: '#eaf7ff', border: '1px solid #294b66',
    font: '600 12px Inter,sans-serif'
  });
  languagePicker.addEventListener('change', () => {
    try { localStorage.setItem('eva-global-voice-language', languagePicker.value); } catch (_) {}
  });

  const status = document.createElement('div');
  status.id = 'eva-global-voice-status';
  status.setAttribute('role', 'status');
  status.setAttribute('aria-live', 'polite');
  Object.assign(status.style, {
    position: 'fixed', right: '18px', bottom: '76px', zIndex: '99999',
    padding: '9px 13px', borderRadius: '10px', background: '#101a2b',
    color: '#eaf7ff', border: '1px solid #294b66', font: '500 12px Inter,sans-serif',
    boxShadow: '0 8px 28px #0006', maxWidth: 'min(88vw,340px)', display: 'none'
  });
  document.body.append(languagePicker, button, status);

  let recognition = null;
  let recording = false;
  let busy = false;
  let transcript = '';
  let activeAudio = null;
  let activeController = null;
  let activeObjectUrl = null;

  const setStatus = (message, show = true) => {
    status.textContent = message;
    status.style.display = show ? 'block' : 'none';
  };
  const stopSpeaking = () => {
    if (activeController) activeController.abort();
    activeController = null;
    if (activeAudio) {
      activeAudio.pause();
      activeAudio.removeAttribute('src');
      activeAudio.load();
    }
    activeAudio = null;
    if (activeObjectUrl) URL.revokeObjectURL(activeObjectUrl);
    activeObjectUrl = null;
  };

  // All generated speech comes from EVA's authenticated Gemini TTS endpoint.
  window.EVAReadAloud = async (rawText) => {
    const text = String(rawText || '').trim();
    if (!text) { setStatus('There is no text to read on this page.'); return false; }
    stopSpeaking();
    const controller = new AbortController();
    activeController = controller;
    const chunks = [];
    let remaining = text;
    while (remaining.length) {
      if (remaining.length <= 3200) { chunks.push(remaining); break; }
      let cut = remaining.lastIndexOf('. ', 3200);
      if (cut < 1200) cut = remaining.lastIndexOf(' ', 3200);
      if (cut < 1) cut = 3200;
      chunks.push(remaining.slice(0, cut + 1).trim());
      remaining = remaining.slice(cut + 1).trim();
    }
    try {
      for (let i = 0; i < chunks.length; i++) {
        if (controller.signal.aborted) return false;
        setStatus(chunks.length > 1 ? 'EVA is reading aloud (' + (i + 1) + '/' + chunks.length + ')…' : 'EVA is reading aloud…');
        const form = new FormData();
        form.append('text', chunks[i]);
        const response = await fetch('/speak', {
          method: 'POST', body: form, credentials: 'same-origin', signal: controller.signal
        });
        if (!response.ok) {
          const detail = await response.text();
          throw new Error(detail || 'Gemini speech generation failed.');
        }
        const blob = await response.blob();
        activeObjectUrl = URL.createObjectURL(blob);
        activeAudio = new Audio(activeObjectUrl);
        await new Promise((resolve, reject) => {
          activeAudio.onended = resolve;
          activeAudio.onerror = () => reject(new Error('Audio playback failed in this browser.'));
          activeAudio.play().catch(reject);
        });
        URL.revokeObjectURL(activeObjectUrl);
        activeObjectUrl = null;
        activeAudio = null;
      }
      if (activeController === controller) activeController = null;
      setStatus('Finished reading.');
      return true;
    } catch (error) {
      if (error.name !== 'AbortError') setStatus(error.message || 'Could not play Gemini speech.');
      if (activeController === controller) activeController = null;
      return false;
    }
  };

  window.EVAStopSpeaking = stopSpeaking;

  const clean = value => String(value || '').toLowerCase()
    .replace(/[^\p{L}\p{N}\s]/gu, ' ').replace(/\s+/g, ' ').trim();
  const navigate = (path, message) => {
    try { sessionStorage.setItem('eva-voice-announcement', message); } catch (_) {}
    location.assign(path);
  };
  try {
    const announcement = sessionStorage.getItem('eva-voice-announcement');
    if (announcement) {
      sessionStorage.removeItem('eva-voice-announcement');
      setStatus(announcement);
    }
  } catch (_) {}

  const readPage = () => {
    const main = document.querySelector('#main-content, main');
    if (!main) return false;
    const clone = main.cloneNode(true);
    clone.querySelectorAll('button,form,input,select,textarea,script,style,nav,[aria-hidden="true"]').forEach(el => el.remove());
    const text = clone.innerText || clone.textContent || '';
    if (!text.trim()) return false;
    window.EVAReadAloud(text);
    return true;
  };

  async function execute(raw) {
    const phrase = clean(raw);
    if (!phrase) { setStatus('I did not catch that. Tap EVA Voice and try again.'); return; }
    const routes = [
      [/^(open|go to|show|take me to) (the )?(dashboard|home)$/, '/dashboard', 'Opening dashboard.'],
      [/^(open|go to|show|take me to) (the )?(image analyzer|image analysis|vision|eva vision)$/, '/vision', 'Opening EVA Vision.'],
      [/^(open|go to|show|take me to) (the )?(eva|eva assistant|chat|ai assistant)$/, '/chat#live-voice', 'Opening EVA conversation.'],
      [/^(open|go to|show|take me to) (the )?(video|video intelligence)$/, '/video', 'Opening Video Intelligence.'],
      [/^(open|go to|show|take me to) (the )?(hearing|hearing tools)$/, '/hearing', 'Opening Hearing Tools.'],
      [/^(open|go to|show|take me to) (the )?(captions|live captions)$/, '/captions', 'Opening Live Captions.'],
      [/^(open|go to|show|take me to) (the )?(settings|preferences)$/, '/settings', 'Opening settings.'],
      [/^(open|go to|show|take me to) (the )?(profile|my profile)$/, '/profile', 'Opening your profile.'],
      [/^(open|go to|show|take me to) (the )?(document writer|voice document writer|write)$/, '/write', 'Opening Voice Document Writer.']
    ];
    const route = routes.find(([pattern]) => pattern.test(phrase));
    if (route) { navigate(route[1], route[2]); return; }
    if (/^(read|read aloud|speak|describe|explain) (this|the result|the document|the transcript|the page|it)$/.test(phrase)
        || phrase === 'read everything aloud' || phrase === 'read this page'
        || ['பக்கத்தை படி', 'இந்த பக்கத்தை படி', 'இத படி', 'இந்த பக்கத்தை வாசி',
            'पेज पढ़ो', 'इस पेज को पढ़ो', 'इसे पढ़ो', 'पढ़कर सुनाओ'].includes(phrase)) {
      if (!readPage()) setStatus('There is no page content to read.');
      return;
    }
    if (/^(stop speaking|stop reading|be quiet|stop voice)$/.test(phrase)) {
      stopSpeaking(); setStatus('Stopped speaking.'); return;
    }
    if (/^(start|turn on) captions$/.test(phrase)) {
      const control = document.getElementById('caption-start');
      if (control) { control.click(); setStatus('Starting live captions.'); }
      else setStatus('Open Live Captions first.');
      return;
    }
    if (/^(stop|turn off) captions$/.test(phrase)) {
      const control = document.getElementById('caption-stop');
      if (control) { control.click(); setStatus('Stopping captions.'); }
      else setStatus('Open Live Captions first.');
      return;
    }
    if (/^(analyze|analyse) (this )?(image|photo)$/.test(phrase) && location.pathname === '/vision') {
      const form = document.querySelector('form[method="post"]');
      const file = form && form.querySelector('input[type="file"]');
      if (file && file.files.length) { form.requestSubmit(); setStatus('Analyzing your image.'); }
      else setStatus('Choose an image first.');
      return;
    }
    if (/^(analyze|analyse) (this )?video$/.test(phrase) && location.pathname === '/video') {
      const form = document.querySelector('form[method="post"]');
      const file = form && form.querySelector('input[type="file"]');
      if (file && file.files.length) { form.requestSubmit(); setStatus('Analyzing your video.'); }
      else setStatus('Choose a video first.');
      return;
    }
    // Avoid arbitrary button activation. Unrecognized requests go to EVA chat.
    navigate('/chat?voicePrompt=' + encodeURIComponent(raw), 'Opening EVA conversation.');
  }

  function start() {
    if (!SpeechRecognition) { setStatus('Voice input requires Chrome or Edge with microphone permission.'); return; }
    if (recording || busy) return;
    stopSpeaking();
    recording = true;
    transcript = '';
    button.textContent = '■ Stop listening';
    button.setAttribute('aria-pressed', 'true');
    recognition = new SpeechRecognition();
    recognition.lang = languagePicker.value;
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.onresult = event => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) transcript += ' ' + event.results[i][0].transcript;
      }
    };
    recognition.onerror = event => {
      if (event.error === 'not-allowed') setStatus('Allow microphone access for EVA in your browser settings.');
      else if (event.error !== 'no-speech' && event.error !== 'aborted') setStatus('Voice input error: ' + event.error);
    };
    recognition.onend = async () => {
      recording = false;
      const spoken = transcript.trim();
      recognition = null;
      if (!spoken) {
        button.textContent = '🎙 EVA Voice';
        button.setAttribute('aria-pressed', 'false');
        setStatus('No speech detected. Try again.');
        return;
      }
      busy = true;
      button.textContent = 'Processing…';
      button.setAttribute('aria-pressed', 'false');
      await execute(spoken);
      busy = false;
      button.textContent = '🎙 EVA Voice';
    };
    try {
      recognition.start();
      setStatus('Listening… speak a command, then tap Stop listening.');
    } catch (error) {
      recording = false;
      button.textContent = '🎙 EVA Voice';
      button.setAttribute('aria-pressed', 'false');
      setStatus('Could not start the microphone. Try again.');
    }
  }
  function stop() {
    if (!recording) return;
    recording = false;
    setStatus('Processing your voice command…');
    try { if (recognition) recognition.stop(); } catch (_) {}
  }
  button.addEventListener('click', () => recording ? stop() : start());
  document.addEventListener('keydown', event => {
    if (event.key === 'Control' && !event.repeat && !event.altKey && !event.metaKey && !event.shiftKey) start();
  });
  document.addEventListener('keyup', event => { if (event.key === 'Control') stop(); });
  window.addEventListener('blur', stop);
  window.addEventListener('pagehide', stopSpeaking);
})();