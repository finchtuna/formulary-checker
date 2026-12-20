(function () {
  "use strict";

  const REGISTRY = window.PLAN_REGISTRY || [];
  const PLANS = window.PLANS || {};
  const ALL_BY_PLAN = window.PLAN_ALL_GENERICS || {};

  const STATUS = {
    no_pa: { label: "No PA", badge: "badge-green", dot: "green", rank: 0 },
    code1_or_brand: { label: "No PA · Brand / Code I", badge: "badge-amber", dot: "amber", rank: 1 },
    pa_required: { label: "PA Required", badge: "badge-red", dot: "red", rank: 2 },
  };
  const UM_FULL = { LR: "Labeler Restriction (LR)", QL: "Quantity Limit (QL)", AL: "Age Limit (AL)" };

  const firstActive = (REGISTRY.find((p) => p.active && PLANS[p.id]) || REGISTRY[0] || {}).id;
  const state = {
    planId: firstActive,
    diseaseId: "",
    statusFilter: "all",
    classFilter: "all",
    query: "",
    expanded: new Set(),
    ndcFilter: {},
  };

  const $ = (id) => document.getElementById(id);
  const elPlan = $("planSelect");
  const elDisease = $("diseaseSelect");
  const elSearch = $("searchInput");
  const elPills = $("statusPills");
  const elClass = $("classSelect");
  const elPearl = $("pearlSlot");
  const elList = $("listRoot");
  const elMeta = $("dataMeta");
  const elFooter = $("footerMeta");
  const elToast = $("toast");

  const esc = (v) =>
    String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  let toastTimer = null;
  function toast(msg) {
    elToast.textContent = msg;
    elToast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => elToast.classList.remove("show"), 1600);
  }

  const plan = () => PLANS[state.planId];
  const allGenerics = () => ALL_BY_PLAN[state.planId] || [];
  const disease = () => (plan()?.diseases || []).find((d) => d.id === state.diseaseId) || null;

  function loadPlan() {
    const p = plan();
    if (!p) return;
    const m = p.meta;
    state.diseaseId = p.diseases[0]?.id || "all-ndc";
    state.statusFilter = "all";
    state.classFilter = "all";
    state.query = "";
    state.expanded.clear();
    elSearch.value = "";

    elMeta.textContent = `${m.shortName} · CDL ${m.cdlEffectiveDate || ""} · ${m.totalApprovedNdcs.toLocaleString()} Approved NDCs`;
    elDisease.innerHTML =
      p.diseases.map((d) => `<option value="${esc(d.id)}">${esc(d.name)}</option>`).join("") +
      (allGenerics().length
        ? `<option disabled>────────────────────────</option><option value="all-ndc">All ${esc(m.shortName)} Drugs (${m.totalUniqueGenerics.toLocaleString()} Generics)</option>`
        : "");
    elDisease.value = state.diseaseId;

    const urls = m.sourceUrls || {};
    const links = [
      urls.ndcList && `<a href="${esc(urls.ndcList)}" target="_blank" rel="noopener">Approved NDC List</a> (${esc(m.ndcListModified)})`,
      urls.cdlPdf && `<a href="${esc(urls.cdlPdf)}" target="_blank" rel="noopener">Contract Drugs List</a> (${esc(m.cdlEffectiveDate)})`,
    ].filter(Boolean).join(" &amp; ");
    elFooter.innerHTML = `${links ? `Official sources: ${links}. ` : ""}${esc(m.disclaimer || "")}`;
    render();
  }

  function renderPills(items) {
    elPills.innerHTML = items
      .map(
        (p) =>
          `<button type="button" class="pill ${p.cls} ${state.statusFilter === p.id ? "active" : ""}" data-st="${p.id}">` +
          `${p.dot ? `<span class="dot ${p.dot}"></span>` : ""}${esc(p.label)} <span class="cnt">${p.count.toLocaleString()}</span></button>`
      )
      .join("");
    elPills.querySelectorAll(".pill").forEach((b) =>
      b.addEventListener("click", () => {
        state.statusFilter = b.dataset.st;
        render();
      })
    );
  }

  function render() {
    if (state.diseaseId === "all-ndc") {
      const list = allGenerics();
      elClass.style.display = "none";
      elPearl.innerHTML = "";
      elSearch.placeholder = "Type any generic or brand (e.g., apixaban, gabapentin, omeprazole)...";
      const c = { no_pa: 0, mixed: 0, pa_required: 0 };
      list.forEach((r) => { if (c[r.st] !== undefined) c[r.st]++; });
      renderPills([
        { id: "all", label: "All", count: list.length, cls: "", dot: "" },
        { id: "no_pa", label: "No PA", count: c.no_pa, cls: "green", dot: "green" },
        { id: "mixed", label: "Mixed (Brand/NDC)", count: c.mixed, cls: "amber", dot: "amber" },
        { id: "pa_required", label: "PA Required", count: c.pa_required, cls: "red", dot: "red" },
      ]);
      renderAllGenerics();
      return;
    }

    const d = disease();
    elClass.style.display = "block";
    elSearch.placeholder = "Search drug, brand (e.g., Symbicort, Ozempic, Repatha), or NDC...";
    elClass.innerHTML = `<option value="all">All Classes</option>` + d.classes.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
    elClass.value = state.classFilter;

    renderPills([
      { id: "all", label: "All", count: d.drugs.length, cls: "", dot: "" },
      { id: "no_pa", label: "No PA", count: d.counts.no_pa, cls: "green", dot: "green" },
      { id: "code1_or_brand", label: "Brand / Code I", count: d.counts.code1_or_brand, cls: "amber", dot: "amber" },
      { id: "pa_required", label: "PA Required", count: d.counts.pa_required, cls: "red", dot: "red" },
    ]);

    elPearl.innerHTML =
      d.clinicalPearl || d.policyAlert
        ? `<details class="pearl-details"><summary>Key ${esc(plan().meta.shortName)} notes &amp; policy updates for ${esc(d.shortName)}</summary>` +
          `<div class="pearl-content">${d.clinicalPearl ? `<div>${esc(d.clinicalPearl)}</div>` : ""}` +
          `${d.policyAlert ? `<div class="pearl-alert"><strong>Policy update:</strong> ${esc(d.policyAlert)}</div>` : ""}</div></details>`
        : "";
    renderDiseaseList();
  }

  function renderDetail(dr) {
    const f = state.ndcFilter[dr.id] || (dr.noPaNdcs > 0 && dr.paNdcs > 0 ? "no_pa" : "all");
    const ndcs = dr.ndcs.filter((n) => (f === "no_pa" ? n.pa === "No" : f === "pa" ? n.pa === "Yes" : true));
    const umText = dr.um.length ? dr.um.map((u) => UM_FULL[u] || u).join(", ") : "None";
    const rows = ndcs
      .map(
        (n) =>
          `<tr><td><span class="ndc-code" data-ndc="${esc(n.ndc)}" title="Click to copy">${esc(n.ndc)}</span></td>` +
          `<td>${esc(n.label)}</td><td><span class="badge ${n.pa === "No" ? "badge-green" : "badge-red"}" style="padding:1px 7px;font-size:11px;">` +
          `${n.pa === "No" ? "No PA" : "PA Req"}</span></td><td>${esc(n.tier)}</td></tr>`
      )
      .join("");

    return `
      <div class="detail">
        ${dr.codeI ? `<div class="code1-note"><strong>Code I Rule:</strong> ${esc(dr.codeI)}</div>` : ""}
        <div class="detail-meta">
          <span><strong>UM:</strong> ${esc(umText)}</span>
          <span><strong>NDCs:</strong> ${dr.noPaNdcs} No PA / ${dr.paNdcs} PA Req</span>
          <span><strong>5-yr Ext. PA:</strong> ${dr.extendedDuration ? "Yes" : "No"}</span>
          <span><strong>Tier:</strong> ${esc(dr.tiers.join(", ") || "N/A")}</span>
        </div>
        <div class="ndc-bar">
          <span class="ndc-bar-label">Approved NDCs (click to copy)</span>
          <div class="pills">
            <button type="button" class="pill ${f === "all" ? "active" : ""}" data-ndcf="all" data-did="${esc(dr.id)}">All (${dr.ndcs.length})</button>
            <button type="button" class="pill green ${f === "no_pa" ? "active" : ""}" data-ndcf="no_pa" data-did="${esc(dr.id)}">No PA Only</button>
            <button type="button" class="pill red ${f === "pa" ? "active" : ""}" data-ndcf="pa" data-did="${esc(dr.id)}">PA Required</button>
          </div>
        </div>
        ${ndcs.length ? `<table class="ndc-table"><thead><tr><th>NDC</th><th>Product Label</th><th>PA</th><th>Tier</th></tr></thead><tbody>${rows}</tbody></table>` : `<div class="empty" style="padding:12px;">No NDCs in this filter.</div>`}
      </div>`;
  }

  function renderDiseaseList() {
    const d = disease();
    const q = state.query.toLowerCase();
    const filtered = d.drugs.filter((dr) => {
      if (state.statusFilter !== "all" && dr.status !== state.statusFilter) return false;
      if (state.classFilter !== "all" && dr.drugClass !== state.classFilter) return false;
      if (!q) return true;
      const hay = [dr.name, dr.brands, dr.drugClass, dr.tip, dr.codeI, ...dr.generics, ...dr.ndcs.map((n) => `${n.ndc} ${n.label}`)].join(" ").toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      elList.innerHTML = `<div class="empty">No medications match your filter. Try clearing search or clicking <strong>All</strong>.</div>`;
      return;
    }

    const byClass = new Map(d.classes.map((c) => [c, []]));
    filtered.forEach((dr) => byClass.get(dr.drugClass)?.push(dr));

    elList.innerHTML = [...byClass.entries()]
      .filter(([, list]) => list.length)
      .map(([cls, list]) => {
        list.sort((a, b) => STATUS[a.status].rank - STATUS[b.status].rank);
        const rows = list
          .map((dr) => {
            const st = STATUS[dr.status];
            const open = state.expanded.has(dr.id);
            return (
              `<div class="row-wrap ${open ? "open" : ""}">` +
              `<div class="row" data-drug-id="${esc(dr.id)}" role="button" tabindex="0" aria-expanded="${open}">` +
              `<div><div class="med-name">${esc(dr.name)}</div><div class="med-brands">${esc(dr.brands)}</div></div>` +
              `<div><span class="badge ${st.badge}"><span class="dot ${st.dot}"></span>${esc(st.label)}</span></div>` +
              `<div class="note">${esc(dr.tip)}</div><div class="chevron">&#9656;</div></div>` +
              `${open ? renderDetail(dr) : ""}</div>`
            );
          })
          .join("");
        return `<section class="group"><h2 class="group-title"><span>${esc(cls)}</span><span>${list.length}</span></h2><div class="list">${rows}</div></section>`;
      })
      .join("");

    elList.querySelectorAll(".row[data-drug-id]").forEach((row) => {
      const toggle = () => {
        const id = row.dataset.drugId;
        state.expanded.has(id) ? state.expanded.delete(id) : state.expanded.add(id);
        renderDiseaseList();
      };
      row.addEventListener("click", toggle);
      row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    });

    elList.querySelectorAll("[data-ndcf]").forEach((b) =>
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        state.ndcFilter[b.dataset.did] = b.dataset.ndcf;
        renderDiseaseList();
      })
    );

    elList.querySelectorAll(".ndc-code").forEach((el) =>
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        navigator.clipboard?.writeText(el.dataset.ndc).catch(() => {});
        toast(`Copied NDC ${el.dataset.ndc}`);
      })
    );
  }

  function renderAllGenerics() {
    const q = state.query.toLowerCase();
    const matched = allGenerics().filter((r) => {
      if (state.statusFilter !== "all" && r.st !== state.statusFilter) return false;
      return !q || `${r.g} ${r.cov.join(" ")} ${r.req.join(" ")}`.toLowerCase().includes(q);
    });
    const shown = matched.slice(0, 80);
    const banner = `<div class="all-banner">Showing ${shown.length} of ${matched.length.toLocaleString()} matching generics.${matched.length > 80 ? " Type above to narrow." : ""}</div>`;
    if (!shown.length) {
      elList.innerHTML = banner + `<div class="empty">No matching drugs found.</div>`;
      return;
    }
    const badgeFor = (st) =>
      st === "no_pa" ? `<span class="badge badge-green"><span class="dot green"></span>No PA</span>` :
      st === "mixed" ? `<span class="badge badge-amber"><span class="dot amber"></span>Mixed · Check NDC</span>` :
      st === "pa_required" ? `<span class="badge badge-red"><span class="dot red"></span>PA Required</span>` :
      `<span class="badge badge-slate">Compounds Only</span>`;

    const rows = shown
      .map((r) => {
        const sample = r.cov.length ? `No PA: ${r.cov.slice(0, 2).join("; ")}` : `PA req: ${r.req.slice(0, 2).join("; ")}`;
        return (
          `<div class="row-wrap"><div class="row" style="cursor:default;">` +
          `<div><div class="med-name">${esc(r.g)}</div><div class="med-brands">${r.noPa} No PA · ${r.pa} PA (${r.n} NDCs)</div></div>` +
          `<div>${badgeFor(r.st)}</div><div class="note">${esc(sample)}</div><div></div></div></div>`
        );
      })
      .join("");
    elList.innerHTML = banner + `<div class="list">${rows}</div>`;
  }

  // Boot
  elPlan.innerHTML = REGISTRY.map((p) => `<option value="${esc(p.id)}" ${p.active && PLANS[p.id] ? "" : "disabled"}>${esc(p.name)}</option>`).join("");
  elPlan.value = state.planId;
  elPlan.addEventListener("change", () => { state.planId = elPlan.value; loadPlan(); });
  elDisease.addEventListener("change", () => {
    state.diseaseId = elDisease.value;
    state.statusFilter = "all";
    state.classFilter = "all";
    state.query = "";
    state.expanded.clear();
    elSearch.value = "";
    render();
  });
  elSearch.addEventListener("input", () => { state.query = elSearch.value.trim(); state.diseaseId === "all-ndc" ? renderAllGenerics() : renderDiseaseList(); });
  elClass.addEventListener("change", () => { state.classFilter = elClass.value; renderDiseaseList(); });
  $("printBtn").addEventListener("click", () => window.print());
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== elSearch && document.activeElement.tagName !== "SELECT") {
      e.preventDefault(); elSearch.focus();
    } else if (e.key === "Escape" && document.activeElement === elSearch) {
      elSearch.value = ""; state.query = ""; elSearch.blur();
      state.diseaseId === "all-ndc" ? renderAllGenerics() : renderDiseaseList();
    }
  });

  loadPlan();
})();
