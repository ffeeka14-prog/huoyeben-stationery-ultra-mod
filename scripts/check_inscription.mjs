// Test authoring and fitting the downloaded binary using an isolated copy of
// the D69 app. The browser harness rejects traffic to unhandled origins.
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {readFileSync, mkdirSync} from 'node:fs';
import assert from 'node:assert/strict';

const [host,dist,studio,birds,output]=process.argv.slice(2).map(s=>resolve(s));
if (!output) throw Error('Usage: node check_inscription.mjs <host> <dist> <html> <aviary.hymod> <output>');
const {testApp}=await import(pathToFileURL(resolve(host,'scripts/d68-browser.mjs')));
const main=JSON.parse(readFileSync(resolve(dist,'manifest.json')));
const source='https://raw.githubusercontent.com/ffeeka14-prog/huoyeben-stationery-ultra-mod/main/dist/';
mkdirSync(output,{recursive:true});

function checkFile(file) {
  const bytes=readFileSync(file);
  assert.equal(bytes.toString('ascii',0,8),'HYMOD001');
  const last=bytes.readUInt32LE(8)+12;
  const doc=JSON.parse(bytes.toString('utf-8',12,last));
  const binary=bytes.subarray(last);
  assert.equal(doc.assets[0].sizeBytes,binary.length);
  assert.equal(doc.assets[0].sha256,createHash('sha256').update(binary).digest('hex'));
  assert.equal(binary.readUInt32LE(8),binary.length);
  const glb=JSON.parse(binary.toString('utf-8',20,20+binary.readUInt32LE(12)));
  const count=glb.meshes.reduce((n,m)=>n+glb.accessors[m.primitives[0].indices].count/3,0);
  assert.ok(count>10248&&count<=60000);
  assert.equal(glb.nodes.filter(n=>n.extras.role==='shell').length,1);
  const trims=glb.nodes.filter(n=>n.extras.role==='trim').length;
  const part=doc.contributes.stationery.parts[0];
  assert.equal(trims,part.fits.length===3?2:part.fits[0]==='classic'?4:1);
  assert.equal(part.anchorMm,99.8);
  console.log(doc.title,count,'faces',binary.length,'bytes',doc.id);
  return doc;
}

