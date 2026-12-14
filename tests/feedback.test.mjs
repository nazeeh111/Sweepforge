import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {pose} from '../sweepforge/assets/geometry.js';

// Execute actual handlers, substituting only DOM and HTTP. The separate native
// browser acceptance pass checks layout and real downloads.
function studio({reducedMotion=false}={}) {
  const nodes=new Map(), strokes=[], labels=[];
  const drawing={
    setTransform(){},clearRect(){strokes.length=0;labels.length=0;},setLineDash(value){this.dash=value;},
    beginPath(){this.path=[];},moveTo(...args){this.path.push(args);},lineTo(...args){this.path.push(args);},
    arc(x,y,r){this.path.push([x,y,r]);},fill(){},fillText(text){labels.push(text);},
    stroke(){strokes.push({points:this.path,color:this.strokeStyle,width:this.lineWidth,cap:this.lineCap,dash:this.dash});}
  };
  function node(tag='div') {
    return {tag,handlers:{},children:[],value:'0',dataset:{},style:{},disabled:false,hidden:false,textContent:'',
      classList:{toggle(){}},setAttribute(name,value){this[name]=value;},hasAttribute(){return false;},
      addEventListener(k,f){this.handlers[k]=f;},getContext(){return drawing;},append(...items){this.children.push(...items);},
      replaceChildren(...items){this.children=items;},querySelectorAll(){return [];},
      click(){},scrollIntoView(){},focus(){}};
  }
  const document={getElementById(id){if(!nodes.has(id))nodes.set(id,Object.assign(node(),{id}));return nodes.get(id);},
    createElement:node,createTextNode:text=>({textContent:text})};
  const context=vm.createContext({document,structuredClone,Blob,pose,devicePixelRatio:1,matchMedia:()=>({matches:reducedMotion}),
    setTimeout:()=>0,clearTimeout(){},requestAnimationFrame(){},
    URL:{createObjectURL:()=> 'blob:export',revokeObjectURL(){}},fetch:()=>{throw Error('Unexpected HTTP');}});
  const source=fs.readFileSync(new URL('../sweepforge/assets/app.js',import.meta.url),'utf8')
    .replace(/^import .*\n/,'').replace("if(typeof document!=='undefined')start();",'');
  vm.runInContext(source+'\nthis.studio={state,operation,exportDesign,invalidate,start,view,draw,request,renderResult};',context);
  const api=context.studio;
  api.state.request={target:[[0,0]],obstacles:[],components:'tool',pathToleranceMm:2,
    linkRadiusMm:2,toolRadiusMm:0,clearanceMm:0,dimensionToleranceMm:0,budget:8000};
  api.state.design={groundMm:80,z:[22,72,66,85,30,.7,-.3,5,-8]};
  for(const k of ['pathToleranceMm','linkRadiusMm','toolRadiusMm','clearanceMm','dimensionToleranceMm','budget'])document.getElementById(k).value=String(api.state.request[k]);
  document.getElementById('components').value='tool';
  ['r','p','q','u','v','phase','yaw','ox','oy'].forEach((k,i)=>document.getElementById('dim-'+k).value=String(api.state.design.z[i]));
  const result={request:api.state.request,design:api.state.design,
    report:{state:'collision',inputSha256:'saved-result',cells:6,witness:{angleRad:5}}};
  api.state.result=result;api.state.current=true;
  return {...api,nodes,context,result,strokes,labels,$:id=>document.getElementById(id)};
}
function deferred(){let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};}

test('new calculation replaces previous verdict and witness with pending feedback',async()=>{
  const s=studio(),reply=deferred();s.context.fetch=()=>reply.promise;
  s.$('witness').hidden=false;s.$('resultTitle').textContent='A collision is confirmed.';
  s.$('metrics').append({textContent:'old evidence'});
  const running=s.operation('check');
  assert.equal(s.state.current,false);assert.equal(s.$('witness').hidden,true);
  assert.match(s.$('resultTitle').textContent,/Checking the full revolution/);
  assert.equal(s.$('metrics').children.length,0);assert.equal(s.$('export').disabled,true);
  reply.resolve({ok:true,json:async()=>s.result});await running;
  assert.equal(s.state.current,true);assert.equal(s.$('witness').hidden,false);
  assert.match(s.$('resultTitle').textContent,/collision is confirmed/);
});

test('failed export keeps draft and current check, shows retry, releases controls',async()=>{
  const s=studio(),request=structuredClone(s.state.request);
  s.context.fetch=async()=>({ok:false,json:async()=>({error:'Worker deadline exceeded.'})});
  await s.exportDesign();
  assert.match(s.$('identity').textContent,/EXPORT FAILED/);
  assert.match(s.$('notice').textContent,/draft is retained.*Retry Export/);
  assert.equal(s.$('notice').hidden,false);assert.equal(s.$('export').disabled,false);
  assert.equal(s.state.busy,false);assert.equal(s.state.current,true);
  assert.deepEqual(s.state.request,request);
});

test('late calculation failure cannot replace feedback for edited inputs',async()=>{
  const s=studio(),reply=deferred();s.context.fetch=()=>reply.promise;
  const running=s.operation('check');s.invalidate();reply.reject(Error('old request failed'));await running;
  assert.equal(s.$('identity').textContent,'EDITED · RECALCULATE');
  assert.match(s.$('resultLabel').textContent,/INPUT CHANGED/);assert.equal(s.$('export').disabled,true);
});

test('late export failure cannot overwrite feedback for edited inputs',async()=>{
  const s=studio(),reply=deferred();s.context.fetch=()=>reply.promise;
  const running=s.exportDesign();s.invalidate();reply.reject(Error('old export failed'));await running;
  assert.equal(s.$('identity').textContent,'EDITED · RECALCULATE');assert.equal(s.$('notice').hidden,true);
  assert.equal(s.$('export').disabled,true);
});

