// A tapered graver in an unwrapped cylinder. Work in millimetres and use
// metres only for glTF positions. All lettering is real, closed metal.
const TAU=Math.PI*2, h=.634;
const faceCount=part=>part.indices.length/3;

function measure(mark) {
  const font=mark.style==='sans'?'600 168px system-ui, sans-serif':
    '500 168px "Noto Serif CJK SC","Songti SC","SimSun",serif';
  const a=document.createElement('canvas').getContext('2d');
  a.font=font;
  const box=a.measureText(mark.text);
  const w=box.actualBoundingBoxLeft+box.actualBoundingBoxRight;
  const n=box.actualBoundingBoxAscent+box.actualBoundingBoxDescent;
  if(!(w>0 && n>0)) throw Error('请输入可显示的文字');
  const width=w*mark.size/n;
  if(width>10.9) throw Error('这行字太长了，请缩小字号或减少几个字');
  return {font,box,n,width};
}

function cutSurface(mark, n) {
  const {width,font,n:pixels,box}=measure(mark);
  const dy=2*h/n;
  // Sample the embossing master at four times the machining resolution.
  const m=2*Math.ceil((width+.48)/dy/2), dx=(width+.48)/m;
  const c=document.createElement('canvas');
  c.width=(m+1)*4;c.height=(n+1)*4;
  const ctx=c.getContext('2d',{willReadFrequently:true});
  ctx.translate(c.width/2,c.height/2);
  ctx.scale(4*mark.size/(pixels*dx),4*mark.size/(pixels*dy));
  ctx.font=font;ctx.textAlign='left';ctx.textBaseline='alphabetic';
  ctx.lineJoin='round';
  const x=(box.actualBoundingBoxLeft-box.actualBoundingBoxRight)/2;
  const y=(box.actualBoundingBoxAscent-box.actualBoundingBoxDescent)/2;
  ctx.lineWidth=1.45;
  ctx.strokeText(mark.text,x,y);ctx.fillText(mark.text,x,y);
  const alpha=ctx.getImageData(0,0,c.width,c.height).data;
  const raw=new Float32Array((m+1)*(n+1)),bed=raw.slice();
  for(let a=0;a<=m;a++)for(let b=0;b<=n;b++){
    let count=0;
    for(let i=0;i<4;i++)for(let j=0;j<4;j++)
      count+=alpha[4*((4*(n-b)+j)*c.width+4*a+i)+3];
    raw[a*(n+1)+b]=count/(255*16);
  }
  const step=n+1;
  // The round shoulder on the tool leaves a narrow rolled edge and an
  // inclined flank, including inside the small counters of Chinese glyphs.
  for(let a=1;a<m;a++)for(let b=1;b<n;b++){
    const i=a*step+b;
    const d=.53*raw[i]+.091*(raw[i-1]+raw[i+1]+raw[i-step]+raw[i+step])+
        .0265*(raw[i-step-1]+raw[i-step+1]+raw[i+step-1]+raw[i+step+1]);
    bed[i]=mark.depth*d;
  }
  return {m,n,dx,dy,bed,width};
}

