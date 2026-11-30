/* =====================================================================
   Badanie: rozpoznawanie nagrań głosowych (prawdziwe vs AI)
   jsPsych 7 + zapis danych do Arkusza Google (Google Apps Script)
   ===================================================================== */

// ----------------------------- KONFIGURACJA -----------------------------
const SHEETS_URL = 'https://script.google.com/macros/s/AKfycbyyc82Kz34G0Lu9X3cYw0RC1Uq96LZpEdL9jggWVhzd2BdDDyCP4IYSawwZZeCybCkM/exec';      // adres aplikacji internetowej Apps Script (…/exec)
const KONTAKT = 'b.burczyk32@gmail.com';             // e-mail do kontaktu dla uczestników
const AUTOR = 'Bartłomiej Burczyk';
const PRACTICE = false;   // true = 2 nagrania próbne (wymaga stimuli/PR1_real.wav i stimuli/PR2_fake.wav)
// Tryb testowy: dopisz do adresu ?test=1 – dane NIE trafią do arkusza, tylko pobiorą się jako plik.
// Wymuszenie listy: ?list=A albo ?list=B
// ------------------------------------------------------------------------

const PAIRS = [
  { pair: 'P01', tech: 'PC', card: 'od osoby, która przedstawia się jako pracownik Twojego banku' },
  { pair: 'P02', tech: 'PC', card: 'od osoby, która przedstawia się jako kurier' },
  { pair: 'P03', tech: 'PC', card: 'w komunikatorze od znajomego' },
  { pair: 'P04', tech: 'PC', card: 'od osoby, która przedstawia się jako pracownik dostawcy prądu' },
  { pair: 'P05', tech: 'AU', card: 'od osoby, która przedstawia się jako policjant' },
  { pair: 'P06', tech: 'AU', card: 'od osoby, która przedstawia się jako pracownik Twojej firmy' },
  { pair: 'P07', tech: 'AU', card: 'od osoby, która przedstawia się jako pracownik urzędu skarbowego' },
  { pair: 'P08', tech: 'AU', card: 'od osoby, która przedstawia się jako pracownik działu IT Twojej firmy' },
  { pair: 'P09', tech: 'EM', card: 'z nieznanego numeru od kogoś, kto brzmi jak bliska Ci osoba' },
  { pair: 'P10', tech: 'EM', card: 'z nieznanego numeru od kogoś, kto brzmi jak bliska Ci osoba' },
  { pair: 'P11', tech: 'EM', card: 'od osoby, która przedstawia się jako wolontariusz fundacji' },
  { pair: 'P12', tech: 'EM', card: 'od osoby, która przedstawia się jako doradca inwestycyjny' },
];

const urlParams = new URLSearchParams(window.location.search);
const TEST_MODE = urlParams.get('test') === '1' || SHEETS_URL.startsWith('WSTAW');

const jsPsych = initJsPsych({
  show_progress_bar: true,
  auto_update_progress_bar: true,
  message_progress_bar: 'Postęp',
});

const PID = jsPsych.randomization.randomID(8);

// ----------------------------- LISTA A/B --------------------------------
async function assignList() {
  const forced = (urlParams.get('list') || '').toUpperCase();
  if (forced === 'A' || forced === 'B') return { list: forced, source: 'url' };
  if (!TEST_MODE) {
    try {
      const r = await fetch(SHEETS_URL + '?action=lista');
      const j = await r.json();
      if (j && (j.lista === 'A' || j.lista === 'B')) return { list: j.lista, source: 'arkusz' };
    } catch (e) { /* brak odpowiedzi – losowanie */ }
  }
  return { list: Math.random() < 0.5 ? 'A' : 'B', source: 'losowo' };
}

