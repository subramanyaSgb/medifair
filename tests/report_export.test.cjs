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
