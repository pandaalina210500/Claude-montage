// usage: node render.js <price-list.html> <out_dir>  -> 8 PNG 1080x1350 + overflow check
const {chromium}=require('playwright'),path=require('path');
(async()=>{const [,,f,out]=process.argv;const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:1400}});
await p.goto('file://'+path.resolve(f));await p.evaluate(()=>Promise.all([...document.fonts].map(f=>f.load())));
const bad=await p.evaluate(()=>{const r=[];const T='h1,h2,h3,.sub,li>span,.tiers,.packs>div,.order,footer,.soon,header,.pl,.min';
 document.querySelectorAll('.s').forEach(s=>{const S=s.getBoundingClientRect();const L=[...s.querySelectorAll(T)];
  L.forEach(e=>{const q=e.getBoundingClientRect();if(q.left<S.left-1||q.right>S.right+1||q.bottom>S.bottom+1||e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).display!=='inline')r.push([s.id,'out',e.textContent.slice(0,40)])});
  L.forEach((a,i)=>L.slice(i+1).forEach(b=>{if(a.contains(b)||b.contains(a))return;const x=a.getBoundingClientRect(),y=b.getBoundingClientRect();
   if(Math.min(x.right,y.right)-Math.max(x.left,y.left)>2&&Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top)>6)r.push([s.id,'overlap',a.textContent.slice(0,30),b.textContent.slice(0,30)])}))});
 document.querySelectorAll('.s:not(.cover)').forEach(s=>{const a=s.querySelector('.art'),A=a.getBoundingClientRect(),w=A.width|0,h=A.height|0;const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');x.drawImage(a,0,0,w,h);const d=x.getImageData(0,0,w,h).data;
  s.querySelectorAll('h2,h3,.sub,li>span,.tiers span,.tiers strong,.packs p,.packs strong,header span').forEach(t=>{const g=document.createRange();g.selectNodeContents(t);for(const q of g.getClientRects()){let n=0;for(let i=Math.max(0,q.left-A.left|0);i<Math.min(w,q.right-A.left);i+=2)for(let k=Math.max(0,q.top+q.height*.2-A.top|0);k<Math.min(h,q.bottom-q.height*.2-A.top);k+=2)if(d[(k*w+i)*4+3]>40)n++;if(n>4){r.push([s.id,'art under text',t.textContent.slice(0,30)]);break}}})});
 return r});
console.log('layout problems:',JSON.stringify(bad));
const n=['cover','ai-photo','ai-cinema','ai-design','ai-commercial','ai-business','ai-digital-shop','combo-packages'];
for(let i=0;i<8;i++)await p.locator('#s'+(i+1)).screenshot({path:`${out}/0${i+1}-${n[i]}.png`});await b.close()})();
