const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const d=process.cwd()+'/';const p=await b.newPage();await p.goto('file://'+d+'caption-agent-kit.html');await p.waitForTimeout(400);
await p.pdf({path:d+'../คู่มือตัวแทน-แคปชั่นขายดี-AI.pdf',format:'A4',printBackground:true,margin:{top:'0',bottom:'0',left:'0',right:'0'}});await b.close()})()
