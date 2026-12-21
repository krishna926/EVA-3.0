/* EVA 3.0 — scroll reveal, progress bar, subtle card tilt. No dependencies. */
(function(){
  var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function ready(f){document.readyState!=='loading'?f():document.addEventListener('DOMContentLoaded',f)}
  ready(function(){
    var bar=document.createElement('div');bar.className='eva-scroll-bar';bar.setAttribute('aria-hidden','true');document.body.appendChild(bar);
    var tick=false;function upd(){var h=document.documentElement;var m=h.scrollHeight-h.clientHeight;bar.style.transform='scaleX('+(m>0?h.scrollTop/m:0)+')';tick=false}
    window.addEventListener('scroll',function(){if(!tick){tick=true;requestAnimationFrame(upd)}},{passive:true});upd();
    if(reduce||!('IntersectionObserver' in window))return;
    var sel='.landing-feature-card,.architecture-flow article,.how-steps>div,.landing-section-intro,.landing-final-cta,.landing-rights,.eva-intro-film,.landing-how,.workspace-card,.recent-panel,.section-heading,.chat-tool-card';
    var els=[].slice.call(document.querySelectorAll(sel));
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('is-in');io.unobserve(e.target)}})},{threshold:.12,rootMargin:'0px 0px -40px 0px'});
    els.forEach(function(el,i){el.classList.add('js-reveal');el.style.setProperty('--d',((i%4)*0.08)+'s');io.observe(el)});
    // gentle 3D tilt on pointer devices
    if(window.matchMedia('(hover:hover) and (pointer:fine)').matches){
      document.querySelectorAll('.workspace-card,.landing-feature-card').forEach(function(c){
        c.addEventListener('mousemove',function(ev){var r=c.getBoundingClientRect();var x=(ev.clientX-r.left)/r.width-.5,y=(ev.clientY-r.top)/r.height-.5;c.style.transform='perspective(900px) rotateX('+(-y*4)+'deg) rotateY('+(x*5)+'deg) translateY(-6px)'});
        c.addEventListener('mouseleave',function(){c.style.transform=''});
      });
    }
  });
})();
