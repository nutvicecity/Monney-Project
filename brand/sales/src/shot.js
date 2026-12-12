const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const d=process.cwd()+'/';
let p=await b.newPage({viewport:{width:794,height:1123},deviceScaleFactor:2});await p.goto('file://'+d+'flyer.html');await p.waitForTimeout(400);
await p.screenshot({path:d+'../ใบปลิว-ครัวอร่อยสั่งง่าย.png'});await p.pdf({path:d+'../ใบปลิว-ครัวอร่อยสั่งง่าย.pdf',width:'794px',height:'1123px',printBackground:true});
p=await b.newPage();await p.goto('file://'+d+'kit.html');await p.waitForTimeout(400);
await p.pdf({path:d+'../คู่มือเซลล์-ครัวอร่อยสั่งง่าย.pdf',format:'A4',printBackground:true,margin:{top:'0',bottom:'0',left:'0',right:'0'}});await b.close()})()
