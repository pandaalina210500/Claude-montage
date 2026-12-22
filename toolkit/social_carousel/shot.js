const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch();const pre=process.argv[2]||'';fs.mkdirSync('out',{recursive:true});
const p=await b.newPage({viewport:{width:1080,height:1920}});await p.goto('file://'+process.cwd()+'/design.html');await p.waitForSelector('body[data-ok]');
await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
const ids=(await p.$$eval('.page',e=>e.map(x=>x.id))).filter(i=>i.startsWith(pre));
const o=await p.$$eval('.t',els=>els.flatMap(e=>{const s=e.querySelector('span')||e,r=s.getBoundingClientRect(),q=e.closest('.page').getBoundingClientRect(),w=e.getBoundingClientRect();return (r.right-q.left>1045||r.bottom>q.bottom-30||r.width>w.width+2)?[e.closest('.page').id+': '+e.innerText+' r='+Math.round(r.right-q.left)+' b='+Math.round(r.bottom-q.top)+' w='+Math.round(r.width)+'/'+Math.round(w.width)]:[]}));
console.log(o.join('\n'));
for(const i of ids)await (await p.$('#'+i)).screenshot({path:'out/'+i+'.png'});await b.close()})()
