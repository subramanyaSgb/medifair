function validBlackoutBounds(values) {
  if (!values || !values.every(value=>/^[0-9]{1,3}$/.test(value))) return null;
  const bounds = values.map(Number);
  return bounds.every(value=>value<=100) && bounds[0]<bounds[2] && bounds[1]<bounds[3] ? bounds : null;
}

const PRINTED_ADJUSTMENT_LABELS = {
  discount:'Discount', tax:'Tax', other_charges:'Other charges', rounding:'Rounding',
};

const BILLING_UNIT_LABELS = Object.freeze({individual:"Individual unit", pack:"Pack", other:"Other printed unit"});
const OCR_REQUIRES_RENEWED_CONSENT = new Set(['no_bill_details','unsupported_document']);
// Keep signed and parenthesized amounts in the candidate count, but never suggest them.
const TOTAL_ROW = /^(?:(?:grand|invoice|bill)\s+total|net\s+payable|total)\b\s*:?\s*((?:[+−–—(\-]\s*)?(?:(?:₹|Rs\.?)\s*)?(?:[+−–—(\-]\s*)?[\d,]+(?:\.\d{1,2})?\s*\)?)$/i;
// A narrow OCR lookalike, not a corrected total. Require one amount-like token and no item columns.
const UNCLEAR_DUE_ROW = /^(?:met\s+payable|net\s+payab1e)\b(?:\s*:\s*|\s+)(?:(?:₹|Rs\.?)\s*)?[+−-]?\d[\d,.]*$/i;
// A due or payable amount may be a balance after credits or payments, not the whole bill.
const BALANCE_TOTAL_ROW = /^(?:(?:total\s+)?amount\s+due|total\s+(?:due|payable))\b(?:\s*(?:[:₹+−(0-9-]|rs(?:[.\s]|$)|[\[(]?(?:unreadable|illegible|unclear)\b)|\s*$)/i;
const SETTLEMENT_ROW = /^(?:amount\s+(?:paid|tendered)|change\s+(?:due|given))\b(?:\s*(?:[:₹+−(0-9-]|rs(?:[.\s]|$))|\s*$)/i;
const DATE_ROW = /^(?:(?:invoice|bill)\s+)?date(?:\s*[:=]\s*|\s+)(.*)$/i;
const ITEM_FIELDS = [['description','Description'],['quantity','Quantity'],['unit_price','Unit price'],['amount','Amount']];

const MONEY_FORMAT_NOTICE = 'Enter 0 to 100000000, with up to 2 decimal places. Do not use commas or currency symbols.';
const SIGNED_MONEY_FORMAT_NOTICE = 'Enter -100000000 to 100000000, with up to 2 decimal places. Do not use commas or currency symbols.';
const ITEM_FORMAT_NOTICES = {
  description:'enter a description of up to 300 characters.',
  quantity:'enter a number above 0 and up to 100000, with up to 3 decimal places.',
  unit_price:MONEY_FORMAT_NOTICE,
  amount:MONEY_FORMAT_NOTICE,
};

function adjustmentAmountValid(key, value) {
  return key === 'rounding' ? /^[+-]?\d+(?:\.\d{1,2})?$/.test(value) &&
    Math.abs(Number(value)) <= 100000000 : enteredMoney(value);
}

function enteredMoney(value) {
  return /^\d+(?:\.\d{1,2})?$/.test(value) && Number(value) <= 100000000;
}

// OCR may introduce commas. Only strip them after validating whole-number grouping.
function normalizedOcrMoney(raw) {
  const grouping = /^(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?$/;
  return grouping.test(raw) ? raw.replace(/,/g,'') : null;
}

// null is not a total line; an empty string is a total candidate with an unreadable value.
function totalCandidate(raw) {
  if (BALANCE_TOTAL_ROW.test(raw)) return '';
  const numeric = raw.match(TOTAL_ROW);
  if (numeric) {
    const value = normalizedOcrMoney(numeric[1].replace(/^(?:₹|Rs\.?)\s*/i,'').trim());
    return value && enteredMoney(value) ? value : '';
  }
  const label = raw.match(/^(?:(?:grand|invoice|bill)\s+total|net\s+payable|total)\b(.*)$/i);
  if (!label) return null;
  const tail = label[1].trim();
  // Do not confuse a spelled-out amount or named subtotal with a second amount due.
  if (/^:?\s*\(?\s*in\s+words\b/i.test(tail)) return null;
  if (!tail || /^[:₹+−–—(0-9-]/.test(tail) || /^rs(?:[.\s]|$)/i.test(tail) ||
      /^(?:[\[(]\s*)?(?:unreadable|illegible|unclear)(?:\s*[\])])?$/i.test(tail)) return '';
  return null;
}

// Look only for a printed bill-level amount, not item taxes, a rate or an inferred sum.
function suggestedBillAdjustments(text, start = 0, end = Infinity) {
  const values = {tax:[],discount:[],rounding:[]};
  for (const [index,line] of text.split(/\r?\n/).entries()) {
    const label = line.trim().match(/^(total\s+tax|total\s+discount|round\s*off|rounding)\b(.*)$/i);
    if (!label) continue;
    const tail = label[2].trim().replace(/^:\s*/,'').replace(/^(?:₹|Rs\.?)\s*/i,'');
    const printedLabel = label[1].toLowerCase();
    const key = printedLabel.endsWith('tax') ? 'tax' : printedLabel.endsWith('discount') ? 'discount' : 'rounding';
    const sign = key==='rounding' ? (tail.match(/^[+−-]/)?.[0] || '') : '';
    const value = normalizedOcrMoney(tail.slice(sign.length).trimStart());
    // Even an unreadable second line makes the label ambiguous.
    values[key].push(index>=start && index<end && value && enteredMoney(value) ? sign.replace('−','-')+value : null);
  }
  return Object.fromEntries(Object.entries(values).flatMap(([key,rows])=>
    rows.length===1 && rows[0] ? [[key,rows[0]]] : []));
}

function reviewAdjustmentSuggestions(state, pageCount) {
  if (pageCount<=1) return suggestedBillAdjustments(state.text);
  const {totalSourcePage:page,totalSource,pageLineStarts:starts} = state;
  if (!Number.isInteger(page) || page<1 || page>pageCount || starts?.length!==pageCount ||
      !/^(?:grand\s+total|net\s+payable)\b/i.test(totalSource)) return {};
  const start = starts[page-1], end = starts[page] ?? Infinity;
  if (!Number.isInteger(start) || start<0 || end<=start) return {};
  return suggestedBillAdjustments(state.text,start,end);
}

function itemFieldValid(key, value) {
  if (key === 'description') return value.trim().length > 0 && value.trim().length <= 300;
  if (key === 'quantity') return /^\d+(?:\.\d{1,3})?$/.test(value) && Number(value) > 0 && Number(value) <= 100000;
  return enteredMoney(value);
}

function minorUnits(value, places) {
  const [whole, fraction = ''] = value.split('.');
  return BigInt(whole + fraction.padEnd(places,'0'));
}

function normalizedPrintedDate(value) {
  const iso = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  const dmy = value.match(/^(\d{1,2})([/.\-])(\d{1,2})\2(\d{4})$/);
  if (!iso && !dmy) return null;
  const [year,month,day] = (iso ? iso.slice(1) : [dmy[4],dmy[3],dmy[1]]).map(Number);
  if (year < 1000 || month < 1 || month > 12 || day < 1) return null;
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  if (day > [31,leap?29:28,31,30,31,30,31,31,30,31,30,31][month-1]) return null;
  return [year,month,day].map(v=>String(v).padStart(2,'0')).join('-');
}

function expectedLinePaise(item) {
  // Backend uses ROUND_HALF_UP to a paise. Avoid floating-point edge cases.
  return (minorUnits(item.quantity,3) * minorUnits(item.unit_price,2) + 500n) / 1000n;
}

function lineReview(item) {
  const invalid = ITEM_FIELDS.filter(([key])=>!itemFieldValid(key,item[key]));
  if (invalid.length) return {invalid,expected:null,key:null};
  const quantity = minorUnits(item.quantity,3), rate = minorUnits(item.unit_price,2), amount = minorUnits(item.amount,2);
  const expected = expectedLinePaise(item);
  const name = item.description.trim().replace(/\s+/g,' ').toLowerCase();
  return {invalid,expected:expected===amount?null:`${expected / 100n}.${String(expected % 100n).padStart(2,'0')}`,
    key:JSON.stringify([name,String(quantity),String(rate),String(amount)])};
}

/* This portable report is built entirely on the device, without photos or raw OCR. */
function summaryDetailHints(rows, items, totals) {
  const pages = new Map();
  const getPage = number => {
    if (!pages.has(number)) pages.set(number,{rows:[],items:0,completeItems:0,totals:[]});
    return pages.get(number);
  };
  for (const {raw,sourcePage} of rows) if (sourcePage) getPage(sourcePage).rows.push(raw);
  for (const item of items) if (item.sourcePage) {
    const page = getPage(item.sourcePage);
    page.items++;
    if (ITEM_FIELDS.every(([field])=>typeof item[field] === 'string' && itemFieldValid(field,item[field])))
      page.completeItems++;
  }
  for (const {value,sourcePage} of totals) if (sourcePage) getPage(sourcePage).totals.push(value);
  const heading = /^(?:(?:bill|invoice|charge|hospital bill) summary|summary of charges)\s*:?$/i;
  const kind = page => page.rows.slice(0,4).some(row=>heading.test(row));
  const total = page => page.totals.length===1 && enteredMoney(page.totals[0]) ? minorUnits(page.totals[0],2) : null;
  const details = [...pages].filter(([,page])=>page.completeItems > 0 && !kind(page) && total(page)!==null);
  return [...pages].flatMap(([summary,page])=>{
    const value = total(page);
    if (page.items || !kind(page) || value === null) return [];
    const same = details.filter(([,detail])=>total(detail)===value);
    return same.length===1 ? [{summary,detail:same[0][0]}] : [];
  });
}

// Confirm that the complete-looking result belongs to the exact request used
// for this review, not another set of lines or an old bill. Keep display/export
// behind the check. Compare paise rather than formatting or floating point.
function reportMatchesConfirmedBill(report, submitted) {
  const amount = value => minorUnits(value,2);
  const same = (value, cents) => typeof value==='string' && /^-?\d{1,14}\.\d{2}$/.test(value) &&
    amount(value)===cents;
  let total = 0n;
  for (const [index,line] of submitted.lines.entries()) {
    const result = report.lines[index];
    const entered = amount(line.amount);
    const expected = expectedLinePaise(line);
    if (result.description.trim() !== line.description.trim() ||
        (result.billing_unit ?? null) !== line.billing_unit ||
        !same(result.amount,entered) || !same(result.expected_amount,expected) ||
        !same(result.difference,entered-expected)) return false;
    total += entered;
  }
  if (!same(report.total,total) || (report.bill_date ?? null) !== submitted.bill_date) return false;
  if (submitted.printed_total === null) return true;
  const printed = amount(submitted.printed_total);
  if (!same(report.printed_total,printed) || !same(report.item_sum_difference,total-printed)) return false;
  const adjustments = Object.entries(submitted.adjustments);
  if (!adjustments.length) return true;
  if (Object.keys(report.adjustments).length !== adjustments.length) return false;
  let reconciled = total;
  for (const [key,value] of adjustments) {
    const signed = key==='discount' ? -amount(value) : amount(value);
    if (!same(report.adjustments[key],signed)) return false;
    reconciled += signed;
  }
  return same(report.reconciled_total,reconciled) && same(report.reconciled_difference,reconciled-printed);
}

// A partial success is not a verified arithmetic result and must not reach export.
function billReviewResultUsable(report, {lineCount, hasTotal, hasAdjustments}) {
  const money = value => typeof value === 'string' && /^-?\d+\.\d{2}$/.test(value);
  const present = value => typeof value === 'string' && !!value.trim();
  if (report?.source !== 'User-confirmed bill entries' || report.reference_status !== 'unavailable' ||
      !present(report.checked_on) || report.checked_on !== normalizedPrintedDate(report.checked_on) ||
      !present(report.scope) || !present(report.total_comparison_scope) || !money(report.total) ||
      !Array.isArray(report.lines) || report.lines.length !== lineCount ||
      !report.lines.every(line=>present(line?.description) && money(line.amount) &&
        money(line.expected_amount) && money(line.difference))) return false;
  if (hasTotal ? !money(report.printed_total) || !money(report.item_sum_difference) :
      report.printed_total !== null || report.item_sum_difference !== null) return false;
  if (!hasAdjustments) return report.adjustments === undefined;
  return report.adjustments !== null && typeof report.adjustments === 'object' &&
    !Array.isArray(report.adjustments) && Object.keys(report.adjustments).length > 0 &&
    Object.entries(report.adjustments).every(([key,value])=>Object.hasOwn(PRINTED_ADJUSTMENT_LABELS,key)&&money(value)) &&
    money(report.reconciled_total) && money(report.reconciled_difference);
}

function arithmeticStatus(difference) {
  if (typeof difference !== 'string' || !/^-?\d+\.\d{2}$/.test(difference))
    return {kind:'unavailable', icon:'–', label:'Not compared'};
  return Number(difference) === 0 ?
    {kind:'match', icon:'✓', label:'No arithmetic difference'} :
    {kind:'review', icon:'!', label:'Difference to review'};
}

function arithmeticBadge(h, difference) {
  const status = arithmeticStatus(difference);
  return h('span',{className:'arithmetic-badge arithmetic-badge-' + status.kind},
    h('span',{'aria-hidden':true},status.icon),h('span',null,status.label));
}

function formatBillClarification(report) {
  if (report?.source !== 'User-confirmed bill entries') return null;
  const money = value => typeof value === 'string' && /^-?\d+\.\d{2}$/.test(value);
  const nonzero = value => money(value) && Number(value) !== 0;
  const reconciled = report.adjustments && money(report.reconciled_total);
  const total = reconciled ? report.reconciled_total : report.total;
  const difference = reconciled ? report.reconciled_difference : report.item_sum_difference;
  const showTotal = money(total) && money(report.printed_total) && nonzero(difference);
  const rows = (report.lines || []).flatMap((row, index) =>
    nonzero(row.difference) ? [index + 1] : []);
  if (!showTotal && !rows.length) return null;
  const text = ['Subject: Request to clarify bill totals', '', 'Dear Billing Team,', '',
    'Could you please help me understand the calculations on my bill?'];
  if (/^\d{4}-\d{2}-\d{2}$/.test(report.bill_date || '')) text.push('Bill date: ' + report.bill_date);
  if (showTotal) {
    const label = reconciled ? 'item amounts after the adjustments I entered' : 'item amounts I entered';
    text.push('', `The ${label} add up to ₹${total}, and the printed total is ₹${report.printed_total}.`,
      'Please share the itemised calculation, including any tax, discount and rounding.');
  }
  if (rows.length) text.push('', 'Please check the quantity, unit price and line amount for item ' +
    rows.join(', ') + ' in the order I reviewed them.');
  text.push('', 'This is a request for clarification, not a claim of overcharging.', '', 'Thank you.');
  return text.join('\n');
}

function formatArithmeticReport(report) {
  const escape = value => String(value ?? '').replace(/[&<>"']/g, character => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;',
  })[character]);
  const money = value => '₹' + escape(value);
  const rows = report.lines.map((line, index) =>
    `<tr><th scope="row">${index + 1}. ${escape(line.description)}${Object.hasOwn(BILLING_UNIT_LABELS,line.billing_unit) ? ` (${escape(BILLING_UNIT_LABELS[line.billing_unit])})` : ''}</th><td>${money(line.expected_amount)}</td><td>${money(line.amount)}</td><td>${money(line.difference)}</td></tr>`
  ).join('');
  const reconciliation = report.adjustments ?
    `<ul>${Object.entries(PRINTED_ADJUSTMENT_LABELS).filter(([key]) => key in report.adjustments)
      .map(([key,label]) => `<li>${label}: ${money(report.adjustments[key])}</li>`).join('')}</ul>
    <p>Reconciled total: ${money(report.reconciled_total)}</p>
    <p>Reconciled total minus printed total: ${money(report.reconciled_difference)}</p>` : '';
  const totals = report.printed_total == null ?
    '<p>No printed total was compared.</p>' :
    `<p>Printed bill total: ${money(report.printed_total)}</p>
    <p>Item sum minus printed total: ${money(report.item_sum_difference)}</p>
    ${reconciliation}
    <p>${escape(report.total_comparison_scope)}</p>`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>MediFair bill arithmetic report</title>
<style>
  * {box-sizing:border-box}
  body {margin:0; color:#15201c; background:white; font:1rem/1.5 system-ui,sans-serif}
  main {max-width:56rem; padding:1rem; margin:auto; overflow-wrap:anywhere}
  table {table-layout:fixed; width:100%; border-collapse:collapse}
  caption {text-align:left; font-weight:bold; margin:.5rem 0}
  th,td {text-align:left; border:1px solid #78847e; padding:.35rem; vertical-align:top}
  th:first-child {width:40%}
  @media print {main {max-width:none; padding:0} thead {display:table-header-group} tr {break-inside:avoid}}
  @page {margin:15mm}
</style>
</head>
<body>
<main>
<h1>Bill arithmetic</h1>
<p>MediFair · Source: ${escape(report.source)} · Checked ${escape(report.checked_on)}</p>
<p>${escape(report.scope)}</p>
<p>Entered item total: ${money(report.total)}</p>
${report.bill_date ? `<p>Confirmed bill date: ${escape(report.bill_date)}</p>` : ''}
${totals}
<table>
<caption>Confirmed item amounts</caption>
<thead><tr><th scope="col">Item</th><th scope="col">Quantity × unit price</th><th scope="col">Entered amount</th><th scope="col">Difference</th></tr></thead>
<tbody>${rows}</tbody>
</table>
<p>A difference is a question to check, not a confirmed overcharge. Discounts, taxes, rounding or pack units may explain it.</p>
<h2>Medicine price comparison not available</h2>
<p>This report does not assess government ceilings, market savings or medicine alternatives.</p>
</main>
</body>
</html>`;
}

/* Bill images exist only in this mounted screen. Only canvas pixels are uploaded. */
// This same-origin probe carries no bill data and only checks the deployment
// pause, not reader uptime. The extraction endpoint still enforces the real gate.
async function captureUploadPause(controller) {
  const timer = setTimeout(()=>controller.abort(), 2500);
  try {
    const response = await fetch('/healthz', {cache:'no-store',signal:controller.signal});
    const status = response.ok ? await response.json() : null;
    if (status?.status!=='ok' || typeof status.uploads_disabled!=='boolean' ||
        typeof status.uploads_enabled!=='boolean' || (status.uploads_disabled && status.uploads_enabled)) return null;
    return status.uploads_disabled;
  } catch { return null; }
  finally { clearTimeout(timer); }
}

class BillCapture extends React.Component {
  constructor(props) {
    super(props);
    this.state = {ready:false, consent:false, busy:false, text:'', pageLineStarts:null, error:'', retryable:false, readPhase:'', items:null,keyboardCrop:null, otherLines:[], otherLinesReviewed:false, tooManyRows:false, printedTotal:'', totalSource:'',totalSourcePage:null,dateSourcePage:null, totalConfirmed:false, billDate:'', dateConfirmed:false, adjustments:{}, adjustmentsConfirmed:false, report:null, checking:false, cropMode:false,cropRect:null,blackoutBounds:null,preparedImage:'',previewUrl:'',reviewImage:'',photoReady:false,provider:'',selectingItem:null,photoRect:null};
    this.canvas = React.createRef();
    this.reviewPhoto = React.createRef();
    this.reviewHeading = React.createRef();
    this.reviewPageControls = React.createRef();
    this.keyboardCropStart = React.createRef();
    this.filePicker = React.createRef();
    this.ocrInput = React.createRef();
    this.clearButton = React.createRef();
    this.clearDialog = React.createRef();
    this.keepButton = React.createRef();
    this.reviewRequest = null;
    this.blackoutButton = React.createRef();
    this.pdfJob = null;
    this.photoUrls = new Set();
    this.cropBlobs = new Map();
    this.retryRequest = null;
    this.retryUsed = false;
    this.request = null;
    this.requestToken = 0;
    this.version = 0;
    this.reviewVersion = 0;
    this.nextItem = 1;
    this.pages = [];
    this.completedReads = [];
    this.originalPdfRead = null;
    this.state = {...this.state,pageIndex:0,pagePreviews:[],reviewUrls:[],reviewIndex:0,sourceReturn:null,lineRetry:null,hospitalReset:0,pdfPreparing:false,pdfError:'',shareNotice:''};
  }
  componentWillUnmount() { this.pdfJob = null; this.reviewVersion++; this.version++; this.requestToken++; this.request?.abort(); this.pdfRender?.abort(); this.abortLineRetry(); this.abortReview(); this.clearPageCanvases(); this.clearPhotoUrls(); }
  photoUrl(dataUrl, isCrop = false) {
    const encoded = dataUrl.split(',')[1];
    const bytes = Uint8Array.from(atob(encoded),character=>character.charCodeAt(0));
    const blob = new Blob([bytes],{type:'image/jpeg'});
    const url = URL.createObjectURL(blob);
    if (isCrop) this.cropBlobs.set(url,blob);
    this.photoUrls.add(url);
    return url;
  }
  releasePhotoUrl(url) { if (url) { URL.revokeObjectURL(url); this.photoUrls.delete(url); this.cropBlobs.delete(url); } }
  clearPhotoUrls() { for (const url of this.photoUrls) URL.revokeObjectURL(url); this.photoUrls.clear(); this.cropBlobs.clear(); }
  abortReview() {
    const pending = this.reviewRequest;
    this.reviewRequest = null;
    pending?.abort();
  }
  openClearDialog() {
    this.clearDialog.current.showModal();
    this.keepButton.current.focus();
  }
  clearBill() {
    this.clearDialog.current.close();
    this.retryUsed = false;
    this.photoStart = null;
    this.choose({target:{files:[],value:''}});
    this.setState(s=>({hospitalReset:s.hospitalReset+1}),()=>this.filePicker.current?.focus());
  }
  abortLineRetry() {
    const pending = this.retryRequest;
    this.retryRequest = null;
    pending?.abort();
  }
  clearItemPhotos() { for (const item of this.state.items || []) this.releasePhotoUrl(item.photoCrop); }
  clearPageCanvases() {
    for (const page of this.pages) page.width = page.height = 0;
    this.pages = [];
    this.completedReads = [];
    this.originalPdfRead = null;
  }
  copyCanvas(source, target) {
    target.width = source.width; target.height = source.height;
    target.getContext('2d').drawImage(source,0,0);
  }
  changePage(index) {
    const s = this.state, canvas = this.canvas.current;
    if (s.busy || index === s.pageIndex || !this.pages[index]) return;
    this.copyCanvas(canvas,this.pages[s.pageIndex]);
    this.copyCanvas(this.pages[index],canvas);
    this.start = null;
    this.setState({pageIndex:index,cropMode:false,cropRect:null,blackoutBounds:null});
  }
  rejectDocument() {
    this.clearPageCanvases();
    const canvas = this.canvas.current;
    if (canvas) canvas.width = canvas.height = 0;
    this.invalidateImage();
    this.setState({ready:false,pageIndex:0,pagePreviews:[],cropMode:false,cropRect:null,blackoutBounds:null,
      error:'Prescriptions and other documents are not supported. Choose an itemised pharmacy or hospital bill, not a handwritten prescription.'});
  }
  async choose(event, allowPdf = true) {
    const file = event.target.files[0];
    event.target.value = '';
    const version = ++this.version;
    this.pdfJob = null;
    this.abortLineRetry();
    this.abortReview();
    if (file) this.retryUsed = false;
    this.reviewVersion++;
    this.requestToken++;
    this.request?.abort(); this.request = null;
    this.pdfRender?.abort(); this.pdfRender = null;
    this.clearPhotoUrls();
    this.clearPageCanvases();
    this.start = null;
    const previousCanvas = this.canvas.current;
    if (previousCanvas) previousCanvas.width = previousCanvas.width;
    this.setState({pdfPreparing:false,pdfError:'',shareNotice:'',lineRetry:null,pageIndex:0,pagePreviews:[],reviewUrls:[],reviewIndex:0,sourceReturn:null,ready:false, consent:false, text:'', pageLineStarts:null, error:'', retryable:false, readPhase:'', items:null,keyboardCrop:null, otherLines:[], otherLinesReviewed:false, tooManyRows:false, printedTotal:'', totalSource:'',totalSourcePage:null,dateSourcePage:null, totalConfirmed:false, billDate:'', dateConfirmed:false, adjustments:{}, adjustmentsConfirmed:false, report:null, checking:false, busy:false,cropMode:false,cropRect:null,blackoutBounds:null,preparedImage:'',previewUrl:'',reviewImage:'',photoReady:false,provider:'',selectingItem:null,photoRect:null});
    if (!file) return;
    if (file.size > 8000000) { this.setState({error:'Choose a file no larger than 8 MB.'}); return; }
    const type = file.type.toLowerCase();
    const extension = file.name.toLowerCase().split('.').pop();
    const generic = !type || type === 'application/octet-stream';
    const render = new AbortController();
    let isPdf = false;
    this.pdfRender = render;
    let url;
    try {
      const header = new Uint8Array(await file.slice(0,4096).arrayBuffer());
      if (version !== this.version) return;
      const pdf = [37,80,68,70,45].every((byte,index)=>header[index]===byte);
      if (pdf || type === 'application/pdf' || extension === 'pdf') {
        if (!pdf || (!generic && type !== 'application/pdf')) {
          this.setState({error:'This PDF could not be opened: its contents do not match a PDF.'}); return;
        }
        if (!allowPdf) {
          this.setState({error:'Use Choose bill photo or PDF for PDF bills.'}); return;
        }
        isPdf = true;
        this.setState({error:'Opening PDF on this device…'});
        const {renderPdfPages} = await import('/assets/pdf-intake.mjs');
        render.signal.throwIfAborted();
        const pages = await renderPdfPages(file,render.signal);
        if (version !== this.version) {
          for (const page of pages) page.width = page.height = 0;
          return;
        }
        this.copyCanvas(pages[0],this.canvas.current);
        if (pages.length > 1) this.pages = pages;
        else pages[0].width = pages[0].height = 0;
        this.setState({ready:true,error:'',pagePreviews:pages.length > 1 ? Array(pages.length).fill(null) : []});
        return;
      }
      if (['heic','heif'].includes(extension) || /heic|heif/.test(type) ||
          (generic && [102,116,121,112].every((byte,index)=>header[4+index]===byte))) {
        const {decodeHeicImage, isHeicHeader} = await import('/assets/heic-intake.mjs');
        render.signal.throwIfAborted();
        if (!isHeicHeader(header) || (!generic && !['image/heic','image/heif'].includes(type))) {
          this.setState({error:'This file is not a supported still HEIC photo. Export it as JPEG or PNG.'}); return;
        }
        const page = await decodeHeicImage(file,render.signal);
        if (version === this.version) {
          this.copyCanvas(page,this.canvas.current);
          this.setState({ready:true,error:''});
        }
        page.width = page.height = 0;
        return;
      }
      // Check the bytes before handing a document to the browser image decoder.
      const jpeg = header[0] === 255 && header[1] === 216 && header[2] === 255;
      const png = [137,80,78,71,13,10,26,10].every((byte,index)=>header[index] === byte);
      if (!jpeg && !png) {
        this.setState({error:'This file is not a valid JPEG or PNG bill photo.'}); return;
      }
      const detectedType = jpeg ? 'image/jpeg' : 'image/png';
      if (!generic && type !== detectedType) {
        this.setState({error:'This photo does not match its declared file type. Export it again as JPEG or PNG.'}); return;
      }
      url = URL.createObjectURL(file.slice(0,file.size,detectedType));
      const image = new Image(); image.src = url; await image.decode();
      if (version !== this.version) return;
      if (image.width * image.height > 40000000) throw new Error('size');
      const canvas = this.canvas.current;
      const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
      canvas.width = Math.round(image.width * scale); canvas.height = Math.round(image.height * scale);
      const context = canvas.getContext('2d');
      context.fillStyle = '#fff'; context.fillRect(0,0,canvas.width,canvas.height);
      context.drawImage(image,0,0,canvas.width,canvas.height);
      this.setState({ready:true});
    } catch(error) {
      if (version === this.version) this.setState({error:
        ['PdfIntakeError','HeicIntakeError'].includes(error.constructor.name) ? error.message :
        isPdf || type === 'application/pdf' || extension === 'pdf' ?
        'This PDF could not be opened. Export the pages as JPEG or PNG and try again.' :
        'This photo could not be opened. Choose a smaller JPEG or PNG.'});
    } finally {
      if (url) URL.revokeObjectURL(url);
      if (this.pdfRender === render) this.pdfRender = null;
    }
  }
  invalidateImage() {
    this.originalPdfRead = null;
    this.abortLineRetry();
    this.abortReview();
    this.reviewVersion++;
    this.requestToken++;
    this.request?.abort(); this.request = null;
    const pagePreviews = this.state.pagePreviews.slice();
    const index = this.state.pageIndex;
    this.completedReads = [];
    if (pagePreviews.length) {
      this.releasePhotoUrl(pagePreviews[index]?.url);
      pagePreviews[index] = null;
      for (const url of this.state.reviewUrls) this.releasePhotoUrl(url);
      this.clearItemPhotos();
    } else this.clearPhotoUrls();
    this.setState({lineRetry:null,blackoutBounds:null,pagePreviews,reviewUrls:[],reviewIndex:0,sourceReturn:null,consent:false,text:'',pageLineStarts:null,items:null,keyboardCrop:null,otherLines:[],otherLinesReviewed:false,tooManyRows:false,printedTotal:'',totalSource:'',totalSourcePage:null,dateSourcePage:null,totalConfirmed:false,billDate:'',dateConfirmed:false,adjustments:{},adjustmentsConfirmed:false,report:null,checking:false,busy:false,error:'',retryable:false,readPhase:'',preparedImage:'',previewUrl:'',reviewImage:'',photoReady:false,provider:'',selectingItem:null,photoRect:null});
  }
  rotate() {
    const canvas = this.canvas.current;
    const copy = document.createElement('canvas');
    copy.width = canvas.width; copy.height = canvas.height;
    copy.getContext('2d').drawImage(canvas,0,0);
    canvas.width = copy.height; canvas.height = copy.width;
    const ctx = canvas.getContext('2d');
    ctx.translate(canvas.width,0); ctx.rotate(Math.PI/2); ctx.drawImage(copy,0,0);
    this.invalidateImage();
  }
  cancelCrop() {
    this.setState({cropMode:false});

  }
  crop(event) {
    if (!this.start) return;
    const end = this.point(event), [x,y] = this.start;
    const left = Math.max(0,Math.floor(Math.min(x,end[0])));
    const top = Math.max(0,Math.floor(Math.min(y,end[1])));
    const width = Math.min(this.canvas.current.width-left,Math.round(Math.abs(x-end[0])));
    const height = Math.min(this.canvas.current.height-top,Math.round(Math.abs(y-end[1])));
    this.start = null;
    if (width < 10 || height < 10) { this.setState({error:'Drag over a larger part of the photo to crop.'}); return; }
    const source = this.canvas.current;
    const copy = document.createElement('canvas'); copy.width=width; copy.height=height;
    copy.getContext('2d').drawImage(source,left,top,width,height,0,0,width,height);
    source.width=width; source.height=height;
    source.getContext('2d').drawImage(copy,0,0);
    this.setState({cropMode:false,cropRect:null,blackoutBounds:null});
    this.invalidateImage();
  }
  point(event) {
    const c = this.canvas.current, r = c.getBoundingClientRect();
    return [(event.clientX-r.left)*c.width/r.width,(event.clientY-r.top)*c.height/r.height];
  }
  redact(event) {
    if (!this.start || this.state.busy) return;
    if (this.state.cropMode) { this.crop(event); return; }
    const end = this.point(event), c = this.canvas.current;
    const ctx = c.getContext('2d'); ctx.fillStyle = '#000';
    ctx.fillRect(Math.min(this.start[0],end[0]),Math.min(this.start[1],end[1]),Math.max(8,Math.abs(end[0]-this.start[0])),Math.max(8,Math.abs(end[1]-this.start[1])));
    this.start = null; this.invalidateImage();
  }
  keyboardBlackout() {
    if (!this.state.ready || this.state.busy || this.state.cropMode) return;
    const bounds = validBlackoutBounds(this.state.blackoutBounds);
    if (!bounds) return;
    const [left,top,right,bottom] = bounds;
    const c = this.canvas.current;
    const x = Math.floor(c.width * left / 100), y = Math.floor(c.height * top / 100);
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#000';
    ctx.fillRect(x,y,Math.ceil(c.width * right / 100)-x,Math.ceil(c.height * bottom / 100)-y);
    this.invalidateImage();
    this.setState({blackoutBounds:null,error:'Area blacked out. Preview the edited image again before agreeing to send.'},
      ()=>this.blackoutButton.current?.focus());
  }
  renderKeyboardBlackout(h, s) {
    if (!s.ready || s.cropMode) return null;
    const bounds = s.blackoutBounds;
    return h('div',{className:'keyboard-blackout'},
      h('button',{type:'button',ref:this.blackoutButton,'aria-expanded':!!bounds,disabled:s.busy,
        onClick:()=>this.setState({blackoutBounds:bounds?null:['','','','']})},'Black out an area with the keyboard'),
      bounds && h('fieldset',{className:'blackout-fields',disabled:s.busy},
        h('legend',null,'Blackout area'),
        h('p',null,'Set the four edges as percentages of the image. 0 is the top or left edge; 100 is the bottom or right edge. Check the outlined area before applying.'),
        h('div',{className:'blackout-edges'},['Left edge (%)','Top edge (%)','Right edge (%)','Bottom edge (%)'].map((label,index)=>
          h('label',{key:label},label,h('input',{type:'number',min:0,max:100,step:1,value:bounds[index],
            onChange:e=>{const next=bounds.slice();next[index]=e.target.value;this.setState({blackoutBounds:next});}})))),
        h('button',{type:'button',disabled:s.busy||!validBlackoutBounds(bounds),
          onClick:()=>this.keyboardBlackout()},'Apply blackout')));
  }
  preview() {
    if (!this.state.ready || this.state.busy) return;
    this.abortLineRetry();
    try {
      const image = this.canvas.current.toDataURL('image/jpeg',0.85);
      if (image.length > 1333333) { this.setState({error:'This photo exceeds the free reader limit. Crop it or choose a smaller photo.'}); return; }
      this.reviewVersion++;
      if (this.pages.length) {
        this.invalidateImage();
        const url = this.photoUrl(image);
        this.setState(s=>({pagePreviews:s.pagePreviews.map((entry,index)=>
          index === s.pageIndex ? {image,url} : entry)}));
        return;
      }
      this.clearPhotoUrls();
      this.setState({lineRetry:null,preparedImage:image,previewUrl:this.photoUrl(image),sourceReturn:null,consent:false,text:'',pageLineStarts:null,items:null,keyboardCrop:null,otherLines:[],otherLinesReviewed:false,tooManyRows:false,printedTotal:'',totalSource:'',totalSourcePage:null,dateSourcePage:null,totalConfirmed:false,billDate:'',dateConfirmed:false,adjustments:{},adjustmentsConfirmed:false,report:null,checking:false,reviewImage:'',photoReady:false,provider:'',selectingItem:null,photoRect:null,error:'',retryable:false,readPhase:''});
    } catch { this.setState({error:'Could not prepare this photo. Choose another JPEG or PNG.'}); }
  }
  pauseReadingOffline(message) {
    this.request = null;
    this.setState({busy:false,readPhase:'',error:message+' Reconnect, review the preview and agree again.',
      retryable:true,consent:false});
  }
  cancelReading() {
    const pending = this.request;
    if (!(pending instanceof AbortController)) { pending?.abort(); return; }
    this.requestToken++;
    this.request = null;
    pending.abort();
    this.setState({busy:false,readPhase:'',retryable:true,consent:false,
      error:'Reading stopped before the next image was sent. Earlier uploads may already have reached the reader.'});
  }
  async checkBeforeImage(token, imageLabel) {
    const pending = new AbortController();
    this.request = pending;
    this.setState({busy:true,readPhase:'Checking upload status…',error:'',retryable:false});
    const paused = await captureUploadPause(pending);
    if (this.request !== pending || token !== this.requestToken) return false;
    this.request = null;
    if (navigator.onLine === false) {
      this.pauseReadingOffline(`You’re offline. ${imageLabel} was not sent.`);
      return false;
    }
    if (paused !== false) {
      const notice = paused ? 'Uploads are paused.' : 'Could not check whether uploads are paused.';
      this.setState({busy:false,readPhase:'',error:`${notice} ${imageLabel} was not sent. Review the preview and agree again to retry.`,
        retryable:true,consent:false});
      return false;
    }
    return true;
  }
  readPages() {
    const s = this.state;
    if (!s.consent || s.busy || !s.pagePreviews.every(Boolean)) return;
    const previews = s.pagePreviews.slice();
    const token = ++this.requestToken;
    const active = () => token === this.requestToken;
    const completed = this.completedReads;
    const send = async index => {
      if (!active()) return;
      if (index === previews.length) {
        const parts = completed.map(result=>result.text);
        const text = parts.join('\n\n');
        let nextLine = 0;
        const pageLineStarts = parts.map(part=>{
          const start = nextLine;
          nextLine += part.split(/\r?\n/).length + 1;
          return start;
        });
        this.request = null;
        this.originalPdfRead = parts.length>1 ? {text,pageLineStarts} : null;
        this.setState({text, pageLineStarts, busy:false, readPhase:'', error:'', retryable:false, consent:false,
          reviewUrls:previews.map(entry=>entry.url), reviewIndex:0, reviewImage:previews[0].url,
          photoReady:false, provider:'', pagePreviews:previews.map(()=>null)});
        this.completedReads = [];
        return;
      }
      if (navigator.onLine === false) {
        this.pauseReadingOffline(`You’re offline. Page ${index+1} was not sent.`);
        return;
      }
      if (!await this.checkBeforeImage(token, `Page ${index+1}`) || !active()) return;
      const request = this.request = new XMLHttpRequest();
      const fail = (message,retryable=true,renewConsent=false) => {
        if (!active()) return;
        this.request = null;
        const hint = renewConsent ? ' Check the previews and agree again before sending.' : '';
        this.setState(state=>({busy:false,readPhase:'',error:`Page ${index+1}: ${message}${hint}`,retryable,
          consent:state.consent&&!renewConsent}));
      };
      const label = `Page ${index+1} of ${previews.length}`;
      this.setState({readPhase:`${label}: sending image`});
      request.upload.onprogress = event => { if (active() && event.lengthComputable)
        this.setState({readPhase:`${label}: sending image ${Math.round(event.loaded/event.total*100)}%`}); };
      request.upload.onload = () => {if (active()) this.setState({readPhase:`${label}: reading bill text`});};
      request.onerror = () => fail('Connection lost. Check your connection and retry.');
      request.ontimeout = () => fail('Reading took too long. Please retry.');
      request.onabort = () => fail('Reading stopped. Earlier uploads may already have reached the reader.');
      request.onload = () => {
        if (!active()) return;
        let result;
        try { result = JSON.parse(request.responseText); }
        catch { fail('The reader returned an incomplete response. Try again.'); return; }
        if (request.status < 200 || request.status >= 300) {
          fail(result?.error?.message || 'Could not read this page.',
            request.status >= 500 || request.status === 429 || request.status === 408,
            (request.status===422 && OCR_REQUIRES_RENEWED_CONSENT.has(result?.error?.code)) ||
            result?.error?.code==='uploads_disabled');
          return;
        }
        if (typeof result?.text !== 'string' || !result.text.trim() || result.text.length > 30000) {
          fail('No readable bill text was returned. Try a clearer copy.',false); return;
        }
        completed.push(result);
        send(index+1);
      };
      try {
        request.open('POST','/api/v1/extractions');
        request.timeout = 35000;
        request.setRequestHeader('Content-Type','application/json');
        request.send(JSON.stringify({image:previews[index].image,consent:true}));
      } catch { fail('Could not send this page. Check your connection and retry.'); }
    };
    this.setState({busy:true,error:'',retryable:false});
    send(completed.length);
  }
  editReadText(text, pageLineStarts = null, afterEdit) {
    this.reviewVersion++;
    this.abortLineRetry();
    this.abortReview();
    this.clearItemPhotos();
    this.setState({lineRetry:null,text,pageLineStarts,items:null,keyboardCrop:null,otherLines:[],otherLinesReviewed:false,
      summaryHints:[],tooManyRows:false,printedTotal:'',totalSource:'',totalSourcePage:null,dateSourcePage:null,totalConfirmed:false,billDate:'',
      dateConfirmed:false,adjustments:{},adjustmentsConfirmed:false,report:null,checking:false,
      selectingItem:null,photoRect:null,sourceReturn:null},afterEdit);
  }
  restorePdfReading() {
    const original = this.originalPdfRead;
    if (!original || this.state.busy || this.state.items!==null || this.state.pageLineStarts) return;
    this.editReadText(original.text,original.pageLineStarts,()=>this.ocrInput.current?.focus());
  }
  changeReviewPage(index, onChanged) {
    if (!this.state.reviewUrls[index]) return;
    if (index === this.state.reviewIndex) { onChanged?.(); return; }
    this.photoStart = null;
    this.setState(s=>({reviewImage:s.reviewUrls[index],reviewIndex:index,selectingItem:null,keyboardCrop:null,photoRect:null,photoReady:false}),onChanged);
  }
  seeSourcePage(page, sourceReturn) {
    const index = page-1;
    if (!Number.isInteger(index) || index < 0 || !this.state.reviewUrls[index]) return;
    this.setState({sourceReturn:sourceReturn.id},()=>this.changeReviewPage(index,()=>{
      // Move keyboard and visual position together, after the selected page updates.
      this.reviewPageControls.current?.querySelector('button[aria-pressed="true"]')?.focus();
    }));
  }
  returnFromSourcePage() {
    const {sourceReturn} = this.state;
    this.setState({sourceReturn:null},()=>{
      (document.getElementById(sourceReturn) || this.reviewHeading.current)?.focus();
    });
  }
  async read() {
    if (this.pages.length) { this.readPages(); return; }
    if (!this.state.ready || !this.state.preparedImage || !this.state.consent || this.state.busy) return;
    if (navigator.onLine === false) {
      this.pauseReadingOffline('You’re offline. This image was not sent.');
      return;
    }
    const image = this.state.preparedImage;
    const token = ++this.requestToken;
    if (!await this.checkBeforeImage(token, 'This image') || token !== this.requestToken) return;
    const request = new XMLHttpRequest();
    this.request = request;
    const active = () => token === this.requestToken && this.request === request;
    const fail = (message,retryable=true,renewConsent=false) => {
      if (!active()) return;
      this.request = null;
      const hint = renewConsent ? ' Check the preview and agree again before sending.' : '';
      this.setState(state=>({busy:false,readPhase:'',error:message+hint,retryable,consent:state.consent&&!renewConsent}));
    };
    this.reviewVersion++; this.releasePhotoUrl(this.state.reviewImage); this.clearItemPhotos();
    this.setState({busy:true,sourceReturn:null,readPhase:'Sending image',error:'',retryable:false,text:'',pageLineStarts:null,items:null,keyboardCrop:null,otherLines:[],otherLinesReviewed:false,tooManyRows:false,printedTotal:'',totalSource:'',totalSourcePage:null,dateSourcePage:null,totalConfirmed:false,billDate:'',dateConfirmed:false,adjustments:{},adjustmentsConfirmed:false,report:null,checking:false,reviewImage:'',photoReady:false,provider:'',selectingItem:null,photoRect:null});
    request.upload.onprogress = event => {
      if (active()) this.setState({readPhase:event.lengthComputable?`Sending image: ${Math.round(event.loaded/event.total*100)}%`:'Sending image'});
    };
    request.upload.onload = () => { if (active()) this.setState({readPhase:'Reading bill text'}); };
    request.onload = () => {
      if (!active()) return;
      let result;
      try { result = JSON.parse(request.responseText); }
      catch { fail('The reader returned an incomplete response. Try again.'); return; }
      if (request.status < 200 || request.status >= 300) {
        fail(result?.error?.message || 'Could not read this bill. Try again.',
          request.status >= 500 || request.status === 429 || request.status === 408,
          (request.status===422 && OCR_REQUIRES_RENEWED_CONSENT.has(result?.error?.code)) ||
            result?.error?.code==='uploads_disabled');
        return;
      }
      if (!result || typeof result.text !== 'string' || !result.text.trim() || result.text.length > 30000) {
        fail('No readable bill text was returned. Try a clearer photo.',false); return;
      }
      let reviewImage;
      try { reviewImage = this.photoUrl(image); }
      catch { fail('The bill was read, but its photo could not be displayed. Please retry.'); return; }
      this.releasePhotoUrl(this.state.previewUrl);
      this.request = null;
      this.setState({busy:false,readPhase:'',error:'',retryable:false,text:result.text,preparedImage:'',previewUrl:'',consent:false,reviewImage,photoReady:false,provider:result.provider || ''});
    };
    request.onerror = () => fail('Connection lost while reading. Check your connection and retry.');
    request.onabort = () => fail('Reading stopped. If upload finished, the provider may already have received the image. You can retry with this preview.');
    request.ontimeout = () => fail('Reading took too long. Please retry.');
    try {
      request.open('POST','/api/v1/extractions');
      request.timeout = 35000;
      request.setRequestHeader('Content-Type','application/json');
      request.send(JSON.stringify({image,consent:true}));
    } catch { fail('Could not send this image. Check your connection and retry.'); }
  }
  prepare() {
    this.abortLineRetry();
    this.reviewVersion++;
    this.clearItemPhotos();
    const starts = this.state.pageLineStarts;
    let pageIndex = 0;
    const lines = this.state.text.split(/\r?\n/).flatMap((line,index)=>{
      while (starts && pageIndex + 1 < starts.length && index >= starts[pageIndex+1]) pageIndex++;
      const raw = line.trim();
      return raw ? [{raw,sourcePage:starts && starts.length > 1 ? pageIndex + 1 : null}] : [];
    });
    const items = [], otherLines = [], totalCandidates = [];
    let unclearDue = false;
    for (const {raw,sourcePage} of lines) {
      if (UNCLEAR_DUE_ROW.test(raw)) {
        unclearDue = true;
        otherLines.push({raw,sourcePage});
        continue;
      }
      const value = totalCandidate(raw);
      if (value !== null) totalCandidates.push({raw,sourcePage,value});
      if (value !== null || SETTLEMENT_ROW.test(raw) || /^(?:grand\s+total|sub\s*total|total|net\s+payable|invoice|date|tax|gst|cgst|sgst|igst|discount|other charges|balance|round\s*off)\b/i.test(raw) ||
          /^rounding\s*:?\s*(?:(?:₹|Rs\.?)\s*)?[+−-]?\s*[\d,]+(?:\.\d{1,2})?$/i.test(raw)) { otherLines.push({raw,sourcePage}); continue; }
      // Only suggest a column order when three numeric columns are clearly separated.
      const match = raw.match(/^(.+?)\s+(\d+(?:\.\d{1,3})?)\s+([\d,]+(?:\.\d{1,2})?)\s+([\d,]+(?:\.\d{1,2})?)$/);
      const unitPrice = match && normalizedOcrMoney(match[3]);
      const amount = match && normalizedOcrMoney(match[4]);
      // The parser cannot tell a number in the name from an extra column.
      const ambiguousColumns = !!match && /(?:^|\s)[+−-]?[.,]?[0-9][0-9.,]*$/.test(match[1]);
      if (unitPrice && amount && !ambiguousColumns) items.push({id:this.nextItem++,raw,sourcePage,description:match[1],quantity:match[2],unit_price:unitPrice,amount,confirmed:false,photoCrop:''});
      else if (match || /\d+\.\d{2}\s*$/.test(raw)) items.push({id:this.nextItem++,raw,sourcePage,ambiguousColumns,description:raw,quantity:'',unit_price:'',amount:'',confirmed:false,photoCrop:''});
      else otherLines.push({raw,sourcePage});
    }
    const tooManyRows = items.length > 100 || otherLines.length > 200;
    const suggestion = !unclearDue && totalCandidates.length===1 && totalCandidates[0].value ? totalCandidates[0] : null;
    const summaryHints = summaryDetailHints(lines,items,totalCandidates);
    const dateRows = lines.map(({raw,sourcePage})=>({match:raw.match(DATE_ROW),sourcePage})).filter(row=>row.match);
    const explicitDate = dateRows.length === 1 && /^(?:bill|invoice)\s+date\b/i.test(dateRows[0].match[0]) ?
      normalizedPrintedDate(dateRows[0].match[1].trim()) : null;
    this.setState({lineRetry:null,sourceReturn:null,keyboardCrop:null,items:items.slice(0,100),summaryHints,otherLines:otherLines.slice(0,200),otherLinesReviewed:false,tooManyRows,printedTotal:suggestion?.value||'',totalSource:suggestion?.raw||'',totalSourcePage:suggestion?.sourcePage||null,
      dateSourcePage:explicitDate?dateRows[0].sourcePage:null,totalConfirmed:false,billDate:explicitDate||'',dateConfirmed:false,adjustments:{},adjustmentsConfirmed:false,report:null,checking:false,selectingItem:null,photoRect:null,error:tooManyRows ? 'This bill has too many rows for one review. Split it into smaller photos before checking.' : ''},()=>this.reviewHeading.current?.focus());
  }
  focusItemDescription(itemId) {
    (document.getElementById(itemId == null ? 'add-missing-item' : 'item-description-' + itemId) ||
      this.reviewHeading.current)?.focus();
  }
  addReviewItem(otherIndex = null) {
    const s = this.state;
    const line = otherIndex == null ? null : s.otherLines[otherIndex];
    if (s.items.length >= 100 || (otherIndex != null && !line)) return;
    const id = this.nextItem++;
    const raw = line?.raw || '';
    const item = {id,raw,sourcePage:line?.sourcePage,description:raw,
      quantity:'',unit_price:'',amount:'',confirmed:false,photoCrop:''};
    this.reviewVersion++;
    this.setState({items:[...s.items,item],report:null,checking:false,
      ...(line ? {otherLines:s.otherLines.filter((_,i)=>i!==otherIndex),otherLinesReviewed:false} : {})},
      ()=>this.focusItemDescription(id));
  }
  removeReviewItem(id) {
    const s = this.state, index = s.items.findIndex(item=>item.id===id);
    if (index < 0) return;
    this.reviewVersion++;
    this.releasePhotoUrl(s.items[index].photoCrop);
    if (s.lineRetry?.itemId===id) this.closeLineRetry();
    const items = s.items.filter(item=>item.id!==id);
    this.setState({items,keyboardCrop:s.keyboardCrop?.itemId===id?null:s.keyboardCrop,
      report:null,checking:false,selectingItem:null,photoRect:null},
      ()=>this.focusItemDescription((items[index] || items[index-1])?.id));
  }
  photoPoint(event) {
    const rect = this.reviewPhoto.current.getBoundingClientRect();
    const clamp = value => Math.max(0,Math.min(1,value));
    return [clamp((event.clientX-rect.left)/rect.width),clamp((event.clientY-rect.top)/rect.height)];
  }
  photoMove(event) {
    if (!this.photoStart || this.state.selectingItem === null) return;
    const end = this.photoPoint(event), start = this.photoStart;
    this.setState({photoRect:{left:(Math.min(start[0],end[0])*100)+'%',top:(Math.min(start[1],end[1])*100)+'%',width:(Math.abs(start[0]-end[0])*100)+'%',height:(Math.abs(start[1]-end[1])*100)+'%'}});
  }
  photoEnd(event) {
    if (!this.photoStart || this.state.selectingItem === null) return;
    const start = this.photoStart, end = this.photoPoint(event), id = this.state.selectingItem;
    this.photoStart = null;
    const left = Math.min(start[0],end[0]), top = Math.min(start[1],end[1]);
    const width = Math.abs(start[0]-end[0]), height = Math.abs(start[1]-end[1]);
    const image = this.reviewPhoto.current;
    if (!image.naturalWidth || !image.naturalHeight || width*image.naturalWidth < 10 || height*image.naturalHeight < 10) {
      this.setState({photoRect:null,error:'Drag over a larger area of the edited photo.'}); return;
    }
    this.attachReviewCrop(image,id,Math.floor(left*image.naturalWidth),Math.floor(top*image.naturalHeight),
      Math.floor(width*image.naturalWidth),Math.floor(height*image.naturalHeight));
  }
  attachReviewCrop(image, id, left, top, width, height, afterAttach) {
    const crop = document.createElement('canvas');
    crop.width = width;
    crop.height = height;
    crop.getContext('2d').drawImage(image,left,top,width,height,0,0,width,height);
    const photoCrop = this.photoUrl(crop.toDataURL('image/jpeg',0.85),true);
    if (this.state.lineRetry?.itemId === id) this.closeLineRetry();
    this.releasePhotoUrl(this.state.items.find(item=>item.id===id)?.photoCrop);
    this.reviewVersion++;
    this.setState(s=>({items:s.items.map(item=>item.id===id?{...item,photoCrop,confirmed:false}:item),selectingItem:null,keyboardCrop:null,photoRect:null,report:null,checking:false,error:''}),afterAttach);
  }
  openKeyboardCrop(itemId) {
    this.photoStart = null;
    this.setState({selectingItem:null,photoRect:null,keyboardCrop:{itemId,bounds:['','','','']}},
      ()=>this.keyboardCropStart.current?.focus());
  }
  focusKeyboardCropButton(id) { document.getElementById('keyboard-item-crop-' + id)?.focus(); }
  keyboardArea(bounds) {
    const valid = validBlackoutBounds(bounds);
    const photo = this.reviewPhoto.current;
    if (!valid || !this.state.photoReady || !photo?.naturalWidth || !photo.naturalHeight) return null;
    const [x,y,right,bottom] = valid.map((edge,i)=>Math.floor(edge*(i%2?photo.naturalHeight:photo.naturalWidth)/100));
    return right-x>=10 && bottom-y>=10 ? [x,y,right-x,bottom-y] : null;
  }
  applyKeyboardCrop(itemId) {
    const draft = this.state.keyboardCrop;
    if (draft?.itemId!==itemId || !this.state.items?.some(item=>item.id===itemId)) return;
    const rect = this.keyboardArea(draft.bounds);
    if (rect) this.attachReviewCrop(this.reviewPhoto.current,itemId,...rect,()=>this.focusKeyboardCropButton(itemId));
  }
  renderKeyboardCrop(h, s, itemId, index) {
    const draft = s.keyboardCrop, open = draft?.itemId === itemId;
    return h(React.Fragment,null,
      h('button',{type:'button',id:'keyboard-item-crop-' + itemId,'aria-expanded':open,disabled:!s.photoReady,
        onClick:()=>open?this.setState({keyboardCrop:null}):this.openKeyboardCrop(itemId)},
        `Select photo area with keyboard for item ${index+1}`),
      open && h('fieldset',{className:'blackout-fields'},
        h('legend',null,`Keyboard photo area for item ${index+1}`),
        s.reviewUrls.length>1 && h('p',null,`Current edited PDF page: ${s.reviewIndex+1}. Choose a different page above if needed.`),
        h('p',null,'Enter the four edges as percentages. 0 is the top or left edge; 100 is the bottom or right edge. Choose a large enough area to attach. Nothing is sent.'),
        h('div',{className:'blackout-edges'},['Left edge (%)','Top edge (%)','Right edge (%)','Bottom edge (%)'].map((label,i)=>
          h('label',{key:label},label,h('input',{ref:i===0?this.keyboardCropStart:undefined,
            type:'number',min:0,max:100,step:1,value:draft.bounds[i],
            onChange:e=>{const bounds=draft.bounds.slice();bounds[i]=e.target.value;this.setState({keyboardCrop:{itemId,bounds}});}})))),
        h('button',{type:'button',disabled:!this.keyboardArea(draft.bounds),onClick:()=>this.applyKeyboardCrop(itemId)},'Attach local photo area'),
        h('button',{type:'button',onClick:()=>this.setState({keyboardCrop:null},()=>this.focusKeyboardCropButton(itemId))},'Cancel keyboard selection')));
  }
  openLineRetry(item) {
    const blob = this.cropBlobs.get(item.photoCrop);
    if (this.retryUsed || !blob || blob.size > 1000000) return;
    this.abortLineRetry(); // Replacing a preview cancels its pending readiness check.
    this.setState({lineRetry:{itemId:item.id,url:item.photoCrop,consent:false,status:'preview',text:''}},
      ()=>document.getElementById('crop-retry-consent-' + item.id)?.focus());
  }
  closeLineRetry() {
    const itemId = this.state.lineRetry?.itemId;
    this.abortLineRetry();
    this.setState({lineRetry:null},()=>{
      const trigger = document.getElementById('crop-retry-open-' + itemId);
      if (trigger && !trigger.disabled) trigger.focus();
      else this.focusItemDescription(itemId);
    });
  }
  async readLineRetry() {
    const retry = this.state.lineRetry, blob = retry && this.cropBlobs.get(retry.url);
    if (!blob || !retry.consent || retry.status !== 'preview' || this.retryUsed || this.retryRequest) return;
    if (navigator.onLine === false) {
      this.setState({lineRetry:{...retry,consent:false,offline:true}},
        ()=>document.getElementById('crop-retry-consent-' + retry.itemId)?.focus());
      return;
    }
    const preflight = new AbortController();
    this.retryRequest = preflight;
    this.setState({lineRetry:{...retry,status:'checking',consent:false,offline:false,pauseNotice:''}},
      ()=>document.getElementById('crop-retry-close-' + retry.itemId)?.focus());
    const paused = await captureUploadPause(preflight);
    if (this.retryRequest !== preflight) return;
    const offline = navigator.onLine === false;
    if (paused !== false || offline) {
      this.retryRequest = null;
      const pauseNotice = paused ? 'Uploads are paused.' : 'Could not check whether uploads are paused.';
      this.setState({lineRetry:{...retry,consent:false,offline,pauseNotice}},
        ()=>document.getElementById('crop-retry-consent-' + retry.itemId)?.focus());
      return;
    }
    this.retryUsed = true;
    const controller = new AbortController();
    this.retryRequest = controller;
    const timer = setTimeout(()=>controller.abort(),35000);
    this.setState({lineRetry:{...retry,status:'reading',consent:false,offline:false,pauseNotice:''}});
    try {
      // Encode the very Blob used by the visible JPEG preview, not the whole page.
      const bytes = new Uint8Array(await blob.arrayBuffer());
      let binary = '';
      for (let offset=0; offset<bytes.length; offset+=8192)
        binary += String.fromCharCode(...bytes.subarray(offset,offset+8192));
      if (this.retryRequest !== controller) return;
      const response = await fetch('/api/v1/extractions',{method:'POST',signal:controller.signal,
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({image:'data:image/jpeg;base64,'+btoa(binary),consent:true,mode:'line_retry'})});
      const result = await response.json();
      if (!response.ok || typeof result.text !== 'string' || !result.text.trim() || result.text.length > 30000)
        throw new Error('Could not read the crop');
      if (this.retryRequest === controller) this.setState({lineRetry:{...retry,consent:false,status:'done',text:result.text}});
    } catch {
      if (this.retryRequest === controller) this.setState({lineRetry:{...retry,consent:false,status:'failed'}});
    } finally {
      clearTimeout(timer);
      if (this.retryRequest === controller) this.retryRequest = null;
    }
  }
  renderLineRetry(h,item) {
    const retry = this.state.lineRetry;
    if (!retry || item.id !== retry.itemId) return null;
    const announcement = retry.status==='checking' ? 'Checking upload status. This crop has not been sent.'
      : retry.status==='reading'
      ? 'Re-reading this crop. Canceling may not stop a provider that already received it.'
      : retry.status==='failed'
        ? 'The crop could not be read again. Compare the line with the bill and enter the values manually.'
        : retry.status==='done'
          ? 'Re-read suggestion is ready. No item values were changed.'
          : retry.offline ? 'You’re offline. This crop was not sent. Reconnect, review the crop and confirm again.'
          : retry.pauseNotice ? retry.pauseNotice+' This crop was not sent. Review the crop and confirm again to retry.' : '';
    return h('div',{className:'outgoing-preview'},
      retry.status==='preview' && h(React.Fragment,null,
        h('img',{src:retry.url,alt:'Exact JPEG crop for re-reading'}),
        h('p',null,'One re-read per bill. Only this cropped JPEG is sent to Groq or the OCR.space backup. The same privacy notices apply. Do not send if any private details are visible.'),
        h('label',{className:'item-confirm'},h('input',{id:'crop-retry-consent-' + item.id,type:'checkbox',checked:retry.consent,
          onChange:e=>this.setState({lineRetry:{...retry,consent:e.target.checked}})}),
          'I inspected this exact crop, found no private details and agree to send it for re-reading'),
        h('button',{type:'button',disabled:!retry.consent,onClick:()=>this.readLineRetry()},'Send this crop for re-reading')),
      h('p',{role:'status'},announcement),
      retry.status==='done' && h(React.Fragment,null,
        h('p',null,'Re-read suggestion. Compare it with the bill and edit the fields yourself; nothing was changed.'),
        h('pre',{className:'retry-result'},retry.text)),
      h('button',{id:'crop-retry-close-' + item.id,type:'button',onClick:()=>this.closeLineRetry()},['checking','reading'].includes(retry.status)?'Cancel crop re-reading':'Close re-read'));
  }
  updateItem(id, key, value) {
    this.reviewVersion++;
    this.setState(s => ({items:s.items.map(item => item.id === id ? {...item,[key]:value,confirmed:key === 'confirmed' ? value : false} : item),report:null,checking:false}));
  }
  valid(item) {
    return ITEM_FIELDS.every(([key])=>itemFieldValid(key,item[key]));
  }
  readyDate() {
    const {billDate,dateConfirmed} = this.state;
    return !billDate || (billDate === normalizedPrintedDate(billDate) && dateConfirmed);
  }
  validTotal() {
    return !this.state.printedTotal || enteredMoney(this.state.printedTotal);
  }
  enteredAdjustments(s = this.state) {
    return Object.fromEntries(Object.entries(s.adjustments).filter(([,value]) => value !== ''));
  }
  validAdjustments(s = this.state) {
    const entries = Object.entries(this.enteredAdjustments(s));
    return !entries.length || (!!s.printedTotal && this.validTotal() && entries.every(([key,value]) =>
      adjustmentAmountValid(key,value)));
  }
  adjustPrintedValue(key, value) {
    this.reviewVersion++;
    this.setState(s=>({adjustments:{...s.adjustments,[key]:value},adjustmentsConfirmed:false,report:null,checking:false}));
  }
  renderAdjustments(h, s) {
    if (!s.printedTotal || !this.validTotal()) return null;
    const labels = [['discount','Printed discount'],['tax','Printed tax'],
      ['other_charges','Printed other charges'],['rounding','Printed rounding']];
    const suggestions = reviewAdjustmentSuggestions(s,this.pages.length);
    const adjustmentSourcePage = this.pages.length>1 && Object.keys(suggestions).length ? s.totalSourcePage : null;
    return h('details',{className:'other-lines'}, h('summary',null,'Add printed bill adjustments'),
      h('p',null,'Only enter bill-level amounts shown separately from the item amounts. Leave the rest blank. Enter discounts as positive amounts and rounding with a minus sign if it reduces the total.'),
      adjustmentSourcePage && h('div',{className:'review-reminder'},
        h('p',null,`These OCR suggestions are from the same page as the bill’s printed total: page ${adjustmentSourcePage}.`),
        h('button',{type:'button',id:'review-source-adjustment',onClick:e=>this.seeSourcePage(adjustmentSourcePage,e.currentTarget)},
          `View adjustment source page ${adjustmentSourcePage}`)),
      ...labels.map(([key,label])=>{
        const value = s.adjustments[key] || '';
        const invalid = !!value && !adjustmentAmountValid(key,value);
        const id = 'printed-adjustment-error-' + key;
        return h('div',{key},
          h('label',{style:{display:'block',margin:'8px 0'}},label,
            h('input',{value,inputMode:key==='rounding'?'text':'decimal','aria-invalid':invalid||undefined,
              'aria-describedby':invalid?id:undefined,
              style:{display:'block',width:'100%',boxSizing:'border-box'},onChange:e=>this.adjustPrintedValue(key,e.target.value)})),
          invalid && h('p',{id,className:'review-reminder'},key==='rounding'?SIGNED_MONEY_FORMAT_NOTICE:MONEY_FORMAT_NOTICE),
          !value && suggestions[key] && h('div',{className:'review-reminder'},
            h('p',null,`OCR suggests ₹${suggestions[key]} for this bill-level ${key}. Compare it with the photo; no amount has been entered.`),
            h('button',{type:'button',onClick:()=>this.adjustPrintedValue(key,suggestions[key])},`Use OCR ${key} amount`)));
      }),
      Object.keys(this.enteredAdjustments(s)).length>0 && h('label',{className:'item-confirm'},
        h('input',{type:'checkbox',checked:s.adjustmentsConfirmed,disabled:!this.validAdjustments(s),
          onChange:e=>{this.reviewVersion++;this.setState({adjustmentsConfirmed:e.target.checked,report:null,checking:false});}}),
        'I checked these adjustments against the photo'));
  }
  async checkItems() {
    const items = this.state.items, adjustments = this.enteredAdjustments();
    if (!items?.length || this.state.tooManyRows || !items.every(item => item.confirmed && this.valid(item)) || (this.state.otherLines.length && !this.state.otherLinesReviewed) || !this.readyDate() || !this.validTotal() || (this.state.printedTotal && !this.state.totalConfirmed) || !this.validAdjustments() || (Object.keys(adjustments).length && !this.state.adjustmentsConfirmed) || this.state.checking) return;
    const submitted = {
      lines:items.map(({description,quantity,unit_price,amount,billing_unit,confirmed})=>
        ({description,quantity,unit_price,amount,billing_unit:billing_unit||null,confirmed})),
      printed_total:this.state.printedTotal||null,total_confirmed:!!this.state.printedTotal&&this.state.totalConfirmed,
      bill_date:this.state.billDate||null,date_confirmed:this.state.dateConfirmed,adjustments,
      adjustments_confirmed:this.state.adjustmentsConfirmed,
    };
    const resultExpected = {lineCount:submitted.lines.length,hasTotal:submitted.printed_total!==null,
      hasAdjustments:Object.keys(adjustments).length > 0};
    const revision = ++this.reviewVersion;
    this.abortReview();
    if (navigator.onLine === false) {
      this.setState({checking:false,reviewError:{revision,message:'You’re offline. Reconnect and check confirmed items again.'}});
      return;
    }
    const request = new AbortController();
    this.reviewRequest = request;
    const timer = setTimeout(()=>request.abort(),15000);
    const timeoutMessage = 'The bill check took too long. Your confirmed entries are still here. Check confirmed items again.';
    this.pdfJob = null; // A previous report must not hold this check’s export controls.
    this.setState({checking:true,error:'',reviewError:null,pdfPreparing:false,pdfError:'',shareNotice:'',report:null});
    try {
      const response = await fetch('/api/v1/bill-reviews',{method:'POST',signal:request.signal,
        headers:{'Content-Type':'application/json'},body:JSON.stringify(submitted)});
      const report = await response.json().catch(() => null);
      if (revision !== this.reviewVersion) return;
      if (request.signal.aborted) this.setState({reviewError:{revision,message:timeoutMessage}});
      else if (response.ok && billReviewResultUsable(report,resultExpected)) {
        if (reportMatchesConfirmedBill(report,submitted)) this.setState({report});
        else this.setState({reviewError:{revision,
          message:'Bill arithmetic did not match your confirmed entries. Your confirmed entries are still here. Check confirmed items again.'}});
      }
      else if (response.ok) this.setState({reviewError:{revision,
        message:'Bill arithmetic came back incomplete. Your confirmed entries are still here. Check confirmed items again.'}});
      else {
        const hint = response.status === 422 && typeof report?.error?.message === 'string'
          ? report.error.message : 'Bill arithmetic is unavailable right now. Check confirmed items again in a moment.';
        this.setState({reviewError:{revision,message:hint}});
      }
    } catch {
      if (revision === this.reviewVersion) this.setState({reviewError:{revision,
        message:request.signal.aborted ? timeoutMessage :
          'The connection dropped. Your confirmed entries are still here. Check confirmed items again.'}});
    }
    finally {
      clearTimeout(timer);
      if (this.reviewRequest === request) this.reviewRequest = null;
      if (revision === this.reviewVersion) this.setState({checking:false});
    }
  }
  saveReport(blob, name) {
    const url = URL.createObjectURL(blob);
    this.photoUrls.add(url);
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    document.body.appendChild(link);
    try { link.click(); }
    finally {
      link.remove();
      setTimeout(() => {if (this.photoUrls.has(url)) this.releasePhotoUrl(url);}, 1000);
    }
  }
  downloadArithmeticReport() {
    if (this.state.report) this.saveReport(new Blob([formatArithmeticReport(this.state.report)],
      {type:'text/html;charset=utf-8'}),'medifair-arithmetic-report.html');
  }
  downloadClarificationDraft() {
    const draft = formatBillClarification(this.state.report);
    if (draft) this.saveReport(new Blob([draft],{type:'text/plain;charset=utf-8'}),
      'medifair-bill-clarification-draft.txt');
  }
  async downloadPdfReport() {
    const report = this.state.report, revision = this.reviewVersion;
    if (!report || this.pdfJob) return;
    const job = {};
    this.pdfJob = job;
    this.setState({pdfPreparing:true,pdfError:''});
    const isCurrent = ()=>this.pdfJob === job && this.state.report === report && this.reviewVersion === revision;
    try {
      const pdf = await globalThis.MediFairArithmeticPdf.create(report,isCurrent);
      if (isCurrent()) this.saveReport(pdf,'medifair-arithmetic-report.pdf');
    } catch {
      if (isCurrent()) this.setState({pdfError:'The PDF could not be made on this device. Use the printable report instead.'});
    } finally {
      if (this.pdfJob === job) {
        this.pdfJob = null;
        this.setState({pdfPreparing:false});
      }
    }
  }
  shareSupported() {
    if (typeof navigator.share !== 'function' || typeof navigator.canShare !== 'function' || typeof File !== 'function')
      return false;
    try {
      return navigator.canShare({files:[new File([''], 'medifair-arithmetic-report.html',{type:'text/html'})]});
    } catch { return false; }
  }
  async shareReportFile() {
    const report = this.state.report, revision = this.reviewVersion;
    if (!report || !this.shareSupported()) return;
    const file = new File([formatArithmeticReport(report)],'medifair-arithmetic-report.html',{type:'text/html'});
    try {
      await navigator.share({title:'MediFair arithmetic report',files:[file]});
    } catch(error) {
      if (error.name !== 'AbortError' && this.reviewVersion === revision)
        this.setState({shareNotice:'Sharing was unavailable. Download the report instead.'});
    }
  }
  async copyReportSummary() {
    const report = this.state.report, revision = this.reviewVersion;
    if (!report || typeof navigator.clipboard?.writeText !== 'function') return;
    const lines = ['MediFair bill arithmetic (confirmed entries only)',
      'Entered item total: ₹' + report.total];
    if (report.printed_total !== null) lines.push('Printed total: ₹' + report.printed_total,
      'Item sum minus printed total: ₹' + report.item_sum_difference);
    if (report.adjustments) lines.push('Reconciled total: ₹' + report.reconciled_total,
      'Reconciled difference: ₹' + report.reconciled_difference);
    lines.push('Arithmetic only. No medicine prices or overcharges were assessed.');
    let shareNotice = 'Summary copied.';
    try { await navigator.clipboard.writeText(lines.join('\n')); }
    catch { shareNotice = 'Could not copy. Download the report instead.'; }
    if (this.reviewVersion === revision) this.setState({shareNotice});
  }
  renderItems() {
    const h = React.createElement, s = this.state;
    if (!s.items) return null;
    const clarification = formatBillClarification(s.report);
    const review = s.items.map(lineReview);
    const counts = new Map();
    for (const {key} of review) if (key !== null) counts.set(key,(counts.get(key)||0)+1);
    const textLines = s.text.split(/\r?\n/).map(line=>line.trim());
    const totalsToCheck = textLines.map(totalCandidate).filter(value=>value!==null);
    const dates = textLines.map(line=>line.match(DATE_ROW)).filter(Boolean);
    const questionableDate = dates.some(match=>!normalizedPrintedDate(match[1].trim()));
    return h('section',{className:'bill-items'},h('p',{className:'eyebrow'},'STEP 3 / CONFIRM ITEMS'),h('h2',{ref:this.reviewHeading,tabIndex:-1},'Check every item against your photo'),
      h('p',null,'These fields are suggestions from the OCR text, not verified bill entries. Compare every line with the edited photo, correct units and amounts, and confirm each item before checking.'),
      s.tooManyRows && h('p',{role:'alert',className:'review-limit'},'This bill has too many OCR rows for one review. Split it into smaller photos before checking.'),
      h('div',{className:'review-workspace'},
        h('div',{className:'review-photo-panel'},h('h3',null,'Edited bill photo'),
          s.reviewUrls.length > 1 && h('div',{className:'capture-tools',ref:this.reviewPageControls,role:'group','aria-label':'Review PDF pages'},
            s.reviewUrls.map((_,index)=>h('button',{type:'button',key:index,'aria-pressed':s.reviewIndex===index,
              onClick:()=>this.changeReviewPage(index)},`Review page ${index+1}`)),
            s.sourceReturn && h('button',{type:'button',onClick:()=>this.returnFromSourcePage()},'Return to linked review field')),
          h('p',null,'This is the exact image sent for reading. The reader does not locate rows, so select an area for any item you want to keep beside its fields.'),
          s.selectingItem !== null && h('div',{className:'photo-selection-note',role:'status'},`Drag over the photo area for item ${s.items.findIndex(item=>item.id===s.selectingItem)+1}.`,h('button',{type:'button',onClick:()=>{this.photoStart=null;this.setState({selectingItem:null,photoRect:null});}},'Cancel selection')),
          h('div',{className:'review-photo-frame'+(s.selectingItem!==null?' is-selecting':'')},
            h('img',{ref:this.reviewPhoto,src:s.reviewImage,alt:'Edited bill sent for reading',draggable:false,onLoad:()=>this.setState({photoReady:true}),onPointerDown:e=>{if(s.selectingItem!==null){this.photoStart=this.photoPoint(e);e.currentTarget.setPointerCapture(e.pointerId);}},onPointerMove:e=>this.photoMove(e),onPointerUp:e=>this.photoEnd(e),onPointerCancel:()=>{this.photoStart=null;this.setState({photoRect:null});}}),
            s.photoRect && h('div',{className:'review-photo-outline',style:s.photoRect,'aria-hidden':true})),
          s.provider && h('p',{className:'review-provider'},`Text reader: ${s.provider}. The photo stays in this screen's memory until you leave.`)),
        h('div',{className:'review-lines'},
          h('div',{className:'printed-total-card'},h('h3',null,'Printed bill details'),
            h('p',null,'The bill date is optional. Check any suggested date against the paper bill, or leave it blank.'),
            dates.length>1 && h('p',{className:'review-reminder'},'Several date lines were read. Enter the printed invoice date only if you can confirm it.'),
            h('label',null,'Printed bill date',h('input',{type:'date',min:'1000-01-01',max:'9999-12-31',value:s.billDate,
              onChange:e=>{this.reviewVersion++;this.setState({billDate:e.target.value,dateSourcePage:null,dateConfirmed:false,report:null,checking:false});}})),
            s.dateSourcePage && h('button',{type:'button',id:'review-source-date',onClick:e=>this.seeSourcePage(s.dateSourcePage,e.currentTarget)},
              `View printed date on page ${s.dateSourcePage}`),
            s.billDate && h('label',{className:'item-confirm'},
              h('input',{type:'checkbox',checked:s.dateConfirmed,disabled:s.billDate!==normalizedPrintedDate(s.billDate),
                onChange:e=>{this.reviewVersion++;this.setState({dateConfirmed:e.target.checked,report:null,checking:false});}}),
              'I checked the printed date against the bill'),
            h('h3',null,'Printed total'),
            h('p',null,'Optional. Use the total printed on the bill. The comparison only adds the item amounts you entered; taxes, discounts or other charges can explain a difference.'),
            totalsToCheck.length > 1 && h('p',{className:'review-reminder'},'The reader found multiple totals. Check the full printed bill total; MediFair won’t pick a total for you.'),
            totalsToCheck.length === 1 && totalsToCheck[0] === '' && !textLines.some(line=>BALANCE_TOTAL_ROW.test(line)) && h('p',{className:'review-reminder'},
              'The printed total could not be read reliably. Check the bill and enter the total yourself if it is clear.'),
            textLines.some(line=>BALANCE_TOTAL_ROW.test(line)) && h('p',{className:'review-reminder'},
              'An amount due or payable can be the balance after a payment. Check the original bill for its full printed total.'),
            textLines.some(line=>UNCLEAR_DUE_ROW.test(line)) && h('p',{className:'review-reminder'},
              'A line may be the amount due, but its label is unclear. Check the bill and enter the printed total yourself; nothing was filled in.'),
            s.summaryHints?.map(({summary,detail})=>h('p',{key:summary,className:'review-reminder'},
              `Page ${summary} is labelled as a summary and shows the same total as itemised page ${detail}. Compare the pages before entering the full printed bill total. No charges were removed.`)),
            questionableDate && h('p',{className:'review-reminder'},'The bill date may be unreadable or invalid. Check it against the original; no date is inferred.'),
            s.totalSource && h('p',{className:'raw-line'},`OCR line: ${s.totalSource}`),
            s.totalSourcePage && h('button',{type:'button',id:'review-source-total',onClick:e=>this.seeSourcePage(s.totalSourcePage,e.currentTarget)},
              `View printed total on page ${s.totalSourcePage}`),
            h('label',null,'Printed bill total',h('input',{value:s.printedTotal,inputMode:'decimal','aria-invalid':!this.validTotal()||undefined,
              'aria-describedby':this.validTotal()?undefined:'printed-total-error',onChange:e=>{this.reviewVersion++;this.setState({printedTotal:e.target.value,totalSource:'',totalSourcePage:null,totalConfirmed:false,adjustments:e.target.value?s.adjustments:{},adjustmentsConfirmed:false,report:null,checking:false});}})),
            !this.validTotal() && h('p',{id:'printed-total-error',className:'review-reminder'},MONEY_FORMAT_NOTICE),
            s.printedTotal && h('label',{className:'item-confirm'},h('input',{type:'checkbox',checked:s.totalConfirmed,disabled:!this.validTotal(),onChange:e=>{this.reviewVersion++;this.setState({totalConfirmed:e.target.checked,report:null,checking:false});}}),'I checked the printed total against the photo'), this.renderAdjustments(h,s)),
          s.items.length===0 && h('section',{className:'review-limit','aria-labelledby':'no-itemised-charges'},
            h('h3',{id:'no-itemised-charges'},'No itemised charges were recognised'),
            h('p',null,'This can be a summary bill or a reading error. A total alone is not enough to check individual charges.'),
            h('p',null,'If the original only lists totals, ask the billing desk for an itemised bill with descriptions, quantities and amounts. If you can read the lines on the original, add and confirm them manually.')),
          h('div',{className:'review-count'},h('strong',null,`${s.items.length} item${s.items.length===1?'':'s'} to review`),h('span',null,`${s.items.filter(item=>item.confirmed).length} confirmed`)),
          h('div',{className:'item-list'},s.items.map((item,index)=>{
            const {key,invalid,expected} = review[index];
            const repeated = counts.get(key) > 1;
            const warningId = 'review-warnings-' + item.id;
            const errorId = key=>`review-error-${item.id}-${key}`;
            const field = (key,label)=>{
              const invalidField = !itemFieldValid(key,item[key]);
              return h('label',{key},label,h('input',{id:key==='description'?'item-description-' + item.id:undefined,value:item[key],maxLength:key==='description'?300:undefined,
                inputMode:key==='description'?undefined:'decimal','aria-invalid':invalidField||undefined,
                'aria-describedby':invalidField?errorId(key):undefined,onChange:e=>this.updateItem(item.id,key,e.target.value)}));
            };
            const checkColumns = item.ambiguousColumns && invalid.length>0;
            return h('fieldset',{key:item.id,className:'bill-item','aria-describedby':invalid.length||repeated||expected!==null?warningId:undefined},h('legend',null,`Item ${index+1}`),
            (invalid.length>0 || repeated || expected!==null) && h('ul',{id:warningId,className:'review-reminder'},
              checkColumns && h('li',null,'This line has an extra number before the last three values. Check the photo and enter the item fields yourself.'),
              ...invalid.map(([key,label])=>h('li',{key,id:errorId(key)},`${label}: ${ITEM_FORMAT_NOTICES[key]}`)),
              repeated && h('li',null,'Possible repeated row. Compare against the bill or page summary. Keep it if it is a separate charge.'),
              expected!==null && h('li',null,`Quantity × unit price rounds to ₹${expected}. Check this amount and any printed discount; this is not an overcharge finding.`)),
            item.sourcePage && h('p',{className:'raw-line'},`Read from page ${item.sourcePage}`),
            item.sourcePage && h('button',{type:'button',id:`review-source-item-${item.id}`,onClick:e=>this.seeSourcePage(item.sourcePage,e.currentTarget)},
              `View source page ${item.sourcePage}`),
            item.photoCrop ? h('img',{className:'item-photo-crop',src:item.photoCrop,alt:`Photo area for item ${index+1}`}) : h('p',{className:'item-photo-empty'},'Use the full photo or attach the matching area.'),
            h('button',{type:'button',disabled:!s.photoReady,onClick:()=>{this.setState({selectingItem:item.id,keyboardCrop:null,photoRect:null,error:''});this.reviewPhoto.current?.scrollIntoView({block:'center'});}},`Select photo area for item ${index+1}`),
            this.renderKeyboardCrop(h,s,item.id,index),
            item.photoCrop && h('button',{id:'crop-retry-open-' + item.id,type:'button',disabled:this.retryUsed||!this.cropBlobs.has(item.photoCrop)||
              this.cropBlobs.get(item.photoCrop).size>1000000,onClick:()=>this.openLineRetry(item)},'Re-read this photo area'),
            this.renderLineRetry(h,item),
            item.raw && h('p',{className:'raw-line'},`OCR line: ${item.raw}`),
            field(...ITEM_FIELDS[0]),
            h('div',{className:'item-numbers'},ITEM_FIELDS.slice(1).map(([key,label])=>field(key,label))),
            h('label',null,'Billing unit as printed (optional)',h('select',{className:'billing-unit-select',
              value:item.billing_unit||'',onChange:e=>this.updateItem(item.id,'billing_unit',e.target.value)},
              h('option',{value:''},'Not specified or unclear'),
              Object.entries(BILLING_UNIT_LABELS).map(([key,label])=>h('option',{key,value:key},label)))),
            h('label',{className:'item-confirm'},h('input',{type:'checkbox',checked:item.confirmed,disabled:!this.valid(item),onChange:e=>this.updateItem(item.id,'confirmed',e.target.checked)}),'I checked this item against the photo'),
            h('button',{type:'button',onClick:()=>this.removeReviewItem(item.id)},`Remove item ${index+1}`));})),
          s.otherLines.length>0 && h('details',{className:'other-lines'},h('summary',null,`${s.otherLines.length} other OCR line${s.otherLines.length===1?'':'s'} to inspect`),
            h('p',null,'These lines were not suggested as items. Check for missed medicines or charges; totals and headings can stay here.'),
            s.otherLines.map(({raw,sourcePage},index)=>h('div',{key:index,className:'other-line'},
              h('div',null,h('span',null,raw),sourcePage&&h('p',{className:'raw-line'},`Read from page ${sourcePage}`)),
              h('button',{type:'button',disabled:s.items.length>=100,onClick:()=>this.addReviewItem(index)},`Add line ${index+1} as item`))),
            h('label',{className:'item-confirm'},h('input',{type:'checkbox',checked:s.otherLinesReviewed,onChange:e=>{this.reviewVersion++;this.setState({otherLinesReviewed:e.target.checked,report:null,checking:false});}}),'I checked the other OCR lines for missed items')),
          s.otherLines.length>0 && !s.otherLinesReviewed && h('p',{className:'review-reminder'},'Open the other OCR lines and mark them reviewed before checking.'),
          h('div',{className:'review-actions'},h('button',{id:'add-missing-item',disabled:s.items.length>=100,onClick:()=>this.addReviewItem()},'Add missing item'),
            h('button',{disabled:s.checking||s.tooManyRows||!s.items.length||!s.items.every(item=>item.confirmed&&this.valid(item))||(s.otherLines.length&&!s.otherLinesReviewed)||!this.readyDate()||!this.validTotal()||(s.printedTotal&&!s.totalConfirmed)||!this.validAdjustments(s)||(Object.keys(this.enteredAdjustments(s)).length&&!s.adjustmentsConfirmed),onClick:()=>this.checkItems()},s.checking?'Checking...':'Check confirmed items')))),
      h('p',{id:'bill-review-status',role:'status',className:'bill-review-status'},
        s.checking ? 'Checking confirmed bill amounts…' :
          s.reviewError?.revision === this.reviewVersion ? s.reviewError.message :
          s.report ? 'Bill arithmetic is ready below.' : ''),
      s.report && h('section',{className:'review-results'},h('h2',null,'Bill arithmetic'),h('p',null,`Source: ${s.report.source} \u00b7 Checked ${s.report.checked_on}`),
        s.report.bill_date && h('p',null,`Confirmed bill date: ${s.report.bill_date}`),
        h('p',null,`Entered item total: \u20b9${s.report.total}`),h('ul',null,s.report.lines.map((line,index)=>h('li',{key:index},h('strong',null,line.description),arithmeticBadge(h,line.difference),
          Object.hasOwn(BILLING_UNIT_LABELS,line.billing_unit) && h('p',null,`Confirmed unit: ${BILLING_UNIT_LABELS[line.billing_unit]}`),h('div',null,`Quantity \u00d7 unit price: \u20b9${line.expected_amount} \u00b7 Entered amount: \u20b9${line.amount} \u00b7 Difference: \u20b9${line.difference}`)))),
        s.report.printed_total === null && h('p',null,'Printed total: ',arithmeticBadge(h,null)),
        s.report.printed_total !== null && h('div',{className:'printed-total-result'},
          h('p',null,s.report.adjustments ? 'Compared after confirmed adjustments: ' : 'Compared with entered item sum: ',
            arithmeticBadge(h,s.report.adjustments ? s.report.reconciled_difference : s.report.item_sum_difference)),h('p',null,`Printed bill total: \u20b9${s.report.printed_total}`),h('p',null,`Item sum minus printed total: \u20b9${s.report.item_sum_difference}`),s.report.adjustments && h('div',null,
          h('ul',null,Object.entries(PRINTED_ADJUSTMENT_LABELS).filter(([key])=>key in s.report.adjustments)
            .map(([key,label])=>h('li',{key},`${label}: ₹${s.report.adjustments[key]}`))),
          h('p',null,`Reconciled total: ₹${s.report.reconciled_total}`),
          h('p',null,`Reconciled total minus printed total: ₹${s.report.reconciled_difference}`)),
          h('p',null,s.report.total_comparison_scope)),
        h('p',null,'A difference is a question to check, not a confirmed overcharge. Discounts, taxes, rounding or pack units may explain it.'),
        h('div',{className:'capture-tools'},
          h('button',{type:'button',disabled:s.pdfPreparing,onClick:()=>this.downloadPdfReport()},
            s.pdfPreparing?'Preparing PDF…':'Download PDF report'),
          h('button',{type:'button',onClick:()=>this.downloadArithmeticReport()},'Download printable report'),
          this.shareSupported() && h('button',{type:'button',onClick:()=>this.shareReportFile()},'Share report file'),
          typeof navigator.clipboard?.writeText === 'function' &&
            h('button',{type:'button',onClick:()=>this.copyReportSummary()},'Copy arithmetic summary')),
        clarification && h('details',{className:'other-lines'},h('summary',null,'Preview clarification letter draft'),
          h('p',null,'Check the draft and edit it before sharing. It contains confirmed totals or item positions, not item names. Nothing is sent.'),
          h('p',{style:{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}},clarification),
          h('button',{type:'button',onClick:()=>this.downloadClarificationDraft()},'Download letter draft')),
        s.shareNotice && h('p',{role:'status'},s.shareNotice),
        s.pdfError && h('p',{role:'status'},s.pdfError),
        h('p',null,'Both downloads contain confirmed entries, not the bill photo or raw text. Use the printable report for selectable text or a screen reader. Keep downloaded reports private.'),
        h('h3',null,'Medicine price comparison not available'),h('p',null,'No verified reference price or medicine match has been established for these entries. We have not assessed government ceilings, market savings or medicine alternatives.')));
  }
  render() {
    const h = React.createElement, s = this.state;
    const multi = s.pagePreviews.length > 1;
    const previewReady = multi ? s.pagePreviews.every(Boolean) : !!s.preparedImage;
    return h('section',{className:'bill-capture'},
      h('header',null,h('button',{onClick:this.props.onBack},'Back'),
        h('div',{className:'capture-brand'},h('strong',null,'MediFair'),h(ReleaseVersion)),
        (s.ready||s.busy||s.text) && h('button',{type:'button',ref:this.clearButton,onClick:()=>this.openClearDialog()},'Clear bill')),
      h('dialog',{ref:this.clearDialog,'aria-labelledby':'clear-upload-title','aria-describedby':'clear-upload-note',
        onClose:()=>this.clearButton.current?.focus()},
        h('h2',{id:'clear-upload-title'},'Clear uploaded bill?'),
        h('p',{id:'clear-upload-note'},'This removes the bill images, text, edits and results from this screen. It cannot undo an upload that already reached the reader or delete files you downloaded.'),
        h('div',{className:'capture-tools'},
          h('button',{type:'button',ref:this.keepButton,onClick:()=>this.clearDialog.current.close()},'Keep bill'),
          h('button',{type:'button',onClick:()=>this.clearBill()},'Clear this bill'))),
      h('div',{className:'capture-layout'},
        h('div',null,h('p',{className:'eyebrow'},'STEP 2 / BILL PHOTO'),h('h1',null,'Hide your personal details'),
          h('p',null,'Choose a clear itemised bill photo or a PDF of up to five pages (8 MB per file). Handwritten prescriptions are not supported. Drag over names, phone numbers, IDs and other personal details to permanently black them out in the upload.'),
          h('div',{className:'capture-inputs'},
            h('label',null,'Choose bill photo or PDF',h('input',{type:'file',ref:this.filePicker,accept:'image/jpeg,image/png,image/heic,image/heif,.heic,.heif,application/pdf,.pdf',disabled:s.busy,onChange:e=>this.choose(e)})),
            h('label',null,'Take bill photo',h('input',{type:'file',accept:'image/jpeg,image/png,image/heic,image/heif,.heic,.heif',capture:'environment',disabled:s.busy,onChange:e=>this.choose(e,false)}))),
          multi && h('div',{className:'capture-tools','aria-label':'Edit PDF pages'},
            s.pagePreviews.map((_,index)=>h('button',{type:'button',key:index,'aria-pressed':s.pageIndex===index,
              disabled:s.busy,onClick:()=>this.changePage(index)},`Page ${index+1}`))),
          multi && h('p',null,`Editing page ${s.pageIndex+1} of ${s.pagePreviews.length}. Redact and preview each page before sending.`),
          s.ready && h('div',{className:'capture-tools'},h('button',{type:'button',disabled:s.busy,onClick:()=>this.rotate()},'Rotate right'),h('button',{type:'button',disabled:s.busy,onClick:()=>this.setState({cropMode:!s.cropMode,cropRect:null,blackoutBounds:null,error:''})},s.cropMode?'Cancel crop':'Crop photo')),
          this.renderKeyboardBlackout(h,s),
          s.cropMode && h('p',{role:'status'},'Drag across the photo to select the area to keep.'),
          h('div',{className:'capture-canvas-wrap',hidden:!s.ready},
            h('canvas',{ref:this.canvas,'aria-label':s.cropMode?'Bill preview. Drag to crop.':'Bill preview. Drag to black out personal details.',onPointerDown:e=>{if(!s.busy){this.start=this.point(e);e.currentTarget.setPointerCapture(e.pointerId);}},onPointerMove:e=>{if(s.cropMode&&this.start){const end=this.point(e), c=this.canvas.current, left=Math.min(this.start[0],end[0]), top=Math.min(this.start[1],end[1]);this.setState({cropRect:{left:(left/c.width*100)+'%',top:(top/c.height*100)+'%',width:(Math.abs(end[0]-this.start[0])/c.width*100)+'%',height:(Math.abs(end[1]-this.start[1])/c.height*100)+'%'}});}},onPointerUp:e=>this.redact(e),onPointerCancel:()=>{this.start=null;this.setState({cropRect:null});}}),
            s.cropMode&&s.cropRect&&h('div',{className:'crop-outline',style:s.cropRect,'aria-hidden':true}),
            !s.cropMode&&validBlackoutBounds(s.blackoutBounds)&&h('div',{className:'crop-outline', 'aria-hidden':true,
              style:{left:s.blackoutBounds[0]+'%',top:s.blackoutBounds[1]+'%',
                width:(s.blackoutBounds[2]-s.blackoutBounds[0])+'%',height:(s.blackoutBounds[3]-s.blackoutBounds[1])+'%'}})),
          s.ready && h('button',{type:'button',disabled:s.busy,onClick:()=>this.rejectDocument()},'This is a prescription or not an itemised bill'),
          s.ready && h('p',null,'To undo redactions, choose the original file again. You can also redact it with your device’s photo editor before selecting it.')),
        h('aside',null,h('h2',null,'Review before sending'),
          h('p',null,'First inspect every exact JPEG that will leave your device. The redactions are permanent in the JPEGs; the original file is not uploaded. Groq reads them first and OCR.space may receive it if Groq cannot. Groq may log inputs and outputs for troubleshooting or abuse monitoring for up to 30 days, unless required by law to keep them longer. OCR.space says it deletes uploaded documents after processing. ',
            h('a',{href:'https://console.groq.com/docs/your-data',target:'_blank',rel:'noopener noreferrer'},'Groq data policy'),' · ',
            h('a',{href:'https://ocr.space/privacypolicy',target:'_blank',rel:'noopener noreferrer'},'OCR.space privacy policy')),
          h('button',{type:'button',disabled:!s.ready||s.busy,onClick:()=>this.preview()},'Preview exact image'),
          s.previewUrl && h('div',{className:'outgoing-preview'},h('img',{src:s.previewUrl,alt:'Exact image to be sent for reading'}),h('p',null,'Check every visible name, ID and other detail before you agree. Editing the photo requires a new preview.')),
          multi && h('div',{className:'outgoing-preview outgoing-pages'},s.pagePreviews.map((entry,index)=>entry &&
            h('figure',{key:index},h('img',{src:entry.url,alt:`Exact image for page ${index+1}`}),h('figcaption',null,`Page ${index+1}`)))),
          h('label',{className:'capture-consent'},h('input',{type:'checkbox',checked:s.consent,disabled:!previewReady||s.busy,onChange:e=>this.setState({consent:e.target.checked})}),'I checked every exact image, hid personal details, and agree to send these itemised bill images (not a prescription) to Groq or OCR.space for text reading.'),
          h('button',{className:'capture-primary',disabled:!previewReady||!s.consent||s.busy,onClick:()=>this.read()},s.busy?'Reading bill…':s.retryable?'Retry reading':'Read redacted bill'),
          s.busy && h('button',{type:'button',className:'cancel-reading',onClick:()=>this.cancelReading()},'Cancel reading'),
          h('p',{role:'status'},s.busy?s.readPhase:s.error),
          (s.text || this.originalPdfRead) && h('div',null,h('h2',null,'Check the extracted text'),
            h('textarea',{ref:this.ocrInput,'aria-label':'Extracted bill text',value:s.text,
              onChange:e=>this.editReadText(e.target.value)}),
            h('p',null,multi
              ?'Check the reading against every page. Keep each separate charge. Correct only confirmed reading mistakes; compare possible repeats with the original before removing anything.'
              :'Correct any reading mistakes, then prepare the item list. Keep each item on its own line.'),
            this.originalPdfRead && !s.pageLineStarts && s.items===null && h('div',null,
              h('p',null,'Restore replaces the text you typed with the original PDF reading and its page links. It does not send the bill again.'),
              h('button',{type:'button',disabled:s.busy,onClick:()=>this.restorePdfReading()},'Restore original PDF reading')),
            h('button',{disabled:!s.text.trim()||s.busy,onClick:()=>this.prepare()},'Prepare bill items')))),
      this.renderItems(), h(HospitalRoomCheck,{key:s.hospitalReset}));
  }
}
