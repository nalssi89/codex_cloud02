// 아이폰 크기에서 실제 화면을 열어 넘침, 오류, 탭과 지점 선택을 확인하고 화면을 저장한다.
const {chromium,devices}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const web=path.join(__dirname,'../web'),out=process.argv[2]||'/tmp/shots',ty={'.html':'text/html','.js':'text/javascript','.json':'application/json'};fs.mkdirSync(out,{recursive:true});
(async()=>{const srv=http.createServer((q,r)=>{const f=path.join(web,q.url==='/'?'index.html':q.url.split('?')[0]);fs.readFile(f,(e,b)=>{r.writeHead(e?404:200,{'content-type':ty[path.extname(f)]||'text/plain'});r.end(b)})}).listen(0);
const u='http://127.0.0.1:'+srv.address().port,b=await chromium.launch({args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});let bad=0;const ok=(n,x)=>{console.log(x?'통과':'실패',n);if(!x)bad++};
const run=async(name,opt,shots)=>{const c=await b.newContext({...opt,reducedMotion:'reduce'}),p=await c.newPage(),er=[];p.on('pageerror',e=>er.push(e.message));p.on('console',m=>m.type()==='error'&&er.push(m.text()));await p.goto(u);await p.waitForFunction(()=>window.__view?.stat||document.querySelector('#stage svg'),null,{timeout:60000});await p.waitForTimeout(800);
 const d=JSON.parse(fs.readFileSync(path.join(web,'data.json')));
 ok(name+' 3D가 그려짐 '+JSON.stringify(await p.evaluate(()=>window.__view.stat)),await p.evaluate(()=>!!window.__view.stat));
 const tabs=await p.$$('#tabs button');ok(name+' 탭 수',tabs.length===(d.temp?4:3));
 for(let i=0;i<tabs.length;i++){await tabs[i].click();await p.waitForTimeout(700);if(shots)await p.screenshot({path:`${out}/${name}_${i}.png`})}
 const L=d.st.map(s=>s.L[2].k/s.L[2].n),n=L.filter(x=>x>=.5).length,h=await p.textContent('#h');ok(name+' 제목의 지점 수가 자료와 같음',n?h.includes(n+'곳'):h.includes('없습니다'));
 await p.selectOption('#sel',{label:'속초'});await p.waitForTimeout(500);ok(name+' 지점 고르기',(await p.textContent('#dh')).startsWith('속초'));
 await tabs[tabs.length-3].click();await p.waitForTimeout(500);const q=await p.evaluate(()=>{const r=document.getElementById('stage').getBoundingClientRect(),i=[...document.getElementById('sel').options].find(o=>o.text==='부산').value,[x,y]=window.__view.at(+i);return[x+r.left,y+r.top]});await p.mouse.click(...q);await p.waitForTimeout(400);ok(name+' 지도에서 부산 누르기',await p.evaluate(()=>document.getElementById('sel').selectedOptions[0].text==='부산'));
 ok(name+' 옆으로 넘치지 않음',await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 ok(name+' 오류 없음 '+er.join('|').slice(0,300),!er.length);if(shots){await p.selectOption('#sel',{label:'속초'});await p.waitForTimeout(400);await p.screenshot({path:`${out}/${name}_full.png`,fullPage:true})}await c.close()};
const ip=devices['iPhone 13'];delete ip.defaultBrowserType;await Promise.all([run('light',{...ip,colorScheme:'light'},1),run('dark',{...ip,colorScheme:'dark'},1),run('w360',{viewport:{width:360,height:640}},0)]);
await b.close();srv.close();process.exit(bad?1:0)})();
