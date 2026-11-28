/* Maaden Steel Works W.L.L. — Quotation Studio Frontend */

const state = {
  settings: {},
  quotations: [],
  clients: [],
  catalog: [],
  statusFilter: "all",
  currentQuote: null,
  isDirty: false,
  zoom: 0.74,
  previewTimer: null,
  authToken: "",
};

const $ = (id) => document.getElementById(id);

function esc(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtMoney(val) {
  const n = Number(val || 0);
  return n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function fmtDateDisplay(iso) {
  if (!iso) return "";
  const parts = iso.slice(0, 10).split("-");
  if (parts.length !== 3) return iso;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

function todayIso() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function toast(msg, type = "info") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  $("toastContainer").appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

async function api(url, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.authToken) {
    headers["X-Auth-Token"] = state.authToken;
  }
  const res = await fetch(url, {
    ...options,
    headers,
  });
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }
  if (res.status === 401 && data && data.locked) {
    showLockScreen();
  }
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function showLockScreen(msg = "") {
  $("lockOverlay").classList.remove("hidden");
  $("lockPasswordInput").value = "";
  if (msg) {
    $("lockErrorMsg").textContent = msg;
    $("lockErrorMsg").classList.remove("hidden");
  } else {
    $("lockErrorMsg").classList.add("hidden");
  }
  setTimeout(() => $("lockPasswordInput").focus(), 40);
}

function hideLockScreen() {
  $("lockOverlay").classList.add("hidden");
  $("lockErrorMsg").classList.add("hidden");
}
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

/* ---------- Navigation ---------- */
function switchView(viewName) {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll(".view").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });
  if (viewName === "editor" && !state.currentQuote) {
    startNewQuotation();
  }
}

/* ---------- Quotations Dashboard ---------- */
async function loadQuotations() {
  const search = $("quoteSearchInput").value.trim();
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (state.statusFilter !== "all") qs.set("status", state.statusFilter);

  const data = await api(`/api/quotations?${qs.toString()}`);
  state.quotations = data.items || [];
  renderQuotationsTable();
}

function renderQuotationsTable() {
  const tbody = $("quotationsTableBody");
  const rows = state.quotations;

  // Update KPIs from full filtered set or all
  let totalVal = 0;
  let approvedCount = 0;
  let approvedVal = 0;
  rows.forEach((q) => {
    const gt = Number(q.grand_total || 0);
    totalVal += gt;
    if (q.status === "approved") {
      approvedCount += 1;
      approvedVal += gt;
    }
  });
  $("kpiTotalCount").textContent = String(rows.length);
  $("kpiTotalValue").textContent = `${fmtMoney(totalVal)} Q.R.`;
  $("kpiApprovedCount").textContent = String(approvedCount);
  $("kpiApprovedValue").textContent = `${fmtMoney(approvedVal)} Q.R.`;

  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;color:#64748b;padding:28px;">No quotations found. Click <strong>+ New Quotation</strong> to create one.</td></tr>`;
    return;
  }

  tbody.innerHTML = rows
    .map(
      (q) => `
      <tr>
        <td><strong>${esc(q.ref_no)}</strong></td>
        <td>${esc(fmtDateDisplay(q.quote_date))}</td>
        <td><strong>${esc(q.to_company)}</strong></td>
        <td>
          <div style="font-weight:600;">${esc(q.project_name || "-")}</div>
          <div style="font-size:12px;color:#64748b;">${esc(q.subject || "")}</div>
        </td>
        <td>${q.item_count || 0}</td>
        <td class="num"><strong>${fmtMoney(q.grand_total)}</strong></td>
        <td><span class="badge badge-${esc(q.status)}">${esc(q.status)}</span></td>
        <td class="actions-col">
          <div class="row-actions">
            <button class="btn btn-sm btn-secondary" onclick="openQuotation(${q.id})">Edit</button>
            <button class="btn btn-sm btn-accent" onclick="exportPdfById(${q.id})">PDF</button>
            <button class="btn btn-sm btn-secondary" onclick="duplicateById(${q.id})">Copy</button>
            <button class="btn btn-sm btn-danger" onclick="deleteById(${q.id}, '${esc(q.ref_no)}')">Del</button>
          </div>
        </td>
      </tr>
    `
    )
    .join("");
}

window.openQuotation = async (id) => {
  const q = await api(`/api/quotations/${id}`);
  loadEditorWithQuote(q, false);
  switchView("editor");
};

window.duplicateById = async (id) => {
  const dup = await api(`/api/quotations/${id}/duplicate`, { method: "POST" });
  toast(`Created duplicate ${dup.ref_no}`, "success");
  await loadQuotations();
  loadEditorWithQuote(dup, false);
  switchView("editor");
};

window.deleteById = async (id, ref) => {
  if (!confirm(`Delete quotation ${ref}? This cannot be undone.`)) return;
  await api(`/api/quotations/${id}`, { method: "DELETE" });
  toast(`Deleted ${ref}`);
  if (state.currentQuote && state.currentQuote.id === id) {
    state.currentQuote = null;
  }
  await loadQuotations();
};

window.exportPdfById = async (id) => {
  try {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.save_quotation_pdf) {
      toast("Generating A4 PDF...");
      const res = await window.pywebview.api.save_quotation_pdf(id);
      if (res.cancelled) return;
      if (!res.ok) throw new Error(res.error || "PDF export failed");
      toast(`Downloaded to Downloads: ${res.filename || res.path}`, "success");
      return;
    }
    toast("Generating & downloading A4 PDF...");
    const tok = state.authToken ? `?token=${encodeURIComponent(state.authToken)}` : "";
    const link = document.createElement("a");
    link.href = `/api/quotations/${id}/pdf${tok}`;
    link.download = "";
    document.body.appendChild(link);
    link.click();
    link.remove();
  } catch (err) {
    toast(err.message, "error");
  }
};

