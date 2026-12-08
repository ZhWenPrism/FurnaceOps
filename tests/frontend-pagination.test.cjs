const assert=require('node:assert/strict'),test=require('node:test'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8').replace(/\nstart\(\);\s*$/,'');
function app(fetch){
  const elements=new Map();
  function el(tag){return {tag,children:[],handlers:{},value:'',disabled:false,
    setAttribute(){},append(...items){this.children.push(...items);},
    replaceChildren(...items){this.children=items;},addEventListener(event,fn){this.handlers[event]=fn;}};}
  const document={querySelectorAll:()=>[],createElement:el,createElementNS:(_,tag)=>el(tag),
    getElementById(id){if(!elements.has(id))elements.set(id,el(id));return elements.get(id);}};
  const view=vm.runInNewContext(source+'\n({loadRecords,state})',{document,fetch,URLSearchParams,
    AbortController,setTimeout:()=>0,clearTimeout(){}});
  return {...view,el:id=>document.getElementById(id)};
}
function response(total,offset,size=100){return {ok:true,json:async()=>({total,
  items:Array.from({length:Math.min(size,total-offset)},(_,i)=>({
    id:'R-'+(offset+i),timestamp:'2026-10-11T10:00:00+08:00',asset_id:'D-01',
    stage:'检查',title:'Example',result:'已记录',note:'Example'}))})};}

test('records beyond the first hundred can be reached and exported in full',async()=>{
  const queries=[];
  const view=app(async url=>{const query=new URL(url,'http://localhost').searchParams;queries.push(query);
    return response(205,Number(query.get('offset')||0));});
  view.el('scope').value='selected';
  await view.loadRecords();
  assert.equal(queries[0].get('limit'),'100');
  assert.equal(view.el('rows').children.length,100);
  assert.equal(view.el('record-prev').disabled,true);
  assert.equal(view.el('record-next').disabled,false);
  assert.equal(view.el('record-range').textContent,'1 至 100 / 205');
  await view.el('record-next').handlers.click();
  assert.equal(queries[1].get('offset'),'100');
  await view.el('record-next').handlers.click();
  assert.equal(view.el('rows').children.length,5);
  assert.equal(view.el('record-range').textContent,'201 至 205 / 205');
  assert.equal(view.el('record-next').disabled,true);
  assert.equal(view.el('record-prev').disabled,false);
  const exported=new URL(view.el('export').href,'http://localhost');
  assert.equal(exported.searchParams.get('asset_id'),'D-01');
  assert.equal(exported.searchParams.has('offset'),false);
  assert.equal(exported.searchParams.has('limit'),false);
  await view.el('record-prev').handlers.click();
  assert.equal(view.state.recordOffset,100);
});

test('changing a filter returns to the first page',async()=>{
  const queries=[];
  const view=app(async url=>{queries.push(new URL(url,'http://localhost').searchParams);
    return response(205,Number(queries.at(-1).get('offset')||0));});
  await view.loadRecords(100);
  view.el('stage').value='检查';
  await view.el('stage').handlers.change({type:'change'});
  assert.equal(queries.at(-1).get('offset'),'0');
  assert.equal(queries.at(-1).get('stage'),'检查');
});

test('an older page response cannot replace the current page or its controls',async()=>{
  const pending=new Map();
  const view=app(url=>new Promise(resolve=>pending.set(Number(new URL(url,'http://localhost').searchParams.get('offset')||0),resolve)));
  const first=view.loadRecords(0),second=view.loadRecords(100);
  pending.get(100)(response(205,100));await second;
  pending.get(0)(response(205,0));await first;
  assert.equal(view.state.recordOffset,100);
  assert.equal(view.el('record-range').textContent,'101 至 200 / 205');
  assert.equal(view.el('record-prev').disabled,false);
});

test('the page contains accessible navigation controls',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../static/index.html'),'utf8');
  for(const id of ['record-prev','record-next','record-range'])assert.ok(html.includes('id="'+id+'"'));
  assert.match(html,/aria-label="作业记录分页"/);
});