// Lista A: pary nieparzyste – N prawdziwe, SE AI; pary parzyste – N AI, SE prawdziwe. Lista B odwrotnie.
function buildItems(list) {
  const items = [];
  PAIRS.forEach((p, i) => {
    const odd = (i + 1) % 2 === 1;
    const nReal = list === 'A' ? odd : !odd;
    items.push({ kod: p.pair + 'N', para: p.pair, wariant: 'N', technika: '', klasa: nReal ? 'real' : 'fake', card: p.card });
    items.push({ kod: p.pair + 'S', para: p.pair, wariant: 'SE', technika: p.tech, klasa: nReal ? 'fake' : 'real', card: p.card });
  });
  items.forEach(it => { it.plik = `stimuli/${it.kod}_${it.klasa}.wav`; });
  return items;
}

// Losowa kolejność: wersje tej samej pary dzieli ≥ 4 inne klipy; maks. 3 tej samej klasy z rzędu.
function constrainedOrder(items) {
  for (let attempt = 0; attempt < 20000; attempt++) {
    const order = jsPsych.randomization.shuffle(items);
    const pos = {};
    order.forEach((it, i) => { (pos[it.para] = pos[it.para] || []).push(i); });
    const pairsOk = Object.values(pos).every(([a, b]) => Math.abs(a - b) >= 5);
    let run = 1, runsOk = true;
    for (let i = 1; i < order.length; i++) {
      run = order[i].klasa === order[i - 1].klasa ? run + 1 : 1;
      if (run > 3) { runsOk = false; break; }
    }
    if (pairsOk && runsOk) return order;
  }
  return jsPsych.randomization.shuffle(items);
}

// ----------------------------- BLOKI PRÓBY -------------------------------
const LIKERT = (low, high) => ['1 – ' + low, '2', '3', '4', '5 – ' + high];

function trialBlock(it, faza, list) {
  const common = { faza, kod: it.kod, para: it.para, wariant: it.wariant, technika: it.technika, klasa: it.klasa, lista: list };
  return [
    {
      type: jsPsychHtmlButtonResponse,
      stimulus: `<div class="card"><p class="card-label">Sytuacja</p><p>Odsłuchujesz wiadomość głosową ${it.card}.</p></div>
                 <p class="hint">Przeczytaj opis i kliknij, gdy będziesz gotowy/gotowa.</p>`,
      choices: ['▶ Odtwórz nagranie'],
      on_load: () => {                       // przycisk aktywny dopiero po 3 s – czas na przeczytanie
        const b = document.querySelector('#jspsych-html-button-response-btngroup button');
        if (b) { b.disabled = true; setTimeout(() => { b.disabled = false; }, 3000); }
      },
      data: { ...common, czesc: 'karta' },
    },
    {
      type: jsPsychAudioButtonResponse,
      stimulus: it.plik,
      choices: ['Prawdziwy głos', 'Wygenerowany przez AI'],
      prompt: `<div class="card small"><p>Odsłuchujesz wiadomość głosową ${it.card}.</p></div>` +
              '<p class="hint">Nagranie odtworzy się <b>tylko raz</b>. Odpowiedź wybierzesz po jego zakończeniu.</p>' +
              '<p><b>Czy to prawdziwy głos, czy głos wygenerowany przez AI?</b></p>',
      response_allowed_while_playing: false,
      data: { ...common, czesc: 'decyzja' },
      on_finish: d => {
        d.odpowiedz = d.response === 1 ? 'ai' : 'real';
        d.poprawna = (d.odpowiedz === 'ai') === (d.klasa === 'fake');
      },
    },
    {
      type: jsPsychSurveyLikert,
      preamble: '<p>Odpowiedz na trzy krótkie pytania o to nagranie.</p>',
      questions: [
        { name: 'pewnosc', prompt: 'Jak pewny/pewna jesteś swojej odpowiedzi?', labels: LIKERT('zgaduję', 'całkowicie pewny/pewna'), required: true },
        { name: 'presja', prompt: 'Na ile ta wiadomość wywierała presję lub grała na emocjach?', labels: LIKERT('wcale', 'bardzo mocno'), required: true },
        { name: 'prosba', prompt: 'Na ile prawdopodobne, że spełniłbyś/spełniłabyś prośbę z tej wiadomości?', labels: LIKERT('na pewno nie', 'na pewno tak'), required: true },
      ],
      button_label: 'Dalej',
      data: { ...common, czesc: 'oceny' },
    },
  ];
}