/* ---------- Editor State & Binding ---------- */
async function startNewQuotation() {
  const s = state.settings;
  const dateIso = todayIso();
  const { ref_no } = await api(`/api/next-ref?date=${encodeURIComponent(dateIso)}`);
  const q = {
    id: null,
    ref_no,
    doc_title: "Proposal Offer",
    quote_date: dateIso,
    status: "draft",
    to_company: "",
    attn_name: "",
    from_company: s.company_name || "Maaden Steel Works W.L.L.",
    project_name: "",
    location: s.default_location || "Qatar",
    subject: "Quotation for fabrication, supplying and installation Steel Works",
    greeting: s.default_greeting || "Dear Sir,",
    intro_text: s.default_intro || "",
    currency: s.currency_symbol || "Q.R.",
    discount_amount: 0,
    vat_percent: 0,
    annexure_title: "Proposal Validity, Payment, Project period.",
    validity_days: Number(s.default_validity_days || 10),
    validity_text: s.default_validity_text || "",
    payment_text: s.default_payment_text || "100% Cash Payment.",
    period_days: Number(s.default_period_days || 10),
    period_text: s.default_period_text || "",
    annexure_notes: "",
    extra_clauses: [],
    signoff_closing: s.signoff_closing || "Best regards,\nYours faithfully,",
    signatory_name: s.signatory_name || "",
    signatory_title: s.signatory_title || "",
    signatory_mobile: s.signatory_mobile || "",
    internal_notes: "",
    sections: [
      {
        title: "Steel Works",
        items: [
          {
            title: "Steel Frame",
            notes: "",
            dimensions: "",
            sections_spec: "",
            anchors: "",
            finish: "",
            custom_specs: [],
            qty: 1,
            unit: "NOS",
            rate: 0,
          },
        ],
      },
    ],
  };
  loadEditorWithQuote(q, true);
  switchView("editor");
}

function loadEditorWithQuote(q, isDirty = false) {
  state.currentQuote = JSON.parse(JSON.stringify(q));
  if (!state.currentQuote.sections || !state.currentQuote.sections.length) {
    state.currentQuote.sections = [{ title: "Steel Works", items: [] }];
  }
  if (!Array.isArray(state.currentQuote.extra_clauses)) {
    state.currentQuote.extra_clauses = [];
  }

  const fieldIds = [
    "doc_title", "currency", "quote_date", "ref_no", "to_company", "attn_name",
    "from_company", "project_name", "location", "subject", "greeting", "intro_text",
    "discount_amount", "vat_percent", "annexure_title", "validity_days",
    "validity_text", "payment_text", "period_days", "period_text", "annexure_notes",
    "signoff_closing", "signatory_name", "signatory_title", "signatory_mobile", "internal_notes",
  ];
  fieldIds.forEach((f) => {
    const el = $(`f_${f}`);
    if (el) el.value = state.currentQuote[f] ?? "";
  });

  $("editorStatusSelect").value = state.currentQuote.status || "draft";
  $("editorRefBadge").textContent = state.currentQuote.ref_no || "New Quotation";
  setDirty(isDirty);
  renderSectionsEditor();
  updateTotalsAndPreview();
}

function setDirty(flag) {
  state.isDirty = flag;
  $("dirtyBadge").classList.toggle("hidden", !flag);
}

function syncHeaderFieldsToState() {
  if (!state.currentQuote) return;
  const fieldIds = [
    "doc_title", "currency", "quote_date", "ref_no", "to_company", "attn_name",
    "from_company", "project_name", "location", "subject", "greeting", "intro_text",
    "discount_amount", "vat_percent", "annexure_title", "validity_days",
    "validity_text", "payment_text", "period_days", "period_text", "annexure_notes",
    "signoff_closing", "signatory_name", "signatory_title", "signatory_mobile", "internal_notes",
  ];
  fieldIds.forEach((f) => {
    const el = $(`f_${f}`);
    if (!el) return;
    if (["discount_amount", "vat_percent", "validity_days", "period_days"].includes(f)) {
      state.currentQuote[f] = Number(el.value || 0);
    } else {
      state.currentQuote[f] = el.value;
    }
  });
  state.currentQuote.status = $("editorStatusSelect").value;
  $("editorRefBadge").textContent = state.currentQuote.ref_no || "New Quotation";
}

