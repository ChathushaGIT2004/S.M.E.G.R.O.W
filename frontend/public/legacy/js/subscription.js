(() => {
  const { api, esc, money, date, pretty, status, modal, closeModal, flash, state, table } = SME;
  const data = { plans: [], current: null, history: [], payments: [] };
  let mountedRoot = null;
  const root = () => mountedRoot || document.getElementById('pageRoot');

  const pricing = (plan, cycle) => {
    const p = plan?.planpricing || {};
    const keys = cycle === 'ANNUAL'
      ? ['annual_lkr','annual','annual_price','yearly_lkr','yearly']
      : ['monthly_lkr','monthly','monthly_price'];
    let value = null;
    for (const k of keys) if (p[k] != null) { value = Number(p[k]); break; }
    if (value == null) value = /FREE/i.test(plan?.plan_name || '') ? 0 : Number(p.price || 0);
    return Number.isFinite(value) ? value : 0;
  };

  const featureList = plan => {
    const f = plan?.planfeatures || {};
    const preferred = [
      ['inventory','Inventory'],['sales','Sales'],['customers','Customers'],['suppliers','Suppliers'],
      ['accounting','Accounting'],['reports','Reports'],['payroll','Payroll'],['tax','Tax']
    ];
    const enabled = preferred.filter(([k]) => f[k] === true).map(([,label]) => label);
    const ai = Array.isArray(f.ai_insights) ? f.ai_insights.length : 0;
    if (ai) enabled.push(`${ai} AI insight types`);
    if (f.max_users != null) enabled.push(`Up to ${f.max_users} users`);
    return enabled.slice(0,7);
  };

  function currentSection(){
    const o = data.current || {};
    const s = o.subscription;
    const p = o.plan;
    if(!s) return `<section class="subscription-current empty-current"><div><span class="eyebrow">Current plan</span><h2>No active subscription</h2><p>Choose the plan that fits your business and complete checkout.</p></div><span class="subscription-state neutral">Not subscribed</span></section>`;
    return `<section class="subscription-current">
      <div class="subscription-current-main"><span class="eyebrow">Current plan</span><div class="subscription-current-title"><h2>${esc(p?.plan_name || `Plan ${s.plan_id}`)}</h2>${status(s.status)}</div><p>${esc(p?.plan_description || 'Your current SMEGROW subscription.')}</p>
        <div class="subscription-current-meta"><span><b>${esc(pretty(s.billing_cycle))}</b><small>Billing cycle</small></span><span><b>${esc(date(s.next_billing_date))}</b><small>Next billing</small></span><span><b>${s.auto_renew?'On':'Off'}</b><small>Auto-renew</small></span><span><b>${esc(pretty(s.payment_status))}</b><small>Payment</small></span></div>
        ${o.cancellation_note ? `<div class="subscription-warning">${esc(o.cancellation_note)}</div>` : ''}
      </div>
      <div class="subscription-current-actions">
        ${s.cancel_at_period_end ? `<button class="primary" data-sub-action="resume" data-sub-id="${s.subscription_id}">Resume auto-renewal</button>` : ''}
        <button class="secondary" data-sub-action="renew" data-sub-id="${s.subscription_id}">Renew now</button>
        <button class="danger" data-sub-action="cancel" data-sub-id="${s.subscription_id}">Cancel plan</button>
      </div>
    </section>`;
  }

  function plansSection(){
    const currentId = data.current?.subscription?.plan_id;
    return `<section><div class="section-head"><div><span class="eyebrow">Plans</span><h3>Choose or change your plan</h3><p>You can upgrade, downgrade, change billing cycle, renew or cancel at any time.</p></div><div class="subscription-cycle-toggle"><button class="active" data-cycle="MONTHLY">Monthly</button><button data-cycle="ANNUAL">Annual</button></div></div>
      <div class="subscription-plan-grid" id="planGrid">${data.plans.map(plan=>planCard(plan,'MONTHLY',currentId)).join('')}</div></section>`;
  }

  function planCard(plan, cycle, currentId){
    const amount = pricing(plan, cycle);
    const s = data.current?.subscription;
    const isCurrentPlan = Number(plan.plan_id) === Number(currentId);
    const samePlanAndCycle = isCurrentPlan && String(s?.billing_cycle || 'MONTHLY') === cycle;
    const label = samePlanAndCycle
      ? 'Current plan'
      : isCurrentPlan
        ? `Switch to ${pretty(cycle)}`
        : s ? 'Change to this plan' : 'Choose plan';
    return `<article class="subscription-plan-card ${isCurrentPlan?'current':''}" data-plan-card="${plan.plan_id}">
      ${isCurrentPlan?'<span class="plan-ribbon">Current plan</span>':''}
      <span class="eyebrow">${esc(plan.plan_name)}</span><h3>${money(amount)}<small> / ${cycle==='ANNUAL'?'year':'month'}</small></h3><p>${esc(plan.plan_description || 'SMEGROW business plan')}</p>
      <ul>${featureList(plan).map(x=>`<li>✓ ${esc(x)}</li>`).join('') || '<li>✓ Core SMEGROW access</li>'}</ul>
      <button class="${samePlanAndCycle?'secondary':'primary'}" data-sub-action="choose-plan" data-plan-id="${plan.plan_id}" data-cycle="${cycle}" ${samePlanAndCycle?'disabled':''}>${esc(label)}</button>
    </article>`;
  }

  function paymentSection(){
    return `<section class="subscription-two-col"><article class="card"><div class="section-head compact"><div><span class="eyebrow">Billing</span><h3>Payment history</h3></div></div>${table([
      {label:'Date',render:x=>date(x.transaction_date)},
      {label:'Plan',render:x=>esc(x.plan_name||'—')},
      {label:'Amount',render:x=>`${esc(x.currency||'LKR')} ${Number(x.amount||0).toLocaleString('en-LK',{minimumFractionDigits:2})}`},
      {label:'Status',render:x=>status(x.status)},
      {label:'Receipt',render:x=>x.receipt_number?`<button class="table-link" data-sub-action="receipt" data-payment-id="${x.transaction_id}">${esc(x.receipt_number)}</button>`:'—'}
    ],data.payments,'No subscription payments yet.')}</article>
    <article class="card"><div class="section-head compact"><div><span class="eyebrow">Lifecycle</span><h3>Subscription history</h3></div></div>${table([
      {label:'Plan',render:x=>esc(data.plans.find(p=>Number(p.plan_id)===Number(x.plan_id))?.plan_name||`Plan ${x.plan_id}`)},
      {label:'Started',render:x=>date(x.start_date)},
      {label:'Ended',render:x=>date(x.end_date)},
      {label:'Cycle',render:x=>esc(pretty(x.billing_cycle))},
      {label:'Status',render:x=>status(x.status)}
    ],data.history,'No subscription history yet.')}</article></section>`;
  }

  function render(){
    root().innerHTML = `<div class="subscription-page"><div class="page-head"><div><span class="eyebrow">SMEGROW</span><h2>Subscription & Billing</h2><p>Manage your SMEGROW plan, billing cycle, payments and renewal preferences.</p></div><div class="actions"><span class="gateway-sim-badge">SECURE CHECKOUT</span></div></div>${currentSection()}${plansSection()}${paymentSection()}</div>`;
    wire();
  }

  async function load(){
    try{
      [data.plans,data.current,data.history,data.payments] = await Promise.all([
        api('/subscription-plans'), api('/subscriptions/current'), api('/subscriptions'), api('/subscriptions/payments')
      ]);
      render();
    }catch(e){ root().innerHTML=`<div class="empty">${esc(e.message)}</div>`; flash(e.message,'err'); }
  }

  function wire(){
    document.querySelectorAll('[data-cycle]').forEach(btn=>btn.addEventListener('click',()=>{
      document.querySelectorAll('[data-cycle]').forEach(x=>x.classList.toggle('active',x===btn));
      const cycle=btn.dataset.cycle;
      const grid=document.getElementById('planGrid');
      if(grid) grid.innerHTML=data.plans.map(p=>planCard(p,cycle,data.current?.subscription?.plan_id)).join('');
      wirePlanButtons();
    }));
    wirePlanButtons();
    document.querySelectorAll('[data-sub-action="cancel"]').forEach(b=>b.addEventListener('click',()=>openCancel(Number(b.dataset.subId))));
    document.querySelectorAll('[data-sub-action="resume"]').forEach(b=>b.addEventListener('click',()=>resume(Number(b.dataset.subId))));
    document.querySelectorAll('[data-sub-action="renew"]').forEach(b=>b.addEventListener('click',()=>openRenew(Number(b.dataset.subId))));
    document.querySelectorAll('[data-sub-action="receipt"]').forEach(b=>b.addEventListener('click',()=>openReceipt(Number(b.dataset.paymentId))));
  }

  function wirePlanButtons(){
    document.querySelectorAll('[data-sub-action="choose-plan"]').forEach(b=>b.addEventListener('click',()=>startCheckout(Number(b.dataset.planId),b.dataset.cycle)));
  }

  async function startCheckout(planId,cycle){
    try{
      const plan=data.plans.find(p=>Number(p.plan_id)===planId);
      const amount=pricing(plan,cycle);
      const s=data.current?.subscription;
      if(amount===0){
        const out=s
          ? await api(`/subscriptions/${s.subscription_id}/change-plan/free`,{method:'POST',body:JSON.stringify({plan_id:planId,billing_cycle:cycle})})
          : await api('/subscriptions',{method:'POST',body:JSON.stringify({plan_id:planId,billing_cycle:cycle})});
        await load();
        showSubscribed(plan?.plan_name || 'FREE', out?.email);
        return;
      }
      const path=s?`/subscriptions/${s.subscription_id}/change-plan/checkout`:'/subscriptions/checkout';
      const checkout=await api(path,{method:'POST',body:JSON.stringify({plan_id:planId,billing_cycle:cycle})});
      openCheckout(checkout);
    }catch(e){flash(e.message,'err')}
  }

  function normalizeCard(value){ return String(value||'').replace(/\D/g,'').slice(0,19); }
  function cardBrand(number){
    if(/^4/.test(number)) return 'VISA';
    if(/^(5[1-5]|2[2-7])/.test(number)) return 'MASTERCARD';
    if(/^3[47]/.test(number)) return 'AMEX';
    return 'CARD';
  }
  function luhn(number){
    let sum=0,alt=false;
    for(let i=number.length-1;i>=0;i--){let n=Number(number[i]);if(alt){n*=2;if(n>9)n-=9}sum+=n;alt=!alt}
    return number.length>=13 && sum%10===0;
  }
  function expiryValid(value){
    const m=String(value||'').trim().match(/^(0[1-9]|1[0-2])\/(\d{2})$/);
    if(!m) return false;
    const month=Number(m[1]), year=2000+Number(m[2]);
    const now=new Date();
    return year>now.getFullYear() || (year===now.getFullYear() && month>=now.getMonth()+1);
  }

  function openCheckout(checkout){
    modal('Secure Checkout',`<div class="gateway-sim subscription-checkout-real">
      <div class="gateway-sim-head"><span class="gateway-shield">▣</span><div><b>SMEGROW Secure Checkout</b><small>Complete your subscription payment securely.</small></div></div>
      <div class="gateway-summary"><div><span>Plan</span><b>${esc(checkout.target_plan_name)}</b></div><div><span>Billing</span><b>${esc(pretty(checkout.billing_cycle))}</b></div><div><span>Amount</span><b>${esc(checkout.currency)} ${Number(checkout.amount||0).toLocaleString('en-LK',{minimumFractionDigits:2})}</b></div><div><span>Action</span><b>${esc(pretty(checkout.action))}</b></div></div>
      <div class="secure-checkout-card">
        <label><span>Cardholder name</span><input autocomplete="cc-name" id="checkoutCardName" placeholder="Name on card"></label>
        <label class="wide"><span>Card number</span><input inputmode="numeric" autocomplete="cc-number" id="checkoutCardNumber" maxlength="23" placeholder="4242 4242 4242 4242"></label>
        <label><span>Expiry</span><input inputmode="numeric" autocomplete="cc-exp" id="checkoutExpiry" maxlength="5" placeholder="MM/YY"></label>
        <label><span>CVV</span><input inputmode="numeric" autocomplete="cc-csc" id="checkoutCvv" maxlength="4" placeholder="123" type="password"></label>
      </div>
      <div class="checkout-security-note">🔒 Your full card number and CVV are not stored in SMEGROW.</div>
      <div class="gateway-actions"><button class="primary" id="completeCheckout">Pay ${esc(checkout.currency)} ${Number(checkout.amount||0).toLocaleString('en-LK',{minimumFractionDigits:2})}</button><button class="secondary" id="cancelCheckout">Cancel</button></div>
      <small class="muted">Checkout ID: ${esc(checkout.checkout_id)}</small>
    </div>`,'Secure Checkout');

    const number=document.getElementById('checkoutCardNumber');
    number?.addEventListener('input',()=>{
      const digits=normalizeCard(number.value);
      number.value=digits.replace(/(.{4})/g,'$1 ').trim();
    });
    document.getElementById('checkoutExpiry')?.addEventListener('input',e=>{
      let d=String(e.target.value||'').replace(/\D/g,'').slice(0,4);
      if(d.length>2)d=d.slice(0,2)+'/'+d.slice(2);
      e.target.value=d;
    });
    document.getElementById('checkoutCvv')?.addEventListener('input',e=>{e.target.value=String(e.target.value||'').replace(/\D/g,'').slice(0,4)});
    document.getElementById('completeCheckout')?.addEventListener('click',()=>completeCheckout(checkout));
    document.getElementById('cancelCheckout')?.addEventListener('click',()=>cancelCheckout(checkout));
  }

  async function completeCheckout(checkout){
    const cardholder=String(document.getElementById('checkoutCardName')?.value||'').trim();
    const number=normalizeCard(document.getElementById('checkoutCardNumber')?.value);
    const expiry=String(document.getElementById('checkoutExpiry')?.value||'').trim();
    const cvv=String(document.getElementById('checkoutCvv')?.value||'').trim();
    if(cardholder.length<2){flash('Enter the cardholder name.','err');return}
    if(!luhn(number)){flash('Enter a valid card number.','err');return}
    if(!expiryValid(expiry)){flash('Enter a valid future expiry date.','err');return}
    if(!/^\d{3,4}$/.test(cvv)){flash('Enter a valid CVV.','err');return}

    const button=document.getElementById('completeCheckout');
    if(button){button.disabled=true;button.textContent='Processing…'}
    try{
      const out=await api(`/subscriptions/checkout/${encodeURIComponent(checkout.checkout_id)}/complete`,{
        method:'POST',
        body:JSON.stringify({cardholder_name:cardholder,payment_brand:cardBrand(number),card_last4:number.slice(-4)})
      });
      closeModal();
      await load();
      const plan=out?.subscription?.plan_id
        ? data.plans.find(p=>Number(p.plan_id)===Number(out.subscription.plan_id))?.plan_name
        : checkout.target_plan_name;
      showSubscribed(plan||checkout.target_plan_name,out?.email,out?.checkout?.transaction_id);
    }catch(e){
      if(button){button.disabled=false;button.textContent=`Pay ${checkout.currency} ${Number(checkout.amount||0).toLocaleString('en-LK',{minimumFractionDigits:2})}`}
      flash(e.message,'err');
    }
  }

  async function cancelCheckout(checkout){
    try{await api(`/subscriptions/checkout/${encodeURIComponent(checkout.checkout_id)}/cancel`,{method:'POST'});}catch{}
    closeModal();
    flash('Checkout cancelled.');
  }

  function showSubscribed(planName,email,transactionId){
    const emailLine=email?.sent
      ? `<div class="subscription-success-email">✓ Confirmation email sent to <b>${esc(email.to)}</b></div>`
      : email?.to
        ? `<div class="subscription-warning">Subscription is active, but the confirmation email could not be sent. Check SMTP settings.</div>`
        : '';
    modal('Subscription active',`<div class="subscription-success-panel">
      <div class="subscription-success-icon">✓</div>
      <span class="eyebrow">Subscription confirmed</span>
      <h2>You're subscribed to ${esc(planName)}</h2>
      <p>Your plan is active and ready to use.</p>
      ${emailLine}
      <div class="gateway-actions">${transactionId?`<button class="secondary" id="successReceipt">View receipt</button>`:''}<button class="primary" data-modal-close>Continue</button></div>
    </div>`,'Subscription');
    document.getElementById('successReceipt')?.addEventListener('click',()=>{closeModal();openReceipt(transactionId)});
  }

  function openCancel(id){
    modal('Cancel subscription',`<div class="subscription-cancel-box"><p>You can cancel immediately or stop renewal and keep access until the current billing period ends.</p><label><span>Cancellation timing</span><select id="cancelMode"><option value="END_OF_PERIOD">Keep access until period ends</option><option value="IMMEDIATE">Cancel immediately</option></select></label><label><span>Reason (optional)</span><textarea id="cancelReason" rows="3" placeholder="Why are you cancelling?"></textarea></label><div class="form-actions"><button class="secondary" data-modal-close>Keep subscription</button><button class="danger" id="confirmCancel">Confirm cancellation</button></div></div>`,'Subscription');
    document.getElementById('confirmCancel')?.addEventListener('click',async()=>{
      try{await api(`/subscriptions/${id}/cancel`,{method:'POST',body:JSON.stringify({mode:document.getElementById('cancelMode').value,reason:document.getElementById('cancelReason').value||null})});closeModal();flash('Cancellation updated.');await load()}catch(e){flash(e.message,'err')}
    });
  }

  async function resume(id){
    try{await api(`/subscriptions/${id}/resume`,{method:'POST'});flash('Auto-renewal resumed.');await load()}catch(e){flash(e.message,'err')}
  }

  async function openRenew(id){
    try{const s=data.current?.subscription;const checkout=await api(`/subscriptions/${id}/renew/checkout`,{method:'POST',body:JSON.stringify({billing_cycle:s?.billing_cycle||'MONTHLY'})});openCheckout(checkout)}catch(e){flash(e.message,'err')}
  }

  async function openReceipt(id){
    try{
      const r=await api(`/subscriptions/payments/${id}/receipt`);
      modal('Payment receipt',`<div class="subscription-receipt"><div class="receipt-logo">SMEGROW</div><h3>Payment Receipt</h3><div class="receipt-grid"><span>Receipt</span><b>${esc(r.receipt_number)}</b><span>Plan</span><b>${esc(r.plan_name)}</b><span>Billing cycle</span><b>${esc(pretty(r.billing_cycle))}</b><span>Amount paid</span><b>${esc(r.currency)} ${Number(r.amount||0).toLocaleString('en-LK',{minimumFractionDigits:2})}</b><span>Method</span><b>${esc(r.payment_method)}</b><span>Checkout</span><b>${esc(r.gateway)}</b><span>Paid at</span><b>${esc(r.paid_at||'—')}</b></div></div>`,'Billing');
    }catch(e){flash(e.message,'err')}
  }

  async function mount(target){
    mountedRoot = target || document.getElementById('pageRoot');
    if(!mountedRoot) return;
    if(String(state.role||'').toUpperCase()!=='OWNER'){
      mountedRoot.innerHTML='<div class="empty">Subscription management is available to the business owner only.</div>';
      return;
    }
    mountedRoot.innerHTML='<div class="empty">Loading subscription information…</div>';
    await load();
  }

  // The full manager is mounted inside Business Administration → Subscription.
  // Keep the auto-mount only as backwards compatibility for an old direct page.
  document.addEventListener('DOMContentLoaded',()=>{
    if(document.body.dataset.page==='subscription') mount();
  });

  window.SMESubscriptionManager={mount,load};
})();