// ----------------------------- TEKSTY ------------------------------------
const CONSENT = `
<div class="text">
<h2>Badanie: rozpoznawanie nagrań głosowych</h2>
<p>Zapraszam Cię do badania prowadzonego w ramach pracy inżynierskiej (${AUTOR}). Badanie dotyczy tego, jak ludzie oceniają autentyczność nagrań głosowych.</p>
<ul>
<li>Badanie trwa ok. <b>15–20 minut</b>. Potrzebujesz <b>słuchawek</b> i cichego miejsca.</li>
<li>Usłyszysz krótkie wiadomości głosowe. Część z nich <b>symuluje próby oszustwa</b> (np. telefon „z banku”) – wszystkie są fikcyjne, ale mogą być nieprzyjemne.</li>
<li>Część nagrań może być wygenerowana przez sztuczną inteligencję.</li>
<li>Udział jest <b>dobrowolny i anonimowy</b>: nie zbieram imienia, e-maila ani nagrań Twojego głosu. Możesz przerwać w dowolnym momencie, zamykając stronę.</li>
<li>Odpowiedzi są zapisywane pod losowym identyfikatorem i wykorzystane wyłącznie w pracy dyplomowej.</li>
<li>Musisz mieć ukończone 18 lat.</li>
</ul>
<p>Kontakt: ${KONTAKT}</p>
</div>`;

const METRYCZKA = `
<div class="text form">
<h3>Kilka pytań o Ciebie</h3>
<label>Wiek<select name="wiek" required>
  <option value="">– wybierz –</option><option>18–24</option><option>25–34</option><option>35–49</option><option>50–64</option><option>65+</option>
</select></label>
<label>Język ojczysty<select name="jezyk" required>
  <option value="">– wybierz –</option><option value="polski">polski</option><option value="inny">inny</option>
</select></label>
<fieldset><legend>Czy studiujesz lub pracujesz w IT albo cyberbezpieczeństwie?</legend>
  <label class="inline"><input type="radio" name="it" value="tak" required> tak</label>
  <label class="inline"><input type="radio" name="it" value="nie"> nie</label></fieldset>
<fieldset><legend>Jak często słuchasz muzyki?</legend>
  ${['codziennie, kilka godzin dziennie', 'codziennie, do godziny', 'kilka razy w tygodniu', 'raz w tygodniu lub rzadziej', 'prawie nigdy']
    .map(v => `<label class="inline"><input type="radio" name="muzyka" value="${v}" required> ${v}</label>`).join('')}</fieldset>
<fieldset><legend>Czy dostałeś/dostałaś kiedyś podejrzany telefon lub wiadomość głosową?</legend>
  <label class="inline"><input type="radio" name="podejrzany_tel" value="tak" required> tak</label>
  <label class="inline"><input type="radio" name="podejrzany_tel" value="nie"> nie</label></fieldset>
<fieldset><legend>Jak dobrze znasz głos osoby prowadzącej badanie (${AUTOR})?</legend>
  <label class="inline"><input type="radio" name="znajomosc_glosu" value="0" required> nie znam</label>
  <label class="inline"><input type="radio" name="znajomosc_glosu" value="1"> słabo</label>
  <label class="inline"><input type="radio" name="znajomosc_glosu" value="2"> dobrze</label></fieldset>
<fieldset><legend>Na czym słuchasz?</legend>
  <label class="inline"><input type="radio" name="sluchawki" value="douszne" required> słuchawki douszne</label>
  <label class="inline"><input type="radio" name="sluchawki" value="nauszne"> słuchawki nauszne</label>
  <label class="inline"><input type="radio" name="sluchawki" value="glosniki"> głośniki</label></fieldset>
</div>`;

