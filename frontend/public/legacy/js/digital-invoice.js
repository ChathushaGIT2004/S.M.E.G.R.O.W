(()=>{
  'use strict';
  const $=id=>document.getElementById(id);
  const qs=new URLSearchParams(location.search);
  const token=qs.get('token')||'';
  const apiBase='/public';
  let payload=null,rating=0;
  const esc=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
  const money=(v,c='LKR')=>{const n=Number(v||0);try{return new Intl.NumberFormat('en-LK',{style:'currency',currency:c||'LKR',maximumFractionDigits:2}).format(n)}catch{return `Rs. ${n.toLocaleString('en-LK',{minimumFractionDigits:2,maximumFractionDigits:2})}`}};
  const date=v=>{if(!v)return '—';try{return new Intl.DateTimeFormat('en-LK',{year:'numeric',month:'short',day:'numeric'}).format(new Date(`${String(v).slice(0,10)}T00:00:00`))}catch{return esc(v)}};
  const assetUrl=url=>!url?'':(/^https?:\/\//i.test(url)?url:`${apiBase}${url.startsWith('/')?'':'/'}${url}`);
  const imgFromSnapshot=s=>s?.url?assetUrl(s.url):'';
  const statusClass=s=>String(s||'').toLowerCase().replace(/_/g,'-');

  async function publicApi(path,opts={}){
    const res=await fetch(`${apiBase}${path}`,{headers:{'Content-Type':'application/json',...(opts.headers||{})},...opts});
    const data=await res.json().catch(()=>({}));
    if(!res.ok){const detail=data.detail||data.message||'Request failed.';throw new Error(Array.isArray(detail)?detail.map(x=>x.msg||String(x)).join(', '):String(detail))}
    return data.data??data;
  }

  function render(){
    const {document:d,business:b={},customer:c={},invoice_settings:s={},lines=[],payments=[],review={}}=payload;
    const currency=d.currency||'LKR';
    $('digitalTopTitle').textContent=`Invoice ${d.document_number||d.document_id}`;
    document.title=`${d.document_number||'Invoice'} | ${b.name||'Digital Invoice'}`;
    const logo=b.logo_url?assetUrl(b.logo_url):'';
    const lineRows=lines.map(l=>{const image=imgFromSnapshot(l.image_snapshot);return `<tr><td><div class="digital-item">${image?`<img src="${esc(image)}" alt="">`:`<span class="digital-item-placeholder">${esc(String(l.item_name||'I').slice(0,1))}</span>`}<div><b>${esc(l.item_name||'Item')}</b>${l.item_code?`<small>${esc(l.item_code)}</small>`:''}</div></div></td><td>${Number(l.quantity||0).toLocaleString('en-LK')}</td><td class="money">${money(l.unit_price,currency)}</td><td class="money">${money(l.discount_amount,currency)}</td><td class="money">${money(l.tax_amount,currency)}</td><td class="money"><b>${money(l.total_amount,currency)}</b></td></tr>`}).join('');
    $('digitalPaper').innerHTML=`
      <div class="digital-invoice-head"><div class="digital-business"><div class="digital-logo">${logo?`<img src="${esc(logo)}" alt="${esc(b.name||'Business')} logo">`:esc(String(b.name||'B').slice(0,1))}</div><div><span class="eyebrow">From</span><h1>${esc(b.legal_name||b.name||'Business')}</h1>${[b.address,b.contact_number,b.email,b.website].filter(Boolean).map(x=>`<p>${esc(x)}</p>`).join('')}${b.registration_no?`<p>Reg: ${esc(b.registration_no)}</p>`:''}</div></div><div class="digital-title"><span class="eyebrow">Invoice</span><h2>${esc(d.document_number||`#${d.document_id}`)}</h2><p>Date: ${date(d.document_date)}</p><p>Due: ${date(d.due_date)}</p><span class="status ${statusClass(d.display_status)}">${esc(String(d.display_status||d.document_status).replace(/_/g,' '))}</span></div></div>
      <div class="digital-party-grid"><div class="digital-info-box"><span class="eyebrow">Bill To</span><b>${esc(c.name||'Customer')}</b>${c.address?`<p>${esc(c.address)}</p>`:''}${c.contact_number?`<p>${esc(c.contact_number)}</p>`:''}${c.email?`<p>${esc(c.email)}</p>`:''}</div><div class="digital-info-box"><span class="eyebrow">Invoice Details</span><p><b>Channel:</b> ${esc(d.sale_channel||'—')}</p><p><b>Currency:</b> ${esc(currency)}</p>${d.payment_terms?`<p><b>Terms:</b> ${esc(d.payment_terms)}</p>`:''}</div></div>
      <div class="digital-table-wrap"><table class="digital-table"><thead><tr><th>Item</th><th>Qty</th><th class="money">Unit Price</th><th class="money">Discount</th><th class="money">Tax</th><th class="money">Total</th></tr></thead><tbody>${lineRows}</tbody></table></div>
      <div class="digital-total-wrap"><div class="digital-notes">${d.notes?`<span class="eyebrow">Notes</span><p>${esc(d.notes)}</p>`:''}${s.invoice_footer?`<span class="eyebrow">Message</span><p>${esc(s.invoice_footer)}</p>`:''}</div><div class="digital-total-box"><div class="digital-total-row"><span>Subtotal</span><b>${money(d.net_amount,currency)}</b></div><div class="digital-total-row"><span>Discount</span><b>${money(d.discount_amount,currency)}</b></div><div class="digital-total-row"><span>Tax</span><b>${money(d.tax_amount,currency)}</b></div><div class="digital-total-row grand"><span>Total</span><b>${money(d.gross_amount,currency)}</b></div><div class="digital-total-row"><span>Paid</span><b>${money(d.paid_amount,currency)}</b></div><div class="digital-total-row"><span>Outstanding</span><b>${money(d.remaining_amount,currency)}</b></div></div></div>`;

    $('digitalStatusTitle').textContent=String(d.display_status||d.document_status).replace(/_/g,' ');
    $('digitalStatusMetrics').innerHTML=`<div><span>Total</span><b>${money(d.gross_amount,currency)}</b></div><div><span>Outstanding</span><b>${money(d.remaining_amount,currency)}</b></div><div><span>Due date</span><b>${date(d.due_date)}</b></div><div><span>Payments</span><b>${payments.length}</b></div>`;

    if(review.submitted){
      $('reviewForm').classList.add('hidden');$('reviewExisting').classList.remove('hidden');
      $('reviewExisting').innerHTML=`<div class="review-existing-stars">${'★'.repeat(Number(review.rating||0))}${'☆'.repeat(Math.max(0,5-Number(review.rating||0)))}</div><p class="digital-muted">Thank you. Your review was submitted on ${date(review.submitted_date)}.</p>${review.comment?`<p>${esc(review.comment)}</p>`:''}`;
    }
  }

  function setRating(n){rating=n;$('reviewRating').value=String(n);document.querySelectorAll('#starPicker button').forEach(b=>b.classList.toggle('active',Number(b.dataset.rating)<=n))}
  async function submitReview(e){
    e.preventDefault();if(!rating){$('reviewMessage').textContent='Please select a star rating first.';$('reviewMessage').classList.remove('hidden');return}
    const button=$('reviewSubmit');button.disabled=true;button.textContent='Submitting…';
    try{const result=await publicApi(`/public/invoices/${encodeURIComponent(token)}/review`,{method:'POST',body:JSON.stringify({rating,comment:$('reviewComment').value.trim()||null})});$('reviewForm').classList.add('hidden');$('reviewMessage').classList.remove('hidden');$('reviewMessage').textContent='Thank you. Your review has been submitted successfully.'}
    catch(err){$('reviewMessage').classList.remove('hidden');$('reviewMessage').textContent=err.message}
    finally{button.disabled=false;button.textContent='Submit Review'}
  }

  async function init(){
    $('digitalPrint').onclick=()=>window.print();document.querySelectorAll('#starPicker button').forEach(b=>b.onclick=()=>setRating(Number(b.dataset.rating)));$('reviewForm').onsubmit=submitReview;
    if(!token){$('digitalError').textContent='This digital invoice link is incomplete.';$('digitalError').classList.remove('hidden');return}
    try{payload=await publicApi(`/public/invoices/${encodeURIComponent(token)}`);render();$('digitalContent').classList.remove('hidden');if(location.hash==='#review')setTimeout(()=>$('reviewCard')?.scrollIntoView({behavior:'smooth',block:'start'}),120)}
    catch(err){$('digitalError').innerHTML=`<b>Could not open this invoice.</b><br><span>${esc(err.message)}</span>`;$('digitalError').classList.remove('hidden')}
  }
  document.addEventListener('DOMContentLoaded',init);
})();
