// FR-10–15: run the actual browser review parser on fictional OCR text.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const app = fs.readFileSync(path.join(__dirname, '../public/assets/capture.js'), 'utf8');
function prepare(text) {
  return JSON.parse(vm.runInNewContext(app + `
    const view = {state:{text}, nextItem:1, reviewVersion:0,
      abortLineRetry(){}, clearItemPhotos(){}, setState(data){this.state = data;}};
    BillCapture.prototype.prepare.call(view);
    JSON.stringify(view.state);
  `, {React:{Component:class {}}, text}));
}

test('retains Western and Indian grouping only when commas are well placed', () => {
  const state = prepare('SYNTHETIC ITEM 1 1,234.56 1,234.56\nOTHER ITEM 1 1,23,456.78 1,23,456.78\nTOTAL ₹1,24,691.34');
  assert.deepEqual(state.items.map(row => [row.unit_price,row.amount,row.confirmed]),
    [['1234.56','1234.56',false], ['123456.78','123456.78',false]]);
  assert.equal(state.printedTotal, '124691.34');
  assert.equal(state.totalConfirmed, false);
});

test('a malformed amount is left for review rather than joined into a number', () => {
  const state = prepare('FAKE ITEM 1 12,34.50 1,,234.50\nOTHER ITEM 1 100 1,0\nTOTAL 1,2.00');
  assert.deepEqual(state.items.map(row => [row.quantity,row.unit_price,row.amount,row.confirmed]),
    [['','','',false],['','','',false]]);
  assert.match(state.items[0].raw, /12,34\.50/);
  assert.equal(state.printedTotal, '');
  assert.ok(state.otherLines.map(row => row.raw).includes('TOTAL 1,2.00'));
});

test('does not pick a valid total over another visibly labelled malformed total', () => {
  const state = prepare('SYNTHETIC ITEM 2 10.00 20.00\nTOTAL 20.00\nNET PAYABLE 1,2.00');
  assert.equal(state.printedTotal, '');
  assert.ok(state.otherLines.map(row => row.raw).includes('NET PAYABLE 1,2.00'));
});

test('does not turn a signed or accounting-style total into a positive charge', () => {
  for (const raw of ['TOTAL -10.00', 'TOTAL - 10.00', 'TOTAL (10.00)',
    'TOTAL ₹−10.00', 'TOTAL Rs. (10.00)', 'TOTAL: +10.00']) {
    const state = prepare('SYNTHETIC ITEM 1 10.00 10.00\n' + raw);
    assert.equal(state.printedTotal, '', raw);
    assert.ok(state.otherLines.map(row => row.raw).includes(raw), raw);
  }
});

test('a signed OCR total prevents choosing a different positive total', () => {
  const state = prepare('SYNTHETIC ITEM 1 10.00 10.00\nTOTAL 10.00\nNET PAYABLE ₹−10.00');
  assert.equal(state.printedTotal, '');
  assert.equal(state.totalConfirmed, false);
});

test('only offers unique explicitly labeled unsigned bill-level tax and discount totals', () => {
  const suggest = text => JSON.parse(vm.runInNewContext(
    app + '\nJSON.stringify(suggestedBillAdjustments(text));', {React:{Component:class {}},text}
  ));
  assert.deepEqual(suggest('ITEM 1 25.00 25.00\nTOTAL TAX: ₹2.00\nTOTAL DISCOUNT: Rs. 1.00\nTOTAL 26.00'),
    {tax:'2.00',discount:'1.00'});
  assert.deepEqual(suggest('CGST 1.50\nSGST 1.50\nTAX 3.00\nDISCOUNT 2.00'), {});
  assert.deepEqual(suggest('TOTAL TAX 1.25\nTOTAL TAX UNREADABLE\nTOTAL DISCOUNT (2.00)'), {});
  assert.deepEqual(suggest('TOTAL TAX 1.25\nTOTAL TAX 1.25\nTOTAL DISCOUNT -2.00'), {});
  assert.deepEqual(suggest('TOTAL TAX 1,2.00\nTOTAL DISCOUNT 5%'), {});
});

test('preserves the printed sign only for a clearly labeled rounding amount', () => {
  const suggest = text => JSON.parse(vm.runInNewContext(
    app + '\nJSON.stringify(suggestedBillAdjustments(text));', {React:{Component:class {}},text}
  ));
  assert.deepEqual(suggest('ROUND OFF: ₹−0.02'), {rounding:'-0.02'});
  assert.deepEqual(suggest('ROUNDING +0.01'), {rounding:'+0.01'});
  assert.deepEqual(suggest('ROUND OFF -0.02\nROUNDING UNCLEAR'), {});
  assert.deepEqual(suggest('ROUNDING (0.02)\nTOTAL TAX -0.02'), {});
});

test('a name starting with rounding is not mistaken for a bill adjustment', () => {
  const state = prepare('ROUNDING TEST 1.005 1.00 1.01\nROUNDING -0.01\nTOTAL 1.00');
  assert.deepEqual(state.items.map(row=>row.description), ['ROUNDING TEST']);
  assert.ok(state.otherLines.some(row=>row.raw==='ROUNDING -0.01'));
});

