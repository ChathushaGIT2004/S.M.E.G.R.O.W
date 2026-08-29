const SMEReports = (() => {
  const {api,state,flash,money,date,pretty,esc,assetUrl,modal,closeModal}=SME;
  let catalog=null, templates=[], runs=[], accounts=[];
  let activeTab="builder", preview=null, activeTemplateId=null;
  let builder={mode:"custom",domain:"sales",reportKey:null,charts:[],config:null};
  const standardGroups={
    "Financial Statements":["income-statement","balance-sheet","cash-flow"],
    "Books & Ledgers":["trial-balance","general-ledger","journal-entries","account-ledger"],
    "Receivables & Payables":["accounts-receivable","receivables-aging","accounts-payable","payables-aging"],
    "Supporting Accounting Reports":["revenue","expense-analysis","asset-register","loan-liability","equity","tax-summary","payroll-summary"]
  };
  const today=()=>new Date().toISOString().slice(0,10);
  const monthStart=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-01`};
  const root=()=>document.getElementById("pageRoot");
  const fmt=(v,f)=>{if(v==null||v==="")return"—";if(f==="money")return money(v);if(f==="percent")return `${Number(v||0).toLocaleString("en-LK",{maximumFractionDigits:2})}%`;if(f==="number")return Number(v||0).toLocaleString("en-LK",{maximumFractionDigits:2});if(f==="date")return date(v);if(f==="status")return pretty(v);return String(v)};
  const safeFile=(s)=>String(s||"report").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"").slice(0,80)||"report";

  async function postDownload(path,body,filename){
    const permission=window.SMEPermissions?.resolve?.(path,"POST");const headers={"Authorization":`Bearer ${state.token}`,"Content-Type":"application/json"};if(permission)headers.Permission=permission;const res=await fetch(state.base+path,{method:"POST",headers,body:JSON.stringify(body)});
    if(!res.ok){let msg=`Download failed (${res.status})`;try{const d=await res.json();msg=d.detail||d.error||d.message||msg}catch{}throw new Error(typeof msg==="string"?msg:JSON.stringify(msg))}
    const blob=await res.blob(),a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  }

  async function init(){
    try{
      [catalog,templates,runs]=await Promise.all([api("/reports/catalog"),api("/reports/templates").catch(()=>[]),api("/reports/runs?limit=100").catch(()=>[])]);
      try{accounts=await api("/accounting/chart-of-accounts")}catch{accounts=[]}
      if(!catalog?.domains?.[builder.domain]) builder.domain=Object.keys(catalog?.domains||{})[0]||"sales";
      const requestedTab=new URLSearchParams(location.search).get("tab");
      if(["builder","standard","saved","history"].includes(requestedTab)) activeTab=requestedTab;
      render();
    }catch(e){root().innerHTML=`<div class="card"><h3>Reports</h3><p>${esc(e.message)}</p></div>`;flash(e.message,"err")}
  }

  function tabs(){return `<div class="report-tabs">
    ${[["builder","Generate Report"],["standard","Accounting & Standard Reports"],["saved","My Saved Reports"],["history","Report History"]].map(([k,l])=>`<button class="report-tab ${activeTab===k?"active":""}" data-tab="${k}">${l}</button>`).join("")}
  </div>`}

  function render(){
    root().innerHTML=`${SME.pageHead("Reports","Build professional management reports or generate standardized accounting statements.")}${tabs()}<div id="reportsBody"></div>`;
    document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{activeTab=b.dataset.tab;render()});
    if(activeTab==="builder")renderBuilder();
    else if(activeTab==="standard")renderStandard();
    else if(activeTab==="saved")renderSaved();
    else renderHistory();
  }

  function periodControls(){
    const std=catalog.standard_reports.find(x=>x.key===builder.reportKey);
    const asOf=builder.mode==="standard"&&std?.date_mode==="as_of";
    return `<div class="form-grid">
      ${asOf?`<label>As At<input id="rAsOf" type="date" value="${today()}"></label>`:`<label>Quick Period<select id="rPreset"><option value="THIS_MONTH">This Month</option><option value="LAST_MONTH">Last Month</option><option value="THIS_QUARTER">This Quarter</option><option value="THIS_YEAR">This Year</option><option value="LAST_YEAR">Last Year</option><option value="CUSTOM">Custom</option></select></label><label>From<input id="rStart" type="date" value="${monthStart()}"></label><label>To<input id="rEnd" type="date" value="${today()}"></label>`}
      <label>Compare With<select id="rCompare"><option value="NONE">No Comparison</option><option value="PREVIOUS_PERIOD">Previous Period</option><option value="PREVIOUS_MONTH">Previous Month</option><option value="PREVIOUS_YEAR">Previous Year</option></select></label>
      <label>Detail Level<select id="rDetail"><option value="DETAILED">Detailed</option><option value="SUMMARY">Summary</option></select></label>
    </div>`;
  }

  function domainFilterControls(domain){
    const map={
      sales:[["status","Document Status"],["sale_channel","Sales Channel"]],inventory:[["status","Item Status"],["movement_class","Movement Class"],["inventory_type","Inventory Type"]],
      customers:[["status","Customer Status"]],suppliers:[["status","Supplier Status"],["category","Category"]],expenses:[["status","Expense Status"],["expense_type","Expense Category"]],
      finance:[["status","Transaction Status"],["transaction_type","Transaction Type"],["method","Method"]],payroll:[["status","Payroll Status"]],assets:[["status","Asset Status"],["category","Category"]],tax:[["status","Tax Status"]]
    };
    const fields=map[domain]||[];
    return `<div class="form-grid">${fields.map(([k,l])=>`<label>${l}<input data-filter="${k}" placeholder="All"></label>`).join("")}${["sales","expenses","finance"].includes(domain)?`<label>Minimum Amount<input data-filter="min_amount" type="number" step=".01"></label><label>Maximum Amount<input data-filter="max_amount" type="number" step=".01"></label>`:""}</div>`;
  }

  function standardOptions(){
    if(builder.mode!=="standard")return"";
    if(builder.reportKey==="account-ledger") return `<div class="builder-section"><h4>Ledger Account</h4><p>Select the account whose running ledger you want.</p><label>Account<select id="rAccountCode"><option value="">Choose account</option>${accounts.map(a=>`<option value="${esc(a.account_code)}">${esc(a.account_code)} — ${esc(a.account_name)}</option>`).join("")}</select></label></div>`;
    if(builder.reportKey==="journal-entries")return `<div class="builder-section"><h4>Journal Status</h4><select id="rJournalStatus"><option value="POSTED">Posted only</option><option value="ALL">All statuses</option><option value="DRAFT">Draft</option><option value="VOID">Void</option></select></div>`;
    return"";
  }

  function renderBuilder(){
    const body=document.getElementById("reportsBody"),d=catalog.domains[builder.domain]||Object.values(catalog.domains)[0];
    const std=catalog.standard_reports.find(x=>x.key===builder.reportKey);
    body.innerHTML=`<div class="report-builder">
      <aside class="card builder-panel">
        <div class="builder-section"><span class="eyebrow">${builder.mode==="standard"?"Standard Report":"Custom Report Builder"}</span><h3>${esc(std?.label||"Create Your Report")}</h3><p>${esc(std?.description||"Choose the data, period, fields, calculations, grouping and visuals you need.")}</p></div>
        ${builder.mode==="custom"?`<div class="builder-section"><h4>1. Data</h4><p>Only sources allowed by your business permissions are available.</p><label>Report Data<select id="rDomain">${Object.values(catalog.domains).map(x=>`<option value="${x.key}" ${x.key===builder.domain?"selected":""}>${esc(x.label)}</option>`).join("")}</select></label></div>`:""}
        <div class="builder-section"><h4>${builder.mode==="custom"?"2":"1"}. Period</h4><p>Select the accounting/reporting period.</p>${periodControls()}</div>
        ${standardOptions()}
        ${builder.mode==="custom"?`<div class="builder-section"><h4>3. Fields</h4><p>Select exactly what should appear in the detailed report.</p><div class="check-grid" id="fieldChecks">${d.fields.map((f,i)=>`<label class="check-chip"><input type="checkbox" data-field="${f.key}" ${i<7?"checked":""}><span>${esc(f.label)}</span></label>`).join("")}</div></div>
        <div class="builder-section"><h4>4. Filters</h4><p>Narrow the report without changing source records.</p>${domainFilterControls(builder.domain)}</div>
        <div class="builder-section"><h4>5. Grouping</h4><label>Group Results By<select id="rGroup"><option value="">No Grouping</option>${d.group_by.map(x=>`<option value="${x}">${pretty(x)}</option>`).join("")}</select></label></div>
        <div class="builder-section"><h4>6. Summary Metrics</h4><div class="check-grid">${d.metrics.map((m,i)=>`<label class="check-chip"><input type="checkbox" data-metric="${m}" ${i<6?"checked":""}><span>${pretty(m)}</span></label>`).join("")}</div></div>
        <div class="builder-section"><h4>7. Visuals</h4><p>Add up to three report visuals.</p><div id="visuals">${builder.charts.map((c,i)=>visualEditor(c,i,d)).join("")}</div><button class="secondary" id="addVisual" type="button">+ Add Visual</button></div>`:""}
        <div class="builder-section"><h4>${builder.mode==="custom"?"8":"2"}. Appearance</h4><div class="check-grid">
          ${[["show_logo","Business Logo",true],["show_business_details","Business Details",true],["show_summary","Summary KPIs",true],["show_charts","Charts",true],["show_detail_table","Detailed Table",true],["page_numbers","Page Numbers",true],...(catalog.capabilities?.can_include_ai?[["include_ai","Business Insight",false]]:[])].map(([k,l,v])=>`<label class="check-chip"><input type="checkbox" id="${k}" ${v?"checked":""}><span>${l}</span></label>`).join("")}
        </div><div class="form-grid" style="margin-top:8px"><label>PDF Orientation<select id="rOrientation"><option value="LANDSCAPE">Landscape</option><option value="PORTRAIT">Portrait</option></select></label><label>Footer<input id="rFooter" placeholder="Confidential - ${esc(state.businessName)}"></label></div></div>
        <div class="builder-actions"><button class="primary" id="previewReport">Preview Report</button>${builder.mode==="standard"?`<button class="secondary" id="backCustom">Custom Builder</button>`:""}</div>
      </aside>
      <section class="report-preview-shell"><div id="reportPreview">${preview?renderPreview(preview):`<div class="report-empty card"><div><strong>Build your report</strong><span>Your professional preview will appear here before you export or save it.</span></div></div>`}</div></section>
    </div>`;
    bindBuilder();
    if(builder.config)setTimeout(()=>applyConfigToForm(builder.config),0);
  }

  function visualEditor(c,i,d){
    const numeric=d.fields.filter(f=>["money","number","percent"].includes(f.format));
    return `<div class="visual-row" data-visual="${i}"><div class="form-grid"><label>Type<select data-v="type"><option>BAR</option><option ${c.type==="LINE"?"selected":""}>LINE</option><option ${c.type==="PIE"?"selected":""}>PIE</option><option ${c.type==="AREA"?"selected":""}>AREA</option></select></label><label>Group<select data-v="group_by">${d.group_by.map(x=>`<option value="${x}" ${c.group_by===x?"selected":""}>${pretty(x)}</option>`).join("")}</select></label><label>Metric<select data-v="metric"><option value="count">Count</option>${numeric.map(x=>`<option value="${x.key}" ${c.metric===x.key?"selected":""}>${esc(x.label)}</option>`).join("")}</select></label></div><button class="secondary remove-visual" data-i="${i}" type="button">Remove</button></div>`;
  }

  function syncVisuals(){
    document.querySelectorAll("[data-visual]").forEach(row=>{const i=Number(row.dataset.visual);builder.charts[i]={type:row.querySelector('[data-v="type"]').value,group_by:row.querySelector('[data-v="group_by"]').value,metric:row.querySelector('[data-v="metric"]').value}})
  }

  function buildConfig(){
    if(builder.mode==="custom")syncVisuals();
    const filters={};document.querySelectorAll("[data-filter]").forEach(el=>{if(el.value!="")filters[el.dataset.filter]=el.value});
    if(builder.reportKey==="account-ledger")filters.account_code=document.getElementById("rAccountCode")?.value||"";
    if(builder.reportKey==="journal-entries")filters.status=document.getElementById("rJournalStatus")?.value||"POSTED";
    const config={report_key:builder.mode==="standard"?builder.reportKey:null,domain:builder.domain,title:null,start_date:document.getElementById("rStart")?.value||null,end_date:document.getElementById("rEnd")?.value||null,as_of_date:document.getElementById("rAsOf")?.value||null,comparison:document.getElementById("rCompare")?.value||"NONE",fields:[...document.querySelectorAll("[data-field]:checked")].map(x=>x.dataset.field),filters,group_by:document.getElementById("rGroup")?.value||null,metrics:[...document.querySelectorAll("[data-metric]:checked")].map(x=>x.dataset.metric),charts:builder.mode==="custom"?builder.charts:[],detail_level:document.getElementById("rDetail")?.value||"DETAILED",include_ai_insight:!!document.getElementById("include_ai")?.checked,appearance:{show_logo:!!document.getElementById("show_logo")?.checked,show_business_details:!!document.getElementById("show_business_details")?.checked,show_generated_by:true,show_generated_date:true,show_summary:!!document.getElementById("show_summary")?.checked,show_charts:!!document.getElementById("show_charts")?.checked,show_detail_table:!!document.getElementById("show_detail_table")?.checked,page_numbers:!!document.getElementById("page_numbers")?.checked,orientation:document.getElementById("rOrientation")?.value||"LANDSCAPE",footer:document.getElementById("rFooter")?.value||null},max_rows:1000};
    return config;
  }

  function applyConfigToForm(c){
    if(!c)return;
    if(c.start_date&&document.getElementById("rStart"))document.getElementById("rStart").value=c.start_date;
    if(c.end_date&&document.getElementById("rEnd"))document.getElementById("rEnd").value=c.end_date;
    if(c.as_of_date&&document.getElementById("rAsOf"))document.getElementById("rAsOf").value=c.as_of_date;
    if(document.getElementById("rCompare"))document.getElementById("rCompare").value=c.comparison||"NONE";
    if(document.getElementById("rDetail"))document.getElementById("rDetail").value=c.detail_level||"DETAILED";
    if(document.getElementById("rGroup"))document.getElementById("rGroup").value=c.group_by||"";
    document.querySelectorAll("[data-field]").forEach(x=>x.checked=(c.fields||[]).includes(x.dataset.field));
    document.querySelectorAll("[data-metric]").forEach(x=>x.checked=(c.metrics||[]).includes(x.dataset.metric));
    Object.entries(c.filters||{}).forEach(([k,v])=>{const el=document.querySelector(`[data-filter="${k}"]`);if(el)el.value=v;if(k==="account_code"&&document.getElementById("rAccountCode"))document.getElementById("rAccountCode").value=v;if(k==="status"&&document.getElementById("rJournalStatus")&&builder.reportKey==="journal-entries")document.getElementById("rJournalStatus").value=v});
    const a=c.appearance||{};["show_logo","show_business_details","show_summary","show_charts","show_detail_table","page_numbers"].forEach(k=>{const el=document.getElementById(k);if(el&&a[k]!=null)el.checked=!!a[k]});
    if(document.getElementById("include_ai"))document.getElementById("include_ai").checked=!!c.include_ai_insight;
    if(document.getElementById("rOrientation")&&a.orientation)document.getElementById("rOrientation").value=a.orientation;
    if(document.getElementById("rFooter")&&a.footer)document.getElementById("rFooter").value=a.footer;
  }

  function applyPeriodPreset(value){
    const start=document.getElementById("rStart"),end=document.getElementById("rEnd");if(!start||!end||value==="CUSTOM")return;
    const now=new Date(),y=now.getFullYear(),m=now.getMonth();let a,b;
    if(value==="THIS_MONTH"){a=new Date(y,m,1);b=now}
    else if(value==="LAST_MONTH"){a=new Date(y,m-1,1);b=new Date(y,m,0)}
    else if(value==="THIS_QUARTER"){const q=Math.floor(m/3)*3;a=new Date(y,q,1);b=now}
    else if(value==="THIS_YEAR"){a=new Date(y,0,1);b=now}
    else if(value==="LAST_YEAR"){a=new Date(y-1,0,1);b=new Date(y-1,11,31)}
    const f=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;start.value=f(a);end.value=f(b);
  }

  function bindBuilder(){
    document.getElementById("rDomain")?.addEventListener("change",e=>{builder.domain=e.target.value;builder.charts=[];builder.config=null;preview=null;renderBuilder()});
    document.getElementById("rPreset")?.addEventListener("change",e=>applyPeriodPreset(e.target.value));
    document.getElementById("addVisual")?.addEventListener("click",()=>{if(builder.charts.length>=3)return flash("You can add up to three visuals.","err");const d=catalog.domains[builder.domain];builder.charts.push({type:"BAR",group_by:d.group_by[0]||"month",metric:"count"});renderBuilder()});
    document.querySelectorAll(".remove-visual").forEach(b=>b.onclick=()=>{syncVisuals();builder.charts.splice(Number(b.dataset.i),1);renderBuilder()});
    document.getElementById("backCustom")?.addEventListener("click",()=>{builder={mode:"custom",domain:Object.keys(catalog.domains)[0]||"sales",reportKey:null,charts:[],config:null};preview=null;renderBuilder()});
    document.getElementById("previewReport").onclick=async()=>{try{const config=buildConfig();builder.config=config;preview=await api("/reports/generate",{method:"POST",body:JSON.stringify({configuration:config,template_id:activeTemplateId})});renderBuilder();flash("Report generated.")}catch(e){flash(e.message,"err")}};
    bindPreviewActions();
  }

  function metricValue(m){return fmt(m.value,m.format)}
  function renderChart(c){
    if(!c.labels?.length)return"";const values=c.values.map(Number),max=Math.max(...values.map(Math.abs),1);
    if(c.type==="LINE"||c.type==="AREA"){
      const w=600,h=170,pts=values.map((v,i)=>`${i*(w/(Math.max(values.length-1,1)))},${h-(v/max)*(h-20)-5}`).join(" ");return `<article class="report-chart"><h4>${esc(c.title)}</h4><svg class="line-chart-svg" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><polyline points="${pts}" fill="none" stroke="currentColor" stroke-width="4" style="color:var(--primary)"/></svg><div class="mini-labels">${c.labels.map(x=>`<span title="${esc(x)}">${esc(x)}</span>`).join("")}</div></article>`
    }
    if(c.type==="PIE")return `<article class="report-chart"><h4>${esc(c.title)}</h4><div class="pie-legend">${c.labels.map((x,i)=>`<div><span><i class="pie-dot"></i>${esc(x)}</span><b>${fmt(c.values[i],c.format)}</b></div>`).join("")}</div></article>`;
    return `<article class="report-chart"><h4>${esc(c.title)}</h4><div class="mini-bars">${values.map((v,i)=>`<div class="mini-bar" title="${esc(c.labels[i])}: ${esc(fmt(v,c.format))}" style="height:${Math.max(4,Math.abs(v)/max*100)}%"></div>`).join("")}</div><div class="mini-labels">${c.labels.map(x=>`<span title="${esc(x)}">${esc(x)}</span>`).join("")}</div></article>`;
  }

  function renderPreview(r){
    const logo=r.business.logo_url?`<img class="report-logo" src="${esc(assetUrl(r.business.logo_url))}" alt="Business logo">`:"";
    const details=[r.business.address,r.business.contact_number,r.business.email,r.business.registration_no?`Reg: ${r.business.registration_no}`:null,r.business.tax_id?`Tax/TIN: ${r.business.tax_id}`:null].filter(Boolean);
    return `<div class="report-paper" id="printableReport">
      <div class="report-letterhead">${logo}<div><h2>${esc(r.business.legal_name||r.business.business_name)}</h2>${details.map(x=>`<p>${esc(x)}</p>`).join("")}</div></div>
      <div class="report-title-row"><div><span class="eyebrow">Professional Business Report</span><h2>${esc(r.title)}</h2><div class="report-period">${esc(r.period.label)}</div></div><div class="actions report-preview-actions"><button class="secondary" data-export="PDF">PDF</button><button class="secondary" data-export="XLSX">Excel</button><button class="secondary" data-export="CSV">CSV</button><button class="secondary" id="printReport">Print</button>${catalog.capabilities?.can_save_templates?`<button class="primary" id="saveTemplate">Save Template</button>`:""}</div></div>
      ${r.summary?.length?`<div class="report-summary">${r.summary.map(m=>`<div class="report-metric"><span>${esc(m.label)}</span><b>${esc(metricValue(m))}</b>${m.note?`<small>${esc(m.note)}</small>`:""}</div>`).join("")}</div>`:""}
      ${(r.warnings||[]).map(w=>`<div class="report-warning"><b>Important:</b> ${esc(w)}</div>`).join("")}
      ${r.group_summary?.rows?.length?`<div class="builder-section"><h3>Grouped Summary</h3><div class="report-table-wrap"><table class="report-table"><thead><tr>${r.group_summary.columns.map(c=>`<th class="${["money","number","percent"].includes(c.format)?"num":""}">${esc(c.label)}</th>`).join("")}</tr></thead><tbody>${r.group_summary.rows.map(row=>`<tr>${r.group_summary.columns.map(c=>`<td class="${["money","number","percent"].includes(c.format)?"num":""}">${esc(fmt(row[c.key],c.format))}</td>`).join("")}</tr>`).join("")}</tbody></table></div></div>`:""}
      ${r.charts?.length?`<div class="report-chart-grid">${r.charts.map(renderChart).join("")}</div>`:""}
      ${r.columns?.length?`<div class="report-table-wrap"><table class="report-table"><thead><tr>${r.columns.map(c=>`<th class="${["money","number","percent"].includes(c.format)?"num":""}">${esc(c.label)}</th>`).join("")}</tr></thead><tbody>${r.rows.map(row=>row.is_section?`<tr class="section"><td colspan="${r.columns.length}">${esc(row.section||row.account_name||row.description||"Section")}</td></tr>`:`<tr class="${row.is_total?"total":""}">${r.columns.map(c=>`<td class="${["money","number","percent"].includes(c.format)?"num":""}">${esc(fmt(row[c.key],c.format))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`:""}
      ${(r.notes||[]).map(n=>`<div class="report-note">${esc(n)}</div>`).join("")}
      <div class="report-foot"><span>${esc(r.appearance?.footer||`Confidential — ${r.business.business_name}`)}</span><span>Generated by ${esc(r.business.generated_by||"SMEGROW")} • ${date(r.generated_at)}</span></div>
    </div>`;
  }

  function bindPreviewActions(){
    document.querySelectorAll("[data-export]").forEach(b=>b.onclick=async()=>{if(!preview)return;const fmt=b.dataset.export;try{const config=preview.configuration;await postDownload(`/reports/export/${fmt.toLowerCase()}`,{configuration:config,template_id:activeTemplateId},`${safeFile(preview.title)}.${fmt==="XLSX"?"xlsx":fmt.toLowerCase()}`);flash(`${fmt} report generated.`)}catch(e){flash(e.message,"err")}});
    document.getElementById("printReport")?.addEventListener("click",()=>window.print());
    document.getElementById("saveTemplate")?.addEventListener("click",()=>{if(!preview)return;modal("Save Report Template",`<form id="saveReportForm"><div class="form-grid"><label>Template Name<input name="name" required value="${esc(preview.title)}"></label><label>Description<textarea name="description" rows="3" placeholder="When should this report be used?"></textarea></label><label><span>Share with permitted business users</span><select name="is_shared"><option value="false">Private</option><option value="true">Shared</option></select></label></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary">Save Template</button></div></form>`,"Report Template");document.getElementById("saveReportForm").onsubmit=saveTemplate});
  }

  async function saveTemplate(e){e.preventDefault();const f=Object.fromEntries(new FormData(e.target));try{const config=preview.configuration;await api("/reports/templates",{method:"POST",body:JSON.stringify({name:f.name,description:f.description||null,domain:preview.domain,configuration:config,is_shared:f.is_shared==="true"})});templates=await api("/reports/templates");closeModal();flash("Report template saved.")}catch(err){flash(err.message,"err")}}

  function renderStandard(){
    const body=document.getElementById("reportsBody"),byKey=Object.fromEntries(catalog.standard_reports.map(x=>[x.key,x]));
    body.innerHTML=`<div class="standard-groups">${Object.entries(standardGroups).map(([group,keys])=>{const items=keys.map(k=>byKey[k]).filter(Boolean);if(!items.length)return"";return `<section><div class="page-head"><div><span class="eyebrow">Accounting Reports</span><h2>${esc(group)}</h2></div></div><div class="report-card-grid">${items.map(x=>`<article class="report-card"><span class="report-badge">${esc(x.date_mode==="as_of"?"As-at Report":"Period Report")}</span><h3>${esc(x.label)}</h3><p>${esc(x.description)}</p><div class="actions"><button class="primary standard-open" data-key="${x.key}">Configure & Preview</button></div></article>`).join("")}</div></section>`}).join("")}</div>`;
    document.querySelectorAll(".standard-open").forEach(b=>b.onclick=()=>{const x=byKey[b.dataset.key];builder={mode:"standard",domain:x.domain==="accounting"?"sales":x.domain,reportKey:x.key,charts:[],config:null};preview=null;activeTemplateId=null;activeTab="builder";render()});
  }

  function renderSaved(){
    const body=document.getElementById("reportsBody");body.innerHTML=`<div class="card"><div class="section-head"><div><h3>Saved Report Templates</h3><p>Reusable report definitions. Shared templates are still permission-checked when generated.</p></div></div>${templates.length?templates.map(t=>`<div class="saved-card"><div><span class="report-badge">${esc(t.is_shared?"Shared":"Private")}</span><h4>${esc(t.name)}</h4><p>${esc(t.description||pretty(t.domain))}</p></div><div class="actions"><button class="primary run-template" data-id="${t.template_id}">Generate</button><button class="secondary edit-template" data-id="${t.template_id}">Edit</button><button class="secondary delete-template" data-id="${t.template_id}">Delete</button></div></div>`).join(""):`<div class="empty">No saved report templates yet.</div>`}</div>`;
    document.querySelectorAll(".run-template").forEach(b=>b.onclick=()=>runTemplate(Number(b.dataset.id)));document.querySelectorAll(".edit-template").forEach(b=>b.onclick=()=>editTemplate(Number(b.dataset.id)));document.querySelectorAll(".delete-template").forEach(b=>b.onclick=()=>deleteTemplate(Number(b.dataset.id)));
  }

  async function runTemplate(id){try{const t=templates.find(x=>x.template_id===id);preview=await api(`/reports/templates/${id}/run`,{method:"POST"});activeTemplateId=id;builder.mode=t.configuration.report_key?"standard":"custom";builder.reportKey=t.configuration.report_key||null;builder.domain=t.configuration.domain||"sales";builder.charts=t.configuration.charts||[];builder.config=t.configuration;activeTab="builder";render();flash("Saved report generated.")}catch(e){flash(e.message,"err")}}
  function editTemplate(id){const t=templates.find(x=>x.template_id===id);if(!t)return;modal("Edit Report Template",`<form id="editTemplateForm"><div class="form-grid"><label>Name<input name="name" required value="${esc(t.name)}"></label><label>Description<textarea name="description">${esc(t.description||"")}</textarea></label><label>Visibility<select name="is_shared"><option value="false" ${!t.is_shared?"selected":""}>Private</option><option value="true" ${t.is_shared?"selected":""}>Shared</option></select></label></div><div class="form-actions"><button class="secondary" type="button" onclick="SME.closeModal()">Cancel</button><button class="primary">Save</button></div></form>`,"Saved Report");document.getElementById("editTemplateForm").onsubmit=async e=>{e.preventDefault();const f=Object.fromEntries(new FormData(e.target));try{await api(`/reports/templates/${id}`,{method:"PATCH",body:JSON.stringify({name:f.name,description:f.description,is_shared:f.is_shared==="true"})});templates=await api("/reports/templates");closeModal();renderSaved();flash("Template updated.")}catch(err){flash(err.message,"err")}}}
  async function deleteTemplate(id){if(!confirm("Delete this saved report template? Report history will remain."))return;try{await api(`/reports/templates/${id}`,{method:"DELETE"});templates=await api("/reports/templates");renderSaved();flash("Template deleted.")}catch(e){flash(e.message,"err")}}

  function renderHistory(){
    const body=document.getElementById("reportsBody");body.innerHTML=`<div class="card"><div class="section-head"><div><h3>Report History</h3><p>Audit trail of generated previews and exports. Reports are regenerated from their configuration rather than storing duplicate files.</p></div><button class="secondary" id="refreshHistory">Refresh</button></div>${SME.table([{label:"Generated",key:"generated_at",render:r=>date(r.generated_at)},{label:"Generated By",key:"generated_by_name"},{label:"Report",key:"report_name"},{label:"Type",key:"report_key",render:r=>pretty(r.report_key)},{label:"Format",key:"export_format",render:r=>SME.status(r.export_format)},{label:"Rows",key:"row_count"},{label:"Status",key:"status",render:r=>SME.status(r.status)},{label:"",key:"",render:r=>`<button class="secondary rerun" data-id="${r.run_id}">Rebuild</button>`}],runs,"No reports have been generated yet.")}</div>`;
    document.getElementById("refreshHistory").onclick=async()=>{runs=await api("/reports/runs?limit=100");renderHistory()};document.querySelectorAll(".rerun").forEach(b=>b.onclick=()=>rerun(Number(b.dataset.id)));
  }
  async function rerun(id){const r=runs.find(x=>x.run_id===id);if(!r)return;try{preview=await api("/reports/generate",{method:"POST",body:JSON.stringify({configuration:r.configuration_snapshot,template_id:r.template_id})});builder.mode=r.configuration_snapshot.report_key?"standard":"custom";builder.reportKey=r.configuration_snapshot.report_key||null;builder.domain=r.configuration_snapshot.domain||"sales";builder.charts=r.configuration_snapshot.charts||[];builder.config=r.configuration_snapshot;activeTemplateId=r.template_id||null;activeTab="builder";render()}catch(e){flash(e.message,"err")}}

  document.addEventListener("DOMContentLoaded",()=>setTimeout(init,0));
  return {load:init};
})();
window.SMEPages=SMEReports;
