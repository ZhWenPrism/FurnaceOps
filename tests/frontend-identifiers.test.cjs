const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8');
test('selection encodes a complete asset identifier as one path segment',()=>{
  const elements=new Map(),requests=[];
  const el=()=>({children:[],addEventListener(){},setAttribute(){},append(...c){this.children.push(...c);},replaceChildren(...c){this.children=c;}});
  const document={querySelectorAll:()=>[],getElementById(id){if(!elements.has(id))elements.set(id,el());return elements.get(id);},createElementNS:()=>el(),createElement:()=>el()};
  const fetch=url=>{requests.push(url);return new Promise(()=>{});};
  const view=vm.runInNewContext(source+'\n;({selectAsset})',{document,fetch,URLSearchParams,AbortController,setTimeout:()=>0,clearTimeout(){} });
  const id='组件 / ?#';view.selectAsset(id);
  assert.ok(requests.includes('/api/assets/'+encodeURIComponent(id)));
  assert.ok(requests.includes('/api/assets/'+encodeURIComponent(id)+'/series'));
});
