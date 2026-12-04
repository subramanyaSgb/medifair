// FR-60–66; runs offline with `node --test tests/report_export.test.cjs`.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

test('arithmetic export escapes supplied text and omits unconfirmed/private data', () => {
  const capture = fs.readFileSync(path.join(__dirname, '../public/assets/capture.js'), 'utf8');
  const report = {
    source: 'User-confirmed bill entries',
    checked_on: '2026-12-03',
    total: '20.00',
    printed_total: null,
    scope: 'Arithmetic only.',
    lines: [{description: '<img src="https://example.invalid">', amount: '20.00',
      expected_amount: '19.00', difference: '1.00', raw: 'Do not export raw OCR'}],
    reviewImage: 'Do not export the bill photo',
  };
  const html = vm.runInNewContext(capture + '\nformatArithmeticReport(report);', {
    React: {Component: class {}}, report,
  });
  assert.match(html, /lang="en"/);
  assert.match(html, /Arithmetic only\./);
  assert.match(html, /₹20\.00/);
  assert.match(html, /No printed total was compared/);
  assert.match(html, /Medicine price comparison not available/);
  assert.match(html, /&lt;img src=&quot;https:\/\/example\.invalid&quot;&gt;/);
  assert.doesNotMatch(html, /<img\s|Do not export/);
});

test('clarification draft only raises unresolved arithmetic from a confirmed report', () => {
  const capture = fs.readFileSync(path.join(__dirname, '../public/assets/capture.js'), 'utf8');
  const format = report => vm.runInNewContext(capture + '\nformatBillClarification(report);', {
    React: {Component: class {}}, report,
  });
  const report = {source:'User-confirmed bill entries', bill_date:'2024-02-29', total:'24.00',
    printed_total:'21.00', item_sum_difference:'3.00', lines:[{description:'A private medicine',difference:'0.00'}]};
  const draft = format(report);
  assert.match(draft, /Subject: Request to clarify bill totals/);
  assert.match(draft, /2024-02-29/);
  assert.match(draft, /₹24\.00.*₹21\.00/s);
  assert.match(draft, /tax, discount and rounding/);
  assert.match(draft, /not a claim of overcharging/);
  assert.doesNotMatch(draft, /private medicine/);
  assert.equal(format({...report,adjustments:{discount:'-3.00'},reconciled_total:'21.00',reconciled_difference:'0.00'}),null);
  assert.equal(format({...report,source:'OCR guess'}),null);
  assert.equal(format({...report,printed_total:null,item_sum_difference:null}),null);
  assert.match(format({...report,printed_total:null,lines:[{description:'Do not disclose',difference:'-1.00'}]}),
    /check the quantity, unit price and line amount for item 1/i);
});

test('arithmetic labels distinguish a match, a difference and no input without color', () => {
  const capture = fs.readFileSync(path.join(__dirname, '../public/assets/capture.js'), 'utf8');
  const status = value => vm.runInNewContext(capture + '\narithmeticStatus(value);', {
    React: {Component: class {}}, value,
  });
  assert.match(status('0.00').label, /No arithmetic difference/);
  assert.match(status('-0.00').label, /No arithmetic difference/);
  assert.match(status('0.01').label, /Difference to review/);
  assert.match(status('-1.00').label, /Difference to review/);
  assert.match(status(null).label, /Not compared/);
  assert.notEqual(status('0.00').icon, status('0.01').icon);
});

test('a labelled summary can prompt comparing the same total on one detail page', () => {
  const capture = fs.readFileSync(path.join(__dirname, '../public/assets/capture.js'), 'utf8');
  const check = (rows, items, totals) => vm.runInNewContext(capture +
    '\nJSON.stringify(summaryDetailHints(rows,items,totals));', {React:{Component:class{}},rows,items,totals});
  const row = (raw,sourcePage) => ({raw,sourcePage});
  const rows = [row('HOSPITAL BILL',1),row('CHARGE SUMMARY:',1),row('TOTAL 20.00',1),
    row('FICTIONAL SERVICE 2 10.00 20.00',2),row('NET PAYABLE 20',2)];
  const items = [{sourcePage:2,description:'FICTIONAL SERVICE',quantity:'2',unit_price:'10.00',amount:'20.00'}];
  const totals = [{sourcePage:1,value:'20.00'},{sourcePage:2,value:'20'}];
  assert.deepEqual(JSON.parse(check(rows,items,totals)), [{summary:1,detail:2}]);
  assert.equal(check(rows,[...items,{sourcePage:1}],totals), '[]');
  assert.equal(check(rows,[{sourcePage:2,description:'unknown OCR line'}],totals), '[]');
  assert.equal(check(rows,items,[...totals,{sourcePage:2,value:'20.00'}]), '[]');
  assert.equal(check(rows.map(r=>({...r,sourcePage:null})),items,totals), '[]');
  assert.equal(check(rows.filter(r=>!r.raw.includes('SUMMARY')),items,totals), '[]');
  assert.equal(check(rows,items,[totals[0],{sourcePage:2,value:'20.01'}]), '[]');
});
