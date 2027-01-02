// Standalone walkthrough. No real clinic, APIs, remote scripts or user-entered details.
(() => {
  const $ = (s) => document.querySelector(s);
  document
    .querySelector('header')
    .insertAdjacentHTML(
      'beforebegin',
      '<div class="preview">Interactive demo · Fictional appointments only · Changes reset on reload</div>',
    );
  const date = (d) => new Date(Date.now() + 19800000 + d * 86400000).toISOString().slice(0, 10);
  const times = Array.from({ length: 7 }, (_, i) => date(i + 1)).flatMap((d) =>
    ['09:00', '09:30', '10:00', '11:30', '14:00', '14:30', '15:00', '16:30'].map((t) => d + 'T' + t),
  );
  let web = null,
    wa = null,
    phase = '',
    picks = [],
    cursor = 0,
    selected = '',
    language = 0,
    lead = false,
    closed = new Set(),
    serial = 0;
  const slots = () => times.filter((x) => x !== web?.at && x !== wa?.at && !closed.has(x));
  const visit = (at, old, channel) => ({
    at,
    ref: old?.ref || 'DEMO' + String(++serial).padStart(6, '0'),
    state: 'booked',
    channel,
  });
  const langMenu = '1 English · 2 தமிழ் · 3 हिन्दी · 4 తెలుగు · 5 മലയാളം';
  const prompts = [
    ['Pick a time', 'Reply YES to confirm', 'Confirmed', 'Cancelled', 'Reply YES to cancel'],
    [
      'நேரத்தைத் தேர்ந்தெடுக்கவும்',
      'உறுதி செய்ய YES',
      'உறுதி செய்யப்பட்டது',
      'ரத்து செய்யப்பட்டது',
      'ரத்து செய்ய YES',
    ],
    ['समय चुनें', 'पुष्टि के लिए YES', 'बुकिंग पक्की हुई', 'रद्द किया', 'रद्द करने के लिए YES'],
    ['సమయం ఎంచుకోండి', 'నిర్ధారణకు YES', 'నిర్ధారించబడింది', 'రద్దు అయింది', 'రద్దు చేయడానికి YES'],
    ['സമയം തിരഞ്ഞെടുക്കുക', 'ഉറപ്പിക്കാൻ YES', 'സ്ഥിരീകരിച്ചു', 'റദ്ദാക്കി', 'റദ്ദാക്കാൻ YES'],
  ];
  const summary = () =>
    wa ? wa.at.replace('T', ' ') + ' IST · ' + wa.ref : 'No upcoming visit. Send BOOK.';
  function respond(m) {
    if (m === 'LANG' || (m === 'BOOK' && !phase)) {
      phase = 'language';
      return langMenu;
    }
    if (phase === 'language' && /^[1-5]$/.test(m)) {
      language = Number(m) - 1;
      m = 'BOOK';
    }
    const w = prompts[language];
    if (['STATUS', 'BACK'].includes(m) || (m === 'BOOK' && wa)) {
      phase = 'ready';
      return summary();
    }
    if ((m === 'CANCEL' || m === 'MOVE') && !wa) return summary();
    if (m === 'CANCEL') {
      phase = 'cancel';
      return summary() + '\n' + w[4] + ' · BACK';
    }
    if (m === 'BOOK' || m === 'MOVE' || (m === '0' && phase === 'pick')) {
      const a = slots();
      if (!a.length) {
        phase = 'ready';
        return 'No times left.';
      }
      cursor = m === '0' && cursor + 6 < a.length ? cursor + 6 : 0;
      phase = 'pick';
      picks = a.slice(cursor, cursor + 6);
      return (
        w[0] +
        ' · IST\n' +
        picks.map((t, i) => i + 1 + '. ' + t.replace('T', ' ')).join('\n') +
        '\n0. More'
      );
    }
    if (phase === 'pick' && picks[+m - 1]) {
      phase = 'confirm';
      selected = picks[+m - 1];
      return selected.replace('T', ' ') + ' IST\n' + w[1] + ' · BACK';
    }
    if (phase === 'cancel' && m === 'YES') {
      wa = null;
      phase = 'ready';
      return w[3];
    }
    if (phase === 'confirm' && m === 'YES') {
      phase = 'ready';
      if (!slots().includes(selected)) return 'Time unavailable. Send BOOK or MOVE.';
      wa = visit(selected, wa, 'WhatsApp');
      return w[2] + '\n' + summary();
    }
    return 'BOOK · STATUS · MOVE · CANCEL · LANG';
  }
  function screen(path, ctx) {
    const { page, href, main, go, full, t } = ctx;
    const panel = (h, info, buttons) =>
      `<div class="panel"><h2>${h}</h2><p>${info}</p><div class="inline">${buttons}</div></div>`;
    const button = (id, s) => `<button class="btn" id="${id}">${s}</button>`;
    function view(title, body) {
      main.innerHTML = page(
        title,
        '<div class="stack">' + body + '</div>',
        'Practice mode · Sample data in this tab only.',
        true,
      );
    }
    const link = href('/staff/schedule', 'Clinic schedule', 'btn ghost'),
      doctor = href('/doctor/dashboard', 'Clinician review', 'btn ghost');
    if (path === '/find-care') {
      view(
        t(17),
        panel(
          'Emergency help',
          'In India, call 112 for emergencies. This demo cannot reach a clinician.',
          '<a class="textlink" href="https://112.gov.in/">Emergency services information ↗</a>',
        ) +
          panel(
            'Routine visits',
            'Call a local clinic to confirm availability before travelling.',
            href('/book', 'Try a sample booking'),
          ),
      );
      return;
    }
    if (path.startsWith('/doctor/') || path.startsWith('/patient/')) {
      return window.practiceIntake.show(path,ctx);
    }
    const list = [web, wa].filter(Boolean).sort((x, y) => x.at.localeCompare(y.at));
    view(
      'Clinic schedule',
      panel(
        list.length + ' upcoming · ' + slots().length + ' open',
        list.map((x) => full(x.at) + ' · ' + x.channel + ' · ' + x.ref).join('<br>') ||
          'No bookings yet. Reserve a sample appointment to see it here.',
        href('/book', 'Web booking') + href('/whatsapp', 'WhatsApp', 'btn ghost'),
      ) +
        panel(
          'Manage availability',
          'Select a time to close or reopen it.<br><select id="slot" aria-label="Clinic time">' +
            times
              .filter((x) => x !== web?.at && x !== wa?.at)
              .map(
                (x) =>
                  `<option value="${x}">${closed.has(x) ? 'Closed' : 'Open'} · ${x.replace('T', ' ')} IST</option>`,
              )
              .join('') +
            '</select>',
          button('toggle', 'Change availability'),
        ) +
        panel(
          'Clinic enquiries',
          lead ? 'Example Clinic · team@example.org' : 'No pending demo requests.',
          lead
            ? button('handle', 'Mark as handled')
            : href('/demo', 'Try a demo request', 'btn ghost'),
        ) +
        doctor,
    );
    if (lead)
      $('#handle').onclick = () => {
        lead = false;
        screen(path, ctx);
      };
    $('#toggle').onclick = () => {
      const x = $('#slot').value;
      if (closed.has(x)) closed.delete(x);
      else closed.add(x);
      screen(path, ctx);
      $('#slot').value = x;
    };
  }
  window.medicaPractice = {
    state: () => ({
      demo: true,
      ready: true,
      slots: slots(),
      visit: web,
      whatsapp: '',
      phone: '',
      name: 'Medica AI Demo Clinic',
    }),
    post: (body) => {
      if (body.action === 'demo') {
        lead = true;
        return { saved: true };
      }
      if (body.action === 'practice') return { reply: respond(body.message) };
      if (body.action === 'forget') {
        web = wa = null;
        phase = '';
        lead = false;window.practiceIntake.clear();
        closed.clear();
        return {};
      }
      if (body.action === 'cancel') web = null;
      else if (!slots().includes(body.at))
        throw Error('That time is no longer available. Refresh to see other times.');
      else web = visit(body.at, web, 'Web');
      return { visit: web };
    },
    stopAudio:window.practiceIntake.stopAudio,
    screen,
  };
})();
