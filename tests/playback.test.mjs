// Exercise the actual standalone page and its archived case, including
// the sub-frame angle and the nominal point that has zero geometric radius.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';

const archived=readFileSync(new URL('../docs/index.html', import.meta.url),'utf8');
const source=readFileSync(new URL('../sweepforge/assets/playback.js',import.meta.url),'utf8');

function page(input){
  const nodes={},radii=[],scales=[],bars=[];
  const context={
    setTransform(...args){if(args[0]!==1)scales.push(args[0]);},clearRect(){},
    stroke(){
      if(['#91a4ae88','#f8ce84','#eae1cb'].includes(this.strokeStyle))
        bars.push({color:this.strokeStyle,radius:this.lineWidth/2,cap:this.lineCap});
    },fill(){},lineTo(){},moveTo(){},beginPath(){},arc(x,y,r){radii.push(r);}
  };
  const el=id=>nodes[id]??=( {value:'0',width:1100,height:580,
    setAttribute(k,v){this[k]=v;},getContext(){return context;}});
  el('frozen').textContent=JSON.stringify(input);
  const sandbox=vm.createContext({document:{getElementById:el,addEventListener(){}},
     requestAnimationFrame(){},cancelAnimationFrame(){}});
  vm.runInContext(source,sandbox);
  return {el,read:code=>vm.runInContext(code,sandbox),radii,scales,bars};
}

test('archive keeps the exact witness on jump and zoom, a point marker and independent gap',()=>{
  assert.ok(archived.includes(source));
  const packet=JSON.parse(archived.match(/<script id="frozen" type="application\/json">(.*?)<\/script>/s)[1]);
  const {el,read,radii,scales}=page(packet);
  assert.equal(packet.request.toolRadiusMm,0);
  assert.ok(radii.at(-1)>0);
  el('witness').onclick();
  const theta=Number(el('phase').value)*Math.PI/180;
  const [lo,hi]=packet.witness.angleInterval;
  assert.ok(theta>=lo&&theta<=hi);
  const nominal=read('gap(pose(witness.angleRad))');
  assert.ok(nominal<0);
  const overview=scales.at(-1);
  el('focus-obstacle').onclick();
  assert.ok(scales.at(-1)>overview);
  assert.equal(el('focus-obstacle')['aria-pressed'],'true');
  assert.equal(Number(el('phase').value)*Math.PI/180,theta);
  assert.match(el('inspection').textContent,/tool · obstacle 1.*−|tool · obstacle 1.*-/);
  el('play').onclick();
  el('phase').oninput();
  assert.equal(read('playing'),false);
});

test('no saved witness leaves ordinary archive playback available',()=>{
  const packet=JSON.parse(archived.match(/<script id="frozen" type="application\/json">(.*?)<\/script>/s)[1]);
  const {el}=page({...packet,witness:null});
  assert.equal(el('witness').onclick,undefined);
  el('phase').value='90';
  el('phase').oninput();
  assert.equal(el('phase-value').textContent,'90.00000000°');
});


test('portable playback draws all six nominal radii or only thin excluded guides',()=>{
  const packet=JSON.parse(archived.match(/<script id="frozen" type="application\/json">(.*?)<\/script>/s)[1]);
  for(const radius of [5,.01]) {
    packet.request.components='all';
    packet.request.linkRadiusMm=radius;
    const {bars}=page(packet);
    assert.equal(bars.length,6);
    assert.ok(bars.every(b=>b.cap==='round'&&Math.abs(b.radius-radius)<1e-10));
  }
  packet.request.components='tool';
  packet.request.linkRadiusMm=5;
  const {bars,scales}=page(packet);
  assert.ok(bars.every(b=>b.color==='#91a4ae88'&&Math.abs(b.radius*scales.at(-1)-.5)<1e-10));
});
