
var NF = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function rs(v) { return '₹' + NF.format(Math.round(v * 100) / 100); }
function num(v) { var x = parseFloat(String(v == null ? '' : v).replace(/,/g, '')); return isNaN(x) ? 0 : x; }
function fmtDate(iso) {
  if (!iso) return '[date]';
  var p = iso.split('-'); var m = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  return parseInt(p[2], 10) + ' ' + m[parseInt(p[1], 10) - 1] + ' ' + p[0];
}
var SNAP = { ja: '28 Nov 2026', nppa: '25 Nov 2026', dev: '20 Nov 2026' };
var STATES = ['Andhra Pradesh','Delhi','Gujarat','Karnataka','Kerala','Maharashtra','Tamil Nadu','Telangana','Uttar Pradesh','West Bengal'];
var C = {
  breach: { bg: '#FBE9E6', fg: '#A3261B', badge: 'Rule breach', dot: '#C2342A' },
  gap: { bg: '#FCF0D6', fg: '#7A4E00', badge: 'Missing detail', dot: '#C98A12' },
  pay: { bg: '#E3F0EC', fg: '#0B5246', badge: 'Pay less', dot: '#14806C' }
};
var BREACH_CAVEATS = [
  'A different brand, strength or pack size',
  'A price revised after our data was updated',
  'Taxes shown separately on the bill',
  'A reading mistake: compare with your photo'
];
function ja(name, code, packLabel, price, units) { return { name: name, code: code, packLabel: packLabel, price: price, units: units }; }
function med(o) { return Object.assign({ kind: 'med', gst: '5', low: [], batch: '', expiry: '', confirmed: false }, o); }

function makeBill(id) {
  if (id === 'hospital') return {
    id: 'hospital', sample: true, seller: 'hospital', sellerName: 'Sample Hospital', date: '2026-11-10', state: 'Maharashtra',
    admit: '2026-11-07', discharge: '2026-11-10', printedCount: 7, subtotal: 144237.00,
    lines: [
      { id: 'h1', kind: 'reg', raw: 'REGISTRATION CHARGES  07/11  1  500.00', desc: 'Registration charges', qty: '1', rate: '500.00', amount: '500.00', low: [] },
      { id: 'h2', kind: 'reg', raw: 'REGISTRATION CHARGES  08/11  1  500.00', desc: 'Registration charges', qty: '1', rate: '500.00', amount: '500.00', low: [] },
      { id: 'h3', kind: 'room', raw: 'ROOM RENT GENERAL WARD  4 DAYS  10,000.00', desc: 'Room rent, general ward', qty: '4', rate: '2500.00', amount: '10000.00', low: [] },
      { id: 'h4', kind: 'stent', raw: 'DES CORONARY STENT  1  46,000.00', desc: 'Drug-eluting coronary stent', qty: '1', rate: '46000.00', gst: '5', amount: '46000.00', low: [], parts: { Category: 'Drug-eluting', Brand: '', Manufacturer: '', Batch: '' } },
      { id: 'h5', kind: 'service', raw: 'PTCA PACKAGE  1  85,000.00', desc: 'Angioplasty (PTCA) package', qty: '1', rate: '85000.00', amount: '85000.00', low: [] },
      med({ id: 'h6', raw: "CLOPIVA 75 TAB 10'S  CL2203  10  52.00", desc: 'CLOPIVA 75 TAB', pack: '10', batch: 'CL2203', expiry: '06/28', qty: '10', rate: '5.20', mrp: '52.00', amount: '52.00',
        match: { status: 'exact', comp: 'Clopidogrel 75 mg tablet', tier: 'C', ja: ja('Clopidogrel 75 mg tablet', 'SMP-0561', '10 tablets', 6.50, 10) } }),
      med({ id: 'h7', raw: 'ENOXA 40MG INJ  EN0042  3  1,185.00', desc: 'ENOXA 40 MG INJ', pack: '1', batch: 'EN0042', expiry: '03/27', qty: '3', rate: '395.00', mrp: '395.00', amount: '1185.00',
        match: { status: 'exact', comp: 'Enoxaparin 40 mg injection', tier: 'A' } })
    ]
  };
  if (id === 'clean') return {
    id: 'clean', sample: true, seller: 'pharmacy', sellerName: 'Sample Medical Store', date: '2026-11-22', state: 'Tamil Nadu', printedCount: 3, subtotal: 310.00,
    lines: [
      med({ id: 'c1', raw: "AMLOVA 5 TAB 15'S  AM0911  30  90.00", desc: 'AMLOVA 5 TAB', pack: '15', batch: 'AM0911', expiry: '10/28', qty: '30', rate: '3.00', mrp: '45.00', amount: '90.00',
        match: { status: 'exact', comp: 'Amlodipine 5 mg tablet', tier: 'C', ja: ja('Amlodipine 5 mg tablet', 'SMP-0102', '10 tablets', 4.00, 10) } }),
      med({ id: 'c2', raw: "METFOR 500 TAB 10'S  MT4410  30  60.00", desc: 'METFOR 500 TAB', pack: '10', batch: 'MT4410', expiry: '07/28', qty: '30', rate: '2.00', mrp: '20.00', amount: '60.00',
        match: { status: 'exact', comp: 'Metformin 500 mg tablet', tier: 'C', ja: ja('Metformin 500 mg tablet', 'SMP-0405', '10 tablets', 6.00, 10) } }),
      med({ id: 'c3', raw: 'INSULA 30/70 VIAL  IN2207  1  160.00', desc: 'INSULA 30/70 VIAL', pack: '1', batch: 'IN2207', expiry: '04/27', qty: '1', rate: '160.00', mrp: '160.00', amount: '160.00',
        match: { status: 'exact', comp: 'Human insulin 30/70 injection', tier: 'A' } })
    ]
  };
  return {
    id: 'pharmacy', sample: id !== 'upload', seller: 'pharmacy', sellerName: id === 'upload' ? 'Your bill' : 'Sample Pharmacy', date: '2026-11-18', state: 'Karnataka', printedCount: 6, subtotal: 1124.60,
    lines: [
      med({ id: 'p1', raw: "METFOR-SR 500 TAB 10'S  MF2291  30  102.00", desc: 'METFOR-SR 500 TAB', pack: '10', batch: 'MF2291', expiry: '08/28', qty: '30', rate: '3.40', mrp: '34.00', amount: '102.00',
        match: { status: 'confirm', comp: 'Metformin 500 mg SR tablet', tier: 'B', ja: ja('Metformin SR 500 mg tablet', 'SMP-0412', '10 tablets', 9.50, 10) } }),
      med({ id: 'p2', raw: "TELMIKA 40 TAB 15'S  TK0817  30  524.00", desc: 'TELMIKA 40 TAB', pack: '15', batch: 'TK0817', expiry: '05/28', qty: '30', rate: '17.47', mrp: '248.00', amount: '524.00',
        match: { status: 'exact', comp: 'Telmisartan 40 mg tablet', tier: 'C', ja: ja('Telmisartan 40 mg tablet', 'SMP-1187', '10 tablets', 11.00, 10) } }),
      med({ id: 'p3', raw: "PANZO D CAP 15'S  PZ3302  15  210.00", desc: 'PANZO D CAP', pack: '15', batch: 'PZ3302', expiry: '11/27', qty: '15', rate: '14.00', mrp: '210.00', amount: '210.00',
        match: { status: 'choose', choice: null, salt: '', cands: [
          { id: 'a', label: 'PANZO 40', comp: 'Pantoprazole 40 mg tablet', tier: 'C', ja: null },
          { id: 'b', label: 'PANZO-D', comp: 'Pantoprazole 40 mg + Domperidone 30 mg SR capsule', tier: 'B', ja: ja('Pantoprazole 40 mg + Domperidone 30 mg SR capsule', 'SMP-2290', '10 capsules', 28.00, 10) }
        ] } }),
      med({ id: 'p4', raw: 'STATIVA 10 TAB LOOSE  ST5521  6  75.00', desc: 'STATIVA 10 TAB (loose)', pack: '15', batch: 'ST5521', expiry: '02/28', qty: '6', rate: '12.50', mrp: '147.00', amount: '75.00',
        match: { status: 'exact', comp: 'Atorvastatin 10 mg tablet', tier: 'C', ja: ja('Atorvastatin 10 mg tablet', 'SMP-0733', '10 tablets', 12.50, 10) } }),
      med({ id: 'p5', raw: "LEVOTHY 50MCG TAB 100'S  LV1094  0?/27  100  180.00", desc: 'LEVOTHY 50 MCG TAB', pack: '100', batch: 'LV1094', expiry: '0?/27', mfg: '2025-08', qty: '100', rate: '1.80', mrp: '180.00', amount: '180.00', low: ['expiry'],
        match: { status: 'exact', comp: 'Levothyroxine 50 mcg tablet', tier: 'A' } }),
      med({ id: 'p6', raw: "FEVRA 650 TAB 15'S  FV7710  15  36.60", desc: 'FEVRA 650 TAB', pack: '15', batch: 'FV7710', expiry: '09/28', qty: '15', rate: '2.24', mrp: '33.60', amount: '36.60', low: ['amount'],
        match: { status: 'exact', comp: 'Paracetamol 650 mg tablet', tier: 'C', ceilUnit: 2.04, ja: ja('Paracetamol 650 mg tablet', 'SMP-0019', '15 tablets', 15.00, 15) } })
    ]
  };
}

