const $ = id => document.getElementById(id);
let lastQuery = '';
let searchOffset=0; let searchTotal=0; let matchIndex=-1;
let submittedQuery='';
async function api(path, options={}) {
  const response = await fetch('/api/v1' + path, options);
  if (!response.ok) { const body = await response.json(); throw new Error(body.message || 'Request failed'); }
  return response.status === 204 ? null : response.json();
}
function showError(error) { $('message').textContent = error.message; }
function highlighted(container, text, spans) {
  const characters = Array.from(text);
  let position = 0;
  for (const span of spans) {
    if (span.start < position) continue;
    container.append(document.createTextNode(characters.slice(position, span.start).join('')));
    const mark = document.createElement('mark'); mark.textContent = characters.slice(span.start, span.end).join(''); container.append(mark);
    position = span.end;
  }
  container.append(document.createTextNode(characters.slice(position).join('')));
}
async function refreshDocuments() {
  const data = await api('/documents'); $('document-list').replaceChildren();
  for (const doc of data.items) {
    const row = document.createElement('article');
    const link = document.createElement('a'); link.href = '#viewer'; link.textContent = `${doc.title} (${doc.format})`;
    link.onclick = event => { event.preventDefault(); openDocument(doc.id); };
    const remove = document.createElement('button'); remove.textContent = 'Delete';
    remove.onclick = async () => { if (confirm(`Delete ${doc.title}?`)) { try { await api(`/documents/${doc.id}`, {method:'DELETE'}); await refreshDocuments(); } catch(e) {showError(e);} } };
    const edit = document.createElement('button'); edit.textContent='Edit'; edit.onclick=async()=>{try{const title=prompt('Title',doc.title);if(title===null)return;const text=prompt('Text',doc.text);if(text===null)return;await api(`/documents/${doc.id}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({title,text})});await refreshDocuments();}catch(e){showError(e);}}; row.append(link, ' ', edit, ' ', remove); $('document-list').append(row);
  }
}
async function openDocument(id) {
  try { const doc = await api(`/documents/${id}?query=${encodeURIComponent(lastQuery)}`);
    $('viewer-title').textContent = doc.title; $('original-url').hidden=!doc.original_url; if(doc.original_url)$('original-url').href=doc.original_url; $('viewer-text').replaceChildren();
    highlighted($('viewer-text'), doc.text, doc.highlights); matchIndex=-1; $('match-count').textContent=`${doc.highlights.length} matches`; $('viewer').hidden = false;
    $('viewer').scrollIntoView(); } catch(e) {showError(e);}
}
$('viewer-close').onclick = () => $('viewer').hidden = true;
$('search-form').onsubmit = async event => { event.preventDefault(); lastQuery = $('query').value; if(submittedQuery!==lastQuery){searchOffset=0;submittedQuery=lastQuery;}
  try { const data = await api($('live-search').checked ? '/search/live' : '/search', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:lastQuery,mode:$('mode').value,source:$('source').value,collections:$('scope-collections').value.split(',').filter(value=>value.trim()).map(Number),offset:searchOffset,generate_answer:searchOffset===0 && $('generate-answer').checked})});
    if(data.operation_id){$('message').textContent=`Live search queued as operation #${data.operation_id}. View its result in Operations.`;await refreshOperations();return;}
    searchTotal=data.total; $('results').replaceChildren(); for (const item of data.items) {
      const row = document.createElement('article'); const link = document.createElement('a');
      link.href = '#viewer'; link.textContent = `${item.title} · ${item.score.toFixed(3)}`;
      link.onclick = event => {event.preventDefault();openDocument(item.document_id);};
      const excerpt = document.createElement('p'); highlighted(excerpt,item.snippet,item.highlights);
      row.append(link,excerpt); $('results').append(row); }
    $('answer').replaceChildren(); if ($('generate-answer').checked) { const answer=data.answer; const paragraph=document.createElement('p'); paragraph.textContent=answer.text || answer.error || answer.status; $('answer').append(paragraph); for(const id of answer.sources || []) { const link=document.createElement('a'); link.textContent=`Document ${id} `; link.href='#viewer'; link.onclick=event=>{event.preventDefault();openDocument(id);}; $('answer').append(link); } }
    if (!data.total) $('results').textContent = 'No matches'; } catch(e) {showError(e);} };
$('add-form').onsubmit = async event => {event.preventDefault();try {await api('/documents',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:$('title').value,text:$('text').value})}); $('add-form').reset(); await refreshDocuments();} catch(e){showError(e);}};
$('upload-form').onsubmit = async event => {event.preventDefault();try {const form = new FormData();form.append('file',$('file').files[0]);await api('/documents/upload',{method:'POST',body:form});$('upload-form').reset();await refreshDocuments();}catch(e){showError(e);}};
$('collection-form').onsubmit = async event => {event.preventDefault();try {await api('/collections',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:$('collection-name').value})});$('collection-form').reset();await refreshCollections();}catch(e){showError(e);}};
async function refreshCollections(){const data=await api('/collections');$('collection-list').replaceChildren();for(const item of data.items){const row=document.createElement('article');row.textContent=`${item.name} (${item.type})`; $('collection-list').append(row);}}
async function refreshActivity(){const data=await api('/activities');$('activity-list').replaceChildren();for(const item of data.items){const row=document.createElement('article');row.textContent=`${item.occurred_at} · ${item.type} · ${item.details_json}`;$('activity-list').append(row);}}
$('activity-refresh').onclick=()=>refreshActivity().catch(showError);
refreshDocuments().catch(showError);refreshCollections().catch(showError);
function action(label, handler) {const button=document.createElement('button');button.textContent=label;button.onclick=()=>Promise.resolve(handler()).catch(showError);return button;}
async function refreshWeb(){const data=await api('/web-resources');$('web-list').replaceChildren();for(const item of data.items){const row=document.createElement('article');row.textContent=`#${item.id} ${item.type} · ${item.canonical_url} · ${item.status} `;row.append(action('Refresh',async()=>{await api(`/web-resources/${item.id}/refresh`,{method:'POST'});await refreshOperations();}),action('Delete',async()=>{if(confirm('Delete this resource and its descendants globally?')){await api(`/web-resources/${item.id}`,{method:'DELETE'});await refreshWeb();await refreshDocuments();}}));$('web-list').append(row);}}
async function refreshOperations(){const data=await api('/operations');$('operations-list').replaceChildren();for(const item of data.items){const row=document.createElement('article');row.textContent=`#${item.id} ${item.type} · ${item.status} ${item.result_json||''} ${item.report_json||''} `;if(item.type==='live_search' && item.status==='completed')row.append(action('Open search results',()=>{const data=JSON.parse(item.result_json);$('results').replaceChildren();for(const result of data.items||[]){const article=document.createElement('article');const link=document.createElement('a');link.href='#viewer';link.textContent=result.title;link.onclick=event=>{event.preventDefault();openDocument(result.document_id);};const text=document.createElement('p');highlighted(text,result.snippet,result.highlights);article.append(link,text);$('results').append(article);}$('search').scrollIntoView();}));if(['queued','running','cancelling'].includes(item.status))row.append(action('Cancel',async()=>{await api(`/operations/${item.id}/cancel`,{method:'POST'});await refreshOperations();}));$('operations-list').append(row);}}
$('web-form').onsubmit=async event=>{event.preventDefault();try{await api('/web-resources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:$('web-url').value,type:$('web-type').value})});await refreshWeb();}catch(e){showError(e);}};
$('operations-refresh').onclick=()=>refreshOperations().catch(showError);
$('rebuild').onclick=async()=>{try{await api('/index/rebuild',{method:'POST'});await refreshOperations();}catch(e){showError(e);}};
$('activity-clear').onclick=async()=>{try{if(confirm('Clear activity history?')){await api('/activities',{method:'DELETE'});await refreshActivity();}}catch(e){showError(e);}};
const originalRefreshCollections=refreshCollections;
refreshCollections=async()=>{await originalRefreshCollections();const data=await api('/collections');for(const [index,item] of data.items.entries()){const row=$('collection-list').children[index];row.append(action('Members',async()=>{const value=await api(`/collections/${item.id}/documents`);$('message').textContent=`Document IDs: ${value.document_ids.join(', ')}`;}),action('Add document',async()=>{const id=prompt('Local document ID');if(id)await api(`/collections/${item.id}/documents/${Number(id)}`,{method:'PUT'});}),action('Remove document',async()=>{const id=prompt('Local document ID');if(id)await api(`/collections/${item.id}/documents/${Number(id)}`,{method:'DELETE'});}),action('Add web resource',async()=>{const id=prompt('Web resource ID');if(id)await api(`/collections/${item.id}/web-resources/${Number(id)}`,{method:'PUT'});}),action('Exclude web resource',async()=>{const id=prompt('Web resource ID');if(id)await api(`/collections/${item.id}/web-resources/${Number(id)}`,{method:'DELETE'});}),action('Delete collection',async()=>{const impact=await api(`/collections/${item.id}/impact`);const exclusive=confirm(`Delete ${impact.exclusive.length} exclusive documents too? Cancel keeps them.`);const shared=exclusive&&confirm(`Also delete ${impact.shared.length} shared documents globally? Cancel keeps shared documents.`);if(confirm('Confirm collection deletion with the selected document policy?')){await api(`/collections/${item.id}?exclusive=${exclusive}&shared=${shared}&confirm=${shared}`,{method:'DELETE'});await refreshCollections();}}));}};
refreshWeb().catch(showError);refreshOperations().catch(showError);refreshCollections().catch(showError);

$('search-prev').onclick=()=>{searchOffset=Math.max(0,searchOffset-20);$('search-form').requestSubmit();};
$('search-next').onclick=()=>{if(searchOffset+20<searchTotal){searchOffset+=20;$('search-form').requestSubmit();}};
function navigateMatch(direction){const marks=$('viewer-text').querySelectorAll('mark');if(!marks.length)return;matchIndex=(matchIndex+direction+marks.length)%marks.length;marks[matchIndex].scrollIntoView({block:'center'});$('match-count').textContent=`${matchIndex+1} / ${marks.length}`;}
$('match-prev').onclick=()=>navigateMatch(-1);$('match-next').onclick=()=>navigateMatch(1);

api('/settings').then(value=>$('settings-values').textContent=JSON.stringify(value,null,2)).catch(showError);
$('refresh-all-web').onclick=async()=>{try{await api('/web-resources/refresh',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});await refreshOperations();}catch(e){showError(e);}};
