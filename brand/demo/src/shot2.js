const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:800,height:800}});
const m={soup:'soup',boatbeef:'boatbeef',thai:'thai',cocoa:'cocoa'};
for(const [slug,d] of Object.entries(m)){await p.goto('file://'+process.cwd()+'/dishes.html?d='+d);await p.waitForTimeout(300);await p.screenshot({path:'/tmp/claude-0/s/603303264851/scratchpad/dish_'+d+'.png'})}
await b.close()})()
