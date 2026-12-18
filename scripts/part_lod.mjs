// Pack selected v2 meshes at the delivery resolution. Work in mm with
// attribute error weights tuned to the physical width of reflected lines.
// No vertex positions or surface normals may be averaged across a bevel.
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const r=createRequire(resolve(process.argv[2],'package.json'));
const {MeshoptSimplifier:mesh}=await import(pathToFileURL(r.resolve('meshoptimizer')));
await mesh.ready;
const src=readFileSync(0);
let offset=0;
function array(count,Type=Float32Array){
  const a=new Type(src.buffer,src.byteOffset+offset,count);
  offset+=a.byteLength;
  return a;
}
while(offset<src.length){
  const [vertices,indices]=array(2,Uint32Array);
  const v=array(3*vertices), attributes=array(5*vertices), faces=array(indices,Uint32Array);
  const [limit,keep]=array(2);
  const lock=new Uint8Array(vertices);
  let low=Infinity,high=-Infinity;
  for(let j=0;j<vertices;j++){
    low=Math.min(low,v[3*j]);
    high=Math.max(high,v[3*j]);
  }
  // Never move a socket, die registration edge or stop.
  for(let j=0;j<vertices;j++) if(v[3*j]===low||v[3*j]===high)lock[j]=1;
  const [out,err]=mesh.simplifyWithAttributes(faces,v,3,attributes,5,[.052,.052,.052,.031,.031],
    lock,Math.ceil(indices*keep/3)*3,limit,['ErrorAbsolute','LockBorder','PreserveFolds']);
  assert.ok(err<=limit+1e-6);
  const header=Buffer.alloc(8);
  header.writeUInt32LE(out.length);header.writeFloatLE(err,4);
  process.stdout.write(header);
  process.stdout.write(Buffer.from(out.buffer,out.byteOffset,out.byteLength));
}