function renderSectionsEditor() {
  const container = $("sectionsContainer");
  const q = state.currentQuote;
  container.innerHTML = "";

  q.sections.forEach((sec, sIdx) => {
    const secEl = document.createElement("div");
    secEl.className = "section-editor-card";
    secEl.innerHTML = `
      <div class="section-editor-head">
        <strong style="color:#0f3b70;font-size:12.5px;">Section ${sIdx + 1}:</strong>
        <input class="sec-title-input" type="text" value="${esc(sec.title)}" data-sidx="${sIdx}" placeholder="e.g. Steel Works" />
        ${q.sections.length > 1 ? `<button type="button" class="btn btn-sm btn-danger" data-del-sec="${sIdx}">Remove</button>` : ""}
      </div>
      <div class="section-items-list" id="secItems_${sIdx}"></div>
      <div class="section-footer-actions">
        <div style="display:flex;gap:6px;">
          <button type="button" class="btn btn-sm btn-primary" data-add-item="${sIdx}">+ Add Item</button>
          <button type="button" class="btn btn-sm btn-secondary" data-pick-catalog="${sIdx}">+ Insert from Catalog</button>
        </div>
        <span style="font-size:12px;font-weight:700;color:#0f3b70;" id="secSubtotal_${sIdx}"></span>
      </div>
    `;
    container.appendChild(secEl);

    const listEl = secEl.querySelector(`#secItems_${sIdx}`);
    (sec.items || []).forEach((it, iIdx) => {
      const lineTotal = Number(it.qty || 0) * Number(it.rate || 0);
      const itemBox = document.createElement("div");
      itemBox.className = "item-editor-box";
      itemBox.innerHTML = `
        <div class="item-editor-top">
          <span class="item-sr-badge">Item #${iIdx + 1}</span>
          <div style="display:flex;gap:5px;">
            <button type="button" class="btn btn-sm btn-secondary" data-save-cat="${sIdx}:${iIdx}" title="Save item to Catalog">Save to Catalog</button>
            <button type="button" class="btn btn-sm btn-secondary" data-dup-item="${sIdx}:${iIdx}">Copy</button>
            <button type="button" class="btn btn-sm btn-danger" data-del-item="${sIdx}:${iIdx}">Delete</button>
          </div>
        </div>
        <div class="item-calc-row">
          <label class="field">
            <span>Item Title *</span>
            <input type="text" list="catalogTitlesDatalist" data-field="title" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.title)}" placeholder="e.g. Steel Frame" />
          </label>
          <label class="field">
            <span>Qty.</span>
            <input type="number" step="0.01" min="0" data-field="qty" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.qty)}" />
          </label>
          <label class="field">
            <span>Unit</span>
            <input type="text" list="unitsDatalist" data-field="unit" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.unit || "NOS")}" />
          </label>
          <label class="field">
            <span>Rate (${esc(q.currency || "Q.R.")})</span>
            <input type="number" step="0.01" min="0" data-field="rate" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.rate)}" />
          </label>
          <label class="field">
            <span>Line Total</span>
            <input type="text" readonly value="${fmtMoney(lineTotal)}" id="itemTotal_${sIdx}_${iIdx}" style="background:#f1f5f9;font-weight:700;" />
          </label>
        </div>
        <div class="item-specs-grid">
          <label class="field span-2">
            <span>Description</span>
            <textarea rows="2" data-field="notes" data-s="${sIdx}" data-i="${iIdx}" placeholder="Clear work description for client...">${esc(it.notes)}</textarea>
          </label>
          <label class="field">
            <span>Dimensions</span>
            <input type="text" data-field="dimensions" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.dimensions)}" placeholder="e.g. 3330X1200 mm" />
          </label>
          <label class="field">
            <span>Sections</span>
            <input type="text" data-field="sections_spec" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.sections_spec)}" placeholder="e.g. SHS20X1.5" />
          </label>
          <label class="field">
            <span>Anchors</span>
            <input type="text" data-field="anchors" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.anchors)}" placeholder="e.g. Expansion Bolts" />
          </label>
          <label class="field">
            <span>Finish</span>
            <input type="text" data-field="finish" data-s="${sIdx}" data-i="${iIdx}" value="${esc(it.finish)}" placeholder="e.g. Epoxy Primer" />
          </label>
        </div>
        <div class="custom-specs-wrap">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <span style="font-size:12px;font-weight:600;color:#475569;">Extra Specifications (e.g. Cladding, Steel Grade, Accessories)</span>
            <button type="button" class="btn btn-sm btn-secondary" data-add-spec="${sIdx}:${iIdx}">+ Add Spec</button>
          </div>
          ${(it.custom_specs || [])
            .map(
              (sp, spIdx) => `
              <div class="custom-spec-row">
                <input type="text" data-spec-label="${sIdx}:${iIdx}:${spIdx}" value="${esc(sp.label)}" placeholder="Spec Name (e.g. Cladding)" />
                <input type="text" data-spec-val="${sIdx}:${iIdx}:${spIdx}" value="${esc(sp.value)}" placeholder="Spec Details (e.g. 50mm Sandwich Panel)" />
                <button type="button" class="btn btn-sm btn-danger" data-del-spec="${sIdx}:${iIdx}:${spIdx}">✕</button>
              </div>`
            )
            .join("")}
        </div>
      `;
      listEl.appendChild(itemBox);
    });
  });

  // Add shared datalists if missing
  if (!document.getElementById("unitsDatalist")) {
    const dl = document.createElement("datalist");
    dl.id = "unitsDatalist";
    ["NOS", "SQ.M", "SQM", "LM", "M", "KG", "TON", "SET", "LS", "PCS"].forEach((u) => {
      const opt = document.createElement("option");
      opt.value = u;
      dl.appendChild(opt);
    });
    document.body.appendChild(dl);
  }
  if (!document.getElementById("catalogTitlesDatalist")) {
    const dl2 = document.createElement("datalist");
    dl2.id = "catalogTitlesDatalist";
    document.body.appendChild(dl2);
  }
  refreshCatalogTitlesDatalist();
}

function refreshCatalogTitlesDatalist() {
  const dl = document.getElementById("catalogTitlesDatalist");
  if (!dl) return;
  const defaults = [
    "Steel Frame", "Steel Structure", "Steel Warehouse",
    "Steel Handrail", "Steel Gates", "Steel Shades", "Steel Canopy",
  ];
  const names = Array.from(new Set([...defaults, ...(state.catalog || []).map((c) => c.name)]));
  dl.innerHTML = names.map((n) => `<option value="${esc(n)}"></option>`).join("");
}

async function updateTotalsAndPreview() {
  const q = state.currentQuote;
  if (!q) return;

  let subtotal = 0;
  q.sections.forEach((sec, sIdx) => {
    let secTotal = 0;
    (sec.items || []).forEach((it, iIdx) => {
      const lt = Math.round(Number(it.qty || 0) * Number(it.rate || 0) * 100) / 100;
      secTotal += lt;
      const totEl = $(`itemTotal_${sIdx}_${iIdx}`);
      if (totEl) totEl.value = fmtMoney(lt);
    });
    const secSubEl = $(`secSubtotal_${sIdx}`);
    if (secSubEl) secSubEl.textContent = `Section Total: ${fmtMoney(secTotal)} ${q.currency || "Q.R."}`;
    subtotal += secTotal;
  });

  const discount = Math.max(0, Number(q.discount_amount || 0));
  const vat = Math.max(0, Number(q.vat_percent || 0));
  const grandTotal = Math.round(Math.max(0, subtotal - discount) * (1 + vat / 100) * 100) / 100;
  $("liveTotalNumber").textContent = `${fmtMoney(grandTotal)} ${q.currency || "Q.R."}`;

  try {
    const { words } = await api(
      `/api/number-to-words?amount=${grandTotal}&currency=${encodeURIComponent(q.currency || "Q.R.")}`
    );
    $("liveTotalWords").textContent = `(${words})`;
  } catch {
    // ignore transient error
  }

  clearTimeout(state.previewTimer);
  state.previewTimer = setTimeout(refreshPreviewIframe, 240);
}

