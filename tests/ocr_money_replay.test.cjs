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
  assert.ok(state.otherLines.includes('TOTAL 1,2.00'));
});

test('does not pick a valid total over another visibly labelled malformed total', () => {
  const state = prepare('SYNTHETIC ITEM 2 10.00 20.00\nTOTAL 20.00\nNET PAYABLE 1,2.00');
  assert.equal(state.printedTotal, '');
  assert.ok(state.otherLines.includes('NET PAYABLE 1,2.00'));
});
