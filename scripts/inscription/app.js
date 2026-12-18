const byId=id=>document.getElementById(id);
const word=byId('word'),size=byId('size'),depth=byId('depth'),save=byId('export');
const message=byId('error'),result=byId('result');
let last=null,model=null,style='serif',working=0,downloadURL='',serial=0;
function invalidateDownload(){
  if(downloadURL)URL.revokeObjectURL(downloadURL);
  downloadURL='';
  result.replaceChildren();
}
function choose(el){
  for(const item of el.parentElement.querySelectorAll('button'))
    item.setAttribute('aria-pressed',String(item===el));
}
function refresh(){
  invalidateDownload();last=null;save.disabled=true;
  const text=word.value.trim().normalize('NFC');
  const used=Array.from(text).reduce((n,c)=>n+(c.codePointAt(0)>127?2:1),0);
  byId('count').value=used&&used===2*Array.from(text).length?(used/2)+' / 6 字':used+' / 12 格';
  byId('sizeout').value=(size.value/100).toFixed(2)+' mm';
  byId('depthout').value=(depth.value/1000).toFixed(3)+' mm';
  const ticket=++serial;
  if(working)cancelAnimationFrame(working);
  working=requestAnimationFrame(()=>{
    working=0;
    try{
      if(!text)throw Error('请填写要刻的名字或短句');
      if(used>12)throw Error('最多 6 个汉字或 12 个半角字符');
      if(!/^[\p{Letter}\p{Number}\p{Mark} +·.，。、！!？?,_&’'\-]+$/u.test(text))
        throw Error('请输入文字、数字或常用标点，暂不支持表情');
      const mark={text,style,size:size.value/100,depth:depth.value/1000};
      const {ring}=compose(mark);
      model.apply(ring);
      last={mark,ring,ticket};
      save.disabled=false;message.textContent='';
    }catch(err){message.textContent=err.message}
  });
}
async function send(e){
  e.preventDefault();
  if(save.disabled||!last)return;
  save.disabled=true;
  const entry=last;
  try{
    const {name,payload}=await packCap(entry);
    if(serial!==entry.ticket)return;
    invalidateDownload();
    const link=document.createElement('a');
    downloadURL=URL.createObjectURL(payload);
    link.href=downloadURL;link.download=name;link.textContent='重新下载 '+name;
    result.append('刻字笔帽已生成。',link);
    link.click();
  }catch(err){message.textContent=err.message}
  finally{if(serial===entry.ticket)save.disabled=false}
}
const variant=byId('type');
for(const [id,def] of Object.entries(availableCaps)){
  const option=document.createElement('option');
  option.value=id;option.textContent=def.label+(def.fits.length===1?'钢笔':' · 飞羽');
  variant.append(option);
}
variant.value='classic';
variant.addEventListener('change',()=>{
  die=availableCaps[variant.value];
  byId('type-title').textContent=die.label+'笔帽';
  baseCap=decodeCap();
  model?.swap();
  refresh();
});
byId('form').addEventListener('submit',send);
for(const control of [word,size,depth])control.addEventListener('input',refresh);
for(const btn of document.querySelectorAll('[data-face]'))
  btn.onclick=()=>{choose(btn);style=btn.dataset.face;refresh()};
for(const btn of document.querySelectorAll('[data-tone]'))
  btn.onclick=()=>{choose(btn);byId('scheme').textContent=btn.title;model?.tint(+btn.dataset.tone)};
byId('reset').onclick=()=>model?.reset();
byId('zoom').onclick=e=>{
  const btn=e.currentTarget;
  const close=btn.getAttribute('aria-pressed')!=='true';
  btn.setAttribute('aria-pressed',String(close));btn.textContent=close?'缩小':'放大';
  model?.close(close);
};
try{
  model=makeViewer(byId('pen'));refresh();
}catch(err){message.textContent=err.message;save.disabled=true}
