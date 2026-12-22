const $ = (id) => document.getElementById(id);
const listOffsets = {};
const listViews = {
  "/documents": ["document-list", () => refreshDocuments()],
  "/collections": ["collection-list", () => refreshCollections()],
  "/web-resources": ["web-list", () => refreshWeb()],
  "/operations": ["operations-list", () => refreshOperations()],
  "/activities": ["activity-list", () => refreshActivity()],
};
let lastQuery = "";
let searchOffset = 0;
let searchTotal = 0;
let matchIndex = -1;
let paginating = false;
async function api(path, options = {}) {
  const listView =
    !options.method || options.method === "GET" ? listViews[path] : null;
  const requestPath = listView
    ? `${path}?limit=20&offset=${listOffsets[path] || 0}`
    : path;
  const response = await fetch("/api/v1" + requestPath, options);
  if (!response.ok) {
    const body = await response.json();
    throw new Error(body.message || "Request failed");
  }
  const data = response.status === 204 ? null : await response.json();
  if (listView && data) {
    let navigation = document.getElementById(listView[0] + "-pages");
    if (!navigation) {
      navigation = document.createElement("div");
      navigation.id = listView[0] + "-pages";
      $(listView[0]).after(navigation);
    }
    navigation.replaceChildren();
    const previous = action("Previous", () => {
      listOffsets[path] = Math.max(0, (listOffsets[path] || 0) - 20);
      return listView[1]();
    });
    previous.disabled = !data.offset;
    const next = action("Next", () => {
      listOffsets[path] = (listOffsets[path] || 0) + 20;
      return listView[1]();
    });
    next.disabled = data.offset + data.limit >= data.total;
    navigation.append(
      previous,
      ` ${data.offset + 1}–${Math.min(data.offset + data.items.length, data.total)} / ${data.total} `,
      next,
    );
  }
  return data;
}
function showError(error) {
  $("message").textContent = error.message;
}
function showMessage(text) {
  $("message").textContent = text;
}
function highlighted(container, text, spans) {
  const characters = Array.from(text);
  let position = 0;
  for (const span of spans) {
    if (span.start < position) continue;
    container.append(
      document.createTextNode(characters.slice(position, span.start).join("")),
    );
    const mark = document.createElement("mark");
    mark.textContent = characters.slice(span.start, span.end).join("");
    container.append(mark);
    position = span.end;
  }
  container.append(
    document.createTextNode(characters.slice(position).join("")),
  );
}
async function refreshDocuments() {
  const data = await api("/documents");
  $("document-list").replaceChildren();
  if (!data.items.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "No documents yet. Add text or upload a TXT, PDF or DOCX file.";
    $("document-list").append(empty);
    return;
  }
  for (const doc of data.items) {
    const row = document.createElement("article");
    row.className = "doc-row";
    const link = document.createElement("a");
    link.className = "doc-link";
    link.href = viewerUrl(doc.id);
    link.textContent = doc.title;
    link.onclick = (event) => {
      event.preventDefault();
      openDocument(doc.id);
    };
    const meta = document.createElement("span");
    meta.className = "doc-meta";
    meta.textContent = `${doc.format} · ${doc.token_count.toLocaleString()} tokens · #${doc.id}`;
    const actions = document.createElement("div");
    actions.className = "row-actions";
    const edit = makeButton("Edit", () => openDocumentEditor(doc), "ghost-button");
    const replace = makeButton(
      "Replace file",
      () => replacement.click(),
      "ghost-button",
    );
    const remove = makeButton("Delete", () => deleteDocument(doc), "danger-button");
    const replacement = document.createElement("input");
    replacement.type = "file";
    replacement.accept = ".txt,.pdf,.docx";
    replacement.hidden = true;
    replacement.onchange = async () => {
      try {
        if (!replacement.files.length) return;
        const body = new FormData();
        body.append("file", replacement.files[0]);
        await api(`/documents/${doc.id}/replace`, { method: "POST", body });
        showMessage("Document file replaced");
        await refreshDocuments();
      } catch (error) {
        showError(error);
      }
    };
    actions.append(edit, replace, remove, replacement);
    row.append(link, meta, actions);
    $("document-list").append(row);
  }
}

