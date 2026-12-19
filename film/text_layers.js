// Renders the film's text as transparent 1080x1920 PNG layers with Chromium.
// Font: Cormorant Garamond (OFL), checked to contain every Kazakh letter.
// Usage: node text_layers.js OUT_DIR
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const OUT = process.argv[2];
fs.mkdirSync(OUT, { recursive: true });
const FONT = 'file://' + path.join(__dirname, 'fonts', 'cormorant-garamond');

const css = `
<link rel="stylesheet" href="${FONT}/500.css">
<link rel="stylesheet" href="${FONT}/500-italic.css">
<link rel="stylesheet" href="${FONT}/600.css">
<link rel="stylesheet" href="${FONT}/700.css">
<style>
  html,body{margin:0;width:1080px;height:1920px;background:transparent;overflow:hidden}
  .box{position:absolute;left:0;width:1080px;text-align:center;
       font-family:'Cormorant Garamond',serif;font-kerning:normal;
       text-rendering:geometricPrecision}
  .gold{background:linear-gradient(180deg,#FBF0D2 0%,#EBCB86 38%,#C99A47 62%,#E9CF93 82%,#FFF4DA 100%);
        -webkit-background-clip:text;background-clip:text;color:transparent}
  .cream{color:#FBF1E1}
  .shadow{filter:drop-shadow(0 2px 3px rgba(8,12,36,.55)) drop-shadow(0 0 16px rgba(8,12,36,.45))}
  .softshadow{filter:drop-shadow(0 2px 4px rgba(5,8,26,.5))}
</style>`;

const layers = {
  // Opening title over the first shot (upper third, clear of faces and of the Reels header)
  title: `<div class="box shadow" style="top:312px">
            <div class="gold" style="font-weight:600;font-size:94px;letter-spacing:1.5px;line-height:1.1">Тағдырдың қызыл жібі</div></div>`,
  // A thin red thread with a small heart loop under the title
  title_orn: `<svg width="1080" height="1920" style="position:absolute;left:0;top:0" xmlns="http://www.w3.org/2000/svg">
      <defs><filter id="g" x="-20%" y="-200%" width="140%" height="500%">
        <feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
      <g filter="url(#g)" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <path d="M 300 452 C 380 448, 460 456, 522 452 C 536 451, 540 428, 556 428 C 572 428, 576 446, 540 470
                 C 504 446, 508 428, 524 428 C 540 428, 544 451, 558 452 C 620 456, 700 448, 780 452"
              stroke="#B5121F" stroke-width="4.2"/>
        <path d="M 300 451 C 380 447, 460 455, 522 451 C 536 450, 540 427, 556 427 C 572 427, 576 445, 540 469
                 C 504 445, 508 427, 524 427 C 540 427, 544 450, 558 451 C 620 455, 700 447, 780 451"
              stroke="#F0505A" stroke-width="1.3" stroke-opacity=".7"/>
      </g></svg>`,
  // Finale: above the heart
  end_a: `<div class="box softshadow" style="top:352px">
            <div class="gold" style="font-weight:500;font-style:italic;font-size:68px;letter-spacing:.5px;line-height:1.15">Әр махаббаттың өз тарихы бар…</div></div>`,
  // Finale: below the heart
  end_b: `<div class="box cream softshadow" style="top:1176px;font-weight:600;font-size:58px;line-height:1.18;letter-spacing:.3px">
            Сіздің махаббат хикаяңызды да<br>фильмге айналдырайық!</div>`,
  end_div: `<svg width="1080" height="1920" style="position:absolute;left:0;top:0" xmlns="http://www.w3.org/2000/svg">
      <g fill="none" stroke="#D9B46A" stroke-width="1.6" stroke-linecap="round">
        <path d="M 420 1356 L 522 1356"/><path d="M 558 1356 L 660 1356"/></g>
      <path d="M 540 1344 C 534 1336, 522 1340, 528 1350 L 540 1364 L 552 1350 C 558 1340, 546 1336, 540 1344 Z" fill="#C8102E" stroke="#E9C887" stroke-width="1"/></svg>`,
  end_c: `<div class="box softshadow" style="top:1388px">
            <div class="gold" style="font-weight:600;font-size:52px;line-height:1.2;letter-spacing:.4px">Тапсырыс беру үшін</div>
            <div style="font-weight:700;font-size:56px;line-height:1.2;letter-spacing:.4px">
              <span class="gold">Direct-ке жазыңыз</span> <span style="font-family:'Noto Color Emoji';font-size:46px;position:relative;top:-2px">💌</span></div></div>`,
};

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  for (const [name, body] of Object.entries(layers)) {
    const file = path.join(OUT, `${name}.html`);
    fs.writeFileSync(file, `<!DOCTYPE html><html><head><meta charset="utf-8">${css}</head><body>${body}</body></html>`);
    await page.goto('file://' + file);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(150);
    const used = await page.evaluate(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.weight + ' ' + f.style));
    await page.screenshot({ path: path.join(OUT, `${name}.png`), omitBackground: true });
    console.log(name, 'fonts loaded:', [...new Set(used)].join(', '));
  }
  await browser.close();
})();
