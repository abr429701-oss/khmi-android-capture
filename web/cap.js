const pp=require('puppeteer-core');const fs=require('fs');
const s=ms=>new Promise(r=>setTimeout(r,ms));
const [,, shot, stepsFile, PROF, FRESH]=process.argv;
const UA='Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36';
const lines=fs.readFileSync(stepsFile,'utf8').split('\n').map(l=>l.trim()).filter(l=>l&&!l.startsWith('#'));
(async()=>{
  const d='/tmp/cap/'+shot; fs.rmSync(d,{recursive:true,force:true}); fs.mkdirSync(d,{recursive:true});
  if(FRESH==='fresh') fs.rmSync(PROF,{recursive:true,force:true});
  const b=await pp.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:'new',userDataDir:PROF,args:['--no-sandbox','--disable-dev-shm-usage','--lang=ar-EG','--hide-scrollbars']});
  const p=await b.newPage();
  await p.setViewport({width:412,height:915,deviceScaleFactor:2,isMobile:true,hasTouch:true});
  await p.setUserAgent(UA);
  const cdp=await p.target().createCDPSession();
  let wallFirst=0;let n=0;const ts=[];const marks=[];let t0=null;let rec=false;
  cdp.on('Page.screencastFrame',async(ev)=>{
    const t=Date.now(); if(t0===null){t0=t;wallFirst=Date.now();} ts.push(t-t0);
    fs.writeFileSync(d+'/f'+String(n).padStart(5,'0')+'.jpg',Buffer.from(ev.data,'base64')); n++;
    try{await cdp.send('Page.screencastFrameAck',{sessionId:ev.sessionId})}catch(e){}
  });
  const now=()=>t0===null?0:(Date.now()-wall0);
  let wall0=0;
  const body=()=>p.evaluate(()=>document.body.innerText);
  const boxOf=(t)=>p.evaluate((t)=>{
    const els=[...document.querySelectorAll('div,span')].filter(e=>(e.textContent||'').trim().startsWith(t)&&e.offsetParent!==null);
    if(!els.length)return null; const e=els[els.length-1]; const r=e.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2};
  },t);
  const menuBtn=()=>p.evaluate(()=>{
    const els=[...document.querySelectorAll('[tabindex="0"]')].filter(e=>{const r=e.getBoundingClientRect();return r.y<120&&r.width>0&&r.height>0});
    if(!els.length)return null; els.sort((a,b)=>b.getBoundingClientRect().x-a.getBoundingClientRect().x);
    const r=els[0].getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};
  });
  const tapAt=async(x,y)=>{await p.touchscreen.tap(x,y)};
  const mark=(name)=>{const w=Date.now()-wallFirst;marks.push([name,w]);console.log('MARK',name,w);};
  if(process.env.RECFIRST){await cdp.send('Page.enable');await cdp.send('Page.startScreencast',{format:'jpeg',quality:90,maxWidth:824,maxHeight:1830,everyNthFrame:1});}
  await p.goto((process.env.URL||'https://abr429701-oss.github.io/coptic-khmi-web/'),{waitUntil:'domcontentloaded'});
  for(const l of lines){
    const sp=l.indexOf(' ');const op=sp<0?l:l.slice(0,sp);const rest=sp<0?'':l.slice(sp+1);
    const a=()=>rest.split(' ').map(Number);
    if(op==='rec'){await cdp.send('Page.enable');await cdp.send('Page.startScreencast',{format:'jpeg',quality:90,maxWidth:824,maxHeight:1830,everyNthFrame:1});await s(300);}
    else if(op==='mark')mark(rest);
    else if(op==='wait')await s(Number(rest));
    else if(op==='shot')await p.screenshot({path:`${d}/${rest}.png`});
    else if(op==='log')console.log('LOG',JSON.stringify((await body()).replace(/\n/g,' | ').slice(0,Number(rest)||400)));
    else if(op==='menu'){await s(200);const m=await menuBtn();if(m)await tapAt(m.x,m.y);await s(1200);}
    else if(op==='tt'||op==='item'){let r=null;for(let k=0;k<20&&!r;k++){r=await boxOf(rest);if(!r)await s(250);}if(r)await tapAt(r.x,r.y);else {console.log('NOTFOUND',rest,JSON.stringify((await body()).replace(/\n/g,'|').slice(0,160)));}await s(1500);}
    else if(op==='tx'){const r=await p.evaluate((t)=>{const els=[...document.querySelectorAll('div,span')].filter(e=>(e.textContent||'').trim()===t&&e.offsetParent!==null&&e.getBoundingClientRect().width>0);if(!els.length)return null;const e=els[els.length-1];const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}},rest);if(r)await tapAt(r.x,r.y);else console.log('NOTFOUND',rest);await s(Number(process.env.TXW||700));}
    else if(op==='tu'){const c=rest.split(' ');const x=+c[0],y=+c[1],txt=c.slice(2).join(' ');for(let k=0;k<5;k++){await tapAt(x,y);await s(1200);if((await body()).includes(txt)){console.log('TU ok',k);break;}console.log('TU retry',k)}}
    else if(op==='waitfor'){const c=rest.split(' ');const tmo=+c.pop();const txt=c.join(' ');const st=Date.now();while(Date.now()-st<tmo){if((await body()).includes(txt)){console.log('WAITFOR ok',Date.now()-st);break;}await s(1000);}}
    else if(op==='nav'){for(let k=0;k<5;k++){if((await body()).includes('عن التطبيق'))break;const m=await menuBtn();if(m)await tapAt(m.x,m.y);await s(900);}let r=null;for(let k=0;k<12&&!r;k++){r=await boxOf(rest);if(!r)await s(250);}if(r)await tapAt(r.x,r.y);else console.log('NAVFAIL',rest,JSON.stringify((await body()).replace(/\n/g,'|').slice(0,200)));await s(1500);}
    else if(op==='tapt'){const c=rest.split('|');for(let k=0;k<4;k++){const r=await boxOf(c[0]);if(r)await tapAt(r.x,r.y);await s(1400);if((await body()).includes(c[1])){console.log('TAPT ok',c[0]);break;}console.log('TAPT retry',c[0]);}}
    else if(op==='tapres'){const r=await p.evaluate(()=>{const els=[...document.querySelectorAll('div,span')].filter(e=>{const t=(e.innerText||'').trim();const r=e.getBoundingClientRect();return /^\S+ \(.\)/.test(t)&&t.length<40&&r.y>200&&r.y<520&&r.width>100&&e.offsetParent!==null});if(!els.length)return null;els.sort((a,b)=>a.getBoundingClientRect().y-b.getBoundingClientRect().y);const e=els[0];const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,t:e.innerText}});if(r){console.log('TAPRES',JSON.stringify(r.t));await tapAt(r.x,r.y);}else console.log('TAPRES none');await s(1500);}
    else if(op==='tap'){const c=a();await tapAt(c[0],c[1]);await s(1200);}
    else if(op==='tapf'){const c=a();await tapAt(c[0],c[1]);await s(220);}
    else if(op==='focus'){await p.evaluate(()=>{const i=document.querySelector('input');if(i)i.focus()});await s(300);}
    else if(op==='type'){await p.keyboard.type(rest,{delay:230});await s(1200);}
    else if(op==='closesheet'){if((await body()).includes('تفاصيل الكلمة')){await p.evaluate(()=>history.back());}await s(1000);}
    else if(op==='back'){await p.evaluate(()=>history.back());await s(1200);}
    else if(op==='swipe'){const c=a();await p.touchscreen.touchStart(c[0],c[1]);for(let i=1;i<=12;i++){await p.touchscreen.touchMove(c[0]+(c[2]-c[0])*i/12,c[1]+(c[3]-c[1])*i/12);await s(16)}await p.touchscreen.touchEnd();await s(800);}
    else if(op==='eval'){console.log('EVAL',JSON.stringify(await p.evaluate(rest)));}
  }
  await s(300);
  try{await cdp.send('Page.stopScreencast');}catch(e){}
  fs.writeFileSync(d+'/ts.json',JSON.stringify({ts,marks}));
  console.log(shot,'frames',n,'dur',((ts[ts.length-1]||0)/1000).toFixed(1));
  await b.close();
})().catch(e=>{console.error('ERR',e.message);process.exit(1)});
