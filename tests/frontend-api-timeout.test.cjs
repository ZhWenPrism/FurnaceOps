const assert=require('node:assert/strict'),test=require('node:test'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8').replace(/\nstart\(\);\s*$/,'');
function app(fetch){
  const timers=new Map();let sequence=0;
  const element={addEventListener(){}};
  const document={querySelectorAll:()=>[],getElementById:()=>element};
  const view=vm.runInNewContext(source+'\n({api})',{document,fetch,URLSearchParams,AbortController,
    setTimeout(callback,delay){const id=++sequence;timers.set(id,{callback,delay});return id;},
    clearTimeout(id){timers.delete(id);}});
  return {...view,timers};
}
test('a stalled API request is aborted and reports a retryable timeout',async()=>{
  let signal;
  const view=app((url,options)=>{signal=options.signal;return new Promise((resolve,reject)=>{
    signal.addEventListener('abort',()=>reject(new Error('aborted')),{once:true});});});
  const pending=view.api('/api/records');
  const assertion=assert.rejects(pending,/超时/);
  const deadline=[...view.timers.values()].find(timer=>timer.delay===15000);
  assert.ok(deadline);deadline.callback();await assertion;
  assert.equal(signal.aborted,true);assert.equal(view.timers.size,0);
});
test('the deadline also covers response body reads',async()=>{
  let startBody;const started=new Promise(resolve=>{startBody=resolve;});
  const view=app(async(url,options)=>({ok:true,json:()=>new Promise((resolve,reject)=>{
    startBody();options.signal.addEventListener('abort',()=>reject(new Error('body aborted')),{once:true});})}));
  const pending=view.api('/api/records');
  const assertion=assert.rejects(pending,/超时/);
  await started;
  const deadline=[...view.timers.values()].find(timer=>timer.delay===15000);
  assert.ok(deadline);deadline.callback();await assertion;
  assert.equal(view.timers.size,0);
});
test('successful and HTTP-error requests clear their timers',async()=>{
  for(const ok of [true,false]){
    const view=app(async()=>({ok,status:503,json:async()=>({items:[]})}));
    if(ok)assert.equal((await view.api('/api/records')).items.length,0);
    else await assert.rejects(view.api('/api/records'),/503/);
    assert.equal(view.timers.size,0);
  }
});
