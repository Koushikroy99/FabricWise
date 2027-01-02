const {chromium}=require('playwright');
const assert=require('node:assert/strict'),fs=require('fs'),path=require('path');
(async()=>{
 const b=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1600,height:900},deviceScaleFactor:1});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:8765');
 await p.getByRole('heading',{name:'Readiness overview'}).waitFor();
 const btn=n=>p.getByRole('button',{name:n,exact:true}).first();
 async function close(){if(await btn('Close investigation').count())await btn('Close investigation').click()}
 async function scenario(id){await close();await btn('Select assessment scenario').click();await p.locator('[data-scenario="'+id+'"]').click();await p.locator('.switcher').getByRole('button',{name:'NUMA',exact:true}).click()}
 const data=JSON.parse(fs.readFileSync(path.join(__dirname,'../public/assessments.json'),'utf8'));
 const expected={atlas_roce:[3,1,0],orion_hpc:[4,0,0],meridian_ai:[1,1,0],numa_affinity_missing:[3,0,1],numa_affinity_local:[4,0,0],numa_affinity_cross:[3,1,0]};
 const output=[];const gallery=path.join(__dirname,'../screenshots/numa-scenarios');fs.mkdirSync(gallery,{recursive:true});
 for(const item of data){
  await scenario(item.id);
  const counts=await Promise.all(['good','warn','unknown'].map(t=>p.locator('.numa-edge.'+t).count()));
  if(expected[item.id])assert.deepEqual(counts,expected[item.id],item.id);
  for(const tone of ['good','warn','unknown']){
   const edge=p.locator('.numa-edge.'+tone).first();if(await edge.count()){
    const line=await edge.locator('.numa-line').evaluate(el=>({stroke:getComputedStyle(el).stroke,dash:getComputedStyle(el).strokeDasharray}));
    assert.notEqual(line.stroke,'rgb(255, 255, 255)',item.id);
    if(tone==='unknown'){assert.notEqual(line.dash,'none'); assert.equal(await edge.locator('.cable-trace').evaluate(el=>getComputedStyle(el).animationName),'none')}
    else {assert.equal(await edge.locator('.cable-trace').evaluate(el=>getComputedStyle(el).animationName),'flow-loop');assert.notEqual(line.stroke,'rgb(0, 0, 0)')}
   }
  }
  output.push({project:item.id,local:counts[0],cross:counts[1],unknown:counts[2]});
  await p.screenshot({path:path.join(gallery,item.id+'.png')});
  if(['atlas_roce','orion_hpc','meridian_ai','numa_affinity_missing'].includes(item.id)){
   await p.screenshot({path:path.join(__dirname,'../screenshots','numa-'+item.id+'.png')});
   const gpu=p.locator('.numa-device').filter({has:p.locator('title',{hasText:'gpu-0-0'})}).first();if(await gpu.count()){
    await gpu.click();await p.getByRole('heading',{name:'gpu-0-0',exact:true}).waitFor();
    assert.ok(await p.getByRole('heading',{name:'Device / resource details',exact:true}).count());assert.ok(await p.locator('.numa-workbench').count());assert.match(await p.locator('.inspector').innerText(),/Vendor|Model|NUMA evidence/);
    if(item.id==='atlas_roce')await p.screenshot({path:path.join(__dirname,'../screenshots','numa-device-investigation.png')});await close();
   }
   const local=p.locator('.numa-edge').first();if(await local.count()){
    const label=await local.getAttribute('aria-label');
    await local.focus();await p.keyboard.press('Enter');assert.ok(await p.getByRole('heading',{name:'Inspect endpoints',exact:true}).count(),label);
    assert.ok(await p.locator('.numa-workbench').count());if(item.id==='atlas_roce')await p.screenshot({path:path.join(__dirname,'../screenshots','numa-cable-investigation.png')});await close();
   }
  }
 }
 assert.equal(output.length,19);assert.deepEqual(errors,[]);
 await scenario('atlas_roce');await p.locator('.numa-workbench').getByRole('button',{name:'Pause cable animation'}).click();assert.equal(await p.locator('.numa-edge.good .cable-trace').first().evaluate(el=>getComputedStyle(el).animationName),'none');
 await p.locator('.numa-workbench').getByRole('button',{name:'Play cable animation'}).click();await p.emulateMedia({reducedMotion:'reduce'});assert.equal(await p.locator('.numa-edge.good .cable-trace').first().evaluate(el=>getComputedStyle(el).animationName),'none');
 await p.goto('file://'+path.join(__dirname,'../demo/FabricWise_Integration_Preview.html'));await p.getByText('Connector catalog',{exact:true}).first().click();const netbox=p.locator('.source-logo.netbox img');assert.ok(await netbox.count());assert.ok(await netbox.first().evaluate(el=>el.complete&&el.naturalWidth>0));await p.screenshot({path:path.join(__dirname,'../screenshots','integration-demo-catalog.png')});
 console.log(JSON.stringify(output,null,2));await b.close()
})().catch(e=>{console.error(e);process.exit(1)});
