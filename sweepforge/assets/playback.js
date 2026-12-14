const frozen=JSON.parse(document.getElementById('frozen').textContent);
const req=frozen.request, design=frozen.design;
const [r,p,q,u,v,phase,yaw,ox,oy]=design.z, g=design.groundMm;
const cv=document.getElementById('scene'), cx=cv.getContext('2d');
function pose(angle){
 const theta=angle+phase, A=[0,0], D=[g,0], B=[r*Math.cos(theta),r*Math.sin(theta)];
 const dx=D[0]-B[0],dy=D[1]-B[1],d=Math.hypot(dx,dy);
 if(!(d>0))throw Error('Degenerate pose');
 const a=(p*p-q*q+d*d)/(2*d),h2=p*p-a*a;
 if(!(h2>0))throw Error('Assembly branch is not strictly closed');
 const h=Math.sqrt(h2),ex=dx/d,ey=dy/d,C=[B[0]+a*ex-h*ey,B[1]+a*ey+h*ex];
 const tx=(C[0]-B[0])/p,ty=(C[1]-B[1])/p,P=[B[0]+u*tx-v*ty,B[1]+u*ty+v*tx];
 const cs=Math.cos(yaw),sn=Math.sin(yaw);
 return Object.fromEntries(Object.entries({A,B,C,D,P}).map(([k,[x,y]])=>[k,[ox+cs*x-sn*y,oy+sn*x+cs*y]]));
}
const controls=['AB','BC','CD','BP','CP','AD'];
let cloud=[...req.target], path=[];
try{for(let i=0;i<=720;i++){let f=pose(i*Math.PI/360);path.push(f.P);cloud.push(...Object.values(f));}}
catch(err){document.getElementById('playback-message').textContent='Playback unavailable: '+err.message;}
for(const o of req.obstacles){cloud.push([o.x-o.radius-req.clearanceMm,o.y-o.radius-req.clearanceMm],[o.x+o.radius+req.clearanceMm,o.y+o.radius+req.clearanceMm]);}
const margin=5+Math.max(req.linkRadiusMm,req.toolRadiusMm);
const xs=cloud.map(x=>x[0]),ys=cloud.map(x=>x[1]);
const minx=Math.min(...xs)-margin,maxx=Math.max(...xs)+margin,miny=Math.min(...ys)-margin,maxy=Math.max(...ys)+margin;
const byId = id => document.getElementById(id);
const witness = frozen.witness, slider = byId('phase');
const selected = witness && req.obstacles[witness.obstacle];
const body = witness?.component === 'tool' ? req.toolRadiusMm : req.linkRadiusMm;
const threshold = selected && selected.radius + req.clearanceMm + body;
const overview = Math.min((cv.width-40)/(maxx-minx),(cv.height-40)/(maxy-miny));
let zoom = false, playing = false, last = 0, animation;

function gap(f) {
 const [a,b] = witness.component === 'tool' ? 'PP' : witness.component;
 const [x,y] = f[a], dx = f[b][0]-x, dy = f[b][1]-y, norm = dx*dx+dy*dy;
 const t = norm ? Math.max(0,Math.min(1,((selected.x-x)*dx+(selected.y-y)*dy)/norm)) : 0;
 return Math.hypot(x+t*dx-selected.x,y+t*dy-selected.y)-threshold;
}

function draw(angle=Number(slider.value)*Math.PI/180) {
 const x=zoom?selected.x:(minx+maxx)/2, y=zoom?selected.y:(miny+maxy)/2;
 const scale=zoom?Math.max(overview,Math.min(cv.width,cv.height)/(5*threshold)):overview;
 cx.setTransform(1,0,0,1,0,0);
 cx.clearRect(0,0,cv.width,cv.height);
 cx.setTransform(scale,0,0,-scale,cv.width/2-x*scale,cv.height/2+y*scale);
 function line(points,color,width=1) {
  cx.strokeStyle=color;cx.lineWidth=width/scale;cx.beginPath();
  points.forEach(([x,y],i)=>i?cx.lineTo(x,y):cx.moveTo(x,y));cx.stroke();
 }
 function disk([x,y],radius,fill,outline) {
  cx.beginPath();cx.arc(x,y,radius,0,Math.PI*2);cx.fillStyle=fill;cx.fill();
  if(outline){cx.strokeStyle=outline;cx.lineWidth=2/scale;cx.stroke();}
 }
 line([...req.target,req.target[0]],'#74b4cc',2);
 line(path,'#e6b365',2);
 for(const o of req.obstacles){
  if(req.clearanceMm)disk([o.x,o.y],o.radius+req.clearanceMm,'#e37f8344','#e37f83');
  disk([o.x,o.y],o.radius,'#da6f7777','#ffada4');
 }
 try {
  const f=pose(angle);
  cx.lineCap='round';
  for(const name of controls){
   const color=req.components==='tool'?'#91a4ae88':name===witness?.component?'#f8ce84':'#eae1cb';
   const width=req.components==='tool'||!req.linkRadiusMm?1:2*req.linkRadiusMm*scale;
   line([f[name[0]],f[name[1]]],color,width);
  }
  for(const key of ['A','B','C','D'])disk(f[key],3/scale,'#111b27');
  if(req.toolRadiusMm)disk(f.P,req.toolRadiusMm,'#7febc599','#7febc5');
  disk(f.P,5/scale,'#7febc5','#111b27');
  if(selected)byId('inspection').textContent = witness.component+' · obstacle '+(witness.obstacle+1)+
   ' · current nominal gap ≈ '+gap(f).toPrecision(5)+' mm';
 } catch(err){byId('playback-message').textContent='Playback unavailable: '+err.message;}
 byId('phase-value').textContent=(angle*180/Math.PI).toFixed(8)+'°';
}
function pause(){
 playing=false;last=0;cancelAnimationFrame(animation);byId('play').textContent='Play';
}
function animate(now){
 if(!playing)return;
 if(last){slider.value=(Number(slider.value)+(now-last)*.03)%360;draw();}
 last=now;animation=requestAnimationFrame(animate);
}
byId('play').onclick=()=>{
 if(playing){pause();return;}
 playing=true;byId('play').textContent='Pause';animation=requestAnimationFrame(animate);
};
slider.oninput=()=>{pause();draw();};
if(witness) {
 byId('witness').onclick=()=>{
  pause();slider.value=witness.angleRad*180/Math.PI;draw(witness.angleRad);
 };
 byId('focus-obstacle').onclick=()=>{
  zoom=!zoom;byId('focus-obstacle').setAttribute('aria-pressed',String(zoom));draw();
 };
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});
draw();
