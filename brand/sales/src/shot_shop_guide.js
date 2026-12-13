const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const d=process.cwd()+'/';const p=await b.newPage();await p.goto('file://'+d+'shop-guide.html');await p.waitForTimeout(400);
await p.pdf({path:d+'../คู่มือร้านค้า-ครัวอร่อยสั่งง่าย.pdf',format:'A4',printBackground:true,margin:{top:'0',bottom:'0',left:'0',right:'0'}});
for(const [i,n] of [[0,1],[1,2]]){await p.setViewportSize({width:794,height:1123});await p.screenshot({path:`/tmp/claude-0/s/603303264851/scratchpad/shopguide${n}.png`,clip:{x:0,y:i*1123,width:794,height:1123},fullPage:true})}
await b.close()})()
