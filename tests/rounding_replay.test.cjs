// The browser's early arithmetic cue must agree with half-up API rounding.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

test('browser flags a difference at half a paise, not just below', () => {
  const app = fs.readFileSync(path.join(__dirname, '../public/assets/capture.js'), 'utf8');
  for (const [quantity,expected] of [['0.004',null], ['0.005','0.01'], ['0.006','0.01']]) {
    const item = {description:'Fictional item',quantity,unit_price:'1.00',amount:'0.00'};
    const actual = vm.runInNewContext(app + '\nlineReview(item).expected;', {React:{Component:class {}},item});
    assert.equal(actual, expected, quantity);
  }
});
