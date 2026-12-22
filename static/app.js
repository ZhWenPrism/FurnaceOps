'use strict';
const $ = (id) => document.getElementById(id);
const labels = { valid:'数据有效', stale:'数据过期', missing:'数据缺测', invalid:'时间异常' };
const state = { assets:[], selected:'D-01', group:'', query:'', snapshot:'', detailVersion:0, recordVersion:0, recordOffset:0 };
const svgNS = 'http://www.w3.org/2000/svg';
function text(id,value) { $(id).textContent = value; }
function svg(tag,attrs={},value) { const el=document.createElementNS(svgNS,tag); Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v)); if(value!==undefined) el.textContent=value; return el; }
function stamp(value) {
  const time = Date.parse(value);
  return Number.isFinite(time) ? new Date(time + 8 * 3600000).toISOString().slice(5,16).replace('T',' ')+' CST' : '暂无记录';
}
async function api(url, signal) {
  const controller=new AbortController();
  const cancel=()=>controller.abort();
  if(signal?.aborted)cancel();
  else signal?.addEventListener('abort',cancel,{once:true});
  const timeout=setTimeout(()=>controller.abort(),15000);
  try {
    const r=await fetch(url,{cache:'no-store',signal:controller.signal});
    if(!r.ok)throw new Error(`数据读取失败（${r.status}），请检查本地服务。`);
    return await r.json();
  } catch(err) {
    if(controller.signal.aborted&&!signal?.aborted)throw new Error('数据读取超时，请重试。');
    throw err;
  } finally {clearTimeout(timeout);signal?.removeEventListener('abort',cancel);}
}
const errors = { summary: '', assets: '', detail: '', records: '', series: '' };
function showError(section, err) {
  errors[section] = err?.message ?? '';
  const message = [...new Set(Object.values(errors).filter(Boolean))].join(' · ');
  text('error',message);
  $('error').hidden = !message;
}

function renderLayout(focusId) {
  let focusedAsset;
  const assets=state.assets.filter(a=>(!state.group||a.group_name===state.group)&&(!state.query||(a.id+' '+a.name).toLowerCase().includes(state.query.toLowerCase())));
  text('visible-count',`${assets.length} / ${state.assets.length} 个构件`);
  const canvas=svg('svg',{viewBox:'0 0 780 390',role:'group','aria-label':'吊盘与保护棚二维布置示意'});
  canvas.append(svg('rect',{x:30,y:37,width:720,height:138,rx:16,class:'zone'}),svg('rect',{x:30,y:207,width:720,height:138,rx:16,class:'zone'}));
  canvas.append(svg('text',{x:47,y:28,class:'zone-name'},'保护棚 / 上层示意'),svg('text',{x:47,y:198,class:'zone-name'},'吊盘 / 下层示意'));
  for(const a of assets) {
    const group=svg('g',{transform:`translate(${a.x-45} ${a.y-20})`,class:`asset ${a.id===state.selected?'active':''}`,role:'button',tabindex:'0','aria-label':`选择 ${a.id} ${a.name} ${labels[a.quality]}`,'aria-pressed':a.id===state.selected});
    group.append(svg('rect',{width:190,height:90,rx:8}),svg('circle',{cx:169,cy:19,r:4,class:a.quality+'-dot'}),svg('text',{x:16,y:30,class:'id-text'},a.id),svg('text',{x:16,y:54},a.name),svg('text',{x:16,y:75,class:'quality-text'},labels[a.quality]));
    group.addEventListener('click',()=>selectAsset(a.id));
    group.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selectAsset(a.id,true);}});
    canvas.append(group);
    if(a.id===focusId) focusedAsset=group;
  }
  if(!assets.length) canvas.append(svg('text',{x:390,y:183,'text-anchor':'middle',class:'zone-name'},'没有匹配的构件，请调整搜索条件'));
  $('layout').replaceChildren(canvas);
  focusedAsset?.focus();
}

