const {chromium} = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const docs = path.resolve(__dirname, '../docs');
const rows = JSON.parse(fs.readFileSync(path.join(docs, 'house-results.json')));
assert.equal(rows.length, 292);
const types = {'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png'};
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.AMES_CHROMIUM ? {executablePath:process.env.AMES_CHROMIUM} : {})});
 try {
  for(const viewport of [{width:1440,height:900},{width:390,height:844}]) {
   const page=await browser.newPage({viewport});
   const errors=[]; page.on('pageerror',err=>errors.push(String(err)));
   await page.route('**/*',async route=>{
    const url=new URL(route.request().url());
    if(url.hostname!=='ames.test') return route.abort();
    const file=path.resolve(docs,'.'+url.pathname);
    if(!file.startsWith(docs+path.sep)||!fs.existsSync(file)) return route.fulfill({status:404,body:'Not found'});
    return route.fulfill({body:fs.readFileSync(file),contentType:types[path.extname(file)]||'application/octet-stream'});
   });
   await page.goto('http://ames.test/index.html');
   await page.waitForFunction(()=>document.querySelector('ames-case-study')?.shadowRoot?.querySelector('select')?.options.length===292);
   const issues=await page.evaluate(rows=>{
    const root=document.querySelector('ames-case-study').shadowRoot, select=root.querySelector('select');
    const price=v=>new Intl.NumberFormat('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(v)+' $';
    const issues=[];
    for(const row of rows){
     select.value=String(row[0]); select.dispatchEvent(new Event('change'));
     const observed=[root.querySelector('.sale strong').textContent,...Array.from(root.querySelectorAll('.estimates strong'),e=>e.textContent)];
     if(JSON.stringify(observed)!==JSON.stringify(row.slice(3).map(price))) issues.push(row[0]);
    }
    return issues;
   },rows);
   assert.deepEqual(issues,[]); assert.deepEqual(errors,[]);
   const detailExists=fs.existsSync(path.join(docs,'proje-detaylari.html'));
   if(process.env.AMES_REQUIRE_FINAL_PORTFOLIO==='1') assert.equal(detailExists,true);
   if(detailExists){
    await page.goto('http://ames.test/proje-detaylari.html');
    assert.equal(await page.locator('body').isVisible(),true);
    assert.deepEqual(errors,[]);
   }
   console.log(`${viewport.width}x${viewport.height}: 292 records match`);
   await page.close();
  }
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
