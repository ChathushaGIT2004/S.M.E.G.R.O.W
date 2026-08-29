
const SMEPages = (() => {
  const {api,download,assetUrl,flash,money,date,pretty,status,esc,query,modal,form,table,pageHead,kpis,state}=SME;
  const root=()=>document.getElementById("pageRoot");
  const today=()=>new Date().toISOString().slice(0,10);
  const monthStart=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-01`};
  const unwrapList=d=>Array.isArray(d)?d:(d?.items||[]);
  function btn(label,act,cls="secondary"){return `<button class="${cls}" data-do="${act}">${label}</button>`}
  function bind(){
    document.querySelectorAll("#pageRoot [data-do], #modal [data-do]").forEach(b=>b.onclick=e=>actions[b.dataset.do]?.(e,b));
  }
  function card(title,body,action=""){return `<article class="card"><div class="section-head"><div><h3>${title}</h3></div>${action}</div>${body}</article>`}
  function filters(extra=""){return `<div class="filters"><label class="search">Search<input id="search" placeholder="Search records"></label>${extra}<button class="secondary" data-do="reload">Apply</button></div>`}
  function simpleCrudCreate(title, fields, path, after=load){
    modal(title, form(fields,"Save"));
    document.getElementById("entityForm").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target),p={};for(const [k,v]of fd){if(v!=="")p[k]=["current_stock","reorder_level","expense_amount","purchase_cost","useful_life_years","principal_amount","interest_rate","term_months","amount","basic_pay","overtime_pay","attendance_pay","bonus_pay","commission_pay","deduction_pay","business_user_id"].includes(k)?Number(v):v}
      try{await api(path,{method:"POST",body:JSON.stringify(p)});SME.closeModal();flash(`${title} saved.`);await after()}catch(err){flash(err.message,"err")}
    }
  }
  const actions={reload:()=>load()};
  actions["open-entity"]=(e,b)=>{e?.stopPropagation?.();const kind=String(b.dataset.kind||"");const id=Number(b.dataset.id||0);if(!kind||!id){flash("Could not open this record.","err");return}return window.SMEAIInline?.openEntity?.(kind,id)};
  actions["navigate"]=(e,b)=>{e?.stopPropagation?.();const href=String(b.dataset.href||"");if(href)location.href=href};
  let inventoryStockOpener=null;
  async function openStockBatch(inventoryId){
    const id=Number(inventoryId);
    if(!id){flash("Invalid inventory item.","err");return}
    if(!inventoryStockOpener && state.page==="inventory"){
      // The Inventory page renders before its first API request necessarily finishes.
      // Re-load once so the stock opener is initialized instead of leaving a dead button.
      await load();
    }
    if(!inventoryStockOpener){flash("Inventory is still loading. Please try Add Stock again.","err");return}
    return inventoryStockOpener(id);
  }

  function ensureViewCss(){
    if(document.querySelector('link[data-view-modes]'))return;
    const l=document.createElement('link');
    l.rel='stylesheet';l.href='/assets/css/view-modes.css';l.dataset.viewModes='1';
    document.head.appendChild(l);
  }

  function multiView(hostId,key,rows,renderers,copy='Switch how you want to review these records.'){
    ensureViewCss();
    const host=document.getElementById(hostId);if(!host)return;
    const storageKey=`smegrow_view_${state.page}_${key}`;
    let mode=localStorage.getItem(storageKey)||'table';
    if(!renderers[mode])mode='table';

    host.innerHTML=`<div class="collection-view-shell">
      <div class="collection-toolbar">
        <div class="collection-toolbar-copy"><b>${rows.length.toLocaleString('en-LK')} records</b><small>${esc(copy)}</small></div>
        <div class="view-switcher" role="group" aria-label="Change view">
          <button type="button" data-view="table">▦ Table</button>
          <button type="button" data-view="cards">▦ Cards</button>
          <button type="button" data-view="compact">☷ Compact</button>
        </div>
      </div>
      <div data-view-body></div>
    </div>`;

    const draw=()=>{
      host.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===mode));
      const body=host.querySelector('[data-view-body]');
      body.innerHTML=rows.length?(renderers[mode]?.(rows)||renderers.table(rows)):`<div class="empty">No records found.</div>`;
      bind();
    };
    host.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{mode=b.dataset.view;localStorage.setItem(storageKey,mode);draw()});
    draw();
  }

  const entityName=(kind,id,label)=>`<button class="entity-link" type="button" data-do="open-entity" data-kind="${esc(kind)}" data-id="${Number(id)}">${esc(label||'View')}</button>`;
  const primaryImage=x=>{const imgs=Array.isArray(x?.images)?x.images:[];return imgs.find(i=>i?.is_primary)||imgs[0]||null};
  const productThumb=(x,cls="product-thumb")=>{const im=primaryImage(x);return im?.url?`<span class="${cls}"><img src="${esc(assetUrl(im.url))}" alt="${esc(im.alt||x.name||'Product')}"></span>`:`<span class="${cls} placeholder">${esc(String(x?.name||'P').slice(0,1).toUpperCase())}</span>`};
  const addDays=(iso,days)=>{const d=new Date(`${iso}T12:00:00`);d.setDate(d.getDate()+Number(days||0));return d.toISOString().slice(0,10)};

  function renderMetricSections(items){
    const groups=[];
    for(const item of (items||[])){
      const name=item.section||"Business Metrics";
      let group=groups.find(g=>g.name===name);
      if(!group){group={name,items:[]};groups.push(group)}
      group.items.push(item);
    }
    return groups.map(g=>`<section class="metric-section"><div class="metric-section-head"><h3>${esc(g.name)}</h3></div>${kpis(g.items)}</section>`).join("");
  }

  function moduleKpis(domain, fallback){
    return `<div id="${esc(domain)}Metrics" class="module-metrics">${renderMetricSections(fallback||[])}</div>`;
  }

  function metricValue(m){
    const n=Number(m?.value??0);
    if(m?.format==='money')return money(n);
    if(m?.format==='percent')return `${n.toLocaleString('en-LK',{maximumFractionDigits:2})}%`;
    if(m?.format==='days')return `${n.toLocaleString('en-LK',{maximumFractionDigits:1})} days`;
    if(m?.format==='number2')return n.toLocaleString('en-LK',{maximumFractionDigits:2});
    if(m?.format==='number')return n.toLocaleString('en-LK',{maximumFractionDigits:0});
    return esc(m?.value??'—');
  }

  async function loadModuleMetrics(domain){
    const host=document.getElementById(`${domain}Metrics`);if(!host)return;
    try{
      const d=await api(`/analytics/module-metrics/${domain}`),items=d?.metrics||[];
      if(!items.length)return;
      host.innerHTML=renderMetricSections(items.map(m=>({
        label:m.label,value:metricValue(m),note:m.note||'',tone:m.tone||'',tag:m.tag||'',section:m.section||''
      })));
    }catch(e){
      console.warn(`Module metrics unavailable for ${domain}:`,e?.message||e);
    }
  }
  const DASHBOARD_QUICK_ACTIONS=[
    {id:"sale",label:"New Sale",description:"Create an invoice or quotation",href:"/sales",permission:"SALES_DOCUMENTS_CREATE",icon:"▣"},
    {id:"expense",label:"Add Expense",description:"Record a business expense",href:"/expenses",permission:"EXPENSES_CREATE",icon:"↘"},
    {id:"stock",label:"Add Stock",description:"Receive or adjust inventory stock",href:"/inventory",permission:"STOCK_MOVEMENTS_CREATE",icon:"▦"},
    {id:"customer",label:"Add Customer",description:"Create a customer record",href:"/customers",permission:"CUSTOMERS_CREATE",icon:"◎"},
    {id:"supplier",label:"Add Supplier",description:"Create a supplier record",href:"/suppliers",permission:"SUPPLIERS_CREATE",icon:"⇄"},
    {id:"accounting",label:"Accounting",description:"Review journals and financial records",href:"/accounting",permission:"ACCOUNTING_READ",icon:"≋"},
    {id:"reports",label:"Reports",description:"Generate business and accounting reports",href:"/reports",permission:"REPORTS_READ",icon:"◫"},
    {id:"ai",label:"AI Insights",description:"Review saved business intelligence",href:"/ai",permission:"AI_INSIGHTS_READ",icon:"✦"}
  ];

  function dashboardHas(permission){
    if(!permission)return true;
    return window.SMEPermissions?.has?.(permission)===true;
  }

  function dashboardCanPage(page){
    return window.SMEPermissions?.canPage?.(page)!==false;
  }

  function renderDashboardQuickActions(){
    const host=document.getElementById("dashQuickActions");
    if(!host)return;
    const allowed=DASHBOARD_QUICK_ACTIONS.filter(action=>dashboardHas(action.permission));
    if(!allowed.length){
      host.innerHTML=`<div class="dashboard-empty-state"><b>No quick actions available</b><span>Your current role does not include create or management actions.</span></div>`;
      return;
    }
    host.innerHTML=allowed.map(action=>`<button type="button" class="quick dashboard-quick" data-href="${esc(action.href)}" title="${esc(action.description)}"><span class="dashboard-quick-icon">${esc(action.icon)}</span><b>${esc(action.label)}</b><small>${esc(action.description)}</small></button>`).join("");
    host.querySelectorAll("[data-href]").forEach(button=>{
      button.addEventListener("click",()=>{location.href=button.dataset.href;});
    });
  }

  function dashboardTrendArray(payload){
    if(Array.isArray(payload))return payload;
    if(Array.isArray(payload?.items))return payload.items;
    if(Array.isArray(payload?.points))return payload.points;
    if(Array.isArray(payload?.sales_trend))return payload.sales_trend;
    if(Array.isArray(payload?.trend))return payload.trend;
    if(Array.isArray(payload?.data))return payload.data;
    return [];
  }

  function dashboardTrendValue(item){
    if(typeof item==="number")return Number.isFinite(item)?item:0;
    const value=item?.revenue??item?.total_sales??item?.sales??item?.amount??item?.value??item?.gross_amount??item?.net_amount??0;
    const number=Number(value);
    return Number.isFinite(number)?number:0;
  }

  function dashboardTrendRawLabel(item,index){
    if(typeof item==="number")return `#${index+1}`;
    return item?.date??item?.day??item?.period??item?.month??item?.label??item?.bucket??`#${index+1}`;
  }

  function dashboardTrendLabel(value){
    const raw=String(value??"");
    if(!raw)return "";
    const dateValue=new Date(raw);
    if(!Number.isNaN(dateValue.getTime()) && /\d{4}[-/]\d{1,2}/.test(raw)){
      return dateValue.toLocaleDateString("en-LK",{month:"short",day:"numeric"});
    }
    return raw.length>10?raw.slice(0,10):raw;
  }

  function normalizeDashboardSalesTrend(payload){
    return dashboardTrendArray(payload)
      .map((item,index)=>({
        value:dashboardTrendValue(item),
        label:dashboardTrendLabel(dashboardTrendRawLabel(item,index))
      }))
      .filter(point=>Number.isFinite(point.value));
  }

  function renderDashboardSalesTrend(payload,hostId="dashChart"){
    const host=document.getElementById(hostId);
    if(!host)return;
    const points=normalizeDashboardSalesTrend(payload).slice(-12);
    if(!points.length){
      host.className="chart dashboard-chart dashboard-chart-empty";
      host.innerHTML=`<div class="dashboard-empty-state"><b>No sales data yet</b><span>Issued or paid sales for this business will appear here automatically.</span></div>`;
      return;
    }
    const max=Math.max(...points.map(point=>point.value),0);
    host.className="chart dashboard-chart";
    host.innerHTML=points.map(point=>{
      const height=max>0?Math.max(3,(point.value/max)*100):3;
      return `<div class="dashboard-chart-point"><div class="bar" style="height:${height}%" data-tip="${esc(point.label)} · ${esc(money(point.value))}"></div><small>${esc(point.label)}</small></div>`;
    }).join("");
  }

  function renderDashboardSalesUnavailable(message="Sales analytics are not available for your role."){
    const host=document.getElementById("dashChart");
    if(!host)return;
    host.className="chart dashboard-chart dashboard-chart-empty";
    host.innerHTML=`<div class="dashboard-empty-state"><b>Sales trend unavailable</b><span>${esc(message)}</span></div>`;
  }

  async function dashboard(){
    const canAnalytics=dashboardHas("ANALYTICS_READ");
    const canNotifications=dashboardHas("NOTIFICATIONS_READ");
    const alertsButton=canNotifications?`<button class="secondary" type="button" onclick="location.href='/notifications'">Open alerts</button>`:"";

    root().innerHTML=pageHead("Business Dashboard","A live view of the selected business using its own secured records and the actions available to your role.")+moduleKpis("dashboard",[
      {label:"Sales",value:"…",note:"All recorded sales",section:"Business Overview"},{label:"Gross Profit",value:"…",note:"All recorded invoice profit",section:"Business Overview"},{label:"Customers",value:"…",note:"Active customer base",section:"Business Overview"},{label:"Low Stock",value:"…",note:"Reorder attention",section:"Business Overview"},
      {label:"This Month Sales",value:"…",note:"Current month",section:"This Month"},{label:"Average Sale",value:"…",note:"This month",section:"This Month"},{label:"Sales Change",value:"…",note:"vs last month",section:"This Month"},{label:"This Month Gross Profit",value:"…",note:"Current month",section:"This Month"}
    ])+`<div class="grid k2" style="margin-top:14px"><article class="card"><div class="section-head"><div><h3>Sales Trend</h3><p>Actual sales history for the selected business</p></div><button class="secondary" type="button" ${canAnalytics?"":"hidden"} onclick="location.href='/analytics'">Open analytics</button></div><div id="dashChart" class="chart dashboard-chart"><div class="dashboard-chart-loading">Loading business sales…</div></div></article><article class="card"><div class="section-head"><div><h3>Attention Required</h3><p>Notifications and risks available to your role</p></div>${alertsButton}</div><div id="dashAlerts" class="metric-list"></div></article></div><div class="grid k2" style="margin-top:14px"><article class="card"><div class="section-head"><div><h3>Top Products</h3><p>Based on issued business sales</p></div></div><div id="dashProducts"></div></article><article class="card"><div class="section-head"><div><h3>Quick Actions</h3><p>Only actions permitted for your role are shown</p></div></div><div id="dashQuickActions" class="quick-grid"></div></article></div>`;

    renderDashboardQuickActions();

    if(!canAnalytics){
      renderDashboardSalesUnavailable();
      const products=document.getElementById("dashProducts");
      if(products)products.innerHTML=`<div class="dashboard-empty-state"><b>Product analytics unavailable</b><span>Your current role does not include analytics access.</span></div>`;
    }
    if(!canNotifications){
      const alerts=document.getElementById("dashAlerts");
      if(alerts)alerts.innerHTML=`<div><span>Notifications are not available for this role</span><b>—</b></div>`;
    }

    const requests=[
      canAnalytics?api("/analytics/overview"):Promise.resolve(null),
      canAnalytics?api("/analytics/sales-trend"):Promise.resolve(null),
      canAnalytics?api("/analytics/top-products?limit=6"):Promise.resolve(null),
      canAnalytics?api("/analytics/inventory-performance"):Promise.resolve(null),
      canNotifications?api("/notifications?unread_only=true"):Promise.resolve(null)
    ];

    const [ov,trend,top,inv,notes]=await Promise.allSettled(requests);

    if(canAnalytics){
      const o=ov.status==="fulfilled"?(ov.value||{}):{};
      const kpiValues=document.querySelectorAll("#dashboardMetrics .kpi strong");
      if(kpiValues[0])kpiValues[0].textContent=money(o.total_sales??o.sales??o.revenue??0);
      if(kpiValues[1])kpiValues[1].textContent=money(o.gross_profit??o.profit??0);
      if(kpiValues[2])kpiValues[2].textContent=String(o.total_customers??o.customer_count??0);
      if(kpiValues[3])kpiValues[3].textContent=String(inv.status==="fulfilled"?(inv.value?.low_stock_count??inv.value?.low_stock??0):0);

      if(trend.status==="fulfilled"){
        renderDashboardSalesTrend(trend.value);
      }else{
        renderDashboardSalesUnavailable(trend.reason?.message||"Sales trend could not be loaded from the business analytics service.");
      }

      const productsHost=document.getElementById("dashProducts");
      if(productsHost){
        if(top.status==="fulfilled"){
          const products=unwrapList(top.value);
          productsHost.innerHTML=table([
            {label:"Product",key:"name",render:r=>esc(r.product_name||r.name||"Item")},
            {label:"Sales",key:"revenue",cls:"money",render:r=>money(r.revenue??r.sales??r.total_sales??0)}
          ],products,"No sold products yet for this business.");
        }else{
          productsHost.innerHTML=`<div class="dashboard-empty-state"><b>Top products unavailable</b><span>${esc(top.reason?.message||"Unable to load product analytics.")}</span></div>`;
        }
      }
    }

    if(canNotifications){
      const alertsHost=document.getElementById("dashAlerts");
      if(alertsHost){
        if(notes.status==="fulfilled"){
          const ns=unwrapList(notes.value).slice(0,6);
          alertsHost.innerHTML=ns.length?ns.map(n=>`<div><span>${esc(n.title||n.notification_type||"Alert")}</span>${status(n.severity||"OPEN")}</div>`).join(""):`<div><span>No urgent notifications</span><b class="good">Clear</b></div>`;
        }else{
          alertsHost.innerHTML=`<div><span>${esc(notes.reason?.message||"Notifications could not be loaded")}</span><b>—</b></div>`;
        }
      }
    }
  }

async function business(){
  root().innerHTML=pageHead("Business Identity","Manage the business identity used across the workspace, invoices, quotations and email documents.")+
    `<div class="brand-settings-grid">
      <article class="card" id="bizIdentity"><div class="empty">Loading business profile…</div></article>
      <article class="card" id="invoiceSettings"><div class="empty">Loading invoicing settings…</div></article>
      <article class="card" id="paymentSettings"><div class="empty">Loading payment details…</div></article>
      <article class="card" id="bizList"><div class="empty">Loading workspaces…</div></article>
    </div>`;
  try{
    const [b,list]=await Promise.all([api("/business/current"),api("/business")]);
    const logo=b.logo_url?`<img src="${esc(assetUrl(b.logo_url))}" alt="${esc(b.name)} logo">`:`<span>${esc(String(b.name||'B').charAt(0))}</span>`;
    document.getElementById("bizIdentity").innerHTML=`<div class="section-head"><div><span class="eyebrow">Business Identity</span><h3>Profile & Logo</h3></div><button class="secondary" id="editBizProfile">Edit Profile</button></div>
      <div class="business-brand-profile"><div class="business-logo-preview">${logo}</div><div><h2>${esc(b.name)}</h2><p>${esc(b.legal_name||b.industry||'Business workspace')}</p><div class="actions"><button class="primary small" id="uploadBizLogo">Upload Logo</button>${b.logo_url?`<button class="secondary small" id="removeBizLogo">Remove</button>`:''}<input id="bizLogoFile" type="file" accept="image/png,image/jpeg,image/webp" hidden></div></div></div>
      <div class="metric-list business-profile-list"><div><span>Registration</span><b>${esc(b.registration_no||'—')}</b></div><div><span>Tax / TIN</span><b>${esc(b.tax_id||'—')}</b></div><div><span>Industry</span><b>${esc(b.industry||'—')}</b></div><div><span>Currency</span><b>${esc(b.currency||'LKR')}</b></div><div><span>Phone</span><b>${esc(b.contact_number||'—')}</b></div><div><span>Email</span><b>${esc(b.email||'—')}</b></div><div><span>Address</span><b>${esc(b.address||'—')}</b></div></div>`;

    const inv={invoice_prefix:'INV',quotation_prefix:'QUO',default_due_days:7,default_payment_terms:'Payment due within 7 days.',default_notes:'Thank you for your business.',invoice_footer:'Powered by SMEGROW',show_logo:true,show_registration_number:true,show_tax_id:true,show_bank_details:true,show_product_images:true,template:'MODERN',...(b.invoice_settings||{})};
    const brand={accent_color:'#2468AA',invoice_style:'MODERN',...(b.branding||{})};
    document.getElementById("invoiceSettings").innerHTML=`<div class="section-head"><div><span class="eyebrow">Documents</span><h3>Invoicing & Quotations</h3></div></div>
      <form id="invoiceSettingsForm"><div class="form-grid">
        <label>Invoice Prefix<input name="invoice_prefix" value="${esc(inv.invoice_prefix)}"></label><label>Quotation Prefix<input name="quotation_prefix" value="${esc(inv.quotation_prefix)}"></label>
        <label>Default Due Days<input name="default_due_days" type="number" min="0" value="${Number(inv.default_due_days||7)}"></label><label>Accent Color<input name="accent_color" type="color" value="${esc(brand.accent_color||'#2468AA')}"></label>
        <label class="span2">Payment Terms<textarea name="default_payment_terms" rows="2">${esc(inv.default_payment_terms||'')}</textarea></label>
        <label class="span2">Default Note<textarea name="default_notes" rows="2">${esc(inv.default_notes||'')}</textarea></label>
        <label class="span2">Invoice Footer<input name="invoice_footer" value="${esc(inv.invoice_footer||'')}"></label>
      </div><div class="check-grid">
        ${[['show_logo','Show business logo'],['show_registration_number','Show registration number'],['show_tax_id','Show tax/TIN'],['show_bank_details','Show bank details'],['show_product_images','Show product images']].map(([k,l])=>`<label class="check-card"><input type="checkbox" name="${k}" ${inv[k]?'checked':''}><span>${l}</span></label>`).join('')}
      </div><div class="form-actions"><button class="primary" type="submit">Save Invoicing Settings</button></div></form>`;

    const bank=b.bank_details||{};
    document.getElementById("paymentSettings").innerHTML=`<div class="section-head"><div><span class="eyebrow">Payments</span><h3>Bank Details</h3></div></div><form id="bankSettingsForm"><div class="form-grid"><label>Bank<input name="bank_name" value="${esc(bank.bank_name||'')}"></label><label>Branch<input name="branch" value="${esc(bank.branch||'')}"></label><label>Account Name<input name="account_name" value="${esc(bank.account_name||'')}"></label><label>Account Number<input name="account_number" value="${esc(bank.account_number||'')}"></label></div><div class="form-actions"><button class="primary" type="submit">Save Payment Details</button></div></form>`;

    document.getElementById("bizList").innerHTML=`<div class="section-head"><div><span class="eyebrow">Workspaces</span><h3>Your Businesses</h3></div></div>${table([{label:'Business',key:'name',render:x=>`<div class="table-entity">${x.logo_url?`<img src="${esc(assetUrl(x.logo_url))}" alt="">`:`<span>${esc(String(x.name||'B').charAt(0))}</span>`}<b>${esc(x.name)}</b></div>`},{label:'Industry',key:'industry'},{label:'Status',key:'status',render:x=>status(x.status)}],unwrapList(list))}`;

    document.getElementById('uploadBizLogo').onclick=()=>document.getElementById('bizLogoFile').click();
    document.getElementById('bizLogoFile').onchange=async e=>{const file=e.target.files?.[0];if(!file)return;const fd=new FormData();fd.append('file',file);try{await api('/business/current/logo',{method:'POST',body:fd});flash('Business logo updated.');load()}catch(err){flash(err.message,'err')}};
    document.getElementById('removeBizLogo')?.addEventListener('click',async()=>{try{await api('/business/current/logo',{method:'DELETE'});flash('Business logo removed.');load()}catch(err){flash(err.message,'err')}});
    document.getElementById('editBizProfile').onclick=()=>{modal('Edit Business Profile',form([{name:'name',label:'Business Name',value:b.name,required:true},{name:'legal_name',label:'Legal Name',value:b.legal_name},{name:'registration_no',label:'Registration No.',value:b.registration_no},{name:'tax_id',label:'Tax / TIN',value:b.tax_id},{name:'industry',label:'Industry',value:b.industry},{name:'currency',label:'Currency',value:b.currency||'LKR'},{name:'contact_number',label:'Contact Number',value:b.contact_number},{name:'email',label:'Email',type:'email',value:b.email},{name:'website',label:'Website',value:b.website},{name:'address',label:'Address',type:'textarea',span:true,value:b.address}],'Update'));document.getElementById('entityForm').onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const text=k=>String(fd.get(k)||'').trim();const email=text('email');const payload={name:text('name'),legal_name:text('legal_name')||null,registration_no:text('registration_no')||null,tax_id:text('tax_id')||null,industry:text('industry')||null,currency:(text('currency')||'LKR').toUpperCase(),contact_number:text('contact_number')||null,email:email||null,website:text('website')||null,address:text('address')||null};if(!payload.name){flash('Business name is required.','err');return}try{await api('/business/current',{method:'PATCH',body:JSON.stringify(payload)});SME.closeModal();flash('Business profile updated.');load()}catch(err){flash(err.message,'err')}}};
    document.getElementById('invoiceSettingsForm').onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target),settings={...inv};['invoice_prefix','quotation_prefix','default_payment_terms','default_notes','invoice_footer'].forEach(k=>settings[k]=String(fd.get(k)||''));settings.default_due_days=Number(fd.get('default_due_days')||0);['show_logo','show_registration_number','show_tax_id','show_bank_details','show_product_images'].forEach(k=>settings[k]=fd.has(k));try{await api('/business/current',{method:'PATCH',body:JSON.stringify({invoice_settings:settings,branding:{...brand,accent_color:String(fd.get('accent_color')||'#2468AA')}})});flash('Invoicing settings saved.');load()}catch(err){flash(err.message,'err')}};
    document.getElementById('bankSettingsForm').onsubmit=async e=>{e.preventDefault();const bank=Object.fromEntries(new FormData(e.target));try{await api('/business/current',{method:'PATCH',body:JSON.stringify({bank_details:bank})});flash('Payment details saved.');load()}catch(err){flash(err.message,'err')}};
  }catch(e){flash(e.message,'err')}
}

  async function customers(){
    root().innerHTML=pageHead("Customers & CRM","Customer records plus live purchase, payment, RFM, loyalty and risk intelligence.",btn("+ Customer","customer-new","primary"))+
      moduleKpis("customers",[
      {label:"Customers",value:"…",note:"Total",section:"Customer Overview"},{label:"Repeat Rate",value:"…",note:"Returning customers",section:"Customer Overview"},{label:"Outstanding",value:"…",note:"Customer receivables",section:"Customer Overview"},{label:"Average Rating",value:"…",note:"Feedback",section:"Customer Overview"},
      {label:"Active This Month",value:"…",note:"With invoice activity",section:"This Month Activity"},{label:"New This Month",value:"…",note:"Customer growth",section:"This Month Activity"},{label:"Avg Customer Spend",value:"…",note:"This month",section:"This Month Activity"},{label:"Customer Sales",value:"…",note:"Known-customer sales",section:"This Month Activity"}
    ])+
      `<div class="grid k2" style="margin-top:14px"><article class="card"><div class="section-head"><div><h3>Customer Directory</h3><p>Click a customer to open the full customer view.</p></div></div>${filters()}<div id="customerTable"></div></article><article class="card"><div class="section-head"><div><h3>CRM Segments</h3><p>Calculated from live behavior</p></div></div><div id="segments" class="metric-list"></div></article></div>`;
    actions["customer-new"]=()=>simpleCrudCreate("Create Customer",[{name:"customer_name",label:"Customer Name",required:true},{name:"contact_number",label:"Contact Number"},{name:"email",label:"Email",type:"email"},{name:"address",label:"Address",type:"textarea",span:true}],"/customers");
    bind();
    try{
      const [list,crm]=await Promise.allSettled([api("/customers?limit=100"),api("/customers/crm/overview")]);
      const rows=unwrapList(list.value),o=crm.value||{};
      multiView("customerTable","customers",rows,{
        table:r=>table([{label:"Customer",key:"customer_name",render:x=>entityName("customer",x.customer_id,x.customer_name)},{label:"Contact",key:"contact_number"},{label:"Email",key:"email"},{label:"Status",key:"status",render:x=>status(x.status)}],r),
        cards:r=>`<div class="entity-card-grid">${r.map(x=>`<article class="entity-card clickable" onclick="SMEAIInline.openEntity('customer',${x.customer_id})"><div class="entity-card-head"><div class="entity-card-title"><h4>${esc(x.customer_name||'Customer')}</h4><p>${esc(x.email||x.contact_number||'Customer record')}</p></div>${status(x.status)}</div><div class="entity-card-metrics"><div class="entity-card-metric"><span>Phone</span><b>${esc(x.contact_number||'—')}</b></div><div class="entity-card-metric"><span>Email</span><b>${esc(x.email||'—')}</b></div></div><div class="entity-card-foot"><small>Open customer profile</small><b>→</b></div></article>`).join('')}</div>`,
        compact:r=>`<div class="compact-list">${r.map(x=>`<div class="compact-row clickable" onclick="SMEAIInline.openEntity('customer',${x.customer_id})"><div class="compact-primary"><b>${esc(x.customer_name||'Customer')}</b><small>${esc(x.email||'No email')}</small></div><div class="compact-cell"><small>Phone</small><b>${esc(x.contact_number||'—')}</b></div><div class="compact-cell"><small>Status</small><b>${esc(pretty(x.status||'ACTIVE'))}</b></div><b>→</b></div>`).join('')}</div>`
      });
      const ks=document.querySelectorAll(".kpi strong");
      ks[0].textContent=o.total_customers??rows.length;ks[1].textContent=`${Number(o.repeat_customer_rate||0).toFixed(1)}%`;ks[2].textContent=money(o.total_outstanding||0);ks[3].textContent=Number(o.average_rating||0).toFixed(2);
      document.getElementById("segments").innerHTML=Object.entries(o.segments||{VIP:0,LOYAL:0,ACTIVE:0,AT_RISK:0,INACTIVE:0,CREDIT_RISK:0}).map(([k,v])=>`<div><span>${pretty(k)}</span><b>${v}</b></div>`).join("");
    }catch(e){flash(e.message,"err")}
  }

  async function suppliers(){
    root().innerHTML=pageHead("Suppliers","Maintain supplier contacts, purchase orders and delivery history. Delivery guidance stays beside the records you are reviewing.",btn("+ Supplier","supplier-new","primary")+btn("+ Purchase Order","po-new","secondary"))+
      moduleKpis("suppliers",[{label:"Active Suppliers",value:"…",note:"Current supplier base"},{label:"This Month Purchases",value:"…",note:"Purchase orders"},{label:"Average PO",value:"…",note:"This month"},{label:"Open Orders",value:"…",note:"Awaiting completion"}])+
      `<div class="grid k2" style="margin-top:14px">${card("Supplier Directory",`<div id="supplierTable"></div>`)}${card("Purchase Orders",`<div id="purchaseOrderTable"></div>`)}</div>`;
    let supplierRows=[],inventoryRows=[];
    actions["supplier-new"]=()=>simpleCrudCreate("Create Supplier",[{name:"supplier_name",label:"Supplier Name",required:true},{name:"category",label:"Category"},{name:"contact_person",label:"Contact Person"},{name:"contact_number",label:"Contact Number"},{name:"email",label:"Email",type:"email"},{name:"address",label:"Address",type:"textarea",span:true}],"/suppliers");
    actions["po-new"]=async()=>{
      if(!supplierRows.length||!inventoryRows.length){flash("Create at least one supplier and one inventory item first.","err");return}
      modal("Create Supplier Purchase Order",`<div class="note">Actual delivery dates improve future supplier delivery suggestions.</div><br><form id="poForm"><div class="form-grid"><label>Supplier<select name="supplier_id" required>${supplierRows.map(x=>`<option value="${x.supplier_id}">${esc(x.supplier_name)}</option>`).join("")}</select></label><label>Order Date<input name="order_date" type="date" value="${today()}" required></label><label>Expected Delivery<input name="expected_delivery_date" type="date"></label><label>Inventory Item<select name="inventory_id" required>${inventoryRows.filter(x=>x.inventory_type!=="SERVICE").map(x=>`<option value="${x.inventory_id}">${esc(x.name)}</option>`).join("")}</select></label><label>Quantity<input name="ordered_quantity" type="number" min="1" value="1" required></label><label>Unit Cost<input name="unit_cost" type="number" min="0" step=".01" required></label><label class="span2">Notes<textarea name="notes" rows="2"></textarea></label></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary" type="submit">Create Order</button></div></form>`);
      document.getElementById("poForm").onsubmit=async e=>{e.preventDefault();const f=Object.fromEntries(new FormData(e.target));const payload={supplier_id:Number(f.supplier_id),order_date:f.order_date,expected_delivery_date:f.expected_delivery_date||null,notes:f.notes||null,lines:[{inventory_id:Number(f.inventory_id),ordered_quantity:Number(f.ordered_quantity),unit_cost:Number(f.unit_cost)}]};try{await api("/purchase-orders",{method:"POST",body:JSON.stringify(payload)});SME.closeModal();flash("Purchase order created. Record the actual receipt date when stock arrives.");load()}catch(err){flash(err.message,"err")}};
    };
    actions["po-receive"]=async(e,b)=>{try{await api(`/purchase-orders/${b.dataset.id}/receive`,{method:"POST",body:JSON.stringify({actual_delivery_date:today(),mark_complete:true})});flash("Purchase order received; inventory and supplier delivery history updated.");load()}catch(err){flash(err.message,"err")}};
    bind();
    try{
      const [sd,id,pd]=await Promise.all([api("/suppliers?limit=100"),api("/inventories?limit=200"),api("/purchase-orders?limit=100")]);
      supplierRows=unwrapList(sd);inventoryRows=unwrapList(id);const poRows=unwrapList(pd);
      const supplierMap=Object.fromEntries(supplierRows.map(x=>[x.supplier_id,x.supplier_name]));
      multiView("supplierTable","suppliers",supplierRows,{
        table:r=>table([{label:"Supplier",key:"supplier_name",render:x=>entityName("supplier",x.supplier_id,x.supplier_name)},{label:"Category",key:"category"},{label:"Contact",key:"contact_person"},{label:"Phone",key:"contact_number"},{label:"Status",key:"status",render:x=>status(x.status)}],r),
        cards:r=>`<div class="entity-card-grid">${r.map(x=>`<article class="entity-card clickable" onclick="SMEAIInline.openEntity('supplier',${x.supplier_id})"><div class="entity-card-head"><div class="entity-card-title"><h4>${esc(x.supplier_name||'Supplier')}</h4><p>${esc(x.category||'General supplier')}</p></div>${status(x.status)}</div><div class="entity-card-metrics"><div class="entity-card-metric"><span>Contact</span><b>${esc(x.contact_person||'—')}</b></div><div class="entity-card-metric"><span>Phone</span><b>${esc(x.contact_number||'—')}</b></div></div><div class="entity-card-foot"><small>Open supplier view</small><b>→</b></div></article>`).join('')}</div>`,
        compact:r=>`<div class="compact-list">${r.map(x=>`<div class="compact-row clickable" onclick="SMEAIInline.openEntity('supplier',${x.supplier_id})"><div class="compact-primary"><b>${esc(x.supplier_name||'Supplier')}</b><small>${esc(x.category||'General')}</small></div><div class="compact-cell"><small>Contact</small><b>${esc(x.contact_person||'—')}</b></div><div class="compact-cell"><small>Phone</small><b>${esc(x.contact_number||'—')}</b></div><div class="compact-cell"><small>Status</small><b>${esc(pretty(x.status||'ACTIVE'))}</b></div><b>→</b></div>`).join('')}</div>`
      });
      document.getElementById("purchaseOrderTable").innerHTML=table([{label:"PO",key:"purchase_order_id",render:r=>`#${r.purchase_order_id}`},{label:"Supplier",key:"supplier_id",render:r=>esc(supplierMap[r.supplier_id]||`Supplier ${r.supplier_id}`)},{label:"Ordered",key:"order_date",render:r=>date(r.order_date)},{label:"Expected",key:"expected_delivery_date",render:r=>r.expected_delivery_date?date(r.expected_delivery_date):"—"},{label:"Actual",key:"actual_delivery_date",render:r=>r.actual_delivery_date?date(r.actual_delivery_date):"—"},{label:"Total",key:"total_amount",render:r=>money(r.total_amount)},{label:"Status",key:"status",render:r=>status(r.status)},{label:"",key:"",render:r=>!["RECEIVED","CANCELLED"].includes(r.status)?`<button class="secondary" data-do="po-receive" data-id="${r.purchase_order_id}">Receive</button>`:""}],poRows);
      bind();
    }catch(e){flash(e.message,"err")}
  }

  async function inventory(){
    root().innerHTML=pageHead("Inventory Items","Each product or material appears once. Open an item to review its stock batches, batch prices, costs and planning details.",btn("+ Inventory Item","inventory-new","primary"))+
      moduleKpis("inventory",[
      {label:"Items",value:"…",note:"Total inventory",section:"Inventory Overview"},{label:"AI Reorder Alerts",value:"…",note:"Needs replenishment",tag:"AI",section:"Inventory Overview"},{label:"Stock Units",value:"…",note:"Physical stock",section:"Inventory Overview"},{label:"Suggested Order",value:"…",note:"Latest planning quantity",tag:"AI",section:"Inventory Overview"},
      {label:"Stock Value",value:"…",note:"Current cost value",section:"Planning & Value"},{label:"Demand / Day",value:"…",note:"Latest planning",tag:"AI",section:"Planning & Value"},{label:"Need Reorder",value:"…",note:"Dynamic attention",tag:"AI",section:"Planning & Value"},{label:"Avg Stock Cover",value:"…",note:"Latest planning",tag:"AI",section:"Planning & Value"}
    ])+
      card("Inventory Items",`<div class="inventory-filter-panel">
        <div class="inventory-filter-grid">
          <label class="search inventory-filter-search"><span>Search</span><input id="inventorySearch" placeholder="Name, SKU or description"></label>
          <label><span>Type</span><select id="inventoryTypeFilter"><option value="">All types</option><option value="PRODUCT">Product</option><option value="RAW_MATERIAL">Raw material</option><option value="SERVICE">Service</option></select></label>
          <label><span>Status</span><select id="inventoryStatusFilter"><option value="">All statuses</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option><option value="ARCHIVED">Archived</option></select></label>
          <label><span>Stock level</span><select id="inventoryStockFilter"><option value="">All stock levels</option><option value="IN_STOCK">In stock</option><option value="LOW_STOCK">Low stock</option><option value="OUT_OF_STOCK">Out of stock</option></select></label>
          <label><span>Movement</span><select id="inventoryMovementFilter"><option value="">All movement</option><option value="FAST_MOVING">Fast moving</option><option value="NORMAL">Normal</option><option value="SLOW_MOVING">Slow moving</option><option value="DEAD_STOCK">Dead stock</option></select></label>
          <label><span>Pricing</span><select id="inventoryPricingFilter"><option value="">All pricing</option><option value="RETAIL_WHOLESALE">Retail + wholesale</option><option value="RETAIL_ONLY">Retail only</option><option value="NO_PRICE">No current price</option></select></label>
          <label><span>Planning</span><select id="inventoryAttentionFilter"><option value="">All planning</option><option value="NEEDS_ATTENTION">Needs attention</option><option value="NORMAL">No attention needed</option><option value="NO_AI">No AI planning yet</option></select></label>
        </div>
        <div class="inventory-filter-actions"><span id="inventoryFilterCount" class="muted">0 items</span><button type="button" class="secondary" id="inventoryFilterClear">Clear Filters</button></div>
      </div><div id="inventoryTable"></div>`);
    actions["inventory-new"]=()=>{
      root().innerHTML=pageHead(
        "New Inventory Item",
        "Create the item first. Physical products and raw materials continue directly to a full-page Initial Stock step.",
        `<button type="button" class="secondary" id="inventoryCreateBack">← Back to Inventory</button>`
      )+`
        <main class="inventory-editor-page">
          <div class="inventory-create-steps inventory-create-steps-page" aria-label="Inventory setup steps">
            <div class="inventory-create-step active"><span>1</span><div><b>Item Details</b><small>Create the product, raw material or service.</small></div></div>
            <div class="inventory-create-step"><span>2</span><div><b>Initial Stock & Price</b><small>Physical items continue here after creation.</small></div></div>
          </div>

          <section class="inventory-editor-card">
            <div class="inventory-editor-heading">
              <div><span class="eyebrow">Step 1</span><h3>Item information</h3><p>Keep the master item simple. Stock quantities and batch prices are recorded separately as stock movements.</p></div>
              <span class="inventory-editor-badge">No stock is created yet</span>
            </div>

            <form id="inventoryCreateForm" class="inventory-full-form">
              <fieldset class="inventory-type-fieldset">
                <legend>What are you creating?</legend>
                <div class="inventory-type-options">
                  <label class="inventory-type-option">
                    <input type="radio" name="inventory_type" value="PRODUCT" checked>
                    <span><b>Product</b><small>Something you sell and keep in stock.</small></span>
                  </label>
                  <label class="inventory-type-option">
                    <input type="radio" name="inventory_type" value="RAW_MATERIAL">
                    <span><b>Raw Material</b><small>Material used for production or processing.</small></span>
                  </label>
                  <label class="inventory-type-option">
                    <input type="radio" name="inventory_type" value="SERVICE">
                    <span><b>Service</b><small>No physical stock. Creation finishes after this page.</small></span>
                  </label>
                </div>
              </fieldset>

              <div class="inventory-form-section">
                <div class="inventory-form-section-head"><div><h4>Basic details</h4><p>Use a clear business-facing name and optional SKU.</p></div></div>
                <div class="form-grid inventory-clean-grid">
                  <label class="span2">Item Name<input name="name" type="text" required placeholder="e.g. Chilli Powder 1kg"></label>
                  <label>SKU / Serial<input name="serial_number" type="text" placeholder="Optional"></label>
                  <label>Base Reorder Level<input name="reorder_level" type="number" min="0" step="1" value="0"></label>
                  <label class="span2">Description<textarea name="description" rows="4" placeholder="Optional notes about this item"></textarea></label>
                </div>
              </div>

              <div class="inventory-page-actions">
                <button type="button" class="secondary" id="inventoryCreateCancel">Cancel</button>
                <button type="submit" class="primary" id="inventoryCreateSubmit">Create Item & Add Initial Stock</button>
              </div>
            </form>
          </section>
        </main>`;

      const createForm=document.getElementById("inventoryCreateForm");
      const createSubmit=document.getElementById("inventoryCreateSubmit");
      const back=()=>load();
      document.getElementById("inventoryCreateBack")?.addEventListener("click",back);
      document.getElementById("inventoryCreateCancel")?.addEventListener("click",back);

      const syncCreateButton=()=>{
        const type=String(new FormData(createForm).get("inventory_type")||"").toUpperCase();
        createSubmit.textContent=type==="SERVICE"?"Create Service Item":"Create Item & Add Initial Stock";
        document.querySelectorAll(".inventory-type-option").forEach(label=>{
          const input=label.querySelector('input[name="inventory_type"]');
          label.classList.toggle("selected",!!input?.checked);
        });
      };
      createForm.querySelectorAll('input[name="inventory_type"]').forEach(input=>input.addEventListener("change",syncCreateButton));
      syncCreateButton();

      createForm.addEventListener("submit",async e=>{
        e.preventDefault();
        if(!createForm.reportValidity())return;
        const f=Object.fromEntries(new FormData(createForm));
        f.current_stock=0;
        f.reorder_level=Number(f.reorder_level||0);
        const isPhysical=String(f.inventory_type||"").toUpperCase()!=="SERVICE";
        createSubmit.disabled=true;
        createSubmit.textContent=isPhysical?"Creating item…":"Creating service…";
        try{
          const created=await api("/inventories",{method:"POST",body:JSON.stringify(f)});
          const createdId=Number(created?.inventory_id||0);
          if(!isPhysical){
            flash("Service item created successfully.");
            await load();
            return;
          }
          if(!createdId){
            flash("Item created, but SMEGROW could not open the initial-stock page automatically.","err");
            await load();
            return;
          }
          flash("Item created. Step 2: add its initial stock.");
          await openStockBatch(createdId);
        }catch(err){
          createSubmit.disabled=false;
          syncCreateButton();
          flash(err.message,"err");
        }
      });
    };
    bind();
    try{
      const d=await api("/inventories?limit=200"),rows=unwrapList(d);

      inventoryStockOpener=async inventoryId=>{
        let product=rows.find(x=>Number(x.inventory_id)===Number(inventoryId));
        // A newly-created item is not present in the inventory list captured when
        // this page first loaded. Fetch it directly so Step 2 can open immediately.
        if(!product){
          try{product=await api(`/inventories/${Number(inventoryId)}`)}catch{}
        }
        if(!product){flash("Inventory item not found.","err");return}
        if(String(product.inventory_type||"").toUpperCase()==="SERVICE"){flash("Stock costing is only available for physical inventory items.","err");return}

        let suppliers=[];try{suppliers=unwrapList(await api("/suppliers?limit=200"))}catch{}
        const currentPrice=Number(product.current_price?.selling_price||0);
        const currentWholesalePrice=Number(product.current_price?.wholesale_price||0);
        const currentCost=Number(product.current_price?.cost_price||0);
        const currentStock=Number(product.current_stock||0);
        const costFields=[
          ["purchase_or_material_cost","Purchase / Raw Material","Purchase price or raw materials used for this batch"],
          ["labour_cost","Labour","Direct labour used to prepare or receive this batch"],
          ["utilities_cost","Utilities","Electricity, gas, water or utilities allocated to this batch"],
          ["transport_cost","Transport","Delivery, fuel, freight or collection cost"],
          ["packaging_cost","Packaging","Bags, labels, boxes, bottles and other packaging"],
          ["machine_or_production_cost","Machine / Production","Machine running, processing or production cost"],
          ["storage_cost","Storage","Warehousing or storage allocated to this batch"],
          ["wastage_cost","Wastage / Loss","Damaged stock, production loss or unusable quantity cost"],
          ["tax_or_duty_cost","Tax / Duty","Import duty, non-recoverable tax or similar direct charge"],
          ["other_cost","Other Cost","Any other direct cost not listed above"]
        ];

        root().innerHTML=pageHead(
          `Add Stock · ${esc(product.name)}`,
          "Record this incoming batch, its real costs, retail price and optional wholesale price. Smart pricing is optional.",
          `<button type="button" class="secondary" id="stockBatchBack">← Back to Inventory</button>`
        )+`
          <main class="inventory-editor-page inventory-stock-editor">
            <div class="inventory-create-steps inventory-create-steps-page" aria-label="Inventory setup steps">
              <div class="inventory-create-step"><span>1</span><div><b>Item Details</b><small>${esc(product.name)}</small></div></div>
              <div class="inventory-create-step active"><span>2</span><div><b>Stock & Batch Price</b><small>Save this batch as an IN stock movement.</small></div></div>
            </div>

            <form id="smartStockForm" class="smart-price-form inventory-stock-full-form">
              <div class="smart-price-intro inventory-stock-intro">
                <div><span class="eyebrow">Stock movement</span><h3>${esc(product.name)}</h3><p>Each incoming batch keeps its own quantity, detailed costs, retail price and wholesale price. The Smart Price Calculator is optional and stays out of the way unless you enable it.</p></div>
                <div class="smart-price-current"><span>Current Item</span><b>${Number(product.current_stock||0).toLocaleString('en-LK')} units</b><small>${currentPrice>0?`Retail ${money(currentPrice)}`:'Retail not set'}${currentWholesalePrice>0?` · Wholesale ${money(currentWholesalePrice)}`:''}</small></div>
              </div>

              <div class="inventory-stock-layout">
                <section class="inventory-editor-card smart-stock-entry">
                  <div class="inventory-editor-heading"><div><span class="eyebrow">Stock details</span><h3>Incoming batch</h3><p>Enter the quantity, supplier and all real costs for this batch.</p></div><span class="inventory-editor-badge">Saved in Stock Movements</span></div>
                  <div class="form-grid smart-stock-basics inventory-clean-grid">
                    <label>Quantity Added<input name="quantity" type="number" min="1" step="1" value="1" required></label>
                    <label>Movement Date<input name="movement_date" type="date" value="${today()}" required></label>
                    <label class="span2">Supplier<select name="supplier_id"><option value="">No supplier / internal production</option>${suppliers.map(x=>`<option value="${x.supplier_id}">${esc(x.supplier_name)}</option>`).join('')}</select></label>
                  </div>

                  <div class="smart-cost-head"><div><span class="eyebrow">Full batch cost</span><h4>Detailed Costs</h4><p>Enter totals for the whole batch. SMEGROW derives the real cost per unit automatically.</p></div><div><span>Total Entered Cost</span><b id="smartCostTotal">${money(0)}</b></div></div>
                  <div class="smart-cost-grid">${costFields.map(([name,label,help])=>`<label class="smart-cost-field"><span>${label}</span><input name="${name}" type="number" min="0" step="0.01" value="0"><small>${help}</small></label>`).join('')}</div>
                  <label class="smart-notes">Notes<textarea name="remarks" rows="3" placeholder="Optional notes about this stock batch"></textarea></label>
                </section>

                <aside class="inventory-editor-card stock-price-entry-card">
                  <div class="inventory-editor-heading compact"><div><span class="eyebrow">Batch prices</span><h3>Retail & Wholesale</h3><p>Retail is required. Wholesale is optional for products that are sold in bulk.</p></div></div>

                  <div class="batch-price-grid">
                    <label class="smart-batch-price"><span>Retail Price</span><div class="smart-money-input"><span>Rs.</span><input name="selling_price" type="number" min="0.01" step="0.01" value="${currentPrice>0?currentPrice:''}" placeholder="0.00" required></div><small>The normal customer/unit selling price for this stock batch.</small></label>
                    <label class="smart-batch-price"><span>Wholesale Price <em>Optional</em></span><div class="smart-money-input"><span>Rs.</span><input name="wholesale_price" type="number" min="0.01" step="0.01" value="${currentWholesalePrice>0?currentWholesalePrice:''}" placeholder="0.00"></div><small>Use for bulk/wholesale sales. Leave empty if this item is retail-only.</small></label>
                  </div>

                  <div class="stock-basic-summary" aria-label="Current batch summary">
                    <div><span>Batch Cost</span><b id="basicBatchTotal">${money(0)}</b></div>
                    <div><span>Cost / Unit</span><b id="basicUnitCost">${money(0)}</b></div>
                    <div><span>Retail Profit / Unit</span><b id="basicProfitUnit">${money(0)}</b></div>
                    <div><span>Wholesale Profit / Unit</span><b id="basicWholesaleProfitUnit">—</b></div>
                  </div>

                  <label class="check-card smart-current-price-check"><input type="checkbox" name="apply_current_price" ${currentPrice>0?'':'checked'}><span><b>Also make these the product's current prices</b><small>The batch prices are always saved. This option updates the active retail/wholesale product prices and keeps the previous values in price history.</small></span></label>

                  <label class="smart-calculator-toggle check-card"><input type="checkbox" id="enableSmartPriceCalculator"><span><b>Use Smart Price Calculator</b><small>Optional — add a target margin, minimum safe price, price suggestions, peer comparison and a pricing report.</small></span></label>
                </aside>
              </div>

              <section id="smartCalculatorTools" class="inventory-editor-card smart-optional-tools" hidden>
                <div class="smart-calculator-title"><div><span class="eyebrow">Optional calculator</span><h3>Smart Price Calculator</h3><p>Experiment with your target margin and compare recent pricing without changing the stock form above.</p></div><span class="smart-live-badge">Updates instantly</span></div>

                <div class="smart-live-costs">
                  <div><span>Batch Cost</span><b id="calcBatchTotal">${money(0)}</b></div>
                  <div><span>Cost / Unit</span><b id="calcUnitCost">${money(0)}</b></div>
                  <div><span>Pricing Cost Basis</span><b id="calcCostBasis">${money(0)}</b></div>
                </div>

                <div class="smart-margin-grid">
                  <div class="smart-margin-box">
                    <div class="smart-margin-head"><label for="desiredMarginInput">Retail Gross Margin</label><b><input id="desiredMarginInput" name="desired_margin" type="number" min="0" max="94" step="0.1" value="25">%</b></div>
                    <input id="desiredMarginRange" class="smart-margin-range" type="range" min="0" max="90" step="0.5" value="25" aria-label="Desired retail gross margin percentage">
                    <div class="smart-margin-scale"><span>0%</span><span>45%</span><span>90%</span></div>
                  </div>
                  <div class="smart-margin-box">
                    <div class="smart-margin-head"><label for="desiredWholesaleMarginInput">Wholesale Gross Margin</label><b><input id="desiredWholesaleMarginInput" name="desired_wholesale_margin" type="number" min="0" max="94" step="0.1" value="15">%</b></div>
                    <input id="desiredWholesaleMarginRange" class="smart-margin-range" type="range" min="0" max="90" step="0.5" value="15" aria-label="Desired wholesale gross margin percentage">
                    <div class="smart-margin-scale"><span>0%</span><span>45%</span><span>90%</span></div>
                  </div>
                </div>

                <div id="smartPriceWarning" class="smart-price-warning neutral">Enter costs to calculate the retail minimum safe price.</div>
                <div id="smartWholesalePriceWarning" class="smart-price-warning neutral">Wholesale price is optional.</div>

                <div class="smart-calculator-kpis">
                  <div><span>Minimum Safe</span><b id="calcMinimum">${money(0)}</b><small id="calcMinimumNote">for 25% margin</small></div>
                  <div><span>Profit / Unit</span><b id="calcProfitUnit">${money(0)}</b><small>at entered selling price</small></div>
                  <div><span>Actual Margin</span><b id="calcActualMargin">0.00%</b><small>profit ÷ selling price</small></div>
                  <div><span>Batch Gross Profit</span><b id="calcBatchProfit">${money(0)}</b><small>if the full batch sells</small></div>
                </div>
                <div class="smart-calculator-kpis wholesale-kpis">
                  <div><span>Wholesale Minimum</span><b id="calcWholesaleMinimum">${money(0)}</b><small id="calcWholesaleMinimumNote">for 15% margin</small></div>
                  <div><span>Wholesale Profit / Unit</span><b id="calcWholesaleProfitUnit">—</b><small>at entered wholesale price</small></div>
                  <div><span>Wholesale Margin</span><b id="calcWholesaleActualMargin">—</b><small>profit ÷ wholesale price</small></div>
                  <div><span>Wholesale Batch Profit</span><b id="calcWholesaleBatchProfit">—</b><small>if full batch sells wholesale</small></div>
                </div>

                <div class="smart-calculator-secondary">
                  <div><span>Markup on Cost</span><b id="calcMarkup">0.00%</b></div>
                  <div><span>Batch Revenue</span><b id="calcRevenue">${money(0)}</b></div>
                  <div><span>Blended Cost / Unit</span><b id="calcBlended">${money(0)}</b></div>
                </div>

                <div class="smart-tool-actions"><button type="button" class="secondary smart-use-minimum" id="useMinimumPrice">Use Retail Minimum</button><button type="button" class="secondary smart-use-minimum" id="useWholesaleMinimumPrice">Use Wholesale Minimum</button></div>

                <div class="smart-compare-box">
                  <div class="smart-compare-head"><div><span class="eyebrow">Optional smart check</span><h4>Compare & Suggest</h4></div></div>
                  <div class="smart-compare-controls">
                    <label>Recent period<select name="peer_window"><option value="30">30 days</option><option value="60">60 days</option><option value="90" selected>90 days</option><option value="180">180 days</option><option value="365">365 days</option></select></label>
                    <label class="smart-inline-check"><input type="checkbox" name="include_peer" checked><span>Use anonymous similar products</span></label>
                  </div>
                  <button type="button" class="primary" id="calculateSmartPrice">Compare & Suggest Prices</button>
                  <small id="smartCalcStatus">The stock can be saved without this comparison.</small>
                  <div id="smartPriceResult" class="smart-suggestion-area"><div class="smart-suggestion-empty">No comparison run yet.</div></div>
                </div>
              </section>

              <section id="smartPricingReport" class="smart-pricing-report" hidden>
                <div class="smart-report-heading"><div><span class="eyebrow">Optional pricing report</span><h4>Batch Cost & Profitability Report</h4></div><small>Live report based on the values currently entered above.</small></div>
                <div class="smart-report-grid">
                  <div class="smart-report-card"><h5>Cost Breakdown</h5><div class="table-wrap"><table class="data-table smart-report-table"><tbody id="smartCostReportBody"></tbody></table></div></div>
                  <div class="smart-report-card"><h5>Price & Profitability</h5><div class="table-wrap"><table class="data-table smart-report-table"><tbody id="smartPricingReportBody"></tbody></table></div></div>
                </div>
                <div id="smartMarketReport" class="smart-market-report"><span>Market comparison</span><p>Run <b>Compare & Suggest Prices</b> to add your recent sales and anonymous similar-product pricing to this report.</p></div>
              </section>

              <div class="inventory-page-actions inventory-stock-page-actions"><button type="button" class="secondary" id="cancelStockMovementBatch">Cancel</button><button class="primary" type="button" id="saveStockMovementBatch">Save Stock Batch</button></div>
            </form>
          </main>`;

        const f=document.getElementById("smartStockForm");
        const result=document.getElementById("smartPriceResult");
        const statusEl=document.getElementById("smartCalcStatus");
        const marginInput=document.getElementById("desiredMarginInput");
        const marginRange=document.getElementById("desiredMarginRange");
        const wholesaleMarginInput=document.getElementById("desiredWholesaleMarginInput");
        const wholesaleMarginRange=document.getElementById("desiredWholesaleMarginRange");
        const sellingInput=f.elements.selling_price;
        const wholesaleInput=f.elements.wholesale_price;
        const smartToggle=document.getElementById("enableSmartPriceCalculator");
        const smartTools=document.getElementById("smartCalculatorTools");
        const smartReport=document.getElementById("smartPricingReport");
        const costNames=costFields.map(x=>x[0]);
        let lastCalc=null;

        document.getElementById("stockBatchBack")?.addEventListener("click",()=>load());

        const n=v=>{const x=Number(v);return Number.isFinite(x)?x:0};
        const pct=v=>`${n(v).toLocaleString('en-LK',{minimumFractionDigits:2,maximumFractionDigits:2})}%`;
        const clamp=(v,min,max)=>Math.min(max,Math.max(min,n(v)));
        const rowHtml=(label,value,em=false)=>`<tr><th>${esc(label)}</th><td${em?' class="smart-report-em"':''}>${value}</td></tr>`;

        const values=()=>{
          const fd=new FormData(f);
          const quantity=Math.max(1,Math.floor(n(fd.get("quantity"))||1));
          const costs=Object.fromEntries(costNames.map(k=>[k,Math.max(0,n(fd.get(k)))]));
          const total=Object.values(costs).reduce((a,v)=>a+v,0);
          const batchUnit=quantity>0?total/quantity:0;
          const blended=(currentCost>0&&currentStock>0)?((currentCost*currentStock)+total)/(currentStock+quantity):batchUnit;
          const basis=Math.max(batchUnit,blended);
          const desiredMargin=clamp(fd.get("desired_margin"),0,94);
          const desiredWholesaleMargin=clamp(fd.get("desired_wholesale_margin"),0,94);
          const minimum=basis>0?basis/(1-(desiredMargin/100)):0;
          const wholesaleMinimum=basis>0?basis/(1-(desiredWholesaleMargin/100)):0;
          const selling=Math.max(0,n(fd.get("selling_price")));
          const wholesaleSelling=Math.max(0,n(fd.get("wholesale_price")));
          const profitUnit=selling-basis;
          const actualMargin=selling>0?(profitUnit/selling)*100:0;
          const markup=basis>0?(profitUnit/basis)*100:0;
          const revenue=selling*quantity;
          const batchProfit=profitUnit*quantity;
          const wholesaleProfitUnit=wholesaleSelling>0?wholesaleSelling-basis:0;
          const wholesaleActualMargin=wholesaleSelling>0?(wholesaleProfitUnit/wholesaleSelling)*100:0;
          const wholesaleMarkup=wholesaleSelling>0&&basis>0?(wholesaleProfitUnit/basis)*100:0;
          const wholesaleRevenue=wholesaleSelling*quantity;
          const wholesaleBatchProfit=wholesaleProfitUnit*quantity;
          return {fd,quantity,costs,total,batchUnit,blended,basis,desiredMargin,desiredWholesaleMargin,minimum,wholesaleMinimum,selling,wholesaleSelling,profitUnit,actualMargin,markup,revenue,batchProfit,wholesaleProfitUnit,wholesaleActualMargin,wholesaleMarkup,wholesaleRevenue,wholesaleBatchProfit};
        };

        const renderLive=()=>{
          const v=values();
          document.getElementById("smartCostTotal").textContent=money(v.total);
          document.getElementById("basicBatchTotal").textContent=money(v.total);
          document.getElementById("basicUnitCost").textContent=money(v.batchUnit);
          document.getElementById("basicProfitUnit").textContent=money(v.profitUnit);
          document.getElementById("basicWholesaleProfitUnit").textContent=v.wholesaleSelling>0?money(v.wholesaleProfitUnit):"—";
          document.getElementById("calcBatchTotal").textContent=money(v.total);
          document.getElementById("calcUnitCost").textContent=money(v.batchUnit);
          document.getElementById("calcCostBasis").textContent=money(v.basis);
          document.getElementById("calcMinimum").textContent=money(v.minimum);
          document.getElementById("calcMinimumNote").textContent=`for ${v.desiredMargin.toLocaleString('en-LK',{maximumFractionDigits:1})}% retail margin`;
          document.getElementById("calcWholesaleMinimum").textContent=money(v.wholesaleMinimum);
          document.getElementById("calcWholesaleMinimumNote").textContent=`for ${v.desiredWholesaleMargin.toLocaleString('en-LK',{maximumFractionDigits:1})}% wholesale margin`;
          document.getElementById("calcWholesaleProfitUnit").textContent=v.wholesaleSelling>0?money(v.wholesaleProfitUnit):"—";
          document.getElementById("calcWholesaleActualMargin").textContent=v.wholesaleSelling>0?pct(v.wholesaleActualMargin):"—";
          document.getElementById("calcWholesaleBatchProfit").textContent=v.wholesaleSelling>0?money(v.wholesaleBatchProfit):"—";
          document.getElementById("calcProfitUnit").textContent=money(v.profitUnit);
          document.getElementById("calcActualMargin").textContent=pct(v.actualMargin);
          document.getElementById("calcBatchProfit").textContent=money(v.batchProfit);
          document.getElementById("calcMarkup").textContent=pct(v.markup);
          document.getElementById("calcRevenue").textContent=money(v.revenue);
          document.getElementById("calcBlended").textContent=money(v.blended);

          const warning=document.getElementById("smartPriceWarning");
          if(v.total<=0){warning.className="smart-price-warning neutral";warning.textContent="Enter the full batch cost to calculate a safe price."}
          else if(v.selling<=0){warning.className="smart-price-warning warn";warning.textContent=`Minimum safe price at ${v.desiredMargin.toFixed(1)}% margin is ${money(v.minimum)}. Enter a selling price for this batch.`}
          else if(v.selling+0.005<v.minimum){warning.className="smart-price-warning bad";warning.textContent=`This selling price is ${money(v.minimum-v.selling)} below the minimum needed for your ${v.desiredMargin.toFixed(1)}% target margin.`}
          else{warning.className="smart-price-warning good";warning.textContent=`Retail price meets the ${v.desiredMargin.toFixed(1)}% target. Actual gross margin is ${pct(v.actualMargin)}.`}

          const wholesaleWarning=document.getElementById("smartWholesalePriceWarning");
          if(v.total<=0){wholesaleWarning.className="smart-price-warning neutral";wholesaleWarning.textContent="Enter costs to calculate the wholesale minimum."}
          else if(v.wholesaleSelling<=0){wholesaleWarning.className="smart-price-warning neutral";wholesaleWarning.textContent=`Wholesale is optional. At ${v.desiredWholesaleMargin.toFixed(1)}% margin, the minimum would be ${money(v.wholesaleMinimum)}.`}
          else if(v.wholesaleSelling+0.005<v.wholesaleMinimum){wholesaleWarning.className="smart-price-warning bad";wholesaleWarning.textContent=`Wholesale price is ${money(v.wholesaleMinimum-v.wholesaleSelling)} below the minimum for your ${v.desiredWholesaleMargin.toFixed(1)}% wholesale target.`}
          else{wholesaleWarning.className="smart-price-warning good";wholesaleWarning.textContent=`Wholesale price meets the ${v.desiredWholesaleMargin.toFixed(1)}% target. Actual wholesale margin is ${pct(v.wholesaleActualMargin)}.`}

          const costRows=costFields.map(([key,label])=>rowHtml(label,money(v.costs[key]))).join('')+
            rowHtml("Total Batch Cost",money(v.total),true)+rowHtml("Quantity",v.quantity.toLocaleString('en-LK'))+
            rowHtml("Batch Cost / Unit",money(v.batchUnit),true)+rowHtml("Blended Cost / Unit",money(v.blended))+
            rowHtml("Pricing Cost Basis",money(v.basis),true);
          document.getElementById("smartCostReportBody").innerHTML=costRows;

          const priceRows=[
            ["Desired Gross Margin",pct(v.desiredMargin)],
            ["Minimum Safe Price",money(v.minimum),true],
            ["Retail Price for This Batch",v.selling>0?money(v.selling):"Not entered",true],
            ["Retail Profit / Unit",money(v.profitUnit)],
            ["Retail Gross Margin",pct(v.actualMargin)],
            ["Retail Markup on Cost",pct(v.markup)],
            ["Retail Batch Revenue",money(v.revenue)],
            ["Retail Batch Gross Profit",money(v.batchProfit),true],
            ["Wholesale Target Margin",pct(v.desiredWholesaleMargin)],
            ["Wholesale Minimum Safe Price",money(v.wholesaleMinimum),true],
            ["Wholesale Price for This Batch",v.wholesaleSelling>0?money(v.wholesaleSelling):"Not set"],
            ["Wholesale Profit / Unit",v.wholesaleSelling>0?money(v.wholesaleProfitUnit):"—"],
            ["Wholesale Gross Margin",v.wholesaleSelling>0?pct(v.wholesaleActualMargin):"—"],
            ["Wholesale Batch Gross Profit",v.wholesaleSelling>0?money(v.wholesaleBatchProfit):"—"],
            ["Current Product Retail Price",currentPrice>0?money(currentPrice):"Not set"],
            ["Current Product Wholesale Price",currentWholesalePrice>0?money(currentWholesalePrice):"Not set"]
          ].map(([a,b,c])=>rowHtml(a,b,!!c)).join('');
          document.getElementById("smartPricingReportBody").innerHTML=priceRows;

          result.querySelectorAll?.("[data-price]").forEach(btn=>btn.classList.toggle("selected",Math.abs(n(btn.dataset.price)-v.selling)<0.01));
          return v;
        };

        const invalidateComparison=()=>{
          lastCalc=null;
          statusEl.textContent="Values changed. Run Compare & Suggest again for updated market recommendations.";
          result.innerHTML='<div class="smart-suggestion-empty">Comparison needs refreshing.</div>';
          const market=document.getElementById("smartMarketReport");
          market.innerHTML='<span>Market comparison</span><p>Pricing inputs changed. Run <b>Compare & Suggest Prices</b> again to refresh peer and recent-sales context.</p>';
        };

        const syncSmartCalculator=()=>{
          const enabled=!!smartToggle?.checked;
          if(smartTools)smartTools.hidden=!enabled;
          if(smartReport)smartReport.hidden=!enabled;
          smartToggle?.closest(".smart-calculator-toggle")?.classList.toggle("enabled",enabled);
          if(enabled)renderLive();
        };
        smartToggle?.addEventListener("change",syncSmartCalculator);
        syncSmartCalculator();

        costNames.forEach(k=>f.elements[k]?.addEventListener("input",()=>{renderLive();invalidateComparison()}));
        f.elements.quantity.addEventListener("input",()=>{renderLive();invalidateComparison()});
        marginInput.addEventListener("input",()=>{marginRange.value=String(clamp(marginInput.value,0,90));renderLive();invalidateComparison()});
        marginRange.addEventListener("input",()=>{marginInput.value=marginRange.value;renderLive();invalidateComparison()});
        wholesaleMarginInput.addEventListener("input",()=>{wholesaleMarginRange.value=String(clamp(wholesaleMarginInput.value,0,90));renderLive();invalidateComparison()});
        wholesaleMarginRange.addEventListener("input",()=>{wholesaleMarginInput.value=wholesaleMarginRange.value;renderLive();invalidateComparison()});
        sellingInput.addEventListener("input",renderLive);
        wholesaleInput.addEventListener("input",renderLive);
        f.elements.peer_window.addEventListener("change",invalidateComparison);
        f.elements.include_peer.addEventListener("change",invalidateComparison);

        document.getElementById("useMinimumPrice").addEventListener("click",()=>{
          const v=renderLive();
          if(v.minimum<=0){flash("Enter the stock costs first.","err");return}
          sellingInput.value=v.minimum.toFixed(2);
          renderLive();
        });
        document.getElementById("useWholesaleMinimumPrice").addEventListener("click",()=>{
          const v=renderLive();
          if(v.wholesaleMinimum<=0){flash("Enter the stock costs first.","err");return}
          wholesaleInput.value=v.wholesaleMinimum.toFixed(2);
          renderLive();
        });

        const scenarioCard=(label,scenario,cls,note)=>`<button type="button" class="smart-price-choice ${cls}" data-price="${Number(scenario?.price||0)}"><span>${label}</span><b>${money(scenario?.price)}</b><small>${note}</small><div class="smart-choice-metrics"><em>${money(scenario?.profit_per_unit)} profit/unit</em><em>${pct(scenario?.gross_margin_percent)} margin</em></div></button>`;

        const renderCalc=d=>{
          const peer=d.peer_benchmark||{};
          result.innerHTML=`
            <div class="smart-price-grid smart-price-grid-report">
              ${scenarioCard("Minimum Safe",d.minimum_scenario,"minimum",`Target floor for ${Number(d.desired_gross_margin_percent||0).toFixed(1)}% margin`)}
              ${scenarioCard("Competitive",d.competitive_scenario,"competitive","Lower safe option with recent pricing context")}
              ${scenarioCard("Recommended",d.recommended_scenario,"recommended","Balanced cost, own history and peer context")}
              ${scenarioCard("Profit Focus",d.profit_focused_scenario,"profit","Higher-margin scenario, not a demand guarantee")}
            </div>`;
          result.querySelectorAll("[data-price]").forEach(btn=>btn.addEventListener("click",()=>{
            sellingInput.value=Number(btn.dataset.price||0).toFixed(2);
            renderLive();
          }));

          const market=document.getElementById("smartMarketReport");
          if(peer.available){
            market.innerHTML=`<span>Market comparison · anonymous SMEGROW data</span><div class="smart-market-grid"><div><small>Similar Products</small><b>${Number(peer.similar_product_count||0)}</b></div><div><small>Other Businesses</small><b>${Number(peer.business_count||0)}</b></div><div><small>Recent Sales</small><b>${Number(peer.transaction_count||0)}</b></div><div><small>Typical Range</small><b>${money(peer.lower_typical_price)} – ${money(peer.upper_typical_price)}</b></div><div><small>Peer Median</small><b>${money(peer.median_price)}</b></div><div><small>Your Recent Median</small><b>${d.own_recent_median_price!=null?money(d.own_recent_median_price):'Not enough data'}</b></div></div><p>Window: last ${Number(peer.window_days||90)} days. Other business identities and individual transactions are not exposed.</p>`;
          }else{
            market.innerHTML=`<span>Market comparison</span><p>${esc(peer.reason||"Not enough comparable recent SMEGROW data. The cost calculator and margin report remain fully usable.")}</p>`;
          }
          renderLive();
        };

        document.getElementById("calculateSmartPrice").addEventListener("click",async()=>{
          const v=values();
          if(v.quantity<1){flash("Enter the quantity being added.","err");return}
          if(v.total<=0){flash("Enter at least one real batch cost.","err");return}
          statusEl.textContent="Checking your recent sales and anonymous similar-product prices…";
          try{
            lastCalc=await api("/stock-movements/price-calculator",{method:"POST",body:JSON.stringify({
              inventory_id:product.inventory_id,quantity:v.quantity,costs:v.costs,
              desired_gross_margin_percent:v.desiredMargin,
              desired_wholesale_gross_margin_percent:v.desiredWholesaleMargin,
              peer_window_days:Number(f.elements.peer_window.value||90),
              include_peer_benchmark:!!f.elements.include_peer.checked
            })});
            renderCalc(lastCalc);
            statusEl.textContent="Comparison ready. Click a suggestion to use it, or keep typing your own selling price.";
          }catch(err){statusEl.textContent="Comparison could not be completed. The local price calculator is still available.";flash(err.message,"err")}
        });

        const saveBatchBtn=document.getElementById("saveStockMovementBatch");
        const cancelBatchBtn=document.getElementById("cancelStockMovementBatch");
        cancelBatchBtn?.addEventListener("click",()=>load());
        let savingStockMovement=false;

        const saveStockMovementBatch=async()=>{
          if(savingStockMovement)return;
          if(!f.reportValidity())return;
          const v=renderLive();
          if(v.quantity<1){flash("Enter the quantity being added.","err");return}
          if(v.total<=0){flash("Enter the real cost of this stock batch.","err");return}
          if(v.selling<=0){flash("Enter a selling price for this stock batch.","err");sellingInput.focus();return}
          if(smartToggle?.checked){
            const warnings=[];
            if(v.selling+0.005<v.minimum)warnings.push(`Retail ${money(v.selling)} is below the ${money(v.minimum)} minimum for ${v.desiredMargin.toFixed(1)}% margin.`);
            if(v.wholesaleSelling>0 && v.wholesaleSelling+0.005<v.wholesaleMinimum)warnings.push(`Wholesale ${money(v.wholesaleSelling)} is below the ${money(v.wholesaleMinimum)} minimum for ${v.desiredWholesaleMargin.toFixed(1)}% margin.`);
            if(warnings.length && !window.confirm(`${warnings.join("\n")}\n\nSave these batch prices anyway?`))return;
          }

          const movementPayload={
            inventory_id:product.inventory_id,
            movement_type:"IN",
            stock_amount:v.quantity,
            source_type:"STOCK_BATCH",
            movement_date:String(v.fd.get("movement_date")||today()),
            supplier_id:v.fd.get("supplier_id")?Number(v.fd.get("supplier_id")):null,
            remarks:String(v.fd.get("remarks")||"")||null,
            cost_breakdown:v.costs,
            desired_gross_margin_percent:smartToggle?.checked?v.desiredMargin:null,
            desired_wholesale_gross_margin_percent:smartToggle?.checked?v.desiredWholesaleMargin:null,
            selling_price:v.selling,
            wholesale_price:v.wholesaleSelling>0?v.wholesaleSelling:null
          };

          savingStockMovement=true;
          saveBatchBtn.disabled=true;
          const oldText=saveBatchBtn.textContent;
          saveBatchBtn.textContent="Saving to Stock Movements…";

          let savedMovement=null;
          try{
            // A stock batch is not a separate entity. One saved batch = one IN row
            // in the existing stock_movements table.
            savedMovement=await api("/stock-movements",{
              method:"POST",
              body:JSON.stringify(movementPayload)
            });
            if(!savedMovement?.movement_id)throw new Error("Stock movement was not saved correctly.");
          }catch(err){
            savingStockMovement=false;
            saveBatchBtn.disabled=false;
            saveBatchBtn.textContent=oldText;
            console.error("Save Stock Batch failed",{inventory_id:product.inventory_id,error:err});
            flash(`Stock batch was not saved: ${err.message}`,"err");
            return;
          }

          let currentPriceUpdated=false;
          let currentPriceWarning="";
          if(f.elements.apply_current_price.checked){
            const cp=product.current_price||{};
            try{
              await api(`/inventories/${product.inventory_id}/price`,{method:"PATCH",body:JSON.stringify({price:{
                selling_price:v.selling,cost_price:v.blended,wholesale_price:v.wholesaleSelling>0?v.wholesaleSelling:(cp.wholesale_price??null),currency:cp.currency||"LKR"
              }})});
              currentPriceUpdated=true;
            }catch(err){
              // The stock movement is already committed. Never ask the user to save
              // the batch again just because the optional product-price update failed.
              currentPriceWarning=err.message||"Current product price could not be updated.";
            }
          }

          const movementLabel=`Stock batch #${savedMovement.movement_id} saved · Retail ${money(v.selling)}${v.wholesaleSelling>0?` · Wholesale ${money(v.wholesaleSelling)}`:""}.`;
          if(currentPriceWarning){
            flash(`${movementLabel} Product current price was not updated: ${currentPriceWarning}`,"err");
          }else if(currentPriceUpdated){
            flash(`${movementLabel} Product current selling price was also updated.`);
          }else{
            flash(`${movementLabel} Product current price was left unchanged.`);
          }
          await load();
        };

        saveBatchBtn.addEventListener("click",saveStockMovementBatch);
        f.addEventListener("submit",ev=>{ev.preventDefault();saveStockMovementBatch()});

        renderLive();
      };
      actions["inventory-add-stock"]=(e,b)=>{e?.stopPropagation?.();return openStockBatch(Number(b.dataset.id))};

      const effectiveReorder=x=>Number(x.dynamic_reorder_level??x.reorder_level??0);
      const attention=x=>{
        const st=String(x.inventory_ai_status||'').toUpperCase();
        return ['REORDER_NOW','REORDER_SOON','INCREASE_STOCK','LIMITED_INCREASE'].includes(st) || Number(x.current_stock)<=effectiveReorder(x);
      };
      const suggested=x=>Math.max(Number(x.recommended_order_quantity||0),Number(x.event_stock_adjustment||0));
      const demand=x=>Number(x.event_adjusted_daily_demand??x.predicted_daily_demand??x.average_daily_demand??0);
      const ks=document.querySelectorAll(".kpi strong");
      ks[0].textContent=rows.length;
      ks[1].textContent=rows.filter(attention).length;
      ks[2].textContent=rows.reduce((s,r)=>s+Number(r.current_stock||0),0);
      ks[3].textContent=rows.reduce((s,r)=>s+suggested(r),0).toLocaleString('en-LK');

      const renderInventoryCollection=(viewRows)=>multiView("inventoryTable","inventory",viewRows,{
        table:r=>table([
          {label:"Product",key:"name",render:x=>`<div class="table-entity product-table-entity">${productThumb(x,"product-thumb tiny")}<div>${entityName("product",x.inventory_id,x.name)}<small>${esc(x.serial_number||pretty(x.inventory_type||"Inventory"))}</small></div></div>`},
          {label:"Status",key:"status",render:x=>status(x.status||"ACTIVE")},
          {label:"Stock",key:"current_stock",render:x=>`<b class="${attention(x)?'bad':''}">${Number(x.current_stock||0).toLocaleString('en-LK')}</b>`},
          {label:"Demand / Day",key:"",render:x=>`${demand(x)>0?demand(x).toLocaleString('en-LK',{maximumFractionDigits:2}):"—"} ${demand(x)>0?'<span class="ai-tag">AI</span>':''}`},
          {label:"Base Reorder",key:"reorder_level"},
          {label:"Dynamic Reorder",key:"dynamic_reorder_level",render:x=>x.dynamic_reorder_level!=null?`${Number(x.dynamic_reorder_level).toLocaleString('en-LK')} <span class="ai-tag">AI</span>`:"—"},
          {label:"Suggested Order",key:"",render:x=>suggested(x)>0?`${suggested(x).toLocaleString('en-LK')} <span class="ai-tag suggestion">AI</span>`:"0"},
          {label:"Movement",key:"movement_class",render:x=>x.movement_class?status(x.movement_class):"—"},
          {label:"Plan",key:"inventory_ai_status",render:x=>x.inventory_ai_status?status(x.inventory_ai_status):(attention(x)?`<span class="status warning">Review</span>`:`<span class="status active">Normal</span>`)},
          {label:"",key:"",render:x=>`<button type="button" class="secondary" data-do="open-entity" data-kind="product" data-id="${x.inventory_id}">Open Item</button>`}
        ],r),
        cards:r=>`<div class="entity-card-grid">${r.map(x=>`<article class="entity-card clickable" data-do="open-entity" data-kind="product" data-id="${x.inventory_id}">
          ${productThumb(x,"product-card-image")}<div class="entity-card-head"><div class="entity-card-title"><h4>${esc(x.name||'Item')}</h4><p>${esc(pretty(x.inventory_type||'Inventory'))}${x.serial_number?` · ${esc(x.serial_number)}`:''}</p></div><div class="inventory-card-statuses">${status(x.status||"ACTIVE")}${x.inventory_ai_status?status(x.inventory_ai_status):(attention(x)?`<span class="status warning">Review</span>`:`<span class="status active">Normal</span>`)}</div></div>
          <div class="entity-card-metrics">
            <div class="entity-card-metric"><span>Physical Stock</span><b class="${attention(x)?'bad':''}">${Number(x.current_stock||0).toLocaleString('en-LK')}</b></div>
            <div class="entity-card-metric"><span>Demand / Day <span class="ai-tag">AI</span></span><b>${demand(x)>0?demand(x).toLocaleString('en-LK',{maximumFractionDigits:2}):'—'}</b></div>
            <div class="entity-card-metric"><span>Dynamic Reorder <span class="ai-tag">AI</span></span><b>${x.dynamic_reorder_level!=null?Number(x.dynamic_reorder_level).toLocaleString('en-LK'):'—'}</b></div>
            <div class="entity-card-metric"><span>Suggested Order <span class="ai-tag suggestion">AI</span></span><b>${suggested(x).toLocaleString('en-LK')}</b></div>
          </div>
          ${x.next_event_name?`<div class="ai-inline-note" style="margin-top:10px"><b>${esc(x.next_event_name)}</b>${x.event_adjusted_daily_demand!=null?` · Event demand ${Number(x.event_adjusted_daily_demand).toLocaleString('en-LK',{maximumFractionDigits:2})}/day`:''}</div>`:''}
          <div class="entity-card-foot"><small>${x.ai_metrics_updated_at?`Planning updated ${date(x.ai_metrics_updated_at)}`:'Open to view stock batches and planning'}</small><span><b>Open item →</b></span></div>
        </article>`).join('')}</div>`,
        compact:r=>`<div class="compact-list">${r.map(x=>`<div class="compact-row clickable" data-do="open-entity" data-kind="product" data-id="${x.inventory_id}">
          <div class="compact-primary product-compact-primary">${productThumb(x,"product-thumb mini")}<span><b>${esc(x.name||'Item')}</b><small>${esc(x.movement_class?pretty(x.movement_class):pretty(x.inventory_type||'Inventory'))}</small></span></div>
          <div class="compact-cell"><small>Status</small><b>${esc(pretty(x.status||"ACTIVE"))}</b></div>
          <div class="compact-cell"><small>Stock</small><b class="${attention(x)?'bad':''}">${Number(x.current_stock||0).toLocaleString('en-LK')}</b></div>
          <div class="compact-cell"><small>Demand/day · AI</small><b>${demand(x)>0?demand(x).toLocaleString('en-LK',{maximumFractionDigits:2}):'—'}</b></div>
          <div class="compact-cell"><small>AI Reorder</small><b>${x.dynamic_reorder_level!=null?Number(x.dynamic_reorder_level).toLocaleString('en-LK'):'—'}</b></div>
          <span><b>Open →</b></span>
        </div>`).join('')}</div>`
      },"One record per inventory item. Open an item to see its stock batches, batch-level cost and selling-price history.");

      const filterEls={
        search:document.getElementById("inventorySearch"),
        type:document.getElementById("inventoryTypeFilter"),
        status:document.getElementById("inventoryStatusFilter"),
        stock:document.getElementById("inventoryStockFilter"),
        movement:document.getElementById("inventoryMovementFilter"),
        pricing:document.getElementById("inventoryPricingFilter"),
        attention:document.getElementById("inventoryAttentionFilter")
      };
      const stockState=x=>{
        if(String(x.inventory_type||"").toUpperCase()==="SERVICE")return "NOT_APPLICABLE";
        const qty=Number(x.current_stock||0);
        if(qty<=0)return "OUT_OF_STOCK";
        if(qty<=effectiveReorder(x))return "LOW_STOCK";
        return "IN_STOCK";
      };
      const pricingState=x=>{
        const p=x.current_price||{};
        const retail=p.selling_price;
        const wholesale=p.wholesale_price;
        if(retail==null)return "NO_PRICE";
        return wholesale!=null?"RETAIL_WHOLESALE":"RETAIL_ONLY";
      };
      const planningState=x=>{
        if(!x.inventory_ai_status && x.dynamic_reorder_level==null && x.movement_class==null)return "NO_AI";
        return attention(x)?"NEEDS_ATTENTION":"NORMAL";
      };
      const applyInventoryFilters=()=>{
        const q=String(filterEls.search?.value||"").trim().toLowerCase();
        const type=String(filterEls.type?.value||"").toUpperCase();
        const itemStatus=String(filterEls.status?.value||"").toUpperCase();
        const stock=String(filterEls.stock?.value||"").toUpperCase();
        const movement=String(filterEls.movement?.value||"").toUpperCase();
        const pricing=String(filterEls.pricing?.value||"").toUpperCase();
        const planning=String(filterEls.attention?.value||"").toUpperCase();
        const filtered=rows.filter(x=>{
          const hay=[x.name,x.serial_number,x.description].filter(Boolean).join(" ").toLowerCase();
          if(q && !hay.includes(q))return false;
          if(type && String(x.inventory_type||"").toUpperCase()!==type)return false;
          if(itemStatus && String(x.status||"ACTIVE").toUpperCase()!==itemStatus)return false;
          if(stock && stockState(x)!==stock)return false;
          if(movement && String(x.movement_class||"").toUpperCase()!==movement)return false;
          if(pricing && pricingState(x)!==pricing)return false;
          if(planning && planningState(x)!==planning)return false;
          return true;
        });
        const count=document.getElementById("inventoryFilterCount");
        if(count)count.textContent=`${filtered.length.toLocaleString('en-LK')} of ${rows.length.toLocaleString('en-LK')} items`;
        renderInventoryCollection(filtered);
      };
      filterEls.search?.addEventListener("input",applyInventoryFilters);
      [filterEls.type,filterEls.status,filterEls.stock,filterEls.movement,filterEls.pricing,filterEls.attention].forEach(el=>el?.addEventListener("change",applyInventoryFilters));
      document.getElementById("inventoryFilterClear")?.addEventListener("click",()=>{
        Object.values(filterEls).forEach(el=>{if(el)el.value=""});
        applyInventoryFilters();
      });
      applyInventoryFilters();
    }catch(e){flash(e.message,"err")}
  }

  async function expenses(){
    root().innerHTML=pageHead("Expenses","Record, classify, approve and pay operating expenses.",btn("+ Expense","expense-new","primary"))+moduleKpis("expenses",[
      {label:"Total",value:"…",note:"Records",section:"Expense Register"},{label:"Pending",value:"…",note:"Awaiting review",section:"Expense Register"},{label:"Approved",value:"…",note:"Ready to pay",section:"Expense Register"},{label:"Paid",value:"…",note:"Completed",section:"Expense Register"},
      {label:"This Month Expenses",value:"…",note:"Approved / paid",section:"This Month Performance"},{label:"Average Expense",value:"…",note:"This month",section:"This Month Performance"},{label:"Expense Change",value:"…",note:"vs last month",section:"This Month Performance"},{label:"Paid This Month",value:"…",note:"Completed payments",section:"This Month Performance"}
    ])+card("Expense Register",filters(`<label>Status<select id="expenseStatus"><option value="">All</option><option>PENDING</option><option>APPROVED</option><option>PAID</option><option>REJECTED</option></select></label>`)+`<div id="expenseTable"></div>`);
    actions["expense-new"]=()=>{
      const categories=["INVENTORY_PURCHASE","TRANSPORTATION","UTILITIES","RENT","SALARY_PAYROLL","MAINTENANCE_REPAIR","MARKETING_ADVERTISING","OFFICE_ADMIN","PROFESSIONAL_SERVICES","BANK_FINANCE_CHARGES","TAX_GOVERNMENT_FEES","INSURANCE","EQUIPMENT_ASSET","COMMUNICATION_INTERNET","OTHER_OPERATING_EXPENSE"];
      modal("Create Expense",`<div class="note">Describe the expense, then use AI to suggest a category. You can confirm or change the suggestion before saving.</div><br><form id="entityForm"><div class="form-grid"><label class="span2">Description<textarea name="expense_description" rows="3" required placeholder="e.g. Paid CEB electricity bill for the shop"></textarea></label><label>Amount<input name="expense_amount" type="number" step=".01" min="0.01" required></label><label>Date<input name="expense_date" type="date" value="${today()}" required></label><label>Expense Type<select name="expense_type" required><option value="">Select or use AI</option>${categories.map(c=>`<option value="${c}">${pretty(c)}</option>`).join("")}</select></label><div><button type="button" class="secondary" id="expenseClassify">✦ Suggest with AI</button></div><div class="span2" id="expenseAiResult"></div></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary" type="submit">Create</button></div></form>`);
      const f=document.getElementById("entityForm"), result=document.getElementById("expenseAiResult");
      document.getElementById("expenseClassify").onclick=async()=>{
        const fd=new FormData(f),description=String(fd.get("expense_description")||"").trim(),amount=Number(fd.get("expense_amount")||0);
        if(description.length<2){flash("Enter an expense description first.","err");return}
        result.innerHTML=`<div class="note">Analyzing expense…</div>`;
        try{const d=await api("/expenses/classify",{method:"POST",body:JSON.stringify({description,amount:amount||null})});f.elements.expense_type.value=d.category;const c=Number(d.confidence||0),level=c>=.8?"High":c>=.55?"Medium":"Low";result.innerHTML=`<div class="note"><b>${esc(pretty(d.category))}</b> <span class="ai-tag">AI Suggested</span><br><small>Confidence: <b>${level}</b>${d.requires_confirmation?" · Please confirm before saving.":" · You can still change the category before saving."}</small></div>`}catch(err){result.innerHTML=`<div class="note bad">${esc(err.message)}</div>`}
      };
      f.onsubmit=async e=>{e.preventDefault();const p=Object.fromEntries(new FormData(e.target));p.expense_amount=Number(p.expense_amount);try{await api("/expenses",{method:"POST",body:JSON.stringify(p)});SME.closeModal();flash("Expense created with confirmed category.");load()}catch(err){flash(err.message,"err")}}
    };
    actions["expense-approve"]=async(e,b)=>{try{await api(`/expenses/${b.dataset.id}/approve`,{method:"POST",body:JSON.stringify({notes:"Approved from web app"})});flash("Expense approved.");load()}catch(err){flash(err.message,"err")}};
    actions["expense-pay"]=async(e,b)=>{try{await api(`/expenses/${b.dataset.id}/pay`,{method:"POST",body:JSON.stringify({payment_date:today(),transaction_method:"BANK"})});flash("Expense paid and accounting updated.");load()}catch(err){flash(err.message,"err")}};
    bind();try{const d=await api("/expenses?limit=200");const rows=unwrapList(d),ks=document.querySelectorAll(".kpi strong");ks[0].textContent=rows.length;ks[1].textContent=rows.filter(r=>r.status==="PENDING").length;ks[2].textContent=rows.filter(r=>r.status==="APPROVED").length;ks[3].textContent=rows.filter(r=>r.status==="PAID").length;multiView("expenseTable","expenses",rows,{
      table:r=>table([{label:"Date",key:"expense_date",render:x=>date(x.expense_date)},{label:"Type",key:"expense_type"},{label:"Description",key:"expense_description",render:x=>`<button class="entity-link" onclick="SMEAIInline.openEntity('expense',${x.expense_id})">${esc(x.expense_description||pretty(x.expense_type))}</button>`},{label:"Amount",key:"expense_amount",cls:"money",render:x=>money(x.expense_amount)},{label:"Status",key:"status",render:x=>status(x.status)},{label:"Actions",key:"",render:x=>`${x.status==="PENDING"?`<button class="secondary" data-do="expense-approve" data-id="${x.expense_id}">Approve</button>`:""} ${x.status==="APPROVED"?`<button class="primary" data-do="expense-pay" data-id="${x.expense_id}">Pay</button>`:""}`}],r),
      cards:r=>`<div class="entity-card-grid">${r.map(x=>`<article class="entity-card clickable" onclick="SMEAIInline.openEntity('expense',${x.expense_id})"><div class="entity-card-head"><div class="entity-card-title"><h4>${esc(pretty(x.expense_type||'Expense'))}</h4><p>${esc(x.expense_description||'Expense record')}</p></div>${status(x.status)}</div><div class="entity-card-metrics"><div class="entity-card-metric"><span>Amount</span><b>${money(x.expense_amount)}</b></div><div class="entity-card-metric"><span>Date</span><b>${date(x.expense_date)}</b></div></div><div class="entity-card-foot"><small>Open expense view</small><b>→</b></div></article>`).join('')}</div>`,
      compact:r=>`<div class="compact-list">${r.map(x=>`<div class="compact-row clickable" onclick="SMEAIInline.openEntity('expense',${x.expense_id})"><div class="compact-primary"><b>${esc(pretty(x.expense_type||'Expense'))}</b><small>${esc(x.expense_description||'')}</small></div><div class="compact-cell"><small>Amount</small><b>${money(x.expense_amount)}</b></div><div class="compact-cell"><small>Date</small><b>${date(x.expense_date)}</b></div><div class="compact-cell"><small>Status</small><b>${esc(pretty(x.status))}</b></div><b>→</b></div>`).join('')}</div>`
    });bind()}catch(e){flash(e.message,"err")}
  }

