// Offline serializer for HYMOD001 and static glTF 2.0. Each authored
// object gets a content-based ID. A second cap cannot replace the first.
const toBytes = value => new Uint8Array(value.buffer,value.byteOffset,value.byteLength);
const encode = value => new TextEncoder().encode(value);
function le(...words) {
  const bytes=new Uint8Array(4*words.length);
  const view=new DataView(bytes.buffer);
  words.forEach((w,i)=>view.setUint32(i*4,w,true));
  return bytes;
}
function concat(parts) {
  const data=new Uint8Array(parts.reduce((total,p)=>total+p.byteLength,0));
  let offset=0;
  for(const part of parts){data.set(part,offset);offset+=part.byteLength}
  return data;
}
function pad(size,value=0){return new Uint8Array((4-size%4)%4).fill(value)}
const availableCaps=/*CAP*/;
let die=availableCaps.classic;
function decodeCap() {
  return Object.entries(die.parts).map(([name,fields],i)=>{
    const mesh={name,role:i?'trim':'shell'};
    for(const [key,data] of Object.entries(fields)){
      const bytes=Uint8Array.from(atob(data),c=>c.charCodeAt(0));
      mesh[key]=key==='indices'?new Uint16Array(bytes.buffer):new Float32Array(bytes.buffer);
    }
    return mesh;
  });
}
let baseCap=decodeCap();
function binaryModel(ring){
  const doc={asset:{version:'2.0',generator:'Huoyeben / Ring Studio'},scene:0,
      scenes:[{nodes:[]}],accessors:[],bufferViews:[],meshes:[],nodes:[],buffers:[{byteLength:0}]};
  const pieces=[];
  function attr(values,n,position=false){
    const data=toBytes(values),i=doc.bufferViews.length;
    const a={bufferView:i,componentType:n===1?5123:5126,count:values.length/n,type:n===1?'SCALAR':'VEC'+n};
    if(position){
      a.min=[Infinity,Infinity,Infinity];a.max=[-Infinity,-Infinity,-Infinity];
      for(let k=0;k<values.length;k++){
        const d=k%3;
        a.min[d]=Math.min(a.min[d],values[k]);a.max[d]=Math.max(a.max[d],values[k]);
      }
    }
    doc.accessors.push(a);
    doc.bufferViews.push({buffer:0,byteOffset:doc.buffers[0].byteLength,byteLength:data.length,target:n===1?34963:34962});
    pieces.push(data,pad(data.length));
    doc.buffers[0].byteLength+=data.length+pieces.at(-1).length;
    return i;
  }
  for(const mesh of [...baseCap,ring]){
    const index=doc.nodes.length;
    doc.scenes[0].nodes.push(index);
    doc.nodes.push({name:mesh.name,mesh:index,extras:{module:'cap',role:mesh.role}});
    const attributes={POSITION:attr(mesh.POSITION,3,true),NORMAL:attr(mesh.NORMAL,3),TEXCOORD_0:attr(mesh.TEXCOORD_0,2)};
    doc.meshes.push({name:mesh.name,primitives:[{attributes,indices:attr(mesh.indices,1)}]});
  }
  const meta=encode(JSON.stringify(doc)),json=concat([meta,pad(meta.length,32)]),bytes=doc.buffers[0].byteLength;
  return concat([le(0x46546c67,2,28+json.length+bytes,json.length,0x4e4f534a),json,le(bytes,0x004e4942),...pieces]);
}
async function packCap(item) {
  if(!globalThis.crypto?.subtle)throw Error('请在电脑浏览器中打开下载的 HTML 文件，以便校验模组');
  const choice=die;
  const glb=binaryModel(item.ring);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',glb)),i=>i.toString(16).padStart(2,'0')).join('');
  const short=hash.slice(0,16),label='刻字 · '+item.mark.text;
  const data={
    schemaVersion:1,id:'folio-band-'+short,title:choice.label+'笔帽 · '+item.mark.text,
    version:'1.0.0',author:'个人刻字',category:'stationery-3d',section:'appearance',
    targetApp:'huoyeben-plus >= 0.2.2D beta',license:'CC0-1.0 (base model)',
    assets:[{file:'cap.glb',path:'engraving/cap.glb',sha256:hash,sizeBytes:glb.byteLength}],
    contributes:{stationery:{version:2,bodies:[],materials:[],parts:[{
      id:'cap',slot:'cap',label,model:'engraving/cap.glb',fits:choice.fits,
      anchorMm:99.8,printableMm:[106,157],extentMm:[99.8,choice.extent]
    }]}},totalBytes:glb.byteLength
  };
  const header=encode(JSON.stringify(data));
  const payload=new Blob([encode('HYMOD001'),le(header.byteLength),header,glb],{type:'application/octet-stream'});
  return {payload,name:'Folio-'+short.slice(0,8)+'.hymod'};
}
