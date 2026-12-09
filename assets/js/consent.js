/* polyglot.doma – Cookie-Hinweis und Google Analytics (seit 12/2026)
   Google Analytics wird NUR geladen, wenn jemand im Hinweis „Einverstanden“ wählt.
   Die Wahl liegt im localStorage ('pd-consent'), nach 12 Monaten wird neu gefragt.
   Elemente mit data-consent-open öffnen den Hinweis erneut (Footer-Link, Datenschutzerklärung). */
(function () {
  'use strict';

  var GA_ID = 'G-1BZFC188H3';
  var KEY = 'pd-consent';
  var MAX_AGE = 365 * 24 * 3600 * 1000;

  var LANG = (document.documentElement.lang || 'de').slice(0, 2);
  var TXT = {
    de: { title: 'Darf ich mitzählen?',
          text: 'Mit deiner Zustimmung nutze ich Google Analytics, um zu sehen, welche Seiten gelesen werden und wie Besucher hierher finden. Dafür werden Cookies gesetzt und Daten an Google übermittelt, auch in die USA. Deine Wahl kannst du jederzeit unten auf der Seite ändern.',
          more: 'Datenschutzerklärung', no: 'Ablehnen', yes: 'Einverstanden', link: 'Cookie-Einstellungen' },
    en: { title: 'May I count your visit?',
          text: 'With your consent, I use Google Analytics to see which pages are read and how visitors find their way here. This sets cookies and sends data to Google, including to the USA. You can change your choice at any time at the bottom of the page.',
          more: 'Privacy policy', no: 'Decline', yes: 'Accept', link: 'Cookie settings' },
    bs: { title: 'Smijem li brojati posjete?',
          text: 'Uz tvoju saglasnost koristim Google Analytics da vidim koje se stranice čitaju i kako posjetioci dolaze ovdje. Za to se postavljaju kolačići i podaci se prenose Googleu, i u SAD. Svoj izbor možeš promijeniti u svakom trenutku na dnu stranice.',
          more: 'Politika privatnosti', no: 'Odbij', yes: 'Prihvatam', link: 'Postavke kolačića' },
    ar: { title: 'هل تسمح لي بإحصاء زيارتك؟',
          text: 'بموافقتك أستخدم Google Analytics لأعرف أيّ الصفحات تُقرأ وكيف يصل الزوّار إلى هنا. لذلك تُحفَظ ملفات تعريف الارتباط (Cookies) وتُرسَل بيانات إلى Google، بما في ذلك إلى الولايات المتحدة. يمكنك تغيير اختيارك في أي وقت من أسفل الصفحة.',
          more: 'سياسة الخصوصية', no: 'رفض', yes: 'موافق', link: 'إعدادات ملفات تعريف الارتباط' }
  };
  var T = TXT[LANG] || TXT.de;

  /* Pfad zur Datenschutzerklärung der eigenen Sprache, passend zur Tiefe der Seite */
  function privacyHref() {
    var a = document.querySelector('a[href$="datenschutz.html"]');
    if (a) return a.getAttribute('href');
    return (LANG === 'de' ? '/' : '/' + LANG + '/') + 'datenschutz.html';
  }

  function readChoice() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (v && (v.c === 'yes' || v.c === 'no') && Date.now() - v.t < MAX_AGE) return v.c;
    } catch (e) {}
    return null;
  }
  function saveChoice(c) {
    try { localStorage.setItem(KEY, JSON.stringify({ c: c, t: Date.now() })); } catch (e) {}
  }

  /* ---------- Google Analytics ---------- */
  var loaded = false;
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };

  function loadGA() {
    window['ga-disable-' + GA_ID] = false;
    if (loaded) return;
    loaded = true;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA_ID;
    document.head.appendChild(s);
    gtag('js', new Date());
    gtag('config', GA_ID);
  }

  function stopGA() {
    window['ga-disable-' + GA_ID] = true;
    /* vorhandene Analytics-Cookies entfernen */
    var host = location.hostname.replace(/^www\./, '');
    document.cookie.split(';').forEach(function (c) {
      var name = c.split('=')[0].trim();
      if (/^_ga/.test(name)) {
        ['', '; domain=' + host, '; domain=.' + host].forEach(function (d) {
          document.cookie = name + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
        });
      }
    });
  }

  /* Klick auf „Kennenlerngespräch“ (Links zur Terminbuchung) als Ereignis zählen */
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[data-termin]');
    if (a && loaded) gtag('event', 'termin_klick', { link_url: a.getAttribute('href') });
  }, true);

  /* ---------- Hinweis ---------- */
  var box = null;
  var CSS =
    '.pd-consent{position:fixed;z-index:1000;bottom:20px;inset-inline-start:20px;max-width:440px;box-sizing:border-box;' +
    'background:#F4F6FB;color:#0E1B4D;border:1.5px solid #0E1B4D;border-radius:20px;padding:22px 24px 20px;' +
    'box-shadow:0 24px 48px -20px rgba(14,27,77,.55);font-size:15px;line-height:1.5;animation:pd-consent-in .35s cubic-bezier(.2,.8,.2,1)}' +
    '.pd-consent-t{margin:0 0 8px;font-weight:700;font-size:19px;letter-spacing:-.02em}' +
    '.pd-consent-x{margin:0 0 16px}' +
    '.pd-consent-x a{color:#1D3A9A}' +
    '.pd-consent-b{display:flex;gap:10px;flex-wrap:wrap}' +
    '.pd-consent-b button{flex:1 1 0;min-width:120px;font:inherit;font-weight:600;font-size:15px;border-radius:999px;padding:11px 18px;' +
    'cursor:pointer;border:1.5px solid #0E1B4D;background:#0E1B4D;color:#F4F6FB}' +
    '.pd-consent-b button[data-c="no"]{background:transparent;color:#0E1B4D}' +
    '.pd-consent-b button:hover{box-shadow:0 10px 22px -12px rgba(14,27,77,.7)}' +
    '@keyframes pd-consent-in{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}' +
    '@media (max-width:560px){.pd-consent{inset-inline:12px;bottom:12px;max-width:none;padding:18px 18px 16px}}' +
    '@media (prefers-reduced-motion:reduce){.pd-consent{animation:none}}';
  function addStyle() {
    if (document.getElementById('pd-consent-css')) return;
    var st = document.createElement('style');
    st.id = 'pd-consent-css';
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  function close() {
    if (!box) return;
    box.parentNode.removeChild(box);
    box = null;
  }

  function choose(c) {
    saveChoice(c);
    if (c === 'yes') loadGA(); else stopGA();
    close();
  }

  function open() {
    if (box) return;
    addStyle();
    box = document.createElement('section');
    box.className = 'pd-consent';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-labelledby', 'pd-consent-t');
    box.innerHTML =
      '<p class="pd-consent-t" id="pd-consent-t"></p>' +
      '<p class="pd-consent-x"><span></span> <a></a></p>' +
      '<div class="pd-consent-b"><button type="button" data-c="no"></button><button type="button" data-c="yes"></button></div>';
    box.querySelector('.pd-consent-t').textContent = T.title;
    box.querySelector('.pd-consent-x span').textContent = T.text;
    var more = box.querySelector('.pd-consent-x a');
    more.textContent = T.more;
    more.href = privacyHref();
    box.querySelector('[data-c="no"]').textContent = T.no;
    box.querySelector('[data-c="yes"]').textContent = T.yes;
    box.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-c]');
      if (b) choose(b.getAttribute('data-c'));
    });
    document.body.appendChild(box);
  }

  function addFooterLink() {
    var priv = document.querySelector('footer a[href$="datenschutz.html"]');
    if (!priv || document.querySelector('footer [data-consent-open]')) return;
    var a = document.createElement('a');
    a.href = '#';
    a.setAttribute('data-consent-open', '');
    a.style.color = priv.style.color || '';
    a.textContent = T.link;
    priv.parentNode.insertBefore(a, priv.nextSibling);
  }

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-consent-open]');
    if (!t) return;
    e.preventDefault();
    open();
  });

  function init() {
    addFooterLink();
    var c = readChoice();
    if (c === 'yes') loadGA();
    else if (c === null) open();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