function resolve(l) {
  var m = l.match || { status: 'none' };
  if (m.status === 'exact' || m.status === 'confirm') return m;
  if (m.status === 'choose' && m.choice && m.choice !== 'none') {
    for (var i = 0; i < m.cands.length; i++) if (m.cands[i].id === m.choice) return m.cands[i];
  }
  return null;
}

function evaluate(bill) {
  var F = [], notes = [], notChecked = [], regs = [];
  var stay = 0;
  if (bill.admit && bill.discharge) stay = Math.round((new Date(bill.discharge) - new Date(bill.admit)) / 86400000);
  bill.lines.forEach(function (l, i) {
    var n = i + 1, where = 'Line ' + n;
    var qty = num(l.qty), amt = num(l.amount), gst = num(l.gst);
    var name = l.desc || 'this item';
    if (l.kind === 'reg') { regs.push({ n: n, l: l }); return; }
    if (l.kind === 'room') {
      if (stay && qty > stay) F.push({ cat: 'gap', rule: 'STAY-001', where: where, title: 'More room days than the stay',
        short: qty + ' days charged · ' + stay + '-day stay',
        body: 'Room rent is charged for ' + qty + ' days, but the bill shows admission on ' + fmtDate(bill.admit) + ' and discharge on ' + fmtDate(bill.discharge) + '.',
        amountKey: 'To ask about', amount: rs((qty - stay) * num(l.rate)), diff: 0,
        meta: [['Rule', 'STAY-001'], ['Basis', 'Arithmetic check'], ['Source', 'Dates on your bill']],
        caveats: ['Some hospitals count admission and discharge days separately', 'A day-care or ICU split on another page', 'A reading mistake'],
        ask: 'Line ' + n + ' (' + name + '): please explain how ' + qty + ' room days were counted for a stay from ' + fmtDate(bill.admit) + ' to ' + fmtDate(bill.discharge) + '.' });
      return;
    }
    if (l.kind === 'stent') {
      var allowed = 39186.03 * (1 + gst / 100);
      if (amt > allowed * 1.01 + 0.5) F.push({ cat: 'breach', rule: 'STENT-001', where: where, title: 'Stent above the NPPA ceiling',
        short: 'Charged ' + rs(amt) + ' · Cap ' + rs(allowed),
        body: 'Possible discrepancy: please check. We read this as ' + name + ', charged ' + rs(amt) + '. The ceiling for drug-eluting stents is ' + rs(39186.03) + ' excluding GST; with GST at ' + gst + '% as printed, ' + rs(allowed) + '.',
        amountKey: 'Difference', amount: rs(amt - allowed), diff: amt - allowed,
        meta: [['Rule', 'STENT-001'], ['Source', 'NPPA'], ['Notification', 'S.O. 1587(E)'], ['Effective from', '1 Apr 2026'], ['Data as of', SNAP.dev]],
        caveats: ['A bare-metal stent read as drug-eluting', 'GST charged at a different rate', 'Supplied before the current ceiling', 'A reading mistake'],
        ask: 'Line ' + n + ' (' + name + '): charged ' + rs(amt) + '. The NPPA ceiling under S.O. 1587(E) is ' + rs(39186.03) + ' plus GST, or ' + rs(allowed) + '. If confirmed, please refund the difference of ' + rs(amt - allowed) + '.' });
      var missing = Object.keys(l.parts || {}).filter(function (k) { return !l.parts[k]; });
      if (missing.length) F.push({ cat: 'gap', rule: 'STENT-002', where: where, title: 'Stent details not on the bill',
        short: 'Missing: ' + missing.join(', ').toLowerCase(),
        body: 'Bills should show the stent category, brand, manufacturer and batch. This one is missing the ' + missing.join(', ').toLowerCase() + '.',
        amountKey: 'Missing', amount: missing.length + ' of 4', diff: 0,
        meta: [['Rule', 'STENT-002'], ['Source', 'NPPA'], ['Notification', 'Notification of 12 Feb 2018'], ['Data as of', SNAP.dev]],
        caveats: ['The details may be on an implant sticker or annexure', 'A reading mistake'],
        ask: 'Line ' + n + ' (' + name + '): please provide the stent ' + missing.join(', ').toLowerCase() + ', as set out in the NPPA notification of 12 Feb 2018.' });
      return;
    }
    if (l.kind === 'service') { notChecked.push({ head: where + ' · ' + name, text: 'No binding price rule for procedure charges.' }); return; }

    var m = resolve(l);
    if (!m) { notChecked.push({ head: where + ' · ' + name, text: 'Not matched, so no price claim.' }); return; }
    var pack = num(l.pack) || 1, mrp = num(l.mrp);
    var unitPaid = qty ? amt / qty : 0;
    if (mrp > 0 && qty > 0) {
      var allowedM = mrp / pack * qty;
      if (amt > allowedM * 1.01 + 0.5) {
        var loose = qty < pack;
        F.push({ cat: 'breach', rule: loose ? 'MRP-002' : 'MRP-001', where: where,
          title: loose ? 'Loose tablets above MRP' : 'Charged above printed MRP',
          short: 'Charged ' + rs(amt) + ' · MRP allows ' + rs(allowedM),
          body: 'Possible discrepancy: please check. We read this as ' + name + ', ' + qty + ' units, charged ' + rs(amt) + '. At the printed MRP of ' + rs(mrp) + ' per ' + pack + ', ' + qty + ' units come to ' + rs(allowedM) + '.',
          amountKey: 'Difference', amount: rs(amt - allowedM), diff: amt - allowedM,
          meta: [['Rule', loose ? 'MRP-002' : 'MRP-001'], ['Source', 'Printed MRP on the pack'], ['Basis', 'DPCO 2013, para 26'], ['Effective from', '15 May 2013']],
          caveats: BREACH_CAVEATS,
          ask: 'Line ' + n + ' (' + name + '): charged ' + rs(amt) + ' for ' + qty + ' units. At the printed MRP of ' + rs(mrp) + ' per ' + pack + ', the amount would be ' + rs(allowedM) + ' (DPCO 2013, para 26). If confirmed, please refund the difference of ' + rs(amt - allowedM) + '.' });
      }
    }
    if (m.ceilUnit && qty > 0) {
      var allowedC = m.ceilUnit * (1 + gst / 100) * qty;
      if (amt > allowedC * 1.01 + 0.5) F.push({ cat: 'breach', rule: 'CEIL-001', where: where, title: 'Above the government ceiling price',
        short: 'Charged ' + rs(amt) + ' · Ceiling ' + rs(allowedC),
        body: 'Possible discrepancy: please check. ' + m.comp + ' has an NPPA ceiling of ' + rs(m.ceilUnit) + ' per tablet, plus GST at ' + gst + '%. For ' + qty + ' tablets that is ' + rs(allowedC) + '.',
        amountKey: 'Difference', amount: rs(amt - allowedC), diff: amt - allowedC,
        meta: [['Rule', 'CEIL-001'], ['Source', 'NPPA ceiling list'], ['Notification', 'S.O. 1575(E)'], ['Effective from', '1 Apr 2026'], ['Data as of', SNAP.nppa]],
        caveats: BREACH_CAVEATS.concat(['The pack may predate the ceiling']),
        ask: 'Line ' + n + ' (' + name + '): charged ' + rs(amt) + '. The NPPA ceiling under S.O. 1575(E) works out to ' + rs(allowedC) + ' including GST. If confirmed, please refund the difference of ' + rs(amt - allowedC) + '.' });
    }
    if (m.tier === 'A') {
      notes.push({ head: where + ' · ' + name, text: 'No alternatives suggested. Keep using exactly what your doctor prescribed. If cost is a concern, ask your doctor.' });
    } else if (m.ja && qty > 0) {
      var jaUnit = m.ja.price / m.ja.units, save = (unitPaid - jaUnit) * qty;
      if (save > 0.5) {
        var cav = ['Ask your doctor whether a generic suits you, and to write the generic name.',
          'Do not change a medicine you are stable on without medical advice. Never take the old and new together.',
          'Kendra stock is not guaranteed.'];
        if (m.tier === 'B') cav.unshift('Modified-release or combination product: confirm the exact match with your pharmacist.');
        F.push({ cat: 'pay', rule: 'JA-001', where: where, title: name,
          short: rs(unitPaid) + ' → ' + rs(jaUnit) + ' per unit at Jan Aushadhi',
          body: 'Same composition and strength: ' + m.ja.name + ' (code ' + m.ja.code + '), ' + rs(m.ja.price) + ' for ' + m.ja.packLabel + ' as of ' + SNAP.ja + '. Discuss with your doctor before switching.',
          amountKey: 'Save about', amount: rs(save), diff: 0, save: save,
          meta: [['You paid', rs(unitPaid) + ' per unit'], ['Jan Aushadhi', rs(jaUnit) + ' per unit'], ['Drug code', m.ja.code], ['Source', 'PMBI product list'], ['List date', SNAP.ja]],
          caveats: cav });
      }
    }
    if (l.mfg && l.mfg < '2025-09') notes.push({ head: where + ' · older MRP', text: 'Made before 22 Sep 2025; the printed MRP may predate the GST cut.' });
    if (bill.state === 'Karnataka') {
      var miss = [];
      if (!l.batch) miss.push('batch'); if (!l.expiry) miss.push('expiry'); if (!mrp) miss.push('MRP');
      if (miss.length) F.push({ cat: 'gap', rule: 'KA-001', where: where, title: 'Medicine details missing',
        short: 'No ' + miss.join(', ') + ' for ' + name,
        body: 'In Karnataka, medicine lines should show batch, expiry, MRP and price charged.',
        amountKey: 'Missing', amount: String(miss.length), diff: 0,
        meta: [['Rule', 'KA-001'], ['Source', 'Karnataka circular'], ['Effective from', '1 Oct 2026']],
        caveats: ['Details may be on another page', 'A reading mistake'],
        ask: 'Line ' + n + ' (' + name + '): please provide the ' + miss.join(', ') + ' for this item.' });
    }
  });
  if (regs.length > 1) {
    F.push({ cat: 'gap', rule: 'DUP-001', where: 'Lines ' + regs.map(function (r) { return r.n; }).join(', '), title: 'Registration charged twice',
      short: regs.length + ' times at ' + rs(num(regs[0].l.amount)),
      body: 'Registration is usually a once-per-stay charge.',
      amountKey: 'To ask about', amount: rs(regs.slice(1).reduce(function (s, r) { return s + num(r.l.amount); }, 0)), diff: 0,
      meta: [['Rule', 'DUP-001'], ['Basis', 'Arithmetic check'], ['Source', 'Your bill']],
      caveats: ['A re-admission in the same bill period', 'A separate department registration', 'A reading mistake'],
      ask: 'Lines ' + regs.map(function (r) { return r.n; }).join(' and ') + ': registration appears ' + regs.length + ' times. Please explain why, or remove the repeat charge.' });
  } else if (regs.length === 1) {
    notChecked.push({ head: 'Line ' + regs[0].n + ' · ' + regs[0].l.desc, text: 'No binding price rule.' });
  }
  var sum = bill.lines.reduce(function (s, l) { return s + num(l.amount); }, 0);
  if (Math.abs(sum - bill.subtotal) > 1) F.push({ cat: 'gap', rule: 'ARITH-001', where: 'Whole bill', title: "Totals don't add up",
    short: 'Lines ' + rs(sum) + ' · Subtotal ' + rs(bill.subtotal),
    body: 'The line amounts and the printed subtotal differ.',
    amountKey: 'Gap', amount: rs(Math.abs(bill.subtotal - sum)), diff: 0,
    meta: [['Rule', 'ARITH-001'], ['Basis', 'Arithmetic check'], ['Source', 'Your bill']],
    caveats: ['A line on another page', 'A line you removed during review', 'A reading mistake'],
    ask: 'The line items add up to ' + rs(sum) + ', but the subtotal shows ' + rs(bill.subtotal) + '. Please provide an itemised reconciliation.' });
  var order = { breach: 0, gap: 1, pay: 2 };
  F.sort(function (a, b) { return order[a.cat] - order[b.cat]; });
  return { F: F, notes: notes, notChecked: notChecked, sum: sum };
}