await testApp(async({page:p,button:b,open,url})=>{
  const shot=name=>p.screenshot({path:resolve(output,name+'.png'),animations:'disabled',fullPage:true});
  p.setDefaultTimeout(35000);
  try{
    const authorUrl=new URL('/offline-ring.html',url).href;
    const requests=[];
    const monitor=r=>requests.push(r.url());
    p.on('request',monitor);
    await p.route(authorUrl,r=>r.fulfill({path:studio,contentType:'text/html; charset=utf-8'}));
    await p.goto(authorUrl);
    const setText=async(text,size,depth)=>{
      await p.locator('#word').fill(text);
      await p.locator('#size').fill(String(size));
      await p.locator('#depth').fill(String(depth));
      await p.locator('#export:enabled').waitFor();
      await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
    };
    const take=async key=>{
      const file=resolve(output,key+'.hymod');
      const data=p.waitForEvent('download');
      await p.locator('#export').click();
      await (await data).saveAs(file);
      return [file,checkFile(file)];
    };
    await setText('见字如晤',102,38);
    await shot('author');
    const [personal,doc]=await take('personal');
    await b('放大').click();
    await p.locator('canvas').press('ArrowLeft');
    await b('无衬线').click();await b('铂银').click();
    await setText('活页本+',111,54);await shot('zoom');
    const [,second]=await take('mixed');
    assert.notEqual(doc.id,second.id);
    await setText('H. W. FOLIO',91,32);await take('name');
    const cuts=[];
    const seen=new Set([doc.id]);
    for(const [profile,word] of [['facet','山高水长'],['stream','墨香'],['octave','北辰'],
            ['bamboo','竹影'],['column','晨光'],['luna','星月']]){
      await p.locator('#type').selectOption(profile);
      await setText(word,106,40);
      const pair=await take(profile);
      assert.ok(!seen.has(pair[1].id));seen.add(pair[1].id);
      assert.ok(pair[1].title.endsWith(word));
      cuts.push([profile,pair[0],pair[1].id]);
      await shot('cut-'+profile);
    }
    await p.locator('#type').selectOption('classic');
    console.log('PASS all seven barrel families have independently generated caps');
    await p.setViewportSize({width:393,height:850});
    await setText('龘龍山河远阔',111,54);
    await b('缩小').click();await b('回正').click();
    await shot('mobile');await take('complex');
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    for(const invalid of ['','超过六个字的落款','<script>']){
      await p.locator('#word').fill(invalid);
      await p.locator('#error:not(:empty)').waitFor();
      assert.equal(await p.locator('#export').isDisabled(),true);
    }
    p.off('request',monitor);
    assert.deepEqual(requests,[authorUrl]);
    console.log('PASS authoring without subrequests, ten files, invalid input, mobile viewport');
    await p.setViewportSize({width:1280,height:854});
    await p.route(source+'**',r=>{
      const f=r.request().url().slice(source.length);
      if(f==='manifest.json'||main.assets.some(a=>a.file===f))
        return r.fulfill({path:resolve(dist,f),headers:{'Access-Control-Allow-Origin':'*'}});
      return r.abort();
    });
    const shop=async()=>{
      await p.goto(url);
      await b('创意工坊',p.locator('.home-page .topbar-actions')).click();
      await p.locator('.workshop-refresh:enabled').waitFor();
    };
    const waitInstall=k=>p.waitForFunction(k=>!!JSON.parse(localStorage.getItem('notebook-workshop-packages-v1')||'{}').installedMeta?.[k],k,{timeout:90000});
    await shop();await b(/^查看 高清文具模型/).click();
    await b(/^安装模组.*高清文具模型/).click();await b('允许并安装').click();
    await waitInstall(main.id);
    await p.unroute(source+'**');
    for(const file of [birds,personal]){
      const data=readFileSync(file);
      const meta=JSON.parse(data.toString('utf-8',12,12+data.readUInt32LE(8)));
      await shop();await b('已安装').click();await b('手动导入').click();
      await p.getByLabel('本地模组文件').setInputFiles(file);
      await b('确认安装本地模组').click();await waitInstall(meta.id);
      await p.getByRole('switch',{name:'全局启用 '+meta.title}).click();
    }
    const stage=async()=>{
      await open();const bag=p.locator('.ink-toolbar [data-control-id=bag]');
      await bag.tap();
      const select=b('选用 钢笔');
      if(await select.getAttribute('aria-pressed')==='true')await bag.tap();else await select.tap();
      await p.locator('.ink-toolbar [data-control-id=pen]').tap();await b('改外观').tap();
      await p.locator('.folio-stage canvas[data-ready=true]').waitFor({timeout:75000});
    };
    const verify=async clip=>{
      const refs=[doc.id+':cap'];
      if(clip)refs.push('ultra-aviary:eagle');
      await p.waitForFunction(ids=>{
        const c=document.querySelector('.folio-stage canvas[data-ready=true]');
        return c&&!c.dataset.partsPending&&!c.dataset.partErrors&&ids.every(id=>c.dataset.partRefs?.split(',').includes(id));
      },refs,{timeout:60000});
    };
    const tab=name=>b(name,p.locator('.kit-tabs')).click();
    await stage();await tab('整体');await b(/^圆顶钢笔 /).click();
    await tab('笔帽');await b('刻字 · 见字如晤').click();await verify(false);
    await shot('cap');await tab('笔夹');await b('金雕 · 钩喙').click();await verify(true);
    await tab('材质');await p.locator('[data-finish-id^="pkg-github-ultra"]').first().click();
    await tab('整体');await verify(true);await shot('combined');
    await b('保存到笔位 3').click();
    await stage();await verify(true);
    const saved=await p.evaluate(()=>JSON.parse(localStorage.getItem('notebook-pen-bag-v1'))[2]);
    assert.equal(saved.partRefs.clip,'ultra-aviary:eagle');
    assert.equal(saved.partRefs.cap,doc.id+':cap');
    console.log('PASS authoring -> manual import -> matching cap + eagle clip + Ultra finish -> offline reboot');
    for(const [profile,file,key] of cuts){
      await shop();await b('已安装').click();await b('手动导入').click();
      await p.getByLabel('本地模组文件').setInputFiles(file);
      await b('确认安装本地模组').click();await waitInstall(key);
      const data=readFileSync(file);
      const meta=JSON.parse(data.toString('utf-8',12,12+data.readUInt32LE(8)));
      await p.getByRole('switch',{name:'全局启用 '+meta.title}).click();
      await stage();await tab('整体');
      if(profile==='facet'||profile==='stream')await b(profile==='facet'?/^棱窗钢笔 /:/^流线钢笔 /).click();
      else await p.locator('button[data-model-ref="ultra-aviary:'+profile+'"]').click();
      await tab('笔帽');
      const search=p.locator('fieldset.kit-sockets input[type=search]').first();
      if(await search.count())await search.fill(meta.contributes.stationery.parts[0].label);
      await p.locator('button[data-model-ref="'+key+':cap"]').click();
      await p.waitForFunction(ref=>{
        const c=document.querySelector('.folio-stage canvas[data-ready=true]');
        return c&&!c.dataset.partsPending&&!c.dataset.partErrors&&c.dataset.partRefs?.split(',').includes(ref);
      },key+':cap',{timeout:60000});
      console.log('PASS local cap on',profile);
    }
  }catch(e){
    console.error((await p.locator('body').innerText()).slice(-650));
    await shot('problem');throw e;
  }
});
