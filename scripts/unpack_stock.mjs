// Restore the three authoring GLBs from the previous signed-off release.
// Use the same decoder as the host. Keep all primitive orders and morphs.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const [src,out,host]=process.argv.slice(2);
const runtime=createRequire(resolve(host,'package.json'));
const {MeshoptDecoder:decoder}=await import(pathToFileURL(runtime.resolve('three/addons/libs/meshopt_decoder.module.js')));
await decoder.ready;
const tag='EXT_meshopt_compression';
const number=(...words)=>{
  const bytes=Buffer.alloc(words.length*4);
  words.forEach((v,i)=>bytes.writeUInt32LE(v,i*4));
  return bytes;
};
mkdirSync(out,{recursive:true});
for(const file of ['folio-01.glb','atelier.glb','retractable.glb']){
  const data=readFileSync(resolve(src,file));
  const length=data.readUInt32LE(12);
  assert.equal(data.readUInt32LE(8),data.length);
  const doc=JSON.parse(data.subarray(20,20+length));
  const binary=data.subarray(28+length);
  assert.deepEqual(doc.extensionsRequired,[tag]);
  assert.equal(doc.buffers.length,2);
  const sections=[];
  let pos=0;
  for(const view of doc.bufferViews){
    const ext=view.extensions?.[tag];
    const bytes=Buffer.alloc(view.byteLength);
    if(ext){
      assert.equal(ext.buffer,0);
      assert.equal(ext.count*ext.byteStride,bytes.length);
      decoder.decodeGltfBuffer(bytes,ext.count,ext.byteStride,
        binary.subarray(ext.byteOffset,ext.byteOffset+ext.byteLength),ext.mode,ext.filter);
      delete view.extensions;
    }else{
      assert.equal(view.buffer,0);
      assert.equal(binary.copy(bytes,0,view.byteOffset,view.byteOffset+view.byteLength),bytes.length);
    }
    const pad=Buffer.alloc((4-bytes.length%4)%4);
    view.buffer=0;
    view.byteOffset=pos;
    sections.push(bytes,pad);
    pos+=bytes.length+pad.length;
  }
  const packed=Buffer.concat(sections);
  doc.buffers=[{byteLength:packed.length}];
  doc.extensionsUsed=doc.extensionsUsed.filter(k=>k!==tag);
  delete doc.extensionsRequired;
  const raw=Buffer.from(JSON.stringify(doc));
  const text=Buffer.concat([raw,Buffer.alloc((4-raw.length%4)%4,32)]);
  writeFileSync(resolve(out,file),Buffer.concat([
    number(0x46546c67,2,28+text.length+packed.length,text.length,0x4e4f534a),text,
    number(packed.length,0x004e4942),packed]));
}
