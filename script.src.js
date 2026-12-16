// VitalRank — shared interactions
(function(){
  document.documentElement.classList.add('js');
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* Scroll restoration: browser default (Vishesh, 2026-12-14 — the Dec 7
     refresh-to-top 'manual' override was removed at his request; reload
     now keeps the scroll position like a normal site). */

  /* ---- cinematic motion pack (site-wide template) ---- */
  if (!reduceMotion) {
    // 1. Headings: NO clip/mask reveal any more (removed Dec 7, 2026, audit
    //    fix #1). The masked word split hid H1 words (translateY 112% in
    //    overflow:hidden) until an observer fired, so first paint showed
    //    half-cut or missing headline lines. Headings keep their .reveal
    //    class and fade in via the scroll-reveal observer below
    //    (opacity/transform only, starting at 30% opacity).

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
        var cvRect = null;
        hero.addEventListener('pointerenter', function(){ cvRect = cv.getBoundingClientRect(); }, {passive: true});
        hero.addEventListener('pointermove', function(e){
          if (!cvRect) cvRect = cv.getBoundingClientRect();
          mx = (e.clientX - cvRect.left) / cvRect.width; my = (e.clientY - cvRect.top) / cvRect.height;
        }, {passive: true});
        hero.addEventListener('pointerleave', function(){ mx = -999; my = -999; cvRect = null; });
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
    /* Dec 15, 2026 fix (Vishesh video): About counters showed half numbers
       (0+, 2+, 4%+) jerky on scroll. Causes: each counter triggered
       separately as it crossed the threshold, 1800ms ease-in-out crawled
       at the start, and the final value was restored then re-zeroed
       (flash). Fix: all counters in a group start together once, one
       shared rAF clock, 1300ms ease-out, final text parsed once and never
       flashed, tabular numbers so width does not jitter. Reduced motion:
       final values stay, no zeroing, no animation. */
    var counters = document.querySelectorAll('.fc-value, .stat-num');
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    function animateGroup(els){
      var items = [];
      els.forEach(function(el){
        var m = (el.dataset.countFinal || el.textContent).trim().match(/^([^\d]*)(\d+)([\s\S]*)$/);
        if (m) items.push({el: el, pre: m[1], num: parseInt(m[2], 10), suf: m[3], final: el.dataset.countFinal});
      });
      if (!items.length) return;
      var dur = 1300, t0 = null;
      function tick(t){
        if (!t0) t0 = t;
        var k = Math.min((t - t0) / dur, 1);
        var e = 1 - Math.pow(1 - k, 3);
        items.forEach(function(it){
          it.el.textContent = k < 1 ? it.pre + Math.round(it.num * e) + it.suf : it.final;
        });
        if (k < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }
    if (counters.length && !reduceMotion) {
      counters.forEach(function(c){
        var m = c.textContent.trim().match(/^([^\d]*)(\d+)([\s\S]*)$/);
        if (m) { c.dataset.countFinal = c.textContent.trim(); c.textContent = m[1] + '0' + m[3]; }
      });
      if ('IntersectionObserver' in window) {
        var done = false;
        var cio = new IntersectionObserver(function(es){
          if (done || !es.some(function(e){ return e.isIntersecting; })) return;
          done = true;
          cio.disconnect();
          animateGroup(counters);
        }, {threshold: 0.2, rootMargin: '0px 0px -5% 0px'});
        counters.forEach(function(c){ cio.observe(c); });
      } else {
        animateGroup(counters);
      }
    }

    // 4. Magnetic buttons in page heroes (fine pointers only).
    if (window.matchMedia('(pointer:fine)').matches) {
      document.querySelectorAll('.hero .btn').forEach(function(btn){
        var cx = 0, cy = 0;
        btn.addEventListener('pointerenter', function(){ var r = btn.getBoundingClientRect(); cx = r.left + r.width/2; cy = r.top + r.height/2; });
        btn.addEventListener('pointermove', function(e){
          btn.style.transform = 'translate(' + ((e.clientX - cx) * .22) + 'px,' + ((e.clientY - cy) * .22) + 'px)';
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


  // Device field for contact form emails (Vishesh Dec 15): hidden
  // input[name=device] set at submit, e.g. "Mobile (Safari on iOS, 390px)".
  function deviceInfo(){
    var ua = navigator.userAgent || '';
    var w = window.innerWidth || screen.width || 0;
    var type = 'Desktop';
    if (/iPad|Tablet|PlayBook|Silk/i.test(ua) || (/Android/i.test(ua) && !/Mobile/i.test(ua)) || (w >= 768 && w <= 1024 && 'ontouchstart' in window)) type = 'Tablet';
    else if (/Mobi|iPhone|iPod|Android|Windows Phone/i.test(ua) || w < 768) type = 'Mobile';
    var os = /iPhone|iPad|iPod/i.test(ua) ? 'iOS' : /Android/i.test(ua) ? 'Android' : /Windows/i.test(ua) ? 'Windows' : /Macintosh|Mac OS/i.test(ua) ? 'macOS' : /Linux/i.test(ua) ? 'Linux' : 'Unknown OS';
    var browser = /Edg\//i.test(ua) ? 'Edge' : /OPR\/|Opera/i.test(ua) ? 'Opera' : /Firefox\//i.test(ua) ? 'Firefox' : /Chrome\/|CriOS/i.test(ua) ? 'Chrome' : /Safari\//i.test(ua) ? 'Safari' : 'Unknown browser';
    return type + ' (' + browser + ' on ' + os + ', ' + w + 'px)';
  }
  // Automatic attribution fields for contact form emails (Vishesh
  // Dec 15): page URL, referrer, UTM parameters, visitor local time,
  // browser language, and landing page (first page seen on this site
  // this session). First-touch referrer/UTMs are kept in sessionStorage
  // so they survive navigation to the form page. No IP or location.
  function sessionGet(k){
    try { return window.sessionStorage.getItem(k) || ''; } catch (e) { return ''; }
  }
  function sessionSet(k, v){
    try { window.sessionStorage.setItem(k, v); } catch (e) {}
  }
  function currentUtm(){
    var params;
    try { params = new URLSearchParams(window.location.search); }
    catch (e) { return ''; }
    var parts = [];
    ['utm_source','utm_medium','utm_campaign','utm_term','utm_content']
      .forEach(function(k){
        var v = params.get(k);
        if (v) parts.push(k + '=' + v);
      });
    return parts.join(', ');
  }
  function externalReferrer(){
    var ref = document.referrer || '';
    if (!ref) return '';
    try {
      return new URL(ref).hostname === window.location.hostname ? '' : ref;
    } catch (e) { return ref; }
  }
  (function captureAttribution(){
    if (!sessionGet('vr_landing_page')) {
      sessionSet('vr_landing_page', window.location.href);
    }
    var utm = currentUtm();
    if (utm && !sessionGet('vr_utm')) sessionSet('vr_utm', utm);
    var ref = externalReferrer();
    if (ref && !sessionGet('vr_referrer')) sessionSet('vr_referrer', ref);
  })();
  function submittedTime(){
    var now = new Date();
    function pad(n){ return (n < 10 ? '0' : '') + n; }
    var tz = '';
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; }
    catch (e) {}
    var off = -now.getTimezoneOffset();
    var sign = off < 0 ? '-' : '+';
    var abs = Math.abs(off);
    var offset = 'UTC' + sign + pad(Math.floor(abs / 60)) + ':' + pad(abs % 60);
    return now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' +
      pad(now.getDate()) + ' ' + pad(now.getHours()) + ':' +
      pad(now.getMinutes()) + ':' + pad(now.getSeconds()) +
      (tz ? ' ' + tz : '') + ' (' + offset + ')';
  }
  function setTrackingFields(f){
    var values = {
      device: deviceInfo(),
      page_url: window.location.href,
      referrer: sessionGet('vr_referrer') || externalReferrer() || 'Direct',
      utm_parameters: currentUtm() || sessionGet('vr_utm') || 'None',
      submitted_time: submittedTime(),
      language: navigator.language || 'Unknown',
      landing_page_first_page_seen:
        sessionGet('vr_landing_page') || window.location.href
    };
    Object.keys(values).forEach(function(name){
      var input = f.querySelector('input[name="' + name + '"]');
      if (input) input.value = values[name];
    });
  }

  // Contact form — submits to Netlify Forms (free), shows confirmation
  var form = document.getElementById('contact-form');
  if (form) {
    form.addEventListener('submit', function(ev){
      ev.preventDefault();
      var note = document.getElementById('form-note');
      var btn = form.querySelector('button[type="submit"]');
      setTrackingFields(form);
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
          if (f.type !== 'hidden' && f.name !== 'bot-field') f.value = '';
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

  // Embedded CTA forms (homepage "contact-home", service pages
  // "contact-service") — same Netlify Forms AJAX pattern as the contact
  // page, separate form names so leads stay attributable by source.
  document.querySelectorAll('.embedded-form').forEach(function(eform){
    eform.addEventListener('submit', function(ev){
      ev.preventDefault();
      var note = eform.querySelector('.form-note');
      var btn = eform.querySelector('button[type="submit"]');
      setTrackingFields(eform);
      if (btn) btn.disabled = true;
      fetch('/', {
        method: 'POST',
        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: new URLSearchParams(new FormData(eform)).toString()
      }).then(function(res){
        if (!res.ok) throw new Error('send failed');
        if (note) {
          note.textContent = 'Thanks — your message is in. We\'ll reply within one business day.';
          note.style.display = 'block';
          note.style.background = ''; note.style.color = '';
        }
        eform.querySelectorAll('input,textarea').forEach(function(f){
          if (f.type !== 'hidden' && f.name !== 'bot-field') f.value = '';
        });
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
  });

  // Tool rating widget — real user ratings via Netlify Forms (form "tool-rating").
  // One rating per tool per browser (localStorage); the average shown on the
  // page comes from the last build, and the schema aggregate updates when
  // ratings-sync runs + the site rebuilds. Never invent a rating here.
  (function(){
    var widget = document.querySelector('.tool-rating-form');
    if (!widget) return;
    var tool = widget.querySelector('input[name="tool"]').value;
    var key = 'vitalrank-rated-' + tool;
    var stars = widget.querySelectorAll('.tool-rating-stars button');
    var ratingInput = widget.querySelector('input[name="rating"]');
    var note = widget.querySelector('.tool-rating-note');
    var submitBtn = widget.querySelector('.tool-rating-submit');
    var saved = null;
    try { saved = window.localStorage.getItem(key); } catch (e) {}
    function paint(n){
      stars.forEach(function(b){
        b.classList.toggle('on', Number(b.getAttribute('data-rating')) <= n);
      });
    }
    function showNote(msg, ok){
      if (!note) return;
      note.hidden = false;
      note.textContent = msg;
      note.style.color = ok ? '#1a7f37' : '#a33';
    }
    stars.forEach(function(b){
      b.addEventListener('click', function(){
        var n = Number(b.getAttribute('data-rating'));
        ratingInput.value = String(n);
        paint(n);
      });
    });
    if (saved) {
      var n = Number(saved);
      if (n >= 1 && n <= 5) {
        paint(n);
        ratingInput.value = String(n);
        showNote('You rated this tool ' + n + ' out of 5. Thanks!', true);
        if (submitBtn) submitBtn.disabled = true;
        return;
      }
    }
    widget.addEventListener('submit', function(ev){
      ev.preventDefault();
      if (!ratingInput.value) { showNote('Please pick a star rating first.', false); return; }
      if (submitBtn) submitBtn.disabled = true;
      var data = new FormData(widget);
      fetch('/', {
        method: 'POST',
        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: new URLSearchParams(data).toString()
      }).then(function(res){
        if (!res.ok) throw new Error('send failed');
        try { window.localStorage.setItem(key, ratingInput.value); } catch (e) {}
        showNote('Thanks! Your rating was recorded.', true);
        if (submitBtn) submitBtn.disabled = true;
      }).catch(function(){
        showNote('Something went wrong sending your rating. Please try again in a moment.', false);
        if (submitBtn) submitBtn.disabled = false;
      });
    });
  })();

  // Scroll progress bar (all pages)
  var prog = document.createElement('div'); prog.id = 'scroll-progress'; prog.setAttribute('aria-hidden', 'true');
  document.body.appendChild(prog);
  var progTick = false;
  var progMax = 0;
  function measureProg(){ var h = document.documentElement; progMax = h.scrollHeight - h.clientHeight; }
  function setProg(){
    prog.style.transform = 'scaleX(' + (progMax > 0 ? (window.scrollY / progMax) : 0) + ')';
    progTick = false;
  }
  measureProg(); window.addEventListener('resize', measureProg); window.addEventListener('load', measureProg);
  window.addEventListener('scroll', function(){ if (!progTick) { requestAnimationFrame(setProg); progTick = true; } }, {passive:true});
  setProg();

  if (!reduceMotion && window.matchMedia('(pointer:fine)').matches) {
    // CTA band spotlight follows the cursor
    document.querySelectorAll('.cta-band').forEach(function(band){
      var br = null;
      band.addEventListener('pointerenter', function(){ br = band.getBoundingClientRect(); }, {passive:true});
      band.addEventListener('pointermove', function(e){
        if (!br) br = band.getBoundingClientRect();
        band.style.setProperty('--mx', ((e.clientX - br.left) / br.width * 100) + '%');
        band.style.setProperty('--my', ((e.clientY - br.top) / br.height * 100) + '%');
      }, {passive:true});
      band.addEventListener('pointerleave', function(){ br = null; });
    });
    // Gentle 3D tilt on photo cards (after they have revealed)
    document.querySelectorAll('.photo-card').forEach(function(card){
      var cr = null;
      card.addEventListener('pointerenter', function(){ cr = card.getBoundingClientRect(); });
      card.addEventListener('pointermove', function(e){
        if (card.classList.contains('reveal') && !card.classList.contains('visible')) return;
        var r = cr || (cr = card.getBoundingClientRect());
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
      requestAnimationFrame(measure);
      window.addEventListener('resize', function(){ requestAnimationFrame(measure); });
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
    var hdRect = null;
    heroDemo.addEventListener('pointerenter', function(){ hdRect = heroDemo.getBoundingClientRect(); });
    heroDemo.addEventListener('pointermove', function(e){
      var r = hdRect || (hdRect = heroDemo.getBoundingClientRect());
      dtx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      dty = ((e.clientY - r.top) / r.height - 0.5) * 2;
      if (!draf) draf = requestAnimationFrame(dloop);
    });
    heroDemo.addEventListener('pointerleave', function(){
      dtx = 0; dty = 0;
      if (!draf) draf = requestAnimationFrame(dloop);
    });
  }

  /* Cursor glow + H1 word flip on the homepage hero (Vishesh, 2026-12-14).
     Light version of the etched-glass reel: a soft blue glow follows the
     pointer and heading words flip contrast as it nears them. Transform /
     opacity only, rAF-throttled, off for reduced motion. Touch drag works
     via pointermove; scrolling is never blocked. */
  var heroHome = document.querySelector('.hero-home');
  if (heroHome && !reduceMotion) {
    var glow = document.createElement('div');
    glow.className = 'hero-glow';
    glow.setAttribute('aria-hidden', 'true');
    heroHome.appendChild(glow);
    var h1 = heroHome.querySelector('.hero-copy h1');
    var words = [];
    if (h1) {
      Array.prototype.slice.call(h1.childNodes).forEach(function(node){
        if (node.nodeType !== 3) return; // keep CMS comment markers intact
        var frag = document.createDocumentFragment();
        node.textContent.split(/(\s+)/).forEach(function(part){
          if (!part) return;
          if (/^\s+$/.test(part)) { frag.appendChild(document.createTextNode(part)); return; }
          var s = document.createElement('span');
          s.className = 'h1-word';
          s.textContent = part;
          frag.appendChild(s);
          words.push(s);
        });
        h1.replaceChild(frag, node);
      });
    }
    var gx = 0, gy = 0, graf = null, heroRect = null, wordCenters = null;
    function cacheGlow(){
      heroRect = heroHome.getBoundingClientRect();
      wordCenters = words.map(function(s){ var r = s.getBoundingClientRect();
        return {x: r.left + r.width/2 - heroRect.left, y: r.top + r.height/2 - heroRect.top}; });
    }
    function gloop(){
      graf = null;
      glow.style.transform = 'translate(' + gx + 'px,' + gy + 'px)';
      if (!wordCenters) return;
      words.forEach(function(s, i){
        var d = Math.hypot(gx - wordCenters[i].x, gy - wordCenters[i].y);
        s.classList.toggle('flip', d < 95);
        s.classList.toggle('near', d >= 95 && d < 185);
      });
    }
    heroHome.addEventListener('pointerenter', cacheGlow);
    window.addEventListener('resize', function(){ heroRect = null; wordCenters = null; });
    heroHome.addEventListener('pointermove', function(e){
      if (!heroRect) cacheGlow();
      gx = e.clientX - heroRect.left; gy = e.clientY - heroRect.top;
      glow.classList.add('on');
      if (!graf) graf = requestAnimationFrame(gloop);
    });
    heroHome.addEventListener('pointerleave', function(){
      glow.classList.remove('on');
      words.forEach(function(s){ s.classList.remove('flip', 'near'); });
    });
  }

  /* Card hover tilt (Vishesh, 2026-12-14 — premium interactions with zero
     speed cost). Desktop hover only, transform only, no library, off for
     reduced motion and touch. Max 4 degrees so it stays subtle. */
  if (!reduceMotion && window.matchMedia('(hover:hover)').matches) {
    document.querySelectorAll('.photo-card,.why-card,.blog-card').forEach(function(card){
      var raf = null;
      card.addEventListener('pointermove', function(e){
        if (raf) return;
        raf = requestAnimationFrame(function(){
          raf = null;
          var r = card._tiltRect || (card._tiltRect = card.getBoundingClientRect());
          var px = (e.clientX - r.left) / r.width - 0.5;
          var py = (e.clientY - r.top) / r.height - 0.5;
          card.classList.add('tilting');
          card.style.transform = 'perspective(900px) rotateX(' + (-py * 4).toFixed(2) +
            'deg) rotateY(' + (px * 4).toFixed(2) + 'deg) translateY(-4px)';
        });
      });
      card.addEventListener('pointerleave', function(){
        card.classList.remove('tilting');
        card.style.transform = '';
        card._tiltRect = null;
      });
    });
  }

  /* Flowing light streams through the homepage (Vishesh, 2026-12-14, Relay
     style): white streams on dark sections, dark navy streams on light
     sections, so the whole page flows as one. Homepage only (gated on
     .hero-home), SVG paths, slow CSS drift, transform only. */
  if (document.querySelector('.hero-home')) {
    var flowNS = 'http://www.w3.org/2000/svg';
    function flowLayer(dark) {
      var wrap = document.createElement('div');
      wrap.className = 'flow-streams';
      wrap.setAttribute('aria-hidden', 'true');
      var svg = document.createElementNS(flowNS, 'svg');
      svg.setAttribute('viewBox', '0 0 1440 600');
      svg.setAttribute('preserveAspectRatio', 'none');
      for (var k = 0; k < 22; k++) {
        var off = (k - 11) * 11;
        var amp = 70 + (k % 5) * 16;
        var a = (dark ? 0.30 : 0.16) * (1 - Math.abs(k - 11) / 13);
        var d = '';
        for (var x = -60; x <= 1500; x += 60) {
          var t = x / 1440;
          var y = 520 - 440 * t + Math.sin(t * Math.PI * 1.6 + off * 0.01) * amp + off;
          d += (x === -60 ? 'M' : 'L') + x + ' ' + y.toFixed(1) + ' ';
        }
        var p = document.createElementNS(flowNS, 'path');
        p.setAttribute('d', d);
        p.setAttribute('fill', 'none');
        p.setAttribute('stroke', dark ? 'rgba(160,210,255,' + a.toFixed(3) + ')'
                                      : 'rgba(10,27,61,' + a.toFixed(3) + ')');
        p.setAttribute('stroke-width', '1.6');
        svg.appendChild(p);
      }
      wrap.appendChild(svg);
      return wrap;
    }
    document.querySelectorAll('main section, .hero-home').forEach(function(sec){
      var dark = sec.classList.contains('hero-home') ||
                 sec.classList.contains('process') ||
                 sec.classList.contains('cta-band');
      sec.classList.add('has-flow');
      sec.insertBefore(flowLayer(dark), sec.firstChild);
    });
  }

  // Duplicate marquee/testimonial tracks for seamless loops.
  // NOTE (Dec 7, 2026 audit fix #4): innerHTML re-parses the track, so the
  // cloned <img>s are brand-new elements. The blur-up code above only
  // attaches load listeners to the originals, so a clone that inherited
  // the .lz class (blur 12px, opacity .55) never got its .done and stayed
  // blurred/grey forever. Clear .lz on clones that already loaded, and
  // give the rest a load listener.
  document.querySelectorAll('[data-loop]').forEach(function(track){
    track.innerHTML += track.innerHTML;
    track.querySelectorAll('img.lz').forEach(function(img){
      if (img.complete && img.naturalWidth) { img.classList.remove('lz'); img.classList.add('done'); }
      else { img.addEventListener('load', function(){ img.classList.remove('lz'); img.classList.add('done'); }, {once:true}); }
    });
  });
})();