function renderChart(data) {
  const chart=svg('svg',{viewBox:'0 0 410 130',role:'img','aria-label':`${data.asset_id} 示例温度历史序列，缺测不连线`});
  const present=data.items.map(p=>p.value).filter(v=>v!==null&&Number.isFinite(v));
  if(!present.length) {chart.append(svg('text',{x:205,y:66,'text-anchor':'middle',class:'empty'},'暂无有效样例数据'));$('chart').replaceChildren(chart);return;}
  let low=present[0],high=present[0];
  for(const value of present){low=Math.min(low,value);high=Math.max(high,value);}
  const minimum=low,maximum=high;let scale=1;
  low=Math.floor((low-.2)*10)/10;high=Math.ceil((high+.2)*10)/10;
  if(!Number.isFinite(high-low)||high===low){
    scale=Math.max(1,Math.abs(minimum),Math.abs(maximum));
    low=minimum/scale;high=maximum/scale;
    const margin=Math.max(.2/scale,(high-low)*.05,.01),bound=Number.MAX_VALUE/scale;
    low=Math.max(-bound,low-margin);high=Math.min(bound,high+margin);
  }
  const y=v=>99-(v/scale-low)/(high-low)*78;
  for(let j=0;j<3;j++){const normalised=low+(high-low)*j/2,value=normalised*scale, yy=99-(normalised-low)/(high-low)*78;chart.append(svg('line',{x1:40,y1:yy,x2:398,y2:yy,class:'grid-line'}),svg('text',{x:32,y:yy+3,'text-anchor':'end'},value.toFixed(1)));}
  const times = data.items.map(item => Date.parse(item.timestamp));
  const span = times.at(-1) - times[0];
  const useTime = span > 0 && times.every((time, i) => Number.isFinite(time) && (i === 0 || time >= times[i - 1]));
  let d='',connected=false;
  data.items.forEach((p,i)=>{
    if(!Number.isFinite(p.value)){connected=false;return;}
    const position = useTime ? (times[i] - times[0]) / span : i / Math.max(1, data.items.length - 1);
    const x = 40 + 358 * position;
    const yy=y(p.value);
    if(!connected&&!Number.isFinite(data.items[i+1]?.value)){
      chart.append(svg('circle',{cx:x,cy:yy,r:3,class:'line'}));
    }
    d+=`${connected?'L':'M'}${x.toFixed(1)},${yy.toFixed(1)} `;
    connected=true;
  });
  chart.append(svg('path',{d,class:'line'}));
  if(data.items.length)chart.append(svg('text',{x:40,y:120},stamp(data.items[0].timestamp).slice(6,11)),svg('text',{x:398,y:120,'text-anchor':'end'},stamp(data.items.at(-1).timestamp).slice(6,11)));
  $('chart').replaceChildren(chart);
}

