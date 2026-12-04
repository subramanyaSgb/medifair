/* Local A4 export of confirmed arithmetic. No photos, fonts or data are fetched. */
(() => {
  'use strict';

  const PAGE = {width:595, height:842, margin:42, bottom:788, scale:2};
  const CONTENT = PAGE.width - 2 * PAGE.margin;
  const FONT = '"Noto Sans", "Noto Sans Kannada", "Noto Sans Devanagari", Arial, sans-serif';
  const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
  const MONEY = /^-?\d{1,14}\.\d{2}$/;
  const ADJUSTMENTS = {
    discount:'Discount', tax:'Tax', other_charges:'Other charges', rounding:'Rounding',
  };
  const INK = '#15201c', SECONDARY = '#43554f', GREEN = '#0e5e50', BORDER = '#c1d0ca';
  const LIMITATION = 'Arithmetic only. A difference is a question to check, not a confirmed overcharge. '
    + 'Medicine prices, government ceilings and alternatives are not assessed.';
  const graphemes = typeof Intl.Segmenter === 'function'
    ? new Intl.Segmenter(undefined, {granularity:'grapheme'}) : null;

  function checkedAmount(value) {
    if (typeof value !== 'string' || !MONEY.test(value)) throw new TypeError('Incomplete arithmetic report.');
    return value[0] === '-' ? '-₹' + value.slice(1) : '₹' + value;
  }

  // Copy only the approved response fields before any asynchronous canvas work.
  function reviewData(report) {
    if (!report || report.source !== 'User-confirmed bill entries'
        || typeof report.checked_on !== 'string' || !ISO_DATE.test(report.checked_on)
        || (report.bill_date != null && (typeof report.bill_date !== 'string' || !ISO_DATE.test(report.bill_date)))
        || !Array.isArray(report.lines) || !report.lines.length || report.lines.length > 100) {
      throw new TypeError('A confirmed arithmetic report is required.');
    }
    const summary = [['Entered item total', checkedAmount(report.total)]];
    if (report.printed_total != null) {
      summary.push(['Printed bill total', checkedAmount(report.printed_total)],
        ['Item sum minus printed total', checkedAmount(report.item_sum_difference)]);
      if (report.adjustments) {
        for (const [key,label] of Object.entries(ADJUSTMENTS)) {
          if (Object.hasOwn(report.adjustments, key)) summary.push([label, checkedAmount(report.adjustments[key])]);
        }
        summary.push(['Reconciled total', checkedAmount(report.reconciled_total)],
          ['Reconciled total minus printed total', checkedAmount(report.reconciled_difference)]);
      }
    } else {
      if (report.adjustments) throw new TypeError('Adjustments require a printed total.');
      summary.push(['Printed bill total', 'Not compared']);
    }
    const lines = report.lines.map((line,index) => {
      if (!line || typeof line.description !== 'string' || !line.description.trim()
          || Array.from(line.description).length > 300) {
        throw new TypeError('Incomplete confirmed item.');
      }
      const BILLING_UNIT_LABELS = {individual:'Individual unit', pack:'Pack', other:'Other printed unit'};
      return {
        label:(index + 1) + '. ' + line.description.replace(/\s+/gu, ' ').trim()
          + (Object.hasOwn(BILLING_UNIT_LABELS,line.billing_unit) ? ' (' + BILLING_UNIT_LABELS[line.billing_unit] + ')' : ''),
        amounts:['expected_amount','amount','difference'].map(key => checkedAmount(line[key])),
      };
    });
    return {checkedOn:report.checked_on, billDate:report.bill_date, summary, lines};
  }

  function font(ctx, size, weight = 400) {
    ctx.font = weight + ' ' + size + 'px ' + FONT;
  }

  function wrapText(ctx, text, width) {
    const results = [];
    let line = '';
    const fits = value => ctx.measureText(value).width <= width;
    for (let word of text.split(' ')) {
      const joined = line ? line + ' ' + word : word;
      if (fits(joined)) {
        line = joined;
        continue;
      }
      if (line) results.push(line);
      if (!fits(word)) {
        const pieces = graphemes ? Array.from(graphemes.segment(word), entry => entry.segment) : Array.from(word);
        let part = '';
        for (const piece of pieces) {
          if (part && !fits(part + piece)) {
            results.push(part);
            part = '';
          }
          part += piece;
        }
        word = part;
      }
      line = word;
    }
    if (line) results.push(line);
    return results;
  }

  function drawText(ctx, value, x, y, size, color = INK, weight = 400) {
    font(ctx, size, weight);
    ctx.fillStyle = color;
    ctx.fillText(value, x, y);
  }

  function stroke(ctx, y, x = PAGE.margin, width = CONTENT) {
    ctx.strokeStyle = BORDER;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + width, y);
    ctx.stroke();
  }

  function paginate(ctx, data) {
    font(ctx, 10.5);
    const caveat = wrapText(ctx, LIMITATION, CONTENT);
    const caveatTop = data.billDate ? 145 : 129;
    const summaryTop = caveatTop + 6 + 15 * caveat.length;
    const summaryHeight = 32 + data.summary.length * 20;
    const pages = [{first:true, rows:[], summaryTop, caveatTop, caveat, summaryHeight}];
    let cursor = summaryTop + summaryHeight + 36;
    font(ctx, 12, 600);
    for (const record of data.lines) {
      const text = wrapText(ctx, record.label, CONTENT - 20);
      const height = 49 + text.length * 16;
      if (cursor + height > PAGE.bottom) {
        pages.push({first:false, rows:[]});
        cursor = data.billDate ? 166 : 150;
      }
      pages.at(-1).rows.push({...record, text, y:cursor, height});
      cursor += height;
    }
    return pages;
  }

  function renderPage(ctx, data, page, index, count) {
    const x = PAGE.margin;
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, PAGE.width, PAGE.height);
    ctx.textBaseline = 'top';
    drawText(ctx, 'MEDIFAIR   /   CONFIRMED BILL REVIEW', x, 40, 10.5, GREEN, 700);
    drawText(ctx, 'Bill arithmetic report', x, 63, 27, INK, 700);
    drawText(ctx, 'User-confirmed bill entries   ·   Checked ' + data.checkedOn, x, 103, 11, SECONDARY);

    if (data.billDate) drawText(ctx, 'Confirmed bill date: ' + data.billDate, x, 119, 11, SECONDARY);
    if (page.first) {
      page.caveat.forEach((line,i) => drawText(ctx, line, x, page.caveatTop + i * 15, 10.5, SECONDARY));
      const top = page.summaryTop, height = page.summaryHeight;
      ctx.fillStyle = '#f1f6f3';
      ctx.fillRect(x, top, CONTENT, height);
      drawText(ctx, 'TOTALS AND CONFIRMED ADJUSTMENTS', x + 12, top + 10, 10, GREEN, 700);
      data.summary.forEach(([label,value], i) => {
        const baseline = top + 31 + i * 20;
        stroke(ctx, baseline - 3, x + 12, CONTENT - 24);
        drawText(ctx, label, x + 12, baseline, 10.8, INK, 600);
        ctx.textAlign = 'right';
        drawText(ctx, value, x + CONTENT - 12, baseline, 10.8);
        ctx.textAlign = 'left';
      });
      drawText(ctx, 'CONFIRMED ITEM AMOUNTS', x, top + height + 15, 10, GREEN, 700);
    } else {
      drawText(ctx, 'CONFIRMED ITEM AMOUNTS   /   CONTINUED', x, data.billDate ? 146 : 130, 10, GREEN, 700);
    }

    const columns = ['Quantity × unit price','Entered amount','Difference'];
    page.rows.forEach(row => {
      stroke(ctx, row.y);
      row.text.forEach((line,i) => drawText(ctx, line, x + 10, row.y + 8 + i * 16, 12, INK, 600));
      columns.forEach((label,i) => {
        const columnX = x + 10 + i * (CONTENT - 20) / 3;
        const base = row.y + 8 + row.text.length * 16 + 5;
        drawText(ctx, label, columnX, base, 9.5, SECONDARY);
        drawText(ctx, row.amounts[i], columnX, base + 15, 11, INK, 700);
      });
    });

    stroke(ctx, 798);
    drawText(ctx, 'MediFair  |  Arithmetic only. Keep this report private.', x, 808, 9.5, SECONDARY);
    ctx.textAlign = 'right';
    drawText(ctx, 'Page ' + (index + 1) + ' / ' + count, PAGE.width - x, 808, 9.5, SECONDARY);
    ctx.textAlign = 'left';
  }

  function jpegBytes(canvas) {
    return new Promise((resolve,reject) => canvas.toBlob(blob => {
      if (!blob || blob.type !== 'image/jpeg') {
        reject(new Error('JPEG canvas export is unavailable.'));
        return;
      }
      blob.arrayBuffer().then(buffer => resolve(new Uint8Array(buffer)), reject);
    }, 'image/jpeg', 0.91));
  }

  function buildPdf(jpegs, width, height) {
    const encoder = new TextEncoder();
    const parts = [];
    const offsets = [0];
    let byteLength = 0;
    const add = chunk => {
      const bytes = typeof chunk === 'string' ? encoder.encode(chunk) : chunk;
      parts.push(bytes);
      byteLength += bytes.length;
    };
    const addObject = (body, stream) => {
      const id = offsets.length;
      offsets.push(byteLength);
      add(id + ' 0 obj\n' + body + '\n');
      if (stream) {
        add('stream\n');
        add(stream);
        add('\nendstream\n');
      }
      add('endobj\n');
    };

    add('%PDF-1.4\n');
    add(new Uint8Array([0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]));
    addObject('<< /Type /Catalog /Pages 2 0 R >>');
    addObject('<< /Type /Pages /Count ' + jpegs.length + ' /Kids ['
      + jpegs.map((_,i) => (3 + 3 * i) + ' 0 R').join(' ') + '] >>');
    jpegs.forEach((jpeg,i) => {
      const image = 4 + 3 * i, content = 5 + 3 * i;
      addObject('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + PAGE.width + ' ' + PAGE.height + ']'
        + ' /Resources << /XObject << /Im0 ' + image + ' 0 R >> >> /Contents ' + content + ' 0 R >>');
      addObject('<< /Type /XObject /Subtype /Image /Width ' + width + ' /Height ' + height
        + ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + jpeg.length + ' >>', jpeg);
      const operations = encoder.encode('q\n' + PAGE.width + ' 0 0 ' + PAGE.height + ' 0 0 cm\n/Im0 Do\nQ\n');
      addObject('<< /Length ' + operations.length + ' >>', operations);
    });

    const xref = byteLength;
    add('xref\n0 ' + offsets.length + '\n0000000000 65535 f \n');
    offsets.slice(1).forEach(offset => add(String(offset).padStart(10, '0') + ' 00000 n \n'));
    add('trailer\n<< /Size ' + offsets.length + ' /Root 1 0 R >>\nstartxref\n' + xref + '\n%%EOF\n');
    return new Blob(parts, {type:'application/pdf'});
  }

  async function create(report, isCurrent = () => true) {
    const data = reviewData(report);
    const canvas = document.createElement('canvas');
    canvas.width = PAGE.width * PAGE.scale;
    canvas.height = PAGE.height * PAGE.scale;
    const ctx = canvas.getContext('2d', {alpha:false});
    if (!ctx) throw new Error('Canvas report rendering is unavailable.');
    ctx.scale(PAGE.scale, PAGE.scale);
    try {
      const pages = paginate(ctx, data);
      const images = [];
      for (const [index,page] of pages.entries()) {
        if (!isCurrent()) return null;
        renderPage(ctx, data, page, index, pages.length);
        images.push(await jpegBytes(canvas));
      }
      return isCurrent() ? buildPdf(images, canvas.width, canvas.height) : null;
    } finally {
      canvas.width = 0;
      canvas.height = 0;
    }
  }

  globalThis.MediFairArithmeticPdf = Object.freeze({create});
})();
