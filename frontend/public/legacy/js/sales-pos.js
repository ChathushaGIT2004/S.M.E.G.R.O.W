(() => {
  const {state,api,assetUrl,money,esc,pretty} = SME;

  const qs = new URLSearchParams(location.search);
  const initialType = String(qs.get('type') || 'INVOICE').toUpperCase() === 'QUOTATION' ? 'QUOTATION' : 'INVOICE';

  const app = {
    business: null,
    customers: [],
    products: [],
    cart: [],
    documentType: initialType,
    category: 'ALL',
    stockFilter: 'ALL',
    search: '',
    busy: false,
  };

  const $ = id => document.getElementById(id);
  const today = () => new Date().toISOString().slice(0,10);
  const addDays = (iso,days) => { const d = new Date(`${iso}T12:00:00`); d.setDate(d.getDate()+Number(days||0)); return d.toISOString().slice(0,10); };
  const flash = (message,type='ok') => {
    const el=$('posFlash'); if(!el)return;
    el.textContent=message; el.className=`flash sales-focus-flash show ${type}`;
    clearTimeout(flash.t); flash.t=setTimeout(()=>el.classList.remove('show'),6500);
  };
  const primaryImage = product => {
    const images = Array.isArray(product?.images) ? product.images : [];
    return images.find(x=>x?.is_primary) || images[0] || null;
  };
  const unitPriceFor = (product, priceType='selling_price') => {
    const cur = product?.current_price || {};
    const raw = cur[priceType] ?? cur.selling_price ?? cur.wholesale_price ?? 0;
    return Number(raw || 0);
  };
  const fmtQty = value => Number(value||0).toLocaleString('en-LK',{maximumFractionDigits:3});

  function guard(){
    if(!state.token){ location.href='/login'; return false; }
    return true;
  }

  function currentSettings(){
    return {
      default_due_days: 7,
      default_payment_terms: 'Payment due within 7 days.',
      default_notes: '',
      ...(app.business?.invoice_settings || {})
    };
  }

  function renderBusiness(){
    const b=app.business||{};
    $('posBusinessName').textContent=b.name||state.businessName||'Business';
    const logo=$('posBusinessLogo');
    if(b.logo_url) logo.innerHTML=`<img src="${esc(assetUrl(b.logo_url))}" alt="${esc(b.name||'Business')} logo">`;
    else logo.textContent=String(b.name||state.businessName||'B').slice(0,1).toUpperCase();
  }

  function renderCustomers(){
    const select=$('customerSelect');
    const current=select.value;
    select.innerHTML=`<option value="">Walk-in / Unspecified</option>`+app.customers.map(c=>`<option value="${c.customer_id}">${esc(c.customer_name)}</option>`).join('');
    if([...select.options].some(x=>x.value===current))select.value=current;
    renderSelectedCustomer();
  }

  function renderSelectedCustomer(){
    const id=Number($('customerSelect').value||0);
    const c=app.customers.find(x=>Number(x.customer_id)===id);
    $('selectedCustomer').innerHTML=c
      ? `<b>${esc(c.customer_name)}</b>${c.contact_number?` · ${esc(c.contact_number)}`:''}${c.email?`<br><small>${esc(c.email)}</small>`:''}`
      : 'Walk-in customer';
  }

  function renderType(){
    const quote=app.documentType==='QUOTATION';
    $('typeInvoice').classList.toggle('active',!quote);
    $('typeQuotation').classList.toggle('active',quote);
    $('dueDateWrap').classList.toggle('hidden',quote);
    $('expiryDateWrap').classList.toggle('hidden',!quote);
    $('paymentNowBox').classList.toggle('hidden',quote);
    $('documentBadge').textContent=quote?'Quotation':'Invoice';
    $('documentBadge').className='status active';
    $('issueButton').textContent=quote?'Create & Issue Quotation':'Create & Issue Invoice';
    document.title=`SMEGROW | New ${quote?'Quotation':'Invoice'}`;
  }

  function renderCategories(){
    const cats=['ALL',...new Set(app.products.map(x=>String(x.inventory_type||'OTHER').toUpperCase()))];
    $('categoryChips').innerHTML=cats.map(c=>`<button type="button" class="${app.category===c?'active':''}" data-category="${esc(c)}">${c==='ALL'?'All':esc(pretty(c))}</button>`).join('');
    $('categoryChips').querySelectorAll('[data-category]').forEach(btn=>btn.onclick=()=>{app.category=btn.dataset.category;renderCategories();renderProducts();});
  }

  function filteredProducts(){
    const q=app.search.trim().toLowerCase();
    return app.products.filter(p=>{
      if(app.category!=='ALL' && String(p.inventory_type||'OTHER').toUpperCase()!==app.category)return false;
      const stock=Number(p.current_stock||0), reorder=Number(p.dynamic_reorder_level ?? p.reorder_level ?? 0);
      if(app.stockFilter==='AVAILABLE' && stock<=0)return false;
      if(app.stockFilter==='LOW' && !(stock>0 && stock<=reorder))return false;
      if(app.stockFilter==='OUT' && stock>0)return false;
      if(q && !`${p.name||''} ${p.serial_number||''} ${p.description||''}`.toLowerCase().includes(q))return false;
      return true;
    });
  }

  function renderProducts(){
    const rows=filteredProducts();
    if(!rows.length){$('productGrid').innerHTML=`<div class="pos-no-results">No products match this search.</div>`;return;}
    $('productGrid').innerHTML=rows.map(p=>{
      const image=primaryImage(p), stock=Number(p.current_stock||0), reorder=Number(p.dynamic_reorder_level ?? p.reorder_level ?? 0);
      const stockClass=stock<=0?'out':stock<=reorder?'low':'';
      const price=unitPriceFor(p,'selling_price');
      return `<article class="pos-product-card" data-product-id="${p.inventory_id}" tabindex="0" role="button" aria-label="Add ${esc(p.name)}">
        <div class="pos-product-image">${image?.url?`<img src="${esc(assetUrl(image.url))}" alt="${esc(image.alt||p.name||'Product')}">`:esc(String(p.name||'P').slice(0,1).toUpperCase())}</div>
        <div class="pos-product-copy">
          <h3>${esc(p.name)}</h3>
          <p>${esc(p.serial_number||pretty(p.inventory_type||'Product'))}</p>
          <div class="pos-product-meta">
            <span class="pos-product-price">${price?money(price):'No retail price'}</span>
            <span class="pos-product-stock ${stockClass}">${stock<=0?'Out of stock':`${fmtQty(stock)} in stock`}</span>
          </div>
        </div>
      </article>`;
    }).join('');
    $('productGrid').querySelectorAll('[data-product-id]').forEach(card=>{
      const add=()=>addProduct(Number(card.dataset.productId));
      card.onclick=add;
      card.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();add();}};
    });
  }

  function addProduct(id){
    const product=app.products.find(x=>Number(x.inventory_id)===Number(id)); if(!product)return;
    const existing=app.cart.find(x=>x.inventory_id===id && !x.manual);
    if(existing){existing.quantity+=1;}
    else app.cart.push({
      key:`p-${id}`,
      inventory_id:id,
      manual:false,
      name:product.name,
      image:primaryImage(product),
      stock:Number(product.current_stock||0),
      price_type:'selling_price',
      unit_price:unitPriceFor(product,'selling_price'),
      quantity:1,
      discount_amount:0,
      tax_amount:0,
    });
    renderCart();
  }

  function addManual(){
    app.cart.push({
      key:`m-${Date.now()}-${Math.random().toString(16).slice(2)}`,
      inventory_id:null,
      manual:true,
      name:'Manual item',
      image:null,
      stock:null,
      price_type:'selling_price',
      unit_price:0,
      quantity:1,
      discount_amount:0,
      tax_amount:0,
    });
    renderCart();
    setTimeout(()=>document.querySelector(`[data-cart-key="${app.cart.at(-1).key}"] .manual-name`)?.focus(),0);
  }

  function lineNumbers(line){
    const base=Math.max(0,Number(line.quantity||0)*Number(line.unit_price||0));
    const discount=Math.max(0,Math.min(base,Number(line.discount_amount||0)));
    const tax=Math.max(0,Number(line.tax_amount||0));
    return {base,discount,tax,total:Math.max(0,base-discount)+tax};
  }

  function renderCart(){
    $('cartCount').textContent=`${app.cart.length} item${app.cart.length===1?'':'s'}`;
    if(!app.cart.length){
      $('cartLines').innerHTML=`<div class="pos-empty-cart"><span>▦</span><b>No items yet</b><small>Choose a product from the left to begin.</small></div>`;
      updateTotals(); return;
    }
    $('cartLines').innerHTML=app.cart.map(line=>{
      const n=lineNumbers(line);
      return `<article class="pos-cart-line ${line.manual?'manual-cart-line':''}" data-cart-key="${esc(line.key)}">
        <div class="cart-line-image">${line.image?.url?`<img src="${esc(assetUrl(line.image.url))}" alt="">`:esc(String(line.name||'M').slice(0,1).toUpperCase())}</div>
        <div class="cart-line-main">
          <div class="cart-line-title">
            ${line.manual?`<input class="manual-name" value="${esc(line.name==='Manual item'?'':line.name)}" placeholder="Item / service name">`:`<b>${esc(line.name)}</b>`}
            <small>${line.stock==null?'Manual':`${fmtQty(line.stock)} stock`}</small>
          </div>
          <div class="cart-line-grid">
            <label>Qty<input class="cart-qty" type="number" min="${line.manual?'0.001':'1'}" step="${line.manual?'0.001':'1'}" value="${line.quantity}"></label>
            ${line.manual?`<label>Price basis<select class="cart-price-type" disabled><option>Custom</option></select></label>`:`<label>Price<select class="cart-price-type"><option value="selling_price" ${line.price_type==='selling_price'?'selected':''}>Retail</option><option value="wholesale_price" ${line.price_type==='wholesale_price'?'selected':''}>Wholesale</option></select></label>`}
            <label>Unit Price<input class="cart-price" type="number" min="0" step="0.01" value="${Number(line.unit_price||0).toFixed(2)}"></label>
          </div>
          <div class="cart-line-extra">
            <label>Discount<input class="cart-discount" type="number" min="0" step="0.01" value="${Number(line.discount_amount||0).toFixed(2)}"></label>
            <label>Tax<input class="cart-tax" type="number" min="0" step="0.01" value="${Number(line.tax_amount||0).toFixed(2)}"></label>
          </div>
          <div class="pos-total-row"><span>Line total</span><b>${money(n.total)}</b></div>
        </div>
        <button class="cart-line-remove" type="button" aria-label="Remove item">✕</button>
      </article>`;
    }).join('');

    $('cartLines').querySelectorAll('[data-cart-key]').forEach(row=>{
      const line=app.cart.find(x=>x.key===row.dataset.cartKey); if(!line)return;
      const qty=row.querySelector('.cart-qty'), price=row.querySelector('.cart-price'), discount=row.querySelector('.cart-discount'), tax=row.querySelector('.cart-tax'), ptype=row.querySelector('.cart-price-type'), manual=row.querySelector('.manual-name');
      const apply=()=>{
        line.quantity=Math.max(line.manual?.001:1,Number(qty.value||0));
        line.unit_price=Math.max(0,Number(price.value||0));
        line.discount_amount=Math.max(0,Number(discount.value||0));
        line.tax_amount=Math.max(0,Number(tax.value||0));
        if(manual)line.name=manual.value;
        updateTotals();
      };
      [qty,price,discount,tax,manual].filter(Boolean).forEach(i=>i.oninput=apply);
      if(ptype && !line.manual)ptype.onchange=()=>{
        line.price_type=ptype.value;
        const product=app.products.find(x=>Number(x.inventory_id)===line.inventory_id);
        line.unit_price=unitPriceFor(product,line.price_type);
        renderCart();
      };
      row.querySelector('.cart-line-remove').onclick=()=>{app.cart=app.cart.filter(x=>x.key!==line.key);renderCart();};
    });
    updateTotals();
  }

  function totals(){
    return app.cart.reduce((a,line)=>{const n=lineNumbers(line);a.subtotal+=n.base;a.discount+=n.discount;a.tax+=n.tax;a.total+=n.total;return a;},{subtotal:0,discount:0,tax:0,total:0});
  }

  function updateTotals(){
    const t=totals();
    $('subtotalValue').textContent=money(t.subtotal);
    $('discountValue').textContent=money(t.discount);
    $('taxValue').textContent=money(t.tax);
    $('grandTotalValue').textContent=money(t.total);
    if($('paymentNow').checked && !Number($('paymentAmount').value||0))$('paymentAmount').value=t.total.toFixed(2);
  }

  function validateCart(forIssue=false){
    if(!app.cart.length)throw new Error('Add at least one product or service.');
    for(const line of app.cart){
      if(line.manual && !String(line.name||'').trim())throw new Error('Enter a name for every manual item.');
      if(Number(line.quantity||0)<=0)throw new Error(`Quantity must be greater than zero for ${line.name||'an item'}.`);
      if(Number(line.unit_price||0)<0)throw new Error(`Unit price cannot be negative for ${line.name||'an item'}.`);
      const base=Number(line.quantity||0)*Number(line.unit_price||0);
      if(Number(line.discount_amount||0)>base)throw new Error(`Discount cannot exceed the line value for ${line.name||'an item'}.`);
      if(forIssue && app.documentType==='INVOICE' && !line.manual){
        if(!Number.isInteger(Number(line.quantity)))throw new Error(`Invoice stock quantity for ${line.name} must be a whole number.`);
        if(Number(line.quantity)>Number(line.stock||0))throw new Error(`Insufficient stock for ${line.name}. Available: ${fmtQty(line.stock)}.`);
      }
    }
  }

  function payload(){
    const customerId=Number($('customerSelect').value||0);
    const lines=app.cart.map(line=>line.manual?{
      item_name:String(line.name||'').trim(),
      quantity:Number(line.quantity),
      unit_price:Number(line.unit_price),
      discount_amount:Number(line.discount_amount||0),
      tax_amount:Number(line.tax_amount||0)
    }:{
      inventory_id:Number(line.inventory_id),
      quantity:Number(line.quantity),
      unit_price:Number(line.unit_price),
      price_type:line.price_type||'selling_price',
      discount_amount:Number(line.discount_amount||0),
      tax_amount:Number(line.tax_amount||0)
    });
    const p={
      document_type:app.documentType,
      document_date:$('documentDate').value,
      customer_id:customerId||null,
      sale_channel:$('saleChannel').value||null,
      currency:app.business?.currency||'LKR',
      payment_terms:$('paymentTerms').value.trim()||null,
      notes:$('documentNotes').value.trim()||null,
      lines
    };
    if(app.documentType==='INVOICE')p.due_date=$('dueDate').value||null;
    else p.expiry_date=$('expiryDate').value||null;
    return p;
  }

  function setBusy(flag,label='Working…'){
    app.busy=flag;
    [$('saveDraftButton'),$('issueButton')].forEach(b=>b.disabled=flag);
    $('saveState').textContent=flag?label:'Ready';
  }

  async function createDocument({issue=false}={}){
    if(app.busy)return;
    try{
      validateCart(issue);
      if(!$('documentDate').value)throw new Error('Document date is required.');
      setBusy(true,issue?'Creating & issuing…':'Saving draft…');
      const created=await api('/sales-documents',{method:'POST',body:JSON.stringify(payload())});
      let finalDoc=created;
      let notice='created';
      if(issue){
        try{
          finalDoc=await api(`/sales-documents/${created.document_id}/issue`,{method:'POST'});
          notice='issued';
          if(app.documentType==='INVOICE' && $('paymentNow').checked){
            const amount=Number($('paymentAmount').value||0);
            if(amount>0){
              if(amount>Number(finalDoc.remaining_amount||0))throw new Error(`Payment cannot exceed the invoice balance of ${money(finalDoc.remaining_amount)}.`);
              finalDoc=await api(`/sales-documents/${created.document_id}/payments`,{method:'POST',body:JSON.stringify({
                amount,
                payment_date:today(),
                transaction_method:$('paymentMethod').value,
                reference_number:$('paymentReference').value.trim()||null,
                notes:'Payment recorded from Sales Workspace'
              })});
              notice='issued-paid';
            }
          }
        }catch(issueError){
          sessionStorage.setItem('smegrow_sales_notice',`Draft ${created.document_number||''} was created, but the next action failed: ${issueError.message}`);
          location.href=`/sales/document?id=${created.document_id}&notice=action-failed`;
          return;
        }
      }
      sessionStorage.setItem('smegrow_sales_notice',`${pretty(app.documentType)} ${finalDoc.document_number||''} ${issue?'issued':'saved as draft'} successfully.`);
      location.href=`/sales/document?id=${created.document_id}&notice=${notice}`;
    }catch(err){
      flash(err.message||'Could not create sales document.','err');
      setBusy(false,'Needs attention');
    }
  }

  function wire(){
    $('typeInvoice').onclick=()=>{app.documentType='INVOICE';renderType();};
    $('typeQuotation').onclick=()=>{app.documentType='QUOTATION';renderType();};
    $('themeButton').onclick=()=>SME.cycleTheme();
    $('manualLineButton').onclick=addManual;
    $('productSearch').oninput=e=>{app.search=e.target.value;renderProducts();};
    $('stockFilter').onchange=e=>{app.stockFilter=e.target.value;renderProducts();};
    $('customerSelect').onchange=renderSelectedCustomer;
    $('documentDate').onchange=e=>{$('dueDate').value=addDays(e.target.value,currentSettings().default_due_days||7);};
    $('paymentNow').onchange=e=>{
      $('paymentNowFields').classList.toggle('hidden',!e.target.checked);
      if(e.target.checked)$('paymentAmount').value=totals().total.toFixed(2);
    };
    $('saveDraftButton').onclick=()=>createDocument({issue:false});
    $('issueButton').onclick=()=>createDocument({issue:true});
  }

  async function init(){
    if(!guard())return;
    wire();
    $('documentDate').value=today();
    try{
      const [business,customers,inventory]=await Promise.all([
        api('/business/current'), api('/customers?limit=500'), api('/inventories?limit=500')
      ]);
      app.business=business;
      app.customers=customers?.items||customers||[];
      app.products=(inventory?.items||inventory||[]).filter(x=>String(x.status||'').toUpperCase()==='ACTIVE');
      renderBusiness();renderCustomers();renderCategories();renderProducts();
      const settings=currentSettings();
      $('paymentTerms').value=settings.default_payment_terms||'';
      $('documentNotes').value=settings.default_notes||'';
      $('dueDate').value=addDays(today(),settings.default_due_days||7);
      $('expiryDate').value=addDays(today(),14);
      app.documentType=initialType;renderType();renderCart();
      $('saveState').textContent='Ready';
    }catch(err){
      flash(err.message||'Could not load the sales workspace.','err');
      $('productGrid').innerHTML=`<div class="pos-no-results">Could not load products. Check the backend and refresh.</div>`;
    }
  }

  document.addEventListener('DOMContentLoaded',init);
})();
