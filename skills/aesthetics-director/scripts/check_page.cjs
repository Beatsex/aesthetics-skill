#!/usr/bin/env node
// Render-check for a generated HTML page. Prints a short text report (cheap to read, no screenshot needed)
// and exits 1 when a hard error is found.
//
//   node check_page.cjs page.html [more.html ...]
//
// Optional: needs Playwright + Chromium (npm i -D playwright && npx playwright install chromium).
// Exit codes: 0 ok, 1 errors found, 2 wrong usage or unreadable file, 3 Playwright/Chromium missing.
// Writes a full-page screenshot next to each page: <name>.1280.png and <name>.390.png.
// ERRORS (must fix): horizontal overflow, background not covering the page, failed/broken requests,
//                    webfonts that did not load, console errors.
// WARNINGS (look at them): a named system font (looks different from machine to machine), low contrast, text cut off at the side, graphics over text, small graphics cut off, tiny text,
//                          neighbouring blocks touching without space.
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

// Playwright is looked up from the user's project first: this script lives in the skill folder.
function loadPlaywright() {
  for (const from of [process.cwd(), __dirname]) {
    try { return require(require.resolve('playwright', { paths: [from] })); } catch { /* try the next place */ }
  }
  try { return require('playwright'); } catch { return null; }   // honours NODE_PATH
}

function unavailable(why) {
  console.log(`not checked: ${why}\nInstall (optional): npm i -D playwright && npx playwright install chromium`);
  process.exit(3);
}

const WIDTHS = [1280, 390];

