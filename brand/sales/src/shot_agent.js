const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const d=process.cwd()+'/';
let p=await b.newPage({viewport:{width:794,height:1123},deviceScaleFactor:2});await p.goto('file://'+d+'agent-flyer.html');await p.waitForTimeout(500);
await p.screenshot({path:d+'../ใบชวนตัวแทนขาย.png'});await p.pdf({path:d+'../ใบชวนตัวแทนขาย.pdf',width:'794px',height:'1123px',printBackground:true});
p=await b.newPage();await p.goto('file://'+d+'agent-kit.html');await p.waitForTimeout(500);
await p.pdf({path:d+'../ชุดตัวแทนขาย-ขายแล้วได้อะไร.pdf',format:'A4',printBackground:true,margin:{top:'0',bottom:'0',left:'0',right:'0'}});await b.close()})()
