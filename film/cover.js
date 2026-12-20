// Reels cover: a film frame + title, laid out for the 3:4 profile grid crop (y 240..1680 of 1920).
// Usage: node cover.js BASE_IMAGE OUT.png
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const [BASE, OUT] = process.argv.slice(2);
const FONT = 'file://' + path.join(__dirname, 'fonts', 'cormorant-garamond');
const bg = 'data:image/png;base64,' + fs.readFileSync(BASE).toString('base64');

const html = `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="${FONT}/500.css">
<link rel="stylesheet" href="${FONT}/500-italic.css">
<link rel="stylesheet" href="${FONT}/600.css">
<link rel="stylesheet" href="${FONT}/700.css">
<style>
  html,body{margin:0;width:1080px;height:1920px;overflow:hidden;background:#0b1030}
  .bg{position:absolute;inset:0;background:url(${bg}) center/cover}
  /* navy fade under the title: keeps the picture, lets the gold read on any phone */
  .fade{position:absolute;left:0;right:0;bottom:0;height:900px;
        background:linear-gradient(180deg,rgba(9,13,40,0) 0%,rgba(9,13,40,.55) 34%,rgba(9,13,40,.86) 60%,rgba(9,13,40,.93) 100%)}
  .box{position:absolute;left:0;width:1080px;text-align:center;font-family:'Cormorant Garamond',serif;
       font-kerning:normal;text-rendering:geometricPrecision}
  .gold{background:linear-gradient(180deg,#FFF3D6 0%,#F0CF88 36%,#CF9F4B 62%,#EBD094 82%,#FFF6DE 100%);
        -webkit-background-clip:text;background-clip:text;color:transparent}
  .shadow{filter:drop-shadow(0 3px 4px rgba(5,8,26,.7)) drop-shadow(0 0 22px rgba(5,8,26,.6))}
  .tag{color:#FBF1E1;font-weight:500;font-style:italic;font-size:44px;letter-spacing:1px}
</style></head><body>
<div class="bg"></div><div class="fade"></div>
<div class="box shadow tag" style="top:1248px">анимациялық махаббат хикаясы</div>
<div class="box shadow" style="top:1308px">
  <div class="gold" style="font-weight:700;font-size:142px;line-height:1.0;letter-spacing:1px">Тағдырдың</div>
  <div class="gold" style="font-weight:700;font-size:142px;line-height:1.02;letter-spacing:1px">қызыл жібі</div>
</div>
<svg width="1080" height="1920" style="position:absolute;left:0;top:0" xmlns="http://www.w3.org/2000/svg">
  <defs><filter id="g" x="-20%" y="-200%" width="140%" height="500%">
    <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
  <g filter="url(#g)" transform="translate(0,-20)" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M 290 1648 C 370 1644, 450 1652, 512 1648 C 528 1647, 532 1622, 550 1622 C 568 1622, 572 1642, 540 1668
             C 508 1642, 512 1622, 530 1622 C 548 1622, 552 1647, 568 1648 C 630 1652, 710 1644, 790 1648"
          stroke="#C3121F" stroke-width="5"/>
    <path d="M 290 1647 C 370 1643, 450 1651, 512 1647 C 528 1646, 532 1621, 550 1621 C 568 1621, 572 1641, 540 1667
             C 508 1641, 512 1621, 530 1621 C 548 1621, 552 1646, 568 1647 C 630 1651, 710 1643, 790 1647"
          stroke="#F2606A" stroke-width="1.5" stroke-opacity=".7"/>
  </g></svg>
</body></html>`;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const tmp = OUT.replace(/\.png$/, '.html');
  fs.writeFileSync(tmp, html);
  await page.goto('file://' + tmp);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(200);
  await page.screenshot({ path: OUT });
  fs.unlinkSync(tmp);
  await browser.close();
})();
