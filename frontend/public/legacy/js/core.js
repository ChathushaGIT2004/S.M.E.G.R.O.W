
const SME = (() => {
  const STORE = {
    base:"smegrow_api_base", token:"smegrow_token", temp:"smegrow_temp_token",
    businessName:"smegrow_business_name", role:"smegrow_role", userName:"smegrow_user_name",
    // Legacy keys are retained only so old ID values can be removed during migration.
    legacyBusiness:"smegrow_business_id", legacyBusinessUser:"smegrow_business_user_id"
  };
  const state = {
    base: "/api",
    token: localStorage.getItem(STORE.token) || "",
    businessName: localStorage.getItem(STORE.businessName)||"Business",
    role: localStorage.getItem(STORE.role)||"",
    page: document.body.dataset.page || ""
  };
  localStorage.removeItem(STORE.legacyBusiness);
  localStorage.removeItem(STORE.legacyBusinessUser);
  const nav = [
    ["Workspace",[
      ["/dashboard","dashboard","⌂","Dashboard"],["/my-account","my-account","●","My Account"],["/learn","learn","?","Learn SMEGROW"],["/help","help","i","Help"],["/analytics","analytics","◫","Analytics"]
    ]],
    ["Operations",[
      ["/sales","sales","▤","Sales"],["/inventory","inventory","▦","Inventory"],["/suppliers","suppliers","◈","Suppliers"],["/customers","customers","◎","Customers & CRM"],["/expenses","expenses","◒","Expenses"]
    ]],
    ["Finance",[
      ["/finance","finance","₨","Finance"],["/accounting","accounting","≡","Accounting"],["/tax","tax","%","Tax"],["/assets","assets","◇","Assets"]
    ]],
    ["Intelligence",[
      ["/ai","ai","✦","AI Overview"],["/reports","reports","▧","Reports"]
    ]],
    ["Administration",[
      ["/business-admin","business-admin","♜","Business Administration"],["/notifications","notifications","◉","Business Alerts"],["/settings","settings","⚙","Settings"]
    ]]
  ];
  function authHeaders(json=true){
    const h={}; if(json) h["Content-Type"]="application/json"; if(state.token) h["Authorization"]=`Bearer ${state.token}`; return h;
  }
  async function api(path, opt={}){
    const isForm=typeof FormData!=="undefined" && opt.body instanceof FormData;
    const method=String(opt.method||"GET").toUpperCase();
    const headers={...authHeaders(opt.body!==undefined && !isForm),...(opt.headers||{})};
    const permission=opt.permission||window.SMEPermissions?.resolve?.(path,method);
    if(state.token&&permission)headers.Permission=permission;
    const res=await fetch(state.base+path,{...opt,method,headers});
    if(res.status===401){ clearSession(); if(!location.pathname.endsWith("/")) location.href="/login"; throw new Error("Session expired");}
    const ct=res.headers.get("content-type")||"";
    let data;
    if(ct.includes("application/json")){
      data=await res.json();
    }else{
      const text=await res.text();
      data={message:text?.trim()||`Request failed (${res.status})`};
    }
    if(!res.ok){
      const detail=data?.detail;
      let message='';
      if(Array.isArray(detail)){
        message=detail.map(x=>{
          const loc=Array.isArray(x?.loc)?x.loc.filter(v=>v!=="body").join(" → "):"";
          return `${loc?loc+": ":""}${x?.msg||x?.message||"Invalid value"}`;
        }).join(" · ");
      }else if(detail && typeof detail==="object"){
        message=detail.message||detail.error||JSON.stringify(detail);
      }else{
        message=detail||data?.message||data?.error||`Request failed (${res.status})`;
      }
      throw new Error(String(message||`Request failed (${res.status})`));
    }
    return data?.data!==undefined?data.data:data;
  }
  async function download(path, filename){
    const headers=authHeaders(false);const permission=window.SMEPermissions?.resolve?.(path,"GET");if(state.token&&permission)headers.Permission=permission;const res=await fetch(state.base+path,{headers}); if(!res.ok) throw new Error(`Download failed (${res.status})`);
    const blob=await res.blob(), a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=filename||"download"; a.click(); URL.revokeObjectURL(a.href);
  }
  function clearWorkspaceCache(){
    try{
      sessionStorage.removeItem("smegrow_access_profile");
      [...Object.keys(sessionStorage)].filter(k=>k.startsWith("smegrow_onboarding_checked_")).forEach(k=>sessionStorage.removeItem(k));
    }catch{}
  }
  function setSession(data){
    state.token=data.session_token||state.token;
    state.businessName=data.business_name||state.businessName||"Business";
    state.role=data.role||state.role||"";
    localStorage.setItem(STORE.token,state.token);
    localStorage.setItem(STORE.businessName,state.businessName);
    localStorage.setItem(STORE.role,state.role);
    // Authentication/business switching is opaque-reference based. Never persist
    // Business or BusinessUser primary keys in browser session state.
    localStorage.removeItem(STORE.legacyBusiness);
    localStorage.removeItem(STORE.legacyBusinessUser);
  }
  function clearSession(){
    [STORE.token,STORE.temp,STORE.businessName,STORE.role,STORE.legacyBusiness,STORE.legacyBusinessUser].forEach(k=>localStorage.removeItem(k));
    clearWorkspaceCache();
    state.token=""; state.businessName="Business"; state.role="";
  }
  function flash(msg,type="ok"){const el=document.getElementById("flash")||document.getElementById("authFlash");if(!el)return;el.textContent=msg;el.className=`flash show ${type}`;clearTimeout(flash.t);flash.t=setTimeout(()=>el.classList.remove("show"),5000)}
  function money(v){return `Rs. ${Number(v||0).toLocaleString("en-LK",{minimumFractionDigits:2,maximumFractionDigits:2})}`}
  function date(v){if(!v)return"—";try{return new Date(v).toLocaleDateString("en-LK")}catch{return v}}
  function pretty(v){return String(v??"").replaceAll("_"," ").toLowerCase().replace(/\b\w/g,c=>c.toUpperCase())}
  function status(v){return `<span class="status ${String(v||"").toLowerCase()}">${pretty(v||"—")}</span>`}
  function esc(v=""){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]))}
  function assetUrl(url){
    if(!url)return "";
    if(/^https?:\/\//i.test(url)||url.startsWith("data:")||url.startsWith("blob:"))return url;
    if(url.startsWith("/media/"))return url;
    if(url.startsWith("/")) return "/media"+url;
    return "/media/"+url;
  }
  function query(obj){const p=new URLSearchParams();Object.entries(obj||{}).forEach(([k,v])=>{if(v!==""&&v!=null)p.set(k,v)});const s=p.toString();return s?`?${s}`:""}
  function modal(title, body, eyebrow="Details"){
    document.getElementById("modalTitle").textContent=title;
    document.getElementById("modalEyebrow").textContent=eyebrow;
    const bodyEl=document.getElementById("modalBody");
    bodyEl.innerHTML=body;
    window.SMEPermissions?.enforceActions?.(bodyEl);
    bodyEl.querySelectorAll("[data-modal-close]").forEach(b=>b.addEventListener("click",closeModal));
    document.getElementById("modal").classList.add("show")
  }
  function closeModal(){document.getElementById("modal")?.classList.remove("show")}
  function form(fields, submitText="Save", id="entityForm"){
    return `<form id="${id}"><div class="form-grid">${fields.map(f=>{
      if(f.type==="textarea")return `<label class="${f.span?'span2':''}">${f.label}<textarea name="${f.name}" rows="3" ${f.required?"required":""}>${esc(f.value||"")}</textarea></label>`;
      if(f.type==="select")return `<label>${f.label}<select name="${f.name}" ${f.required?"required":""}>${(f.options||[]).map(o=>`<option value="${esc(o.value??o)}" ${String(o.value??o)===String(f.value)?"selected":""}>${esc(o.label??pretty(o))}</option>`).join("")}</select></label>`;
      return `<label class="${f.span?'span2':''}">${f.label}<input name="${f.name}" type="${f.type||"text"}" value="${esc(f.value||"")}" ${f.step?`step="${f.step}"`:""} ${f.min!=null?`min="${f.min}"`:""} ${f.required?"required":""}></label>`
    }).join("")}</div><div class="form-actions"><button type="button" class="secondary" data-modal-close>Cancel</button><button class="primary" type="submit">${submitText}</button></div></form>`
  }
  function table(cols, rows, empty="No records found."){
    if(!rows?.length)return `<div class="empty">${empty}</div>`;
    return `<div class="table-wrap"><table class="data-table"><thead><tr>${cols.map(c=>`<th class="${c.cls||""}">${c.label}</th>`).join("")}</tr></thead><tbody>${rows.map(r=>`<tr>${cols.map(c=>`<td class="${c.cls||""}">${c.render?c.render(r):esc(r[c.key]??"—")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
  }
  function pageHead(title,desc,actions=""){return `<div class="page-head"><div><span class="eyebrow">SMEGROW</span><h2>${title}</h2><p>${desc}</p></div><div class="actions">${actions}</div></div>`}
  function kpis(items){return `<div class="grid kpi-grid">${items.map(i=>`<article class="card kpi ${i.tone||""}"><span>${i.label}${i.tag?` <em class="metric-tag">${esc(i.tag)}</em>`:""}</span><strong>${i.value}</strong><small>${i.note||""}</small></article>`).join("")}</div>`}

  let businessSwitcher=null;
  function closeBusinessSwitcher(){
    businessSwitcher?.remove(); businessSwitcher=null;
    document.querySelectorAll('[data-action="business-menu"].is-open').forEach(x=>x.classList.remove("is-open"));
  }
  function positionBusinessSwitcher(anchor,popover){
    const r=anchor.getBoundingClientRect();
    const gap=8, width=Math.min(336,window.innerWidth-24);
    popover.style.width=`${width}px`;
    let left=Math.max(12,Math.min(window.innerWidth-width-12,r.right-width));
    let top=r.bottom+gap;
    popover.classList.remove("opens-up");
    document.body.appendChild(popover);
    const h=Math.min(popover.scrollHeight,520,window.innerHeight-24);
    if(top+h>window.innerHeight-12 && r.top-h-gap>12){top=r.top-h-gap;popover.classList.add("opens-up")}
    popover.style.left=`${left}px`; popover.style.top=`${Math.max(12,top)}px`;
  }
  function switchLogo(option){
    if(option.logo_url)return `<img src="${esc(assetUrl(option.logo_url))}" alt="${esc(option.business_name||"Business")} logo">`;
    return esc(String(option.business_name||"B").charAt(0).toUpperCase());
  }
  async function switchToBusiness(switchRef,row){
    if(!switchRef||row?.disabled)return;
    try{
      if(row){row.classList.add("is-switching");row.disabled=true;row.querySelector(".compact-switch-state").textContent="…"}
      const next=await api("/authentication/switch-business",{method:"POST",body:JSON.stringify({switch_ref:switchRef})});
      setSession(next);
      clearWorkspaceCache();
      closeBusinessSwitcher();
      location.href="/dashboard";
    }catch(err){
      if(row){row.classList.remove("is-switching");row.disabled=false;const stateNode=row.querySelector(".compact-switch-state");if(stateNode)stateNode.textContent="→"}
      flash(err.message,"err");
    }
  }
  async function openBusinessSwitcher(anchor){
    if(businessSwitcher){closeBusinessSwitcher();return}
    anchor.classList.add("is-open");
    const pop=document.createElement("div");
    pop.className="business-switch-popover";
    pop.innerHTML=`<div class="compact-switch-loading"><span></span><div><b>Loading businesses</b><small>Checking workspaces available to this signed-in account.</small></div></div>`;
    businessSwitcher=pop;
    positionBusinessSwitcher(anchor,pop);
    try{
      const result=await api("/authentication/switch-options");
      if(businessSwitcher!==pop)return;
      const items=result?.items||[];
      pop.innerHTML=`
        <div class="compact-account-head"><div class="compact-account-avatar">${esc(String(state.businessName||"B").charAt(0).toUpperCase())}</div><div class="compact-account-copy"><small>Current workspace</small><b>${esc(state.businessName)}</b><span>${esc(pretty(state.role||"Business role"))}</span></div></div>
        <div class="compact-switch-title"><b>Switch business</b><small>${items.length} available</small></div>
        <div class="compact-switch-list">${items.length?items.map((x,i)=>`<button type="button" class="compact-switch-row ${x.is_current?"is-active":""}" data-switch-index="${i}" ${x.is_current?"disabled":""}><span class="compact-switch-logo">${switchLogo(x)}</span><span class="compact-switch-copy"><b>${esc(x.business_name||"Business")}</b><small>${esc(pretty(x.role||"Role"))}${x.industry?` · ${esc(pretty(x.industry))}`:""}</small></span><span class="compact-switch-state">${x.is_current?"✓":"→"}</span></button>`).join(""):`<div class="compact-switch-empty">No other active businesses are available.</div>`}</div>
        <div class="compact-switch-actions"><a href="/business-admin?tab=business">Manage business</a><a href="/login?create-business=1">Create business</a></div>`;
      pop.querySelectorAll("[data-switch-index]").forEach(row=>{
        const option=items[Number(row.dataset.switchIndex)];
        if(option&&!option.is_current)row.addEventListener("click",()=>switchToBusiness(option.switch_ref,row));
      });
      positionBusinessSwitcher(anchor,pop);
    }catch(err){
      if(businessSwitcher!==pop)return;
      pop.innerHTML=`<div class="compact-switch-error"><b>Could not load businesses</b><small>${esc(err.message)}</small><button type="button" data-switch-retry>Try again</button></div>`;
      pop.querySelector("[data-switch-retry]")?.addEventListener("click",()=>{closeBusinessSwitcher();openBusinessSwitcher(anchor)});
      positionBusinessSwitcher(anchor,pop);
    }
  }

  function renderShell(){
    if(document.body.classList.contains("auth-body"))return;
    if(!state.token){location.href="/login";return}
    document.getElementById("businessChip").innerHTML=`<span class="business-chip-logo" data-business-logo>${esc(state.businessName).charAt(0)}</span><span><b>${esc(state.businessName)}</b><small>${esc(state.role||"Business role")}</small></span>`;
    document.getElementById("profileBusiness").textContent=state.businessName;document.getElementById("profileRole").textContent=state.role||"Role";
    const topActions=document.querySelector(".top-actions");
    if(topActions && !topActions.querySelector("[data-global-help]")){
      const helpLink=document.createElement("a");
      helpLink.href="/help"; helpLink.className="icon-btn"; helpLink.dataset.globalHelp="1"; helpLink.title="Help & guides"; helpLink.setAttribute("aria-label","Open Help"); helpLink.textContent="?";
      const profile=topActions.querySelector(".profile");
      if(profile) topActions.insertBefore(helpLink,profile); else topActions.appendChild(helpLink);
    }
    api("/business/current").then(b=>{
      const logo=document.querySelector("[data-business-logo]");
      if(logo&&b.logo_url)logo.innerHTML=`<img src="${esc(assetUrl(b.logo_url))}" alt="${esc(b.name||state.businessName)} logo">`;
    }).catch(()=>{});
    const visibleNav=nav.map(([g,items])=>[g,items.filter(([href,p])=>{
      if(["dashboard","my-account","learn","help"].includes(p))return true;
      return window.SMEPermissions?.canPage?.(p)!==false;
    })]).filter(([,items])=>items.length);
    document.getElementById("nav").innerHTML=visibleNav.map(([g,items])=>`<div class="nav-group">${g}</div>${items.map(([href,p,ico,label])=>`<a href="${href}" class="${state.page===p?'active':''}"><span class="ico">${ico}</span>${label}</a>`).join("")}`).join("");
    document.querySelectorAll("[data-action]").forEach(el=>el.addEventListener("click",async()=>{
      const a=el.dataset.action;if(a==="menu")document.getElementById("sidebar").classList.toggle("open");
      if(a==="theme")cycleTheme();if(a==="refresh")window.SMEPages?.load?.();if(a==="close-modal")closeModal();
      if(a==="logout"){try{await api("/security/logout",{method:"POST"})}catch{} clearSession();location.href="/login"}
      if(a==="business-menu")openBusinessSwitcher(el);
    }));
    checkApi();
    checkFirstTimeGuide();
    window.SMEPermissions?.enforceActions?.(document);
    const pageRoot=document.getElementById("pageRoot");
    if(pageRoot&&window.MutationObserver){new MutationObserver(()=>window.SMEPermissions?.enforceActions?.(pageRoot)).observe(pageRoot,{childList:true,subtree:true});}
  }
  async function checkFirstTimeGuide(){
    if(state.page==="learn" || state.page==="help" || !state.token)return;
    const workspaceKey=encodeURIComponent(`${state.businessName||"business"}|${state.role||"role"}`);
    const key=`smegrow_onboarding_checked_${workspaceKey}`;
    if(sessionStorage.getItem(key)==="1")return;
    try{
      const statusData=await api("/my-account/onboarding");
      sessionStorage.setItem(key,"1");
      if(statusData && statusData.completed===false){
        location.href="/learn?welcome=1";
      }
    }catch(_){
      // Never block normal SMEGROW usage if the optional guide check fails.
    }
  }
  async function checkApi(){const p=document.getElementById("apiPill");if(!p)return;try{const r=await fetch("/health");p.classList.toggle("ok",r.ok);p.classList.toggle("bad",!r.ok)}catch{p.classList.add("bad")}}
  function cycleTheme(){ if(window.SMETheme){ window.SMETheme.cycleTheme(); } }
  
  document.addEventListener("DOMContentLoaded",()=>{
    const profile=document.querySelector('[data-action="business-menu"]');
    if(profile&&!profile.querySelector(".profile-switch-chevron")){const chevron=document.createElement("span");chevron.className="profile-switch-chevron";chevron.textContent="⌄";profile.appendChild(chevron)}
    renderShell();
    document.getElementById("modal")?.addEventListener("click",e=>{if(e.target.id==="modal")closeModal()});
  });
  document.addEventListener("click",e=>{if(businessSwitcher&&!businessSwitcher.contains(e.target)&&!e.target.closest?.('[data-action="business-menu"]'))closeBusinessSwitcher()});
  document.addEventListener("keydown",e=>{if(e.key==="Escape")closeBusinessSwitcher()});
  window.addEventListener("resize",()=>{if(businessSwitcher)closeBusinessSwitcher()});
  return {STORE,state,api,download,assetUrl,setSession,clearSession,flash,money,date,pretty,status,esc,query,modal,closeModal,form,table,pageHead,kpis,cycleTheme,openBusinessSwitcher,closeBusinessSwitcher};
})();
