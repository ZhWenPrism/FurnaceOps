const assert=require('node:assert/strict'),test=require('node:test'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8').replace(/\nstart\(\);\s*$/,'');
function app(fetch){
  const elements=new Map();
  function el(tag){return {tag,children:[],value:'',disabled:false,
    setAttribute(){},append(...items){this.children.push(...items);},
    replaceChildren(...items){this.children=items;},addEventListener(){}};}
  const document={querySelectorAll:()=>[],createElement:el,createElementNS:(_,tag)=>el(tag),
    getElementById(id){if(!elements.has(id))elements.set(id,el(id));return elements.get(id);}};
  const view=vm.runInNewContext(source+'\n({selectAsset,start,state})',{document,fetch,URLSearchParams,
    AbortController,setTimeout:()=>0,clearTimeout(){}});
  return {...view,el:id=>document.getElementById(id)};
}
const response=value=>({ok:true,json:async()=>value});
const asset=id=>({asset:{id,name:'Module '+id,region:'Example',source_status:'已记录',
  observed_at:'2026-10-11T10:00:00+08:00',quality:'valid',value:12.3}});
const series=id=>({asset_id:id,items:[{timestamp:'2026-10-11T10:00:00+08:00',value:12.3}]});
function requests(fail){
  return async url=>{
    if(url.startsWith('/api/records?'))return response({total:0,items:[]});
    const isSeries=url.endsWith('/series');
    if((fail==='series'&&isSeries)||(fail==='detail'&&!isSeries))throw new Error(fail+' unavailable');
    return response(isSeries?series('D-01'):asset('D-01'));
  };
}

const flush=()=>new Promise(resolve=>setImmediate(resolve));
test('detail renders while history remains pending',async()=>{
  let finish;
  const view=app(url=>{
    if(url.endsWith('/series'))return new Promise(resolve=>{finish=resolve;});
    return Promise.resolve(response(url.startsWith('/api/records?')?{total:0,items:[]}:asset('A')));
  });
  const pending=view.selectAsset('A');
  await flush();
  assert.equal(view.el('asset-name').textContent,'Module A');
  finish(response(series('A')));await pending;
});
test('history renders while detail remains pending',async()=>{
  let finish;
  const view=app(url=>{
    if(url==='/api/assets/A')return new Promise(resolve=>{finish=resolve;});
    return Promise.resolve(response(url.endsWith('/series')?series('A'):{total:0,items:[]}));
  });
  const pending=view.selectAsset('A');
  await flush();
  assert.equal(view.el('chart').children.length,1);
  finish(response(asset('A')));await pending;
});
test('a summary failure does not hide the asset inventory',async()=>{
  const view=app(async url=>{
    if(url==='/api/summary')throw new Error('summary unavailable');
    if(url==='/api/assets')return response({items:[{id:'A',name:'Module A',x:0,y:0,quality:'valid'}]});
    return response(url.endsWith('/series')?series('A'):url.startsWith('/api/records?')?{total:0,items:[]}:asset('A'));
  });
  await view.start();
  assert.equal(view.el('asset-id').textContent,'A');
  assert.equal(view.el('value').textContent,'12.3');
  assert.match(view.el('error').textContent,/summary unavailable/);
});
test('a pending inventory does not delay the summary',async()=>{
  let finish;
  const view=app(async url=>{
    if(url==='/api/assets')return new Promise(resolve=>{finish=resolve;});
    return response({total:5,snapshot:'2026-10-11T10:00:00+08:00',quality_counts:{valid:3,stale:1,missing:1}});
  });
  const pending=view.start();await flush();
  assert.equal(view.el('total').textContent,5);
  finish(response({items:[]}));await pending;
});
