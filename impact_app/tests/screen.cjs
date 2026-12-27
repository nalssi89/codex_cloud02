// 8~10번 항목: 아이폰 크기 화면, 3D 부담, 비정상 상황
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),http=require('http');
const dir=process.argv[2],shots=process.argv[3];fs.mkdirSync(shots,{recursive:true});
const type={html:'text/html',js:'text/javascript',json:'application/json'};
const srv=http.createServer((q,r)=>{const f=path.join(dir,q.url==='/'?'index.html':decodeURI(q.url.split('?')[0]));fs.readFile(f,(e,b)=>{r.writeHead(e?404:200,{'content-type':type[f.split('.').pop()]||'text/plain'});r.end(e?'':b)})}).listen(0);
(async()=>{const U=`http://localhost:${srv.address().port}/`,B=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}),D=JSON.parse(fs.readFileSync(dir+'/data.json')),out={violations:[],states:{}};
const open=async(o={},route)=>{const c=await B.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,...o}),p=await c.newPage();p.errs=[];p.on('pageerror',e=>p.errs.push(e.message));p.on('console',m=>m.type()==='error'&&p.errs.push(m.text()));if(route)await route(p);await p.goto(U);await p.waitForTimeout(o.wait||3500);return p};
const audit=p=>p.evaluate(()=>{const v=[],vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return e.checkVisibility()&&r.width&&r.height&&s.visibility!=='hidden'};
 if(document.documentElement.scrollWidth>innerWidth)v.push('가로 넘침 '+document.documentElement.scrollWidth);
 for(const e of document.querySelectorAll('button,select,summary'))if(vis(e)){const r=e.getBoundingClientRect();if(r.height<43.5||r.width<43.5)v.push('작은 버튼 '+e.textContent.slice(0,12)+' '+r.width+'x'+r.height)}
 const rgb=s=>{const c=document.createElement('canvas').getContext('2d',{willReadFrequently:true});c.fillStyle=s;c.fillRect(0,0,1,1);return[...c.getImageData(0,0,1,1).data]},L=a=>{const f=a.slice(0,3).map(x=>(x/=255)<=.03928?x/12.92:((x+.055)/1.055)**2.4);return .2126*f[0]+.7152*f[1]+.0722*f[2]};
 const leaf=[...document.querySelectorAll('body *')].filter(e=>!e.closest('script,style,svg,option')&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())&&vis(e));
 for(const e of leaf){const s=getComputedStyle(e);let b=e,bg;while(b){const q=getComputedStyle(b).backgroundColor,a=rgb(q);if(a[3]>250){bg=a;break}b=b.parentElement}bg=bg||[255,255,255];if(e.closest('#stage'))bg=[15,61,71];const x=L(rgb(s.color)),y=L(bg),c=(Math.max(x,y)+.05)/(Math.min(x,y)+.05);if(c<4.5)v.push('대비 '+c.toFixed(2)+' '+e.textContent.trim().slice(0,16));
  if(e.scrollWidth>e.clientWidth+1&&s.overflowX!=='visible'&&e.clientWidth&&s.display!=='inline'&&!e.matches('select'))v.push('잘림 '+e.textContent.slice(0,16))}
 const box=leaf.map(e=>{const g=document.createRange();return[...e.childNodes].filter(n=>n.nodeType===3&&n.data.trim()).flatMap(n=>{g.selectNodeContents(n);return[...g.getClientRects()].map(r=>[e,r])})}).flat().filter(([e])=>!e.closest('.row'));
 for(let i=0;i<box.length;i++)for(let j=i+1;j<box.length;j++){const[a,r]=box[i],[b,q]=box[j];if(a===b||a.contains(b)||b.contains(a))continue;const w=Math.min(r.right,q.right)-Math.max(r.left,q.left),h=Math.min(r.bottom,q.bottom)-Math.max(r.top,q.top);if(w>2&&h>5)v.push('겹침 '+a.textContent.slice(0,14)+' / '+b.textContent.slice(0,14))}
 return[...new Set(v)]});
for(const[w,h]of[[390,844],[375,667],[430,932]])for(const cs of['light','dark']){const p=await open({viewport:{width:w,height:h},colorScheme:cs});
 for(const i of[0,3])for(const d of[0,5]){await p.locator('#days button').nth(Math.min(d,await p.locator('#days button').count()-1)).click();await p.locator('#imps button').nth(i).click();await p.evaluate(o=>document.querySelector('details').open=o,d===5);await p.waitForTimeout(500);for(const v of await audit(p))out.violations.push(`${w}x${h} ${cs}: ${v}`)}
 if(w===390){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${shots}/${cs}.png`,fullPage:true});if(cs==='light'){out.perf=await p.evaluate(()=>({...__view.stat}));out.errors=p.errs}}await p.context().close()}
out.violations=[...new Set(out.violations)];
out.bytes=fs.readdirSync(dir).reduce((a,f)=>a+fs.statSync(path.join(dir,f)).size,0);
const J=o=>p=>p.route('**/data.json',r=>r.fulfill({json:o})),txt=p=>p.evaluate(()=>document.body.innerText);
{const p=await open({},p=>p.route('**/data.json',r=>r.fulfill({status:500,body:''}))),t=await txt(p);out.states.none=/불러오지 못했습니다/.test(t)&&!/%/.test(t)}
{const o=structuredClone(D);o.init=new Date(Date.now()-4*864e5).toISOString();let p=await open({},J(o));const a=/오래된 예보/.test(await txt(p));o.days=o.days.map((_,i)=>`2026-11-${10+i}`);p=await open({},J(o));const t=await txt(p);out.states.old=a&&/모두 지났습니다/.test(t)&&!/%/.test(t)}
{const o=structuredClone(D),k=o.st.findIndex(s=>s.id===108);for(const d of o.st[k].d){d.tmax=[null,null,null];d.e.tmax=[null,null];for(const i in d.p)d.p[i]=[null,null,null]}delete o.st[k].w;o.weeks=null;const p=await open({},J(o)),t=await txt(p);out.states.missing=/자료 없음/.test(t)&&!/NaN|undefined|null/.test(t)&&!p.errs.length&&!/공식 EFI\n/.test(t)}
{const p=await open({},p=>p.addInitScript(()=>{HTMLCanvasElement.prototype.getContext=()=>null;Object.defineProperty(navigator,'gpu',{value:undefined})})),t=await txt(p);out.states.nogl=/평면 지도/.test(t)&&await p.locator('#stage circle').count()===D.st.length;await p.screenshot({path:shots+'/nogl.png'})}
{const p=await open({reducedMotion:'reduce'});await p.locator('#imps button').nth(1).click();await p.waitForTimeout(80);const a=await p.locator('#stage').screenshot();await p.waitForTimeout(700);const b=await p.locator('#stage').screenshot();out.states.calm=a.equals(b)}
console.log(JSON.stringify(out,null,1));fs.writeFileSync(shots+'/screen.json',JSON.stringify(out));await B.close();srv.close()})().catch(e=>{console.error(e);process.exit(1)});