function buildLetter(bill, ev) {
  var br = ev.F.filter(function (f) { return f.cat === 'breach'; });
  var gp = ev.F.filter(function (f) { return f.cat === 'gap'; });
  if (!br.length && !gp.length) return '';
  var t = [];
  t.push('To,\nThe Billing Desk\n' + bill.sellerName + '\n');
  t.push('Subject: Request for clarification of bill dated ' + fmtDate(bill.date) + '\n');
  t.push('Dear Sir or Madam,\n');
  t.push('I am writing to ask for clarification of the following item(s) on the above bill. I may have misunderstood the bill, so I would be grateful for an itemised explanation. If an error is confirmed, please issue a corrected bill and refund the difference.\n');
  if (br.length) {
    var tot = br.reduce(function (s, f) { return s + f.diff; }, 0);
    t.push('A. Items that appear to be above a binding price rule');
    br.forEach(function (f, i) { t.push((i + 1) + '. ' + f.ask); });
    t.push('If these are confirmed, I request a corrected bill and a refund of ' + rs(tot) + ' in total.\n');
  }
  if (gp.length) {
    t.push((br.length ? 'B' : 'A') + '. Details and documents requested');
    gp.forEach(function (f, i) { t.push((i + 1) + '. ' + f.ask); });
    t.push('');
  }
  t.push('I would be grateful for a written reply within 7 days.\n');
  t.push('Yours faithfully,\n[YOUR NAME]\n[DATE]');
  return t.join('\n');
}

