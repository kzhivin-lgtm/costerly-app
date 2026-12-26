import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium } from 'playwright';
import { chromeOptions, reportPath } from './support.mjs';

const python = process.env.VIRTUAL_ENV ? resolve(process.env.VIRTUAL_ENV, 'bin/python') : resolve('.venv/bin/python');
const fixture = JSON.parse(execFileSync(python, ['tests/ui/processing_fixture.py'], { encoding: 'utf8' }));
const browser = await chromium.launch(chromeOptions);
const results = [];
const errors = [];
const upload = '<div class="upload-screen-active"><section data-testid="stFileUploaderDropzone"><input type="file"></section></div>';
async function boot(width = 1280) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', route => route.abort());
  await page.route('http://localhost/processing-fixture', route => route.fulfill({ contentType: 'text/html', body: '<html></html>' }));
  await page.goto('http://localhost/processing-fixture');
  await page.clock.install({ time: new Date('2026-11-29T10:00:00Z') });
  await page.clock.pauseAt(new Date('2026-11-29T10:00:01Z'));
  await page.setContent(fixture.styles + upload + '<div id="reference-header" style="position:absolute;left:-10000px">' + fixture.referenceHeader + '</div>' + '<div id="stage-source" style="display:none"></div>' +
    '<div id="unrelated" class="custom-progress-track"><div class="custom-progress-fill is-running"></div></div>' + fixture.script);
  await page.locator('input[type=file]').setInputFiles({ name: 'drawing.pdf', mimeType: 'application/pdf', buffer: Buffer.from('offline fixture') });
  await page.locator('#costerly-upload-processing-shell').waitFor();
  await page.evaluate(() => { window.fixtureFill = document.querySelector('#costerly-upload-processing-shell .custom-progress-fill'); });
  return page;
}
async function stage(page, name) {
  await page.evaluate(markup => {
    document.querySelector('#stage-source').innerHTML = markup;
    const node = document.querySelector('#stage-source .post-upload-stage');
    node.dataset.processingStageStartedAtMs = String(Date.now());
  }, fixture.stages[name]);
}
async function progress(page) {
  return page.evaluate(() => Number.parseFloat(document.querySelector('#costerly-upload-processing-shell .custom-progress-fill').style.width));
}
try {
  for (const width of [1280, 390, 320]) {
    const page = await boot(width);
    const layout = await page.locator('#costerly-upload-processing-shell').evaluate(shell => {
      const caption = shell.querySelector('.post-upload-subtitle');
      const timer = shell.querySelector('.post-upload-stage__timer');
      const a = getComputedStyle(caption), b = getComputedStyle(timer);
      const ink = node => {const r=node.querySelector('.workflow-title-mark img').getBoundingClientRect();return {left:r.left+r.width*19.4823/120,gap:node.querySelector('.workflow-title-text').getBoundingClientRect().left-r.left-r.width*105/120};};
      const mark=ink(shell.querySelector('h1')), referenceMark=ink(document.querySelector('#reference-header h1'));
      const typography = node => {const s=getComputedStyle(node);return {font:s.fontFamily,size:s.fontSize,weight:s.fontWeight,color:s.color,line:s.lineHeight};};
      return { title: shell.querySelector('h1').textContent, text: shell.textContent,
        alignment:{mark,referenceGap:referenceMark.gap,axis:caption.getBoundingClientRect().left,progress:shell.querySelector('.custom-progress-track').getBoundingClientRect().left},
        heading:typography(shell.querySelector('h1')),reference:typography(document.querySelector('#reference-header h1')),
        marks:shell.querySelectorAll('h1 .workflow-title-mark img[src^="data:image/svg+xml"]').length,
        caption: { font: a.fontFamily, size: a.fontSize, weight: a.fontWeight, color: a.color },
        timer: { font: b.fontFamily, size: b.fontSize, weight: b.fontWeight, color: b.color },
        inline: timer.parentElement === caption,
        fills: shell.querySelectorAll('.custom-progress-fill').length,
        fill: getComputedStyle(shell.querySelector('.custom-progress-fill')).backgroundColor,
        track: getComputedStyle(shell.querySelector('.custom-progress-track')).backgroundColor,
        unrelated: getComputedStyle(document.querySelector('#unrelated')).backgroundColor,
        right: caption.getBoundingClientRect().right, width: innerWidth };
    });
    assert.equal(layout.title, 'Reading your file…');
    assert.equal(layout.marks, 1);
    assert(Math.abs(layout.alignment.mark.left-layout.alignment.axis)<1,JSON.stringify(layout.alignment));
    assert(Math.abs(layout.alignment.mark.left-layout.alignment.progress)<1,JSON.stringify(layout.alignment));
    assert(Math.abs(layout.alignment.mark.gap-layout.alignment.referenceGap)<.1,JSON.stringify(layout.alignment));
    assert.deepEqual(layout.heading, layout.reference);
    assert.match(layout.text, /Detecting objects for the estimate/);
    assert(!/RFQ|Elapsed|\(F /.test(layout.text), JSON.stringify(layout));
    assert.deepEqual(layout.caption, layout.timer);
    assert.equal(layout.caption.size, '18px');
    assert.equal(layout.inline, true);
    assert.equal(layout.fills, 1);
    assert.equal(layout.fill, 'rgb(128, 73, 198)');
    assert.equal(layout.track, 'rgb(226, 220, 233)');
    assert.equal(layout.unrelated, 'rgb(216, 90, 90)', 'Processing CSS must not recolor another screen');
    assert(layout.right <= layout.width, JSON.stringify(layout));
    assert.equal(await progress(page), 0);
    await stage(page, 'pre_fusion');
    await page.clock.runFor(8000);
    const beforePlan = await progress(page);
    assert(beforePlan > 0 && beforePlan < 24);
    await stage(page, 'discovery_1');
    await page.clock.runFor(29000);
    const tailStart = await progress(page);
    await page.clock.runFor(7800);
    const tailEnd = await progress(page);
    assert(tailEnd - tailStart > 0.5, `Slow stage must keep moving: ${tailStart} -> ${tailEnd}`);
    assert(tailEnd < 100 * 38 / 60, 'Cannot spend the following unfinished stage');
    const beforeReceipt = await progress(page);
    await stage(page, 'membership_review');
    const afterReceipt = await progress(page);
    assert(afterReceipt - beforeReceipt < 0.25, `Receipt must not jump: ${beforeReceipt} -> ${afterReceipt}`);
    await page.clock.runFor(1000);
    assert(await progress(page) > afterReceipt);
    assert(await page.evaluate(() => window.fixtureFill === document.querySelector('#costerly-upload-processing-shell .custom-progress-fill')));
    const elapsed = await page.locator('#costerly-upload-processing-shell [data-processing-elapsed-label]').textContent();
    assert.match(elapsed, /^\d\d:\d\d$/);
    await page.screenshot({ path: reportPath(`processing-${width}.png`) });
    results.push({ width, layout, beforePlan, tailStart, tailEnd, beforeReceipt, afterReceipt, elapsed });
    await page.close();
  }

  // Late coverage work and a stale batch receipt must not pin the bar.
  const recovery = await boot();
  await stage(recovery, 'pre_fusion');
  await recovery.clock.runFor(12000);
  await stage(recovery, 'discovery_1');
  await recovery.evaluate(() => {
    const n = document.querySelector('#stage-source .post-upload-stage');
    const plan = JSON.parse(n.dataset.processingPlan);
    plan.stages.splice(1, 1, ...[1, 2, 3].map(i => ({id: 'discovery_' + i, expected_seconds: 48})));
    plan.remaining = {discovery_1: [194, 168], discovery_2: [168, 152], discovery_3: [152, 138],
      visual_check: [128, 90], membership_review: [90, 67]};
    n.dataset.processingPlan = JSON.stringify(plan);
  });
  let last = await progress(recovery), unchanged = 0;
  for (const [id, seconds] of [['discovery_1',22], ['discovery_2',15], ['discovery_3',13],
      ['coverage',8], ['discovery_1',5], ['visual_check',40], ['role_check',14], ['membership_review',25]]) {
    await recovery.evaluate(id => {
      const n = document.querySelector('#stage-source .post-upload-stage');
      n.dataset.processingStageId = id;
      n.dataset.processingStageStartedAtMs = String(Date.now());
    }, id);
    for (let i = 0; i < seconds; i++) {
      await recovery.clock.runFor(1000);
      const current = await progress(recovery);
      assert(current > last && current - last < 3 && current < 99, JSON.stringify({id,last,current}));
      unchanged = Math.floor(current) === Math.floor(last) ? unchanged + 1 : 0;
      assert(unchanged < 7, 'Stalled integer percentage in ' + id);
      last = current;
    }
  }
  await recovery.close();
  results.push('Late coverage and stale Discovery receipts retain forward motion and bounded tick gaps.');

  const dense = await boot();
  await stage(dense, 'pre_fusion'); await dense.clock.runFor(8000);
  await stage(dense, 'discovery_1'); await dense.clock.runFor(24000);
  await stage(dense, 'membership_review'); await dense.clock.runFor(8000);
  let prior = await progress(dense);
  for (const id of ['registry_assembly', 'pre_fusion', 'registry_assembly', 'registry_done', 'saving']) {
    await stage(dense, 'membership_review');
    await dense.evaluate(id => {
      const node = document.querySelector('#stage-source .post-upload-stage');
      node.dataset.processingStageId = id;
      if (id === 'pre_fusion') node.dataset.processingRunToken = 'remount';
    }, id);
    await dense.clock.runFor(4000);
    const now = await progress(dense);
    assert(now > prior && now < 99, 'Local review or remount stalled/regressed: ' + [id, prior, now]);
    prior = now;
  }
  await dense.close();

  const multiple = await boot();
  await stage(multiple, 'pre_fusion'); await multiple.clock.runFor(8000);
  await stage(multiple, 'discovery_1');
  await multiple.evaluate(() => {
    const node = document.querySelector('#stage-source .post-upload-stage');
    const plan = JSON.parse(node.dataset.processingPlan);
    plan.stages.splice(1, 1, { id: 'discovery_1', expected_seconds: 15 }, { id: 'discovery_2', expected_seconds: 15 });
    node.dataset.processingPlan = JSON.stringify(plan);
    node.appendChild(document.createElement('span'));
  });
  await multiple.clock.runFor(5000);
  const firstBatch = await progress(multiple);
  await multiple.evaluate(() => { const node = document.querySelector('#stage-source .post-upload-stage'); node.dataset.processingStageId = 'discovery_2'; node.appendChild(document.createElement('span')); });
  assert((await progress(multiple)) - firstBatch < 0.25);
  await multiple.clock.runFor(2000);
  assert(await progress(multiple) > firstBatch);
  assert(await progress(multiple) < 100 * 38 / 60);
  results.push('Multiple Discovery batches retain their own stage ranges without a receipt jump.');
  await multiple.close();

  // Extra review and persistence must still have room after registry assembly.
  const long = await boot();
  await stage(long, 'pre_fusion');
  await long.evaluate(() => {
    document.querySelector('#stage-source .post-upload-stage').dataset.processingPageCount = '11';
  });
  await long.clock.runFor(42000);
  await stage(long, 'discovery_1');
  const timeline = [];
  for (const [id, seconds] of [['discovery_1',15], ['discovery_2',2], ['visual_check',23],
      ['membership_review',24], ['registry_assembly',16], ['focus',26], ['registry_done',7], ['saving',19]]) {
    await long.evaluate(id => {
      const node = document.querySelector('#stage-source .post-upload-stage');
      const ids = ['pre_fusion', 'discovery_1', 'discovery_2', 'membership_review',
        'registry_assembly', 'saving', 'file_review_handoff'];
      const stages = ids.map((id, i) => ({id, expected_seconds: [42,33,28,22,4,2,3][i]}));
      node.dataset.processingPlan = JSON.stringify({stages});
      node.dataset.processingStageId = id;
      node.appendChild(document.createElement('span'));
    }, id);
    await long.clock.runFor(seconds * 1000);
    const value = await progress(long);
    assert(value < 98 && value > (timeline.at(-1) || 0), JSON.stringify({id, value, timeline}));
    timeline.push(value);
  }
  assert(timeline[2] > 38 && timeline[2] < 60 && timeline[4] < 80 &&
    timeline[6] < 94 && timeline[7] > 90, JSON.stringify(timeline));
  await long.close();

  // Sparse callbacks must consume the same wall time as ordinary ticks.
  const background = await boot();
  const regular = await boot();
  for (const page of [background, regular]) {
    await stage(page, 'discovery_1');
    await page.evaluate(() => {
      const stage = document.querySelector('#stage-source .post-upload-stage');
      const plan = JSON.parse(stage.dataset.processingPlan);
      plan.stages.forEach(s => { s.expected_seconds *= 5; });
      stage.dataset.processingPlan = JSON.stringify(plan);
      stage.dataset.processingStageId = 'membership_review';
      stage.appendChild(document.createElement('span'));
      window.numbers = [];
      window.addEventListener('message', ({data}) => {
        if (data?.type === 'costerly:detection-progress') window.numbers.push(data.value);
      });
    });
    await page.clock.runFor(4000);
  }
  await background.evaluate(() => {
    Object.defineProperty(document, 'hidden', { value: true, configurable: true });
    window.Worker = undefined; // policy fallback
    document.dispatchEvent(new Event('visibilitychange'));
  });
  for (const gap of [62000, 60000]) {
    const start = await progress(background);
    await background.clock.fastForward(gap);
    await regular.clock.runFor(gap);
    const now = await progress(background);
    const expected = await progress(regular);
    const messages = await background.evaluate(() => window.numbers);
    assert(now > start + 4 && now < 99 && Math.abs(now - expected) < 2, JSON.stringify({start, now, expected}));
    assert.equal(messages.at(-1), Math.floor(now));
    assert(!messages.includes('complete'));
    results.push({gap, start, now, expected});
  }
  await background.close();
  await regular.close();

  // Simulate a hidden tab whose final Processing DOM node was replaced before a frame.
  const hidden = await boot();
  await stage(hidden, 'membership_review');
  await hidden.clock.runFor(2000);
  await hidden.evaluate(() => {
    window.clockCount = 0;
    window.Worker = class extends Worker {
      constructor(...args) { super(...args); window.clockCount++; }
      terminate() { window.clockCount--; super.terminate(); }
    };
    Object.defineProperty(document, 'hidden', { value: true, configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  assert.equal(await hidden.evaluate(() => window.clockCount), 1);
  // Freeze page timers. Only the worker can advance the numeric signal.
  await hidden.clock.setSystemTime(new Date('2026-11-29T10:00:09Z'));
  const beforeWakeup = await progress(hidden);
  for (let i = 0; i < 40 && (await progress(hidden)) === beforeWakeup; i++)
    await hidden.waitForTimeout(100);
  assert((await progress(hidden)) > beforeWakeup);
  for (const value of [false, true]) {
    await hidden.evaluate(value => {
      Object.defineProperty(document, 'hidden', { value, configurable: true });
      document.dispatchEvent(new Event('visibilitychange'));
    }, value);
    assert.equal(await hidden.evaluate(() => window.clockCount), Number(value));
  }
  await hidden.evaluate(() => {
    window.receipts = [];
    window.addEventListener('message', ({ data }) => {
      if (data?.type === 'costerly:detection-progress' && data.value === 'complete')
        window.receipts.push(data.runId);
    });
    document.querySelector('#stage-source').replaceChildren();
    document.querySelector('.upload-screen-active').remove();
    document.body.insertAdjacentHTML('beforeend', `
      <div id="costerly-file-review-screen-active"></div><div class="st-key-costerly_header_controls"><button>New</button><button>Profile</button></div>
      <div class="file-review-summary-card-marker" data-file-review-run-id="current"></div>
      <div class="file-review-detected-title" data-review-ready="current" data-processing-run-token="old">Items</div>`);
  });
  // Drain the posted messages without advancing the page clock.
  const backgroundReceipts = () => hidden.evaluate(() => new Promise(resolve => {
    function drain({ data }) {
      if (data !== 'flush-fixture') return;
      window.removeEventListener('message', drain);
      resolve(window.receipts);
    }
    window.addEventListener('message', drain);
    window.postMessage('flush-fixture', '*');
  }));
  assert.deepEqual(await backgroundReceipts(), []);
  await hidden.evaluate(() => {
    const title = document.querySelector('.file-review-detected-title');
    title.dataset.processingRunToken = 'processing-fixture-1';
    title.appendChild(document.createElement('span'));
  });
  assert.deepEqual(await backgroundReceipts(), ['current']);
  assert.equal(await hidden.evaluate(() => window.clockCount), 0);
  await hidden.evaluate(() => {
    document.body.insertAdjacentHTML('beforeend', `
      <div class="st-key-file_review_metadata_row_project"><div class="file-review-label" data-working></div>
        <div data-testid="stTextInput"><input value="Unknown"></div></div>
      <div class="st-key-file_review_object_row_1"><div class="file-review-preview-slot" data-working></div>
        <div data-testid="stTextInput"><input aria-label="Object name" value="Object 01"></div></div>`);
  });
  const displays = () => hidden.evaluate(() => Array.from(document.querySelectorAll('[data-testid=stTextInput]'),
    el => [getComputedStyle(el, '::after').content, el.querySelector('input').value]));
  assert.deepEqual(await displays(), [['"working..."', 'Unknown'], ['"working..."', 'Object 01']]);
  await hidden.evaluate(() => document.querySelector('[aria-label="Object name"]').focus());
  assert.equal((await displays())[1][0], 'none');
  await hidden.evaluate(() => {
    document.activeElement.blur();
    document.querySelectorAll('[data-working]').forEach(el => el.removeAttribute('data-working'));
  });
  assert.deepEqual(await displays(), [['none', 'Unknown'], ['none', 'Object 01']]);
  await hidden.close();
  results.push("File Review confirms the current upload without a final stage. Pending labels preserve editable values.");

  const page = await boot();
  await stage(page, 'pre_fusion'); await page.clock.runFor(8000);
  await stage(page, 'discovery_1'); await page.clock.runFor(6000);
  const beforeFast = await progress(page);
  await stage(page, 'membership_review');
  assert((await progress(page)) - beforeFast < 0.25, 'Fast completed stage must not teleport the bar');
  await page.clock.runFor(2000);
  assert(await progress(page) > 63, 'Catch-up must not strand a short file');

  await page.evaluate(() => {
    window.reviewReceipts = [];
    window.addEventListener('message', ({data}) => {
      if (data?.type === 'costerly:detection-progress' && data.value === 'complete')
        window.reviewReceipts.push([data.cycleId, data.runId]);
    });
  });
  await stage(page, 'complete');
  await page.clock.runFor(220);
  await page.evaluate(() => {
    document.querySelector('.upload-screen-active').remove();
    const review = document.createElement('div'); review.id = 'review';
    review.innerHTML = '<div id="costerly-file-review-screen-active"></div><div class="file-review-summary-card-marker" data-file-review-run-id="stale-run"></div><div class="file-review-detected-title">Items</div><div class="st-key-costerly_header_controls"><button>New Estimate</button><button>Profile</button></div>';
    document.body.appendChild(review);
  });
  await page.clock.runFor(780);
  assert.deepEqual(await page.evaluate(() => window.reviewReceipts), []);
  assert(await progress(page) < 100, 'Stale review DOM must not confirm completion');
  assert.equal(await page.locator('#costerly-upload-processing-shell').count(), 1);
  await page.evaluate(() => { document.querySelector('.file-review-summary-card-marker').dataset.fileReviewRunId = 'processing-run-1'; document.querySelector('#review').appendChild(document.createElement('span')); });
  await page.clock.runFor(300);
  assert.equal(await page.locator('#costerly-upload-processing-shell').count(), 0);
  assert.equal(await page.evaluate(() => window.__costerlyProcessingElapsedTimerV5), null);
  const receipts = await page.evaluate(() => window.reviewReceipts);
  assert.equal(receipts.length, 1);
  assert.match(receipts[0][0], /^[a-f0-9-]{36}$/);
  assert.equal(receipts[0][1], 'processing-run-1');
  results.push('Matching File Review readiness alone releases completion; stale run stays covered.');

  await page.evaluate(upload => { document.querySelector('#review').remove(); document.querySelector('#stage-source').innerHTML = ''; document.body.insertAdjacentHTML('beforeend', upload); }, upload);
  // Streamlit installs the controller again when the user returns to Upload.
  await page.evaluate(srcdoc => new Promise(resolve => {
    const guard = document.createElement('iframe');
    guard.hidden = true;
    guard.onload = resolve;
    guard.srcdoc = srcdoc;
    document.body.appendChild(guard);
  }), fixture.script);
  await page.locator('input[type=file]').setInputFiles({ name: 'second.pdf', mimeType: 'application/pdf', buffer: Buffer.from('second fixture') });
  assert.equal(await page.locator('#costerly-upload-processing-shell').count(), 1, 'Second upload after remount');
  assert.equal(await progress(page), 0);
  await stage(page, 'pre_fusion');
  await page.clock.runFor(5000);
  await stage(page, 'discovery_1');
  await page.clock.runFor(6000);
  assert.equal(await page.locator('#costerly-upload-processing-shell').count(), 1, 'Second shell cleared by stale callback');
  const beforeRerender = await progress(page);
  assert(beforeRerender > 0);
  await page.evaluate(() => document.querySelector('#stage-source').replaceChildren());
  await page.clock.runFor(1500);
  assert(await progress(page) >= beforeRerender, 'Missing stage must not clear progress');
  await stage(page, 'membership_review');
  await page.clock.runFor(2000);
  assert(await progress(page) >= beforeRerender, 'Stage change must not roll progress back');
  await stage(page, 'failed'); await page.clock.runFor(200);
  assert.equal(await page.locator('#costerly-upload-processing-shell').count(), 0);
  assert.equal(await page.evaluate(() => window.__costerlyProcessingElapsedTimerV5), null);
  results.push('Second upload resets to zero; failure stops the timer and releases the shell.');
  await page.close();

  // Recovery never exposes a stale run or resubmits the RFQ.
  for (const outcome of ['access', 'timeout']) {
    const stalled = await boot();
    await stalled.evaluate(() => {
      window.completed = 0;
      window.addEventListener('message', e => {
        if (e.data?.type === 'costerly:detection-progress' && e.data.value === 'complete') window.completed++;
      });
    });
    await stage(stalled, 'complete');
    await stalled.clock.runFor(120);
    if (outcome === 'access') {
      await stalled.evaluate(() => document.body.insertAdjacentHTML('beforeend',
        '<div class="st-key-retry_workflow_access"><button>Reopen project</button></div>'));
      await stalled.clock.runFor(300);
      assert.equal(await stalled.locator('#costerly-upload-processing-shell').count(), 0);
      assert(await stalled.getByRole('button', {name:'Reopen project'}).isVisible());
    } else {
      await stalled.clock.fastForward(16000);
      await stalled.clock.runFor(100);
      const retry = stalled.getByRole('button', {name:'Reopen File Review'});
      assert(await retry.isVisible());
      assert.equal(await stalled.locator('#costerly-upload-processing-shell .custom-progress-fill').count(), 0);
    }
    assert.equal(await stalled.evaluate(() => window.__costerlyProcessingElapsedTimerV5), null);
    assert.equal(await stalled.evaluate(() => window.completed), 0);
    if (outcome === 'timeout') {
      await stalled.route('**/processing-fixture?*', route => route.fulfill({contentType:'text/html',body:'restored'}));
      const navigation = stalled.waitForURL('**/processing-fixture?*', {timeout:5000});
      await stalled.getByRole('button', {name:'Reopen File Review'}).click({timeout:3000});
      await navigation;
      const params = new URL(stalled.url()).searchParams;
      assert.equal(params.get('screen'), 'file_review');
      assert.equal(params.get('run_id'), 'processing-run-1');
    }
    results.push('File Review ' + outcome + ' stops the timer and offers recovery without a new upload.');
    await stalled.close();
  }

  const sample = await boot();
  await sample.evaluate(() => {
    const origin = location.origin;
    const started = Date.now() - performance.timeOrigin;
    const entries = performance.getEntriesByType.bind(performance);
    performance.getEntriesByType = kind => kind === 'resource' ? [
      {name: origin + '/_stcore/upload_file/stale', startTime: started - 2500, responseEnd: started - 500},
      {name: 'https://other.invalid/_stcore/upload_file/other', startTime: started, responseEnd: started + 70},
      {name: origin + '/_stcore/upload_file/opaque', startTime: started + 15, responseEnd: started + 155},
    ] : entries(kind);
    window.addEventListener('message', e => {
      if (e.data?.type === 'costerly:transition-stage' && e.data.transition === 'upload_to_processing')
        window.sampleUploadTiming = e.data.uploadTiming;
    });
  });
  await sample.clock.runFor(300);
  await stage(sample, 'pre_fusion');
  await sample.clock.runFor(500);
  const timing = await sample.evaluate(() => window.sampleUploadTiming);
  assert.equal(timing.upload_requests, 1);
  assert.equal(timing.transferAndServerMs, 140);
  assert.equal(timing.selectionToRequestMs, 15);
  assert(timing.responseToProcessingMs >= 145);
  assert(Object.values(timing).every(Number.isFinite));
  await sample.close();
  results.push('Only durations from the current upload enter transition telemetry.');

  const pending = await boot(); await pending.clock.runFor(46000);
  assert.equal(await pending.locator('#costerly-upload-processing-shell').count(), 0);
  assert.equal(await pending.evaluate(() => window.__costerlyProcessingElapsedTimerV5), null);
  results.push('Unconfirmed upload retains the existing actionable timeout recovery.');
  await pending.close();
  assert.deepEqual(errors, []);
  writeFileSync(reportPath('processing.json'), JSON.stringify({ results, errors }, null, 2));
  console.log('Processing contract passed:', results.length, 'controlled scenarios');
} finally { await browser.close(); }
