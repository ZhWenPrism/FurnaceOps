const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8').replace(/\nstart\(\);\s*$/,'');
function app(){
  const elements=new Map();
  function el(){return {attrs:{},children:[],setAttribute(k,v){this.attrs[k]=v;},
    append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},addEventListener(){}};}
  const document={querySelectorAll:()=>[],createElement:el,createElementNS:el,
    getElementById(id){if(!elements.has(id))elements.set(id,el());return elements.get(id);}};
  return {...vm.runInNewContext(source+'\n({renderChart})',{document,URLSearchParams}),el:id=>document.getElementById(id)};
}
for(const values of [[1e20,1e20],[-1e20,-1e20],[-1e308,1e308],
  [Number.MAX_VALUE,Number.MAX_VALUE],[-Number.MAX_VALUE,-Number.MAX_VALUE]]){
  test('finite chart coordinates for '+values.join(','),()=>{
    const view=app();
    view.renderChart({asset_id:'A',items:values.map((value,i)=>({value,timestamp:`2026-10-11T0${i}:00:00Z`}))});
    const chart=view.el('chart').children[0];
    for(const node of chart.children){
      for(const [key,value] of Object.entries(node.attrs)){
        if(['y','y1','y2','cy'].includes(key))assert.ok(Number.isFinite(Number(value)),key+': '+value);
        if(key==='d')assert.doesNotMatch(value,/NaN|Infinity/);
      }
      if(node.textContent!==undefined)assert.doesNotMatch(String(node.textContent),/NaN|Infinity/);
    }
    assert.ok(chart.children.some(node=>node.attrs.d));
  });
}