var SCREENS = ['landing','consent','capture','samples','review','analysing','findings','letter','kendra','sources'];
var STEP = { consent: [1, 'Step 1 of 4 · Privacy'], capture: [2, 'Step 2 of 4 · Photo'], review: [3, 'Step 3 of 4 · Check lines'], analysing: [4, 'Step 4 of 4 · Report'], findings: [4, 'Step 4 of 4 · Report'] };
var TITLES = { landing: 'MediFair', consent: 'Check my bill', capture: 'Check my bill', samples: 'Samples', review: 'Check my bill', analysing: 'Check my bill', findings: 'Your report', letter: 'Letter', kendra: 'Kendra finder', sources: 'Data sources' };

class Component extends React.Component {
  constructor(props) {
    super(props);
    var start = props.start || 'landing';
    var st = { screen: start, prev: 'landing', consent: false, noticeOpen: false, captured: false, redact: {}, bill: null, from: 'samples',
      tab: 'all', open: {}, edit: {}, detailsOpen: false, moreOpen: false, routeOpen: false, letter: '', pin: '', kendras: null, pinError: false,
      toast: '', confirmClear: false, prog: 0, progLabel: '', uploading: false };
    if (start === 'capture') { st.consent = true; st.captured = true; st.redact = { name: true }; }
    if (start === 'review' || start === 'findings' || start === 'letter') {
      var b = makeBill('pharmacy');
      if (start !== 'review') {
        b.lines.forEach(function (l) { l.confirmed = true; });
        b.lines[2].match.choice = 'b';
        b.lines[5].amount = '33.60';
      } else { b.lines[0].confirmed = true; b.lines[1].confirmed = true; }
      st.bill = b;
      if (start === 'findings') st.open = { 0: true };
      if (start === 'letter') st.letter = buildLetter(b, evaluate(b));
    }
    if (start === 'kendra') { st.pin = ''; }
    this.state = st;
    this.setClearDialog = (element) => { this.clearDialog = element; };
  }
  componentDidMount() {
    this.navIndex = 0;
    this.navStates = [this.state];
    history.replaceState({mediFair: true, index: 0}, '', location.href);
    this.onPopState = (event) => {
      var index = event.state?.mediFair ? event.state.index : -1;
      if (index >= 0 && this.navStates[index]) {
        this.navIndex = index;
        this.setState(this.navStates[index]);
        if (this.scroller) this.scroller.scrollTop = 0;
      }
    };
    window.addEventListener('popstate', this.onPopState);
  }
  componentDidUpdate(_previousProps, previousState) {
    var screenChanged = previousState.screen !== this.state.screen;
    if (!previousState.confirmClear && this.state.confirmClear) {
      this.clearDialog.showModal();
      this.clearDialog.querySelector('[data-clear-cancel]').focus();
    }
    if (previousState.confirmClear && !this.state.confirmClear) {
      if (this.clearDialog?.open) this.clearDialog.close();
      if (!screenChanged && this.clearTrigger?.isConnected) this.clearTrigger.focus();
      this.clearTrigger = null;
    }
    if (screenChanged) {
      var heading = document.querySelector('#app h1, #app h2');
      if (heading) {
        heading.tabIndex = -1;
        heading.focus({preventScroll: true});
      }
    }
  }
  componentWillUnmount() { clearInterval(this.timer); clearTimeout(this.toastT); window.removeEventListener('popstate', this.onPopState); }
  go(screen, extra) {
    var s = Object.assign({ screen: screen }, extra || {});
    if (screen === 'kendra' || screen === 'sources') s.prev = this.state.screen;
    this.navStates[this.navIndex] = this.state;
    this.navStates = this.navStates.slice(0, this.navIndex + 1);
    this.navStates.push(Object.assign({}, this.state, s));
    this.navIndex += 1;
    var url = new URL(location.href);
    if (screen === 'landing') url.searchParams.delete('screen');
    else url.searchParams.set('screen', screen);
    history.pushState({mediFair: true, index: this.navIndex}, '', url);
    this.setState(s);
    if (this.scroller) this.scroller.scrollTop = 0;
  }
  flash(msg) {
    clearTimeout(this.toastT);
    this.setState({ toast: msg });
    var self = this; this.toastT = setTimeout(function () { self.setState({ toast: '' }); }, 2600);
  }
  runProgress(labels, done) {
    var self = this; clearInterval(this.timer);
    this.setState({ prog: 0, progLabel: labels[0] });
    this.timer = setInterval(function () {
      var p = Math.min(100, self.state.prog + 7);
      var label = labels[Math.min(labels.length - 1, Math.floor(p / (100 / labels.length)))];
      self.setState({ prog: p, progLabel: label });
      if (p >= 100) { clearInterval(self.timer); done(); }
    }, 80);
  }
  updLine(id, patch, keepConfirm) {
    var b = this.state.bill;
    var lines = b.lines.map(function (l) { return l.id === id ? Object.assign({}, l, patch, keepConfirm ? {} : { confirmed: false }) : l; });
    this.setState({ bill: Object.assign({}, b, { lines: lines }) });
  }
  setMatch(l, patch) { this.updLine(l.id, { match: Object.assign({}, l.match, patch) }); }
  loadBill(id) {
    this.go('review', { bill: makeBill(id), from: id === 'upload' ? 'capture' : 'samples', tab: 'all', open: {}, edit: {}, letter: '', detailsOpen: false, moreOpen: false });
  }