function inscribe(mark, map) {
  const {n,m,dx,dy,bed}=map;
  const {x:X,r:R}=die;
  const pos=[],normal=[],tex=[],index=[];
  function vertex(phi,v,r,axial,radial,along=0){
    const t=phi===Math.PI?-Math.PI:phi;
    const s=Math.sin(t),c=Math.cos(t);
    const len=Math.hypot(axial,radial,along);
    const id=pos.length/3;
    pos.push((X+v)/1000,c*r/1000,s*r/1000);
    normal.push(axial/len,(radial*c-along*s)/len,(radial*s+along*c)/len);
    tex.push(.5+.36*v,.5+phi/TAU);
    return id;
  }
  // Stitch two ordered profiles of unequal sampling. Each boundary
  // vertex is shared. No T-junctions at the edges of a glyph.
  function zipper(a,b,reverse=false) {
    let i=0,j=0;
    function face(x,y,z){if(reverse)index.push(x,z,y);else index.push(x,y,z)}
    while(i<a.length-1||j<b.length-1){
      const nextA=i+1<a.length?a[i+1][0]:Infinity;
      const nextB=j+1<b.length?b[j+1][0]:Infinity;
      if(nextA<=nextB){
        face(a[i][1],a[i+1][1],b[j][1]);
        i++;
      }else{
        face(a[i][1],b[j+1][1],b[j][1]);
        j++;
      }
    }
  }
  const count=192, step=n+1, end=m*dx/(2*R), stamped=[];
  const rail=(k)=>Math.PI*(2*k/count-1);
  // Keep the rear of the shank sparse. The graver never crosses that
  // meridian. Leave at least half a step at the transition.
  for(let k=0;k<=count;k++){
    if(rail(k)<-end-.5*dx/R)stamped.push([rail(k),null]);
  }
  for(let a=0;a<=m;a++)stamped.push([(a-m/2)*dx/R,a]);
  for(let k=0;k<=count;k++){
    if(rail(k)>end+.5*dx/R)stamped.push([rail(k),null]);
  }
  const front=[],rear=[];
  let prev=null;
  for(const [phi,a] of stamped){
    const column=[];
    for(let b=0;b<=n;b++){
      const v=b===n?h:b*dy-h;
      let d=0,du=0,dv=0;
      if(b!==0 && b!==n){
        if(a===null)continue;
        const j=a*step+b;
        const u0=a===0?0:bed[j-step],u1=a===m?0:bed[j+step];
        d=bed[j];
        // Remove only flat, uncut intervals. Retain periodic samples to
        // keep the lateral triangles near the stroke well conditioned.
        if(!d&&!u0&&!u1&&!bed[j-1]&&!bed[j+1]&&b%9)continue;
        du=(u1-u0)/(2*dx);
        dv=(bed[j+1]-bed[j-1])/(2*dy);
        const sweep=d/mark.depth;
        du+=.29*sweep;dv+=.178*sweep;
      }
      column.push([v,vertex(phi,v,R-d,dv,1,du)]);
    }
    front.push([phi,column[0][1]]);
    rear.push([phi,column.at(-1)[1]]);
    if(prev)zipper(prev,column,true);
    prev=column;
  }
  const side=[[.666,7.279],[.699,7.253],[.736,7.212],[.768,7.224],[.803,7.269],
    [.852,7.283],[.896,7.279],[.945,7.245],[.976,7.191],[.99,7.066],[.99,6.91]].map(([v,r])=>[v,r+R-7.283]);
  const rows=[[h,R],...side,...side.slice().reverse().map(([v,r])=>[-v,r]),[-h,R]];
  let last=rear;
  const slope=([u,r],[v,s])=>Math.atan2(s-r,v-u);
  for(let i=1;i<rows.length-1;i++){
    const [v,r]=rows[i],line=[];
    const a=slope(rows[i-1],rows[i]),b=slope(rows[i],rows[i+1]);
    const p=Math.cos(a)+Math.cos(b),q=-Math.sin(a)-Math.sin(b);
    for(let k=0;k<=count;k++)line.push([rail(k),vertex(rail(k),v,r,q,p)]);
    zipper(last,line);last=line;
  }
  zipper(last,front);
  if(pos.length/3>=65536)throw Error('刻纹过密，请减少字数');
  return {name:'Incised band',role:'trim',POSITION:new Float32Array(pos),NORMAL:new Float32Array(normal),
    TEXCOORD_0:new Float32Array(tex),indices:new Uint16Array(index)};
}

function compose(mark) {
  const room=60000-baseCap.reduce((n,c)=>n+faceCount(c),0);
  for(const resolution of [82,74,66,58,50,42]){
    const tool=cutSurface(mark,resolution);
    const ring=inscribe(mark,tool);
    if(faceCount(ring)<=room)return {ring,tool};
  }
  throw Error('刻纹过密，请减少字数');
}