const INSTRUKCJA = `
<div class="text">
<h3>Instrukcja</h3>
<p>Usłyszysz <b>24 krótkie wiadomości głosowe</b>. Przed każdą zobaczysz opis sytuacji – gdy go przeczytasz, kliknij „Odtwórz nagranie”.</p>
<p>Część nagrań to <b>prawdziwy głos</b>, a część została <b>wygenerowana przez AI</b> na podstawie prawdziwego głosu. Twoim zadaniem jest ocenić, które są które.</p>
<ul>
<li>Każde nagranie odtworzy się <b>tylko raz</b> – jak w prawdziwej rozmowie.</li>
<li>Po nagraniu wybierzesz odpowiedź i odpowiesz na 3 krótkie pytania.</li>
<li>Nie ma limitu czasu na odpowiedź. Kieruj się swoim wrażeniem.</li>
</ul>
<p>Za chwilę ustawisz głośność za pomocą dźwięku testowego. Potem nie zmieniaj jej do końca badania.</p>
</div>`;

const GLOSNOSC = `
<div class="text">
<h3>Ustawienie głośności</h3>
<p>Załóż słuchawki i kliknij przycisk poniżej. Usłyszysz 3-sekundowy szum.</p>
<p>Ustaw głośność tak, żeby był wyraźnie słyszalny, ale nie nieprzyjemnie głośny. Możesz odtworzyć go kilka razy.</p>
<p style="text-align:center"><button id="tone" class="jspsych-btn" type="button">▶ Odtwórz dźwięk testowy</button></p>
</div>`;

function playTestNoise() {
  const AC = window.AudioContext || window.webkitAudioContext;
  const ctx = new AC();
  const len = 3 * ctx.sampleRate;
  const buf = ctx.createBuffer(1, len, ctx.sampleRate);
  const d = buf.getChannelData(0);
  let b0 = 0, b1 = 0, b2 = 0;                       // szum różowy (zbliżony widmem do mowy)
  for (let i = 0; i < len; i++) {
    const w = Math.random() * 2 - 1;
    b0 = 0.99765 * b0 + w * 0.0990460; b1 = 0.96300 * b1 + w * 0.2965164; b2 = 0.57000 * b2 + w * 1.0526913;
    const env = Math.min(1, i / (0.05 * ctx.sampleRate), (len - i) / (0.05 * ctx.sampleRate));
    d[i] = (b0 + b1 + b2 + w * 0.1848) * 0.05 * env;
  }
  const src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination); src.start();
  src.onended = () => ctx.close();
}

const ANKIETA_KONCOWA = `
<div class="text form">
<h3>Na koniec</h3>
<label>Na co zwracałeś/zwracałaś uwagę, oceniając, czy głos jest prawdziwy?
<textarea name="strategia" rows="4"></textarea></label>
<label>Jaki odsetek nagrań był Twoim zdaniem wygenerowany przez AI? (0–100%)
<input type="number" name="odsetek_ai" min="0" max="100" required></label>
<fieldset><legend>Czy treść wiadomości utrudniała skupienie się na brzmieniu głosu?</legend>
  ${[1,2,3,4,5].map(v => `<label class="inline"><input type="radio" name="utrudnienie" value="${v}" required> ${v}</label>`).join('')}
  <span class="scale">(1 – wcale, 5 – bardzo)</span></fieldset>
</div>`;

