const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8');
test('a large finite series renders without spreading every value as an argument',()=>{
  const elements=new Map();
  const el=tag=>({tag,attrs:{},children:[],addEventListener(){},setAttribute(k,v){this.attrs[k]=String(v);},append(...c){this.children.push(...c);},replaceChildren(...c){this.children=c;}});
  const document={querySelectorAll:()=>[],getElementById(id){if(!elements.has(id))elements.set(id,el('div'));return elements.get(id);},createElementNS:(_,tag)=>el(tag),createElement:tag=>el(tag)};
  const fetch=()=>new Promise(()=>{});
  const view=vm.runInNewContext(source+'\n;({renderChart})',{document,fetch,URLSearchParams,AbortController,setTimeout:()=>0,clearTimeout(){} });
  const items=Array.from({length:200000},(_,i)=>({timestamp:'2026-11-20T00:00:00Z',value:i%3}));
  assert.doesNotThrow(()=>view.renderChart({asset_id:'synthetic',items}));
  const chart=elements.get('chart').children[0],line=chart.children.find(c=>c.tag==='path');
  assert.ok(line.attrs.d.startsWith('M40.0'));
  assert.ok(!line.attrs.d.includes('NaN'));
});
