const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:800,height:800}});
for(const d of ['kmg','kmgf','kmgm','boat','tomyum','milktea','matcha']){await p.goto('file://'+process.cwd()+'/dishes.html?d='+d);await p.waitForTimeout(300);await p.screenshot({path:'/tmp/claude-0/s/603303264851/scratchpad/dish_'+d+'.png'})}
await b.close()})()