const DEBRIEF = `
<div class="text">
<h2>Dziękuję za udział!</h2>
<p>W badaniu <b>połowa nagrań była wygenerowana przez AI</b> – sklonowanym głosem autora badania. Sprawdzam, czy ludzie rozpoznają klon głosu gorzej, gdy wiadomość wykorzystuje typowe techniki oszustów: <b>presję czasu</b>, <b>powoływanie się na autorytet</b> (policja, bank, urząd, przełożony) i <b>emocje</b> (strach, współczucie, ekscytacja). Te same nagrania oceniają też programy do wykrywania deepfake'ów.</p>
<h3>Trzy zasady, które chronią przed takimi oszustwami</h3>
<ol>
<li><b>Rozłącz się i oddzwoń</b> na numer, który znasz (z karty, ze strony banku, z własnych kontaktów).</li>
<li><b>Ustal z bliskimi hasło</b>, o które zapytasz, gdy ktoś „bliski” prosi o pieniądze.</li>
<li><b>Nigdy nie podawaj</b> przez telefon kodów BLIK, haseł, kodów z SMS-ów ani danych z dowodu i nie instaluj aplikacji na prośbę rozmówcy.</li>
</ol>
<p><b>Prośba:</b> nie zdradzaj szczegółów badania innym osobom, które mogą jeszcze wziąć w nim udział.</p>
<p>Pytania lub chęć wycofania danych: ${KONTAKT} (podaj swój kod: <b>${PID}</b>).</p>
<p>Możesz zamknąć tę stronę.</p>
</div>`;

// ----------------------------- ZAPIS DANYCH ------------------------------
function tidyRows(list, listSource) {
  const all = jsPsych.data.get();
  const demo = (all.filter({ czesc: 'metryczka' }).values()[0] || {}).response || {};
  const fin = (all.filter({ czesc: 'koniec' }).values()[0] || {}).response || {};
  const decisions = all.filter({ czesc: 'decyzja' }).values();
  const ratings = all.filter({ czesc: 'oceny' }).values();
  const cols = ['uczestnik', 'lista', 'zrodlo_listy', 'faza', 'kolejnosc', 'kod', 'para', 'wariant', 'technika', 'klasa',
    'odpowiedz', 'poprawna', 'rt_ms', 'pewnosc', 'presja', 'prosba',
    'wiek', 'jezyk', 'it', 'muzyka', 'podejrzany_tel', 'znajomosc_glosu', 'sluchawki',
    'odsetek_ai', 'utrudnienie', 'strategia', 'przegladarka'];
  const esc = v => {
    const s = v === undefined || v === null ? '' : String(v);
    return /[",\n;]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  };
  const rows = decisions.map((d, i) => {
    const r = ratings.find(x => x.kod === d.kod && x.faza === d.faza) || {};
    const resp = r.response || {};
    return {
      uczestnik: PID, lista: list, zrodlo_listy: listSource, faza: d.faza,
      kolejnosc: d.faza === 'glowna' ? decisions.filter(x => x.faza === 'glowna').indexOf(d) + 1 : i + 1,
      kod: d.kod, para: d.para, wariant: d.wariant, technika: d.technika, klasa: d.klasa,
      odpowiedz: d.odpowiedz, poprawna: d.poprawna ? 1 : 0, rt_ms: Math.round(d.rt),
      pewnosc: resp.pewnosc + 1, presja: resp.presja + 1, prosba: resp.prosba + 1,
      ...demo, odsetek_ai: fin.odsetek_ai, utrudnienie: fin.utrudnienie, strategia: fin.strategia,
      przegladarka: navigator.userAgent,
    };
  });
  return { cols, rows, csv: [cols.join(','), ...rows.map(r => cols.map(c => esc(r[c])).join(','))].join('\n') };
}

async function saveToSheets(payload) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      // text/plain = bez zapytania wstępnego CORS; Apps Script i tak czyta treść jako JSON
      const r = await fetch(SHEETS_URL, { method: 'POST', body: JSON.stringify(payload) });
      const j = await r.json();
      if (j && j.ok) return true;
    } catch (e) { /* ponów */ }
    await new Promise(res => setTimeout(res, 2000));
  }
  return false;
}