function inPage() {
  const GENERIC = new Set(['serif', 'sans-serif', 'monospace', 'cursive', 'fantasy', 'system-ui']);
  // fonts that ship with an operating system: naming one is a choice, not a webfont that failed to load
  const SYSTEM = new Set(['arial', 'arial black', 'arial narrow', 'helvetica', 'helvetica neue', 'verdana', 'tahoma',
    'trebuchet ms', 'segoe ui', 'calibri', 'cambria', 'candara', 'georgia', 'times', 'times new roman', 'palatino',
    'palatino linotype', 'book antiqua', 'garamond', 'baskerville', 'bookman old style', 'century gothic', 'futura',
    'gill sans', 'optima', 'avenir', 'avenir next', 'didot', 'bodoni mt', 'copperplate', 'papyrus', 'rockwell',
    'playbill', 'impact', 'comic sans ms', 'brush script mt', 'courier', 'courier new', 'consolas', 'menlo', 'monaco',
    'lucida console', 'lucida grande', 'lucida sans unicode', '-apple-system', 'blinkmacsystemfont', 'ui-serif',
    'ui-sans-serif', 'ui-monospace', 'ui-rounded']);
  const out = { errors: [], warnings: [] };
  const de = document.documentElement, body = document.body;
  const label = (el) => (el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '')
    + ' "' + (el.textContent || '').trim().slice(0, 28) + '"');

  if (de.scrollWidth > innerWidth + 1) out.errors.push(`horizontal overflow: page is ${de.scrollWidth}px wide`);
  const br = body.getBoundingClientRect();
  // a plain colour on body alone fills the whole page anyway; images, or colours on both html and body, do not
  const root = getComputedStyle(de), own = getComputedStyle(body);
  const painted = (cs) => cs.backgroundColor !== 'rgba(0, 0, 0, 0)';
  const atRisk = root.backgroundImage !== 'none' || own.backgroundImage !== 'none' || (painted(root) && painted(own));
  if (atRisk && (br.top + scrollY > 1 || br.height < de.scrollHeight - 2))
    out.errors.push(`body covers ${Math.round(br.top + scrollY)}..${Math.round(br.top + scrollY + br.height)}px of ${de.scrollHeight}px - background may stop or repeat (margin collapse? use display:flow-root)`);

  for (const img of document.images) if (img.complete && img.naturalWidth === 0) out.errors.push(`broken image: ${img.src.slice(0, 90)}`);

  // text elements = elements with their own non-blank text node
  const texts = [...document.querySelectorAll('body *')].filter((el) => {
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || el.closest('svg')) return false;
    return [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
  });

  // Neighbouring blocks whose visible content touches, e.g. a box glued to the list above it (usually a CSS rule
  // overriding a margin or padding). Two full-width coloured bands meeting is intended, and tight text on text is
  // typography: neither is reported.
  const inFlow = (el) => {
    const cs = getComputedStyle(el);
    return cs.display !== 'none' && cs.visibility !== 'hidden' && !['absolute', 'fixed', 'sticky'].includes(cs.position);
  };
  const ink = (el, found = []) => {
    if (!inFlow(el)) return found;
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    const add = (top, bottom, left, right, band, text) => { if (right > left) found.push({ top, bottom, band, text }); };
    const band = r.width >= de.clientWidth - 1;
    const line = (side) => parseFloat(cs[`border${side}Width`]) > 0 && !/rgba\(.*, 0\)|transparent/.test(cs[`border${side}Color`]);
    if ((painted(cs) || cs.backgroundImage !== 'none') && r.height) add(r.top, r.bottom, r.left, r.right, band);
    else {
      if (line('Top')) add(r.top, r.top, r.left, r.right, false);
      if (line('Bottom')) add(r.bottom, r.bottom, r.left, r.right, false);
    }
    if (el.matches('img, svg, canvas, video, iframe, input, button, select, textarea')) add(r.top, r.bottom, r.left, r.right, band);
    if (el.tagName === 'svg') return found;
    for (const n of el.childNodes) {
      if (n.nodeType === 1) ink(n, found);
      else if (n.nodeType === 3 && n.textContent.trim()) {
        const range = document.createRange();
        range.selectNodeContents(n);
        for (const t of range.getClientRects()) add(t.top, t.bottom, t.left, t.right, false, true);
      }
    }
    return found;
  };
  const parents = new Set([body, ...document.querySelectorAll('main'), ...[...document.querySelectorAll('section')].map((s) => s.parentElement)]);
  for (const parent of parents) {
    const blocks = [...parent.children].filter((el) => inFlow(el) && el.getBoundingClientRect().height > 0)
      .map((el) => ({ el, boxes: ink(el) })).filter((b) => b.boxes.length);
    for (let i = 1; i < blocks.length; i++) {
      const above = blocks[i - 1].boxes.reduce((a, b) => (b.bottom > a.bottom ? b : a));
      const below = blocks[i].boxes.reduce((a, b) => (b.top < a.top ? b : a));
      const gap = below.top - above.bottom;
      if (gap > -2 && gap < 8 && !(above.band && below.band) && !(above.text && below.text))
        out.warnings.push(`blocks touch (${Math.max(0, Math.round(gap))}px apart): ${label(blocks[i - 1].el)} and ${label(blocks[i].el)}`);
    }
  }

  const family = (f) => f.family.replace(/["']/g, '').toLowerCase();
  const declared = new Set([...document.fonts].map(family));       // @font-face rules and added FontFace objects
  const loaded = new Set([...document.fonts].filter((f) => f.status === 'loaded').map(family));
  const fallback = new Map();
  for (const el of texts) {
    const fam = getComputedStyle(el).fontFamily.split(',')[0].trim().replace(/["']/g, '');
    if (!GENERIC.has(fam.toLowerCase()) && !loaded.has(fam.toLowerCase())) fallback.set(fam, (fallback.get(fam) || 0) + 1);
    if (parseFloat(getComputedStyle(el).fontSize) < 11) out.warnings.push(`tiny text (<11px): ${label(el)}`);
  }
  for (const [fam, n] of fallback) {
    if (SYSTEM.has(fam.toLowerCase()) && !declared.has(fam.toLowerCase()))
      out.warnings.push(`system font "${fam}" (${n} elements): differs from machine to machine - keep only on purpose`);
    else out.errors.push(`font "${fam}" not loaded (${n} elements fall back to a system font) - self-host it or load it`);
  }

  // text clipped at the side by an overflow:hidden box (a too wide headline disappears without any page overflow)
  for (const el of texts) {
    let c = el;
    while (c && c !== de && !['hidden', 'clip'].includes(getComputedStyle(c).overflowX)) c = c.parentElement;
    if (!c || c === de || getComputedStyle(c).textOverflow === 'ellipsis') continue;
    const cr = c.getBoundingClientRect();
    if (cr.width < 8) continue;                       // screen-reader-only text
    const cut = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).some((n) => {
      const range = document.createRange();
      range.selectNodeContents(n);
      return [...range.getClientRects()].some((r) => r.left < cr.right && r.right > cr.left
        && (r.right > cr.right + 3 || r.left < cr.left - 3));
    });
    if (cut) out.warnings.push(`text cut off at the side: ${label(el)}`);
  }

  // graphics: svg shapes and images
  const graphics = [...document.querySelectorAll('svg path, svg ellipse, svg circle, svg rect, svg polygon, svg use, img')]
    .filter((g) => { const r = g.getBoundingClientRect(); return r.width * r.height > 64; });
  for (const el of texts) {
    const t = el.getBoundingClientRect(); const ta = t.width * t.height; if (!ta) continue;
    for (const g of graphics) {
      if (g.contains(el) || el.contains(g) || g.closest('a, button') === el) continue;
      const r = g.getBoundingClientRect();
      const ix = Math.max(0, Math.min(t.right, r.right) - Math.max(t.left, r.left));
      const iy = Math.max(0, Math.min(t.bottom, r.bottom) - Math.max(t.top, r.top));
      if (ix * iy > 0.2 * ta && r.width * r.height < 4 * ta) { out.warnings.push(`graphic over text: ${label(el)}`); break; }
    }
  }
  for (const g of graphics) {
    let c = g.parentElement;
    while (c && c !== body && getComputedStyle(c).overflow === 'visible' && c.tagName.toLowerCase() !== 'svg') c = c.parentElement;
    if (!c || c === body) continue;
    const r = g.getBoundingClientRect(), cr = c.getBoundingClientRect();
    const small = r.width * r.height < 0.1 * cr.width * cr.height;
    const out_ = r.left < cr.left - 4 || r.right > cr.right + 4 || r.top < cr.top - 4 || r.bottom > cr.bottom + 4;
    const inside = r.right > cr.left && r.left < cr.right && r.bottom > cr.top && r.top < cr.bottom;
    if (small && out_ && inside) out.warnings.push(`small graphic cut off by its container (${g.tagName.toLowerCase()} in ${c.tagName.toLowerCase()})`);
  }
  out.textRects = texts.slice(0, 400).map((el) => {
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    const bold = parseInt(cs.fontWeight, 10) >= 700; const size = parseFloat(cs.fontSize);
    return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, color: cs.color, large: size >= 24 || (bold && size >= 18.66), label: label(el) };
  });
  return out;
}

// contrast: compare the text colour with the screenshot pixels inside its box that differ most from it
async function contrast(page, rects, png) {
  return page.evaluate(async ({ rects, b64 }) => {
    const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
    const cv = document.createElement('canvas'); cv.width = img.width; cv.height = img.height;
    const ctx = cv.getContext('2d'); ctx.drawImage(img, 0, 0);
    const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
      return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
    const bad = [];
    for (const t of rects) {
      if (t.w < 4 || t.h < 4 || t.y + t.h > img.height) continue;
      const tc = t.color.match(/[\d.]+/g).slice(0, 3).map(Number);
      const d = ctx.getImageData(Math.round(t.x), Math.round(t.y), Math.round(t.w), Math.round(t.h)).data;
      const px = [];
      for (let i = 0; i < d.length; i += 4 * 7) px.push([d[i], d[i + 1], d[i + 2]]);
      px.sort((a, b) => Math.hypot(b[0] - tc[0], b[1] - tc[1], b[2] - tc[2]) - Math.hypot(a[0] - tc[0], a[1] - tc[1], a[2] - tc[2]));
      const bg = px.slice(0, Math.max(1, px.length >> 1)); if (!bg.length) continue;
      const lb = bg.reduce((s, p) => s + lum(p), 0) / bg.length, lt = lum(tc);
      const ratio = (Math.max(lb, lt) + 0.05) / (Math.min(lb, lt) + 0.05);
      if (ratio < (t.large ? 3 : 4.5)) bad.push(`low contrast ${ratio.toFixed(1)}:1 ${t.label}`);
    }
    return bad;
  }, { rects, b64: png.toString('base64') });
}

(async () => {
  const files = process.argv.slice(2);
  if (!files.length) { console.log('usage: node check_page.cjs page.html [...]'); process.exit(2); }
  const missing = files.filter((f) => !fs.existsSync(f));
  if (missing.length) { console.log(`no such file: ${missing.join(', ')}`); process.exit(2); }
  const playwright = loadPlaywright();
  if (!playwright) unavailable('Playwright is not installed');
  const browser = await playwright.chromium.launch()
    .catch((e) => unavailable(`Chromium did not start (${e.message.split('\n')[0]})`));
  let failed = false;
  for (const f of files) {
    const abs = path.resolve(f);
    for (const width of WIDTHS) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      const net = [], cons = [];
      page.on('requestfailed', (r) => net.push(`request failed: ${r.url().slice(0, 90)}`));
      page.on('response', (r) => { if (r.status() >= 400) net.push(`HTTP ${r.status()}: ${r.url().slice(0, 90)}`); });
      page.on('console', (m) => { if (m.type() === 'error') cons.push(`console: ${m.text().slice(0, 120)}`); });
      await page.goto(pathToFileURL(abs).href, { waitUntil: 'networkidle' });
      await page.evaluate(() => document.fonts.ready);
      const res = await page.evaluate(inPage);
      const shot = abs.replace(/\.html?$/, '') + `.${width}.png`;
      const png = await page.screenshot({ path: shot, fullPage: true });
      res.warnings.push(...await contrast(page, res.textRects, png));
      res.errors.push(...net, ...cons);
      const uniq = (a) => [...new Set(a)];
      const errs = uniq(res.errors), warns = uniq(res.warnings);
      console.log(`\n${f} @${width}px: ${errs.length ? 'FAIL' : 'ok'} (${errs.length} errors, ${warns.length} warnings) -> ${path.relative(process.cwd(), shot)}`);
      for (const e of errs) console.log('  ERROR   ' + e);
      for (const w of warns.slice(0, 12)) console.log('  warning ' + w);
      if (warns.length > 12) console.log(`  ... ${warns.length - 12} more warnings`);
      failed ||= errs.length > 0;
      await page.close();
    }
  }
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
