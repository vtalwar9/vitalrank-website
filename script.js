// VitalRank — shared interactions
(function(){
  document.documentElement.classList.add('js');
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---- cinematic motion pack (site-wide template) ---- */
  if (!reduceMotion) {
    // 1. Masked word reveals on hero H1s, section titles, CTA heading.
    //    Runs before the .reveal observer below so it can take over those nodes.
    //    CMS markers are HTML comments: only text nodes are split, markers survive.
    //    Deferred one frame past first paint: the DOM writes here forced a
    //    reflow (PageSpeed Insights, Dec 2026). Targets keep .reveal until
    //    this runs, so nothing flashes.
    var runMasks = function(){
    var maskTargets = document.querySelectorAll('.hero h1, .section-title, .cta-band h2');
    maskTargets.forEach(function(el){
      el.classList.add('mask-split');
      el.classList.remove('reveal');
      Array.prototype.slice.call(el.childNodes).forEach(function(n){
        if (n.nodeType !== 3 || !n.textContent.trim()) return;
        var frag = document.createDocumentFragment();
        n.textContent.split(/(\s+)/).forEach(function(part){
          if (!part) return;
          if (/^\s+$/.test(part)) { frag.appendChild(document.createTextNode(' ')); return; }
          var m = document.createElement('span'); m.className = 'wmask';
          var w = document.createElement('span'); w.className = 'wword'; w.textContent = part;
          m.appendChild(w); frag.appendChild(m);
        });
        el.replaceChild(frag, n);
      });
      var wi = 0;
      el.querySelectorAll('.wword').forEach(function(w){ w.style.animationDelay = (wi++ * 0.06) + 's'; });
    });
    if ('IntersectionObserver' in window) {
      var mio = new IntersectionObserver(function(es){
        es.forEach(function(e){ if (e.isIntersecting){ e.target.classList.add('in'); mio.unobserve(e.target); } });
      }, {threshold: 0.3});
      maskTargets.forEach(function(m){ mio.observe(m); });
    } else {
      maskTargets.forEach(function(m){ m.classList.add('in'); });
    }
    };
    if ('requestAnimationFrame' in window) { requestAnimationFrame(runMasks); } else { runMasks(); }

    // 2. Particle field injected into every page hero (one lightweight canvas
    //    per hero; pauses off-screen and when the tab is hidden).
    if ('requestAnimationFrame' in window) {
      document.querySelectorAll('.hero').forEach(function(hero){
        if (hero.classList.contains('hero-demo')) return;
        var cv = document.createElement('canvas');
        cv.className = 'hero-particles';
        cv.setAttribute('aria-hidden', 'true');
        hero.insertBefore(cv, hero.firstChild);
        var ctx = cv.getContext('2d'), W = 0, H = 0, running = false, mx = -999, my = -999, ps = [];
        var N = window.innerWidth < 640 ? 36 : 64;
        function size(){ var r = hero.getBoundingClientRect(); W = cv.width = Math.max(1, r.width); H = cv.height = Math.max(1, r.height); }
        size();
        window.addEventListener('resize', size);
        for (var i = 0; i < N; i++) ps.push({x: Math.random(), y: Math.random(), r: Math.random()*1.7+0.5, vx: (Math.random()-.5)*.0009, vy: (Math.random()-.5)*.0009, a: Math.random()*.45+.12});
        hero.addEventListener('pointermove', function(e){
          var r = cv.getBoundingClientRect();
          mx = (e.clientX - r.left) / r.width; my = (e.clientY - r.top) / r.height;
        }, {passive: true});
        hero.addEventListener('pointerleave', function(){ mx = -999; my = -999; });
        function frame(){
          if (!running) return;
          ctx.clearRect(0, 0, W, H);
          for (var k = 0; k < ps.length; k++){
            var p = ps[k];
            var dx = p.x - mx, dy = p.y - my, d = Math.sqrt(dx*dx + dy*dy);
            if (d < .12 && d > 0){ p.x += dx/d*.004; p.y += dy/d*.004; }
            p.x += p.vx; p.y += p.vy;
            if (p.x < 0) p.x = 1; if (p.x > 1) p.x = 0;
            if (p.y < 0) p.y = 1; if (p.y > 1) p.y = 0;
            ctx.beginPath(); ctx.arc(p.x*W, p.y*H, p.r, 0, 6.283);
            ctx.fillStyle = 'rgba(140,180,255,' + p.a + ')'; ctx.fill();
          }
          requestAnimationFrame(frame);
        }
        function kick(){ if (!running){ running = true; requestAnimationFrame(frame); } }
        function stop(){ running = false; }
        if ('IntersectionObserver' in window) {
          new IntersectionObserver(function(es){ es[0].isIntersecting ? kick() : stop(); }, {threshold: 0}).observe(hero);
        } else { kick(); }
        document.addEventListener('visibilitychange', function(){ document.hidden ? stop() : kick(); });
      });
    }

    // 3. Count-up on stat values (existing .fc-value content, unchanged claims).
    var counters = document.querySelectorAll('.fc-value, .stat-num');
    function animateCount(el){
      var m = el.textContent.trim().match(/^([^\d]*)(\d+)([\s\S]*)$/);
      if (!m) return;
      var pre = m[1], num = parseInt(m[2], 10), suf = m[3], t0 = null, dur = 1200;
      function tick(t){
        if (!t0) t0 = t;
        var k = Math.min((t - t0) / dur, 1), e = 1 - Math.pow(1 - k, 3);
        el.textContent = pre + Math.round(num * e) + suf;
        if (k < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }
    if (counters.length) {
      if ('IntersectionObserver' in window) {
        var cio = new IntersectionObserver(function(es){
          es.forEach(function(e){ if (e.isIntersecting){ animateCount(e.target); cio.unobserve(e.target); } });
        }, {threshold: 0.5});
        counters.forEach(function(c){ cio.observe(c); });
      } else {
        counters.forEach(animateCount);
      }
    }

    // 4. Magnetic buttons in page heroes (fine pointers only).
    if (window.matchMedia('(pointer:fine)').matches) {
      document.querySelectorAll('.hero .btn').forEach(function(btn){
        btn.addEventListener('pointermove', function(e){
          var r = btn.getBoundingClientRect();
          btn.style.transform = 'translate(' + ((e.clientX - (r.left + r.width/2)) * .22) + 'px,' + ((e.clientY - (r.top + r.height/2)) * .22) + 'px)';
        });
        btn.addEventListener('pointerleave', function(){ btn.style.transform = ''; });
      });
    }
  }

  // Mobile nav
  var toggle = document.querySelector('.nav-toggle');
  var nav = document.querySelector('.main-nav');
  if (toggle && nav) {
    toggle.addEventListener('click', function(){ nav.classList.toggle('open'); });
    nav.querySelectorAll('a').forEach(function(a){
      a.addEventListener('click', function(){ nav.classList.remove('open'); });
    });
  }

  // Scroll reveal
  var els = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && els.length) {
    var io = new IntersectionObserver(function(entries){
      entries.forEach(function(e){
        if (e.isIntersecting) { e.target.classList.add('visible'); io.unobserve(e.target); }
      });
    }, {threshold: 0.12});
    els.forEach(function(el){ io.observe(el); });
  } else {
    els.forEach(function(el){ el.classList.add('visible'); });
  }

  // Header shadow on scroll
  var bar = document.querySelector('.header-bar');
  if (bar) {
    var onScroll = function(){
      bar.style.boxShadow = window.scrollY > 40
        ? '0 14px 40px rgba(20,30,60,.14)'
        : '0 10px 34px rgba(20,30,60,.10)';
    };
    window.addEventListener('scroll', onScroll, {passive:true});
    onScroll();
  }

  // Hero background parallax — all heroes, desktop only (no mobile cost)
  var heroBgs = document.querySelectorAll('.hero .hero-bg');
  if (heroBgs.length && !reduceMotion && 'requestAnimationFrame' in window && window.innerWidth >= 1024) {
    var pTick = false;
    var runParallax = function(){
      heroBgs.forEach(function(bg){
        var hero = bg.closest('.hero'); if (!hero) return;
        var r = hero.getBoundingClientRect();
        if (r.bottom < 0 || r.top > window.innerHeight) return;
        var home = hero.classList.contains('hero-home');
        var p = Math.min(Math.max(-r.top, 0), r.height);
        bg.style.transform = 'scale(' + (home ? 1.15 : 1.12) + ') translateY(' + (p * (home ? 0.15 : 0.08)) + 'px)';
      });
      pTick = false;
    };
    window.addEventListener('scroll', function(){
      if (!pTick) { requestAnimationFrame(runParallax); pTick = true; }
    }, {passive:true});
    runParallax();
  }

  // Contact form — submits to Netlify Forms (free), shows confirmation
  var form = document.getElementById('contact-form');
  if (form) {
    form.addEventListener('submit', function(ev){
      ev.preventDefault();
      var note = document.getElementById('form-note');
      var btn = form.querySelector('button[type="submit"]');
      var data = new FormData(form);
      if (btn) btn.disabled = true;
      fetch('/', {
        method: 'POST',
        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: new URLSearchParams(data).toString()
      }).then(function(res){
        if (!res.ok) throw new Error('send failed');
        if (note) note.style.display = 'block';
        form.querySelectorAll('input,textarea').forEach(function(f){
          if (f.name !== 'form-name' && f.name !== 'bot-field') f.value = '';
        });
        if (note) note.scrollIntoView({behavior:'smooth', block:'center'});
      }).catch(function(){
        if (note) {
          note.textContent = 'Something went wrong sending your message. Please try again in a moment.';
          note.style.display = 'block';
          note.style.background = '#fdecec';
          note.style.color = '#a33';
        }
      }).finally(function(){
        if (btn) btn.disabled = false;
      });
    });
  }

  // Scroll progress bar (all pages)
  var prog = document.createElement('div'); prog.id = 'scroll-progress'; prog.setAttribute('aria-hidden', 'true');
  document.body.appendChild(prog);
  var progTick = false;
  function setProg(){
    var h = document.documentElement;
    var max = h.scrollHeight - h.clientHeight;
    prog.style.transform = 'scaleX(' + (max > 0 ? (window.scrollY / max) : 0) + ')';
    progTick = false;
  }
  window.addEventListener('scroll', function(){ if (!progTick) { requestAnimationFrame(setProg); progTick = true; } }, {passive:true});
  setProg();

  if (!reduceMotion && window.matchMedia('(pointer:fine)').matches) {
    // CTA band spotlight follows the cursor
    document.querySelectorAll('.cta-band').forEach(function(band){
      band.addEventListener('pointermove', function(e){
        var r = band.getBoundingClientRect();
        band.style.setProperty('--mx', ((e.clientX - r.left) / r.width * 100) + '%');
        band.style.setProperty('--my', ((e.clientY - r.top) / r.height * 100) + '%');
      }, {passive:true});
    });
    // Gentle 3D tilt on photo cards (after they have revealed)
    document.querySelectorAll('.photo-card').forEach(function(card){
      card.addEventListener('pointermove', function(e){
        if (card.classList.contains('reveal') && !card.classList.contains('visible')) return;
        var r = card.getBoundingClientRect();
        var rx = ((e.clientY - r.top) / r.height - .5) * -7;
        var ry = ((e.clientX - r.left) / r.width - .5) * 7;
        card.classList.add('tilting'); card.classList.remove('tilt-off');
        card.style.transform = 'perspective(900px) rotateX(' + rx.toFixed(2) + 'deg) rotateY(' + ry.toFixed(2) + 'deg)';
      });
      card.addEventListener('pointerleave', function(){
        card.classList.remove('tilting'); card.classList.add('tilt-off');
        card.style.transform = '';
      });
    });
  }

  // Blur-up fade for lazy images
  document.querySelectorAll('img[loading="lazy"]').forEach(function(img){
    if (img.complete && img.naturalWidth) return;
    img.classList.add('lz');
    img.addEventListener('load', function(){ img.classList.add('done'); }, {once:true});
  });

  // Live search demo (homepage hero) — types, ranks, AI cites; pauses on hover/off-screen
  var demo = document.querySelector('.demo-win');
  if (demo) {
    var qEl = demo.querySelector('.demo-q'), caret = demo.querySelector('.demo-caret'),
        vr = demo.querySelector('.demo-vr'), r1 = demo.querySelector('.demo-r1'), r2 = demo.querySelector('.demo-r2'),
        aiWrap = demo.querySelector('.demo-ai-wrap'), ai = demo.querySelector('.demo-ai'),
        rows = [vr, r1, r2], QUERY = 'best seo agency near me', LOOP = 11000;
    if (reduceMotion) {
      demo.classList.add('static');
      qEl.textContent = QUERY;
      vr.style.boxShadow = '0 0 0 3px rgba(51,153,254,.55)';
    } else {
      demo.classList.add('live');
      var pitch = 76;
      function measure(){ pitch = vr.offsetHeight + 6; }
      measure();
      window.addEventListener('resize', measure);
      var paused = false, inView = true, elapsed = 0, lastTs = null, lastChars = -1;
      demo.addEventListener('pointerenter', function(){ paused = true; });
      demo.addEventListener('pointerleave', function(){ paused = false; });
      if ('IntersectionObserver' in window) new IntersectionObserver(function(es){ inView = es[0].isIntersecting; }, {threshold: 0.15}).observe(demo);
      function clamp01(v){ return Math.max(0, Math.min(1, v)); }
      function easeO(v){ return 1 - Math.pow(1 - v, 3); }
      function frame(ts){
        if (lastTs === null) lastTs = ts;
        var dt = Math.min(ts - lastTs, 100); lastTs = ts;
        if (!paused && inView && !document.hidden) elapsed += dt;
        var t = elapsed % LOOP;
        var chars = Math.floor(clamp01((t - 400) / 2000) * QUERY.length);
        if (chars !== lastChars) { qEl.textContent = QUERY.slice(0, chars); lastChars = chars; }
        var rin = easeO(clamp01((t - 2500) / 600));
        var mv = easeO(clamp01((t - 3300) / 1200));
        vr.style.transform = 'translateY(' + ((1 - mv) * pitch * 2) + 'px)';
        vr.style.zIndex = 3;
        var up = 'translateY(' + (-(1 - mv) * pitch) + 'px)';
        r1.style.transform = up; r2.style.transform = up;
        rows.forEach(function(r){ r.style.opacity = rin; });
        var aio = easeO(clamp01((t - 4700) / 1200));
        aiWrap.style.gridTemplateRows = aio + 'fr';
        ai.style.opacity = aio;
        if (t > 6100) {
          vr.style.boxShadow = '0 0 0 3px rgba(51,153,254,' + (0.5 + 0.28 * Math.sin((t - 6100) / 340)).toFixed(2) + ')';
          caret.style.opacity = 0;
        } else {
          vr.style.boxShadow = '0 0 0 0 rgba(51,153,254,0)';
          caret.style.opacity = 1;
        }
        requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    }
  }

  // Spatial depth parallax (homepage hero): layers shift at different rates toward the cursor
  var heroDemo = document.querySelector('.hero-demo');
  if (heroDemo && window.matchMedia('(pointer: fine)').matches && !reduceMotion) {
    var dlayers = [
      {el: heroDemo.querySelector('.hero-copy'), f: 4},
      {el: heroDemo.querySelector('.dp1'), f: 7, rot: -3.5},
      {el: heroDemo.querySelector('.dp2'), f: 10, rot: 2.5},
      {el: heroDemo.querySelector('.hero-visual'), f: 13},
      {el: heroDemo.querySelector('.cw1'), f: 20},
      {el: heroDemo.querySelector('.cw2'), f: 24},
      {el: heroDemo.querySelector('.cw3'), f: 28}
    ].filter(function(l){ return l.el; });
    var dtx = 0, dty = 0, dcx = 0, dcy = 0, draf = null;
    function dloop(){
      dcx += (dtx - dcx) * 0.06; dcy += (dty - dcy) * 0.06;
      dlayers.forEach(function(l){
        l.el.style.transform = 'translate3d(' + (dcx * l.f).toFixed(1) + 'px,' + (dcy * l.f).toFixed(1) + 'px,0)' + (l.rot ? ' rotate(' + l.rot + 'deg)' : '');
      });
      if (Math.abs(dtx - dcx) > 0.002 || Math.abs(dty - dcy) > 0.002) draf = requestAnimationFrame(dloop);
      else draf = null;
    }
    heroDemo.addEventListener('pointermove', function(e){
      var r = heroDemo.getBoundingClientRect();
      dtx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      dty = ((e.clientY - r.top) / r.height - 0.5) * 2;
      if (!draf) draf = requestAnimationFrame(dloop);
    });
    heroDemo.addEventListener('pointerleave', function(){
      dtx = 0; dty = 0;
      if (!draf) draf = requestAnimationFrame(dloop);
    });
  }

  // Duplicate marquee/testimonial tracks for seamless loops
  document.querySelectorAll('[data-loop]').forEach(function(track){
    track.innerHTML += track.innerHTML;
  });
})();
