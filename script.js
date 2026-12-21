/* Pasteroll site: navigation, palette preference, OS-aware download hint, tab switchers,
   shortcut/changelog filters, copy controls, and media lightbox.
   Strict CSP compliant (default-src 'none'; script-src 'self'; style-src 'self'):
   never mutates inline element.style attributes and makes zero external requests. */
(function () {
  'use strict';

  var root = document.documentElement;
  root.classList.remove('no-js');
  try { localStorage.removeItem('pasteroll-theme'); } catch (e) {}

  /* 2. Responsive mobile menu */
  var menuBtn = document.querySelector('.menu-button');
  var nav = document.getElementById('site-menu');

  function setMenu(open) {
    if (!menuBtn || !nav) return;
    nav.dataset.open = open ? 'true' : 'false';
    menuBtn.setAttribute('aria-expanded', String(open));
    var label = menuBtn.lastElementChild;
    if (label) label.textContent = open ? 'Close' : 'Menu';
  }

  if (menuBtn && nav) {
    setMenu(false);
    menuBtn.addEventListener('click', function () {
      setMenu(menuBtn.getAttribute('aria-expanded') !== 'true');
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && menuBtn.getAttribute('aria-expanded') === 'true') {
        setMenu(false);
        menuBtn.focus();
      }
    });
    document.addEventListener('click', function (event) {
      if (menuBtn.getAttribute('aria-expanded') !== 'true') return;
      if (!nav.contains(event.target) && !menuBtn.contains(event.target)) setMenu(false);
    });
    nav.addEventListener('click', function (event) {
      if (event.target.closest('a')) setMenu(false);
    });
    if (window.matchMedia) {
      var desktop = window.matchMedia('(min-width: 861px)');
      var onResize = function (e) { if (e.matches) setMenu(false); };
      if (desktop.addEventListener) desktop.addEventListener('change', onResize);
    }
  }

  /* 3. OS-aware hero download swap (highlights Linux automatically on Linux clients) */
  var ua = (navigator.userAgent || '') + ' ' + (navigator.platform || '');
  if (/Linux/i.test(ua) && !/Android/i.test(ua)) {
    var winBox = document.querySelector('[data-os-box="windows"]');
    var linBox = document.querySelector('[data-os-box="linux"]');
    if (winBox && linBox) {
      winBox.hidden = true;
      linBox.hidden = false;
    }
  }
  document.querySelectorAll('[data-os-switch]').forEach(function (link) {
    link.addEventListener('click', function (e) {
      var target = link.getAttribute('data-os-switch');
      var winBox = document.querySelector('[data-os-box="windows"]');
      var linBox = document.querySelector('[data-os-box="linux"]');
      if (winBox && linBox && (target === 'windows' || target === 'linux')) {
        e.preventDefault();
        winBox.hidden = target !== 'windows';
        linBox.hidden = target !== 'linux';
      }
    });
  });

  /* 4. Accessible tab groups (Hero stage switcher & MCP config tabs) */
  document.querySelectorAll('[data-tab-group]').forEach(function (group) {
    var tabs = Array.prototype.slice.call(group.querySelectorAll('[role="tab"]'));
    var panels = Array.prototype.slice.call(group.querySelectorAll('[role="tabpanel"]'));

    function activate(targetId, focusTab) {
      tabs.forEach(function (tab) {
        var match = tab.getAttribute('aria-controls') === targetId;
        tab.setAttribute('aria-selected', match ? 'true' : 'false');
        tab.tabIndex = match ? 0 : -1;
        if (match) {
          if (focusTab) tab.focus();
          if (tab.scrollIntoView) tab.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' });
        }
      });
      panels.forEach(function (panel) {
        var match = panel.id === targetId;
        panel.hidden = !match;
        var vid = panel.querySelector('video');
        if (vid) {
          if (match && vid.dataset.pausedByUser !== 'true') {
            var p = vid.play();
            if (p && p.catch) p.catch(function () {});
          } else {
            vid.pause();
          }
        }
      });
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener('click', function () {
        activate(tab.getAttribute('aria-controls'), false);
      });
      tab.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          var dir = e.key === 'ArrowRight' ? 1 : -1;
          var next = tabs[(idx + dir + tabs.length) % tabs.length];
          activate(next.getAttribute('aria-controls'), true);
        }
      });
    });
  });

  /* 5. Inline video Play / Pause, Draggable Timeline Scrubber & Reduced-Motion respect */
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function fmtSec(sec) {
    if (!isFinite(sec) || sec < 0) return '0:00';
    var whole = Math.floor(sec);
    var m = Math.floor(whole / 60);
    var s = whole % 60;
    return m + ':' + (s < 10 ? '0' + s : String(s));
  }

  document.querySelectorAll('video[data-demo-video]').forEach(function (video) {
    if (reduceMotion) {
      video.removeAttribute('autoplay');
      video.pause();
    }

    var host = video.closest('.stage-viewport, .app-frame-media');
    if (!host || !host.parentNode) return;

    var bar = document.createElement('div');
    bar.className = 'video-scrubber';

    var restartBtn = document.createElement('button');
    restartBtn.type = 'button';
    restartBtn.className = 'video-restart';
    restartBtn.setAttribute('aria-label', 'Restart video');
    restartBtn.setAttribute('title', 'Restart from 0:00');
    restartBtn.textContent = '\u21BA';

    var track = document.createElement('div');
    track.className = 'video-track';

    var prog = document.createElement('progress');
    prog.className = 'video-progress';
    prog.max = 1000;
    prog.value = 0;

    var range = document.createElement('input');
    range.type = 'range';
    range.className = 'video-range';
    range.min = '0';
    range.max = '1000';
    range.step = '1';
    range.value = '0';
    range.setAttribute('aria-label', 'Seek video timeline');

    var timeEl = document.createElement('span');
    timeEl.className = 'video-time';
    timeEl.textContent = '0:00 / 0:00';

    track.appendChild(prog);
    track.appendChild(range);
    bar.appendChild(restartBtn);
    bar.appendChild(track);
    bar.appendChild(timeEl);
    host.parentNode.insertBefore(bar, host.nextSibling);

    var dragging = false;
    var resumeAfterDrag = false;
    var rafId = 0;

    function syncScrubber() {
      var dur = video.duration;
      var cur = video.currentTime || 0;
      if (isFinite(dur) && dur > 0) {
        if (!dragging) {
          var v = Math.max(0, Math.min(1000, Math.round((cur / dur) * 1000)));
          prog.value = v;
          range.value = String(v);
        }
        timeEl.textContent = fmtSec(cur) + ' / ' + fmtSec(dur);
      } else {
        timeEl.textContent = fmtSec(cur) + ' / --:--';
      }
    }

    function tick() {
      rafId = 0;
      if (!dragging) syncScrubber();
      if (!video.paused && !video.ended) {
        rafId = requestAnimationFrame(tick);
      }
    }

    function startRaf() {
      if (!rafId && !video.paused && !video.ended) {
        rafId = requestAnimationFrame(tick);
      }
    }

    function stopRaf() {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
    }

    function seekFromRange() {
      var v = Math.max(0, Math.min(1000, Number(range.value) || 0));
      prog.value = v;
      var dur = video.duration;
      if (isFinite(dur) && dur > 0) {
        var target = (v / 1000) * dur;
        video.currentTime = target;
        timeEl.textContent = fmtSec(target) + ' / ' + fmtSec(dur);
      }
    }

    function beginDrag() {
      if (dragging) return;
      dragging = true;
      resumeAfterDrag = !video.paused && video.dataset.pausedByUser !== 'true';
      stopRaf();
      if (!video.paused) video.pause();
    }

    function endDrag() {
      if (!dragging) return;
      dragging = false;
      seekFromRange();
      if (resumeAfterDrag) {
        resumeAfterDrag = false;
        var p = video.play();
        if (p && p.catch) p.catch(function () {});
      } else {
        syncScrubber();
      }
    }

    range.addEventListener('pointerdown', beginDrag);
    range.addEventListener('input', seekFromRange);
    range.addEventListener('change', endDrag);
    window.addEventListener('pointerup', endDrag);
    window.addEventListener('pointercancel', endDrag);

    restartBtn.addEventListener('click', function () {
      video.currentTime = 0;
      prog.value = 0;
      range.value = '0';
      syncScrubber();
    });

    video.addEventListener('loadedmetadata', syncScrubber);
    video.addEventListener('durationchange', syncScrubber);
    video.addEventListener('timeupdate', syncScrubber);
    video.addEventListener('seeked', syncScrubber);
    video.addEventListener('play', function () { syncScrubber(); startRaf(); });
    video.addEventListener('pause', function () { stopRaf(); syncScrubber(); });
    syncScrubber();
    startRaf();
  });

  document.querySelectorAll('[data-video-toggle]').forEach(function (btn) {
    var id = btn.getAttribute('data-video-toggle');
    var video = document.getElementById(id);
    if (!video) return;
    function sync() {
      btn.textContent = video.paused ? 'Play' : 'Pause';
    }
    video.addEventListener('play', sync);
    video.addEventListener('pause', sync);
    sync();
    btn.addEventListener('click', function () {
      if (video.paused) {
        video.dataset.pausedByUser = 'false';
        var p = video.play();
        if (p && p.catch) p.catch(function () {});
      } else {
        video.dataset.pausedByUser = 'true';
        video.pause();
      }
      sync();
    });
  });

  /* 6. Media Lightbox (Larger view for videos and screenshots) */
  var lightbox = document.getElementById('media-lightbox');
  var lbStage = document.getElementById('lightbox-stage');
  var lbCaption = document.getElementById('lightbox-caption');
  var lastTrigger = null;

  function closeLightbox() {
    if (!lightbox || lightbox.hidden) return;
    lightbox.hidden = true;
    if (lbStage) lbStage.textContent = '';
    if (lastTrigger && lastTrigger.focus) lastTrigger.focus();
    lastTrigger = null;
  }

  if (lightbox && lbStage && lbCaption) {
    document.querySelectorAll('[data-expand-src]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var src = btn.getAttribute('data-expand-src');
        var kind = btn.getAttribute('data-expand-kind') || 'image';
        var title = btn.getAttribute('data-expand-title') || 'Preview';
        if (!src) return;
        lastTrigger = btn;
        lbStage.textContent = '';
        lbCaption.textContent = title;
        if (kind === 'video') {
          var v = document.createElement('video');
          v.src = src;
          v.controls = true;
          v.autoplay = true;
          v.loop = true;
          v.muted = true;
          v.playsInline = true;
          lbStage.appendChild(v);
        } else {
          var img = document.createElement('img');
          img.src = src;
          img.alt = title;
          lbStage.appendChild(img);
        }
        lightbox.hidden = false;
        var closeBtn = lightbox.querySelector('.lightbox-close');
        if (closeBtn) closeBtn.focus();
      });
    });

    lightbox.querySelectorAll('[data-lightbox-close]').forEach(function (el) {
      el.addEventListener('click', closeLightbox);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !lightbox.hidden) closeLightbox();
    });
  }

  /* 7. Copy buttons (commands & SHA-256 hashes) */
  document.querySelectorAll('[data-copy]').forEach(function (control) {
    var original = control.textContent;
    control.addEventListener('click', function () {
      var text = control.getAttribute('data-copy') || '';
      var done = function () {
        control.textContent = 'Copied';
        control.classList.add('done');
        setTimeout(function () {
          control.textContent = original;
          control.classList.remove('done');
        }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {});
      } else {
        var area = document.createElement('textarea');
        area.value = text;
        area.setAttribute('readonly', '');
        area.className = 'sr-only';
        document.body.appendChild(area);
        area.select();
        try { document.execCommand('copy'); done(); } catch (err) {}
        document.body.removeChild(area);
      }
    });
  });

  /* 8. Guide interactive shortcut filter */
  var scSearch = document.querySelector('[data-sc-search]');
  var scPills = document.querySelectorAll('[data-sc-cat]');
  var scRows = document.querySelectorAll('[data-sc-row]');
  var scEmpty = document.querySelector('[data-sc-empty]');
  var activeCat = 'all';

  function filterShortcuts() {
    if (!scRows.length) return;
    var q = scSearch ? scSearch.value.trim().toLowerCase() : '';
    var shown = 0;
    scRows.forEach(function (row) {
      var cat = row.getAttribute('data-sc-row') || '';
      var catOk = activeCat === 'all' || cat === activeCat;
      var textOk = !q || row.textContent.toLowerCase().indexOf(q) !== -1;
      var vis = catOk && textOk;
      row.hidden = !vis;
      if (vis) shown++;
    });
    if (scEmpty) scEmpty.hidden = shown > 0;
  }

  scPills.forEach(function (pill) {
    pill.addEventListener('click', function () {
      activeCat = pill.getAttribute('data-sc-cat') || 'all';
      scPills.forEach(function (p) { p.classList.toggle('is-active', p === pill); });
      filterShortcuts();
    });
  });
  if (scSearch) scSearch.addEventListener('input', filterShortcuts);

  /* 9. Guide TOC scroll-spy */
  var tocLinks = document.querySelectorAll('.guide-toc a[href^="#"]');
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var map = {};
    tocLinks.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting && map[entry.target.id]) {
          tocLinks.forEach(function (a) { a.classList.remove('is-current'); });
          map[entry.target.id].classList.add('is-current');
        }
      });
    }, { rootMargin: '-18% 0px -70% 0px' });
    Object.keys(map).forEach(function (id) {
      var sec = document.getElementById(id);
      if (sec) io.observe(sec);
    });
  }

  /* 10. Changelog platform & search filter */
  var relSearch = document.querySelector('[data-rel-search]');
  var relPills = document.querySelectorAll('[data-rel-plat]');
  var relItems = document.querySelectorAll('[data-release-item]');
  var relEmpty = document.querySelector('[data-rel-empty]');
  var activePlat = 'all';

  function filterReleases() {
    if (!relItems.length) return;
    var q = relSearch ? relSearch.value.trim().toLowerCase() : '';
    var shown = 0;
    relItems.forEach(function (item) {
      var plats = item.getAttribute('data-platforms') || '';
      var platOk = activePlat === 'all' || plats.indexOf(activePlat) !== -1;
      var textOk = !q || item.textContent.toLowerCase().indexOf(q) !== -1;
      var vis = platOk && textOk;
      item.hidden = !vis;
      if (vis) shown++;
    });
    if (relEmpty) relEmpty.hidden = shown > 0;
  }

  relPills.forEach(function (pill) {
    pill.addEventListener('click', function () {
      activePlat = pill.getAttribute('data-rel-plat') || 'all';
      relPills.forEach(function (p) { p.classList.toggle('is-active', p === pill); });
      filterReleases();
    });
  });
  if (relSearch) relSearch.addEventListener('input', filterReleases);
})();