test('a multi-page adjustment requires one explicit whole-bill total and the same source page', () => {
  const suggest = (s,pageCount=2) => JSON.parse(vm.runInNewContext(
    app+'\nJSON.stringify(reviewAdjustmentSuggestions(s,pageCount));', {React:{Component:class{}},s,pageCount}
  ));
  const state = {
    text:'TEST ITEM 2 10.00 20.00\n\nTOTAL TAX 2.00\nTOTAL DISCOUNT 1.00\nGRAND TOTAL 21.00',
    pageLineStarts:[0,2],totalSourcePage:2,totalSource:'GRAND TOTAL 21.00'
  };
  assert.deepEqual(suggest(state), {tax:'2.00',discount:'1.00'});
  assert.deepEqual(suggest({...state,totalSource:'TOTAL 21.00'}), {});
  assert.deepEqual(suggest({...state,totalSourcePage:null}), {});
  assert.deepEqual(suggest({...state,pageLineStarts:null}), {});
  const repeated = {...state,text:'TOTAL TAX 2.00\n\nTOTAL TAX 2.00\nTOTAL DISCOUNT 1.00\nGRAND TOTAL 21.00'};
  assert.deepEqual(suggest(repeated), {discount:'1.00'});
  const otherPage = {...state,text:'TOTAL TAX 2.00\n\nNET PAYABLE 22.00',totalSource:'NET PAYABLE 22.00'};
  assert.deepEqual(suggest(otherPage), {});
});

test('leaves extra numeric columns for manual review instead of shifting a quantity or rate', () => {
  const state = prepare(
    'SAMPLE ITEM 3 10.00 12.00 30.00\n' +
    'OTHER SAMPLE 4 7.25 29.00\n' +
    'SAMPLE 500 MG 2 8.25 16.50\n' +
    'NAME ENDING IN A NUMBER 500 1 10.00 10.00'
  );
  assert.deepEqual(state.items.map(row=>[row.description,row.quantity,row.unit_price,row.amount,row.confirmed]),
    [['SAMPLE ITEM 3 10.00 12.00 30.00','','','',false],
      ['OTHER SAMPLE','4','7.25','29.00',false],
      ['SAMPLE 500 MG','2','8.25','16.50',false],
      ['NAME ENDING IN A NUMBER 500 1 10.00 10.00','','','',false]]);
});

test('does not choose a legible total over another explicitly unreadable total', () => {
  for (const raw of ['NET PAYABLE: UNREADABLE', 'GRAND TOTAL', 'TOTAL [ILLEGIBLE]',
    'TOTAL ₹', 'GRAND TOTAL 20.000', 'TOTAL: O.00']) {
    const state = prepare('SYNTHETIC ITEM 1 20.00 20.00\nTOTAL 20.00\n' + raw);
    assert.equal(state.printedTotal, '', raw);
    assert.equal(state.totalConfirmed, false, raw);
    assert.ok(state.otherLines.some(row=>row.raw===raw), raw);
  }
});

test('does not mistake named subtotals, tax, discounts or item counts for competing totals', () => {
  const state = prepare('SYNTHETIC ITEM 1 20.00 20.00\nTOTAL TAX 2.00\nTOTAL DISCOUNT 1.00\n' +
    'TOTAL ITEMS 1\nSUBTOTAL 20.00\nTOTAL (IN WORDS) TWENTY ONE\nGRAND TOTAL 21.00');
  assert.equal(state.printedTotal, '21.00');
  assert.equal(state.totalConfirmed, false);
});

test('accepts explicitly labelled invoice and bill totals only as unconfirmed suggestions', () => {
  for (const label of ['INVOICE TOTAL: ₹20.00', 'BILL TOTAL Rs. 20.00']) {
    const state=prepare('FICTITIOUS ITEM 2 10.00 20.00\n' + label);
    assert.equal(state.printedTotal, '20.00', label);
    assert.equal(state.totalConfirmed, false, label);
    assert.equal(state.totalSource, label);
    assert.equal(state.items.length, 1);
  }
});

test('keeps amount-due and settlement lines out of items and never chooses between them and an invoice total', () => {
  for (const label of ['AMOUNT DUE: ₹8.00', 'TOTAL AMOUNT DUE 8.00', 'TOTAL PAYABLE 8.00']) {
    const state=prepare('FICTITIOUS ITEM 2 10.00 20.00\nINVOICE TOTAL 20.00\n' + label);
    assert.equal(state.printedTotal, '', label);
    assert.equal(state.totalConfirmed, false);
    assert.deepEqual(state.items.map(row=>row.description), ['FICTITIOUS ITEM']);
    assert.ok(state.otherLines.some(row=>row.raw===label), label);
    assert.equal(prepare(label).printedTotal, '', label);
  }
});

test('does not promote settlement entries to items or hide a longer item description', () => {
  const state=prepare('AMOUNT DUE SAMPLE 2 10.00 20.00\nINVOICE TOTAL 20.00\n' +
    'AMOUNT PAID Rs. 10.00\nAMOUNT TENDERED 15.00\nCHANGE GIVEN 5.00');
  assert.equal(state.printedTotal, '20.00');
  assert.deepEqual(state.items.map(row=>row.description), ['AMOUNT DUE SAMPLE']);
  assert.equal(state.otherLines.length, 4);
});
