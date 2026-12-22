const $ = id => document.getElementById(id);
let lastQuery = '';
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
    row.append(link, ' ', remove); $('document-list').append(row);
  }
}
async function openDocument(id) {
  try { const doc = await api(`/documents/${id}?query=${encodeURIComponent(lastQuery)}`);
    $('viewer-title').textContent = doc.title; $('viewer-text').replaceChildren();
    highlighted($('viewer-text'), doc.text, doc.highlights); $('viewer').hidden = false;
    $('viewer').scrollIntoView(); } catch(e) {showError(e);}
}
$('viewer-close').onclick = () => $('viewer').hidden = true;
$('search-form').onsubmit = async event => { event.preventDefault(); lastQuery = $('query').value;
  try { const data = await api('/search', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:lastQuery,mode:$('mode').value,generate_answer:$('generate-answer').checked})});
    $('results').replaceChildren(); for (const item of data.items) {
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