test('reduced motion starts paused and startup failure gives a recovery action',async()=>{
  const s=studio({reducedMotion:true});assert.equal(s.state.playing,false);
  s.context.fetch=async()=>({ok:false});await s.start();
  assert.equal(s.$('play')['aria-label'],'Play animation');
  assert.equal(s.$('identity').textContent,'WORKSHOP NOT LOADED');
  assert.match(s.$('resultText').textContent,/server running, then reload/);
});

test('the real Studio jump stops playback at the unrounded nominal witness',async()=>{
  const s=studio({reducedMotion:true});
  const w={component:'tool',obstacle:0,angleRad:5.252350217720435,angleInterval:[5.249282256144665,5.255418179296205]};
  s.result.report.witness=w;
  s.context.fetch=async()=>({ok:true,json:async()=>s.result});
  await s.operation('check');
  assert.match(s.$('resultText').textContent,/Tool · obstacle 1/);
  s.$('witness').onclick();
  assert.equal(s.state.playing,false);
  assert.ok(Math.abs(s.state.phase-300.9375)<1e-10);
  assert.equal(s.$('phaseValue').textContent,'300.93750000°');
});

test('AD and all moving capsules use nominal radii at either scale, with no body in tool-only mode',()=>{
  const s=studio({reducedMotion:true});
  Object.assign(s.state.request,{components:'all',obstacles:[{x:40,y:-4,radius:.5}],
    target:[[0,0],[80,0]],linkRadiusMm:5,clearanceMm:0});
  s.state.design.z=[22,72,66,85,30,0,0,0,0];
  s.result.report.witness={component:'AD',obstacle:0,angleRad:.012,angleInterval:[.01,.014]};
  s.renderResult(s.result);
  s.$('witness').onclick();
  for (const [clientWidth,clientHeight] of [[760,490],[320,350]]) {
    Object.assign(s.$('stage'),{clientWidth,clientHeight});
    s.draw();
    const bars=s.strokes.filter(x=>x.cap==='round');
    assert.equal(bars.length,6);
    for(const bar of bars)assert.equal(bar.width,10*s.view().scale);
    const ad=bars.find(x=>x.color==='#74877b');
    const [[,y,r]]=s.strokes.find(x=>x.color==='#973b29').points;
    const gap=Math.abs(ad.points[0][1]-y)-r-ad.width/2;
    assert.ok(Math.abs(gap/s.view().scale+1.5)<1e-10);
    assert.ok(s.labels.includes('POINT TOOL'));
  }
  s.$('components').value='tool';
  s.$('components').onchange();
  s.draw();
  assert.match(s.$('shapeScope').textContent,/Tool only.*AD.*excluded/);
  assert.ok(!s.strokes.some(x=>x.color==='#74877b'));
  assert.equal(s.strokes.filter(x=>x.cap==='round'&&x.width===1&&x.dash.length===2).length,6);
  assert.equal(s.$('witness').hidden,true);
});

test('a sample distinguishes contact from strict overlap without upgrading the verdict',()=>{
  const s=studio();
  for(const [gap,display] of [[0,'Contact · 0.000'],[-.1,'Overlap · -0.100'],[-5e-10,'Overlap · -5.00e-10'],[.01,'Misses · 0.010']]) {
    s.renderResult({report:{state:'unresolved'},baseline:{minimumGapMm:gap,intersects:gap<=0}});
    assert.equal(s.$('metrics').children[2].children[0].textContent,display+' mm');
    assert.equal(s.$('witness').hidden,true);
  }
});

test('rechecking can raise only the budget and gives separate cap guidance',()=>{
  const s=studio();
  const budget=s.$('budget');
  const exhausted=value=>s.renderResult({report:{state:'unresolved',work:value,budget:value,
    remainingCells:1,reason:'Finite total interval-work budget exhausted'}});
  budget.value='1';budget.handlers.input();
  const before=s.request();
  exhausted(1);
  assert.match(s.$('resultText').textContent,/Raise Interval budget.*Check current dimensions/);
  budget.value='8';budget.handlers.input();
  assert.equal(s.$('export').disabled,true);
  assert.deepEqual(s.request(),{...before,budget:8});
  exhausted(8000);
  assert.match(s.$('resultText').textContent,/8,000-unit limit.*unresolved/);
  assert.doesNotMatch(s.$('resultText').textContent,/Raise/);
  for(const raw of ['0','2.5','8001','']) {
    budget.value=raw;
    assert.throws(()=>s.request(),/whole interval budget/);
  }
});

test('collision and unresolved card text meet normal text contrast',()=>{
  const css=fs.readFileSync(new URL('../sweepforge/assets/style.css',import.meta.url),'utf8');
  const lightness=hex=>{
    const levels=hex.match(/[0-9a-f]{2}/g).map(v=>parseInt(v,16)/255)
      .map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);
    return .2126*levels[0]+.7152*levels[1]+.0722*levels[2];
  };
  const colors=[css.match(/--muted:(#[\da-f]{6})/)[1],css.match(/--ink:(#[\da-f]{6})/)[1],
    css.match(/\.resultcard p\{[^}]*color:(#[\da-f]{6})/)[1]];
  for(const state of ['collision','unresolved']) {
    const surface=css.match(new RegExp('resultcard\\.'+state+'\\{background:(#[a-f0-9]{6})'))[1];
    for(const text of colors)assert.ok((lightness(surface)+.05)/(lightness(text)+.05)>=4.5);
  }
});
