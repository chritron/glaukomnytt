// Large-print PDF from the doc's markdown export.
// Usage: node make_pdf.js doc.md out.pdf
const fs = require('fs');
const { chromium } = require('playwright');
const [src, out] = process.argv.slice(2);
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const inline = s => esc(s.replace(/\\([.*_#@|-])/g, '$1'))
  .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, '<a href="$2">$1</a>');
const cells = l => l.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map(c => c.trim());
const lines = fs.readFileSync(src, 'utf8').split('\n');
let html = '', i = 0;
while (i < lines.length) {
  const l = lines[i];
  let m;
  if (!l.trim()) { i++; continue; }
  if ((m = l.match(/^(#{1,3})\s+(.*)/))) { html += `<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`; i++; continue; }
  if (l.startsWith('|')) {                       // table -> stacked cards, no wide columns
    const head = cells(l); i += 2;
    while (i < lines.length && lines[i].startsWith('|')) {
      const c = cells(lines[i++]);
      html += `<div class="card"><p class="ct">${inline(c[0])}</p>`;
      for (let k = 1; k < c.length; k++) {
        if (!c[k]) continue;
        html += head.length > 2 ? `<p><span class="lab">${inline(head[k])}:</span> ${inline(c[k])}</p>` : `<p>${inline(c[k])}</p>`;
      }
      html += '</div>';
    }
    continue;
  }
  if (/^[-*]\s+/.test(l)) {
    html += '<ul>';
    while (i < lines.length && /^[-*]\s+/.test(lines[i])) html += `<li>${inline(lines[i++].replace(/^[-*]\s+/, ''))}</li>`;
    html += '</ul>'; continue;
  }
  html += `<p${i < 4 ? ' class="by"' : ''}>${inline(l.replace(/@(?=\S)/g, ''))}</p>`; i++;
}
const css = `
  @page { size: A4; margin: 18mm 16mm 20mm 16mm; }
  body { font-family: "DejaVu Sans", Verdana, Arial, sans-serif; font-size: 20pt; line-height: 1.5; color: #000; background: #fff; }
  h1 { font-size: 32pt; line-height: 1.2; margin: 0 0 8pt; }
  h2 { font-size: 27pt; line-height: 1.25; margin: 0 0 12pt; padding-top: 8pt; border-top: 3pt solid #000; break-before: page; break-after: avoid; }
  h2:first-of-type { break-before: auto; margin-top: 24pt; }
  p { margin: 0 0 12pt; } .by { font-size: 18pt; }
  ul { margin: 0 0 12pt; padding-left: 26pt; } li { margin-bottom: 12pt; }
  .card { border: 2pt solid #000; border-radius: 6pt; padding: 10pt 12pt 2pt; margin: 0 0 14pt; break-inside: avoid; }
  .ct { font-weight: bold; font-size: 22pt; } .lab { font-weight: bold; }
  a { color: #000; text-decoration: underline; overflow-wrap: anywhere; }
`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.setContent(`<!doctype html><html lang="nb"><meta charset="utf-8"><style>${css}</style><body>${html}</body></html>`);
  await p.pdf({ path: out, format: 'A4', printBackground: true, displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font-size:12pt;width:100%;text-align:center;font-family:sans-serif">Side <span class="pageNumber"></span> av <span class="totalPages"></span></div>' });
  await b.close();
})();
