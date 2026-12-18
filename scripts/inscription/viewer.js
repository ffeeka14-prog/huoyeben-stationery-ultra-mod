// One actual mesh for display and download. Compact studio light rig;
// colours and illumination are for inspection only. The host applies its
// own surface shaders, hardware colour, stickers and screen resolution.
function makeViewer(canvas) {
  const gl=canvas.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:true});
  if(!gl)throw Error('此浏览器未开启 WebGL 2。请用新版 Chrome 或 Edge 查看模型');
  const shader=(type,code)=>{
    const s=gl.createShader(type);
    gl.shaderSource(s,code);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
    return s;
  };
  const pr=gl.createProgram();
  gl.attachShader(pr,shader(gl.VERTEX_SHADER,`#version 300 es
    precision highp float;
    layout(location=0) in vec3 pos;
    layout(location=1) in vec3 normal;
    uniform vec2 bezel;
    uniform vec4 rot;
    uniform vec2 lens;
    out vec3 N;
    out vec3 loc;
    vec3 view(vec3 p) {
      float back=dot(rot.xy,p.yz);
      return vec3(rot.x*p.z-rot.y*p.y,rot.z*p.x-rot.w*back,rot.w*p.x+rot.z*back);
    }
    void main(){
      loc=pos*1000.-vec3(bezel.x,0.,0.);
      vec3 v=view(loc);
      gl_Position=vec4(v.x*lens.x,(v.y+rot.w*bezel.y)*lens.y-.10,-v.z/60.,1.);
      N=view(normal);
    }`));
  gl.attachShader(pr,shader(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    in vec3 N;
    in vec3 loc;
    out vec4 pixel;
    uniform vec3 metal;
    uniform vec3 resin;
    uniform vec2 bezel;
    uniform int surface;
    vec3 light(vec3 r,float blur){
      float a=atan(r.x,r.z), y=r.y;
      float u=abs(a+.78+y*.24);
      float main=1.-smoothstep(.22,.24+blur,u);
      float right=1.-smoothstep(.066,.095+blur,abs(a-1.10-y*.17));
      float window=1.-smoothstep(.1,.48+blur,abs(a-1.76+y*.26));
      float edge=1.-smoothstep(.047,.094+blur,abs(a+2.05-y*.23));
      float ceiling=1.-smoothstep(.16,.34+blur,abs(y-.72));
      float low=1.-smoothstep(.085,.23+blur,abs(y+.69));
      float glow=.082+.20*smoothstep(-.31,1.,r.z+r.y*.56)+.064*cos(a*3.4+.7*y);
      return vec3(.97,1.,1.)*glow+vec3(1.,.98,.91)*main*(2.55-.83*y)
        +vec3(.86,.94,1.)*(right*4.45+window*1.30+edge*2.55+ceiling*.91)
        +vec3(.89,.83,.68)*low*.43;
    }
    void main(){
      vec3 n=normalize(N);
      vec3 r=reflect(vec3(0.,0.,-1.),n);
      float rim=pow(1.-clamp(n.z,0.,1.),4.);
      vec3 c;
      if(surface==0){
        c=resin*(.26+.6*max(0.,dot(n,normalize(vec3(.5,.25,.95)))))+
          light(r,.20)*(.061+.47*rim);
      }else{
        vec3 shine=light(r,.31);
        c=mix(metal,vec3(1.),.45*rim)*shine+light(r,.095)*.064;
        if(surface==2) {
          float distanceToLip=max(0.,bezel.y-length(loc.yz));
          float shade=1.-.65*smoothstep(.0016,.046,distanceToLip);
          c*=mix(1.,shade,1.-smoothstep(.58,.636,abs(loc.x)));
        }
      }
      c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);
      pixel=vec4(pow(c,vec3(1./2.2)),1.);
    }`));
  gl.linkProgram(pr);
  if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pr));
  gl.useProgram(pr);
  const uniform=k=>gl.getUniformLocation(pr,k);
  const rot=uniform('rot'),lens=uniform('lens'),material=uniform('surface');
  const metal=uniform('metal'),resin=uniform('resin');
  function create(){
    const vao=gl.createVertexArray();
    gl.bindVertexArray(vao);
    const buffers=[0,1,2].map(()=>gl.createBuffer());
    let count=0;
    return {
      update(mesh){
        gl.bindVertexArray(vao);
        [mesh.POSITION,mesh.NORMAL].forEach((array,i)=>{
          gl.bindBuffer(gl.ARRAY_BUFFER,buffers[i]);
          gl.bufferData(gl.ARRAY_BUFFER,array,gl.STATIC_DRAW);
          gl.enableVertexAttribArray(i);
          gl.vertexAttribPointer(i,3,gl.FLOAT,false,0,0);
        });
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buffers[2]);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,mesh.indices,gl.STATIC_DRAW);
        count=mesh.indices.length;
      },
      draw(mode){
        gl.uniform1i(material,mode);
        gl.bindVertexArray(vao);
        gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_SHORT,0);
      }
    };
  }
  const bezel=uniform('bezel');
  const base=Array.from({length:Math.max(...Object.values(availableCaps).map(c=>Object.keys(c.parts).length))},create);
  const loadCap=()=>baseCap.forEach((p,i)=>base[i].update(p));
  loadCap();
  const stamp=create();
  let angle=-.04,elevation=-.055,zoom=1,scheme=0,raf=0;
  const swatches=[
    [[.97,.603,.212],[.004,.009,.012]],
    [[.72,.777,.86],[.006,.062,.051]],
    [[1.,.468,.268],[.045,.009,.013]]
  ];
  gl.enable(gl.DEPTH_TEST);gl.enable(gl.CULL_FACE);
  gl.clearColor(0,0,0,0);
  function frame(){
    raf=0;
    const ratio=Math.min(2.65,devicePixelRatio||1);
    const w=Math.round(canvas.clientWidth*ratio),k=Math.round(canvas.clientHeight*ratio);
    if(!w||!k)return;
    if(w!==canvas.width||k!==canvas.height){canvas.width=w;canvas.height=k}
    gl.viewport(0,0,w,k);
    gl.uniform4f(rot,Math.cos(angle),Math.sin(angle),Math.cos(elevation),Math.sin(elevation));
    const size=2*zoom/Math.max(19.15,8.35*w/k);
    gl.uniform2f(lens,size,size*w/k);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform3fv(metal,swatches[scheme][0]);
    gl.uniform3fv(resin,swatches[scheme][1]);
    gl.uniform2f(bezel,die.x,die.r);
    baseCap.forEach((p,i)=>base[i].draw(i?1:0));
    stamp.draw(2);
  }
  function paint(){if(!raf)raf=requestAnimationFrame(frame)}
  function rotate(to,tilt){
    angle=to; elevation=Math.max(-.75,Math.min(.75,tilt));
    paint();
  }
  let drag=null;
  canvas.addEventListener('pointerdown',e=>{
    if(drag)return;
    canvas.setPointerCapture(e.pointerId);drag=[e.pointerId,e.clientX,e.clientY,angle,elevation];
  });
  canvas.addEventListener('pointermove',e=>{
    if(drag?.[0]===e.pointerId)rotate(drag[3]-(e.clientX-drag[1])*4.25/(zoom*canvas.clientWidth),
                                        drag[4]+(e.clientY-drag[2])*.0035);
  });
  canvas.addEventListener('lostpointercapture',e=>{if(e.pointerId===drag?.[0])drag=null});
  canvas.addEventListener('keydown',e=>{
    if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
      e.preventDefault();
      rotate(angle+(e.key==='ArrowLeft'?.076:e.key==='ArrowRight'?-.076:0),
        elevation+(e.key==='ArrowUp'?.048:e.key==='ArrowDown'?-.048:0));
    }
  });
  new ResizeObserver(paint).observe(canvas);
  return {
    apply(mesh){stamp.update(mesh);paint()},
    swap(){loadCap();stamp.update({POSITION:new Float32Array(),NORMAL:new Float32Array(),indices:new Uint16Array()});paint()},
    close(value){zoom=value?1.82:1;paint()},
    tint(id){scheme=id;paint()},
    reset(){rotate(-.04,-.055)}
  };
}