async function deleteDocument(doc) {
  if (!confirm(`Delete “${doc.title}” globally from all collections?`)) return;
  try {
    await api(`/documents/${doc.id}`, { method: "DELETE" });
    showMessage("Document deleted");
    await refreshDocuments();
  } catch (error) {
    showError(error);
  }
}

function openDocumentEditor(doc) {
  const dialog = document.createElement("dialog");
  dialog.className = "editor-dialog";
  const form = document.createElement("form");
  const head = document.createElement("div");
  head.className = "dialog-head";
  const kicker = document.createElement("span");
  kicker.className = "eyebrow";
  kicker.textContent = `${doc.format} document · #${doc.id}`;
  const heading = document.createElement("h3");
  heading.textContent = "Edit document";
  const description = document.createElement("p");
  description.className = "dialog-description";
  description.textContent =
    "Update the title or text. Search postings, token counts and history update atomically.";
  head.append(kicker, heading, description);

  const titleField = document.createElement("label");
  titleField.className = "field";
  titleField.append("Title");
  const title = document.createElement("input");
  title.id = "editor-title";
  title.value = doc.title;
  title.required = true;
  title.autocomplete = "off";
  titleField.append(title);

  const textField = document.createElement("label");
  textField.className = "field";
  textField.append("Document text");
  const text = document.createElement("textarea");
  text.id = "editor-text";
  text.value = doc.text;
  text.required = true;
  textField.append(text);

  const actions = document.createElement("div");
  actions.className = "dialog-actions";
  const cancel = makeButton(
    "Cancel",
    () => dialog.close(),
    "ghost-button",
  );
  cancel.type = "button";
  const save = makeButton("Save changes", () => {}, "primary-button");
  save.id = "editor-save";
  save.type = "submit";
  save.onclick = null;
  actions.append(cancel, save);

  form.append(head, titleField, textField, actions);
  form.onsubmit = async (event) => {
    event.preventDefault();
    save.disabled = true;
    try {
      await api(`/documents/${doc.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: title.value, text: text.value }),
      });
      dialog.close();
      showMessage("Document updated");
      await refreshDocuments();
    } catch (error) {
      showError(error);
      save.disabled = false;
    }
  };
  dialog.append(form);
  document.body.append(dialog);
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  dialog.showModal();
  title.focus();
  title.select();
}
async function openDocument(id) {
  try {
    const doc = await api(
      `/documents/${id}?query=${encodeURIComponent(lastQuery)}`,
    );
    $("viewer-title").textContent = doc.title;
    $("original-url").hidden = !doc.original_url;
    if (doc.original_url) $("original-url").href = doc.original_url;
    $("viewer-text").replaceChildren();
    highlighted($("viewer-text"), doc.text, doc.highlights);
    matchIndex = -1;
    $("match-count").textContent = `${doc.highlights.length} matches`;
    $("viewer").hidden = false;
    $("viewer").scrollIntoView();
  } catch (e) {
    showError(e);
  }
}
$("viewer-close").onclick = () => ($("viewer").hidden = true);
$("search-form").onsubmit = async (event) => {
  event.preventDefault();
  lastQuery = $("query").value;
  if (!paginating) searchOffset = 0;
  paginating = false;
  try {
    const data = await api(
      $("live-search").checked ? "/search/live" : "/search",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: lastQuery,
          mode: $("mode").value,
          source: $("source").value,
          collections: $("scope-collections")
            .value.split(",")
            .filter((value) => value.trim())
            .map(Number),
          offset: searchOffset,
          generate_answer: searchOffset === 0 && $("generate-answer").checked,
        }),
      },
    );
    if (data.operation_id) {
      $("message").textContent =
        `Live search queued as operation #${data.operation_id}. View its result in Operations.`;
      await refreshOperations();
      return;
    }
    searchTotal = data.total;
    $("results").replaceChildren();
    for (const item of data.items) {
      const row = document.createElement("article");
      const link = document.createElement("a");
      link.href = viewerUrl(item.document_id);
      link.textContent = `${item.title} · ${item.score.toFixed(3)}`;
      link.onclick = (event) => {
        event.preventDefault();
        openDocument(item.document_id);
      };
      const excerpt = document.createElement("p");
      highlighted(excerpt, item.snippet, item.highlights);
      row.append(link, excerpt);
      $("results").append(row);
    }
    if (!$("generate-answer").checked) $("answer").replaceChildren();
    else if (searchOffset === 0) renderAnswer(data.answer);
    if (!data.total) $("results").textContent = "No matches";
  } catch (e) {
    showError(e);
  }
};
$("add-form").onsubmit = async (event) => {
  event.preventDefault();
  try {
    await api("/documents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: $("title").value, text: $("text").value }),
    });
    $("add-form").reset();
    await refreshDocuments();
  } catch (e) {
    showError(e);
  }
};
$("upload-form").onsubmit = async (event) => {
  event.preventDefault();
  try {
    const form = new FormData();
    form.append("file", $("file").files[0]);
    await api("/documents/upload", { method: "POST", body: form });
    $("upload-form").reset();
    await refreshDocuments();
  } catch (e) {
    showError(e);
  }
};
$("collection-form").onsubmit = async (event) => {
  event.preventDefault();
  try {
    await api("/collections", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: $("collection-name").value,
        type: $("collection-type").value,
      }),
    });
    $("collection-form").reset();
    await refreshCollections();
  } catch (e) {
    showError(e);
  }
};
async function refreshCollections() {
  const data = await api("/collections");
  $("collection-list").replaceChildren();
  if (!data.items.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "No collections yet. Create one to group local and web content.";
    $("collection-list").append(empty);
    return;
  }
  for (const item of data.items) {
    const row = document.createElement("article");
    row.className = "collection-row";
    const summary = document.createElement("div");
    summary.className = "row-summary";
    const title = document.createElement("strong");
    title.textContent = item.name;
    const meta = document.createElement("span");
    meta.className = "doc-meta";
    meta.textContent = `${item.type} collection · #${item.id}`;
    summary.append(title, meta);
    const actions = document.createElement("div");
    actions.className = "row-actions";
    actions.append(
      makeButton("Edit collection", () => openCollectionEditor(item), "ghost-button"),
      makeButton(
        "Members",
        async () => {
          const value = await api(`/collections/${item.id}/documents`);
          showMessage(`Document IDs: ${value.document_ids.join(", ") || "none"}`);
        },
        "ghost-button",
      ),
      makeButton(
        "Add document",
        async () => {
          const id = await chooseItem("/documents", "Choose a local document");
          if (id)
            await api(`/collections/${item.id}/documents/${Number(id)}`, {
              method: "PUT",
            });
        },
        "ghost-button",
      ),
      makeButton(
        "Remove document",
        async () => {
          const id = await chooseItem("/documents", "Choose a local document");
          if (id)
            await api(`/collections/${item.id}/documents/${Number(id)}`, {
              method: "DELETE",
            });
        },
        "ghost-button",
      ),
      makeButton(
        "Add web resource",
        async () => {
          const id = await chooseItem("/web-resources", "Choose a web resource");
          if (id)
            await api(`/collections/${item.id}/web-resources/${Number(id)}`, {
              method: "PUT",
            });
        },
        "ghost-button",
      ),
      makeButton(
        "Exclude web resource",
        async () => {
          const id = await chooseItem("/web-resources", "Choose a web resource");
          if (id)
            await api(`/collections/${item.id}/web-resources/${Number(id)}`, {
              method: "DELETE",
            });
        },
        "ghost-button",
      ),
      makeButton(
        "Delete collection",
        async () => {
          const impact = await api(`/collections/${item.id}/impact`);
          const choice = await chooseCollectionDeletion(impact);
          if (!choice) return;
          await api(
            `/collections/${item.id}?exclusive=${choice.exclusive}&shared=${choice.shared}&confirm=${choice.confirm}`,
            { method: "DELETE" },
          );
          await refreshCollections();
          await refreshDocuments();
        },
        "danger-button",
      ),
    );
    row.append(summary, actions);
    $("collection-list").append(row);
  }
}

