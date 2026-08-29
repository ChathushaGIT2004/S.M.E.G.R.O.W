const SMEAIInline = (() => {
  const { api, esc, money, modal, state, pretty, assetUrl, status: statusBadge } = SME;
  const PAGE_DOMAIN = {
    dashboard:"business", sales:"sales", inventory:"inventory", suppliers:"suppliers",
    expenses:"expenses", finance:"finance", accounting:"accounting", customers:"customers"
  };
  const DOMAIN_META = {
    business:{title:"Business Companion",subtitle:"A quiet second look at your current business activity and the next useful action."},
    sales:{title:"Sales Companion",subtitle:"A quick second opinion beside your sales work—not a separate AI screen."},
    inventory:{title:"Stock Companion",subtitle:"Helpful stock context while you review products, prices and replenishment."},
    suppliers:{title:"Supplier Companion",subtitle:"Delivery context placed beside supplier and purchase-order work."},
    expenses:{title:"Expense Companion",subtitle:"Spending context beside the expense register, with only the items worth noticing."},
    finance:{title:"Finance Companion",subtitle:"A compact view of cash movement and activity that may deserve attention."},
    accounting:{title:"Accounting Companion",subtitle:"Plain-language context beside your accounting statements and journals."},
    customers:{title:"Customer Companion",subtitle:"Customer patterns and follow-up ideas beside your CRM work."}
  };
  let language = localStorage.getItem("smegrow_ai_explanation_language") || "en";

  function ensureCss(){
    if(document.querySelector('link[data-ai-inline]')) return;
    const l=document.createElement('link');l.rel='stylesheet';l.href='/assets/css/ai-inline.css';l.dataset.aiInline='1';document.head.appendChild(l);
  }
  const dateTime=v=>{if(!v)return"No saved AI update yet";try{return new Date(v).toLocaleString('en-LK',{dateStyle:'medium',timeStyle:'short'})}catch{return String(v)}};
  const dateOnly=v=>{if(!v)return '—';try{return new Date(`${String(v).slice(0,10)}T12:00:00`).toLocaleDateString('en-LK',{dateStyle:'medium'})}catch{return String(v)}};
  function fmt(v,unit){
    if(v===null||v===undefined||v==='')return '—';
    if(String(unit||'').toUpperCase()==='LKR')return money(v);
    if(typeof v==='number')return `${Number(v).toLocaleString('en-LK',{maximumFractionDigits:2})}${unit?` ${esc(unit)}`:''}`;
    return `${esc(v)}${unit?` ${esc(unit)}`:''}`;
  }
  async function automation(domain){
    const [latest,status]=await Promise.all([
      api(`/ai-insights/automation/latest/${encodeURIComponent(domain)}`).catch(()=>null),
      api('/ai-insights/automation/status').catch(()=>null)
    ]);return {latest,status};
  }
  function severityTag(severity){
    const s=String(severity||'INFO').toUpperCase();
    return s==='HIGH'||s==='MEDIUM'?'<span class="ai-tag alert">AI Alert</span>':'<span class="ai-tag">AI</span>';
  }
  function metricBlock(metrics=[]){
    const visible=metrics.filter(m=>m && m.value!==null && m.value!==undefined && m.value!=='').slice(0,4);
    if(!visible.length)return '';
    return `<div class="ai-inline-metrics">${visible.map(m=>`<div class="ai-inline-metric"><span>${esc(m.label)}</span><strong>${fmt(m.value,m.unit)} <span class="ai-tag ai-cell-tag">AI</span></strong>${m.note?`<small>${esc(m.note)}</small>`:''}</div>`).join('')}</div>`;
  }
  function recommendationBlock(items=[]){
    const safe=(items||[]).filter(Boolean).slice(0,3);
    if(!safe.length)return `<div class="ai-inline-note">No urgent action is suggested right now. Keep reviewing your normal business activity.</div>`;
    return `<div class="ai-inline-suggestions">${safe.map(x=>`<div class="ai-inline-suggestion"><span class="ai-tag suggestion">AI Suggestion</span><p>${esc(x)}</p></div>`).join('')}</div>`;
  }
  function sideTitle(domain){
    const map={
      business:'What SMEGROW suggests',
      sales:'Suggested next sales steps',
      inventory:'Suggested stock actions',
      suppliers:'Suggested supplier actions',
      expenses:'Suggested expense actions',
      finance:'Suggested finance actions',
      accounting:'Helpful accounting note',
      customers:'Suggested customer actions'
    };
    return map[domain] || 'Suggested next steps';
  }
  function eventPlanning(auto){
    const insights=auto?.latest?.insights||[];
    const insight=insights.find(x=>String(x?.prediction_type||'').toUpperCase()==='EVENT_AWARE_PLANNING');
    return insight?.prediction_result||null;
  }
  function eventBlock(domain,auto){
    if(!['business','sales','inventory'].includes(domain))return '';
    const plan=eventPlanning(auto);if(!plan?.available)return '';
    const event=plan.primary_event||(plan.events||[])[0];if(!event)return '';
    const days=Number(event.days_until_event||0);
    const when=event.phase==='ACTIVE'?'Happening now':days===0?'Starts today':days===1?'Starts tomorrow':`In ${days} days`;
    const change=event.expected_sales_change_percent;
    const products=(plan.product_adjustments||[]).filter(x=>Number(x.additional_stock_needed||0)>0).slice(0,3);
    const hold=(plan.product_adjustments||[]).filter(x=>['DO_NOT_INCREASE','HOLD_OR_REDUCE'].includes(String(x.action||''))).slice(0,2);
    const impact=String(event.impact_level||'MEDIUM').toUpperCase();
    return `<div class="ai-event-card ${impact==='HIGH'?'high':''}">
      <div class="ai-event-top">
        <span class="ai-tag ${impact==='HIGH'||impact==='MEDIUM'?'alert':''}">${impact==='HIGH'||impact==='MEDIUM'?'AI Alert':'AI'}</span>
        <span class="ai-event-when">${esc(when)}</span>
      </div>
      <h4>${esc(event.event_name||'Upcoming business event')}</h4>
      <p>${esc(pretty(event.phase||'UPCOMING'))} · ${esc(pretty(event.impact_level||'MEDIUM'))} expected relevance for this business</p>
      <div class="ai-event-metrics">
        ${change!==null&&change!==undefined?`<div><span>Sales around this period</span><b>${Number(change)>=0?'+':''}${Number(change).toFixed(1)}%</b><small>vs recent daily average</small></div>`:''}
        <div><span>Products to prepare</span><b>${Number(plan.products_needing_increase||0)}</b><small>${Number(plan.total_additional_units||0).toLocaleString('en-LK')} suggested units</small></div>
      </div>
      ${products.length?`<div class="ai-event-products">${products.map(x=>`<div><span>${esc(x.item_name||'Product')}</span><b>+${Number(x.additional_stock_needed||0).toLocaleString('en-LK')} units</b><small>Order by ${esc(x.suggested_order_date||'soon')}</small></div>`).join('')}</div>`:''}
      ${hold.length?`<div class="ai-event-hold"><b>Do not increase automatically</b><span>${hold.map(x=>esc(x.item_name||'Product')).join(', ')}</span></div>`:''}
      <small class="ai-event-note">Planning estimate based on upcoming event context, forecast demand, current stock and supplier timing.</small>
    </div>`;
  }

  function inlineHtml(domain,result,auto){
    const meta=DOMAIN_META[domain]||{title:'Business Companion',subtitle:'Helpful business context based on the latest available information.'};
    const access=auto?.latest?.access||auto?.status?.access||{};
    const premium=Boolean(access.on_demand_ai);
    const last=auto?.latest?.latest_generated_at;
    const schedule=access.scheduled_ai
      ? `${pretty(access.schedule_cadence||'scheduled')} automatic update`
      : 'Scheduled AI updates are not enabled on this plan';
    const metrics=metricBlock(result?.metrics||[]);
    const suggestions=recommendationBlock(result?.recommendations||[]);
    return `<section class="ai-inline-card" data-ai-domain="${esc(domain)}">
      <div class="ai-inline-head">
        <div class="ai-inline-title">
          ${severityTag(result?.severity)}
          <h3>${esc(meta.title)}</h3>
          <p>${esc(meta.subtitle)}</p>
        </div>
        <label class="ai-language-control">
          <span>Language</span>
          <select data-ai-language>
            <option value="en" ${language==='en'?'selected':''}>English</option>
            <option value="si" ${language==='si'?'selected':''}>සිංහල</option>
            <option value="ta" ${language==='ta'?'selected':''}>தமிழ்</option>
          </select>
        </label>
      </div>

      ${eventBlock(domain,auto)}

      ${metrics?`<div class="ai-rail-section">
        <div class="ai-rail-kicker"><span class="ai-tag">AI</span><b>What stands out</b></div>
        ${metrics}
      </div>`:''}

      ${result?.explanation?`<div class="ai-rail-section">
        <div class="ai-rail-kicker"><span class="ai-tag">AI</span><b>Why it matters here</b></div>
        <div class="ai-inline-text">${esc(result.explanation).replace(/\n/g,'<br>')}</div>
      </div>`:''}

      <div class="ai-rail-section">
        <div class="ai-rail-kicker"><span class="ai-tag suggestion">AI Suggestion</span><b>${esc(sideTitle(domain))}</b></div>
        ${suggestions}
      </div>

      <div class="ai-inline-foot">
        <div><b>Updated:</b> ${esc(dateTime(last))}<br><small>${esc(schedule)}</small></div>
        <div class="ai-inline-refresh">
          ${premium
            ? `<button class="secondary" data-ai-refresh="${esc(domain)}">↻ Refresh Suggestions</button><small>Premium instant refresh</small>`
            : `<small>Scheduled suggestions stay available here. Premium adds instant refresh.</small>`}
        </div>
      </div>
    </section>`;
  }

  async function loadInto(domain,host){
    if(!host)return;
    host.innerHTML='<div class="ai-inline-loading">Loading helpful page guidance…</div>';
    try{
      const [result,auto]=await Promise.all([api(`/analytics/explain/${encodeURIComponent(domain)}?language=${encodeURIComponent(language)}`),automation(domain)]);
      host.innerHTML=inlineHtml(domain,result,auto);
      host.querySelector('[data-ai-language]')?.addEventListener('change',e=>{language=e.target.value;localStorage.setItem('smegrow_ai_explanation_language',language);loadInto(domain,host)});
      host.querySelector('[data-ai-refresh]')?.addEventListener('click',async e=>{
        const b=e.currentTarget;b.disabled=true;b.textContent='Refreshing…';
        try{await api(`/ai-insights/automation/refresh/${encodeURIComponent(domain)}`,{method:'POST'});await loadInto(domain,host)}catch(err){SME.flash(err.message,'err');b.disabled=false;b.textContent='↻ Refresh AI Suggestions'}
      });
    }catch(err){host.innerHTML=`<div class="ai-inline-empty">AI guidance is not available right now. ${esc(err.message||'')}</div>`}
  }
  function findHost(){
    const root=document.getElementById('pageRoot');
    if(!root)return null;

    let shell=root.querySelector(':scope > .context-shell');
    if(!shell){
      const head=root.querySelector(':scope > .page-head');
      const nodes=[...root.children].filter(n=>n!==head);

      shell=document.createElement('div');
      shell.className='context-shell';

      const main=document.createElement('div');
      main.className='context-main';

      const rail=document.createElement('aside');
      rail.className='context-ai-rail';
      rail.setAttribute('aria-label','SMEGROW AI suggestions');

      nodes.forEach(n=>main.appendChild(n));
      shell.append(main,rail);

      if(head)head.insertAdjacentElement('afterend',shell);
      else root.appendChild(shell);
    }

    const rail=shell.querySelector('.context-ai-rail');
    let host=rail.querySelector('#aiInlinePanel');
    if(!host){
      host=document.createElement('div');
      host.id='aiInlinePanel';
      host.className='ai-inline-wrap';
      rail.appendChild(host);
    }
    return host;
  }

  async function mountPage(){
    ensureCss();
    const domain=PAGE_DOMAIN[state.page];if(!domain)return;
    const host=findHost();if(host)await loadInto(domain,host);
  }
  function scalar(obj,...keys){for(const k of keys){if(obj && obj[k]!==undefined && obj[k]!==null && obj[k]!=='')return obj[k]}return null}
  function entityMatch(latest,kind,id){
    const idKeys={product:['inventory_id','product_id','item_id'],supplier:['supplier_id'],customer:['customer_id'],invoice:['document_id','sales_document_id','invoice_id'],quotation:['document_id','sales_document_id','quotation_id'],expense:['expense_id'],transaction:['transaction_id','financial_transaction_id']}[kind]||[];
    const arrays=['product_adjustments','items','recommendations','suppliers','customers','transactions','anomalies','results','products'];
    for(const insight of latest?.insights||[]){
      const r=insight.prediction_result||{};
      for(const key of arrays){
        const a=Array.isArray(r[key])?r[key]:[];
        const match=a.find(x=>idKeys.some(k=>String(x?.[k])===String(id)));
        if(match)return match;
      }
    }return null;
  }
  async function entitySupport(domain,kind,id){
    const [auto,explain]=await Promise.all([automation(domain),api(`/analytics/explain/${domain}?language=${encodeURIComponent(language)}`).catch(()=>null)]);
    return {auto,explain,matched:entityMatch(auto.latest,kind,id)};
  }
  function premiumFooter(domain,support,reopen){
    const access=support?.auto?.latest?.access||support?.auto?.status?.access||{};
    const last=support?.auto?.latest?.latest_generated_at;
    return `<div class="ai-inline-foot"><div><b>AI updated:</b> ${esc(dateTime(last))}</div><div>${access.on_demand_ai?`<button class="secondary" id="entityAiRefresh">↻ Refresh Suggestions</button>`:'<small>Premium users can refresh suggestions instantly.</small>'}</div></div>`;
  }
  function genericSuggestion(kind,record,matched,support){
    if(kind==='product'){
      const stock=Number(scalar(record,'current_stock')||0), reorder=Number(scalar(record,'dynamic_reorder_level')??scalar(matched,'dynamic_reorder_point','reorder_point','recommended_reorder_point')??scalar(record,'reorder_level')??0);
      if(matched?.event_name){
        const needed=Number(matched.additional_stock_needed||0);
        const action=String(matched.action||'').toUpperCase();
        if(needed>0)return `${matched.event_name} is approaching. Based on expected demand, current stock and supplier timing, about ${needed.toLocaleString('en-LK')} additional unit(s) may be needed. Aim to order by ${matched.suggested_order_date||'the suggested preparation date'}.`;
        if(['DO_NOT_INCREASE','HOLD_OR_REDUCE'].includes(action))return `${matched.event_name} is approaching, but this product should not be increased automatically. ${matched.rationale||'Current movement or expected demand does not justify extra stock.'}`;
        return `${matched.event_name} is approaching, but current stock is already sufficient for the latest event-period estimate. No extra seasonal stock is suggested right now.`;
      }
      const cls=scalar(matched,'movement_class','classification');
      const qty=scalar(matched,'recommended_order_quantity','recommended_quantity');
      if(cls==='SLOW_MOVING'||cls==='DEAD_STOCK')return `This product is currently ${pretty(cls).toLowerCase()}. Avoid increasing stock until demand improves${qty!==null?`; the latest suggested order quantity is ${qty}`:''}.`;
      if(reorder && stock<=reorder)return `Current stock is close to or below the recommended reorder level. Consider replenishing before available stock becomes insufficient.`;
      return `Current stock appears sufficient based on the latest available inventory signals. Continue monitoring demand before placing another order.`;
    }
    if(kind==='invoice'){
      const outstanding=Number(scalar(record,'remaining_amount','balance_due','remaining','outstanding_amount')||0);
      return outstanding>0?`${money(outstanding)} remains outstanding on this invoice. Consider following up before extending additional credit.`:'This invoice does not currently show an outstanding balance.';
    }
    if(kind==='quotation')return 'Check product availability and current stock commitments before converting this quotation into an invoice.';
    if(kind==='supplier'){
      const days=scalar(matched,'predicted_lead_time_days','lead_time_days');
      return days!==null?`The latest delivery estimate is about ${days} days. Use this timing when planning replenishment.`:'Continue recording actual delivery dates so supplier timing recommendations become more useful.';
    }
    if(kind==='customer'){
      const outstanding=Number(scalar(record,'outstanding_balance','total_outstanding')||0);
      return outstanding>0?`This customer currently has ${money(outstanding)} outstanding. Review the balance before increasing credit exposure.`:'Use purchase frequency and feedback trends to maintain the customer relationship.';
    }
    if(kind==='expense')return 'Compare this expense with the current month and its category total. Review unusually large or unexpected expenses before approval.';
    if(kind==='transaction')return 'Review this transaction if it differs significantly from normal business activity. An unusual transaction does not automatically mean fraud.';
    return support?.explain?.explanation||'Review the latest business information before making a decision.';
  }
  function matchedMetrics(kind,m){
    if(!m)return '';
    const defs={
      product:[['Upcoming Event','event_name'],['Movement','movement_class'],['Event Target','event_aware_target_stock'],['Additional Stock','additional_stock_needed'],['Order By','suggested_order_date'],['Lead Time','predicted_lead_time_days']],
      supplier:[['Expected Delivery','predicted_lead_time_days'],['Uncertainty','lead_time_uncertainty_days'],['Confidence','confidence']],
      customer:[['Segment','segment'],['Score','crm_score'],['Sentiment','sentiment']],
      transaction:[['Risk','risk_level'],['Score','anomaly_score'],['Reason','reason']]
    }[kind]||[];
    const vals=defs.map(([label,key])=>[label,m[key]]).filter(([,v])=>v!==undefined&&v!==null&&v!=='');
    if(!vals.length)return '';
    return `<div class="ai-inline-metrics">${vals.slice(0,6).map(([l,v])=>`<div class="ai-inline-metric"><span>${esc(l)}</span><strong>${typeof v==='number'?Number(v).toLocaleString('en-LK',{maximumFractionDigits:2}):esc(pretty(v))} <span class="ai-tag">AI</span></strong></div>`).join('')}</div>`;
  }
  async function openProductPage(id){
    ensureCss();
    const root=document.getElementById('pageRoot');
    if(!root)return;
    const inventoryBack=()=>window.SMEPages?.load?.();
    root.innerHTML=SME.pageHead('Product View','Review one inventory item, its current pricing, profitability, images and stock batches in one clean workspace.')+
      `<main class="inventory-editor-page product-view-page"><section class="inventory-editor-card"><div class="ai-inline-loading">Loading product and stock history…</div></section></main>`;
    try{
      const [record,support,stockData,supplierData]=await Promise.all([
        api(`/inventories/${id}`),
        entitySupport('inventory','product',id),
        api(`/stock-movements/inventory/${id}?limit=500`).catch(()=>({items:[]})),
        api('/suppliers?limit=500').catch(()=>({items:[]}))
      ]);
      const stockRows=Array.isArray(stockData)?stockData:(stockData?.items||[]);
      const stockBatches=stockRows.filter(x=>String(x.movement_type||'').toUpperCase()==='IN')
        .sort((a,b)=>String(b.movement_date||b.created_at||'').localeCompare(String(a.movement_date||a.created_at||'')));
      const supplierRows=Array.isArray(supplierData)?supplierData:(supplierData?.items||[]);
      const supplierMap=Object.fromEntries(supplierRows.map(x=>[Number(x.supplier_id),x.supplier_name||x.name||`Supplier ${x.supplier_id}`]));
      const title=record.name||`Product #${id}`;
      const physical=String(record.inventory_type||'').toUpperCase()!=='SERVICE';
      const itemStatus=String(record.status||'ACTIVE').toUpperCase();
      const canStock=physical && itemStatus==='ACTIVE';
      const statusHelp={
        ACTIVE:'Available for normal sales, stock and planning workflows.',
        INACTIVE:'Temporarily unavailable. History is kept, but new stock should not be added until reactivated.',
        ARCHIVED:'Retired from normal use. Historical stock, pricing and reports remain available.'
      };
      const images=Array.isArray(record.images)?record.images:[];
      const primary=images.find(x=>x.is_primary)||images[0]||null;
      const latest=stockBatches[0]||null;
      const currentPrice=record.current_price||record.price?.current||{};
      const retail=currentPrice.selling_price??latest?.selling_price??null;
      const wholesale=currentPrice.wholesale_price??latest?.wholesale_price??null;
      const cost=currentPrice.cost_price??latest?.unit_cost??null;
      const retailProfit=(retail!=null&&cost!=null)?Number(retail)-Number(cost):null;
      const retailMargin=(retailProfit!=null&&Number(retail)>0)?retailProfit/Number(retail)*100:null;
      const wholesaleProfit=(wholesale!=null&&cost!=null)?Number(wholesale)-Number(cost):null;
      const wholesaleMargin=(wholesaleProfit!=null&&Number(wholesale)>0)?wholesaleProfit/Number(wholesale)*100:null;
      const inventoryType=pretty(record.inventory_type||'Inventory item');
      const serial=record.serial_number||record.sku||'';
      const costLabels={
        purchase_or_material_cost:'Purchase / Raw Material',labour_cost:'Labour',utilities_cost:'Utilities',transport_cost:'Transport',packaging_cost:'Packaging',
        machine_or_production_cost:'Machine / Production',storage_cost:'Storage',wastage_cost:'Wastage / Loss',tax_or_duty_cost:'Tax / Duty',other_cost:'Other Cost'
      };
      const batchCards=stockBatches.map((x,index)=>{
        const snap=x.pricing_snapshot||{};
        const breakdown=x.cost_breakdown||{};
        const supplier=x.supplier_id?esc(supplierMap[Number(x.supplier_id)]||`Supplier ${x.supplier_id}`):'Internal / not specified';
        const costs=Object.entries(costLabels).filter(([key])=>Number(breakdown[key]||0)>0)
          .map(([key,label])=>`<div><span>${esc(label)}</span><b>${money(breakdown[key])}</b></div>`).join('');
        return `<details class="product-stock-batch" ${index===0?'open':''}>
          <summary>
            <div class="stock-batch-main"><span class="stock-batch-index">Batch ${stockBatches.length-index}</span><b>${dateOnly(x.movement_date||x.created_at)}</b><small>${esc(pretty(x.source_type||'Stock In'))}</small></div>
            <div class="stock-batch-summary-metrics">
              <div><span>Qty Added</span><b>${Number(x.stock_amount||0).toLocaleString('en-LK')}</b></div>
              <div><span>Unit Cost</span><b>${x.unit_cost!=null?money(x.unit_cost):'—'}</b></div>
              <div><span>Retail Price</span><b>${x.selling_price!=null?money(x.selling_price):'—'}</b></div>
              <div><span>Wholesale Price</span><b>${x.wholesale_price!=null?money(x.wholesale_price):'—'}</b></div>
            </div>
          </summary>
          <div class="stock-batch-detail">
            <div class="stock-batch-detail-grid">
              <div><span>Supplier</span><b>${supplier}</b></div>
              <div><span>Total Batch Cost</span><b>${x.total_batch_cost!=null?money(x.total_batch_cost):'—'}</b></div>
              <div><span>Retail Profit / Unit</span><b>${snap.profit_per_unit!=null?money(snap.profit_per_unit):'—'}</b></div>
              <div><span>Retail Margin</span><b>${snap.gross_margin_percent!=null?`${Number(snap.gross_margin_percent).toLocaleString('en-LK',{maximumFractionDigits:2})}%`:'—'}</b></div>
              <div><span>Wholesale Profit / Unit</span><b>${snap.wholesale_profit_per_unit!=null?money(snap.wholesale_profit_per_unit):'—'}</b></div>
              <div><span>Wholesale Margin</span><b>${snap.wholesale_gross_margin_percent!=null?`${Number(snap.wholesale_gross_margin_percent).toLocaleString('en-LK',{maximumFractionDigits:2})}%`:'—'}</b></div>
              <div><span>Stock After Movement</span><b>${Number(x.available_stock||0).toLocaleString('en-LK')}</b></div>
              <div><span>Retail Batch Profit</span><b>${snap.estimated_batch_gross_profit!=null?money(snap.estimated_batch_gross_profit):'—'}</b></div>
            </div>
            ${costs?`<div class="stock-batch-costs"><h5>Batch Cost Breakdown</h5><div class="stock-batch-cost-grid">${costs}</div></div>`:''}
            ${x.remarks?`<div class="stock-batch-note"><span>Notes</span><p>${esc(x.remarks)}</p></div>`:''}
          </div>
        </details>`;
      }).join('');
      const emptyBatches=Number(record.current_stock||0)>0
        ? `<div class="stock-batch-empty warning"><b>${Number(record.current_stock||0).toLocaleString('en-LK')} units are currently recorded</b><p>No detailed stock-batch history is available for this opening balance. Add future stock from this product page to preserve batch cost and price history.</p></div>`
        : `<div class="stock-batch-empty"><b>No stock batches yet</b><p>Add initial stock to start cost, retail-price, wholesale-price and profitability history.</p></div>`;
      const gallery=images.length?images.map(img=>`<div class="product-gallery-item ${img.is_primary?'primary':''}"><img src="${esc(assetUrl(img.url))}" alt="${esc(img.alt||title)}"><div class="product-gallery-actions">${img.is_primary?'<span class="status active">Primary</span>':`<button type="button" class="secondary" data-product-primary="${esc(img.image_id||'')}">Set Primary</button>`}<button type="button" class="ghost" data-product-remove="${esc(img.image_id||'')}">Remove</button></div></div>`).join(''):'<div class="empty">No product images yet.</div>';
      const matched=support?.matched;
      const suggestion=genericSuggestion('product',record,matched,support);
      root.innerHTML=SME.pageHead('Product View','One item, its prices, stock history and planning information in one workspace.')+`<main class="inventory-editor-page product-view-page">
        <section class="inventory-editor-card product-view-hero">
          <div class="product-view-hero-main">
            ${primary?.url?`<img class="product-view-main-image" src="${esc(assetUrl(primary.url))}" alt="${esc(primary.alt||title)}">`:`<div class="product-view-avatar">${esc(String(title).slice(0,2).toUpperCase())}</div>`}
            <div class="product-view-title"><span class="eyebrow">${esc(inventoryType)}</span><h2>${esc(title)}</h2><p>${serial?`SKU / Serial: ${esc(serial)}`:'Inventory item'}</p><div class="product-view-status-line">${statusBadge(itemStatus)}</div></div>
          </div>
          <div class="product-view-actions"><button type="button" class="secondary" id="productViewBack">← Back to Inventory</button>${canStock?`<button type="button" class="primary" id="productViewAddStock">+ Add Stock</button>`:''}</div>
        </section>

        <div class="product-view-grid product-view-primary-grid">
          <section class="inventory-editor-card product-info-section">
            <div class="inventory-editor-heading compact"><div><span class="eyebrow">Product details</span><h3>Product Information</h3><p>The main information recorded for this inventory item.</p></div></div>
            <div class="product-info-grid">
              <div><span>Product Name</span><b>${esc(record.name||'—')}</b></div>
              <div><span>Item Type</span><b>${esc(inventoryType)}</b></div>
              <div><span>SKU / Serial</span><b>${esc(serial||'—')}</b></div>
              <div><span>Reorder Level</span><b>${Number(record.reorder_level||0).toLocaleString('en-LK')}</b></div>
              <div class="product-info-wide"><span>Description</span><b>${esc(record.description||'No description added.')}</b></div>
              <div><span>Created</span><b>${record.created_at?dateOnly(record.created_at):'—'}</b></div>
              <div><span>Last Updated</span><b>${record.updated_at?dateOnly(record.updated_at):'—'}</b></div>
            </div>
          </section>

          <section class="inventory-editor-card product-status-section">
            <div class="inventory-editor-heading compact"><div><span class="eyebrow">Availability</span><h3>Item Status</h3><p>Status controls whether this item can be used in normal operations. It does not remove its history.</p></div></div>
            <div class="product-status-workspace product-status-workspace-compact">
              <label><span>Status</span><select id="productStatusSelect"><option value="ACTIVE" ${itemStatus==='ACTIVE'?'selected':''}>Active</option><option value="INACTIVE" ${itemStatus==='INACTIVE'?'selected':''}>Inactive</option><option value="ARCHIVED" ${itemStatus==='ARCHIVED'?'selected':''}>Archived</option></select></label>
              <div class="product-status-help" id="productStatusHelp">${esc(statusHelp[itemStatus]||statusHelp.ACTIVE)}</div>
              <button type="button" class="secondary" id="productStatusSave" disabled>Update Status</button>
            </div>
            ${physical&&!canStock?`<div class="note warning product-status-warning">This item is ${esc(pretty(itemStatus))}. Reactivate it before adding another stock batch.</div>`:''}
          </section>
        </div>

        <section class="product-view-kpis">
          <article><span>Current Stock</span><b>${Number(record.current_stock||0).toLocaleString('en-LK')}</b><small>${physical?'Available quantity':'Service item'}</small></article>
          <article><span>Retail Price</span><b>${retail!=null?money(retail):'—'}</b><small>${retailMargin!=null?`${retailMargin.toFixed(2)}% gross margin`:'Current item price'}</small></article>
          <article><span>Wholesale Price</span><b>${wholesale!=null?money(wholesale):'—'}</b><small>${wholesaleMargin!=null?`${wholesaleMargin.toFixed(2)}% gross margin`:'Optional bulk price'}</small></article>
          <article><span>Latest Unit Cost</span><b>${cost!=null?money(cost):'—'}</b><small>${stockBatches.length?`${stockBatches.length} recorded batch${stockBatches.length===1?'':'es'}`:'No batch cost yet'}</small></article>
          <article><span>Reorder Level</span><b>${Number(record.reorder_level||0).toLocaleString('en-LK')}</b><small>Base reorder threshold</small></article>
        </section>

        <div class="product-view-grid">
          <section class="inventory-editor-card">
            <div class="inventory-editor-heading compact"><div><span class="eyebrow">Pricing & profitability</span><h3>Current Product Economics</h3><p>Current item prices compared with the latest available unit cost.</p></div></div>
            <div class="product-pricing-report">
              <div><span>Latest Unit Cost</span><b>${cost!=null?money(cost):'—'}</b></div>
              <div><span>Retail Price</span><b>${retail!=null?money(retail):'—'}</b></div>
              <div><span>Retail Profit / Unit</span><b>${retailProfit!=null?money(retailProfit):'—'}</b></div>
              <div><span>Retail Margin</span><b>${retailMargin!=null?`${retailMargin.toFixed(2)}%`:'—'}</b></div>
              <div><span>Wholesale Price</span><b>${wholesale!=null?money(wholesale):'—'}</b></div>
              <div><span>Wholesale Profit / Unit</span><b>${wholesaleProfit!=null?money(wholesaleProfit):'—'}</b></div>
              <div><span>Wholesale Margin</span><b>${wholesaleMargin!=null?`${wholesaleMargin.toFixed(2)}%`:'—'}</b></div>
              <div><span>Current Stock Value</span><b>${cost!=null?money(Number(cost)*Number(record.current_stock||0)):'—'}</b></div>
            </div>
          </section>

          <section class="inventory-editor-card">
            <div class="inventory-editor-heading compact"><div><span class="eyebrow">Media</span><h3>Product Images</h3><p>The primary image appears in inventory cards and sales selection.</p></div></div>
            <div class="product-gallery product-view-gallery">${gallery}</div>
            <form id="productImageUploadForm" class="product-upload-row product-view-upload"><input name="file" type="file" accept="image/png,image/jpeg,image/webp" required><input name="alt" placeholder="Image description (optional)"><label class="check-card"><input name="is_primary" type="checkbox" ${images.length?'':'checked'}><span>Primary</span></label><button class="secondary" type="submit">Upload Image</button></form>
            <small class="muted">PNG, JPG or WEBP · maximum 5 MB.</small>
          </section>
        </div>

        ${physical?`<section class="inventory-editor-card product-view-stock-section">
          <div class="inventory-editor-heading"><div><span class="eyebrow">Stock history</span><h3>Stock Batches</h3><p>Every incoming batch keeps its own cost, retail price, wholesale price and profitability snapshot.</p></div>${canStock?`<button type="button" class="primary" id="productViewAddStockInline">+ Add Stock</button>`:`<span class="inventory-editor-badge">${esc(pretty(itemStatus))}</span>`}</div>
          <div class="product-stock-overview">
            <div><span>Current Available</span><b>${Number(record.current_stock||0).toLocaleString('en-LK')}</b></div>
            <div><span>Recorded Batches</span><b>${stockBatches.length.toLocaleString('en-LK')}</b></div>
            <div><span>Latest Unit Cost</span><b>${latest?.unit_cost!=null?money(latest.unit_cost):'—'}</b></div>
            <div><span>Latest Retail</span><b>${latest?.selling_price!=null?money(latest.selling_price):'—'}</b></div>
            <div><span>Latest Wholesale</span><b>${latest?.wholesale_price!=null?money(latest.wholesale_price):'—'}</b></div>
          </div>
          <div class="product-stock-batches">${stockBatches.length?batchCards:emptyBatches}</div>
        </section>`:''}

        <div class="product-view-grid product-view-insight-grid">
          <section class="inventory-editor-card">
            <div class="inventory-editor-heading compact"><div><span class="eyebrow">Planning</span><h3>Current Product Plan <span class="ai-tag">AI</span></h3><p>Latest demand, reorder and stock-cover planning values.</p></div></div>
            <div class="product-pricing-report">
              <div><span>Demand / Day</span><b>${record.predicted_daily_demand!=null?Number(record.predicted_daily_demand).toLocaleString('en-LK',{maximumFractionDigits:2}):'—'}</b></div>
              <div><span>Dynamic Reorder</span><b>${record.dynamic_reorder_level!=null?Number(record.dynamic_reorder_level).toLocaleString('en-LK'):'—'}</b></div>
              <div><span>Safety Stock</span><b>${record.safety_stock!=null?Number(record.safety_stock).toLocaleString('en-LK'):'—'}</b></div>
              <div><span>Target Stock</span><b>${record.target_stock!=null?Number(record.target_stock).toLocaleString('en-LK'):'—'}</b></div>
              <div><span>Suggested Order</span><b>${Math.max(Number(record.recommended_order_quantity||0),Number(record.event_stock_adjustment||0)).toLocaleString('en-LK')}</b></div>
              <div><span>Stock Cover</span><b>${record.stock_cover_days!=null?`${Number(record.stock_cover_days).toLocaleString('en-LK',{maximumFractionDigits:1})} days`:'—'}</b></div>
            </div>
            ${record.next_event_name?`<div class="ai-inline-note product-view-event"><b>${esc(record.next_event_name)}</b>${record.next_event_date?` · ${esc(record.next_event_date)}`:''}${record.suggested_order_date?`<br>Suggested order by: <b>${esc(record.suggested_order_date)}</b>`:''}</div>`:''}
          </section>

          <section class="inventory-editor-card">
            <div class="inventory-editor-heading compact"><div><span class="eyebrow">Business guidance</span><h3>Product Suggestion <span class="ai-tag suggestion">AI Suggestion</span></h3><p>Read-only guidance based on the latest available product information.</p></div><button type="button" class="secondary" id="productViewAiRefresh">↻ Refresh Suggestions</button></div>
            ${matchedMetrics('product',matched)}<div class="ai-inline-note"><p>${esc(suggestion)}</p></div>
            ${support?.explain?.recommendations?.length?`<div class="ai-inline-suggestions">${support.explain.recommendations.slice(0,2).map(x=>`<div class="ai-inline-suggestion"><span class="ai-tag suggestion">AI Suggestion</span><p>${esc(x)}</p></div>`).join('')}</div>`:''}
            ${premiumFooter('inventory',support)}
          </section>
        </div>

        <div class="inventory-editor-actions product-view-bottom-actions"><button type="button" class="secondary" id="productViewBackBottom">← Back to Inventory</button>${canStock?`<button type="button" class="primary" id="productViewAddStockBottom">+ Add Stock</button>`:''}</div>
      </main>`;

      const goBack=()=>inventoryBack();
      ['productViewBack','productViewBackBottom'].forEach(key=>document.getElementById(key)?.addEventListener('click',goBack));
      ['productViewAddStock','productViewAddStockInline','productViewAddStockBottom'].forEach(key=>document.getElementById(key)?.addEventListener('click',async()=>{await window.SMEPages?.openStockBatch?.(id)}));
      const statusSelect=document.getElementById('productStatusSelect');
      const statusSave=document.getElementById('productStatusSave');
      const statusHelpEl=document.getElementById('productStatusHelp');
      statusSelect?.addEventListener('change',()=>{
        const next=String(statusSelect.value||'ACTIVE').toUpperCase();
        if(statusHelpEl)statusHelpEl.textContent=statusHelp[next]||statusHelp.ACTIVE;
        if(statusSave)statusSave.disabled=next===itemStatus;
      });
      statusSave?.addEventListener('click',async()=>{
        const next=String(statusSelect?.value||itemStatus).toUpperCase();
        if(next===itemStatus)return;
        const wording=next==='ARCHIVED'?'archive':next==='INACTIVE'?'make inactive':'reactivate';
        if(!confirm(`Do you want to ${wording} ${title}? Its existing stock and history will be kept.`))return;
        statusSave.disabled=true;statusSave.textContent='Updating…';
        try{
          await api(`/inventories/${id}`,{method:'PATCH',body:JSON.stringify({status:next})});
          SME.flash(`Item status changed to ${pretty(next)}.`);
          await openProductPage(id);
        }catch(err){SME.flash(err.message,'err');statusSave.disabled=false;statusSave.textContent='Update Status'}
      });
      document.getElementById('productImageUploadForm')?.addEventListener('submit',async e=>{
        e.preventDefault();const form=e.currentTarget;const fd=new FormData(form);if(!fd.get('file')?.size)return;
        fd.set('is_primary',form.elements.is_primary.checked?'true':'false');const b=form.querySelector('button[type=submit]');b.disabled=true;b.textContent='Uploading…';
        try{await api(`/inventories/${id}/images/upload`,{method:'POST',body:fd});SME.flash('Product image uploaded.');await openProductPage(id)}catch(err){SME.flash(err.message,'err');b.disabled=false;b.textContent='Upload Image'}
      });
      document.querySelectorAll('[data-product-primary]').forEach(b=>b.addEventListener('click',async()=>{try{await api(`/inventories/${id}/images/${encodeURIComponent(b.dataset.productPrimary)}/primary`,{method:'POST'});await openProductPage(id)}catch(err){SME.flash(err.message,'err')}}));
      document.querySelectorAll('[data-product-remove]').forEach(b=>b.addEventListener('click',async()=>{if(!confirm('Remove this product image?'))return;try{await api(`/inventories/${id}/images/${encodeURIComponent(b.dataset.productRemove)}`,{method:'DELETE'});await openProductPage(id)}catch(err){SME.flash(err.message,'err')}}));
      document.getElementById('productViewAiRefresh')?.addEventListener('click',async e=>{const b=e.currentTarget;b.disabled=true;b.textContent='Refreshing…';try{await api('/ai-insights/automation/refresh/inventory',{method:'POST'});await openProductPage(id)}catch(err){SME.flash(err.message,'err');b.disabled=false;b.textContent='↻ Refresh Suggestions'}});
    }catch(err){
      root.innerHTML=SME.pageHead('Product View','Unable to load this inventory item.')+`<main class="inventory-editor-page product-view-page"><section class="inventory-editor-card"><div class="empty">${esc(err.message)}</div><div class="inventory-editor-actions"><button type="button" class="secondary" id="productViewBackError">← Back to Inventory</button></div></section></main>`;
      document.getElementById('productViewBackError')?.addEventListener('click',inventoryBack);
    }
  }

  async function openEntity(kind,id){
    ensureCss();
    if(kind==='product')return openProductPage(id);
    const cfg={
      product:{domain:'inventory',path:null,title:'Product View'},
      invoice:{domain:'sales',path:`/sales-documents/${id}`,title:'Invoice View'},
      quotation:{domain:'sales',path:`/sales-documents/${id}`,title:'Quotation View'},
      supplier:{domain:'suppliers',path:`/suppliers/${id}`,title:'Supplier View'},
      customer:{domain:'customers',path:`/customers/${id}`,title:'Customer View'},
      expense:{domain:'expenses',path:`/expenses/${id}`,title:'Expense View'},
      transaction:{domain:'finance',path:`/financial-transactions/${id}`,title:'Transaction View'}
    }[kind];
    if(!cfg)return;
    modal(cfg.title,'<div class="ai-inline-loading">Loading record and latest suggestions…</div>',kind==='transaction'?'Financial Activity':'Record');
    try{
      const recordPromise = kind==='product'
        ? api(`/inventories/${id}`)
        : kind==='customer'
          ? Promise.all([api(cfg.path),api(`/customers/${id}/crm`).catch(()=>({}))]).then(([c,crm])=>({...c,...crm}))
          : api(cfg.path);
      const stockPromise=kind==='product'?api(`/stock-movements/inventory/${id}?limit=500`).catch(()=>({items:[]})):Promise.resolve({items:[]});
      const supplierPromise=kind==='product'?api('/suppliers?limit=500').catch(()=>({items:[]})):Promise.resolve({items:[]});
      const [record,support,stockData,supplierData]=await Promise.all([recordPromise,entitySupport(cfg.domain,kind,id),stockPromise,supplierPromise]);
      const m=support.matched;
      const stockRows=kind==='product'?(Array.isArray(stockData)?stockData:(stockData?.items||[])):[];
      const stockBatches=stockRows.filter(x=>String(x.movement_type||'').toUpperCase()==='IN').sort((a,b)=>String(b.movement_date||b.created_at||'').localeCompare(String(a.movement_date||a.created_at||'')));
      const supplierRows=Array.isArray(supplierData)?supplierData:(supplierData?.items||[]);
      const supplierMap=Object.fromEntries(supplierRows.map(x=>[Number(x.supplier_id),x.supplier_name||x.name||`Supplier ${x.supplier_id}`]));
      const title=scalar(record,'name','customer_name','supplier_name','document_number','expense_description','reference_no')||`${pretty(kind)} #${id}`;
      document.getElementById('modalTitle').textContent=title;
      const pairs=[];
      const add=(label,...keys)=>{const v=scalar(record,...keys);if(v!==null)pairs.push([label,v])};
      if(kind==='product'){
        add('Type','inventory_type');add('Current Stock','current_stock');add('Base Reorder Level','reorder_level');add('Status','status');
        if(record.current_price?.selling_price!=null)pairs.push(['Selling Price',record.current_price.selling_price]);
        if(record.current_price?.cost_price!=null)pairs.push(['Cost Price',record.current_price.cost_price]);
      }
      if(kind==='invoice'||kind==='quotation'){
        add('Type','document_type','type');
        const customerName=record.customer_name||record.customer_snapshot?.name||record.customer_snapshot?.customer_name;
        if(customerName)pairs.push(['Customer',customerName]);
        add('Document Date','document_date','issue_date');add('Due Date','due_date');add('Total','gross_amount','total_amount','total');add('Paid','paid_amount');add('Outstanding','remaining_amount','balance_due','remaining');add('Status','display_status','document_status','status');
      }
      if(kind==='supplier'){add('Category','category');add('Contact','contact_person');add('Phone','contact_number');add('Status','status')}
      if(kind==='customer'){
        add('Phone','contact_number');add('Email','email');add('Status','status');add('Segment','segment','customer_segment');add('Total Spend','total_spent');add('Orders','total_orders');add('Outstanding','total_outstanding','outstanding_balance');
      }
      if(kind==='expense'){add('Date','expense_date');add('Category','expense_type');add('Amount','expense_amount');add('Status','status')}
      if(kind==='transaction'){add('Date','transaction_date','date');add('Type','transaction_type');add('Amount','amount');add('Status','status');add('Reference','reference_no','reference_type')}
      const lines=(kind==='invoice'||kind==='quotation')&&(record.lines||[]).length?`<div class="card" style="margin-top:12px"><div class="section-head"><div><h3>Items</h3><p>Frozen product names, prices and images from when this document was created.</p></div></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Item</th><th>Qty</th><th>Unit Price</th><th>Total</th></tr></thead><tbody>${record.lines.map(x=>{const img=x.image_snapshot?.url?`<img class="invoice-line-thumb" src="${esc(assetUrl(x.image_snapshot.url))}" alt="">`:'';return `<tr><td><div class="table-entity">${img}<div><b>${esc(x.item_name||'Item')}</b>${x.description?`<small>${esc(x.description)}</small>`:''}</div></div></td><td>${esc(x.quantity)}</td><td>${money(x.unit_price||0)}</td><td>${money(x.total_amount||0)}</td></tr>`}).join('')}</tbody></table></div></div>`:'';
      const productImages=kind==='product'?(record.images||[]):[];
      const primary=productImages.find(x=>x.is_primary)||productImages[0];
      const productHero=kind==='product'?`<div class="product-detail-hero">${primary?.url?`<img class="product-detail-main-image" src="${esc(assetUrl(primary.url))}" alt="${esc(primary.alt||title)}">`:`<div class="product-detail-avatar">${esc(String(title).slice(0,2).toUpperCase())}</div>`}<div><h3>${esc(title)}</h3><p>${esc(pretty(record.inventory_type||'Inventory item'))}${record.serial_number?` · ${esc(record.serial_number)}`:''}</p></div></div>`:'';
      const productGallery=kind==='product'?`<div class="product-media-panel"><div class="section-head"><div><h3>Product Images</h3><p>Upload up to six product photos. The primary image appears in cards, sales selection and new documents.</p></div></div><div class="product-gallery">${productImages.length?productImages.map(img=>`<div class="product-gallery-item ${img.is_primary?'primary':''}"><img src="${esc(assetUrl(img.url))}" alt="${esc(img.alt||title)}"><div class="product-gallery-actions">${img.is_primary?'<span class="status active">Primary</span>':`<button class="secondary" data-product-primary="${esc(img.image_id||'')}">Set Primary</button>`}<button class="ghost" data-product-remove="${esc(img.image_id||'')}">Remove</button></div></div>`).join(''):'<div class="empty">No product images yet.</div>'}</div><form id="productImageUploadForm" class="product-upload-row"><input name="file" type="file" accept="image/png,image/jpeg,image/webp" required><input name="alt" placeholder="Image description (optional)"><label class="check-card"><input name="is_primary" type="checkbox" ${productImages.length?'':'checked'}><span>Primary</span></label><button class="secondary" type="submit">Upload Image</button></form><small class="muted">PNG, JPG or WEBP · maximum 5 MB.</small></div>`:'';
      const productStockBatches=kind==='product'?(()=>{
        const physical=String(record.inventory_type||'').toUpperCase()!=='SERVICE';
        const latest=stockBatches[0]||null;
        const latestCost=latest?.unit_cost!=null?money(latest.unit_cost):'—';
        const latestSelling=latest?.selling_price!=null?money(latest.selling_price):'—';
        const latestWholesale=latest?.wholesale_price!=null?money(latest.wholesale_price):'—';
        const costLabels={
          purchase_or_material_cost:'Purchase / Raw Material',labour_cost:'Labour',utilities_cost:'Utilities',transport_cost:'Transport',packaging_cost:'Packaging',
          machine_or_production_cost:'Machine / Production',storage_cost:'Storage',wastage_cost:'Wastage / Loss',tax_or_duty_cost:'Tax / Duty',other_cost:'Other Cost'
        };
        const batchCards=stockBatches.map((x,index)=>{
          const snap=x.pricing_snapshot||{};
          const breakdown=x.cost_breakdown||{};
          const supplier=x.supplier_id?esc(supplierMap[Number(x.supplier_id)]||`Supplier ${x.supplier_id}`):'Internal / not specified';
          const costs=Object.entries(costLabels).filter(([key])=>Number(breakdown[key]||0)>0).map(([key,label])=>`<div><span>${esc(label)}</span><b>${money(breakdown[key])}</b></div>`).join('');
          return `<details class="product-stock-batch" ${index===0?'open':''}>
            <summary>
              <div class="stock-batch-main"><span class="stock-batch-index">Batch ${stockBatches.length-index}</span><b>${dateOnly(x.movement_date||x.created_at)}</b><small>${esc(pretty(x.source_type||'Stock In'))}</small></div>
              <div class="stock-batch-summary-metrics">
                <div><span>Qty Added</span><b>${Number(x.stock_amount||0).toLocaleString('en-LK')}</b></div>
                <div><span>Unit Cost</span><b>${x.unit_cost!=null?money(x.unit_cost):'—'}</b></div>
                <div><span>Retail Price</span><b>${x.selling_price!=null?money(x.selling_price):'—'}</b></div>
                <div><span>Wholesale Price</span><b>${x.wholesale_price!=null?money(x.wholesale_price):'—'}</b></div>
                <div><span>Retail Margin</span><b>${snap.gross_margin_percent!=null?`${Number(snap.gross_margin_percent).toLocaleString('en-LK',{maximumFractionDigits:2})}%`:'—'}</b></div>
              </div>
            </summary>
            <div class="stock-batch-detail">
              <div class="stock-batch-detail-grid">
                <div><span>Supplier</span><b>${supplier}</b></div>
                <div><span>Total Batch Cost</span><b>${x.total_batch_cost!=null?money(x.total_batch_cost):'—'}</b></div>
                <div><span>Profit / Unit</span><b>${snap.profit_per_unit!=null?money(snap.profit_per_unit):'—'}</b></div>
                <div><span>Projected Retail Batch Profit</span><b>${snap.estimated_batch_gross_profit!=null?money(snap.estimated_batch_gross_profit):'—'}</b></div>
                <div><span>Wholesale Profit / Unit</span><b>${snap.wholesale_profit_per_unit!=null?money(snap.wholesale_profit_per_unit):'—'}</b></div>
                <div><span>Wholesale Margin</span><b>${snap.wholesale_gross_margin_percent!=null?`${Number(snap.wholesale_gross_margin_percent).toLocaleString('en-LK',{maximumFractionDigits:2})}%`:'—'}</b></div>
                <div><span>Inventory After Movement</span><b>${Number(x.available_stock||0).toLocaleString('en-LK')}</b></div>
                <div><span>Target Margin</span><b>${snap.desired_gross_margin_percent!=null?`${Number(snap.desired_gross_margin_percent).toLocaleString('en-LK',{maximumFractionDigits:2})}%`:'—'}</b></div>
              </div>
              ${costs?`<div class="stock-batch-costs"><h5>Batch Cost Breakdown</h5><div class="stock-batch-cost-grid">${costs}</div></div>`:''}
              ${x.remarks?`<div class="stock-batch-note"><span>Notes</span><p>${esc(x.remarks)}</p></div>`:''}
            </div>
          </details>`;
        }).join('');
        const emptyMessage=Number(record.current_stock||0)>0
          ? `<div class="stock-batch-empty warning"><b>${Number(record.current_stock||0).toLocaleString('en-LK')} units are currently recorded</b><p>This appears to be an opening/current-stock balance without a saved stock batch. Add future stock from inside this item so cost, retail-price and wholesale-price history are preserved.</p></div>`
          : `<div class="stock-batch-empty"><b>No stock batches yet</b><p>Add the first stock batch to start cost, retail-price, wholesale-price and profitability history for this item.</p></div>`;
        return `<section class="product-stock-panel">
          <div class="section-head product-stock-head"><div><span class="eyebrow">Inventory item</span><h3>Stock Batches</h3><p>Stock is kept inside this item. Each incoming batch preserves its own cost, retail price and wholesale price.</p></div>${physical?`<button type="button" class="primary" id="productAddStockBatch">+ Add Stock Batch</button>`:''}</div>
          <div class="product-stock-overview">
            <div><span>Current Available</span><b>${Number(record.current_stock||0).toLocaleString('en-LK')}</b></div>
            <div><span>Recorded Batches</span><b>${stockBatches.length.toLocaleString('en-LK')}</b></div>
            <div><span>Latest Unit Cost</span><b>${latestCost}</b></div>
            <div><span>Latest Retail Price</span><b>${latestSelling}</b></div>
            <div><span>Latest Wholesale Price</span><b>${latestWholesale}</b></div>
          </div>
          <div class="product-stock-batches">${stockBatches.length?batchCards:emptyMessage}</div>
        </section>`;
      })():'';
      const productPlanning=kind==='product'?`<div class="ai-entity-insight" style="margin-top:14px">
        <h4>Current Product Plan <span class="ai-tag">AI</span></h4>
        <div class="ai-inline-metrics">
          <div class="ai-inline-metric"><span>Demand / Day</span><strong>${record.predicted_daily_demand!=null?Number(record.predicted_daily_demand).toLocaleString('en-LK',{maximumFractionDigits:2}):'—'} <span class="ai-tag">AI</span></strong></div>
          <div class="ai-inline-metric"><span>Event Demand / Day</span><strong>${record.event_adjusted_daily_demand!=null?Number(record.event_adjusted_daily_demand).toLocaleString('en-LK',{maximumFractionDigits:2}):'—'} ${record.event_adjusted_daily_demand!=null?'<span class="ai-tag">AI</span>':''}</strong></div>
          <div class="ai-inline-metric"><span>Dynamic Reorder</span><strong>${record.dynamic_reorder_level!=null?Number(record.dynamic_reorder_level).toLocaleString('en-LK'):'—'} <span class="ai-tag">AI</span></strong></div>
          <div class="ai-inline-metric"><span>Safety Stock</span><strong>${record.safety_stock!=null?Number(record.safety_stock).toLocaleString('en-LK'):'—'} ${record.safety_stock!=null?'<span class="ai-tag">AI</span>':''}</strong></div>
          <div class="ai-inline-metric"><span>Target Stock</span><strong>${record.target_stock!=null?Number(record.target_stock).toLocaleString('en-LK'):'—'} ${record.target_stock!=null?'<span class="ai-tag">AI</span>':''}</strong></div>
          <div class="ai-inline-metric"><span>Event Target</span><strong>${record.event_target_stock!=null?Number(record.event_target_stock).toLocaleString('en-LK'):'—'} ${record.event_target_stock!=null?'<span class="ai-tag">AI</span>':''}</strong></div>
          <div class="ai-inline-metric"><span>Suggested Order</span><strong>${Math.max(Number(record.recommended_order_quantity||0),Number(record.event_stock_adjustment||0)).toLocaleString('en-LK')} <span class="ai-tag suggestion">AI</span></strong></div>
          <div class="ai-inline-metric"><span>Stock Cover</span><strong>${record.stock_cover_days!=null?`${Number(record.stock_cover_days).toLocaleString('en-LK',{maximumFractionDigits:1})} days`:'—'}</strong></div>
          <div class="ai-inline-metric"><span>Lead Time</span><strong>${record.predicted_lead_time_days!=null?`${Number(record.predicted_lead_time_days).toLocaleString('en-LK',{maximumFractionDigits:1})} days`:'—'}</strong></div>
        </div>
        ${record.next_event_name?`<div class="ai-inline-note" style="margin-top:10px"><b>${esc(record.next_event_name)}</b>${record.next_event_date?` · ${esc(record.next_event_date)}`:''}${record.suggested_order_date?`<br>Suggested order by: <b>${esc(record.suggested_order_date)}</b>`:''}</div>`:''}
        <div class="ai-inline-foot"><div><b>Planning snapshot updated:</b> ${esc(dateTime(record.ai_metrics_updated_at))}</div><div><small>Physical stock is never changed by AI refresh.</small></div></div>
      </div>`:'';
      const documentMeta=(kind==='invoice'||kind==='quotation')?`<div class="document-meta-panel">${record.payment_terms?`<div><span>Payment Terms</span><b>${esc(record.payment_terms)}</b></div>`:''}${(record.payment_history||[]).length?`<div class="span2"><span>Payment History</span><div class="payment-history-list">${record.payment_history.map(p=>`<div><b>${money(p.amount||0)}</b><small>${esc(pretty(p.transaction_method||'PAYMENT'))} · ${esc(dateTime(p.payment_date))}${p.reference_number?` · Ref ${esc(p.reference_number)}`:''}</small></div>`).join('')}</div></div>`:''}${(record.email_history||[]).length?`<div class="span2"><span>Email History</span><div class="payment-history-list">${record.email_history.slice(-4).reverse().map(e=>`<div><b>${esc(e.recipient||'Recipient')}</b><small>Sent ${esc(dateTime(e.sent_at))}</small></div>`).join('')}</div></div>`:''}</div>`:'';
      const body=`${productHero}${productGallery}${productStockBatches}<div class="ai-entity-grid">${pairs.map(([l,v])=>`<div><span>${esc(l)}</span><b>${/price|amount|total|outstanding|spend|paid/i.test(l)&&!isNaN(Number(v))?money(v):esc(pretty(v))}</b></div>`).join('')}</div>${documentMeta}${productPlanning}${lines}
        <div class="ai-entity-insight"><h4>${kind==='transaction'?'Review Suggestion':'Business Suggestion'} <span class="ai-tag ${kind==='transaction'?'alert':'suggestion'}">${kind==='transaction'?'AI Alert':'AI Suggestion'}</span></h4>
        ${matchedMetrics(kind,m)}<p>${esc(genericSuggestion(kind,record,m,support))}</p>${support.explain?.recommendations?.length?`<div class="ai-inline-suggestions">${support.explain.recommendations.slice(0,2).map(x=>`<div class="ai-inline-suggestion"><span class="ai-tag suggestion">AI Suggestion</span><p>${esc(x)}</p></div>`).join('')}</div>`:''}${premiumFooter(cfg.domain,support)}</div>`;
      document.getElementById('modalBody').innerHTML=body;
      if(kind==='product'){
        document.getElementById('productAddStockBatch')?.addEventListener('click',async()=>{SME.closeModal();await window.SMEPages?.openStockBatch?.(id)});
        document.getElementById('productImageUploadForm')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;const fd=new FormData(form);if(!fd.get('file')?.size)return;fd.set('is_primary',form.elements.is_primary.checked?'true':'false');const b=form.querySelector('button[type=submit]');b.disabled=true;b.textContent='Uploading…';try{await api(`/inventories/${id}/images/upload`,{method:'POST',body:fd});SME.closeModal();setTimeout(()=>openEntity(kind,id),80)}catch(err){SME.flash(err.message,'err');b.disabled=false;b.textContent='Upload Image'}});
        document.querySelectorAll('[data-product-primary]').forEach(b=>b.addEventListener('click',async()=>{try{await api(`/inventories/${id}/images/${encodeURIComponent(b.dataset.productPrimary)}/primary`,{method:'POST'});SME.closeModal();setTimeout(()=>openEntity(kind,id),80)}catch(err){SME.flash(err.message,'err')}}));
        document.querySelectorAll('[data-product-remove]').forEach(b=>b.addEventListener('click',async()=>{if(!confirm('Remove this product image?'))return;try{await api(`/inventories/${id}/images/${encodeURIComponent(b.dataset.productRemove)}`,{method:'DELETE'});SME.closeModal();setTimeout(()=>openEntity(kind,id),80)}catch(err){SME.flash(err.message,'err')}}));
      }
      document.getElementById('entityAiRefresh')?.addEventListener('click',async e=>{const b=e.currentTarget;b.disabled=true;b.textContent='Refreshing…';try{await api(`/ai-insights/automation/refresh/${cfg.domain}`,{method:'POST'});SME.closeModal();setTimeout(()=>openEntity(kind,id),80)}catch(err){SME.flash(err.message,'err');b.disabled=false;b.textContent='↻ Refresh Suggestions'}});
    }catch(err){document.getElementById('modalBody').innerHTML=`<div class="empty">${esc(err.message)}</div>`}
  }
  async function mountHub(){
    ensureCss();
    const root=document.getElementById('pageRoot');if(!root)return;
    root.innerHTML=SME.pageHead('AI Overview','Latest business suggestions already appear inside each SMEGROW page. This overview lets you review them in one place.')+`<div class="grid k2" id="aiOverviewGrid"></div>`;
    const grid=document.getElementById('aiOverviewGrid');
    const domains=['business','sales','inventory','suppliers','expenses','finance','accounting','customers'];
    for(const d of domains){const h=document.createElement('div');h.className='ai-inline-wrap';grid.appendChild(h);await loadInto(d,h)}
  }
  let timer=null;
  function scheduleMount(){clearTimeout(timer);timer=setTimeout(()=>mountPage(),100)}
  document.addEventListener('DOMContentLoaded',()=>{ensureCss();const r=document.getElementById('pageRoot');if(r){new MutationObserver(scheduleMount).observe(r,{childList:true});scheduleMount()}});
  return {mountPage,loadInto,openEntity,mountHub};
})();
window.SMEAIInline=SMEAIInline;
window.SMEAIExplanation={mountHub:SMEAIInline.mountHub};
