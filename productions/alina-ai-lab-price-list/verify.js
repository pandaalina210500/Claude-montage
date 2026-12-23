// usage: node verify.js <price-list.html> <ALINA_AI_SALES_KB.md> : every service+price in the KB must be on the slides, and nothing extra
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
(async()=>{const kb=[];let sec='';for(const l of fs.readFileSync(process.argv[3],'utf8').split('\n')){const h=l.match(/^#{2,3} (.+)/);if(h)sec=h[1];
 if(!/^(AI |Комбо)/.test(sec))continue;const c=l.split('|').slice(1,-1).map(x=>x.trim());if(c.length<2||!/^\d+/.test(c.at(-1)))continue;kb.push([...c.slice(0,-1),c.at(-1)].join(' '))}
const b=await chromium.launch(),p=await b.newPage();await p.goto('file://'+path.resolve(process.argv[2]));
const got=await p.evaluate(()=>{const t=e=>e.textContent.replace(/\s/g,' ').trim(),d=e=>e.textContent.replace(/\D/g,'');const r=[];
 const nm=document.querySelector('.tiers b').textContent;document.querySelectorAll('.tiers p').forEach(q=>r.push(`${nm} ${t(q.children[0])} ${d(q.children[1])}`));
 document.querySelectorAll('li').forEach(l=>{const n=l.children[0],i=n.querySelector('i');r.push(`${n.firstChild.textContent}${i?' '+i.textContent:''} ${d(l.children[1])}${/бастап/.test(l.children[2].textContent)?' бастап':''}`)});
 document.querySelectorAll('.packs>div').forEach(q=>r.push(`${t(q.children[0])} ${t(q.children[1])} ${d(q.children[2])}`));return r});
const A=kb.filter(x=>!got.includes(x)),B=got.filter(x=>!kb.includes(x));console.log(`KB rows ${kb.length}, slide rows ${got.length}`);console.log('missing:',A,'\nextra:',B);await b.close();process.exit(A.length||B.length?1:0)})();
