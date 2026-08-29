(() => {
  const {state,api,download,assetUrl,money,date,pretty,esc,status} = SME;
  const $=id=>document.getElementById(id);
  const qs=new URLSearchParams(location.search);
  const documentId=Number(qs.get('id')||0);
  let doc=null;
  let business=null;
  let digitalLink=null;

  const today=()=>new Date().toISOString().slice(0,10);
  const flash=(message,type='ok')=>{
    const el=$('docFlash'); if(!el)return;
    el.textContent=message;el.className=`flash sales-focus-flash show ${type}`;
    clearTimeout(flash.t);flash.t=setTimeout(()=>el.classList.remove('show'),6500);
  };
  const guard=()=>{
    if(!state.token){location.href='/login';return false;}
    if(!documentId){location.href='/sales';return false;}
    return true;
  };
  const mediaImage=snapshot=>snapshot?.url?assetUrl(snapshot.url):'';
  const customerName=d=>d?.customer_snapshot?.name||'Walk-in / Unspecified';
  const displayStatus=d=>d?.display_status||d?.document_status||'—';
  const snapshotBusiness=d=>d?.business_snapshot||business||{};
  const settings=d=>d?.invoice_settings_snapshot||business?.invoice_settings||{};

  function renderTop(){
    const b=snapshotBusiness(doc);
    $('viewBusinessName').textContent=b.name||business?.name||state.businessName||'Business';
    const logo=$('viewBusinessLogo');
    const url=b.logo_url||business?.logo_url;
    if(url)logo.innerHTML=`<img src="${esc(assetUrl(url))}" alt="${esc(b.name||'Business')} logo">`;
    else logo.textContent=String(b.name||state.businessName||'B').slice(0,1).toUpperCase();
    $('viewDocumentType').textContent=pretty(doc.document_type);
    $('viewDocumentNumber').textContent=doc.document_number||`#${doc.document_id}`;
    $('viewStatus').outerHTML=status(displayStatus(doc)).replace('<span ', '<span id="viewStatus" ');
    document.title=`${doc.document_number||pretty(doc.document_type)} | SMEGROW`;
  }

  function lineImage(line,showImages){
    const url=showImages?mediaImage(line.image_snapshot):'';
    return url?`<img src="${esc(url)}" alt="${esc(line.item_name||'Item')}">`:`<span class="invoice-line-placeholder">${esc(String(line.item_name||'I').slice(0,1).toUpperCase())}</span>`;
  }

  function renderPaper(){
    const b=snapshotBusiness(doc), s=settings(doc), c=doc.customer_snapshot||{};
    const showLogo=s.show_logo!==false;
    const showImages=s.show_product_images!==false;
    const logoUrl=showLogo?(b.logo_url||business?.logo_url):null;
    const lineRows=(doc.lines||[]).map(line=>`<tr>
      <td><div class="invoice-view-item">${lineImage(line,showImages)}<div><b>${esc(line.item_name)}</b><small>${esc(line.item_code||line.description||pretty(line.line_type||''))}</small></div></div></td>
      <td>${Number(line.quantity||0).toLocaleString('en-LK',{maximumFractionDigits:3})}</td>
      <td class="money">${money(line.unit_price)}</td>
      <td class="money">${money(line.discount_amount)}</td>
      <td class="money">${money(line.tax_amount)}</td>
      <td class="money"><b>${money(line.total_amount)}</b></td>
    </tr>`).join('');
    const payments=(doc.payment_history||[]).length
      ? doc.payment_history.map(p=>`<div class="invoice-history-row"><div><b>${money(p.amount)}</b><br><small>${esc(pretty(p.transaction_method))}</small></div><small>${date(p.payment_date)}${p.reference_number?`<br>${esc(p.reference_number)}`:''}</small></div>`).join('')
      : `<div class="invoice-history-row"><span>No payments recorded</span><small>—</small></div>`;
    const emails=(doc.email_history||[]).length
      ? doc.email_history.slice().reverse().map(e=>`<div class="invoice-history-row"><div><b>${esc(e.to_email||e.recipient||'Email')}</b>${e.digital_invoice_included?`<br><small>Digital link included</small>`:''}</div><small>${e.sent_at?date(e.sent_at):'Sent'}</small></div>`).join('')
      : `<div class="invoice-history-row"><span>No email delivery recorded</span><small>—</small></div>`;
    const isInvoice=doc.document_type==='INVOICE';
    const legalBits=[b.address,b.contact_number,b.email,b.website].filter(Boolean);
    const regBits=[];
    if(s.show_registration_number!==false && (b.registration_no||b.reg_no))regBits.push(`Reg: ${b.registration_no||b.reg_no}`);
    if(s.show_tax_id!==false && b.tax_id)regBits.push(`Tax/TIN: ${b.tax_id}`);
    const footer=s.footer_text||s.invoice_footer||'Powered by SMEGROW';
    $('documentPaper').innerHTML=`
      <div class="invoice-view-head">
        <div class="invoice-brand">
          <div class="invoice-brand-logo">${logoUrl?`<img src="${esc(assetUrl(logoUrl))}" alt="${esc(b.name||'Business')} logo">`:esc(String(b.name||'B').slice(0,1).toUpperCase())}</div>
          <div><span class="eyebrow">From</span><h1>${esc(b.legal_name||b.name||'Business')}</h1>${legalBits.map(x=>`<p>${esc(x)}</p>`).join('')}${regBits.length?`<p>${esc(regBits.join(' · '))}</p>`:''}</div>
        </div>
        <div class="invoice-title-block"><span class="eyebrow">${esc(pretty(doc.document_type))}</span><h2>${esc(doc.document_number||`#${doc.document_id}`)}</h2><p>Date: ${date(doc.document_date)}</p>${isInvoice?`<p>Due: ${doc.due_date?date(doc.due_date):'—'}</p>`:`<p>Valid until: ${doc.expiry_date?date(doc.expiry_date):'—'}</p>`}<div style="margin-top:8px">${status(displayStatus(doc))}</div></div>
      </div>

      <div class="invoice-parties">
        <div class="invoice-info-box"><span class="eyebrow">Bill To</span><b>${esc(customerName(doc))}</b>${c.address?`<p>${esc(c.address)}</p>`:''}${c.contact_number?`<p>${esc(c.contact_number)}</p>`:''}${c.email?`<p>${esc(c.email)}</p>`:''}</div>
        <div class="invoice-info-box"><span class="eyebrow">Document Details</span><p><b>Channel:</b> ${esc(pretty(doc.sale_channel||'Not specified'))}</p><p><b>Currency:</b> ${esc(doc.currency||'LKR')}</p>${doc.payment_terms?`<p><b>Terms:</b> ${esc(doc.payment_terms)}</p>`:''}${doc.source_document_id?`<p><b>Source quotation:</b> #${doc.source_document_id}</p>`:''}</div>
      </div>

      <div class="table-wrap"><table class="invoice-view-table"><thead><tr><th>Item</th><th>Qty</th><th class="money">Unit Price</th><th class="money">Discount</th><th class="money">Tax</th><th class="money">Total</th></tr></thead><tbody>${lineRows}</tbody></table></div>

      <div class="invoice-totals-wrap">
        <div class="invoice-notes">${doc.notes?`<span class="eyebrow">Notes</span><p>${esc(doc.notes)}</p>`:''}${s.show_bank_details!==false&&b.bank_details?`<span class="eyebrow">Payment Details</span><p>${Object.entries(b.bank_details).filter(([,v])=>v).map(([k,v])=>`${pretty(k)}: ${v}`).join(' · ')}</p>`:''}</div>
        <div class="invoice-total-box">
          <div class="invoice-total-line"><span>Subtotal</span><b>${money(doc.net_amount)}</b></div>
          <div class="invoice-total-line"><span>Discount</span><b>${money(doc.discount_amount)}</b></div>
          <div class="invoice-total-line"><span>Tax</span><b>${money(doc.tax_amount)}</b></div>
          <div class="invoice-total-line grand"><span>Total</span><b>${money(doc.gross_amount)}</b></div>
          ${isInvoice?`<div class="invoice-total-line"><span>Paid</span><b>${money(doc.paid_amount)}</b></div><div class="invoice-total-line"><span>Outstanding</span><b>${money(doc.remaining_amount)}</b></div>`:''}
        </div>
      </div>

      ${isInvoice?`<div class="invoice-history-grid"><div class="invoice-history-card"><h3>Payment History</h3><div class="invoice-history-list">${payments}</div></div><div class="invoice-history-card"><h3>Email History</h3><div class="invoice-history-list">${emails}</div></div></div>`:`<div class="invoice-history-grid"><div class="invoice-history-card"><h3>Email History</h3><div class="invoice-history-list">${emails}</div></div><div class="invoice-history-card"><h3>Quotation Status</h3><div class="invoice-history-list"><div class="invoice-history-row"><span>Current status</span><small>${esc(pretty(displayStatus(doc)))}</small></div></div></div></div>`}
      <div class="invoice-footer-note">${esc(footer)}</div>`;
  }

  async function loadDigitalLink(){
    const panel=$("digitalLinkPanel");
    digitalLink=null;
    if(!panel)return;
    if(doc?.document_type!=="INVOICE" || ["DRAFT","CANCELLED"].includes(doc?.document_status)){
      panel.classList.add("hidden");
      return;
    }
    try{
      digitalLink=await api(`/sales-documents/${documentId}/digital-link`);
      if(!digitalLink?.digital_url){panel.classList.add("hidden");return;}
      $("openDigitalInvoice").href=digitalLink.digital_url;
      $("digitalLinkExpiry").textContent=`Secure link valid for ${digitalLink.expires_in_days||120} days.`;
      panel.classList.remove("hidden");
    }catch{panel.classList.add("hidden");}
  }

  async function copyDigitalLink(){
    if(!digitalLink?.digital_url){flash("Digital invoice link is not available yet.","err");return;}
    try{await navigator.clipboard.writeText(digitalLink.digital_url);flash("Digital invoice link copied.");}
    catch{window.prompt("Copy digital invoice link",digitalLink.digital_url);}
  }

  function renderActions(){
    const statusNow=doc.document_status;
    const isInvoice=doc.document_type==='INVOICE';
    const buttons=[];
    if(statusNow==='DRAFT')buttons.push(`<button class="primary" id="issueDocButton" type="button">Issue ${isInvoice?'Invoice':'Quotation'}</button>`);
    buttons.push(`<button class="secondary" id="pdfDocButton" type="button">Download PDF</button>`);
    if(statusNow!=='DRAFT')buttons.push(`<button class="secondary" id="emailActionButton" type="button">Email PDF</button>`);
    if(!isInvoice && ['ISSUED','ACCEPTED'].includes(statusNow))buttons.push(`<button class="primary" id="convertDocButton" type="button">Convert to Invoice</button>`);
    if(isInvoice && ['ISSUED','PARTIALLY_PAID'].includes(statusNow) && Number(doc.remaining_amount||0)>0)buttons.push(`<a class="secondary" href="/sales/new?type=INVOICE">+ New Sale</a>`);
    $('documentActions').innerHTML=buttons.join('');
    $('paymentPanel').classList.toggle('hidden',!(isInvoice && ['ISSUED','PARTIALLY_PAID'].includes(statusNow) && Number(doc.remaining_amount||0)>0));
    $('emailPanel').classList.toggle('hidden',statusNow==='DRAFT');
    if(!$('paymentPanel').classList.contains('hidden')){
      $('viewPaymentAmount').value=Number(doc.remaining_amount||0).toFixed(2);
      $('viewPaymentDate').value=today();
    }
    const email=doc.customer_snapshot?.email||'';$('emailRecipient').value=email;

    $('issueDocButton')?.addEventListener('click',issueDocument);
    $('pdfDocButton')?.addEventListener('click',downloadPdf);
    $('emailActionButton')?.addEventListener('click',sendEmail);
    $('convertDocButton')?.addEventListener('click',convertDocument);
    $('copyDigitalInvoice')?.addEventListener('click',copyDigitalLink);
  }

  async function refresh(){
    doc=await api(`/sales-documents/${documentId}`);
    if(!business){try{business=await api('/business/current')}catch{business={}}}
    renderTop();renderPaper();renderActions();await loadDigitalLink();
  }

  async function runAction(button,work,label){
    if(button){button.disabled=true;button.dataset.original=button.textContent;button.textContent=label||'Working…';}
    try{await work();await refresh();}
    catch(err){flash(err.message||'Action failed.','err');}
    finally{if(button){button.disabled=false;button.textContent=button.dataset.original||'Action';}}
  }

  async function issueDocument(){
    const button=$('issueDocButton');
    await runAction(button,async()=>{await api(`/sales-documents/${documentId}/issue`,{method:'POST'});flash(`${pretty(doc.document_type)} issued successfully.`);},'Issuing…');
  }
  async function downloadPdf(){
    try{await download(`/sales-documents/${documentId}/pdf`,`${String(doc.document_type||'document').toLowerCase()}-${doc.document_number||documentId}.pdf`)}catch(err){flash(err.message,'err')}
  }
  async function sendEmail(){
    const recipient=$('emailRecipient').value.trim();
    const url=`/sales-documents/${documentId}/email${recipient?`?to_email=${encodeURIComponent(recipient)}`:''}`;
    const button=$('emailButton');
    await runAction(button,async()=>{await api(url,{method:'POST'});flash(doc.document_type==='INVOICE'?'Digital invoice and PDF emailed successfully.':'Document emailed successfully.');},'Sending…');
  }
  async function convertDocument(){
    const button=$('convertDocButton');
    await runAction(button,async()=>{
      const invoice=await api(`/sales-documents/${documentId}/convert-to-invoice`,{method:'POST',body:JSON.stringify({document_date:today()})});
      sessionStorage.setItem('smegrow_sales_notice',`Quotation converted to ${invoice.document_number||'invoice'}.`);
      location.href=`/sales/document?id=${invoice.document_id}`;
    },'Converting…');
  }
  async function recordPayment(){
    const amount=Number($('viewPaymentAmount').value||0);
    if(amount<=0){flash('Enter a payment amount greater than zero.','err');return;}
    if(amount>Number(doc.remaining_amount||0)){flash(`Payment cannot exceed the outstanding balance of ${money(doc.remaining_amount)}.`,'err');return;}
    const button=$('recordPaymentButton');
    await runAction(button,async()=>{
      await api(`/sales-documents/${documentId}/payments`,{method:'POST',body:JSON.stringify({
        amount,
        payment_date:$('viewPaymentDate').value||today(),
        transaction_method:$('viewPaymentMethod').value,
        reference_number:$('viewPaymentReference').value.trim()||null,
        notes:$('viewPaymentNotes').value.trim()||null
      })});
      $('viewPaymentReference').value='';$('viewPaymentNotes').value='';flash('Payment recorded successfully.');
    },'Recording…');
  }

  async function init(){
    if(!guard())return;
    $('themeButton').onclick=()=>SME.cycleTheme();
    $('printButton').onclick=()=>window.print();
    $('emailButton').onclick=sendEmail;
    $('recordPaymentButton').onclick=recordPayment;
    const notice=sessionStorage.getItem('smegrow_sales_notice');
    if(notice){sessionStorage.removeItem('smegrow_sales_notice');setTimeout(()=>flash(notice,qs.get('notice')==='action-failed'?'err':'ok'),150)}
    try{await refresh();}catch(err){
      flash(err.message||'Could not load this document.','err');
      $('documentPaper').innerHTML=`<div class="document-loading"><b>Could not load document.</b><br><small>${esc(err.message||'Unknown error')}</small></div>`;
    }
  }

  document.addEventListener('DOMContentLoaded',init);
})();
