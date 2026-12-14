// Byte-for-byte audit of all streams, including shape keys and index order.
// The host checkout supplies the same decoder used at runtime.
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFileSync as read} from 'node:fs';
import {strict as assert} from 'node:assert';
const [raw,dist,host]=process.argv.slice(2);
const require=createRequire(resolve(host,'package.json'));
const {MeshoptDecoder}=await import(pathToFileURL(require.resolve('three/addons/libs/meshopt_decoder.module.js')));
await MeshoptDecoder.ready;
function load(dir,name){
  const file=read(resolve(dir,name));
  const size=file.readUInt32LE(12);
  assert.equal(file.readUInt32LE(8),file.length);
  assert.ok(size<512*1024);
  return [JSON.parse(file.subarray(20,size+20)),file.subarray(size+28),size];
}
let allBytes=0;
for(const name of ['folio-01.glb','atelier.glb','retractable.glb']){
  const [a,src]=load(raw,name),[b,buf,size]=load(dist,name);
  const omit=({buffers,bufferViews,extensionsUsed,extensionsRequired,...doc})=>doc;
  assert.deepEqual(omit(a),omit(b));
  assert.deepEqual(b.extensionsRequired,['EXT_meshopt_compression']);
  assert.equal(a.bufferViews.length,b.bufferViews.length);
  let length=0;
  b.bufferViews.forEach((v,i)=>{
    const original=a.bufferViews[i],ref=src.subarray(original.byteOffset,original.byteOffset+original.byteLength);
    const ext=v.extensions?.EXT_meshopt_compression;
    const {buffer,byteOffset,extensions,...fields}=v;
    assert.deepEqual({...fields,buffer:0,byteOffset:original.byteOffset},original);
    const out=Buffer.alloc(v.byteLength);
    if(ext){
      assert.equal(ext.count*ext.byteStride,out.length);
      MeshoptDecoder.decodeGltfBuffer(out,ext.count,ext.byteStride,buf.subarray(ext.byteOffset,ext.byteOffset+ext.byteLength),ext.mode,ext.filter);
    }else buf.copy(out,0,byteOffset,byteOffset+out.length);
    assert.ok(out.equals(ref),name+' view '+i);
    length+=out.length;
  });
  console.log(name,b.bufferViews.length,'views verified, header',size,'decoded geometry',length);
  allBytes+=length;
}
console.log('PASS',allBytes,'bytes',allBytes/1048576,'MiB');