  navigateBack(fallback) {
    if (this.navIndex > 0) history.back();
    else this.go(fallback || 'landing');
  }
  render() { if (this.state.screen === 'capture') return React.createElement(BillCapture, {onBack: () => this.navigateBack('landing')}); return renderScreen(this.renderVals()); }

  renderVals() {
    var self = this, S = this.state, scr = S.screen;
    var s = {}; SCREENS.forEach(function (k) { s[k] = scr === k; });
    var bill = S.bill;
    var step = STEP[scr];
    var v = {
      s: s, canBack: scr !== 'landing' && scr !== 'analysing', hasBill: !!bill && scr !== 'landing', showLang: scr === 'landing',
      headerTitle: TITLES[scr] || 'MediFair',
      showSteps: !!step, stepLabel: step ? step[1] : '',
      steps: [1, 2, 3, 4].map(function (i) { return { bg: step && i <= step[0] ? '#0E5E50' : '#DCE0DA' }; }),
      setScroller: function (el) { self.scroller = el; },
      showBar: ['landing','consent','capture','review','findings','letter'].indexOf(scr) >= 0 && !(scr === 'capture' && !S.captured),
      hasToast: !!S.toast, toast: S.toast,
      prog: S.prog, progLabel: S.progLabel,
      langNote: function () { self.flash('Hindi and Kannada coming after native-speaker review.'); },
      back: function () {
        var map = { consent: 'landing', capture: 'consent', samples: 'landing', review: S.from, findings: 'review', letter: 'findings', kendra: S.prev, sources: S.prev };
        self.navigateBack(map[scr] || 'landing');
      },
      setClearDialog: self.setClearDialog,
      askClear: function (event) { self.clearTrigger = event.currentTarget; self.setState({ confirmClear: true }); },
      cancelClear: function (event) { event.preventDefault(); self.setState({ confirmClear: false }); },
      trapClearFocus: function (event) {
        if (event.key !== 'Tab') return;
        var buttons = event.currentTarget.querySelectorAll('button');
        var first = buttons[0], last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      },
      doClear: function () {
        clearInterval(self.timer);
        self.go('landing', { bill: null, letter: '', open: {}, edit: {}, tab: 'all', captured: false, redact: {}, consent: false, confirmClear: false, uploading: false });
        self.navStates = self.navStates.map(function (state) { return Object.assign({}, state, { bill: null, letter: '', edit: {}, open: {}, consent: false, confirmClear: false }); });
        self.flash('Bill cleared from this phone.');
      },
      goConsent: function () { self.go('consent'); },
      goSamples: function () { self.go('samples'); },
      goCapture: function () { if (S.consent) self.go('capture'); },
      goKendra: function () { self.go('kendra'); },
      goSources: function () { self.go('sources'); },
      goLetter: function () { self.go('letter', { letter: S.letter || buildLetter(S.bill, evaluate(S.bill)) }); },
      consent: S.consent, noConsent: !S.consent,
      consentBorder: S.consent ? '#0E5E50' : '#DCE0DA',
      consentBtnBg: S.consent ? '#0E5E50' : '#DCE0DA', consentBtnFg: S.consent ? '#FFFFFF' : '#56625D',
      consentBtnLabel: S.consent ? 'Continue' : 'Tick the box to continue',
      toggleConsent: function () { self.setState({ consent: !S.consent }); },
      noticeOpen: S.noticeOpen, noticeLabel: S.noticeOpen ? 'Hide full notice' : 'Read full notice',
      toggleNotice: function () { self.setState({ noticeOpen: !S.noticeOpen }); },
      captured: S.captured, notCaptured: !S.captured,
      capture: function () { self.setState({ captured: true }); },
      recapture: function () { self.setState({ captured: false, redact: {} }); },
      redactAll: function () { self.setState({ redact: { name: true, phone: true, doctor: true, id: true } }); },
      uploading: S.uploading, canUpload: S.captured && !S.uploading,
      upload: function () {
        self.setState({ uploading: true });
        self.runProgress(['Uploading…', 'Reading the bill…', 'Checking sums…'], function () {
          self.setState({ uploading: false }); self.loadBill('upload');
        });
      }
    };
    var rows = [
      { key: 'name', text: 'PATIENT: RAMESH K, 62 M', label: 'patient name' },
      { key: 'phone', text: 'PH: 98450 1XXXX', label: 'phone number' },
      { key: 'id', text: 'UHID: KA-22-771093', label: 'hospital ID' },
      { key: 'doctor', text: 'DR. S. NAIK', label: "doctor's name" }
    ];
    v.redactRows = rows.map(function (r) {
      var on = !!S.redact[r.key];
      return { text: r.text, on: on, off: !on, dash: on ? '#111111' : '#D59A2A', bg: on ? 'transparent' : '#FFF6E3', aria: (on ? 'Show ' : 'Hide ') + r.label,
        toggle: function () { var o = Object.assign({}, S.redact); o[r.key] = !on; self.setState({ redact: o }); } };
    });
    var hidden = rows.filter(function (r) { return S.redact[r.key]; }).length;
    v.allHidden = hidden === rows.length; v.patientVisible = !v.allHidden;
    v.hiddenLabel = v.allHidden ? 'All personal details hidden' : hidden + ' of ' + rows.length + ' hidden';
    v.hiddenFg = v.allHidden ? '#0B5246' : '#7A4E00';
    v.uploadLabel = v.allHidden ? 'Upload' : 'Upload anyway';

    v.sampleCards = [
      { id: 'pharmacy', title: 'Pharmacy bill', sub: 'Price issues and savings', bg: '#FBE9E6', fg: '#A3261B', isHosp: false, isPharm: true },
      { id: 'hospital', title: 'Hospital bill', sub: 'Stent, duplicate charges', bg: '#FCF0D6', fg: '#7A4E00', isHosp: true, isPharm: false },
      { id: 'clean', title: 'Clean bill', sub: 'All fine, but you can pay less', bg: '#E3F0EC', fg: '#0B5246', isHosp: false, isPharm: true }
    ].map(function (c) { return Object.assign(c, { open: function () { self.loadBill(c.id); } }); });

    v.pin = S.pin; v.pinError = S.pinError; v.officialPin = S.officialPin || '';
    v.hasOfficialPin = !!v.officialPin;
    v.pinDescription = v.pinError ? 'mf-pin-error' : undefined;
    v.pinAnnouncement = v.hasOfficialPin
      ? 'PIN ' + v.officialPin.split('').join(' ') + ' ready. Open the official PMBI locator to find stores.' : '';
    v.setPin = function (e) {
      var pin = e.target.value.replace(/\D/g, '').slice(0, 6);
      self.setState({ pin: pin, pinError: false, officialPin: pin === S.pin ? S.officialPin : '' });
    };
    v.searchPin = function (e) {
      e.preventDefault();
      if (!/^\d{6}$/.test(S.pin)) {
        self.setState({ pinError: true, officialPin: '' });
        e.currentTarget.elements.namedItem('pin').focus();
        return;
      }
      self.setState({ pinError: false, officialPin: S.pin });
    };
    var demo = ['Sample only', '#7A4E00', '#C98A12'];
    var pending = ['Not integrated', '#56625D', '#9AA39E'];
    var service = ['OCR service', '#0B5246', '#14806C'];
    var link = ['Official link', '#0B5246', '#14806C'];
    v.sources = [
      { name: 'Sample bills and reference prices', from: 'Fictional MediFair fixtures', snap: 'Not for real bill findings', st: demo },
      { name: 'Uploaded bill text', from: 'Groq and OCR.space', snap: 'Photo sent only after redaction and consent', st: service },
      { name: 'Kendra listings', from: 'PMBI locator opens separately', snap: 'Store records are not imported', st: link },
      { name: 'Jan Aushadhi product prices', from: 'PMBI', snap: 'No verified snapshot in MediFair', st: pending },
      { name: 'Ceiling prices and device caps', from: 'NPPA', snap: 'No verified snapshot in MediFair', st: pending },
      { name: 'Brand matching and clinical tiers', from: 'Pending review', snap: 'Not available for uploaded bills', st: pending }
    ].map(function (d) { return Object.assign(d, { status: d.st[0], fg: d.st[1], dot: d.st[2] }); });

    v.states = STATES;
    if (!bill) return v;

    // ---------- review ----------
    v.bill = bill; v.isSample = !!bill.sample;
    v.billMeta = (bill.seller === 'hospital' ? 'Hospital' : 'Pharmacy') + ' · ' + fmtDate(bill.date) + ' · ' + bill.state;
    v.detailsOpen = S.detailsOpen; v.detailsLabel = S.detailsOpen ? 'Done' : 'Edit';
    v.toggleDetails = function () { self.setState({ detailsOpen: !S.detailsOpen }); };
    v.isPharmacy = bill.seller === 'pharmacy'; v.isHospital = bill.seller === 'hospital';
    v.pharmBg = v.isPharmacy ? '#FFFFFF' : 'transparent'; v.hospBg = v.isHospital ? '#FFFFFF' : 'transparent';
    var setBill = function (patch) { self.setState({ bill: Object.assign({}, S.bill, patch) }); };
    v.setPharmacy = function () { setBill({ seller: 'pharmacy' }); };
    v.setHospital = function () { setBill({ seller: 'hospital' }); };
    v.setDate = function (e) { setBill({ date: e.target.value }); };
    v.setBillState = function (e) { setBill({ state: e.target.value }); };

    var confirmed = 0;
    v.lines = bill.lines.map(function (l, i) {
      var qty = num(l.qty), rate = num(l.rate), amt = num(l.amount);
      var arithFail = l.qty !== '' && l.rate !== '' && l.amount !== '' && Math.abs(qty * rate - amt) > 1;
      if (l.confirmed) confirmed++;
      var low = l.low || [];
      var m = l.match || { status: l.kind === 'med' ? 'none' : 'na' };
      var lowExpiry = low.indexOf('expiry') >= 0 && !l.expiryTouched;
      var choosing = m.status === 'choose' && !m.choice;
      var amber = 'border: 2px solid #C98A12', plain = 'border: 1px solid #C9CFC8';
      var issue = '', issueBg = '#FCF0D6', issueFg = '#6B4400';
      if (arithFail) { issue = qty + ' × ' + rs(rate) + ' = ' + rs(qty * rate) + ', not ' + rs(amt) + '. Fix the amount.'; issueBg = '#FBE9E6'; issueFg = '#8A1F16'; }
      else if (choosing) issue = 'Two medicines share this name. Which is on your strip?';
      else if (lowExpiry) issue = 'Expiry was hard to read. Check it.';
      else if (m.status === 'none' && l.kind === 'med') { issue = 'Not matched. We won’t check its price.'; issueBg = '#ECEEEA'; issueFg = '#3D4A45'; }
      else if (l.kind === 'stent' && l.parts && !l.parts.Brand) issue = 'Brand, maker and batch not printed.';
      var editOpen = !!S.edit[l.id];
      return {
        id: l.id, n: i + 1, raw: l.raw, desc: l.desc || 'New line', qty: l.qty, rate: l.rate, mrp: l.mrp, amount: l.amount, batch: l.batch, expiry: l.expiry, pack: l.pack || '1',
        calc: (l.qty || '?') + (l.kind === 'room' ? ' days' : '') + ' × ' + rs(rate) + ' = ' + rs(amt),
        isMed: l.kind === 'med', isStent: l.kind === 'stent',
        qtyLabel: l.kind === 'room' ? 'Days' : 'Qty',
        confirmed: !!l.confirmed, confirmAria: (l.confirmed ? 'Unconfirm line ' : 'Confirm line ') + (i + 1),
        cardBorder: l.confirmed ? '1px solid #9CC7BB' : (arithFail ? '2px solid #E0A39C' : '1px solid #DCE0DA'),
        tickBg: l.confirmed ? '#0E5E50' : '#FFFFFF', tickFg: l.confirmed ? '#FFFFFF' : '#9AA39E', tickBorder: l.confirmed ? '#0E5E50' : '#C9CFC8',
        hasIssue: !!issue && !l.confirmed, issue: issue, issueBg: issueBg, issueFg: issueFg,
        amountBorder: arithFail ? amber : plain, expiryBorder: lowExpiry ? amber : plain,
        matchOk: m.status === 'exact' || m.status === 'confirm', comp: m.comp,
        matchChoose: m.status === 'choose',
        noneOn: m.choice === 'none', noneBorder: m.choice === 'none' ? '#0E5E50' : '#DCE0DA',
        pickNone: function () { self.setMatch(l, { choice: 'none' }); },
        cands: (m.cands || []).map(function (c) { var on = m.choice === c.id; return { label: c.label, comp: c.comp, on: on, border: on ? '#0E5E50' : '#DCE0DA', pick: function () { self.setMatch(l, { choice: c.id }); } }; }),
        parts: l.parts ? Object.keys(l.parts).map(function (k) { return { k: k, v: l.parts[k] || 'Not printed', fg: l.parts[k] ? '#15201C' : '#A3261B' }; }) : [],
        editOpen: editOpen, editLabel: editOpen ? 'Done editing' : (arithFail || lowExpiry ? 'Fix' : 'Edit'),
        toggleEdit: function () { var o = Object.assign({}, S.edit); o[l.id] = !editOpen; self.setState({ edit: o }); },
        toggle: function () { self.updLine(l.id, { confirmed: !l.confirmed }, true); },
        del: function () { self.setState({ bill: Object.assign({}, S.bill, { lines: S.bill.lines.filter(function (x) { return x.id !== l.id; }) }) }); self.flash('Line removed.'); },
        setDesc: function (e) { self.updLine(l.id, { desc: e.target.value }); },
        setQty: function (e) { self.updLine(l.id, { qty: e.target.value }); },
        setRate: function (e) { self.updLine(l.id, { rate: e.target.value }); },
        setMrp: function (e) { self.updLine(l.id, { mrp: e.target.value }); },
        setAmount: function (e) { self.updLine(l.id, { amount: e.target.value }); },
        setBatch: function (e) { self.updLine(l.id, { batch: e.target.value }); },
        setExpiry: function (e) { self.updLine(l.id, { expiry: e.target.value, expiryTouched: true }); }
      };
    });
    v.addLine = function () {
      var id = 'n' + Date.now();
      var nl = med({ id: id, raw: 'Added by you', desc: '', pack: '1', qty: '', rate: '', mrp: '', amount: '', match: { status: 'none' } });
      var o = Object.assign({}, S.edit); o[id] = true;
      self.setState({ bill: Object.assign({}, S.bill, { lines: S.bill.lines.concat([nl]) }), edit: o });
    };
    var lineCount = bill.lines.length;
    var sum = bill.lines.reduce(function (a, l) { return a + num(l.amount); }, 0);
    v.totalsOff = Math.abs(sum - bill.subtotal) > 1;
    v.totalsMsg = 'Lines add up to ' + rs(sum) + ', but the bill says ' + rs(bill.subtotal) + '.';
    var all = lineCount > 0 && confirmed === lineCount;
    v.notAllConfirmed = !all;
    v.checkBtnBg = all ? '#0E5E50' : '#DCE0DA'; v.checkBtnFg = all ? '#FFFFFF' : '#56625D';
    v.checkLabel = all ? 'Check prices' : confirmed + ' of ' + lineCount + ' lines ticked';
    v.analyse = function () {
      if (!all) return;
      self.go('analysing', { letter: '', open: {}, tab: 'all', moreOpen: false });
      self.runProgress(['Matching medicines…', 'Checking price rules…', 'Finding cheaper options…'], function () { self.go('findings'); });
    };

    // ---------- findings ----------
    var ev = evaluate(bill);
    var nb = ev.F.filter(function (f) { return f.cat === 'breach'; });
    var ng = ev.F.filter(function (f) { return f.cat === 'gap'; });
    var np = ev.F.filter(function (f) { return f.cat === 'pay'; });
    v.saveTotal = rs(np.reduce(function (a, f) { return a + f.save; }, 0));
    v.queryTotal = rs(nb.reduce(function (a, f) { return a + f.diff; }, 0));
    v.billLine = bill.sellerName + ' · ' + fmtDate(bill.date) + ' · ' + lineCount + ' lines checked';
    var tabsDef = [['all', 'All', ev.F.length, '#15201C'], ['breach', 'Breach', nb.length, C.breach.dot], ['gap', 'Missing', ng.length, C.gap.dot], ['pay', 'Pay less', np.length, C.pay.dot]];
    v.tabs = tabsDef.map(function (t) {
      var on = S.tab === t[0];
      return { label: t[1], count: t[2], on: on, bg: on ? '#15201C' : '#FFFFFF', fg: on ? '#FFFFFF' : '#15201C', border: on ? '#15201C' : '#DCE0DA', dot: on ? '#FFFFFF' : t[3], pick: function () { self.setState({ tab: t[0] }); } };
    });
    var shown = ev.F.map(function (f, i) { return { f: f, i: i }; }).filter(function (x) { return S.tab === 'all' || x.f.cat === S.tab; });
    v.findings = shown.map(function (x) {
      var f = x.f, c = C[f.cat], open = !!S.open[x.i];
      return { badge: c.badge, bg: c.bg, fg: c.fg, isBreach: f.cat === 'breach', isGap: f.cat === 'gap', isPay: f.cat === 'pay',
        where: f.where, title: f.title, short: f.short, body: f.body, amountKey: f.amountKey, amount: f.amount,
        meta: f.meta.map(function (m) { return { k: m[0], v: m[1] }; }), caveats: f.caveats, open: open,
        cavHead: f.cat === 'pay' ? 'Before you switch' : 'This could be wrong if',
        toggle: function () { var o = Object.assign({}, S.open); o[x.i] = !open; self.setState({ open: o }); } };
    });
    v.noFindings = v.findings.length === 0;
    var more = ev.notes.concat(ev.notChecked);
    v.moreItems = more; v.hasMore = more.length > 0 && S.tab === 'all';
    v.moreOpen = S.moreOpen; v.moreLabel = more.length + ' more ' + (more.length === 1 ? 'note' : 'notes') + ' · not checked or no switch advised';
    v.toggleMore = function () { self.setState({ moreOpen: !S.moreOpen }); };

    // ---------- letter ----------
    v.letter = S.letter; v.hasLetter = !!S.letter; v.noLetter = !S.letter;
    v.setLetter = function (e) { self.setState({ letter: e.target.value }); };
    v.regenLetter = function () { self.setState({ letter: buildLetter(S.bill, evaluate(S.bill)) }); self.flash('Back to the original text.'); };
    v.routeOpen = S.routeOpen; v.toggleRoute = function () { self.setState({ routeOpen: !S.routeOpen }); };
    var device = ev.F.some(function (f) { return f.rule === 'STENT-001'; });
    v.routes = [
      { n: 1, head: 'Billing desk', text: 'Today. Ask for a written reply.' },
      { n: 2, head: device ? 'NPPA or Legal Metrology' : 'NPPA or State Drug Controller', text: 'If no answer in 7 to 14 days.' },
      { n: 3, head: 'Consumer Helpline 1915', text: 'Call or file online.' },
      { n: 4, head: 'Consumer commission', text: 'If still not settled.' }
    ];
    v.downloadPdf = function () { document.getElementById('print-letter').textContent = S.letter; window.print(); document.getElementById('print-letter').textContent = ''; };
    v.share = function () {
      try { if (navigator.share) { navigator.share({ title: 'MediFair letter', text: S.letter }).catch(function () {}); return; } } catch (e) {}
      self.flash('Sharing isn’t available here. Try Copy.');
    };
    v.copyLetter = function () {
      try { navigator.clipboard.writeText(S.letter).then(function () { self.flash('Letter copied.'); }, function () { self.flash('Couldn’t copy here.'); }); }
      catch (e) { self.flash('Couldn’t copy here.'); }
    };
    return v;
  }
}

const requestedScreen = new URLSearchParams(location.search).get('screen');
const initialScreen = ['consent','capture','samples','review','findings','letter','kendra','sources'].includes(requestedScreen) ? requestedScreen : 'landing';
ReactDOM.createRoot(document.getElementById("app")).render(React.createElement(Component, {start: initialScreen}));