async function sales(){
  root().innerHTML=pageHead(
    "Sales & Quotations",
    "Review sales documents here, then open the dedicated Sales Workspace to create invoices and quotations.",
    btn("+ New Invoice","sale-new-invoice","primary")+btn("+ New Quotation","sale-new-quote","secondary")
  )+
    moduleKpis("sales",[
      {label:"Documents",value:"…",note:"Invoices & quotations",section:"Sales Overview"},{label:"Invoices",value:"…",note:"All invoices",section:"Sales Overview"},{label:"Quotations",value:"…",note:"All quotations",section:"Sales Overview"},{label:"Outstanding",value:"…",note:"Open invoice balance",section:"Sales Overview"},
      {label:"This Month Sales",value:"…",note:"Current month",section:"This Month Performance"},{label:"Average Sale",value:"…",note:"This month",section:"This Month Performance"},{label:"Sales Change",value:"…",note:"vs last month",section:"This Month Performance"},{label:"Gross Profit",value:"…",note:"This month",section:"This Month Performance"}
    ])+
    card("Sales Documents",filters(`<label>Type<select id="docType"><option value="">All</option><option>INVOICE</option><option>QUOTATION</option></select></label>`)+`<div id="salesTable"></div>`);

  actions["sale-new-invoice"]=()=>location.href="/sales/new?type=INVOICE";
  actions["sale-new-quote"]=()=>location.href="/sales/new?type=QUOTATION";
  actions["sale-pdf"]=async(e,b)=>{try{await download(`/sales-documents/${b.dataset.id}/pdf`,`sales-document-${b.dataset.id}.pdf`)}catch(err){flash(err.message,"err")}};
  bind();

  try{
    const d=await api("/sales-documents?limit=200"),rows=unwrapList(d),ks=document.querySelectorAll(".kpi strong");
    ks[0].textContent=rows.length;
    ks[1].textContent=rows.filter(r=>r.document_type==="INVOICE").length;
    ks[2].textContent=rows.filter(r=>r.document_type==="QUOTATION").length;
    ks[3].textContent=money(rows.filter(r=>r.document_type==='INVOICE').reduce((sum,r)=>sum+Number(r.remaining_amount||0),0));

    const cust=x=>x.customer_snapshot?.name||'Walk-in / Unspecified';
    const display=x=>x.display_status||x.document_status;
    const viewUrl=x=>`/sales/document?id=${x.document_id}`;
    const actionsHtml=x=>`<div class="row-actions"><a class="secondary small" href="${viewUrl(x)}">View</a><button class="secondary small" data-do="sale-pdf" data-id="${x.document_id}">PDF</button></div>`;

    multiView("salesTable","sales-documents",rows,{
      table:r=>table([
        {label:'No.',key:'document_number',render:x=>`<a class="entity-link" href="${viewUrl(x)}">${esc(x.document_number||x.document_id)}</a>`},
        {label:'Type',key:'document_type',render:x=>status(x.document_type)},
        {label:'Customer',key:'',render:x=>esc(cust(x))},
        {label:'Date',key:'document_date',render:x=>date(x.document_date)},
        {label:'Due',key:'due_date',render:x=>x.due_date?date(x.due_date):'—'},
        {label:'Total',key:'gross_amount',cls:'money',render:x=>money(x.gross_amount)},
        {label:'Balance',key:'remaining_amount',cls:'money',render:x=>money(x.remaining_amount)},
        {label:'Status',key:'',render:x=>status(display(x))},
        {label:'Actions',key:'',render:actionsHtml}
      ],r),
      cards:r=>`<div class="entity-card-grid">${r.map(x=>`<article class="entity-card clickable" onclick="location.href='${viewUrl(x)}'"><div class="entity-card-head"><div class="entity-card-title"><h4>${esc(x.document_number||`#${x.document_id}`)}</h4><p>${esc(cust(x))}</p></div>${status(display(x))}</div><div class="entity-card-metrics"><div class="entity-card-metric"><span>Total</span><b>${money(x.gross_amount)}</b></div><div class="entity-card-metric"><span>Outstanding</span><b>${money(x.remaining_amount)}</b></div><div class="entity-card-metric"><span>Date</span><b>${date(x.document_date)}</b></div><div class="entity-card-metric"><span>${x.document_type==='INVOICE'?'Due':'Type'}</span><b>${x.document_type==='INVOICE'?(x.due_date?date(x.due_date):'—'):pretty(x.document_type)}</b></div></div><div class="entity-card-foot" onclick="event.stopPropagation()">${actionsHtml(x)}</div></article>`).join('')}</div>`,
      compact:r=>`<div class="compact-list">${r.map(x=>`<div class="compact-row clickable" onclick="location.href='${viewUrl(x)}'"><div class="compact-primary"><b>${esc(x.document_number||`#${x.document_id}`)}</b><small>${esc(cust(x))}</small></div><div class="compact-cell"><small>Total</small><b>${money(x.gross_amount)}</b></div><div class="compact-cell"><small>Balance</small><b>${money(x.remaining_amount)}</b></div><div class="compact-cell"><small>Status</small><b>${esc(pretty(display(x)))}</b></div><b>→</b></div>`).join('')}</div>`
    });
    bind();
  }catch(e){flash(e.message,"err")}
}

  async function finance(){
    root().innerHTML=pageHead("Finance","Transactions, owner capital and loans connected to automatic accounting.")+moduleKpis("finance",[{label:"Cash In",value:"…",note:"This month"},{label:"Cash Out",value:"…",note:"This month"},{label:"Net Cash Movement",value:"…",note:"This month"},{label:"Loan Balance",value:"…",note:"Outstanding principal"}])+`<div class="grid k3" style="margin-top:14px"><div id="transactions">${card("Transactions","Loading…")}</div><div id="capital">${card("Owner Capital","Loading…",btn("+ Capital","capital-new","primary"))}</div><div id="loans">${card("Loans","Loading…",btn("+ Loan","loan-new","primary"))}</div></div>`;
    actions["capital-new"]=()=>simpleCrudCreate("Add Capital",[{name:"amount",label:"Amount",type:"number",step:".01",required:true},{name:"contribution_date",label:"Date",type:"date",value:today()},{name:"received_to",label:"Received To",type:"select",options:["BANK","CASH"]},{name:"description",label:"Description",type:"textarea",span:true}],"/capital");
    actions["loan-new"]=()=>simpleCrudCreate("Create Loan",[{name:"loan_name",label:"Loan Name",required:true},{name:"lender",label:"Lender"},{name:"principal_amount",label:"Principal",type:"number",step:".01",required:true},{name:"interest_rate",label:"Interest Rate %",type:"number",step:".01"},{name:"start_date",label:"Start Date",type:"date",value:today()},{name:"term_months",label:"Term Months",type:"number"},{name:"received_to",label:"Received To",type:"select",options:["BANK","CASH"]},{name:"notes",label:"Notes",type:"textarea",span:true}],"/loans");
    bind();try{const [t,c,l]=await Promise.allSettled([api("/financial-transactions?limit=30"),api("/capital"),api("/loans?limit=30")]);document.getElementById("transactions").innerHTML=card("Recent Transactions",table([{label:"Date",key:"transaction_date",render:r=>date(r.transaction_date||r.date)},{label:"Type",key:"transaction_type"},{label:"Amount",key:"amount",cls:"money",render:r=>money(r.amount)},{label:"Status",key:"status",render:r=>status(r.status)},{label:"",key:"",render:r=>`<button class="secondary" onclick="SMEAIInline.openEntity('transaction',${r.transaction_id})">View</button>`}],unwrapList(t.value)));document.getElementById("capital").innerHTML=card("Owner Capital",table([{label:"Date",key:"contribution_date",render:r=>date(r.contribution_date)},{label:"Amount",key:"amount",cls:"money",render:r=>money(r.amount)},{label:"To",key:"received_to"}],unwrapList(c.value)),btn("+ Capital","capital-new","primary"));document.getElementById("loans").innerHTML=card("Loans",table([{label:"Loan",key:"loan_name"},{label:"Principal",key:"principal_amount",cls:"money",render:r=>money(r.principal_amount)},{label:"Outstanding",key:"outstanding_principal",cls:"money",render:r=>money(r.outstanding_principal)},{label:"Status",key:"status",render:r=>status(r.status)}],unwrapList(l.value)),btn("+ Loan","loan-new","primary"));bind()}catch(e){flash(e.message,"err")}
  }
  async function team(){
    root().innerHTML=pageHead("Team & Payroll","Business roles and payroll processing for your workforce.",btn("+ Payroll","payroll-new","primary"))+moduleKpis("team",[{label:"Team Members",value:"…",note:"Active users"},{label:"Employees",value:"…",note:"Employee roles"},{label:"This Month Payroll",value:"…",note:"Current period"},{label:"Average Payroll",value:"…",note:"Per payroll record"}])+`<div class="grid k2" style="margin-top:14px"><div id="teamList">${card("Business Users","Loading…")}</div><div id="payrollList">${card("Payroll","Loading…")}</div></div>`;
    actions["payroll-new"]=()=>simpleCrudCreate("Generate Payroll",[{name:"business_user_id",label:"Business User ID",type:"number",required:true},{name:"payperiod_start_date",label:"Period Start",type:"date",required:true},{name:"payperiod_end_date",label:"Period End",type:"date",required:true},{name:"basic_pay",label:"Basic Pay",type:"number",step:".01",value:0},{name:"overtime_pay",label:"Overtime",type:"number",step:".01",value:0},{name:"bonus_pay",label:"Bonus",type:"number",step:".01",value:0},{name:"deduction_pay",label:"Deductions",type:"number",step:".01",value:0}],"/payrolls");
    actions["payroll-approve"]=async(e,b)=>{try{await api(`/payrolls/${b.dataset.id}/approve`,{method:"POST"});flash("Payroll approved.");load()}catch(err){flash(err.message,"err")}};
    actions["payroll-pay"]=async(e,b)=>{try{await api(`/payrolls/${b.dataset.id}/pay`,{method:"POST",body:JSON.stringify({payment_date:today(),transaction_method:"BANK"})});flash("Payroll paid.");load()}catch(err){flash(err.message,"err")}};
    bind();try{const [u,p]=await Promise.all([api("/business-users?limit=100"),api("/payrolls?limit=100")]);document.getElementById("teamList").innerHTML=card("Business Users",table([{label:"User ID",key:"user_id"},{label:"Role",key:"role"},{label:"Status",key:"status",render:r=>status(r.status)}],unwrapList(u)));document.getElementById("payrollList").innerHTML=card("Payroll",table([{label:"Employee",key:"business_user_id"},{label:"Period",key:"",render:r=>`${date(r.payperiod_start_date)} – ${date(r.payperiod_end_date)}`},{label:"Total",key:"total_pay",cls:"money",render:r=>money(r.total_pay)},{label:"Status",key:"status",render:r=>status(r.status)},{label:"",key:"",render:r=>`${r.status==="PENDING"?`<button class="secondary" data-do="payroll-approve" data-id="${r.payroll_id}">Approve</button>`:""} ${r.status==="APPROVED"?`<button class="primary" data-do="payroll-pay" data-id="${r.payroll_id}">Pay</button>`:""}`}],unwrapList(p)));bind()}catch(e){flash(e.message,"err")}
  }
  async function assets(){
    root().innerHTML=pageHead("Assets","Track fixed assets, depreciation and disposal with automatic accounting.",btn("+ Asset","asset-new","primary"))+moduleKpis("assets",[{label:"Active Assets",value:"…",note:"Currently held"},{label:"Current Asset Value",value:"…",note:"Recorded value"},{label:"Added This Month",value:"…",note:"New assets"},{label:"Asset Purchases",value:"…",note:"This month"}])+card("Asset Register",`<div id="assetTable"></div>`);
    actions["asset-new"]=()=>simpleCrudCreate("Create Asset",[{name:"asset_name",label:"Asset Name",required:true},{name:"category",label:"Category"},{name:"purchase_date",label:"Purchase Date",type:"date",value:today(),required:true},{name:"purchase_cost",label:"Purchase Cost",type:"number",step:".01",required:true},{name:"depreciation_method",label:"Depreciation Method",value:"STRAIGHT_LINE"},{name:"useful_life_years",label:"Useful Life (Years)",type:"number"},{name:"funding_source",label:"Funding Source",type:"select",options:["BANK","CASH","ACCOUNTS_PAYABLE","LOAN_PAYABLE","OWNER_CAPITAL"]},{name:"description",label:"Description",type:"textarea",span:true}],"/assets");
    bind();try{const d=await api("/assets?limit=100");document.getElementById("assetTable").innerHTML=table([{label:"Asset",key:"asset_name"},{label:"Category",key:"category"},{label:"Purchase",key:"purchase_cost",cls:"money",render:r=>money(r.purchase_cost)},{label:"Current Value",key:"current_value",cls:"money",render:r=>money(r.current_value)},{label:"Status",key:"status",render:r=>status(r.status)}],unwrapList(d))}catch(e){flash(e.message,"err")}
  }
  async function accounting(){
    const yearStart=()=>`${new Date().getFullYear()}-01-01`;
    const sumValues=o=>Object.values(o||{}).reduce((sum,v)=>sum+(Number(v)||0),0);
    const equityPart=(equity,needle)=>{
      const key=Object.keys(equity||{}).find(k=>String(k).toLowerCase().includes(needle));
      return key?(Number(equity[key])||0):0;
    };
    const accountingOverviewShell=()=>`<section class="accounting-understand card" id="accountingOverview">
      <div class="section-head"><div><span class="eyebrow">Accounting Made Clear</span><h3>Understand your business position</h3><p>These figures come from POSTED accounting journals. Profit is calculated from income and expenses, then becomes part of owner&apos;s equity.</p></div><span class="pill">Year to date</span></div>
      <div class="accounting-overview-loading">Loading financial position…</div>
    </section>`;
    const renderAccountingOverview=(income,balance)=>{
      const host=document.getElementById("accountingOverview");if(!host)return;
      const assets=Number(balance?.total_assets||0);
      const liabilities=Number(balance?.total_liabilities||0);
      const equity=Number(balance?.total_equity||0);
      const capital=equityPart(balance?.equity,"owner capital");
      const drawingsSigned=equityPart(balance?.equity,"owner drawings");
      const drawings=Math.abs(Math.min(drawingsSigned,0)||drawingsSigned||0);
      const retained=equityPart(balance?.equity,"retained earnings");
      const knownBase=capital+retained+drawingsSigned;
      const otherEquity=sumValues(balance?.equity)-knownBase;
      const currentProfit=Number(balance?.current_period_profit||0);
      const totalIncome=Number(income?.total_revenue||0)+sumValues(income?.other_income);
      const totalExpenses=Number(income?.total_cost_of_sales||0)+Number(income?.total_operating_expenses||0)+sumValues(income?.finance_costs)+sumValues(income?.tax_expense);
      const netProfit=Number(income?.net_profit||0);
      const equationDifference=Number(balance?.difference??(assets-(liabilities+equity)))||0;
      const profitTone=netProfit>0?"good":netProfit<0?"bad":"";
      const balanceTone=Math.abs(equationDifference)<=0.01?"active":"pending";
      host.innerHTML=`
        <div class="section-head"><div><span class="eyebrow">Accounting Made Clear</span><h3>Understand your business position</h3><p>These figures come from POSTED accounting journals. Profit is calculated from income and expenses, then becomes part of owner&apos;s equity.</p></div><span class="pill">${esc(yearStart())} → ${esc(today())}</span></div>
        <div class="accounting-equation-block">
          <div class="accounting-equation-title"><div><b>1. Financial Position</b><small>What the business owns must be financed by what it owes plus what belongs to the owners.</small></div><span class="status ${balanceTone}">${Math.abs(equationDifference)<=0.01?"Balanced":"Review difference"}</span></div>
          <div class="accounting-equation-row accounting-equation-position" aria-label="Assets equals liabilities plus owner's equity">
            <article class="accounting-number-card"><span>Assets</span><strong>${money(assets)}</strong><small>Resources owned / controlled</small></article>
            <div class="accounting-operator">=</div>
            <article class="accounting-number-card"><span>Liabilities</span><strong>${money(liabilities)}</strong><small>Amounts the business owes</small></article>
            <div class="accounting-operator">+</div>
            <article class="accounting-number-card emphasis"><span>Owner&apos;s Equity</span><strong>${money(equity)}</strong><small>Owner&apos;s share of the business</small></article>
          </div>
          <div class="accounting-equation-note"><b>${money(assets)}</b> = <b>${money(liabilities)}</b> + <b>${money(equity)}</b>${Math.abs(equationDifference)>0.01?` <span class="warn">(difference ${money(equationDifference)})</span>`:""}</div>
        </div>

        <div class="accounting-equation-block profit-block">
          <div class="accounting-equation-title"><div><b>2. Profit</b><small>This is the clearest way to understand whether the business earned more than it spent.</small></div><span class="pill">Year to date</span></div>
          <div class="accounting-equation-row accounting-equation-profit" aria-label="Income minus expenses equals profit">
            <article class="accounting-number-card"><span>Total Income</span><strong>${money(totalIncome)}</strong><small>Revenue + other income</small></article>
            <div class="accounting-operator">−</div>
            <article class="accounting-number-card"><span>Total Expenses</span><strong>${money(totalExpenses)}</strong><small>Cost of sales + operating + finance + tax</small></article>
            <div class="accounting-operator">=</div>
            <article class="accounting-number-card ${profitTone} emphasis"><span>${netProfit<0?"Net Loss":"Net Profit"}</span><strong>${money(netProfit)}</strong><small>${netProfit<0?"Expenses are greater than income":"Income remaining after expenses"}</small></article>
          </div>
          <div class="accounting-equation-note"><b>${money(totalIncome)}</b> − <b>${money(totalExpenses)}</b> = <b class="${profitTone}">${money(netProfit)}</b></div>
        </div>

        <div class="accounting-profit-bridge">
          <div class="accounting-bridge-copy"><span class="eyebrow">How the two equations connect</span><h4>Profit increases Owner&apos;s Equity</h4><p>Do not treat <b>Assets − (Liabilities + Capital)</b> as the formal profit calculation. That shortcut only works in a very simple case with no drawings, retained earnings or other equity. SMEGROW calculates profit from the Income Statement and then includes it in equity on the Balance Sheet.</p></div>
          <div class="accounting-bridge-flow">
            <div><span>Income − Expenses</span><b>${money(netProfit)}</b><small>Current-year profit / loss</small></div>
            <i>→</i>
            <div><span>Included in Equity</span><b>${money(currentProfit)}</b><small>Balance Sheet current-period profit</small></div>
            <i>→</i>
            <div><span>Assets − Liabilities</span><b>${money(assets-liabilities)}</b><small>Equals total Owner&apos;s Equity</small></div>
          </div>
          <div class="accounting-equity-formula"><b>Owner&apos;s Equity</b><span>=</span><span>Capital</span><span>+</span><span>Retained Earnings</span><span>+</span><span>Current Profit / Loss</span><span>−</span><span>Drawings</span>${Math.abs(otherEquity)>0.01?`<span>+</span><span>Other Equity</span>`:""}</div>
          <div class="accounting-equity-breakdown">
            <div><span>Owner Capital</span><b>${money(capital)}</b></div>
            <div><span>Retained Earnings</span><b>${money(retained)}</b></div>
            <div><span>Current Profit / Loss</span><b class="${currentProfit>=0?"good":"bad"}">${money(currentProfit)}</b></div>
            <div><span>Drawings</span><b>${drawings?`− ${money(drawings)}`:money(0)}</b></div>
            ${Math.abs(otherEquity)>0.01?`<div><span>Other Equity</span><b>${money(otherEquity)}</b></div>`:""}
            <div class="total"><span>Total Owner&apos;s Equity</span><b>${money(equity)}</b></div>
          </div>
        </div>
        <div class="accounting-posted-note"><b>Why might values be zero?</b><span>Formal accounting statements use POSTED journals. Review pending items in Journal Inbox if operational sales or expenses exist but accounting values are still zero.</span></div>`;
    };
    const loadAccountingOverview=async()=>{
      const host=document.getElementById("accountingOverview");if(!host)return;
      try{
        const [income,balance]=await Promise.all([
          api(`/accounting/reports/income-statement?start_date=${yearStart()}&end_date=${today()}`),
          api(`/accounting/reports/balance-sheet?as_of_date=${today()}`)
        ]);
        renderAccountingOverview(income,balance);
      }catch(e){
        host.innerHTML=`<div class="section-head"><div><span class="eyebrow">Accounting Made Clear</span><h3>Understand your business position</h3></div></div><div class="empty">${esc(e.message||"Accounting summary is unavailable.")}</div>`;
      }
    };
    root().innerHTML=pageHead("Accounting","Understand the accounting equation and profit first, then review journals, accounts and formal statements.",btn("Accounting Reports","acct-reports","primary")+btn("Seed Accounts","acct-seed","secondary"))+accountingOverviewShell()+moduleKpis("accounting",[{label:"This Month Revenue",value:"…",note:"Current month"},{label:"Gross Profit",value:"…",note:"Current month"},{label:"Operating Expenses",value:"…",note:"Approved / paid"},{label:"Operating Result",value:"…",note:"Gross profit less expenses"}])+`<div class="tabs" style="margin-top:14px"><button class="tab active" data-tab="coa">Chart of Accounts</button><button class="tab" data-tab="inbox">Journal Inbox</button><button class="tab" data-tab="trial">Trial Balance</button><button class="tab" data-tab="income">Income Statement</button><button class="tab" data-tab="balance">Balance Sheet</button><button class="tab" data-tab="cash">Cash Flow</button></div><div id="acctPane" class="card">Loading…</div>`;
    actions["acct-reports"]=()=>{location.href="/reports?tab=standard"};
    actions["acct-seed"]=async()=>{try{await api("/accounting/chart-of-accounts/seed",{method:"POST"});flash("Default chart of accounts seeded.");showAcct("coa")}catch(e){flash(e.message,"err")}};
    const journalLinesTable=j=>table([
      {label:"Account",key:"",render:r=>`<b>${esc(r.account_code||"")}</b><br><small>${esc(r.account_name||"")}</small>`},
      {label:"Description",key:"description"},
      {label:"Debit",key:"debit",cls:"money",render:r=>money(r.debit)},
      {label:"Credit",key:"credit",cls:"money",render:r=>money(r.credit)}
    ],j.lines||[],"No journal lines found.");
    const openJournalReview=async id=>{try{
      const j=await api(`/accounting/journals/${id}`);
      const pending=String(j.confirmation_status||"").toUpperCase()==="PENDING_CONFIRMATION";
      modal(`Journal #${j.journal_id}`,`<div class="grid k3" style="margin-bottom:14px"><article class="card kpi"><span>Status</span><strong>${status(j.status)}</strong><small>${esc(pretty(j.confirmation_status||""))}</small></article><article class="card kpi"><span>Total Debit</span><strong>${money(j.total_debit)}</strong><small>${j.balanced?"Balanced journal":"Needs correction"}</small></article><article class="card kpi"><span>Total Credit</span><strong>${money(j.total_credit)}</strong><small>${date(j.entry_date)}</small></article></div><div class="detail-grid"><div><span class="muted">Source</span><b>${esc(pretty(j.reference_type||"MANUAL"))}${j.reference_id!=null?` #${esc(j.reference_id)}`:""}</b></div><div><span class="muted">Entry date</span><b>${date(j.entry_date)}</b></div><div class="span2"><span class="muted">Description</span><b>${esc(j.description||"No description")}</b></div></div><div class="section-head" style="margin-top:18px"><div><h3>Debit & Credit Lines</h3><p>Confirm that accounts and amounts are correct before posting.</p></div></div>${journalLinesTable(j)}${pending?`<div class="form-actions"><button type="button" class="danger" data-do="acct-journal-reject" data-id="${j.journal_id}">Reject</button><button type="button" class="primary" data-do="acct-journal-confirm" data-id="${j.journal_id}" ${j.balanced?"":"disabled"}>Confirm & Post</button></div>`:`<div class="form-actions"><span class="muted">This journal is no longer awaiting confirmation.</span></div>`}`,"Accounting Review");
      bind();
    }catch(e){flash(e.message,"err")}};
    actions["acct-journal-view"]=(e,b)=>openJournalReview(Number(b.dataset.id));
    actions["acct-journal-confirm"]=async(e,b)=>{const id=Number(b.dataset.id);if(!confirm(`Post journal #${id}? Once posted, it will affect the ledger and financial reports.`))return;try{const j=await api(`/accounting/inbox/${id}/confirm`,{method:"POST"});SME.closeModal();flash(`Journal #${id} posted successfully.`);await showAcct("inbox");await Promise.all([loadModuleMetrics("accounting"),loadAccountingOverview()])}catch(err){flash(err.message,"err")}};
    actions["acct-journal-reject"]=(e,b)=>{const id=Number(b.dataset.id);modal(`Reject Journal #${id}`,`<form id="journalRejectForm"><label>Reason for rejection<textarea name="reason" rows="4" maxlength="1000" placeholder="Explain why this journal should not be posted" required></textarea></label><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="danger" type="submit">Reject Journal</button></div></form>`,"Accounting Review");document.getElementById("journalRejectForm").onsubmit=async ev=>{ev.preventDefault();const reason=new FormData(ev.target).get("reason")?.trim();try{await api(`/accounting/inbox/${id}/reject`,{method:"POST",body:JSON.stringify({reason})});SME.closeModal();flash(`Journal #${id} rejected.`);await showAcct("inbox");await Promise.all([loadModuleMetrics("accounting"),loadAccountingOverview()])}catch(err){flash(err.message,"err")}}};
    bind();document.querySelectorAll(".tab").forEach(t=>t.onclick=()=>{document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));t.classList.add("active");showAcct(t.dataset.tab)});showAcct("coa");loadAccountingOverview();
    async function showAcct(tab){const p=document.getElementById("acctPane");p.innerHTML="Loading…";try{
      if(tab==="coa"){const d=await api("/accounting/chart-of-accounts");p.innerHTML=table([{label:"Code",key:"account_code"},{label:"Account",key:"account_name"},{label:"Type",key:"account_type"},{label:"Normal",key:"normal_balance"},{label:"Status",key:"is_active",render:r=>status(r.is_active===false?"INACTIVE":"ACTIVE")}],unwrapList(d))}
      if(tab==="inbox"){
        const d=await api("/accounting/inbox?limit=100"), rows=unwrapList(d);
        const total=rows.reduce((a,r)=>a+Number(r.total_debit||0),0);
        p.innerHTML=`<div class="section-head"><div><h3>Journal Review Inbox</h3><p>${rows.length} draft${rows.length===1?"":"s"} awaiting accounting review.</p></div><div class="actions"><span class="pill">${rows.length} Pending</span><span class="pill">${money(total)}</span></div></div>`+
          table([
            {label:"Journal",key:"journal_id",render:r=>`#${r.journal_id}`},
            {label:"Date",key:"entry_date",render:r=>date(r.entry_date)},
            {label:"Source",key:"reference_type",render:r=>esc(pretty(r.reference_type||"MANUAL"))},
            {label:"Description",key:"description"},
            {label:"Debit",key:"total_debit",cls:"money",render:r=>money(r.total_debit)},
            {label:"Credit",key:"total_credit",cls:"money",render:r=>money(r.total_credit)},
            {label:"Balance",key:"balanced",render:r=>r.balanced?`<span class="status active">Balanced</span>`:`<span class="status rejected">Unbalanced</span>`},
            {label:"Review",key:"confirmation_status",render:r=>status(r.confirmation_status||r.status)},
            {label:"Actions",key:"",render:r=>`<div class="row-actions"><button class="secondary small" data-do="acct-journal-view" data-id="${r.journal_id}">Review</button><button class="primary small" data-do="acct-journal-confirm" data-id="${r.journal_id}" ${r.balanced?"":"disabled title='Journal must balance before posting'"}>Post</button><button class="danger small" data-do="acct-journal-reject" data-id="${r.journal_id}">Reject</button></div>`}
          ], rows, "No journals are waiting for review. Posted entries are already included in accounting reports.");
        bind();
      }
      if(tab==="trial"){const d=await api(`/accounting/trial-balance?as_of_date=${today()}`);p.innerHTML=`<div class="section-head"><h3>Trial Balance — ${today()}</h3></div>`+table([{label:"Code",key:"account_code"},{label:"Account",key:"account_name"},{label:"Debit",key:"debit",cls:"money",render:r=>money(r.debit||r.debit_balance)},{label:"Credit",key:"credit",cls:"money",render:r=>money(r.credit||r.credit_balance)}],d.accounts||d.lines||unwrapList(d))}
      if(tab==="income"){const d=await api(`/accounting/reports/income-statement?start_date=${monthStart()}&end_date=${today()}`);p.innerHTML=statement("Income Statement",d)}
      if(tab==="balance"){const d=await api(`/accounting/reports/balance-sheet?as_of_date=${today()}`);p.innerHTML=statement("Statement of Financial Position",d)}
      if(tab==="cash"){const d=await api(`/accounting/reports/cash-flow?start_date=${monthStart()}&end_date=${today()}`);p.innerHTML=statement("Cash Flow Statement",d)}
    }catch(e){p.innerHTML=`<div class="empty">${esc(e.message)}</div>`}}
    function statement(title,d){const walk=(o,depth=0)=>Object.entries(o||{}).filter(([,v])=>typeof v==="number"||typeof v==="string").map(([k,v])=>typeof v==="number"?`<div style="display:flex;justify-content:space-between;padding:${7}px ${depth*12}px;border-bottom:1px solid var(--line)"><span>${pretty(k)}</span><b>${money(v)}</b></div>`:"").join("");return `<div style="max-width:820px;margin:auto"><div style="text-align:center"><h2>${title}</h2><p>${state.businessName}</p></div>${Object.entries(d||{}).map(([k,v])=>typeof v==="object"&&v?`<h3>${pretty(k)}</h3>${walk(v,1)}`:typeof v==="number"?`<div style="display:flex;justify-content:space-between;padding:9px 0"><b>${pretty(k)}</b><b>${money(v)}</b></div>`:"").join("")}</div>`}
  }
  async function tax(){
    root().innerHTML=pageHead("Tax","Manage tax definitions, registrations, calculations, payment records and effective-dated Sri Lankan tax rules.",btn("Check IRD Updates","tax-check","secondary"))+moduleKpis("tax",[{label:"Tax Outstanding",value:"…",note:"Open obligations"},{label:"Paid This Month",value:"…",note:"Tax payments"},{label:"Due Next 30 Days",value:"…",note:"Upcoming obligations"},{label:"Overdue",value:"…",note:"Past due"}])+`<div class="grid k2" style="margin-top:14px"><div id="taxMaster">${card("Taxes","Loading…")}</div><div id="taxPayments">${card("Tax Payments","Loading…")}</div></div><div class="grid k2" style="margin-top:14px"><article class="card"><div class="section-head"><h3>Tax Calculator</h3></div><form id="taxCalc"><div class="form-grid"><label>Tax Code<input name="tax_code" value="VAT"></label><label>Transaction Date<input name="transaction_date" type="date" value="${today()}"></label><label>Amount<input name="amount" type="number" step=".01"></label><label>Direction<select name="tax_direction"><option>OUTPUT</option><option>INPUT</option></select></label></div><button class="primary" type="submit">Calculate</button></form><div id="taxResult"></div></article><article class="card"><div class="section-head"><h3>Update Candidates</h3></div><div id="taxUpdates"></div></article></div>`;
    actions["tax-check"]=async()=>{try{await api("/tax-engine/updates/check",{method:"POST"});flash("Official tax sources checked.");load()}catch(e){flash(e.message,"err")}};bind();
    document.getElementById("taxCalc").onsubmit=async e=>{e.preventDefault();const p=Object.fromEntries(new FormData(e.target));p.amount=Number(p.amount);p.reference_type="MANUAL_CHECK";p.reference_id=Date.now()%1000000000;p.tax_status="STANDARD";p.business_activity="GENERAL";p.is_tax_inclusive=false;try{const d=await api("/tax-engine/calculate",{method:"POST",body:JSON.stringify(p)});document.getElementById("taxResult").innerHTML=`<div class="metric-list" style="margin-top:15px"><div><span>Taxable Amount</span><b>${money(d.taxable_amount)}</b></div><div><span>Rate</span><b>${d.rate_percentage}%</b></div><div><span>Tax</span><b>${money(d.tax_amount)}</b></div><div><span>Total</span><b>${money(d.total_with_tax)}</b></div></div>`}catch(err){flash(err.message,"err")}};
    try{const [t,p,u]=await Promise.allSettled([api("/taxes"),api("/tax-payment-records"),api("/tax-engine/updates/candidates")]);document.getElementById("taxMaster").innerHTML=card("Taxes",table([{label:"Code",key:"tax_code"},{label:"Tax",key:"tax_name"},{label:"Type",key:"tax_type"},{label:"Status",key:"is_active",render:r=>status(r.is_active===false?"INACTIVE":"ACTIVE")}],unwrapList(t.value)));document.getElementById("taxPayments").innerHTML=card("Tax Payments",table([{label:"Period",key:"",render:r=>`${date(r.period_start)} – ${date(r.period_end)}`},{label:"Due",key:"amount_due",cls:"money",render:r=>money(r.amount_due)},{label:"Paid",key:"amount_paid",cls:"money",render:r=>money(r.amount_paid)},{label:"Status",key:"status",render:r=>status(r.status)}],unwrapList(p.value)));document.getElementById("taxUpdates").innerHTML=table([{label:"Source",key:"document_title"},{label:"Tax",key:"tax_code"},{label:"Status",key:"status",render:r=>status(r.status)}],unwrapList(u.value))}catch(e){}
  }
  async function analytics(){
    root().innerHTML=pageHead("Analytics","Sales, profit, product, customer and inventory performance calculated from the authenticated business's live records.")+kpis([{label:"Sales",value:"…",note:"Period revenue"},{label:"Profit",value:"…",note:"Gross profit"},{label:"Orders",value:"…",note:"Sales documents"},{label:"Customers",value:"…",note:"Customer base"}])+`<div class="grid k2" style="margin-top:14px"><article class="card"><div class="section-head"><div><h3>Sales Trend</h3></div></div><div id="salesTrend" class="chart dashboard-chart"><div class="dashboard-chart-loading">Loading business sales…</div></div></article><article class="card"><div class="section-head"><h3>Top Products</h3></div><div id="anaProducts"></div></article></div><div class="grid k2" style="margin-top:14px"><article class="card"><div class="section-head"><h3>Most Profitable Products</h3></div><div id="profitProducts"></div></article><article class="card"><div class="section-head"><h3>Customer Performance</h3></div><div id="customerPerf"></div></article></div>`;

    const [o,t,p,c,tr]=await Promise.allSettled([
      api("/analytics/overview"),
      api("/analytics/top-products?limit=10"),
      api("/analytics/most-profitable-products?limit=10"),
      api("/analytics/customer-performance?limit=10"),
      api("/analytics/sales-trend?group_by=month")
    ]);

    if(o.status==="fulfilled"){
      const x=o.value||{},ks=document.querySelectorAll(".kpi strong");
      if(ks[0])ks[0].textContent=money(x.total_sales??x.sales??x.revenue??0);
      if(ks[1])ks[1].textContent=money(x.gross_profit??x.profit??0);
      if(ks[2])ks[2].textContent=String(x.total_orders??x.order_count??0);
      if(ks[3])ks[3].textContent=String(x.total_customers??x.customer_count??0);
    }

    if(tr.status==="fulfilled"){
      renderDashboardSalesTrend(tr.value,"salesTrend");
    }else{
      const host=document.getElementById("salesTrend");
      if(host){
        host.className="chart dashboard-chart dashboard-chart-empty";
        host.innerHTML=`<div class="dashboard-empty-state"><b>Sales trend unavailable</b><span>${esc(tr.reason?.message||"Unable to load sales trend for this business.")}</span></div>`;
      }
    }

    const pc=[{label:"Product",key:"",render:r=>esc(r.product_name||r.name||"Item")},{label:"Revenue",key:"",cls:"money",render:r=>money(r.revenue??r.sales??r.total_sales??0)}];
    document.getElementById("anaProducts").innerHTML=t.status==="fulfilled"?table(pc,unwrapList(t.value),"No sold products yet for this business."):`<div class="dashboard-empty-state"><b>Top products unavailable</b><span>${esc(t.reason?.message||"Unable to load product analytics.")}</span></div>`;
    document.getElementById("profitProducts").innerHTML=p.status==="fulfilled"?table([{label:"Product",key:"",render:r=>esc(r.product_name||r.name||"Item")},{label:"Profit",key:"",cls:"money",render:r=>money(r.gross_profit??r.profit??0)}],unwrapList(p.value),"No product profit data yet."):`<div class="dashboard-empty-state"><b>Profit analytics unavailable</b><span>${esc(p.reason?.message||"Unable to load profit analytics.")}</span></div>`;
    document.getElementById("customerPerf").innerHTML=c.status==="fulfilled"?table([{label:"Customer",key:"",render:r=>esc(r.customer_name||r.name||"Customer")},{label:"Spent",key:"",cls:"money",render:r=>money(r.total_spent??r.revenue??0)}],unwrapList(c.value),"No customer sales data yet."):`<div class="dashboard-empty-state"><b>Customer analytics unavailable</b><span>${esc(c.reason?.message||"Unable to load customer analytics.")}</span></div>`;
  }

  async function ai(){
    if(window.SMEAIExplanation?.mountHub) return window.SMEAIExplanation.mountHub();
    root().innerHTML=pageHead("AI Overview","The latest business suggestions already appear inside each SMEGROW page.");
  }
  async function notifications(){
    root().innerHTML=pageHead("Notifications","Operational alerts for stock, overdue invoices, tax obligations and business risks.",btn("Generate Alerts","notify-generate","primary"))+card("Notification Center",`<div id="noteList"></div>`);
    actions["notify-generate"]=async()=>{try{await api("/notifications/generate",{method:"POST"});flash("Notifications refreshed.");load()}catch(e){flash(e.message,"err")}};actions["notify-read"]=async(e,b)=>{try{await api(`/notifications/${b.dataset.id}/read`,{method:"PATCH"});load()}catch(e){flash(e.message,"err")}};bind();try{const d=await api("/notifications");document.getElementById("noteList").innerHTML=table([{label:"Alert",key:"title"},{label:"Type",key:"notification_type"},{label:"Severity",key:"severity",render:r=>status(r.severity)},{label:"Created",key:"created_at",render:r=>date(r.created_at)},{label:"",key:"",render:r=>`<button class="secondary" data-do="notify-read" data-id="${r.notification_id}">Read</button>`}],unwrapList(d));bind()}catch(e){flash(e.message,"err")}
  }
  async function reports(){
    const types=["income-statement","balance-sheet","cash-flow","sales","inventory","expenses","tax","customers"];
    root().innerHTML=pageHead("Reports & Export","Generate business reports and export them as PDF or Excel.")+`<div class="grid k3">${types.map(t=>`<article class="card"><span class="eyebrow">Report</span><h3>${pretty(t)}</h3><p style="color:var(--muted)">Export the current business ${pretty(t).toLowerCase()} report.</p><div class="actions"><button class="secondary report-dl" data-type="${t}" data-format="xlsx">Excel</button><button class="primary report-dl" data-type="${t}" data-format="pdf">PDF</button></div></article>`).join("")}</div>`;
    document.querySelectorAll(".report-dl").forEach(b=>b.onclick=async()=>{const t=b.dataset.type,f=b.dataset.format;try{const q=["balance-sheet"].includes(t)?`?as_of_date=${today()}`:`?start_date=${monthStart()}&end_date=${today()}`;await download(`/reports/${t}/${f}${q}`,`${t}.${f==="xlsx"?"xlsx":"pdf"}`)}catch(e){flash(e.message,"err")}});
  }
  async function settings(){
    root().innerHTML=pageHead("Settings & Backup","Session information, backend connectivity, backup and restore tools.")+`<div class="grid k2"><article class="card"><div class="section-head"><h3>Current Session</h3></div><div id="sessionInfo">Loading…</div></article><article class="card"><div class="section-head"><h3>Backup & Restore</h3><button class="primary" data-do="backup-create">Create Backup</button></div><div id="backupList">Loading…</div></article></div>`;
    actions["backup-create"]=async()=>{try{await api("/backups",{method:"POST"});flash("Business backup created.");load()}catch(e){flash(e.message,"err")}};bind();try{const [s,b]=await Promise.all([api("/security/session"),api("/backups")]);document.getElementById("sessionInfo").innerHTML=`<div class="metric-list"><div><span>Session Type</span><b>${esc(s.session_type)}</b></div><div><span>Login Method</span><b>${esc(pretty(s.login_method||"—"))}</b></div><div><span>Status</span><b>${s.is_active===false?"Inactive":"Active"}</b></div><div><span>Expires</span><b>${date(s.expires_at)}</b></div></div>`;document.getElementById("backupList").innerHTML=table([{label:"File",key:"filename"},{label:"Created",key:"created_at",render:r=>date(r.created_at)},{label:"",key:"",render:r=>`<button class="secondary" onclick="SME.download('/backups/${encodeURIComponent(r.filename)}','${esc(r.filename)}')">Download</button>`}],unwrapList(b))}catch(e){flash(e.message,"err")}
  }
  const loaders={dashboard,business,customers,suppliers,inventory,expenses,sales,finance,team,assets,accounting,tax,analytics,ai,notifications,reports,settings};
  async function load(){if(loaders[state.page])await loaders[state.page]();if(["dashboard","sales","inventory","customers","suppliers","expenses","finance","accounting","assets","tax","team"].includes(state.page))await loadModuleMetrics(state.page);bind()}
  document.addEventListener("DOMContentLoaded",()=>setTimeout(load,0));
  return {load,openStockBatch};
})();
window.SMEPages=SMEPages;