function openCollectionEditor(item) {
  const dialog = document.createElement("dialog");
  dialog.className = "editor-dialog compact-dialog";
  const form = document.createElement("form");
  const head = document.createElement("div");
  head.className = "dialog-head";
  const kicker = document.createElement("span");
  kicker.className = "eyebrow";
  kicker.textContent = `Collection #${item.id}`;
  const heading = document.createElement("h3");
  heading.textContent = "Edit collection";
  head.append(kicker, heading);

  const nameField = document.createElement("label");
  nameField.className = "field";
  nameField.append("Name");
  const name = document.createElement("input");
  name.id = "collection-editor-name";
  name.value = item.name;
  name.required = true;
  nameField.append(name);

  const typeField = document.createElement("label");
  typeField.className = "field";
  typeField.append("Type");
  const type = document.createElement("select");
  type.id = "collection-editor-type";
  for (const value of ["mixed", "local", "web"]) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    option.selected = value === item.type;
    type.append(option);
  }
  typeField.append(type);

  const actions = document.createElement("div");
  actions.className = "dialog-actions";
  const cancel = makeButton("Cancel", () => dialog.close(), "ghost-button");
  const save = makeButton("Save changes", () => {}, "primary-button");
  save.type = "submit";
  save.onclick = null;
  actions.append(cancel, save);
  form.append(head, nameField, typeField, actions);
  form.onsubmit = async (event) => {
    event.preventDefault();
    save.disabled = true;
    try {
      await api(`/collections/${item.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.value, type: type.value }),
      });
      dialog.close();
      showMessage("Collection updated");
      await refreshCollections();
    } catch (error) {
      showError(error);
      save.disabled = false;
    }
  };
  dialog.append(form);
  document.body.append(dialog);
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  dialog.showModal();
  name.focus();
  name.select();
}
async function refreshActivity() {
  const data = await api("/activities");
  $("activity-list").replaceChildren();
  for (const item of data.items) {
    const row = document.createElement("article");
    row.textContent = `${item.occurred_at} · ${item.type} · ${item.details_json}`;
    $("activity-list").append(row);
  }
}
$("activity-refresh").onclick = () => refreshActivity().catch(showError);
refreshDocuments().catch(showError);
refreshCollections().catch(showError);
function makeButton(label, handler, className = "") {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  if (className) button.className = className;
  button.onclick = () => Promise.resolve(handler()).catch(showError);
  return button;
}

function action(label, handler) {
  return makeButton(label, handler);
}
async function refreshWeb() {
  const data = await api("/web-resources");
  $("web-list").replaceChildren();
  for (const item of data.items) {
    const row = document.createElement("article");
    row.textContent = `#${item.id} ${item.type} · ${item.canonical_url} · ${item.status} `;
    row.append(
      action("Refresh", async () => {
        await api(`/web-resources/${item.id}/refresh`, { method: "POST" });
        await refreshOperations();
      }),
      action("Delete", async () => {
        if (confirm("Delete this resource and its descendants globally?")) {
          await api(`/web-resources/${item.id}`, { method: "DELETE" });
          await refreshWeb();
          await refreshDocuments();
        }
      }),
    );
    $("web-list").append(row);
  }
}
async function refreshOperations() {
  const data = await api("/operations");
  $("operations-list").replaceChildren();
  for (const item of data.items) {
    const row = document.createElement("article");
    row.textContent = `#${item.id} ${item.type} · ${item.status} ${item.result_json || ""} ${item.report_json || ""} `;
    if (item.type === "live_search" && item.status === "completed")
      row.append(
        action("Open search results", () => {
          const data = JSON.parse(item.result_json);
          lastQuery = JSON.parse(item.parameters_json).search.query;
          $("query").value = lastQuery;
          renderAnswer(data.answer);
          $("results").replaceChildren();
          for (const result of data.items || []) {
            const article = document.createElement("article");
            const link = document.createElement("a");
            link.href = viewerUrl(result.document_id);
            link.textContent = result.title;
            link.onclick = (event) => {
              event.preventDefault();
              openDocument(result.document_id);
            };
            const text = document.createElement("p");
            highlighted(text, result.snippet, result.highlights);
            article.append(link, text);
            $("results").append(article);
          }
          $("search").scrollIntoView();
        }),
      );
    if (["queued", "running", "cancelling"].includes(item.status))
      row.append(
        action("Cancel", async () => {
          await api(`/operations/${item.id}/cancel`, { method: "POST" });
          await refreshOperations();
        }),
      );
    $("operations-list").append(row);
  }
}
$("web-form").onsubmit = async (event) => {
  event.preventDefault();
  try {
    await api("/web-resources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: $("web-url").value,
        type: $("web-type").value,
      }),
    });
    await refreshWeb();
  } catch (e) {
    showError(e);
  }
};
$("operations-refresh").onclick = () => refreshOperations().catch(showError);
$("rebuild").onclick = async () => {
  try {
    await api("/index/rebuild", { method: "POST" });
    await refreshOperations();
  } catch (e) {
    showError(e);
  }
};
$("activity-clear").onclick = async () => {
  try {
    if (confirm("Clear activity history?")) {
      await api("/activities", { method: "DELETE" });
      await refreshActivity();
    }
  } catch (e) {
    showError(e);
  }
};
refreshWeb().catch(showError);
refreshOperations().catch(showError);
refreshCollections().catch(showError);