async function refreshPreviewIframe() {
  const q = state.currentQuote;
  if (!q) return;
  try {
    const headers = { "Content-Type": "application/json" };
    if (state.authToken) headers["X-Auth-Token"] = state.authToken;
    const res = await fetch("/api/preview-html", {
      method: "POST",
      headers,
      body: JSON.stringify(q),
    });
    const html = await res.text();
    const iframe = $("previewIframe");
    iframe.srcdoc = html;
    iframe.onload = () => {
      setTimeout(() => {
        try {
          const docH = iframe.contentDocument.documentElement.scrollHeight;
          iframe.style.height = `${Math.max(1140, docH + 16)}px`;
        } catch {
          // ignore cross-origin check
        }
      }, 30);
    };
  } catch (err) {
    console.error("Preview error:", err);
  }
}

function applyZoom() {
  const frame = $("a4PaperFrame");
  frame.style.zoom = String(state.zoom);
  $("zoomLabel").textContent = `${Math.round(state.zoom * 100)}%`;
}

async function saveCurrentQuotation() {
  syncHeaderFieldsToState();
  if (!state.currentQuote.to_company.trim()) {
    toast("Please enter the Client (To) name before saving.", "error");
    $("f_to_company").focus();
    return null;
  }

  let saved;
  if (state.currentQuote.id) {
    saved = await api(`/api/quotations/${state.currentQuote.id}`, {
      method: "PUT",
      body: JSON.stringify(state.currentQuote),
    });
  } else {
    saved = await api("/api/quotations", {
      method: "POST",
      body: JSON.stringify(state.currentQuote),
    });
  }

  loadEditorWithQuote(saved, false);
  await Promise.all([loadQuotations(), loadClients()]);
  toast(`Saved quotation ${saved.ref_no}`, "success");
  return saved;
}

