'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const api = '/api/v1';
  let schema = [], info = null, filters = Object.create(null);
  let current = null, lastPage = null, lastAnalysis = null;
  let searchSeq = 0, facetSeq = 0, infoSeq = 0;
  const node = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  };
  async function request(path, options) {
    const res = await fetch(api + path, options);
    let data;
    try { data = await res.json(); } catch (_) { throw Error(`HTTP ${res.status}: non-JSON response`); }
    if (!res.ok) throw Error(`HTTP ${res.status}: ${typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data)}`);
    return data;
  }
  const post = (path, data) => request(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
  const fmt = x => Number(x).toLocaleString();
  const msg = (id, text, error=false) => {
    const e = $(id); e.textContent = text;
    e.classList.toggle('text-danger', error); e.classList.toggle('text-muted', !error);
  };
  function download(data, name) {
    if (data == null) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    const a = node('a'); a.href=url; a.download=name; document.body.append(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function options(select, names, empty='Select a field') {
    const previous = select.value;
    select.replaceChildren(new Option(empty,''), ...names.map(name=>new Option(name,name)));
    if (names.includes(previous)) select.value=previous;
    select.disabled = !names.length;
  }
  function table(headers, rows) {
    const t = node('table','table table-sm table-bordered align-middle');
    const head = t.createTHead(); head.className='table-light';
    const tr = head.insertRow(); headers.forEach(label=>{const th=node('th','',label);th.scope='col';tr.append(th);});
    const body=t.createTBody(); rows.forEach(values=>{const r=body.insertRow();values.forEach(v=>{const c=r.insertCell();c.className='text-break';c.textContent=v==null?'—':String(v);});});
    return t;
  }
  function page() {
    const pages = ['search','data','analysis','api','about'];
    const hash=location.hash.slice(1); const name=pages.includes(hash)?hash:'search';
    for(const p of pages) $('page-'+p).hidden=p!==name;
    document.querySelectorAll('[data-page]').forEach(a=>{const active=a.dataset.page===name;a.classList.toggle('active',active);if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  }
  async function refresh() {
    const seq=++infoSeq;
    try {
      const [nextInfo, nextSchema]=await Promise.all([request('/info'),request('/fields')]);
      if(seq!==infoSeq)return false;
      info=nextInfo; schema=nextSchema.fields||[];
      $('index-info').textContent=`Index: ${info.index} · Language: ${info.language} · ${fmt(info.count)} documents · Auto-analyze: ${info.auto_analyze?'on':'off'}`;
      $('version').textContent=`nlp4j-local-search ${info.version}`;
      $('server-status').textContent='Server ready'; $('global-error').hidden=true;
      $('server-info').textContent=JSON.stringify(info,null,2);
      $('search-mode').options[1].disabled=!info.embedding;
      $('search-mode').options[1].textContent=info.embedding?'Semantic':'Semantic (requires embedding)';
      if(!info.embedding)$('search-mode').value='keyword';
      options($('facet-field'),schema.filter(f=>f.type==='KEYWORD').map(f=>f.name));
      for(const key of Object.keys(filters))if(!schema.some(f=>f.name===key && f.type==='KEYWORD'))delete filters[key];
      renderFilters(); clearFacets();
      $('field-table').replaceChildren(...schema.map(f=>{const r=node('tr');r.append(node('td','text-break',f.name),node('td','',f.type));return r;}));
      if(!schema.length){const r=node('tr');const c=node('td','text-muted','No fields yet. Add documents in Data.');c.colSpan=2;r.append(c);$('field-table').append(r);}
      analysisOptions(); modeHelp(); return true;
    } catch(e) {
      if(seq!==infoSeq)return false;
      $('server-status').textContent='Connection failed'; $('global-error').textContent=e.message;$('global-error').hidden=false;return false;
    }
  }
  function modeHelp() {
    $('mode-help').textContent=$('search-mode').value==='semantic'?'Nearest-neighbor results; no total match count.':'Leave query empty to browse all documents.';
  }
  function renderFilters() {
    const box=$('active-filters'); box.replaceChildren();
    for(const [field,value] of Object.entries(filters)) {
      const b=node('button','btn btn-outline-primary btn-sm text-break w-100 mb-1',`${field}: ${value} ×`);b.type='button';b.title='Remove filter';
      b.addEventListener('click',()=>{delete filters[field];renderFilters();clearFacets();search();});box.append(b);
    }
    if(!Object.keys(filters).length)box.append(node('p','small text-muted mb-0','No active filters.'));
  }
  function clearFacets(){facetSeq++;$('facet-values').replaceChildren();msg('facet-status','');$('load-facets').disabled=false;}
  async function loadFacets() {
    const field=$('facet-field').value;
    if(!field){msg('facet-status','Choose a keyword field.');return;}
    const seq=++facetSeq;
    $('facet-values').replaceChildren();$('load-facets').disabled=true;msg('facet-status','Loading…');
    const scoped={...filters};delete scoped[field];
    // Use the lexical collection in semantic mode, not an invented KNN total.
    const query=$('search-mode').value==='keyword'?$('query-input').value.trim():'';
    try {
      const data=await post('/aggregate',{field,query,filters:scoped,size:20});if(seq!==facetSeq)return;
      msg('facet-status',`${data.buckets.length} values${$('search-mode').value==='semantic'?' (collection)':''}`);
      for(const b of data.buckets){const item=node('button','list-group-item list-group-item-action d-flex justify-content-between gap-2 px-0');item.type='button';item.append(node('span','text-break',b.key),node('span','text-muted text-nowrap',fmt(b.doc_count)));item.addEventListener('click',()=>{filters[field]=String(b.key);renderFilters();clearFacets();search();});$('facet-values').append(item);}
    } catch(e){if(seq===facetSeq)msg('facet-status',e.message,true);}finally{if(seq===facetSeq)$('load-facets').disabled=false;}
  }
  function renderResults(data) {
    const results=$('search-results');results.replaceChildren();
    for(const [i,h] of data.results.entries()) {
      const item=node('article','list-group-item py-3');
      const row=node('div','d-flex justify-content-between flex-wrap gap-2 mb-2');
      row.append(node('strong','text-break',h.id),node('span','small text-muted',`Score: ${Number(h.score).toFixed(4)}`));item.append(row);
      const text=h.body==null?'':String(h.body);const excerpt=text.length>450?text.slice(0,450)+'…':text;
      item.append(node('p','text-break mb-2',excerpt||'(No body)'));
      const details=node('details','small'); details.append(node('summary','text-primary','Document details / JSON'));
      details.append(node('pre','bg-light border rounded p-3 mt-2',JSON.stringify(h,null,2)));item.append(details);
      results.append(item);
    }
    if(!data.results.length)results.append(node('p','text-muted border rounded p-3','No documents found. Try another query or add data.'));
    const start=data.results.length?data.offset+1:0,end=data.offset+data.results.length;
    msg('search-status',data.total_relation==='returned'?`${fmt(data.results.length)} nearest documents · ${data.elapsed_ms} ms`:`${fmt(data.total)} matches · Showing ${fmt(start)}–${fmt(end)} · ${data.elapsed_ms} ms`);
    $('pagination').hidden=data.total_relation!=='eq'||data.total===0;
    $('page-label').textContent=`${fmt(start)}–${fmt(end)} of ${fmt(data.total)}`;
    $('prev-page').disabled=data.offset===0;
    $('next-page').disabled=end>=data.total||end>=((info&&info.max_result_window)||10000)||data.results.length===0;
    $('download-results').disabled=false;
  }
  async function search(offset=0, reuse=false) {
    const seq=++searchSeq;
    if(!reuse)current={query:$('query-input').value.trim(),limit:Number($('limit-select').value),mode:$('search-mode').value,filters:{...filters}};
    const req={...current,offset};
    $('search-btn').disabled=true;$('pagination').hidden=true;$('download-results').disabled=true;lastPage=null;$('search-results').replaceChildren();msg('search-status','Searching…');
    try { const data=await post('/search',req);if(seq!==searchSeq)return;lastPage=data;renderResults(data); }
    catch(e){if(seq===searchSeq)msg('search-status',e.message,true);}
    finally{if(seq===searchSeq)$('search-btn').disabled=false;}
  }
  function analysisOptions() {
    const mode=$('analysis-operation').value;
    options($('analysis-field'),schema.filter(f=>f.type===(mode==='date_histogram'?'DATE':'KEYWORD')).map(f=>f.name));
    $('analysis-size-wrap').hidden=mode!=='aggregate';$('analysis-interval-wrap').hidden=mode!=='date_histogram';$('analysis-candidates-wrap').hidden=mode!=='relative_rate';
    $('analysis-size').disabled=mode!=='aggregate';$('analysis-candidates').disabled=mode!=='relative_rate';
  }
  async function analyze() {
    const op=$('analysis-operation').value,field=$('analysis-field').value,query=$('analysis-query').value.trim();
    if(!field){msg('analysis-status','Select a field.',true);return;}
    const payload={field,query};
    if(op==='aggregate')payload.size=Number($('analysis-size').value);
    if(op==='date_histogram')payload.interval=$('analysis-interval').value;
    if(op==='relative_rate')payload.candidate_size=Number($('analysis-candidates').value);
    lastAnalysis=null;$('download-analysis').disabled=true;$('analysis-results').replaceChildren();$('analysis-btn').disabled=true;msg('analysis-status','Analyzing…');
    try{
      const data=await post('/'+op,payload);lastAnalysis=data;const buckets=data.buckets||[];
      const t=op==='relative_rate'?table(['Term','Count','All count','Relative rate'],buckets.map(b=>[b.key,fmt(b.count),fmt(b.all_count),Number(b.relative_rate).toFixed(5)])):table([op==='date_histogram'?'Date':'Value','Documents'],buckets.map(b=>[b.key,fmt(b.doc_count)]));
      $('analysis-results').append(t);msg('analysis-status',`${buckets.length} buckets · ${field}`);$('download-analysis').disabled=false;
    }catch(e){msg('analysis-status',e.message,true);}finally{$('analysis-btn').disabled=false;}
  }
  async function upload() {
    const file=$('file-input').files[0];if(!file)return;
    if(file.size>((info&&info.max_upload_bytes)||104857600)){msg('upload-status','File exceeds the upload size limit.',true);return;}
    const form=new FormData();form.append('file',file);$('upload-btn').disabled=true;msg('upload-status','Indexing file…');
    try{
      const data=await request('/upload',{method:'POST',body:form});
      msg('upload-status',`${data.status}: ${data.file_name} · ${fmt(data.pages_indexed)} pages/records · ${Number(data.elapsed_seconds).toFixed(2)} s${data.error?' · '+data.error:''}`,data.status!=='indexed');
      if(data.status==='indexed')$('file-input').value='';
      await refresh();await search();
    }catch(e){msg('upload-status',e.message,true);}finally{$('upload-btn').disabled=false;}
  }
  $('search-form').addEventListener('submit',e=>{e.preventDefault();clearFacets();search();});
  $('clear-btn').addEventListener('click',()=>{$('query-input').value='';filters=Object.create(null);renderFilters();clearFacets();search();$('query-input').focus();});
  $('clear-filters').addEventListener('click',()=>{filters=Object.create(null);renderFilters();clearFacets();search();});
  $('search-mode').addEventListener('change',()=>{modeHelp();clearFacets();});
  $('query-input').addEventListener('input',clearFacets);
  $('facet-field').addEventListener('change',clearFacets);$('load-facets').addEventListener('click',loadFacets);
  $('limit-select').addEventListener('change',()=>search());
  $('prev-page').addEventListener('click',()=>{if(lastPage)search(Math.max(0,lastPage.offset-current.limit),true);});
  $('next-page').addEventListener('click',()=>{if(lastPage)search(lastPage.offset+current.limit,true);});
  $('download-results').addEventListener('click',()=>download(lastPage,'nlp4j-search-page.json'));
  $('analysis-operation').addEventListener('change',analysisOptions);
  $('use-search-query').addEventListener('click',()=>$('analysis-query').value=$('search-mode').value==='keyword'?$('query-input').value:'');
  $('analysis-form').addEventListener('submit',e=>{e.preventDefault();analyze();});
  $('download-analysis').addEventListener('click',()=>download(lastAnalysis,'nlp4j-analysis.json'));
  $('upload-form').addEventListener('submit',e=>{e.preventDefault();upload();});
  $('refresh-btn').addEventListener('click',async()=>{if(await refresh())await search();});
  window.addEventListener('hashchange',page);page();
  $('curl-example').textContent=`curl -X POST ${location.origin}/api/v1/search \\\n  -H 'Content-Type: application/json' \\\n  -d '{"query":"京都","limit":20}'`;
  refresh().then(ok=>{if(ok)search();else msg('search-status','Index unavailable. Refresh after the server starts.',true);});
})();
