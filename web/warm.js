const pp=require('puppeteer-core');const s=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{const b=await pp.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:'new',userDataDir:process.argv[2],args:['--no-sandbox','--disable-dev-shm-usage','--lang=ar-EG']});
const p=await b.newPage();await p.setViewport({width:412,height:915,deviceScaleFactor:1,isMobile:true,hasTouch:true});
await p.goto('https://abr429701-oss.github.io/coptic-khmi-web/',{waitUntil:'domcontentloaded'});
const t0=Date.now();let none=0;
for(let i=0;i<120;i++){await s(10000);const t=await p.evaluate(()=>{const m=document.body.innerText.match(/تنزيل الصوتيات[^\n]*/);return m?m[0]:'none'});console.log(((Date.now()-t0)/1000).toFixed(0),t);if(t==='none'){if(++none>=3)break}else none=0;}
await s(3000);await b.close();})();
