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
  const view=vm.runInNewContext(source+'\n({selectAsset,loadRecords,state})',{document,fetch,URLSearchParams,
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

test('changing assets cancels obsolete detail, history and record requests',async()=>{
  const signals=[];
  const view=app((url,options)=>{
    signals.push(options.signal);
    if(signals.length<=3)return new Promise((resolve,reject)=>{
      options.signal.addEventListener('abort',()=>reject(new Error('cancelled old request')),{once:true});
    });
    return Promise.resolve(response(url.startsWith('/api/records?')?{total:0,items:[]}:url.endsWith('/series')?series('new'):asset('new')));
  });
  const first=view.selectAsset('old');
  await view.selectAsset('new');await first;
  assert.equal(signals.length,6);
  assert.ok(signals.slice(0,3).every(signal=>signal.aborted));
  assert.ok(signals.slice(3).every(signal=>!signal.aborted));
  assert.equal(view.el('asset-id').textContent,'new');
  assert.equal(view.el('error').hidden,true);
});
test('a changed record filter aborts an unfinished response body',async()=>{
  let oldSignal;
  const view=app(async(url,options)=>{
    if(!oldSignal){
      oldSignal=options.signal;
      return {ok:true,json:()=>new Promise((resolve,reject)=>{
        oldSignal.addEventListener('abort',()=>reject(new Error('old body cancelled')),{once:true});
      })};
    }
    return response({total:0,items:[]});
  });
  const first=view.loadRecords();
  await new Promise(resolve=>setImmediate(resolve));
  await view.loadRecords();await first;
  assert.equal(oldSignal.aborted,true);
  assert.equal(view.el('record-count').textContent,'0 条');
  assert.equal(view.el('error').hidden,true);
});
