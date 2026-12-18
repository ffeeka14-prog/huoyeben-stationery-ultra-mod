// Exercise the host's public UI. The test browser has a fresh, isolated
// profile. It cannot access the network or any device notebook.
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { readFileSync, mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';

const [host, dist, file, shots] = process.argv.slice(2).map(p => resolve(p));
if (!shots) throw Error('Usage: node check_aviary_app.mjs <host> <dist> <.hymod> <screenshots>');
const {testApp} = await import(pathToFileURL(resolve(host, 'scripts/d68-browser.mjs')));
const main = JSON.parse(readFileSync(resolve(dist, 'manifest.json')));
const source = 'https://raw.githubusercontent.com/ffeeka14-prog/huoyeben-stationery-ultra-mod/main/dist/';
const id = 'ultra-aviary';
const raw=readFileSync(file);
const kits=JSON.parse(raw.subarray(12,12+raw.readUInt32LE(8))).contributes.stationery.pens;
const bodies=main.contributes.stationery.bodies;
assert.equal(bodies.length,4);
assert.equal(kits.length,4);
const styles = [['eagle','金雕 · 钩喙'], ['heron','白鹭 · 长翎'], ['swallow','雨燕 · 双翼'], ['peacock','孔雀 · 眼翎']];
const plating = ['香槟金','玫瑰金','枪灰','铂银'];
mkdirSync(shots, {recursive:true});

await testApp(async ({page:p,button:b,open,url}) => {
  p.setDefaultTimeout(30000);
  const closeNetwork = async () => {
    await p.unroute(source+'**');
    // d68-browser rejects all external requests by default.
  };
  await p.route(source+'**', r => {
    const f=r.request().url().slice(source.length);
    if (f==='manifest.json'||main.assets.some(a=>a.file===f))
      return r.fulfill({path:resolve(dist,f),headers:{'Access-Control-Allow-Origin':'*'}});
    return r.abort();
  });
  const bag=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('notebook-pen-bag-v1'))[2]);
  const waitInstall=k=>p.waitForFunction(k=>!!JSON.parse(localStorage.getItem('notebook-workshop-packages-v1')||'{}').installedMeta?.[k],k,{timeout:90000});
  const shop=async()=>{
    await p.goto(url);
    await b('创意工坊',p.locator('.home-page .topbar-actions')).click();
    await p.locator('.workshop-refresh:enabled').waitFor();
  };
  const toggle=p.getByRole('switch',{name:'全局启用 飞羽 · 整笔与雕花笔夹'});
  const change=async on=>{
    await shop();await b('已安装').click();
    await p.locator('.installed-row').filter({hasText:'飞羽 · 整笔与雕花笔夹'}).click();
    await toggle.click();
    assert.equal(await toggle.getAttribute('aria-checked'),String(on));
  };
  const stage=p.locator('.folio-stage canvas[data-ready=true]');
  const studio=async()=>{
    await open();
    const penbag=p.locator('.ink-toolbar [data-control-id=bag]');
    await penbag.tap();
    const slot=b('选用 钢笔');
    if(await slot.getAttribute('aria-pressed')==='true')await penbag.tap();
    else await slot.tap();
    await p.locator('.ink-toolbar [data-control-id=pen]').tap();
    await b('改外观').tap();await stage.waitFor({timeout:75000});
  };
  const verify=async part=>{
    await p.waitForFunction(ref=>{
      const c=document.querySelector('.folio-stage canvas[data-ready=true]');
      return c&&!c.dataset.partsPending&&!c.dataset.partErrors&&(c.dataset.partRefs||'')===ref;
    },part?id+':'+part:'',{timeout:60000});
  };
  const assembled=async kit=>{
    await p.waitForFunction(required=>{
      const c=document.querySelector('.folio-stage canvas[data-ready=true]');
      return c&&!c.dataset.partsPending&&!c.dataset.partErrors&&
        (c.dataset.partRefs||'').split(',').sort().join(',')===required;
    },Object.values(kit.parts).map(k=>id+':'+k).sort().join(','),{timeout:75000});
  };
  const capture=async name=>{
    await p.screenshot({path:resolve(shots,name+'.png'),timeout:45000,animations:'disabled'});
  };
  const tab=name=>b(name,p.locator('.kit-tabs')).click();
  try{
    await shop();
    await b(/^查看 高清文具模型/).click();
    await b(/^安装模组.*高清文具模型/).click();
    await b('允许并安装').click();await waitInstall(main.id);
    console.log('PASS installed Ultra',main.version);
    await studio();await tab('整体');
    for(const {label,variant} of bodies){
      const choice=b(label,p.locator('.kit-choices').filter({hasText:'工坊笔身'}));
      await choice.click();
      await p.waitForFunction(v=>document.querySelector('.folio-stage canvas[data-ready=true]')?.dataset.bodyVariant===v,variant);
      assert.equal(await choice.getAttribute('aria-pressed'),'true');
      await capture('shaft-'+variant);
    }
    console.log('PASS main v1 body options with no companion installed');
    await shop();await b('已安装').click();await b('手动导入').click();
    await p.getByLabel('本地模组文件').setInputFiles(file);
    await b('确认安装本地模组').click();
    await waitInstall(id);
    assert.equal(await toggle.getAttribute('aria-checked'),'false');
    await toggle.click();await closeNetwork();
    console.log('PASS imported local file with explicit consent. Source now offline.');
    await studio();const original=await bag();
    for(const root of ['棱窗钢笔','流线钢笔','圆顶钢笔']){
      await tab('整体');await b(new RegExp('^'+root+' ')).click();
      await tab('笔夹');
      for(const [i,[key,label]] of styles.entries()){
        await b(label).click();await verify(key);
        const choice=b(plating[i],p.locator('.clip-metals'));
        await choice.click();
        assert.equal(await choice.getAttribute('aria-pressed'),'true');
        const triangles=Number(await stage.getAttribute('data-triangles'));
        console.log('Fitted',root,label,plating[i],triangles);
        if(root==='圆顶钢笔')await capture(key);
      }
    }
    await b('随笔环',p.locator('.clip-metals')).click();
    await b(styles[0][1]).click();await verify('eagle');
    await b('香槟金',p.locator('.clip-metals')).click();
    await tab('材质');await p.locator('[data-finish-id^="pkg-github-ultra"]').first().click();
    await tab('整体');await verify('eagle');await capture('pen');
    await b('保存到笔位 3').click();
    const saved=await bag();
    assert.equal(saved.partRefs.clip,id+':eagle');
    assert.equal(saved.clipMetal,'gold');
    for(const key of ['color','widthMm','workshopFeelId','shimoRecipe'])assert.deepEqual(saved[key],original[key]);
    await p.locator('.ink-toolbar [data-control-id=bag]').tap();
    await b('选用 钢笔').locator('[data-pen-part]').first().waitFor();await capture('case');
    await studio();await verify('eagle');assert.deepEqual(await bag(),saved);
    console.log('PASS offline reboot, nib feel unchanged');
    await change(false);await studio();await verify();assert.deepEqual(await bag(),saved);
    assert.ok((await p.locator('.kit-panel').innerText()).includes('暂用原装'));
    await change(true);await studio();await verify('eagle');assert.deepEqual(await bag(),saved);
    console.log('PASS disabled fallback and re-enable');
    await shop();await b('获取 桌面互动钢笔').click();
    await p.getByLabel('模型大小',{exact:true}).fill('520');
    await p.getByLabel('停笔时显示钢笔').uncheck();
    await open();await p.locator('.ink-toolbar [data-control-id=pen]').click();
    await b('立即唤出钢笔').click();
    const desk=p.locator('.desk-figure canvas[data-ready=true]');
    await desk.waitFor({timeout:75000});
    const expect=async (phase,name)=>{
      await p.locator('.desk-figure[data-phase="'+phase+'"][aria-busy=false]').waitFor();
      await p.waitForFunction(ref=>document.querySelector('.desk-figure canvas')?.dataset.partRefs===ref,id+':eagle');
      assert.ok((await desk.getAttribute('data-materials')).includes(main.id));
      if(name)await capture('desk-'+name);
    };
    await expect(0,'closed');
    for(const [hit,phase,name] of [['cap',1,'open'],['grip',2,'barrel'],['bottle',3],['bottle',3,'dip'],['cap',0,'closed-again']]){
      await p.locator('.desk-figure [data-hit='+hit+']').tap();await expect(phase,name);
    }
    assert.deepEqual(await bag(),saved);
    console.log('PASS mixed desk operation, 12 mounts, 4 metals, follow ring, restore and save');
    await studio();await tab('整体');
    for(const kit of kits){
      const card=p.locator('button[data-model-ref="'+id+':'+kit.id+'"]');
      await card.click();await assembled(kit);
      assert.equal(await card.getAttribute('aria-pressed'),'true');
      await capture('kit-'+kit.id);
      console.log('Assembled',kit.label,await stage.getAttribute('data-triangles'));
    }
    const kit=kits.find(k=>k.id==='column');
    await p.locator('button[data-model-ref="'+id+':column"]').click();await assembled(kit);
    await b('保存到笔位 3').click();
    const set=await bag();
    assert.deepEqual(set.partRefs,Object.fromEntries(Object.entries(kit.parts).map(([s,n])=>[s,id+':'+n])));
    for(const key of ['color','widthMm','workshopFeelId','shimoRecipe'])assert.deepEqual(set[key],original[key]);
    await studio();await assembled(kit);
    await change(false);await studio();await verify();assert.deepEqual(await bag(),set);
    await change(true);await studio();await assembled(kit);assert.deepEqual(await bag(),set);
    await tab('笔夹');
    await b(styles[1][1]).click();await assembled({...kit,parts:{...kit.parts,clip:'heron'}});
    await capture('mix');
    console.log('PASS four complete pens, persistent assembly, offline recovery, cross-fit on a kit');
  }catch(e){
    console.error('UI', (await p.locator('body').innerText()).slice(-680));
    await capture('error');throw e;
  }
});