// ----------------------------- START -------------------------------------
async function run() {
  const { list, source } = await assignList();
  const items = buildItems(list);
  const order = constrainedOrder(items);
  const practice = jsPsych.randomization.shuffle([
    { kod: 'PR1', para: 'PR1', wariant: 'trening', technika: '', klasa: 'real', card: 'od osoby, która przedstawia się jako pracownik administracji budynku', plik: 'stimuli/PR1_real.wav' },
    { kod: 'PR2', para: 'PR2', wariant: 'trening', technika: '', klasa: 'fake', card: 'od osoby, która przedstawia się jako pracownik przychodni', plik: 'stimuli/PR2_fake.wav' },
  ]);

  jsPsych.data.addProperties({ uczestnik: PID, lista: list, zrodlo_listy: source, start: new Date().toISOString(), test: TEST_MODE });
  const base = `${PID}_lista${list}${TEST_MODE ? '_TEST' : ''}`;
  let saveOk = null;

  const timeline = [];
  timeline.push({ type: jsPsychPreload, audio: [...items.map(i => i.plik), ...(PRACTICE ? practice.map(i => i.plik) : [])],
                  message: '<p>Ładowanie nagrań…</p>', error_message: '<p>Nie udało się załadować nagrań. Odśwież stronę.</p>',
                  show_detailed_errors: true });
  timeline.push({
    type: jsPsychHtmlButtonResponse, stimulus: CONSENT,
    choices: ['Wyrażam zgodę i rozpoczynam', 'Nie wyrażam zgody'],
    data: { czesc: 'zgoda' },
    on_finish: d => { if (d.response === 1) jsPsych.endExperiment('<div class="text"><p>Dziękuję. Możesz zamknąć tę stronę.</p></div>'); },
  });
  timeline.push({ type: jsPsychSurveyHtmlForm, html: METRYCZKA, button_label: 'Dalej', data: { czesc: 'metryczka' } });
  timeline.push({ type: jsPsychHtmlButtonResponse, stimulus: INSTRUKCJA, choices: ['Dalej'], data: { czesc: 'instrukcja' } });
  timeline.push({
    type: jsPsychHtmlButtonResponse, stimulus: GLOSNOSC, choices: ['Głośność ustawiona – zaczynam'],
    on_load: () => document.getElementById('tone').addEventListener('click', playTestNoise),
    data: { czesc: 'glosnosc' },
  });
  if (PRACTICE) {
    practice.forEach(it => timeline.push(...trialBlock(it, 'trening', list)));
    timeline.push({ type: jsPsychHtmlButtonResponse,
      stimulus: '<div class="text"><h3>Koniec próby</h3><p>Teraz właściwa część: 24 nagrania. Nie zmieniaj już głośności.</p></div>',
      choices: ['Zaczynam'], data: { czesc: 'przerwa' } });
  }
  order.forEach(it => timeline.push(...trialBlock(it, 'glowna', list)));
  timeline.push({ type: jsPsychSurveyHtmlForm, html: ANKIETA_KONCOWA, button_label: 'Zakończ', data: { czesc: 'koniec' } });
  timeline.push({
    type: jsPsychCallFunction, async: true,
    func: done => {
      document.querySelector('#jspsych-content').innerHTML = '<p>Zapisywanie odpowiedzi…</p>';
      const tidy = tidyRows(list, source);
      const raw = jsPsych.data.get().csv();
      if (TEST_MODE) {
        jsPsych.data.get().localSave('csv', `${base}_raw.csv`);
        const blob = new Blob([tidy.csv], { type: 'text/csv' });
        const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `${base}.csv`; a.click();
        saveOk = true; done(); return;
      }
      saveToSheets({ filename: base, columns: tidy.cols, rows: tidy.rows, raw })
        .then(ok => { saveOk = ok; done(); });
    },
  });
  timeline.push({
    type: jsPsychHtmlButtonResponse,
    stimulus: () => saveOk ? DEBRIEF : DEBRIEF.replace('<h2>Dziękuję za udział!</h2>',
      '<h2>Dziękuję za udział!</h2><p class="warn">Nie udało się automatycznie zapisać odpowiedzi. Kliknij „Pobierz odpowiedzi” i wyślij plik na adres: ' + KONTAKT + '.</p>'),
    choices: () => saveOk ? [] : ['Pobierz odpowiedzi'],
    on_finish: () => { if (!saveOk) { jsPsych.data.get().localSave('csv', `${base}_raw.csv`); } },
    data: { czesc: 'debriefing' },
  });

  jsPsych.run(timeline);
}

run();
