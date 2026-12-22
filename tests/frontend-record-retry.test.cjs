const assert=require('node:assert/strict'),test=require('node:test'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8').replace(/\nstart\(\);\s*$/,'');
function app(fetch){
  const elements=new Map();
  const el=tag=>({tag,children:[],handlers:{},value:'',disabled:false,
    setAttribute(){},append(...items){this.children.push(...items);},
    replaceChildren(...items){this.children=items;},addEventListener(name,fn){this.handlers[name]=fn;}});
  const document={querySelectorAll:()=>[],createElement:el,createElementNS:(_,tag)=>el(tag),
    getElementById(id){if(!elements.has(id))elements.set(id,el(id));return elements.get(id);}};
  const view=vm.runInNewContext(source+'\n({loadRecords,state})',{document,fetch,URLSearchParams,
    AbortController,setTimeout:()=>0,clearTimeout(){}});
  return {...view,el:id=>document.getElementById(id)};
}
const response=()=>({ok:true,json:async()=>({total:0,items:[]})});
test('failed first-page requests offer a retry with the same filters',async()=>{
  const queries=[];let fail=true;
  const view=app(async url=>{queries.push(new URL(url,'http://localhost').searchParams);
    if(fail)throw new Error('temporary outage');return response();});
  view.el('scope').value='selected';view.el('stage').value='检查';view.state.selected='D-02';
  await view.loadRecords();
  assert.equal(view.el('record-retry').hidden,false);
  assert.equal(typeof view.el('record-retry').handlers.click,'function');
  fail=false;
  await view.el('record-retry').handlers.click();
  assert.equal(queries.at(-1).get('offset'),'0');
  assert.equal(queries.at(-1).get('asset_id'),'D-02');
  assert.equal(queries.at(-1).get('stage'),'检查');
  assert.equal(view.el('record-retry').hidden,true);
  assert.equal(view.el('error').hidden,true);
});
test('retry preserves an unsuccessful later page and is hidden during the request',async()=>{
  let finish,attempt=0;
  const view=app(async()=>{if(++attempt===1)throw new Error('temporary outage');
    return new Promise(resolve=>{finish=resolve;});});
  await view.loadRecords(100);
  assert.equal(view.el('record-retry').hidden,false);
  const pending=view.el('record-retry').handlers.click();
  assert.equal(view.state.recordOffset,100);
  assert.equal(view.el('record-retry').hidden,true);
  finish(response());await pending;
  assert.equal(view.el('record-retry').hidden,true);
});
test('the record retry action is an initially hidden button',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../static/index.html'),'utf8');
  assert.match(html,/<button[^>]*id="record-retry"[^>]*hidden[^>]*>重试<\/button>/);
});
