const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+process.cwd()+'/design.html');await p.waitForSelector('body[data-ok]');
const info=await p.evaluate(()=>[...document.querySelectorAll('.page')].map(pg=>{const q=pg.getBoundingClientRect();const o={id:pg.id,h:q.height,bg:getComputedStyle(pg).backgroundColor,ph:[],t:[]};let seen=0;
for(const e of pg.children){if(e.matches('.ph')){seen=1;const r=e.getBoundingClientRect(),c=getComputedStyle(e);o.ph.push({src:e.dataset.src,x:r.left-q.left,y:r.top-q.top,w:r.width,h:r.height,b:parseFloat(c.borderLeftWidth)||0,bc:c.borderLeftColor,pos:getComputedStyle(e.firstChild).objectPosition})}
else if(e.matches('.b'))e.classList.add(seen?'over':'under')}
for(const e of pg.querySelectorAll('.t')){const s=e.querySelector('span')||e,c=getComputedStyle(e),n=s.firstChild,r0=e.getBoundingClientRect();const lines=[];let last=null;
if(e.matches('.vt'))lines.push(n.data);else for(let i=0;i<n.length;i++){const g=document.createRange();g.setStart(n,i);g.setEnd(n,i+1);const r=g.getClientRects()[0];if(!r)continue;if(last===null||r.top-last>r.height*.5){lines.push('');last=r.top}lines[lines.length-1]+=n.data[i]}
const f=s.getBoundingClientRect();o.t.push({lines:lines.map(x=>x.trim()),v:e.matches('.vt'),x:r0.left-q.left,y:r0.top-q.top,w:r0.width,h:r0.height,size:parseFloat(c.fontSize),lh:parseFloat(c.lineHeight)||0,fam:c.fontFamily.includes('Cormorant')?'Cormorant Garamond':'Montserrat',wt:+c.fontWeight,it:c.fontStyle==='italic',col:c.color,al:c.textAlign,ls:parseFloat(c.letterSpacing)||0})}
return o}));
fs.writeFileSync('layers/info.json',JSON.stringify(info));
for(const m of ['under','over']){await p.addStyleTag({content:`body,.page{background:transparent!important}.ph,.t,.v{visibility:hidden!important}`});
await p.evaluate(m=>document.querySelectorAll('.b').forEach(e=>e.style.visibility=e.classList.contains(m)?'visible':'hidden'),m);
for(const o of info)await (await p.$('#'+o.id)).screenshot({path:`layers/${o.id}_${m}.png`,omitBackground:true})}
await b.close()})()
