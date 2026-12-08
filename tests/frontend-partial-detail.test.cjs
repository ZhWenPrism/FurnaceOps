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
  const view=vm.runInNewContext(source+'\n({selectAsset,state})',{document,fetch,URLSearchParams,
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
test('a failed history request keeps the current asset details visible',async()=>{
  const view=app(requests('series'));
  await view.selectAsset('D-01');
  assert.equal(view.el('asset-name').textContent,'Module D-01');
  assert.equal(view.el('value').textContent,'12.3');
  assert.match(view.el('error').textContent,/series unavailable/);
});
test('a failed detail request keeps independently loaded history visible',async()=>{
  const view=app(requests('detail'));
  await view.selectAsset('D-01');
  assert.equal(view.el('chart').children.length,1);
  assert.match(view.el('error').textContent,/detail unavailable/);
});
test('a successful retry clears the history error',async()=>{
  let failing=true;
  const view=app(url=>requests(failing?'series':null)(url));
  await view.selectAsset('D-01');
  failing=false;await view.selectAsset('D-01');
  assert.equal(view.el('error').hidden,true);
  assert.equal(view.el('error').textContent,'');
});
test('late responses from a former selection cannot overwrite current details or errors',async()=>{
  const old=[];
  const view=app(url=>{
    if(url.startsWith('/api/records?'))return Promise.resolve(response({total:0,items:[]}));
    if(url.includes('/old'))return new Promise((resolve,reject)=>old.push({resolve,reject}));
    return Promise.resolve(response(url.endsWith('/series')?series('new'):asset('new')));
  });
  const pending=view.selectAsset('old');
  await view.selectAsset('new');
  old[0].resolve(response(asset('old')));old[1].reject(new Error('old failure'));
  await pending;
  assert.equal(view.el('asset-id').textContent,'new');
  assert.equal(view.el('error').hidden,true);
});