/* ---------- Clients & Catalog Views ---------- */
async function loadClients() {
  const q = $("clientSearchInput") ? $("clientSearchInput").value.trim() : "";
  const data = await api(`/api/clients?search=${encodeURIComponent(q)}`);
  state.clients = data.items || [];

  const dl = $("clientsDatalist");
  dl.innerHTML = state.clients.map((c) => `<option value="${esc(c.name)}"></option>`).join("");

  const tbody = $("clientsTableBody");
  if (!state.clients.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:#64748b;padding:24px;">No clients saved yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = state.clients
    .map(
      (c) => `
      <tr>
        <td><strong>${esc(c.name)}</strong></td>
        <td>${esc(c.contact_person || "-")}</td>
        <td>${esc(c.phone || "-")}</td>
        <td>${esc(c.email || "-")}</td>
        <td>${esc(c.location || "-")}</td>
        <td class="actions-col">
          <div class="row-actions">
            <button class="btn btn-sm btn-secondary" onclick="openClientModal(${c.id})">Edit</button>
            <button class="btn btn-sm btn-danger" onclick="removeClient(${c.id}, '${esc(c.name)}')">Delete</button>
          </div>
        </td>
      </tr>
    `
    )
    .join("");
}

window.removeClient = async (id, name) => {
  if (!confirm(`Delete client "${name}"?`)) return;
  await api(`/api/clients/${id}`, { method: "DELETE" });
  toast("Client deleted");
  await loadClients();
};

window.openClientModal = (cid = null) => {
  const client = cid ? state.clients.find((c) => c.id === cid) : {};
  openModal(
    cid ? "Edit Client" : "Add Client",
    `
    <div class="form-grid cols-2">
      <label class="field span-2"><span>Company / Client Name *</span><input id="m_c_name" value="${esc(client?.name || "")}" /></label>
      <label class="field"><span>Contact Person</span><input id="m_c_contact" value="${esc(client?.contact_person || "")}" /></label>
      <label class="field"><span>Phone</span><input id="m_c_phone" value="${esc(client?.phone || "")}" /></label>
      <label class="field"><span>Email</span><input id="m_c_email" value="${esc(client?.email || "")}" /></label>
      <label class="field"><span>Location</span><input id="m_c_location" value="${esc(client?.location || "")}" /></label>
      <label class="field span-2"><span>Notes</span><textarea id="m_c_notes" rows="2">${esc(client?.notes || "")}</textarea></label>
    </div>
    `,
    async () => {
      const payload = {
        name: $("m_c_name").value,
        contact_person: $("m_c_contact").value,
        phone: $("m_c_phone").value,
        email: $("m_c_email").value,
        location: $("m_c_location").value,
        notes: $("m_c_notes").value,
      };
      if (cid) {
        await api(`/api/clients/${cid}`, { method: "PUT", body: JSON.stringify(payload) });
      } else {
        await api("/api/clients", { method: "POST", body: JSON.stringify(payload) });
      }
      toast("Client saved", "success");
      closeModal();
      await loadClients();
    }
  );
};

async function loadCatalog() {
  const q = $("catalogSearchInput") ? $("catalogSearchInput").value.trim() : "";
  const data = await api(`/api/catalog?search=${encodeURIComponent(q)}`);
  state.catalog = data.items || [];
  refreshCatalogTitlesDatalist();

  const tbody = $("catalogTableBody");
  if (!state.catalog.length) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:#64748b;padding:24px;">No catalog items yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = state.catalog
    .map(
      (it) => `
      <tr>
        <td><strong>${esc(it.name)}</strong></td>
        <td style="font-size:12px;color:#334155;">
          ${it.notes ? `<div><strong>Description:</strong> ${esc(it.notes)}</div>` : ""}
          ${it.dimensions ? `<div><strong>Dimensions:</strong> ${esc(it.dimensions)}</div>` : ""}
          ${it.sections ? `<div><strong>Sections:</strong> ${esc(it.sections)}</div>` : ""}
          ${it.anchors ? `<div><strong>Anchors:</strong> ${esc(it.anchors)}</div>` : ""}
          ${it.finish ? `<div><strong>Finish:</strong> ${esc(it.finish)}</div>` : ""}
          ${(it.custom_specs || []).map((sp) => `<div><strong>${esc(sp.label)}:</strong> ${esc(sp.value)}</div>`).join("")}
        </td>
        <td><strong>${esc(it.unit)}</strong></td>
        <td class="num"><strong>${fmtMoney(it.default_rate)}</strong></td>
        <td class="actions-col">
          <div class="row-actions">
            <button class="btn btn-sm btn-secondary" onclick="openCatalogModal(${it.id})">Edit</button>
            <button class="btn btn-sm btn-danger" onclick="removeCatalogItem(${it.id}, '${esc(it.name)}')">Delete</button>
          </div>
        </td>
      </tr>
    `
    )
    .join("");
}

window.removeCatalogItem = async (id, name) => {
  if (!confirm(`Delete catalog item "${name}"?`)) return;
  await api(`/api/catalog/${id}`, { method: "DELETE" });
  toast("Catalog item deleted");
  await loadCatalog();
};

window.openCatalogModal = (itemId = null) => {
  const it = itemId ? state.catalog.find((x) => x.id === itemId) : { unit: "NOS", default_rate: 0, custom_specs: [] };
  const specs = JSON.parse(JSON.stringify(it?.custom_specs || []));

  function renderModalSpecs() {
    const wrap = $("m_cat_specs_wrap");
    if (!wrap) return;
    wrap.innerHTML = specs
      .map(
        (sp, idx) => `
        <div class="custom-spec-row">
          <input type="text" data-m-spl="${idx}" value="${esc(sp.label)}" placeholder="Spec Name" />
          <input type="text" data-m-spv="${idx}" value="${esc(sp.value)}" placeholder="Spec Value" />
          <button type="button" class="btn btn-sm btn-danger" data-m-spd="${idx}">✕</button>
        </div>`
      )
      .join("");
  }

  openModal(
    itemId ? "Edit Catalog Item" : "Add Catalog Item",
    `
    <div class="form-grid cols-2">
      <label class="field span-2"><span>Item Name *</span><input id="m_cat_name" value="${esc(it?.name || "")}" /></label>
      <label class="field"><span>Unit</span><input id="m_cat_unit" value="${esc(it?.unit || "NOS")}" /></label>
      <label class="field"><span>Default Rate (Q.R.)</span><input id="m_cat_rate" type="number" step="0.01" value="${esc(it?.default_rate ?? 0)}" /></label>
      <label class="field span-2"><span>Description</span><textarea id="m_cat_notes" rows="2">${esc(it?.notes || "")}</textarea></label>
      <label class="field"><span>Dimensions</span><input id="m_cat_dim" value="${esc(it?.dimensions || "")}" /></label>
      <label class="field"><span>Sections</span><input id="m_cat_sec" value="${esc(it?.sections || "")}" /></label>
      <label class="field"><span>Anchors</span><input id="m_cat_anc" value="${esc(it?.anchors || "")}" /></label>
      <label class="field"><span>Finish</span><input id="m_cat_fin" value="${esc(it?.finish || "")}" /></label>
      <div class="field span-2">
        <div style="display:flex;align-items:center;justify-content:space-between;">
          <span>Extra Specifications</span>
          <button type="button" id="m_cat_add_spec" class="btn btn-sm btn-secondary">+ Add Spec</button>
        </div>
        <div id="m_cat_specs_wrap"></div>
      </div>
    </div>
    `,
    async () => {
      const payload = {
        name: $("m_cat_name").value,
        unit: $("m_cat_unit").value,
        default_rate: Number($("m_cat_rate").value || 0),
        notes: $("m_cat_notes").value,
        dimensions: $("m_cat_dim").value,
        sections: $("m_cat_sec").value,
        anchors: $("m_cat_anc").value,
        finish: $("m_cat_fin").value,
        custom_specs: specs,
      };
      if (itemId) {
        await api(`/api/catalog/${itemId}`, { method: "PUT", body: JSON.stringify(payload) });
      } else {
        await api("/api/catalog", { method: "POST", body: JSON.stringify(payload) });
      }
      toast("Catalog item saved", "success");
      closeModal();
      await loadCatalog();
    }
  );
  renderModalSpecs();
  $("m_cat_add_spec").onclick = () => {
    specs.push({ label: "", value: "" });
    renderModalSpecs();
  };
  $("m_cat_specs_wrap").oninput = (e) => {
    if (e.target.dataset.mSpl !== undefined) specs[Number(e.target.dataset.mSpl)].label = e.target.value;
    if (e.target.dataset.mSpv !== undefined) specs[Number(e.target.dataset.mSpv)].value = e.target.value;
  };
  $("m_cat_specs_wrap").onclick = (e) => {
    const btn = e.target.closest("[data-m-spd]");
    if (!btn) return;
    specs.splice(Number(btn.dataset.mSpd), 1);
    renderModalSpecs();
  };
};

/* ---------- Settings ---------- */
async function loadSettings() {
  state.settings = await api("/api/settings");
  const keys = [
    "company_name", "ref_prefix", "currency_symbol", "default_location", "default_greeting",
    "default_intro", "default_validity_days", "default_period_days", "default_validity_text",
    "default_payment_text", "default_period_text", "signoff_closing",
    "signatory_name", "signatory_title", "signatory_mobile",
  ];
  keys.forEach((k) => {
    const el = $(`s_${k}`);
    if (el) el.value = state.settings[k] ?? "";
  });
  if ($("s_app_lock_enabled")) {
    $("s_app_lock_enabled").checked = (state.settings.app_lock_enabled ?? "1") === "1";
  }
  renderSignaturePreview();
}

function renderSignaturePreview() {
  const sig = state.settings.signature_data_url || "";
  $("signaturePreviewWrap").classList.toggle("hidden", !sig);
  if (sig) $("signaturePreviewImg").src = sig;
}

async function saveSettingsForm() {
  const keys = [
    "company_name", "ref_prefix", "currency_symbol", "default_location", "default_greeting",
    "default_intro", "default_validity_days", "default_period_days", "default_validity_text",
    "default_payment_text", "default_period_text", "signoff_closing",
    "signatory_name", "signatory_title", "signatory_mobile",
  ];
  const payload = {
    signature_data_url: state.settings.signature_data_url || "",
    app_lock_enabled: $("s_app_lock_enabled")?.checked ? "1" : "0",
  };
  keys.forEach((k) => {
    const el = $(`s_${k}`);
    if (el) payload[k] = el.value;
  });
  state.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
  toast("Settings saved", "success");
  if (state.currentQuote) refreshPreviewIframe();
}

/* ---------- Modal Helper ---------- */
function openModal(title, bodyHtml, onSave = null) {
  $("modalTitle").textContent = title;
  $("modalBody").innerHTML = bodyHtml;
  const footer = $("modalFooter");
  footer.innerHTML = "";
  const cancelBtn = document.createElement("button");
  cancelBtn.className = "btn btn-secondary";
  cancelBtn.textContent = onSave ? "Cancel" : "Close";
  cancelBtn.onclick = closeModal;
  footer.appendChild(cancelBtn);

  if (onSave) {
    const saveBtn = document.createElement("button");
    saveBtn.className = "btn btn-primary";
    saveBtn.textContent = "Save";
    saveBtn.onclick = async () => {
      try {
        await onSave();
      } catch (err) {
        toast(err.message, "error");
      }
    };
    footer.appendChild(saveBtn);
  }
  $("modalBackdrop").classList.remove("hidden");
}

function closeModal() {
  $("modalBackdrop").classList.add("hidden");
}

/* ---------- Event Wiring ---------- */
function bindEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  $("btnSidebarNewQuote").addEventListener("click", startNewQuotation);
  $("btnNewQuoteTop").addEventListener("click", startNewQuotation);
  $("btnBackToList").addEventListener("click", () => switchView("quotations"));

  $("quoteSearchInput").addEventListener("input", loadQuotations);
  $("quoteStatusFilter").addEventListener("click", (e) => {
    const btn = e.target.closest(".chip");
    if (!btn) return;
    document.querySelectorAll("#quoteStatusFilter .chip").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    state.statusFilter = btn.dataset.status;
    loadQuotations();
  });

  $("clientSearchInput").addEventListener("input", loadClients);
  $("catalogSearchInput").addEventListener("input", loadCatalog);
  $("btnAddClient").addEventListener("click", () => openClientModal(null));
  $("btnAddCatalogItem").addEventListener("click", () => openCatalogModal(null));
  $("btnSaveSettings").addEventListener("click", saveSettingsForm);

  $("signatureFileInput").addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      state.settings.signature_data_url = reader.result;
      renderSignaturePreview();
    };
    reader.readAsDataURL(file);
  });
  $("btnClearSignature").addEventListener("click", () => {
    state.settings.signature_data_url = "";
    $("signatureFileInput").value = "";
    renderSignaturePreview();
  });

  $("btnDownloadBackup").addEventListener("click", async () => {
    try {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_backup_db) {
        const res = await window.pywebview.api.save_backup_db();
        if (res.cancelled) return;
        if (!res.ok) throw new Error(res.error || "Backup failed");
        toast(`Backup saved to ${res.path}`, "success");
        return;
      }
      const tok = state.authToken ? `?token=${encodeURIComponent(state.authToken)}` : "";
      window.location.href = `/api/backup${tok}`;
      toast("Downloading backup file...", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btnRestoreBackup").addEventListener("click", async () => {
    if (!confirm("Restoring a backup will replace the current quotations, clients, and settings with the selected backup file. Continue?")) {
      return;
    }
    try {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.restore_backup_db) {
        const res = await window.pywebview.api.restore_backup_db();
        if (res.cancelled) return;
        if (!res.ok) throw new Error(res.error || "Restore failed");
        await Promise.all([loadSettings(), loadClients(), loadCatalog(), loadQuotations()]);
        state.currentQuote = null;
        toast(`Backup restored (${res.quotations_count} quotations loaded)`, "success");
        return;
      }
      $("restoreFileInput").value = "";
      $("restoreFileInput").click();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("restoreFileInput").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const buf = await file.arrayBuffer();
      const headers = { "Content-Type": "application/octet-stream" };
      if (state.authToken) headers["X-Auth-Token"] = state.authToken;
      const res = await fetch("/api/restore", {
        method: "POST",
        headers,
        body: buf,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Restore failed");
      await Promise.all([loadSettings(), loadClients(), loadCatalog(), loadQuotations()]);
      state.currentQuote = null;
      toast(`Backup restored (${data.quotations_count} quotations loaded)`, "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // Editor header & live field updates
  $("studioForm").addEventListener("input", (e) => {
    if (!state.currentQuote) return;
    const target = e.target;
    if (target.id && target.id.startsWith("f_")) {
      syncHeaderFieldsToState();
      if (target.id === "f_validity_days") {
        const d = Math.max(1, Number(target.value || 10));
        $("f_validity_text").value =
          `This proposal is valid for ${d} days from the above noted date. Any extension of validity by MAADEN must be in writing.`;
        state.currentQuote.validity_text = $("f_validity_text").value;
      }
      if (target.id === "f_period_days") {
        const d = Math.max(1, Number(target.value || 10));
        $("f_period_text").value = `The time required to complete the work fully only ${d} days.`;
        state.currentQuote.period_text = $("f_period_text").value;
      }
      setDirty(true);
      updateTotalsAndPreview();
      return;
    }

    if (target.dataset.sidx !== undefined) {
      state.currentQuote.sections[Number(target.dataset.sidx)].title = target.value;
      setDirty(true);
      updateTotalsAndPreview();
      return;
    }

    if (target.dataset.field !== undefined) {
      const s = Number(target.dataset.s);
      const i = Number(target.dataset.i);
      const f = target.dataset.field;
      const val = ["qty", "rate"].includes(f) ? Number(target.value || 0) : target.value;
      state.currentQuote.sections[s].items[i][f] = val;
      setDirty(true);
      updateTotalsAndPreview();
      return;
    }

    if (target.dataset.specLabel !== undefined) {
      const [s, i, sp] = target.dataset.specLabel.split(":").map(Number);
      state.currentQuote.sections[s].items[i].custom_specs[sp].label = target.value;
      setDirty(true);
      updateTotalsAndPreview();
      return;
    }
    if (target.dataset.specVal !== undefined) {
      const [s, i, sp] = target.dataset.specVal.split(":").map(Number);
      state.currentQuote.sections[s].items[i].custom_specs[sp].value = target.value;
      setDirty(true);
      updateTotalsAndPreview();
    }
  });

  $("editorStatusSelect").addEventListener("change", () => {
    syncHeaderFieldsToState();
    setDirty(true);
  });

  $("paymentPresetSelect").addEventListener("change", (e) => {
    if (!e.target.value) return;
    $("f_payment_text").value = e.target.value;
    syncHeaderFieldsToState();
    setDirty(true);
    updateTotalsAndPreview();
  });

  $("btnAutoRef").addEventListener("click", async () => {
    const dt = $("f_quote_date").value || todayIso();
    const { ref_no } = await api(`/api/next-ref?date=${encodeURIComponent(dt)}`);
    $("f_ref_no").value = ref_no;
    syncHeaderFieldsToState();
    setDirty(true);
    updateTotalsAndPreview();
  });

  $("btnPickClient").addEventListener("click", () => {
    const html = state.clients.length
      ? `<div class="picker-list">${state.clients
          .map(
            (c) => `
          <div class="picker-item" data-pick-client="${c.id}">
            <div>
              <strong>${esc(c.name)}</strong>
              <div style="font-size:12px;color:#64748b;">${esc(c.location || "")} ${c.contact_person ? `• ${esc(c.contact_person)}` : ""}</div>
            </div>
            <span class="btn btn-sm btn-secondary">Select</span>
          </div>`
          )
          .join("")}</div>`
      : `<p>No clients saved yet.</p>`;
    openModal("Select Client", html);
    $("modalBody").onclick = (ev) => {
      const row = ev.target.closest("[data-pick-client]");
      if (!row) return;
      const client = state.clients.find((c) => c.id === Number(row.dataset.pickClient));
      if (!client) return;
      $("f_to_company").value = client.name;
      if (client.contact_person && !$("f_attn_name").value) $("f_attn_name").value = client.contact_person;
      if (client.location) $("f_location").value = client.location;
      syncHeaderFieldsToState();
      setDirty(true);
      updateTotalsAndPreview();
      closeModal();
    };
  });

  $("btnAddSection").addEventListener("click", () => {
    state.currentQuote.sections.push({
      title: "Additional Works",
      items: [{ title: "", notes: "", dimensions: "", sections_spec: "", anchors: "", finish: "", custom_specs: [], qty: 1, unit: "NOS", rate: 0 }],
    });
    setDirty(true);
    renderSectionsEditor();
    updateTotalsAndPreview();
  });

  $("sectionsContainer").addEventListener("click", async (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;

    if (btn.dataset.addItem !== undefined) {
      const s = Number(btn.dataset.addItem);
      state.currentQuote.sections[s].items.push({
        title: "", notes: "", dimensions: "", sections_spec: "", anchors: "", finish: "", custom_specs: [], qty: 1, unit: "NOS", rate: 0,
      });
      setDirty(true);
      renderSectionsEditor();
      updateTotalsAndPreview();
      return;
    }

    if (btn.dataset.addSpec !== undefined) {
      const [s, i] = btn.dataset.addSpec.split(":").map(Number);
      const item = state.currentQuote.sections[s].items[i];
      if (!Array.isArray(item.custom_specs)) item.custom_specs = [];
      item.custom_specs.push({ label: "", value: "" });
      setDirty(true);
      renderSectionsEditor();
      return;
    }

    if (btn.dataset.delSpec !== undefined) {
      const [s, i, sp] = btn.dataset.delSpec.split(":").map(Number);
      state.currentQuote.sections[s].items[i].custom_specs.splice(sp, 1);
      setDirty(true);
      renderSectionsEditor();
      updateTotalsAndPreview();
      return;
    }

    if (btn.dataset.pickCatalog !== undefined) {
      const s = Number(btn.dataset.pickCatalog);
      const html = state.catalog.length
        ? `<div class="picker-list">${state.catalog
            .map(
              (cat) => `
            <div class="picker-item" data-pick-cat="${cat.id}">
              <div>
                <strong>${esc(cat.name)}</strong>
                <div style="font-size:12px;color:#64748b;">${esc(cat.notes || cat.dimensions || "")} ${cat.sections ? `• ${esc(cat.sections)}` : ""}</div>
              </div>
              <div style="text-align:right;">
                <strong>${fmtMoney(cat.default_rate)} Q.R.</strong>
                <div style="font-size:11px;color:#64748b;">per ${esc(cat.unit)}</div>
              </div>
            </div>`
            )
            .join("")}</div>`
        : `<p>No catalog items saved yet.</p>`;
      openModal("Insert Item from Catalog", html);
      $("modalBody").onclick = (ev) => {
        const row = ev.target.closest("[data-pick-cat]");
        if (!row) return;
        const cat = state.catalog.find((x) => x.id === Number(row.dataset.pickCat));
        if (!cat) return;
        state.currentQuote.sections[s].items.push({
          title: cat.name,
          notes: cat.notes || "",
          dimensions: cat.dimensions || "",
          sections_spec: cat.sections || "",
          anchors: cat.anchors || "",
          finish: cat.finish || "",
          custom_specs: JSON.parse(JSON.stringify(cat.custom_specs || [])),
          qty: 1,
          unit: cat.unit || "NOS",
          rate: Number(cat.default_rate || 0),
        });
        setDirty(true);
        renderSectionsEditor();
        updateTotalsAndPreview();
        closeModal();
      };
      return;
    }

    if (btn.dataset.delSec !== undefined) {
      state.currentQuote.sections.splice(Number(btn.dataset.delSec), 1);
      setDirty(true);
      renderSectionsEditor();
      updateTotalsAndPreview();
      return;
    }

    if (btn.dataset.delItem !== undefined) {
      const [s, i] = btn.dataset.delItem.split(":").map(Number);
      state.currentQuote.sections[s].items.splice(i, 1);
      setDirty(true);
      renderSectionsEditor();
      updateTotalsAndPreview();
      return;
    }

    if (btn.dataset.dupItem !== undefined) {
      const [s, i] = btn.dataset.dupItem.split(":").map(Number);
      const copy = JSON.parse(JSON.stringify(state.currentQuote.sections[s].items[i]));
      state.currentQuote.sections[s].items.splice(i + 1, 0, copy);
      setDirty(true);
      renderSectionsEditor();
      updateTotalsAndPreview();
      return;
    }

    if (btn.dataset.saveCat !== undefined) {
      const [s, i] = btn.dataset.saveCat.split(":").map(Number);
      const it = state.currentQuote.sections[s].items[i];
      if (!it.title.trim()) {
        toast("Enter an item title before saving to catalog.", "error");
        return;
      }
      await api("/api/catalog", {
        method: "POST",
        body: JSON.stringify({
          name: it.title,
          unit: it.unit || "NOS",
          default_rate: Number(it.rate || 0),
          notes: it.notes || "",
          dimensions: it.dimensions || "",
          sections: it.sections_spec || "",
          anchors: it.anchors || "",
          finish: it.finish || "",
          custom_specs: it.custom_specs || [],
        }),
      });
      await loadCatalog();
      toast(`Saved "${it.title}" to Catalog`, "success");
    }
  });

  $("btnSaveQuote").addEventListener("click", saveCurrentQuotation);

  $("btnExportPdf").addEventListener("click", async () => {
    try {
      const saved = await saveCurrentQuotation();
      if (!saved) return;
      await window.exportPdfById(saved.id);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btnDuplicateCurrent").addEventListener("click", async () => {
    if (!state.currentQuote?.id) {
      toast("Save this quotation first before duplicating.", "error");
      return;
    }
    await window.duplicateById(state.currentQuote.id);
  });

  $("btnZoomIn").addEventListener("click", () => {
    state.zoom = Math.min(1.2, Math.round((state.zoom + 0.08) * 100) / 100);
    applyZoom();
  });
  $("btnZoomOut").addEventListener("click", () => {
    state.zoom = Math.max(0.45, Math.round((state.zoom - 0.08) * 100) / 100);
    applyZoom();
  });
  $("btnRefreshPreview").addEventListener("click", refreshPreviewIframe);

  $("btnChangePassword").addEventListener("click", async () => {
    const cur = $("pw_current").value;
    const nw = $("pw_new").value;
    const cf = $("pw_confirm").value;
    if (!cur || !nw) {
      toast("Enter current and new password.", "error");
      return;
    }
    if (nw.length < 4) {
      toast("New password must be at least 4 characters.", "error");
      return;
    }
    if (nw !== cf) {
      toast("New password and confirmation do not match.", "error");
      return;
    }
    try {
      await api("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: cur, new_password: nw }),
      });
      $("pw_current").value = "";
      $("pw_new").value = "";
      $("pw_confirm").value = "";
      toast("Password updated successfully.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btnLockApp").addEventListener("click", async () => {
    try {
      await api("/api/auth/logout", { method: "POST", body: "{}" });
    } catch {
      // ignore
    }
    state.authToken = "";
    showLockScreen();
  });

  $("btnToggleLockPw").addEventListener("click", () => {
    const inp = $("lockPasswordInput");
    inp.type = inp.type === "password" ? "text" : "password";
  });

  $("lockForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pw = $("lockPasswordInput").value;
    try {
      const res = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ password: pw }),
      });
      state.authToken = res.token || "";
      hideLockScreen();
      await loadAppData();
    } catch (err) {
      $("lockErrorMsg").textContent = err.message || "Incorrect password.";
      $("lockErrorMsg").classList.remove("hidden");
      $("lockPasswordInput").select();
    }
  });

  $("modalCloseBtn").addEventListener("click", closeModal);
  $("modalBackdrop").addEventListener("click", (e) => {
    if (e.target === $("modalBackdrop")) closeModal();
  });
}

async function loadAppData() {
  const health = await api("/api/health");
  $("sidebarStatus").textContent = health.browser ? "PDF Engine Ready" : "Browser Not Found";
  if ($("settingsDbPath")) $("settingsDbPath").textContent = health.db_path || "";
  await Promise.all([loadSettings(), loadClients(), loadCatalog(), loadQuotations()]);
}

/* ---------- Boot ---------- */
async function init() {
  bindEvents();
  applyZoom();
  try {
    const auth = await api("/api/auth/status");
    if (auth.lock_enabled && !auth.unlocked) {
      showLockScreen();
      return;
    }
    hideLockScreen();
    await loadAppData();
  } catch (err) {
    toast(err.message, "error");
  }
}

init();