$("search-prev").onclick = () => {
  searchOffset = Math.max(0, searchOffset - 20);
  paginating = true;
  $("search-form").requestSubmit();
};
$("search-next").onclick = () => {
  if (searchOffset + 20 < searchTotal) {
    searchOffset += 20;
    paginating = true;
    $("search-form").requestSubmit();
  }
};
function navigateMatch(direction) {
  const marks = $("viewer-text").querySelectorAll("mark");
  if (!marks.length) return;
  matchIndex = (matchIndex + direction + marks.length) % marks.length;
  marks[matchIndex].scrollIntoView({ block: "center" });
  $("match-count").textContent = `${matchIndex + 1} / ${marks.length}`;
}
$("match-prev").onclick = () => navigateMatch(-1);
$("match-next").onclick = () => navigateMatch(1);

api("/settings")
  .then(
    (value) =>
      ($("settings-values").textContent = JSON.stringify(value, null, 2)),
  )
  .catch(showError);
$("refresh-all-web").onclick = async () => {
  try {
    await api("/web-resources/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    await refreshOperations();
  } catch (e) {
    showError(e);
  }
};

function viewerUrl(id) {
  return `/viewer/${id}?query=${encodeURIComponent(lastQuery)}`;
}
function renderAnswer(answer) {
  $("answer").replaceChildren();
  if (!answer) return;
  const paragraph = document.createElement("p");
  paragraph.textContent = answer.text || answer.error || answer.status;
  $("answer").append(paragraph);
  for (const id of answer.sources || []) {
    const link = document.createElement("a");
    link.textContent = `Document ${id} `;
    link.href = viewerUrl(id);
    link.onclick = (event) => {
      event.preventDefault();
      openDocument(id);
    };
    $("answer").append(link);
  }
}
for (const selected of ["operations", "activity"]) {
  $(selected + "-tab").onclick = () => {
    for (const name of ["operations", "activity"]) {
      $(name).hidden = name !== selected;
      $(name + "-tab").setAttribute("aria-selected", String(name === selected));
    }
    if (selected === "activity") refreshActivity().catch(showError);
    else refreshOperations().catch(showError);
  };
}
const documentRoute = window.location.pathname.match(/^\/viewer\/(\d+)$/);
if (documentRoute) {
  lastQuery = new URLSearchParams(window.location.search).get("query") || "";
  $("query").value = lastQuery;
  openDocument(Number(documentRoute[1]));
}

function chooseItem(path, title) {
  return new Promise((resolve) => {
    const dialog = document.createElement('dialog');
    const form = document.createElement('form');
    const heading = document.createElement('h3'); heading.textContent = title;
    const select = document.createElement('select'); select.size = 8; select.setAttribute('aria-label', title);
    const status = document.createElement('p');
    const apply = document.createElement('button'); apply.type = 'submit'; apply.textContent = 'Apply'; apply.disabled = true;
    const cancel = action('Cancel', () => dialog.close(''));
    const previous = action('Previous', () => load(Math.max(0, offset - 20)));
    const next = action('Next', () => load(offset + 20));
    previous.type = next.type = cancel.type = 'button';
    let offset = 0;
    async function load(value) {
      offset = value; apply.disabled = true;
      const data = await api(`${path}?limit=20&offset=${offset}`);
      select.replaceChildren();
      for (const item of data.items) {
        if (path === '/documents' && item.web_resource_id !== null) continue;
        const option = document.createElement('option'); option.value = item.id;
        option.textContent = `${item.title || item.canonical_url || item.name} (#${item.id})`;
        select.append(option);
      }
      select.selectedIndex = 0; apply.disabled = select.options.length === 0;
      previous.disabled = offset === 0; next.disabled = offset + data.limit >= data.total;
      status.textContent = `${Math.min(offset + 1, data.total)}–${Math.min(offset + data.items.length, data.total)} of ${data.total}`;
    }
    form.append(heading, select, status, previous, next, apply, cancel);
    form.onsubmit = event => {event.preventDefault(); dialog.close(select.value);};
    dialog.append(form); document.body.append(dialog);
    dialog.addEventListener('close', () => {const value = dialog.returnValue; dialog.remove(); resolve(value ? Number(value) : null);}, {once: true});
    dialog.showModal(); load(0).catch(error => {status.textContent = error.message;});
  });
}
function chooseCollectionDeletion(impact) {
  return new Promise(resolve => {
    const dialog = document.createElement('dialog'); const form = document.createElement('form');
    const heading = document.createElement('h3'); heading.textContent = 'Delete collection';
    const description = document.createElement('p'); description.textContent = `${impact.exclusive.length} exclusive documents; ${impact.shared.length} shared documents. By default all documents are kept.`;
    const exclusive = document.createElement('input'); exclusive.type = 'checkbox';
    const shared = document.createElement('input'); shared.type = 'checkbox'; shared.disabled = true;
    const exclusiveLabel = document.createElement('label'); exclusiveLabel.append(exclusive, ' Also delete exclusive documents');
    const sharedLabel = document.createElement('label'); sharedLabel.append(shared, ' Also delete shared documents globally');
    exclusive.onchange = () => {shared.disabled = !exclusive.checked; if (!exclusive.checked) shared.checked = false;};
    const apply = document.createElement('button'); apply.type = 'submit'; apply.textContent = 'Delete collection';
    const cancel = action('Cancel', () => dialog.close('')); cancel.type = 'button';
    form.append(heading, description, exclusiveLabel, sharedLabel, apply, cancel);
    form.onsubmit = event => {event.preventDefault(); if (shared.checked && !confirm('Permanently delete shared documents from every collection?')) return; dialog.close(JSON.stringify({exclusive: exclusive.checked, shared: shared.checked, confirm: shared.checked}));};
    dialog.append(form); document.body.append(dialog); dialog.showModal();
    dialog.addEventListener('close', () => {const value = dialog.returnValue; dialog.remove(); resolve(value ? JSON.parse(value) : null);}, {once: true});
  });
}