function recordQuery() { const q=new URLSearchParams(); if($('scope').value==='selected')q.set('asset_id',state.selected);if($('stage').value)q.set('stage',$('stage').value);return q; }
function showRecord(row) {
  const pairs=[['记录编号',row.id],['构件编号',row.asset_id],['记录时间',stamp(row.timestamp)],['作业阶段',row.stage],['记录事项',row.title],['来源结果',row.result],['记录说明',row.note]];
  $('record-detail').replaceChildren(...pairs.map(([key,val])=>{const div=document.createElement('div'),dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=key;dd.textContent=val;div.append(dt,dd);return div;}));
  $('record-dialog').showModal();
}
const RECORD_PAGE_SIZE = 100;
async function loadRecords(offset=0) {
  offset = typeof offset === 'number' ? offset : 0;
  state.recordController?.abort();
  const controller=new AbortController();state.recordController=controller;
  state.recordOffset = offset;
  $('record-retry').hidden=true;
  const version=++state.recordVersion,q=recordQuery();
  $('export').href='/api/records.csv?'+q;
  q.set('limit', RECORD_PAGE_SIZE);q.set('offset', offset);
  $('record-prev').disabled=true;$('record-next').disabled=true;
  text('record-range','读取中');
  showError('records');
  text('record-count','读取中');
  $('rows').replaceChildren();
  try {
    const data=await api('/api/records?'+q,controller.signal);
    if(version!==state.recordVersion)return;
    text('record-count',`${data.total} 条`);
    text('record-range',data.items.length ? `${offset+1} 至 ${offset+data.items.length} / ${data.total}` : '0 条');
    $('record-prev').disabled=offset===0;
    $('record-next').disabled=offset+data.items.length>=data.total||offset>=100000;
    const rows=data.items.map(row=>{const tr=document.createElement('tr');for(const key of ['timestamp','asset_id','stage','title','result']){const td=document.createElement('td');td.textContent=key==='timestamp'?stamp(row[key]):row[key];if(key==='result'){const badge=document.createElement('span');badge.className='tag'+(row.result==='待复核'?' pending':'');badge.textContent=row.result;td.replaceChildren(badge);}tr.append(td);}const td=document.createElement('td'),btn=document.createElement('button');btn.className='row-detail';btn.textContent='查看';btn.setAttribute('aria-label',`查看记录 ${row.id}`);btn.addEventListener('click',()=>showRecord(row));td.append(btn);tr.append(td);return tr;});
    if(!rows.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=6;td.className='empty-row';td.textContent='该筛选条件下暂无记录';tr.append(td);rows.push(tr);}
    $('rows').replaceChildren(...rows);
  }catch(err){
    if(version===state.recordVersion){
      text('record-count','读取失败');text('record-range','读取失败');
      $('record-prev').disabled=offset===0;
      $('record-retry').hidden=false;
      showError('records',err);
    }
  }
}
async function selectAsset(id,keepFocus=false) {
  state.detailController?.abort();
  const controller=new AbortController();state.detailController=controller;
  const version=++state.detailVersion;
  state.selected=id;renderLayout(keepFocus?id:undefined);showError('detail');showError('series');
  text('asset-name','正在读取');text('asset-id',id);text('value','—');text('observed','—');text('region','—');text('source-state','');
  text('value-note','');text('quality-badge','读取中');$('quality-badge').className='quality-badge';$('chart').replaceChildren();
  loadRecords();
  const assetPath='/api/assets/'+encodeURIComponent(id);
  async function loadDetail() {
    try {
      const detail=await api(assetPath,controller.signal);
      if(version!==state.detailVersion)return;
      const a=detail.asset;
      text('asset-name',a.name);text('asset-id',a.id);text('region',a.region);text('source-state','来源状态 / '+a.source_status);text('observed',stamp(a.observed_at));text('quality-badge',labels[a.quality]);$('quality-badge').className='quality-badge '+a.quality;
      text('value',a.value===null?'—':a.value.toFixed(1));
      text('value-note',a.quality==='stale'?'该值为过期样例，不表示当前状态':a.quality==='missing'?'未提供测值；不替换为零，不生成安全结论':'演示指标，不用于工程判断');
    } catch(err){if(version===state.detailVersion)showError('detail',err);}
  }
  async function loadSeries() {
    try {
      const series=await api(assetPath+'/series',controller.signal);
      if(version===state.detailVersion)renderChart(series);
    } catch(err){if(version===state.detailVersion)showError('series',err);}
  }
  await Promise.all([loadDetail(),loadSeries()]);
}

document.querySelectorAll('[data-group]').forEach(btn=>btn.addEventListener('click',()=>{state.group=btn.dataset.group;document.querySelectorAll('[data-group]').forEach(b=>b.classList.toggle('selected',b===btn));renderLayout();}));
$('search').addEventListener('input',e=>{state.query=e.target.value;renderLayout();});
['scope','stage'].forEach(id=>$(id).addEventListener('change',loadRecords));
$('record-retry').addEventListener('click',()=>loadRecords(state.recordOffset));
$('record-prev').addEventListener('click',()=>loadRecords(Math.max(0,state.recordOffset-RECORD_PAGE_SIZE)));
$('record-next').addEventListener('click',()=>loadRecords(Math.min(100000,state.recordOffset+RECORD_PAGE_SIZE)));
$('close-dialog').addEventListener('click',()=>$('record-dialog').close());
async function start() {
  showError('summary');showError('assets');
  async function loadSummary() {
    try {
      const summary=await api('/api/summary');
      state.snapshot=summary.snapshot;text('total',summary.total);text('valid',summary.quality_counts.valid);text('stale',summary.quality_counts.stale);text('missing',summary.quality_counts.missing);text('snapshot',stamp(summary.snapshot));
    } catch(err){showError('summary',err);}
  }
  async function loadAssets() {
    try {
      const assets=await api('/api/assets');
      state.assets=assets.items;
      if(state.assets.length){
        const selected=state.assets.some(a=>a.id===state.selected)?state.selected:state.assets[0].id;
        await selectAsset(selected);
      } else {renderLayout();}
    } catch(err){showError('assets',err);}
  }
  await Promise.all([loadSummary(),loadAssets()]);
}
start();

