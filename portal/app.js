'use strict';
const $ = (s) => document.querySelector(s);
const all = (s) => [...document.querySelectorAll(s)];
const main = $('#main'),
  dialog = $('#dialog'),
  lang = $('#lang'),
  practice = window.medicaPractice;
const escapeText = (s) =>
  String(s ?? '').replace(
    /[&<>"']/g,
    (x) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[x],
  );
const icons = {
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2c-6 6-6 14 0 20 6-6 6-14 0-20Z',
  user: 'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2c0-6 16-6 16 0v2',
  menu: 'M3 5h18M3 12h18M3 19h18',
  arrow: 'M4 12h16M14 6l6 6-6 6',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M3 10h18M8 3v4M16 3v4M9 15l2 2 4-4',
  voice: 'M3 9h4l5-4v14l-5-4H3ZM16 8q4 4 0 8M19 5q7 7 0 14',
  chat: 'M3.5 16.8A10 10 0 1 1 7 20.7L2 22ZM8 7c-2 2 5 11 9 9l1-2-4-2-1 2-3-3 1-1-2-4Z',
  file: 'M5 3h10l4 4v14H5ZM14 3v5h5M9 12h6M9 16h4',
  pin: 'M20 10q0 5-8 12-8-7-8-12a8 8 0 0 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  mic: 'M8 5a4 4 0 0 1 8 0v6a4 4 0 0 1-8 0ZM4 10a8 8 0 0 0 16 0M12 18v4M9 22h6',
  heart: 'M12 21 3 12C-3 4 7-1 12 6c5-7 15-2 9 6ZM8 12h2l1-3 2 6 1-3h2',
  check: 'M5 12l4 4 10-10',
  stop: 'M6 6h12v12H6Z',
};
const icon = (name) =>
  `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
all('i[data-i]').forEach((el) => (el.outerHTML = icon(el.dataset.i)));
$('#links').insertAdjacentHTML(
  'beforeend',
  '<a class="mobile" href="/doctor/login">Staff sign-in</a>',
);
const labels = {
  en: 'Book a visit|My appointment|Choose a day|Choose a time|Confirm booking|Reschedule|Cancel appointment|Save new time|Back|Please save this time and a coded ID for my appointment.|Booking reference|Yes, cancel|Keep appointment|No times are available. Please call the clinic.|Appointment cancelled|Add to calendar|Patient check-in|Find care|Confirmed|General consultation|Listen to a greeting|Hello. How can I help you today?|Emergency in India? Call 112.|Choose a time first.|Cancel this appointment?',
  ta: 'நேரம் பதிவு செய்|என் முன்பதிவு|நாளைத் தேர்ந்தெடுக்கவும்|நேரத்தைத் தேர்ந்தெடுக்கவும்|உறுதி செய்|நேரத்தை மாற்று|பதிவை ரத்து செய்|மாற்றத்தைச் சேமி|திரும்பு|முன்பதிவு நேரத்தையும் குறியீட்டு அடையாளத்தையும் சேமிக்க ஒப்புக்கொள்கிறேன்.|முன்பதிவு எண்|ஆம், ரத்து செய்|பதிவை வைத்திரு|நேரம் இல்லை. மருத்துவமனையை அழைக்கவும்.|ரத்து செய்யப்பட்டது|நாட்காட்டியில் சேர்|நோயாளர் பதிவு|சிகிச்சை மையம் தேடு|உறுதி செய்யப்பட்டது|பொது ஆலோசனை|வாழ்த்தைக் கேளுங்கள்|வணக்கம். இன்று எப்படி உதவலாம்?|இந்தியாவில் அவசர உதவிக்கு 112 அழைக்கவும்.|நேரத்தைத் தேர்ந்தெடுக்கவும்.|முன்பதிவை ரத்து செய்யவா?',
  hi: 'समय बुक करें|मेरी अपॉइंटमेंट|दिन चुनें|समय चुनें|बुकिंग पक्की करें|समय बदलें|बुकिंग रद्द करें|नया समय सहेजें|वापस|मैं बुकिंग का समय और कोडित पहचान सहेजने की सहमति देता हूँ।|बुकिंग नंबर|हाँ, रद्द करें|बुकिंग रखें|समय उपलब्ध नहीं है। क्लिनिक से संपर्क करें।|बुकिंग रद्द हुई|कैलेंडर में जोड़ें|मरीज़ का पंजीकरण|इलाज खोजें|बुकिंग पक्की हुई|सामान्य परामर्श|अभिवादन सुनें|नमस्ते। मैं आपकी कैसे मदद कर सकता हूँ?|भारत में आपातकाल के लिए 112 कॉल करें।|पहले समय चुनें।|बुकिंग रद्द करें?',
  te: 'సమయం బుక్ చేయండి|నా అపాయింట్‌మెంట్|రోజు ఎంచుకోండి|సమయం ఎంచుకోండి|బుకింగ్ నిర్ధారించండి|సమయం మార్చండి|బుకింగ్ రద్దు చేయండి|కొత్త సమయం సేవ్ చేయండి|వెనుకకు|బుకింగ్ సమయం మరియు కోడ్ గుర్తింపు నిల్వకు అంగీకరిస్తున్నాను.|బుకింగ్ సంఖ్య|అవును, రద్దు చేయండి|బుకింగ్ ఉంచండి|సమయం అందుబాటులో లేదు. క్లినిక్‌కు కాల్ చేయండి.|రద్దయింది|క్యాలెండర్‌కు జోడించండి|రోగి నమోదు|వైద్య సహాయం వెతకండి|నిర్ధారించబడింది|సాధారణ సంప్రదింపు|స్వాగతం వినండి|నమస్కారం. మీకు ఎలా సహాయం చేయగలను?|భారతదేశంలో అత్యవసర సహాయానికి 112 కాల్ చేయండి.|ముందు సమయం ఎంచుకోండి.|బుకింగ్ రద్దు చేయాలా?',
  ml: 'സമയം ബുക്ക് ചെയ്യുക|എന്റെ ബുക്കിംഗ്|ദിവസം തിരഞ്ഞെടുക്കുക|സമയം തിരഞ്ഞെടുക്കുക|ബുക്കിംഗ് ഉറപ്പാക്കുക|സമയം മാറ്റുക|ബുക്കിംഗ് റദ്ദാക്കുക|പുതിയ സമയം സംരക്ഷിക്കുക|മടങ്ങുക|ബുക്കിംഗ് സമയവും കോഡ് തിരിച്ചറിയലും സൂക്ഷിക്കാൻ സമ്മതിക്കുന്നു.|ബുക്കിംഗ് നമ്പർ|അതെ, റദ്ദാക്കുക|ബുക്കിംഗ് നിലനിർത്തുക|സമയം ലഭ്യമല്ല. ക്ലിനിക്കിലേക്ക് വിളിക്കുക.|റദ്ദാക്കി|കലണ്ടറിൽ ചേർക്കുക|രോഗി രജിസ്ട്രേഷൻ|ചികിത്സ കണ്ടെത്തുക|സ്ഥിരീകരിച്ചു|പൊതു പരിശോധന|അഭിവാദ്യം കേൾക്കുക|നമസ്കാരം. ഞാൻ എങ്ങനെ സഹായിക്കണം?|ഇന്ത്യയിൽ അടിയന്തര സഹായത്തിന് 112 വിളിക്കുക.|ആദ്യം സമയം തിരഞ്ഞെടുക്കുക.|ബുക്കിംഗ് റദ്ദാക്കണോ?',
};
try {
  lang.value = localStorage.getItem('medica-lang') || 'en';
  if (!lang.value) lang.value = 'en';
} catch {}
const t = (i) => labels[lang.value].split('|')[i];
const locale = () => lang.value + '-IN';
let db = null,
  loading = null,
  renderId = 0,
  busy = false;
const errorBox = '<div class="problem" role="alert"></div>';
const listenText = () =>
  ({
    en: 'Listen to visit time',
    ta: 'நேரத்தைக் கேளுங்கள்',
    hi: 'समय सुनें',
    te: 'సమయం వినండి',
    ml: 'സമയം കേൾക്കുക',
  })[lang.value];
function readTime(v) {
  const label = $('#timeVoice');
  const fail = () => (label.textContent = 'This voice is unavailable. ' + full(v.at));
  if (!window.speechSynthesis) return fail();
  const voice = speechSynthesis
    .getVoices()
    .find((x) => x.localService && x.lang.startsWith(lang.value));
  if (!voice) return fail();
  speechSynthesis.cancel();
  const audio = new SpeechSynthesisUtterance(t(1) + '. ' + full(v.at));
  audio.lang = locale();
  audio.voice = voice;
  audio.onend = () => (label.textContent = '');
  audio.onerror = fail;
  label.textContent = full(v.at);
  speechSynthesis.speak(audio);
}
const retry = '<button class="btn ghost" data-refresh>Refresh</button>';
const emergency = () => `<a href="tel:112">${t(22)}</a>`;
const href = (url, title, cls = 'btn') => `<a class="${cls}" href="${url}">${title}</a>`;
const page = (title, body, sub = '', narrow = false) =>
  `<section class="page"><div class="wrap ${narrow ? 'narrow' : ''}"><h1>${title}</h1>${sub ? '<p>' + sub + '</p>' : ''}${body}</div></section>`;
const call = () =>
  db?.phone ? href('tel:' + db.phone.replace(/[^\d+]/g, ''), escapeText(db.phone), 'textlink') : '';
const status = () =>
  db?.demo
    ? '<div class="note">Practice clinic · Use fictional details only. No real appointments or messages.</div>'
    : '';
const dated = (at, opts) =>
  new Intl.DateTimeFormat(locale(), { timeZone: 'Asia/Kolkata', ...opts }).format(
    new Date(at + '+05:30'),
  );
const time = (at) => dated(at, { hour: 'numeric', minute: '2-digit' });
const full = (at) =>
  dated(at, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }) +
  ' · ' +
  time(at) +
  ' IST';
async function api(body) {
  if (practice) return body ? practice.post(body) : practice.state();
  let r, data;
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 14000);
    try {
      r = await fetch(body ? '/api/request' : '/api/state', {
        method: body ? 'POST' : 'GET',
        cache: 'no-store',
        headers: body ? { 'Content-Type': 'application/json', 'X-Medica': 'booking' } : {},
        body: body ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      });
      data = await r.json();
    } finally {
      clearTimeout(timer);
    }
  } catch {
    throw Error('Connection lost. Refresh to check your booking before trying again.');
  }
  if (!r.ok) throw Error(data.error || 'Could not verify the booking. Refresh before retrying.');
  return data;
}
function loadState() {
  if (!loading)
    loading = api()
      .then((x) => {
        db = x;
        $('#pilot-note').hidden = !db.pilot;
        return db;
      })
      .finally(() => (loading = null));
  return loading;
}
function showProblem(msg) {
  const target = dialog.open ? $('#contents .problem') : $('main .problem');
  if (target) {
    target.textContent = msg;
    target.scrollIntoView({ block: 'nearest' });
  }
}
async function submit(body, done) {
  if (busy) return;
  busy = true;
  const current = renderId;
  const pending = all('.chip,dialog button');
  pending.forEach((el) => (el.disabled = true));
  const el = dialog.open ? $('#confirm') : $('#send');
  if (el) {
    el.disabled = true;
    el.setAttribute('aria-busy', 'true');
  }
  showProblem('');
  try {
    const key = Array.from(crypto.getRandomValues(new Uint8Array(16)), (v) =>
      v.toString(16).padStart(2, '0'),
    ).join('');
    const res = await api({ ...body, key, consent: true });
    if (current === renderId) done(res);
  } catch (e) {
    if (current === renderId) showProblem(e.message);
  } finally {
    busy = false;
    pending.forEach((el) => (el.disabled = false));
    if (el) {
      el.disabled = false;
      el.removeAttribute('aria-busy');
    }
  }
}
function modal(title, body, confirmText, callback) {
  $('#contents').innerHTML =
    `<h2 id="prompt">${title}</h2><p>${body}</p>${errorBox}<div class="inline"><button class="btn ghost" id="keep">${t(12)}</button><button class="btn red" id="confirm">${confirmText}</button></div>`;
  dialog.setAttribute('aria-labelledby', 'prompt');
  $('#keep').onclick = () => dialog.close();
  $('#confirm').onclick = callback;
  dialog.showModal();
  $('#keep').focus();
}
$('.dismiss').onclick = () => dialog.close();
dialog.oncancel = (e) => {
  if (busy) e.preventDefault();
};
const cards = () =>
  `<div class="wrap quick">${[
    ['mic', t(16), 'Describe what’s wrong', '/patient/check-in'],
    ['calendar', t(1), 'View, change or cancel', '/appointments'],
    ['pin', t(17), 'Explore care options', '/find-care'],
  ]
    .map(([i, h, p, u]) =>
      href(
        u,
        `<span class="tile">${icon(i)}</span><span><b>${h}</b><small>${p}</small></span>`,
        'tool',
      ),
    )
    .join('')}</div>`;
const steps = [
  [
    'mic',
    'Speak or type in your language',
    'Answer a few questions about what brought you in. Review voice transcripts before sharing.',
    'Patient check-in',
    'எப்போது தொடங்கியது?',
    'When did it start?',
    '/patient/check-in',
    'Start check-in',
  ],
  [
    'file',
    'Give your doctor the full story',
    'The clinician can check your original words alongside a structured summary.',
    'Clinician review',
    'Started yesterday · Patient reported',
    'Review the history and confirm details with the patient.',
    '/doctor/login',
    'Open staff view',
  ],
  [
    'heart',
    'Take your plan home',
    'Read clinician-approved instructions in your language and save a follow-up reminder.',
    'My visit summary',
    'Your clinician reviews the instructions before release.',
    'Save a copy before leaving the visit.',
    '/patient/visit',
    'Visit summary',
  ],
];
function example(n) {
  const a = steps[n];
  return `<div class="mock"><div class="meta">Example · ${a[3]}</div><p>${a[4]}</p><p>${a[5]}</p>${href(a[6], a[7] + icon('arrow'), 'textlink')}</div>`;
}
const how = () =>
  `<section class="section wrap" id="how"><div class="center"><h2>From first question to follow-up</h2><p>One place for patients and the people who care for them.</p></div><div class="workflow"><div class="steps">${steps.map((a, i) => `<button data-step="${i}" aria-pressed="${!i}">${icon(a[0])}<span><b>${a[1]}</b><span>${a[2]}</span></span></button>`).join('')}</div><div class="example" aria-live="polite">${example(0)}</div></div></section>`;
const band = () =>
  `<div class="wrap band"><div><h2>Bring Medica AI to your clinic</h2><p>Walk through an appointment with your team, from the first message to the doctor’s review.</p></div>${href('/demo', 'Request a demo' + icon('arrow'), 'btn ghost')}</div>`;
const home = () => `<section class="intro"><div class="wrap hero"><div>
 <div class="eyebrow">${icon('globe')} Care in five languages</div>
 <h1>Healthcare<br>without <span>language barriers.</span></h1>
 <p>Book a visit, share your symptoms by voice or text, and take home instructions you understand.</p>
 <div class="inline">${href('/patient/check-in', icon('mic') + (lang.value==='en'?'Describe symptoms':t(16)))}${href('/book', icon('calendar') + t(0), 'btn ghost')}</div>
 ${href('/whatsapp', icon('chat') + 'Book via WhatsApp', 'textlink')}</div>
 <figure class="photo"><img src="/assets/consultation.webp" width="1448" height="1086" alt="A doctor listening to an older patient during a consultation">
 <div class="voice"><button id="speak" aria-label="${t(20)}">${icon('voice')}</button><div><b>${t(20)}</b><small role="status" id="voiceText">${lang.value === 'en' ? 'English · தமிழ் · हिन्दी · తెలుగు · മലയാളം' : t(21)}</small></div><div class="wave" aria-hidden="true">${[7, 14, 22, 13, 24, 29, 17, 22, 12, 17, 8].map((n, i) => `<span style="height:${n}px;animation-delay:-${i * 47}ms"></span>`).join('')}</div></div></figure>
 </div></section>${cards()}${how()}<div class="wrap proof center"><h2>Your doctor has the final say</h2><p>Medica AI helps organise your words. A clinician reviews the visit and approves your instructions. This service cannot diagnose you or respond to emergencies.</p>${emergency()}</div>${band()}`;
function speak() {
  const btn = $('#speak'),
    box = $('.voice'),
    label = $('#voiceText');
  const stop = (fail = false) => {
    box.classList.remove('playing');
    btn.innerHTML = icon('voice');
    btn.setAttribute('aria-label', t(20));
    label.textContent = t(21) + (fail ? ' · Audio unavailable' : '');
  };
  if (!window.speechSynthesis) return stop(true);
  if (box.classList.contains('playing')) {
    speechSynthesis.cancel();
    return stop();
  }
  const voice = speechSynthesis
    .getVoices()
    .find((v) => v.lang.startsWith(lang.value) && v.localService);
  if (!voice && lang.value !== 'en') return stop(true);
  const u = new SpeechSynthesisUtterance(t(21));
  u.lang = locale();
  if (voice) u.voice = voice;
  box.classList.add('playing');
  btn.innerHTML = icon('stop');
  btn.setAttribute('aria-label', 'Stop');
  label.textContent = t(21);
  u.onend = () => stop();
  u.onerror = () => stop(true);
  speechSynthesis.speak(u);
}

function clinic() {
  return `<aside class="panel aside"><h2>${escapeText(db.name)}</h2>
 <p>${t(19)} · 30 min · IST</p><p>${escapeText(db.address)}</p>${call()}
 <p>${practice ? 'Practice bookings last until reload.' : 'Web access stays on this browser for up to 31 days.'} To manage a WhatsApp booking send STATUS from the same WhatsApp number.</p>
 ${href('/whatsapp', icon('chat') + 'WhatsApp booking', 'textlink')}<p>${emergency()}</p></aside>`;
}
function booking(moving = false) {
  if (db.visit && !moving) return receipt();
  let days = [...new Set(db.slots.map((s) => s.slice(0, 10)))],
    at = '',
    v = db.visit;
  main.innerHTML = page(
    moving ? t(5) : t(0),
    `<div class="columns"><div class="panel">${status()}
 ${moving ? `<p>${full(v.at)} · ${v.ref}</p>${href('/appointments', t(8), 'textlink')}` : ''}
 <div class="row"><h2>${t(2)}</h2><button data-refresh>Refresh</button></div>
 ${
   !days.length
     ? `<p>${t(13)}</p>${call()}`
     : `
 <div class="choices dates">${days.map((d) => `<button data-day="${d}" aria-pressed="false"><span>${dated(d + 'T12:00', { weekday: 'short' })}</span>${dated(d + 'T12:00', { day: 'numeric', month: 'short' })}</button>`).join('')}</div>
 <h2>${t(3)} · IST</h2><div class="choices" id="times"></div>
 <form><div id="selected" role="status"></div>
 <label class="check"><input type="checkbox" required>${t(9)}</label>${errorBox}
 <button id="send" class="btn" disabled>${t(moving ? 7 : 4)} ${icon('arrow')}</button></form>`
 }</div>${clinic()}</div>`,
  );
  if (!days.length) return;
  const chooseDay = (d) => {
    at = '';
    $('#selected').textContent = t(23);
    $('#send').disabled = true;
    $('main input').checked = false;
    all('[data-day]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.day === d));
    $('#times').innerHTML = db.slots
      .filter((s) => s.startsWith(d))
      .map((s) => `<button data-at="${s}" aria-pressed="false">${time(s)}</button>`)
      .join('');
    all('[data-at]').forEach(
      (b) =>
        (b.onclick = () => {
          at = b.dataset.at;
          all('[data-at]').forEach((e) => e.setAttribute('aria-pressed', b === e));
          $('#selected').textContent = full(at);
          $('#send').disabled = false;
          $('main input').checked = false;
        }),
    );
  };
  all('[data-day]').forEach((b) => (b.onclick = () => chooseDay(b.dataset.day)));
  chooseDay(days[0]);
  $('form').onsubmit = (e) => {
    e.preventDefault();
    if (!at) return;
    submit({ action: moving ? 'move' : 'book', at, ref: v?.ref, previous: v?.at }, () =>
      go('/appointments'),
    );
  };
}
function calendar(v) {
  const start = new Date(v.at + '+05:30'),
    stamp = (d) => d.toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';
  const ics = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Medica AI//Visits//EN',
    'BEGIN:VEVENT',
    'UID:' + v.ref + '@medica.invalid',
    'DTSTAMP:' + stamp(new Date()),
    'DTSTART:' + stamp(start),
    'DTEND:' + stamp(new Date(+start + 1800000)),
    'SUMMARY:' + (db.demo ? 'Practice ' : '') + 'Clinic visit',
    'BEGIN:VALARM',
    'TRIGGER:-PT1H',
    'ACTION:DISPLAY',
    'DESCRIPTION:Visit reminder',
    'END:VALARM',
    'END:VEVENT',
    'END:VCALENDAR',
    '',
  ].join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([ics], { type: 'text/calendar' }));
  a.download = 'visit.ics';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 6000);
}
function receipt(message = '') {
  const v = db.visit;
  main.innerHTML = page(
    t(1),
    `<div class="columns"><div class="panel">${status()}
 ${
   v
     ? `<div class="ok" role="status">${icon('check')} ${v.state === 'arrived' ? 'Arrived' : t(18)}</div>
 <div class="receipt"><time>${full(v.at)}</time><p>${t(10)}</p><b>${v.ref}</b><p>Show this reference at the clinic. Save it before you leave.</p>
 <div class="inline"><button id="read-time" class="textlink">${icon('voice')} ${listenText()}</button><button id="print" class="textlink">Print ticket</button></div><small role="status" id="timeVoice"></small></div>
 <div class="inline">${href('/patient/check-in', t(16))}<button class="btn ghost" id="calendar">${t(15)}</button></div>
 <p class="meta">If you change your visit, update your calendar too.</p>
 ${v.state === 'booked' ? `<div class="inline"><button class="btn pale" id="move">${t(5)}</button><button class="textlink" id="cancel">${t(6)}</button></div>` : ''}`
     : `<h2>${message || 'No upcoming web visit on this browser'}</h2><p>Keep your booking reference if you change devices.</p>${href('/book', t(0))}`
 }
 ${errorBox}<div class="row"><button data-refresh>Refresh</button><button id="forget">Clear device access</button></div></div>${clinic()}</div>`,
  );
  if (v) {
    $('#calendar').onclick = () => calendar(v);
    $('#read-time').onclick = () => readTime(v);
    $('#print').onclick = () => window.print();
    window.speechSynthesis?.getVoices();
  }
  if ($('#move')) {
    $('#move').onclick = () => {
      booking(true);
      focusPage();
    };
    $('#cancel').onclick = () =>
      modal(t(24), full(v.at) + ' · ' + v.ref, t(11), () =>
        submit({ action: 'cancel', ref: v.ref, previous: v.at }, () => {
          dialog.close();
          db.visit = null;
          receipt(t(14));
          focusPage();
        }),
      );
  }
  $('#forget').onclick = () => {
    modal(
      'Clear browser access?',
      'This removes access to your schedule on this browser, including practice chats. Save your reference first. Any real visit stays booked.',
      'Clear access',
      () =>
        submit({ action: 'forget' }, () => {
          dialog.close();
          go('/');
        }),
    );
    $('#keep').textContent = 'Go back';
  };
}
function chat() {
  const link = db.whatsapp ? 'https://wa.me/' + db.whatsapp.slice(1) + '?text=BOOK' : '';
  main.innerHTML = page(
    'Book via WhatsApp',
    `<div class="columns"><div class="panel">${status()}
 ${
   db.demo
     ? `<h2>Try a booking conversation</h2><p>Tap BOOK, choose a language, then select a time. Tap YES to confirm. This practice chat uses the same slots as the web demo.</p>
 <div role="log" aria-label="Booking messages" class="chatlog"><p>Send BOOK to begin or STATUS to find an existing visit.</p></div>
 <div class="inline">${['BOOK', '1', '2', '3', '4', '5', '6', '0', 'YES', 'BACK', 'STATUS', 'MOVE', 'CANCEL', 'LANG'].map((c) => `<button class="chip">${c}</button>`).join('')}</div>${errorBox}`
     : link
       ? `<h2>Message ${escapeText(db.name)}</h2><p>Send BOOK to ${escapeText(db.whatsapp)}. Choose your language and time, then reply YES to confirm. Wait for your booking reference.</p><p>Only send booking commands. WhatsApp and Twilio process your messages and number.</p>${href(link, 'Open WhatsApp ' + icon('arrow'))}`
       : `<h2>WhatsApp is unavailable</h2><p>Book here or contact the clinic directly.</p>${href('/book', t(0))}`
 }
 </div><aside class="panel aside"><h2>Manage your visit</h2><p>STATUS shows your booking. MOVE finds a new time. CANCEL asks for confirmation. Use BACK to keep your original time.</p><p>One active visit per sender. The web and WhatsApp accounts are separate. Please choose one channel.</p><p>Keep symptoms out of chat. ${emergency()}</p>${href('/book', 'Book on this website', 'textlink')}</aside></div>`,
  );
  const log = $('.chatlog');
  function bubble(msg, me = false) {
    let p = document.createElement('p');
    p.textContent = msg;
    p.className = me ? 'me' : '';
    log.append(p);
    log.scrollTop = log.scrollHeight;
  }
  all('.chip').forEach(
    (b) =>
      (b.onclick = () => {
        if (busy) return;
        const message = b.textContent;
        bubble(message, true);
        submit({ action: 'practice', message }, (r) => bubble(r.reply));
      }),
  );
}
function demo() {
  main.innerHTML = page(
    'Request a clinic demo',
    `<div class="columns"><div class="panel">${status()}<h2>Tell us about your clinic</h2>
 <form><label class="field">Clinic or hospital<input name="clinic" required minlength="2" maxlength="100" ${db.demo ? 'value="Example Clinic" readonly' : 'autocomplete="organization"'}></label>
 <label class="field">Work email<input type="email" name="email" required maxlength="254" ${db.demo ? 'value="team@example.org" readonly' : 'autocomplete="email"'}></label>
 <label class="check"><input type="checkbox" required>I agree to store these details for a demo follow-up.</label>${errorBox}
 <button id="send" class="btn">${db.demo ? 'Try demo request' : 'Request a demo'} ${icon('arrow')}</button></form></div>
 <aside class="panel aside"><h2>What you’ll see</h2><p>Walk through pre-booking, check-in, the clinician queue and a reviewed visit summary.</p><p>Pilot costs depend on setup and message volume. No payment is collected here.</p>${href('/staff/schedule', 'Open clinic schedule', 'textlink')}</aside></div>`,
  );
  $('form').onsubmit = (e) => {
    e.preventDefault();
    submit({ action: 'demo', ...Object.fromEntries(new FormData(e.target)) }, () => {
      $('.panel').innerHTML =
        `<h2 role="status">${db.demo ? 'Practice request saved' : 'Request received'}</h2><p>${db.demo ? 'No email was sent. Find the example in the clinic schedule.' : 'The clinic team can now review your request.'}</p>${href(db.demo ? '/staff/schedule' : '/', db.demo ? 'Open schedule' : 'Home')}`;
    });
  };
}

const infos = {
  '/clinics': [
    'One schedule for your clinic',
    [
      [
        'Before the visit',
        'Publish available times once. Patients choose them online or through WhatsApp. Staff can track arrivals, cancellations and missed visits.',
        '/staff/schedule',
        'Open schedule',
      ],
      [
        'During the visit',
        'Review the original intake, check priority alerts, record vitals and prepare a care plan.',
        '/doctor/login',
        'Staff sign-in',
      ],
      [
        'After the visit',
        'Release instructions after clinical review. Patients can save a visit summary and a follow-up reminder.',
        '/patient/visit',
        'Visit summary',
      ],
      [
        'Pilot pricing',
        'Request a walkthrough to discuss setup, staffing and expected usage. No fee is collected on this site.',
        '/demo',
        'Request a demo',
      ],
    ],
  ],
  '/help': [
    'How can we help?',
    [
      [
        'Changing an appointment',
        'Use the same browser to manage a web booking. On WhatsApp, send STATUS, MOVE or CANCEL. If you lost access, contact the clinic with your reference.',
        '/appointments',
        'My appointment',
      ],
      [
        'Missing visit summary',
        'Use My slip in the same check-in tab after the clinician releases it. Closing the tab can end that session. Ask the clinic for a copy.',
      ],
      [
        'No sound',
        'Check device volume and available speech voices. Use the text version if your language is unavailable.',
      ],
      [
        'Connection lost',
        'Reconnect, then refresh your appointment before retrying. Do not wait for an online reply in an emergency.',
      ],
    ],
  ],
  '/privacy': [
    'Privacy & accessibility',
    [
      [
        'Appointments',
        'We store a booking reference, time, status, channel and coded identifier. The web browser uses a cookie for access for up to 31 days. On shared devices, save your reference and clear access when finished.',
        '/appointments',
        'Manage access',
      ],
      [
        'WhatsApp',
        'The messaging providers receive your number and message. The appointment service stores a coded sender ID, menu state, message IDs and generated replies. Only send menu commands.',
      ],
      [
        'Check-in',
        'Connected check-in can send details to Gemini and Supabase. Optional cloud speech sends text to a speech service. Check the clinic’s consent and retention terms before sharing information.',
      ],
      [
        'Clinic enquiries',
        'Demo requests store a clinic name and contact email for follow-up. Ask the clinic about data access and deletion.',
      ],
      [
        'Access',
        'Use Tab to move between controls, Enter or Space to activate buttons, and Escape to close a dialog. You can type instead of using a microphone. Language preferences are saved on this device.',
      ],
    ],
  ],
  '/about': [
    'Why Medica AI?',
    [
      [
        'A visit starts before the waiting room',
        'When travelling to a clinic costs a day’s wages, knowing when to arrive matters. Patients can reserve a time before they travel.',
        '/book',
        'Book a visit',
      ],
      [
        'Care in your own words',
        'Our student project focuses on rural and semi-urban India. Patients can prepare their history in English, Tamil, Hindi, Telugu or Malayalam. Clinicians check the details before releasing a plan.',
        '/how-it-works',
        'See how it works',
      ],
    ],
  ],
};
function info(path) {
  const [title, items] = infos[path];
  main.innerHTML = page(
    title,
    `<div class="stack">${items.map(([h, p, u, b]) => `<section class="panel"><h2>${h}</h2><p>${p}</p>${u ? href(u, b + icon('arrow'), 'textlink') : ''}</section>`).join('')}<p>${call()} ${emergency()}</p></div>`,
  );
}
const clinical = [
  '/patient/check-in',
  '/patient/visit',
  '/find-care',
  '/doctor/login',
  '/doctor/dashboard',
  '/staff/schedule',
];
function pathNow() {
  return practice ? location.hash.slice(1) || '/' : location.pathname;
}
function go(path) {
  if (!practice && clinical.includes(path)) {
    location.assign(path + '?lang=' + locale());
    return;
  }
  history.pushState(null, '', practice ? '#' + path : path);
  render();
}
function menu(open) {
  $('#links').classList.toggle('open', open);
  $('.menu').setAttribute('aria-expanded', open);
}
$('.menu').onclick = () => menu(!$('#links').classList.contains('open'));
lang.onchange = () => {
  try {
    localStorage.setItem('medica-lang', lang.value);
  } catch {}
  render();
};
function focusPage() {
  main.focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: 'instant' });
}
function install() {
  if ($('#speak')) {
    $('#speak').onclick = speak;
    window.speechSynthesis?.getVoices();
  }
  all('[data-step]').forEach(
    (b) =>
      (b.onclick = () => {
        all('[data-step]').forEach((x) => x.setAttribute('aria-pressed', x === b));
        $('.example').innerHTML = example(+b.dataset.step);
      }),
  );
}
async function render() {
  const id = ++renderId,
    path = pathNow();
  practice?.stopAudio();
  dialog.close();
  menu(false);
  window.speechSynthesis?.cancel();
  if (path.startsWith('/book') || path === '/appointments') main.lang = locale();
  else main.lang = 'en-IN';
  all('nav a').forEach((a) =>
    a.pathname === path ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'),
  );
  document.title = 'Medica AI · Care in your language';
  focusPage();
  const req = loadState();
  if (path === '/' || path === '/how-it-works' || infos[path]) {
    if (infos[path]) info(path);
    else main.innerHTML = path === '/' ? home() : how() + band();
    install();
    try {
      await req;
      if (id === renderId && infos[path]) info(path);
    } catch {}
    return;
  }
  main.innerHTML = page('Medica AI', '<p role="status">Loading clinic…</p>');
  try {
    await req;
    if (id !== renderId) return;
    if (!db.ready)
      throw Error('The clinic has not enabled online booking. Please contact reception.');
    if (practice && clinical.includes(path))
      practice.screen(path, { page, href, main, go, full, db, t, locale, escapeText, icon });
    else if (path === '/whatsapp') chat();
    else if (path === '/appointments') receipt();
    else if (path === '/book') booking();
    else if (path === '/demo') demo();
    else main.innerHTML = page('Page unavailable', href('/', 'Home'));
    document.title = (main.querySelector('h1')?.textContent || 'Appointments') + ' · Medica AI';
  } catch (err) {
    if (id === renderId)
      main.innerHTML = page(
        'Booking unavailable',
        `<div class="stack"><div role="alert">${escapeText(err.message)}</div>${retry}${emergency()}</div>`,
      );
  }
}
document.addEventListener('click', (e) => {
  const a = e.target.closest('a');
  if (e.target.closest('[data-refresh]')) return render();
  if (!e.target.closest('header')) menu(false);
  if (
    !a ||
    e.defaultPrevented ||
    e.button ||
    e.ctrlKey ||
    e.shiftKey ||
    e.metaKey ||
    e.altKey ||
    (a.origin !== location.origin && !practice) ||
    a.hasAttribute('download')
  )
    return;
  if (a.hash === '#main') {
    e.preventDefault();
    return focusPage();
  }
  if (a.getAttribute('href').startsWith('/')) {
    e.preventDefault();
    go(a.getAttribute('href'));
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && $('#links').classList.contains('open')) {
    menu(false);
    $('.menu').focus();
  }
});
window.addEventListener('popstate', () => render());
window.addEventListener('pageshow', (e) => {
  if (e.persisted) render();
});
window.addEventListener('offline', () => {
  if (!practice && !$('#offline'))
    main.insertAdjacentHTML(
      'afterbegin',
      '<div class="preview" id="offline" role="alert">Offline. Changes cannot be confirmed. For emergencies in India call 112.</div>',
    );
});
window.addEventListener('online', () => $('#offline')?.remove());
render();
