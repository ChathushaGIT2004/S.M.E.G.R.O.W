(()=>{
  const {api,download,assetUrl,flash,money,date,pretty,status,esc,kpis,modal,closeModal,state,table}=SME;
  const params=new URLSearchParams(location.search);
  const data={tab:params.get("tab")||"business",business:null,summary:null,account:null,config:null,members:[],invitations:[],activity:[],payroll:[],requests:[],importConfig:null,importType:"CUSTOMERS",importFile:null,importPreview:null,importResult:null,importMapping:{},importSelectedSource:null,importMappingDirty:false,exportType:"ALL",exportFormat:"xlsx",exportStart:"",exportEnd:"",subscriptionLoaded:false,subscriptionLoading:false,subscriptionCurrent:null,subscriptionPlans:[],subscriptionPayments:[],subscriptionHistory:[]};
  const root=()=>document.getElementById("pageRoot");
  const isOwner=()=>String(state.role||"").toUpperCase()==="OWNER";
  const member=id=>data.members.find(x=>Number(x.business_user_id)===Number(id));
  const isPrimary=()=>!!data.account?.access?.is_primary_owner;
  const val=(o,p,d="")=>p.split(".").reduce((a,k)=>a?.[k],o)??d;
  const employeeName=id=>member(id)?.name||`Member #${id}`;
  const memberTitle=m=>m.role==="EMPLOYEE"?(val(m,"role_data.employment.designation")||"Employee"):m.role==="PARTNER"?(val(m,"role_data.partnership.title")||"Business Partner"):(m.is_primary_owner?"Primary Owner":"Business Owner");

  async function fillBusinessTypeSelect(select,currentValue){
    if(!select)return;
    try{
      const response=await fetch('/public/business-types',{headers:{Accept:'application/json'}});
      const body=await response.json();
      if(!response.ok||body?.success===false)throw new Error(body?.message||'Unable to load business types.');
      const catalog=body?.data||body||{};
      const rows=(catalog.groups||[]).flatMap(group=>(group.business_types||[]).map(item=>({...item,group_label:group.label})));
      select.innerHTML=rows.map(item=>`<option value="${esc(item.code)}">${esc(item.label)} — ${esc(item.group_label||'')}</option>`).join('');
      const direct=rows.find(x=>String(x.code).toUpperCase()===String(currentValue||'').toUpperCase());
      if(direct)select.value=direct.code;
      else if(currentValue){
        const option=document.createElement('option'); option.value=currentValue; option.textContent=`Current / legacy: ${currentValue}`; select.prepend(option); select.value=currentValue;
      }
    }catch(err){
      select.innerHTML=`<option value="${esc(currentValue||'')}">${esc(currentValue||'Unable to load business types')}</option>`;
    }
  }

  const avatar=m=>m?.profile_image_url?`<img src="${esc(assetUrl(m.profile_image_url))}" alt="${esc(m.name)}">`:esc((m?.name||"?").charAt(0).toUpperCase());

  function head(){
    const s=data.summary||{};
    root().innerHTML=`${SME.pageHead("Business Administration","Owner workspace for business identity, people, payroll, requests, access and subscription management.",`<button class="secondary" onclick="location.href='/my-account'">My Account</button>`)}
      ${kpis([{label:"Business Users",value:s.team_members??"…",note:"Owners, partners and employees"},{label:"Employees",value:s.employees??"…",note:"Workforce memberships"},{label:"Active",value:s.active??"…",note:"Current business access"},{label:"Pending Invites",value:s.pending_invitations??"…",note:"Awaiting acceptance"},{label:"This Month Payroll",value:money(monthPayroll()),note:"Current payroll period"},{label:"Pending Requests",value:data.requests.filter(x=>x.status==="PENDING").length,note:"Need owner decision"}])}
      <div class="admin-tabs">${[["business","Business"],["people","People"],["payroll","Payroll"],["requests","Requests"],["access","Access"],["subscription","Subscription"],["import","Import Data"],["export","Export Data"],["activity","Activity"]].map(([k,l])=>`<button class="admin-tab ${data.tab===k?"active":""}" data-tab="${k}">${l}</button>`).join("")}</div><div id="adminPanel"></div>`;
    document.querySelectorAll("[data-tab]").forEach(b=>b.addEventListener("click",()=>{data.tab=b.dataset.tab;history.replaceState(null,"",`/business-admin?tab=${data.tab}`);head()}));render();
  }
  function render(){const p=document.getElementById("adminPanel");if(!p)return;({business:renderBusiness,people:renderPeople,payroll:renderPayroll,requests:renderRequests,access:renderAccess,subscription:renderSubscription,import:renderImport,export:renderExport,activity:renderActivity}[data.tab]||renderBusiness)(p)}
  function monthPayroll(){const now=new Date();return data.payroll.filter(x=>{const d=new Date(x.payperiod_end_date);return d.getFullYear()===now.getFullYear()&&d.getMonth()===now.getMonth()}).reduce((a,x)=>a+Number(x.total_pay||0),0)}


  function renderSubscription(panel){
    panel.innerHTML=`<article class="card admin-card"><div class="admin-section-title"><div><h3>Subscription & Billing</h3><p>Loading plan management…</p></div></div><div class="admin-empty">Loading subscription information…</div></article>`;
    const manager=window.SMESubscriptionManager;
    if(!manager?.mount){
      panel.innerHTML=`<article class="card admin-card"><h3>Subscription & Billing</h3><p>The subscription manager could not be loaded. Refresh the page and try again.</p></article>`;
      return;
    }
    manager.mount(panel);
  }

  function renderBusiness(panel){const b=data.business||{};panel.innerHTML=`<div class="admin-split"><article class="card admin-card"><h3>Business Information</h3><p class="muted">Business-owned identity. Personal owner information belongs in My Account.</p><div class="logo-edit"><div class="business-logo-large">${b.logo_url?`<img src="${esc(assetUrl(b.logo_url))}" alt="Business logo">`:esc((b.name||"B").charAt(0))}</div><div><label class="secondary" style="cursor:pointer">Upload Logo<input id="businessLogo" type="file" accept="image/png,image/jpeg,image/webp" hidden></label></div></div><form id="businessForm"><div class="form-grid"><label>Business Name<input name="name" required value="${esc(b.name||"")}"></label><label>Legal Name<input name="legal_name" value="${esc(b.legal_name||"")}"></label><label>Registration No.<input name="registration_no" value="${esc(b.registration_no||"")}"></label><label>Tax / TIN<input name="tax_id" value="${esc(b.tax_id||"")}"></label><label>Business Phone<input name="contact_number" value="${esc(b.contact_number||"")}"></label><label>Business Email<input name="email" type="email" value="${esc(b.email||"")}"></label><label>Website<input name="website" value="${esc(b.website||"")}"></label><label>Business Type<select name="industry" id="businessAdminIndustry"><option value="${esc(b.industry||"")}">Loading business types…</option></select></label><label>Currency<input name="currency" maxlength="3" value="${esc(b.currency||"LKR")}"></label><label class="span2">Address<textarea name="address" rows="3">${esc(b.address||"")}</textarea></label></div><div class="form-actions"><button class="primary">Update Business</button></div></form></article><article class="card admin-card danger-zone"><h3>Danger Zone</h3><p>Deleting a business removes it from active use, disables all memberships and active sessions, and cancels pending invitations. Historical records remain stored for audit integrity.</p><div class="read-only-note">Only the Primary Owner can perform this action.</div><button class="danger" id="deleteBusiness" ${isPrimary()?"":"disabled"}>Delete Business</button></article></div>`;
    fillBusinessTypeSelect(document.getElementById("businessAdminIndustry"),b.industry);
    document.getElementById("businessForm")?.addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);const payload={};["name","legal_name","registration_no","tax_id","contact_number","email","website","industry","currency","address"].forEach(k=>{const v=String(f.get(k)||"").trim();payload[k]=v||null});try{data.business=await api("/business/current",{method:"PATCH",body:JSON.stringify(payload)});state.businessName=data.business.name;localStorage.setItem(SME.STORE.businessName,data.business.name);flash("Business information updated.");head()}catch(err){flash(err.message,"err")}});
    document.getElementById("businessLogo")?.addEventListener("change",async e=>{const file=e.target.files?.[0];if(!file)return;const fd=new FormData();fd.append("file",file);try{data.business=await api("/business/current/logo",{method:"POST",body:fd});flash("Business logo updated.");head()}catch(err){flash(err.message,"err")}});
    document.getElementById("deleteBusiness")?.addEventListener("click",()=>{modal("Delete Business",`<form id="deleteBusinessForm"><p>This action disables this business and every business membership. Historical data is preserved, but the workspace will no longer be active.</p><label>Type <b>${esc(b.name)}</b> to confirm<input name="confirmation_name" required autocomplete="off"></label><label>Reason<textarea name="reason" rows="3"></textarea></label><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="danger">Delete Business</button></div></form>`,`Danger Zone`);document.getElementById("deleteBusinessForm").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);if(!confirm("Delete this business from active use?"))return;try{await api("/business-admin/business/delete",{method:"POST",body:JSON.stringify({confirmation_name:f.get("confirmation_name"),reason:String(f.get("reason")||"").trim()||null})});SME.clearSession();location.href="/login"}catch(err){flash(err.message,"err")}})})
  }

  function card(m){return `<article class="member-card" data-member="${m.business_user_id}"><div class="member-avatar">${avatar(m)}</div><div class="member-main"><h3>${esc(m.name)}</h3><p>${esc(memberTitle(m))}</p><p>${esc(m.email)}</p><div class="member-tags"><span class="role-badge">${esc(m.is_primary_owner?"Primary Owner":pretty(m.role))}</span>${m.permission_profile?`<span class="profile-badge">${esc(pretty(m.permission_profile))}</span>`:""}${status(m.status)}</div></div></article>`}
  function renderPeople(panel){const active=data.members.filter(x=>x.status!=="REMOVED");const pending=data.invitations.filter(x=>x.status==="PENDING");panel.innerHTML=`<div class="admin-toolbar"><div><b>Business People</b><p>Personal identity is user-owned. Here you manage business membership, employment and compensation.</p></div><button class="primary" id="addMember">+ Invite Business User</button></div><div class="member-grid">${active.map(card).join("")||`<div class="admin-empty">No business users found.</div>`}</div><div class="admin-section-title"><div><h3>Pending Invitations</h3><p>Secure invitations waiting for acceptance.</p></div></div><article class="card admin-card">${pending.length?pending.map(i=>`<div class="invite-row"><div><b>${esc(i.name)}</b><p>${esc(i.email)} • ${esc(pretty(i.role))} • expires ${date(i.expires_at)}</p></div><div class="row-actions"><button class="secondary" data-resend="${i.invitation_id}">Resend</button><button class="secondary" data-copy="${esc(i.invitation_url||"")}">Copy Link</button><button class="secondary danger-text" data-cancel="${i.invitation_id}">Cancel</button></div></div>`).join(""):`<div class="admin-empty">No pending invitations.</div>`}</article>`;
    document.querySelectorAll("[data-member]").forEach(x=>x.addEventListener("click",()=>openMember(member(x.dataset.member))));document.getElementById("addMember")?.addEventListener("click",inviteMember);
    document.querySelectorAll("[data-resend]").forEach(b=>b.addEventListener("click",async()=>{try{const r=await api(`/business-admin/invitations/${b.dataset.resend}/resend`,{method:"POST"});if(r.invitation_url)await navigator.clipboard?.writeText(r.invitation_url);await load();data.tab="people";head();flash(r.email_sent?"Invitation resent.":"Invitation renewed; email failed. Secure link copied.",r.email_sent?"ok":"err")}catch(err){flash(err.message,"err")}}));
    document.querySelectorAll("[data-copy]").forEach(b=>b.addEventListener("click",async()=>{if(!b.dataset.copy)return flash("Resend first to generate a fresh link.","err");await navigator.clipboard.writeText(b.dataset.copy);flash("Invitation link copied.")}));
    document.querySelectorAll("[data-cancel]").forEach(b=>b.addEventListener("click",async()=>{if(!confirm("Cancel this invitation?"))return;try{await api(`/business-admin/invitations/${b.dataset.cancel}/cancel`,{method:"POST"});await load();data.tab="people";head();flash("Invitation cancelled.")}catch(err){flash(err.message,"err")}}))
  }

  function inviteMember(){const roles=isPrimary()?["EMPLOYEE","PARTNER","OWNER"]:["EMPLOYEE","PARTNER"];modal("Invite Business User",`<form id="inviteForm"><div class="form-grid"><label>Role<select name="role" id="inviteRole">${roles.map(x=>`<option>${x}</option>`).join("")}</select></label><label>Name<input name="name" required></label><label>Email<input name="email" type="email" required></label><label>Phone<input name="phone"></label><label>Business / Job Title<input name="designation"></label><div id="employeeInviteFields" class="span2"><div class="form-grid"><label>Department<input name="department"></label><label>Employment Type<select name="employment_type">${(data.config?.employment_types||[]).map(x=>`<option>${x}</option>`).join("")}</select></label><label>Access Profile<select name="permission_profile">${Object.keys(data.config?.employee_permission_profiles||{}).map(x=>`<option>${x}</option>`).join("")}</select></label><label>Pay Type<select name="pay_type"><option>MONTHLY</option><option>DAILY</option><option>HOURLY</option></select></label><label>Basic Salary<input name="basic_salary" type="number" min="0" step="0.01"></label><label>Daily Rate<input name="daily_rate" type="number" min="0" step="0.01"></label><label>Hourly Rate<input name="hourly_rate" type="number" min="0" step="0.01"></label><label>Overtime Rate<input name="overtime_rate" type="number" min="0" step="0.01"></label></div></div><label class="span2">Notes<textarea name="notes" rows="3"></textarea></label></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary">Create Invitation</button></div></form>`,`People`);const role=document.getElementById("inviteRole"), fields=document.getElementById("employeeInviteFields");const toggle=()=>fields.style.display=role.value==="EMPLOYEE"?"block":"none";toggle();role.addEventListener("change",toggle);document.getElementById("inviteForm").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget),r=String(f.get("role"));const payload={name:String(f.get("name")||"").trim(),email:String(f.get("email")||"").trim(),phone:String(f.get("phone")||"").trim()||null,role:r,designation:String(f.get("designation")||"").trim()||null,notes:String(f.get("notes")||"").trim()||null};if(r==="EMPLOYEE")Object.assign(payload,{department:String(f.get("department")||"").trim()||null,employment_type:f.get("employment_type"),permission_profile:f.get("permission_profile")||"BASIC",pay_type:f.get("pay_type"),basic_salary:Number(f.get("basic_salary")||0),daily_rate:Number(f.get("daily_rate")||0),hourly_rate:Number(f.get("hourly_rate")||0),overtime_rate:Number(f.get("overtime_rate")||0)});if(r==="PARTNER")payload.permission_profile="OPERATIONAL_PARTNER";try{const out=await api("/business-admin/invitations",{method:"POST",body:JSON.stringify(payload)});if(out.invitation_url)try{await navigator.clipboard.writeText(out.invitation_url)}catch{}closeModal();await load();data.tab="people";head();flash(out.email_sent?"Invitation sent.":"Invitation created. Email failed; secure link copied.",out.email_sent?"ok":"err")}catch(err){flash(err.message,"err")}})}

  function openMember(m){if(!m)return;modal(m.name,`<div class="admin-person-head"><div class="member-avatar">${avatar(m)}</div><div><h3>${esc(m.name)}</h3><p>${esc(m.email)}${m.phone?` • ${esc(m.phone)}`:""}</p><div class="member-tags"><span class="role-badge">${esc(m.is_primary_owner?"Primary Owner":pretty(m.role))}</span>${status(m.status)}</div></div></div><div class="read-only-note">Name, phone, email and profile picture are controlled by this user's My Account page. Email is authentication-owned.</div><div class="compact-kpis"><div class="compact-stat"><span>Job / Title</span><b>${esc(memberTitle(m))}</b></div><div class="compact-stat"><span>Department</span><b>${esc(val(m,"role_data.employment.department",val(m,"role_data.partnership.department","—"))||"—")}</b></div><div class="compact-stat"><span>Joined</span><b>${esc(date(m.joined_date))}</b></div><div class="compact-stat"><span>Access</span><b>${esc(m.role==="OWNER"?"Full":pretty(m.permission_profile||"—"))}</b></div></div><div class="form-actions" style="flex-wrap:wrap">${m.role==="EMPLOYEE"?`<button class="secondary" id="editEmployment">Employment</button><button class="secondary" id="editSalary">Salary Setup</button>`:`<button class="secondary" id="editEmployment">Role Details</button>`}${m.role!=="OWNER"?`<button class="secondary" id="editAccess">Manage Access</button>`:""}${m.status==="ACTIVE"&&!m.is_primary_owner?`<button class="secondary" id="suspendMember">Suspend</button>`:""}${m.status==="SUSPENDED"?`<button class="secondary" id="reactivateMember">Reactivate</button>`:""}${m.status!=="REMOVED"&&!m.is_primary_owner?`<button class="secondary danger-text" id="removeMember">Remove</button>`:""}${m.role==="OWNER"&&!m.is_primary_owner&&isPrimary()?`<button class="primary" id="transferOwner">Make Primary Owner</button>`:""}</div>`,`Business User`);document.getElementById("editEmployment")?.addEventListener("click",()=>editEmployment(m));document.getElementById("editSalary")?.addEventListener("click",()=>editSalary(m));document.getElementById("editAccess")?.addEventListener("click",()=>editAccess(m));document.getElementById("suspendMember")?.addEventListener("click",()=>changeStatus(m,"suspend"));document.getElementById("reactivateMember")?.addEventListener("click",()=>changeStatus(m,"reactivate"));document.getElementById("removeMember")?.addEventListener("click",()=>changeStatus(m,"remove"));document.getElementById("transferOwner")?.addEventListener("click",()=>transferOwner(m))}
  function editEmployment(m){const employee=m.role==="EMPLOYEE";modal("Employment / Business Role",`<form id="employmentForm"><div class="form-grid"><label>Joined Date<input name="joined_date" type="date" value="${esc(m.joined_date||"")}"></label>${employee?`<label>Employment Type<select name="employment_type">${(data.config?.employment_types||[]).map(x=>`<option ${x===m.employment_type?"selected":""}>${x}</option>`).join("")}</select></label>`:""}<label>Job / Role Title<input name="designation" value="${esc(memberTitle(m))}"></label><label>Department<input name="department" value="${esc(employee?val(m,"role_data.employment.department",""):val(m,"role_data.partnership.department",""))}"></label><label class="span2">Notes<textarea name="notes" rows="3">${esc(employee?val(m,"role_data.employment.notes",""):m.role==="PARTNER"?val(m,"role_data.partnership.notes",""):val(m,"role_data.ownership.notes",""))}</textarea></label></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary">Save</button></div></form>`,`Business Relationship`);document.getElementById("employmentForm").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);const payload={joined_date:f.get("joined_date")||null,designation:String(f.get("designation")||"").trim()||null,department:String(f.get("department")||"").trim()||null,notes:String(f.get("notes")||"").trim()||null};if(employee)payload.employment_type=f.get("employment_type");try{await api(`/business-admin/members/${m.business_user_id}`,{method:"PATCH",body:JSON.stringify(payload)});closeModal();await load();data.tab="people";head();flash("Business relationship updated.")}catch(err){flash(err.message,"err")}})}
  function editSalary(m){const salary=val(m,"role_data.salary",{}),ot=val(m,"role_data.overtime",{}),al=val(m,"role_data.allowances",{});modal("Salary Setup",`<form id="salaryForm"><div class="form-grid"><label>Pay Type<select name="pay_type"><option ${salary.pay_type==="MONTHLY"?"selected":""}>MONTHLY</option><option ${salary.pay_type==="DAILY"?"selected":""}>DAILY</option><option ${salary.pay_type==="HOURLY"?"selected":""}>HOURLY</option></select></label><label>Basic Salary<input name="basic_salary" type="number" min="0" step="0.01" value="${esc(salary.basic_salary||0)}"></label><label>Daily Rate<input name="daily_rate" type="number" min="0" step="0.01" value="${esc(salary.daily_rate||0)}"></label><label>Hourly Rate<input name="hourly_rate" type="number" min="0" step="0.01" value="${esc(salary.hourly_rate||0)}"></label><label>Overtime Rate<input name="overtime_rate" type="number" min="0" step="0.01" value="${esc(ot.hourly_rate||0)}"></label><label>Transport Allowance<input name="transport" type="number" min="0" step="0.01" value="${esc(al.transport||0)}"></label><label>Meal Allowance<input name="meal" type="number" min="0" step="0.01" value="${esc(al.meal||0)}"></label><label>Attendance Allowance<input name="attendance" type="number" min="0" step="0.01" value="${esc(al.attendance||0)}"></label></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary">Save Compensation</button></div></form>`,`Payroll`);document.getElementById("salaryForm").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget),pt=f.get("pay_type");const payload={salary:{pay_type:pt,basic_salary:pt==="MONTHLY"?Number(f.get("basic_salary")||0):null,daily_rate:pt==="DAILY"?Number(f.get("daily_rate")||0):null,hourly_rate:pt==="HOURLY"?Number(f.get("hourly_rate")||0):null,currency:"LKR"},overtime:{enabled:Number(f.get("overtime_rate")||0)>0,hourly_rate:Number(f.get("overtime_rate")||0),maximum_hours_per_month:null},allowances:{transport:Number(f.get("transport")||0),meal:Number(f.get("meal")||0),attendance:Number(f.get("attendance")||0),other:[]}};try{await api(`/business-admin/members/${m.business_user_id}`,{method:"PATCH",body:JSON.stringify(payload)});closeModal();await load();data.tab="payroll";head();flash("Salary settings updated.")}catch(err){flash(err.message,"err")}})}
  function editAccess(m){const role=m.role,catalog=role==="PARTNER"?data.config.partner_permission_profiles:data.config.employee_permission_profiles,assignable=role==="PARTNER"?data.config.assignable_partner_permissions:data.config.assignable_employee_permissions;modal("Manage Access",`<form id="accessForm"><label>Permission Profile<select id="profileSelect">${Object.keys(catalog||{}).map(x=>`<option value="${x}" ${x===m.permission_profile?"selected":""}>${esc(pretty(x))}</option>`).join("")}</select></label><p class="muted">Personal My Account permissions cannot be removed. These controls govern business operations.</p><div class="permission-checks" id="permissionChecks"></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary">Save Access</button></div></form>`,`Access & Permissions`);const sel=document.getElementById("profileSelect"),box=document.getElementById("permissionChecks");const draw=(current=false)=>{const base=new Set(catalog?.[sel.value]||[]),set=new Set(current?m.effective_permissions:base);box.innerHTML=(assignable||[]).map(p=>`<label class="permission-check"><input type="checkbox" data-perm="${esc(p)}" ${set.has(p)?"checked":""}> <span>${esc(pretty(p))}</span></label>`).join("")};draw(true);sel.addEventListener("change",()=>draw(false));document.getElementById("accessForm").addEventListener("submit",async e=>{e.preventDefault();const base=new Set(catalog?.[sel.value]||[]),overrides={};box.querySelectorAll("[data-perm]").forEach(c=>{if(c.checked!==base.has(c.dataset.perm))overrides[c.dataset.perm]=c.checked});try{await api(`/business-admin/members/${m.business_user_id}/permissions`,{method:"PATCH",body:JSON.stringify({permission_profile:sel.value,permission_overrides:overrides})});closeModal();await load();data.tab="access";head();flash("Access updated. The member can see the change in My Account → Messages.")}catch(err){flash(err.message,"err")}})}
  async function changeStatus(m,action){if(!confirm(`${pretty(action)} ${m.name}?`))return;try{await api(`/business-admin/members/${m.business_user_id}/${action}`,{method:"POST",body:JSON.stringify({reason:`${pretty(action)} by business owner`})});closeModal();await load();data.tab="people";head();flash(`Member ${pretty(action)}d.`)}catch(err){flash(err.message,"err")}}
  async function transferOwner(m){if(!confirm(`Make ${m.name} the Primary Owner?`))return;try{await api("/business-admin/ownership/transfer",{method:"POST",body:JSON.stringify({target_business_user_id:m.business_user_id})});closeModal();await load();data.tab="people";head();flash("Primary ownership transferred.")}catch(err){flash(err.message,"err")}}

  function renderPayroll(panel){const drafts=data.payroll.filter(x=>x.status==="DRAFT"),approved=data.payroll.filter(x=>x.status==="APPROVED"),paid=data.payroll.filter(x=>x.status==="PAID");panel.innerHTML=`<div class="admin-toolbar"><div><b>Payroll</b><p>Owners configure compensation, generate payroll, approve it, and record payment. Employees see the same records in My Account.</p></div><button class="primary" id="generatePayroll">+ Generate Payroll</button></div>${kpis([{label:"This Month",value:money(monthPayroll()),note:"Current payroll period"},{label:"Draft",value:money(drafts.reduce((a,x)=>a+Number(x.total_pay||0),0)),note:`${drafts.length} records`},{label:"Upcoming",value:money(approved.reduce((a,x)=>a+Number(x.total_pay||0),0)),note:"Approved, not paid"},{label:"Paid",value:money(paid.reduce((a,x)=>a+Number(x.total_pay||0),0)),note:`${paid.length} records`}])}<article class="card admin-card" style="margin-top:14px">${data.payroll.length?data.payroll.map(p=>`<div class="payroll-row"><div><b>${esc(employeeName(p.business_user_id))}</b><p>${date(p.payperiod_start_date)} – ${date(p.payperiod_end_date)} • ${status(p.status)}</p><div class="mini-meta"><span>Basic ${money(p.basic_pay)}</span><span>Overtime ${money(p.overtime_pay)}</span><span>Deductions ${money(p.deduction_pay)}</span></div></div><div class="row-actions"><b>${money(p.total_pay)}</b><button class="secondary" data-salary="${p.business_user_id}">Salary Setup</button>${p.status==="DRAFT"?`<button class="primary" data-approvepayroll="${p.payroll_id}">Approve</button>`:""}${p.status==="APPROVED"?`<button class="primary" data-paypayroll="${p.payroll_id}">Record Payment</button>`:""}</div></div>`).join(""):`<div class="admin-empty">No payroll records yet.</div>`}</article>`;document.getElementById("generatePayroll")?.addEventListener("click",generatePayroll);document.querySelectorAll("[data-salary]").forEach(b=>b.addEventListener("click",()=>editSalary(member(b.dataset.salary))));document.querySelectorAll("[data-approvepayroll]").forEach(b=>b.addEventListener("click",async()=>{if(!confirm("Approve this payroll?"))return;try{await api(`/hr/payroll/${b.dataset.approvepayroll}/approve`,{method:"POST"});await load();data.tab="payroll";head();flash("Payroll approved. Employee was notified.")}catch(err){flash(err.message,"err")}}));document.querySelectorAll("[data-paypayroll]").forEach(b=>b.addEventListener("click",()=>payPayroll(b.dataset.paypayroll)))}
  function generatePayroll(){const employees=data.members.filter(x=>x.role==="EMPLOYEE"&&x.status==="ACTIVE");if(!employees.length)return flash("Add an active employee first.","err");const now=new Date(),first=new Date(now.getFullYear(),now.getMonth(),1).toISOString().slice(0,10),last=new Date(now.getFullYear(),now.getMonth()+1,0).toISOString().slice(0,10),today=now.toISOString().slice(0,10);modal("Generate Payroll",`<form id="payrollGenerate"><div class="form-grid"><label>Employee<select name="business_user_id">${employees.map(x=>`<option value="${x.business_user_id}">${esc(x.name)} — ${esc(memberTitle(x))}</option>`).join("")}</select></label><label>Period Start<input name="payperiod_start_date" type="date" value="${first}" required></label><label>Period End<input name="payperiod_end_date" type="date" value="${last}" required></label><label>Units Worked<input name="units_worked" type="number" min="0" step="0.01"></label><label>Overtime Hours<input name="overtime_hours" type="number" min="0" step="0.01"></label><label>Bonus<input name="bonus_pay" type="number" min="0" step="0.01" value="0"></label><label>Commission<input name="commission_pay" type="number" min="0" step="0.01" value="0"></label><label>Deductions<input name="deduction_pay" type="number" min="0" step="0.01" value="0"></label><input type="hidden" name="generated_date" value="${today}"></div><div class="form-actions"><button type="button" class="secondary" id="previewPayroll">Preview</button><button class="primary">Generate Draft</button></div><div id="payrollPreview"></div></form>`,`Payroll`);const payload=()=>{const f=new FormData(document.getElementById("payrollGenerate"));return{business_user_id:Number(f.get("business_user_id")),payperiod_start_date:f.get("payperiod_start_date"),payperiod_end_date:f.get("payperiod_end_date"),units_worked:f.get("units_worked")?Number(f.get("units_worked")):null,overtime_hours:f.get("overtime_hours")?Number(f.get("overtime_hours")):null,use_approved_overtime_requests:true,bonus_pay:Number(f.get("bonus_pay")||0),commission_pay:Number(f.get("commission_pay")||0),deduction_pay:Number(f.get("deduction_pay")||0),generated_date:f.get("generated_date")}};document.getElementById("previewPayroll").addEventListener("click",async()=>{try{const r=await api("/hr/payroll/preview",{method:"POST",body:JSON.stringify(payload())});document.getElementById("payrollPreview").innerHTML=`<div class="compact-kpis" style="margin-top:14px"><div class="compact-stat"><span>Basic</span><b>${money(r.basic_pay)}</b></div><div class="compact-stat"><span>Overtime</span><b>${money(r.overtime_pay)}</b></div><div class="compact-stat"><span>Allowances</span><b>${money(r.allowance_pay)}</b></div><div class="compact-stat"><span>Net Pay</span><b>${money(r.total_pay)}</b></div></div>`}catch(err){flash(err.message,"err")}});document.getElementById("payrollGenerate").addEventListener("submit",async e=>{e.preventDefault();try{await api("/hr/payroll/generate",{method:"POST",body:JSON.stringify(payload())});closeModal();await load();data.tab="payroll";head();flash("Payroll draft generated.")}catch(err){flash(err.message,"err")}})}
  function payPayroll(id){modal("Record Payroll Payment",`<form id="payPayrollForm"><div class="form-grid"><label>Payment Date<input name="payment_date" type="date" value="${new Date().toISOString().slice(0,10)}" required></label><label>Method<select name="transaction_method"><option>BANK</option><option>CASH</option><option>CHEQUE</option><option>CARD</option><option>OTHER</option></select></label><label class="span2">Notes<textarea name="notes" rows="3"></textarea></label></div><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="primary">Record Payment</button></div></form>`,`Payroll`);document.getElementById("payPayrollForm").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{await api(`/hr/payroll/${id}/pay`,{method:"POST",body:JSON.stringify({payment_date:f.get("payment_date"),transaction_method:f.get("transaction_method"),notes:String(f.get("notes")||"").trim()||null})});closeModal();await load();data.tab="payroll";head();flash("Payroll payment recorded. Employee was notified.")}catch(err){flash(err.message,"err")}})}

  function renderRequests(panel){panel.innerHTML=`<div class="admin-toolbar"><div><b>Employee Requests</b><p>Leave, salary advance, overtime, reimbursement and general requests submitted from My Account.</p></div></div><article class="card admin-card">${data.requests.length?data.requests.map(r=>`<div class="request-admin-row"><div><b>${esc(employeeName(r.requested_by))} — ${esc(r.title)}</b><p>${esc(pretty(r.request_type))} • ${date(r.requested_date)}${r.description?` • ${esc(r.description)}`:""}</p><div class="mini-meta">${r.requested_amount!=null?`<span>${money(r.requested_amount)}</span>`:""}${r.start_date?`<span>${date(r.start_date)} – ${date(r.end_date||r.start_date)}</span>`:""}${r.review_notes?`<span>Decision note: ${esc(r.review_notes)}</span>`:""}</div></div><div class="row-actions">${status(r.status)}${r.status==="PENDING"?`<button class="primary" data-review="${r.request_id}" data-decision="approve">Approve</button><button class="secondary" data-review="${r.request_id}" data-decision="reject">Reject</button>`:""}</div></div>`).join(""):`<div class="admin-empty">No employee requests.</div>`}</article>`;document.querySelectorAll("[data-review]").forEach(b=>b.addEventListener("click",()=>reviewRequest(b.dataset.review,b.dataset.decision)))}
  function reviewRequest(id,decision){modal(`${pretty(decision)} Request`, `<form id="reviewRequestForm"><label>Decision Note<textarea name="review_notes" rows="4" placeholder="Optional note for the employee"></textarea></label><div class="form-actions"><button type="button" class="secondary" onclick="SME.closeModal()">Cancel</button><button class="${decision==="approve"?"primary":"danger"}">${pretty(decision)}</button></div></form>`,`Requests`);document.getElementById("reviewRequestForm").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{await api(`/employee-requests/${id}/${decision}`,{method:"POST",body:JSON.stringify({review_notes:String(f.get("review_notes")||"").trim()||null})});closeModal();await load();data.tab="requests";head();flash(`Request ${decision}d. Employee was notified.`)}catch(err){flash(err.message,"err")}})}

  function renderAccess(panel){const manageable=data.members.filter(x=>["EMPLOYEE","PARTNER"].includes(x.role)&&x.status!=="REMOVED");const cards=c=>Object.entries(c||{}).map(([n,p])=>`<div class="permission-card"><h4>${esc(pretty(n))}</h4><small>${p.length} business permissions</small><div class="permission-list">${p.slice(0,8).map(x=>`<span class="permission-chip">${esc(pretty(x))}</span>`).join("")}${p.length>8?`<span class="permission-chip">+${p.length-8}</span>`:""}</div></div>`).join("");panel.innerHTML=`<div class="admin-section-title"><div><h3>Member Access</h3><p>Users view permissions in My Account; owners change them here.</p></div></div><div class="member-grid">${manageable.map(card).join("")||`<div class="admin-empty">No partner/employee access to manage.</div>`}</div><div class="admin-section-title"><div><h3>Employee Templates</h3><p>Safe starting profiles for employee access.</p></div></div><div class="member-grid">${cards(data.config?.employee_permission_profiles)}</div><div class="admin-section-title"><div><h3>Partner Templates</h3></div></div><div class="member-grid">${cards(data.config?.partner_permission_profiles)}</div>`;document.querySelectorAll("[data-member]").forEach(x=>x.addEventListener("click",()=>editAccess(member(x.dataset.member))))}

  function currentImportType(){
    const types=data.importConfig?.types||[];
    return types.find(x=>x.type===data.importType)||types[0]||null;
  }
  function importMappingFromDom(){
    return {...(data.importMapping||{})};
  }
  function resetImportMappingFromPreview(){
    data.importMapping={...(data.importPreview?.suggested_mapping||{})};
    data.importSelectedSource=null;
    data.importMappingDirty=false;
  }
  function mappedTargetForSource(source){
    return Object.entries(data.importMapping||{}).find(([,value])=>value===source)?.[0]||null;
  }
  function renderImport(panel){
    const config=data.importConfig;
    if(!config){
      panel.innerHTML=`<article class="card admin-card"><h3>Import Existing Data</h3><p class="muted">The import configuration could not be loaded. Refresh Business Administration and try again.</p></article>`;
      return;
    }
    if(!currentImportType())data.importType=config.types?.[0]?.type||"CUSTOMERS";
    const selected=currentImportType();
    const result=data.importResult;
    panel.innerHTML=`
      <div class="admin-section-title"><div><h3>Import Existing Business Data</h3><p>Bring existing CSV or Excel records into SMEGROW instead of entering them one by one.</p></div></div>
      ${result?`<article class="card import-result-card"><div class="import-result-head"><div><span class="import-success-mark">✓</span><div><h3>Import completed</h3><p>${esc(result.file_name||"Spreadsheet")} • ${esc(pretty(result.import_type||""))}</p></div></div><button class="secondary" id="importAnother">Import another file</button></div><div class="compact-kpis"><div class="compact-stat"><span>Imported</span><b>${Number(result.imported||0).toLocaleString()}</b></div><div class="compact-stat"><span>Duplicates skipped</span><b>${Number(result.skipped_duplicates||0).toLocaleString()}</b></div><div class="compact-stat"><span>Invalid rows</span><b>${Number(result.invalid_rows||0).toLocaleString()}</b></div><div class="compact-stat"><span>Total spreadsheet rows</span><b>${Number(result.total_rows||0).toLocaleString()}</b></div></div>${(result.notes||[]).length?`<div class="import-note-list">${result.notes.map(n=>`<div>• ${esc(n)}</div>`).join("")}</div>`:""}</article>`:""}
      <div class="import-layout">
        <article class="card admin-card import-source-card">
          <h3>1. Choose what you already have</h3>
          <p class="muted">Version 1 supports CSV and XLSX. SMEGROW will try to understand your existing column names.</p>
          <div class="import-type-grid">${(config.types||[]).map(t=>`<button type="button" class="import-type ${t.type===data.importType?"active":""}" data-import-type="${esc(t.type)}"><b>${esc(t.label)}</b><small>${esc(t.description)}</small></button>`).join("")}</div>
          <div class="import-upload-box">
            <label for="businessImportFile"><b>Choose CSV or Excel file</b><span>${data.importFile?esc(data.importFile.name):"No file selected"}</span></label>
            <input id="businessImportFile" type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet">
          </div>
          <div class="form-actions"><button class="primary" id="analyzeImport" ${data.importFile?"":"disabled"}>Analyze File</button></div>
          <div class="read-only-note">Maximum ${Number(config.max_rows||25000).toLocaleString()} rows per import. Nothing is saved until you confirm the final import.</div>
        </article>
        <article class="card admin-card import-workspace" id="importWorkspace">
          ${data.importPreview?renderImportPreviewHtml(data.importPreview):`<div class="import-empty-state"><span>⇧</span><h3>2. Preview before importing</h3><p>Select a data type and file. SMEGROW will suggest how your spreadsheet columns should map to the system.</p><div class="import-flow"><b>Upload</b><i>→</i><b>Map</b><i>→</i><b>Validate</b><i>→</i><b>Import</b></div></div>`}
        </article>
      </div>`;
    document.querySelectorAll("[data-import-type]").forEach(btn=>btn.addEventListener("click",()=>{data.importType=btn.dataset.importType;data.importPreview=null;data.importResult=null;data.importMapping={};data.importSelectedSource=null;data.importMappingDirty=false;renderImport(panel)}));
    document.getElementById("businessImportFile")?.addEventListener("change",e=>{data.importFile=e.target.files?.[0]||null;data.importPreview=null;data.importResult=null;data.importMapping={};data.importSelectedSource=null;data.importMappingDirty=false;renderImport(panel)});
    document.getElementById("analyzeImport")?.addEventListener("click",()=>analyzeImport(panel));
    document.getElementById("importAnother")?.addEventListener("click",()=>{data.importResult=null;data.importPreview=null;data.importFile=null;data.importMapping={};data.importSelectedSource=null;data.importMappingDirty=false;renderImport(panel)});
    bindImportPreview(panel);
  }
  function importSourceCardHtml(source,fields){
    const target=mappedTargetForSource(source);
    const selected=data.importSelectedSource===source;
    return `<button type="button" class="import-source-chip ${selected?"selected":""} ${target?"used":""}" data-source-column="${esc(source)}"><span class="source-icon">${target?"✓":"▦"}</span><span><b>${esc(source)}</b>${target?`<small>Linked to ${esc(fields.find(f=>f.key===target)?.label||pretty(target))}</small>`:`<small>Click to start a link</small>`}</span><i class="import-link-port source-port" aria-hidden="true"></i></button>`;
  }
  function importTargetCardHtml(field){
    const source=(data.importMapping||{})[field.key];
    return `<div class="import-target-card ${source?"matched":""} ${field.required&&!source?"required-missing":""}" data-target-field="${esc(field.key)}" tabindex="0" role="button" aria-label="Link ${esc(field.label)}"><i class="import-link-port target-port" aria-hidden="true"></i><div class="target-main"><span class="target-name">${esc(field.label)}${field.required?` <em>Required</em>`:""}</span>${source?`<span class="target-match"><b>${esc(source)}</b><span>linked</span></span>`:`<span class="target-empty">Click to connect a spreadsheet column</span>`}</div>${source?`<button type="button" class="import-unmatch" data-clear-map="${esc(field.key)}" title="Remove link" aria-label="Remove link for ${esc(field.label)}">×</button>`:""}</div>`;
  }
  function renderImportPreviewHtml(p){
    const stats=p.stats||{};
    const mapped=data.importMapping||p.suggested_mapping||{};
    const sample=p.preview_rows||[];
    const fields=p.fields||[];
    const sources=p.source_columns||[];
    const currentMissing=fields.filter(f=>f.required&&!mapped[f.key]);
    const shownFields=fields.filter(f=>mapped[f.key]||f.required).slice(0,7);
    const selectedSource=data.importSelectedSource;
    const dirty=data.importMappingDirty;
    return `<div class="import-preview-head"><div><span class="eyebrow">${esc(p.file_name||"Spreadsheet")}</span><h3>Review mapping & validation</h3><p>${Number(p.total_rows||0).toLocaleString()} rows detected</p></div><span id="importMappingStatus" class="status ${currentMissing.length||dirty?"pending":"active"}">${dirty?"Mapping changed — re-check":currentMissing.length?`${currentMissing.length} required match${currentMissing.length===1?"":"es"} missing`:"Mapping validated"}</span></div>
      <div class="compact-kpis import-kpis"><div class="compact-stat"><span>Ready</span><b>${stats.ready||0}</b></div><div class="compact-stat"><span>Rows with errors</span><b>${stats.errors||0}</b></div><div class="compact-stat"><span>Warnings</span><b>${stats.warnings||0}</b></div></div>
      <div class="admin-section-title"><div><h3>Link Spreadsheet Columns</h3><p>Each matched field is shown with a connector line. Click a spreadsheet field, then click the SMEGROW field it should connect to.</p></div><div class="row-actions"><button type="button" class="secondary" id="resetImportMatches">Use Suggested Matches</button><button type="button" class="secondary" id="clearImportMatches">Clear Matches</button></div></div>
      <div class="import-match-instruction ${selectedSource?"active":""}" id="importMatchInstruction">${selectedSource?`Selected <b>${esc(selectedSource)}</b>. Now choose the SMEGROW field to connect it to.`:`<b>How to link:</b> choose a spreadsheet field on the left → choose its SMEGROW destination on the right. A line will connect them.`}</div>
      <div class="import-match-board import-link-board" id="importLinkBoard">
        <svg class="import-link-canvas" id="importLinkCanvas" aria-hidden="true"></svg>
        <section class="import-match-side import-source-side"><div class="import-match-side-head"><div><span class="match-step">A</span><b>Your spreadsheet columns</b></div><small>${sources.length} detected</small></div><div class="import-source-list">${sources.map(source=>importSourceCardHtml(source,fields)).join("")}</div></section>
        <div class="import-link-gutter" aria-hidden="true"><span>Linked fields</span></div>
        <section class="import-match-side import-target-side"><div class="import-match-side-head"><div><span class="match-step">B</span><b>SMEGROW fields</b></div><small id="importTargetLinkCount">${fields.filter(f=>mapped[f.key]).length}/${fields.length} linked</small></div><div class="import-target-list">${fields.map(importTargetCardHtml).join("")}</div></section>
      </div>
      <div id="importRequiredAlert" class="import-alert error" ${currentMissing.length?"":"hidden"}><b>Required matches still needed</b><span>${currentMissing.map(f=>esc(f.label)).join(", ")}</span></div>
      ${(p.notes||[]).length?`<div class="import-alert"><b>How this import behaves</b>${p.notes.map(n=>`<span>${esc(n)}</span>`).join("")}</div>`:""}
      <div class="admin-section-title"><div><h3>Data Preview</h3><p id="importPreviewHint">${dirty?"Re-check the mapping to refresh this preview with your changes.":`Showing up to ${sample.length} rows after mapping and validation.`}</p></div></div>
      <div id="importPreviewTable" class="table-wrap import-preview-table ${dirty?"mapping-dirty":""}"><table class="data-table"><thead><tr><th>Row</th><th>Status</th>${shownFields.map(f=>`<th>${esc(f.label)}</th>`).join("")}<th>Issues</th></tr></thead><tbody>${sample.map(r=>`<tr><td>${r.row_number}</td><td>${status(r.status)}</td>${shownFields.map(f=>`<td>${esc(r.data?.[f.key]??"—")}</td>`).join("")}<td>${esc([...(r.errors||[]),...(r.warnings||[])].join(" · ")||"—")}</td></tr>`).join("")}</tbody></table></div>
      <div class="form-actions import-actions"><button class="${dirty?"primary":"secondary"}" id="recheckImport">${dirty?"Re-check My Matches":"Re-check Mapping"}</button><button class="primary" id="confirmImport" ${dirty||currentMissing.length||!(stats.ready>0)?"disabled":""}>Import ${Number(stats.ready||0).toLocaleString()} Valid Rows</button></div>`;
  }
  function importNodeByData(root,attribute,value){
    return [...(root?.querySelectorAll(`[${attribute}]`)||[])].find(el=>el.dataset[attribute.replace(/^data-/,"").replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]===value)||null;
  }
  function refreshImportSourceCard(source){
    const board=document.getElementById("importLinkBoard");
    const current=importNodeByData(board,"data-source-column",source);
    if(!current)return;
    const holder=document.createElement("div");
    holder.innerHTML=importSourceCardHtml(source,data.importPreview?.fields||[]);
    current.replaceWith(holder.firstElementChild);
  }
  function refreshImportTargetCard(targetKey){
    const board=document.getElementById("importLinkBoard");
    const current=importNodeByData(board,"data-target-field",targetKey);
    const field=(data.importPreview?.fields||[]).find(f=>f.key===targetKey);
    if(!current||!field)return;
    const holder=document.createElement("div");
    holder.innerHTML=importTargetCardHtml(field);
    current.replaceWith(holder.firstElementChild);
  }
  function refreshImportInstruction(){
    const node=document.getElementById("importMatchInstruction");
    if(!node)return;
    const source=data.importSelectedSource;
    node.classList.toggle("active",!!source);
    node.innerHTML=source?`Selected <b>${esc(source)}</b>. Now choose the SMEGROW field to connect it to.`:`<b>How to link:</b> choose a spreadsheet field on the left → choose its SMEGROW destination on the right. A line will connect them.`;
  }
  function refreshImportMappingMeta(){
    const p=data.importPreview;if(!p)return;
    const fields=p.fields||[];
    const mapped=data.importMapping||{};
    const missing=fields.filter(f=>f.required&&!mapped[f.key]);
    const dirty=!!data.importMappingDirty;
    const statusNode=document.getElementById("importMappingStatus");
    if(statusNode){
      statusNode.classList.toggle("pending",!!(missing.length||dirty));
      statusNode.classList.toggle("active",!(missing.length||dirty));
      statusNode.textContent=dirty?"Mapping changed — re-check":missing.length?`${missing.length} required match${missing.length===1?"":"es"} missing`:"Mapping validated";
    }
    const count=document.getElementById("importTargetLinkCount");
    if(count)count.textContent=`${fields.filter(f=>mapped[f.key]).length}/${fields.length} linked`;
    const alert=document.getElementById("importRequiredAlert");
    if(alert){
      alert.hidden=!missing.length;
      const span=alert.querySelector("span");
      if(span)span.textContent=missing.map(f=>f.label).join(", ");
    }
    const preview=document.getElementById("importPreviewTable");
    if(preview)preview.classList.toggle("mapping-dirty",dirty);
    const hint=document.getElementById("importPreviewHint");
    if(hint)hint.textContent=dirty?"Re-check the mapping to refresh this preview with your changes.":`Showing up to ${(p.preview_rows||[]).length} rows after mapping and validation.`;
    const recheck=document.getElementById("recheckImport");
    if(recheck){recheck.className=dirty?"primary":"secondary";recheck.textContent=dirty?"Re-check My Matches":"Re-check Mapping"}
    const confirmButton=document.getElementById("confirmImport");
    if(confirmButton)confirmButton.disabled=dirty||!!missing.length||!((p.stats||{}).ready>0);
  }
  function setImportSelection(source){
    const previous=data.importSelectedSource;
    data.importSelectedSource=source||null;
    if(previous&&previous!==source)refreshImportSourceCard(previous);
    if(source)refreshImportSourceCard(source);
    refreshImportInstruction();
  }
  function applyImportMatch(targetKey,sourceColumn){
    const next={...(data.importMapping||{})};
    const affectedSources=new Set();
    const affectedTargets=new Set([targetKey]);
    const previousSource=next[targetKey]||null;
    if(previousSource)affectedSources.add(previousSource);
    if(sourceColumn){
      affectedSources.add(sourceColumn);
      const previousTarget=Object.entries(next).find(([key,value])=>key!==targetKey&&value===sourceColumn)?.[0]||null;
      if(previousTarget){next[previousTarget]=null;affectedTargets.add(previousTarget)}
    }
    next[targetKey]=sourceColumn||null;
    data.importMapping=next;
    const previousSelected=data.importSelectedSource;
    data.importSelectedSource=null;
    data.importMappingDirty=true;
    if(previousSelected)affectedSources.add(previousSelected);
    affectedSources.forEach(refreshImportSourceCard);
    affectedTargets.forEach(refreshImportTargetCard);
    refreshImportInstruction();
    refreshImportMappingMeta();
    scheduleImportLinks();
  }
  function refreshAllImportMappingCards(){
    const p=data.importPreview;if(!p)return;
    (p.source_columns||[]).forEach(refreshImportSourceCard);
    (p.fields||[]).forEach(f=>refreshImportTargetCard(f.key));
    refreshImportInstruction();
    refreshImportMappingMeta();
    scheduleImportLinks();
  }
  function drawImportLinks(){
    const board=document.getElementById("importLinkBoard");
    const svg=document.getElementById("importLinkCanvas");
    if(!board||!svg||!data.importPreview)return;
    const boardRect=board.getBoundingClientRect();
    const width=Math.max(1,Math.round(boardRect.width));
    const height=Math.max(1,Math.round(boardRect.height));
    svg.setAttribute("viewBox",`0 0 ${width} ${height}`);
    svg.setAttribute("width",String(width));
    svg.setAttribute("height",String(height));
    const sourceNodes=[...board.querySelectorAll("[data-source-column]")];
    const targetNodes=[...board.querySelectorAll("[data-target-field]")];
    const lines=[];
    Object.entries(data.importMapping||{}).forEach(([targetKey,sourceName])=>{
      if(!sourceName)return;
      const source=sourceNodes.find(el=>el.dataset.sourceColumn===sourceName);
      const target=targetNodes.find(el=>el.dataset.targetField===targetKey);
      if(!source||!target)return;
      const sr=source.getBoundingClientRect();
      const tr=target.getBoundingClientRect();
      const x1=sr.right-boardRect.left;
      const y1=sr.top-boardRect.top+(sr.height/2);
      const x2=tr.left-boardRect.left;
      const y2=tr.top-boardRect.top+(tr.height/2);
      const bend=Math.max(34,(x2-x1)*0.46);
      const d=`M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${(x1+bend).toFixed(1)} ${y1.toFixed(1)}, ${(x2-bend).toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`;
      lines.push(`<path class="import-link-line" d="${d}"></path><circle class="import-link-dot" cx="${x1.toFixed(1)}" cy="${y1.toFixed(1)}" r="4"></circle><circle class="import-link-dot" cx="${x2.toFixed(1)}" cy="${y2.toFixed(1)}" r="4"></circle>`);
    });
    svg.innerHTML=lines.join("");
  }
  function scheduleImportLinks(){requestAnimationFrame(()=>requestAnimationFrame(drawImportLinks))}
  function bindImportPreview(panel){
    if(!data.importPreview)return;
    scheduleImportLinks();
    const board=document.getElementById("importLinkBoard");
    if(board){
      board.addEventListener("click",e=>{
        const clear=e.target.closest("[data-clear-map]");
        if(clear){e.stopPropagation();applyImportMatch(clear.dataset.clearMap,null);return}
        const source=e.target.closest("[data-source-column]");
        if(source){setImportSelection(source.dataset.sourceColumn);return}
        const target=e.target.closest("[data-target-field]");
        if(!target)return;
        if(!data.importSelectedSource){
          const existing=data.importMapping?.[target.dataset.targetField];
          if(existing)setImportSelection(existing);else flash("Choose a spreadsheet field on the left first.","err");
          return;
        }
        applyImportMatch(target.dataset.targetField,data.importSelectedSource);
      });
      board.addEventListener("keydown",e=>{
        if(e.key!=="Enter"&&e.key!==" ")return;
        const target=e.target.closest("[data-target-field]");
        if(!target||e.target.closest("[data-clear-map]"))return;
        e.preventDefault();
        if(!data.importSelectedSource){
          const existing=data.importMapping?.[target.dataset.targetField];
          if(existing)setImportSelection(existing);else flash("Choose a spreadsheet field on the left first.","err");
          return;
        }
        applyImportMatch(target.dataset.targetField,data.importSelectedSource);
      });
      data.importLinkResizeObserver?.disconnect?.();
      if(typeof ResizeObserver!=="undefined"){
        data.importLinkResizeObserver=new ResizeObserver(()=>scheduleImportLinks());
        data.importLinkResizeObserver.observe(board);
      }
    }
    document.getElementById("resetImportMatches")?.addEventListener("click",()=>{
      data.importMapping={...(data.importPreview?.suggested_mapping||{})};
      data.importSelectedSource=null;
      data.importMappingDirty=true;
      refreshAllImportMappingCards();
    });
    document.getElementById("clearImportMatches")?.addEventListener("click",()=>{
      data.importMapping={};
      data.importSelectedSource=null;
      data.importMappingDirty=true;
      refreshAllImportMappingCards();
    });
    document.getElementById("recheckImport")?.addEventListener("click",()=>analyzeImport(panel,importMappingFromDom()));
    document.getElementById("confirmImport")?.addEventListener("click",()=>confirmImport(panel,importMappingFromDom()));
  }
  async function analyzeImport(panel,mapping=null){
    if(!data.importFile)return flash("Choose a CSV or XLSX file first.","err");
    const fd=new FormData();fd.append("import_type",data.importType);fd.append("file",data.importFile);if(mapping)fd.append("mapping",JSON.stringify(mapping));
    const button=document.getElementById("analyzeImport")||document.getElementById("recheckImport");
    if(button){button.disabled=true;button.textContent="Analyzing…"}
    try{data.importPreview=await api("/business-admin/data-import/preview",{method:"POST",body:fd});data.importResult=null;resetImportMappingFromPreview();renderImport(panel);flash("Spreadsheet analyzed. Review the linked fields before importing.")}
    catch(err){flash(err.message,"err");if(button){button.disabled=false;button.textContent="Analyze File"}}
  }
  async function confirmImport(panel,mapping){
    if(!data.importFile||!data.importPreview)return;
    if(!confirm(`Import the valid ${pretty(data.importType).toLowerCase()} rows into this business?`))return;
    const fd=new FormData();fd.append("import_type",data.importType);fd.append("mapping",JSON.stringify(mapping));fd.append("file",data.importFile);
    const button=document.getElementById("confirmImport");if(button){button.disabled=true;button.textContent="Importing…"}
    try{data.importResult=await api("/business-admin/data-import/confirm",{method:"POST",body:fd});data.importPreview=null;data.importFile=null;renderImport(panel);flash("Business data imported successfully.")}
    catch(err){flash(err.message,"err");if(button){button.disabled=false;button.textContent="Import Valid Rows"}}
  }

  function exportDefinitions(){
    return [
      {type:"ALL",label:"All Business Data",description:"Complete export of every database record related to this business",dated:false,all:true},
      {type:"SALES",label:"Sales",description:"Invoices and sale line history",dated:true},
      {type:"EXPENSES",label:"Expenses",description:"Expense records and approval status",dated:true},
      {type:"INVENTORY",label:"Products & Inventory",description:"Current products, stock and pricing",dated:false},
      {type:"CUSTOMERS",label:"Customers",description:"Customer contact and status records",dated:false},
      {type:"SUPPLIERS",label:"Suppliers",description:"Supplier contact and category records",dated:false}
    ];
  }
  function exportTypeIcon(type){return type==="ALL"?"▣":type==="SALES"?"▤":type==="EXPENSES"?"◒":type==="INVENTORY"?"▦":type==="CUSTOMERS"?"◎":"◈"}
  function renderExport(panel){
    const defs=exportDefinitions();
    const selected=defs.find(x=>x.type===data.exportType)||defs[0];
    panel.innerHTML=`<div class="export-layout">
      <article class="card admin-card export-options-card">
        <span class="eyebrow">Business Data Export</span><h3>Choose data to export</h3>
        <p class="muted">Export one area or download a complete copy of all database records belonging to this business. Exporting never changes your data.</p>
        <div class="export-type-grid">${defs.map(t=>`<button type="button" class="export-type ${t.type===data.exportType?"active":""}" data-export-type="${esc(t.type)}"><span class="export-type-icon">${exportTypeIcon(t.type)}</span><span><b>${esc(t.label)}</b><small>${esc(t.description)}</small></span></button>`).join("")}</div>
      </article>
      <article class="card admin-card export-builder-card">
        <div class="export-builder-head"><div><span class="eyebrow">Export setup</span><h3>${esc(selected.label)}</h3><p>${esc(selected.description)}</p></div><span class="status active">Read only</span></div>
        <div class="export-format-block"><b>File format</b><p>Choose the format you want to download.</p><div class="export-format-options">
          <button type="button" class="export-format ${data.exportFormat==="xlsx"?"active":""}" data-export-format="xlsx"><span class="export-format-mark">X</span><span><b>Excel workbook</b><small>${selected.all?".xlsx — one worksheet per database table":".xlsx — best for editing and analysis"}</small></span></button>
          <button type="button" class="export-format ${data.exportFormat==="csv"?"active":""}" data-export-format="csv"><span class="export-format-mark">C</span><span><b>${selected.all?"CSV package":"CSV file"}</b><small>${selected.all?".zip — one CSV file per database table":".csv — simple and widely compatible"}</small></span></button>
        </div></div>
        ${selected.dated?`<div class="export-date-block"><div><b>Date range</b><p>Leave both empty to export all ${esc(selected.label.toLowerCase())} records.</p></div><div class="export-date-grid"><label>From<input id="exportStart" type="date" value="${esc(data.exportStart)}"></label><label>To<input id="exportEnd" type="date" value="${esc(data.exportEnd)}"></label></div></div>`:""}
        <div class="export-summary"><div class="export-summary-icon">⇩</div><div><b>Ready to export ${esc(selected.label)}</b><p>${selected.all?"Includes business profile, people/HR, sales, inventory, suppliers, purchases, customers/CRM, expenses, transactions, accounting, tax, assets, loans, subscriptions, AI/analytics, reports, notifications, requests and activity records. Security credentials and other businesses are excluded.":selected.dated&&data.exportStart||data.exportEnd?`Filtered date range${data.exportStart?` from ${esc(data.exportStart)}`:""}${data.exportEnd?` to ${esc(data.exportEnd)}`:""}.`:`All available records for this business.`}</p></div></div>
        <div class="form-actions export-actions"><button type="button" class="primary" id="downloadBusinessExport">${data.exportFormat==="csv"&&selected.all?"Download CSV Package":`Download ${data.exportFormat.toUpperCase()}`}</button></div>
      </article>
    </div>`;
    panel.querySelectorAll("[data-export-type]").forEach(btn=>btn.addEventListener("click",()=>{data.exportType=btn.dataset.exportType;renderExport(panel)}));
    panel.querySelectorAll("[data-export-format]").forEach(btn=>btn.addEventListener("click",()=>{data.exportFormat=btn.dataset.exportFormat;renderExport(panel)}));
    document.getElementById("exportStart")?.addEventListener("change",e=>{data.exportStart=e.target.value||""});
    document.getElementById("exportEnd")?.addEventListener("change",e=>{data.exportEnd=e.target.value||""});
    document.getElementById("downloadBusinessExport")?.addEventListener("click",downloadBusinessExport);
  }
  async function downloadBusinessExport(){
    const selected=exportDefinitions().find(x=>x.type===data.exportType)||exportDefinitions()[0];
    if(selected.dated&&data.exportStart&&data.exportEnd&&data.exportStart>data.exportEnd)return flash("The From date cannot be after the To date.","err");
    const q=new URLSearchParams({export_type:data.exportType,format:data.exportFormat});
    if(selected.dated&&data.exportStart)q.set("start_date",data.exportStart);
    if(selected.dated&&data.exportEnd)q.set("end_date",data.exportEnd);
    const button=document.getElementById("downloadBusinessExport");
    if(button){button.disabled=true;button.textContent="Preparing…"}
    const stamp=new Date().toISOString().slice(0,10);
    const ext=data.exportType==="ALL"&&data.exportFormat==="csv"?"zip":data.exportFormat;
    const name=`smegrow_${data.exportType.toLowerCase()}_${stamp}.${ext}`;
    try{await download(`/business-admin/data-export?${q.toString()}`,name);flash(`${selected.label} exported successfully.`)}
    catch(err){flash(err.message,"err")}
    finally{if(button){button.disabled=false;button.textContent=data.exportFormat==="csv"&&selected.all?"Download CSV Package":`Download ${data.exportFormat.toUpperCase()}`}}
  }

  function renderActivity(panel){panel.innerHTML=`<article class="card admin-card"><div class="section-head"><div><h3>Administration Activity</h3><p>Ownership, invitations, access and workforce changes.</p></div></div>${data.activity.length?data.activity.map(a=>`<div class="activity-row"><div><b>${esc(pretty(a.action_type))}</b><p>${esc(a.description||"")}</p></div><div style="text-align:right"><small>${date(a.created_at)}</small><div class="muted">${esc(a.actor_name||"System")}</div></div></div>`).join(""):`<div class="admin-empty">No administration activity.</div>`}</article>`}

  async function load(){
    if(!isOwner()){
      root().innerHTML=`<div class="card admin-card"><h3>Business Administration</h3><p>This workspace is for business owners. Your personal profile, access, payments, requests and messages are available in My Account.</p><button class="primary" onclick="location.href='/my-account'">Open My Account</button></div>`;
      return;
    }
    try{
      // Core administration data must succeed. Secondary sections are loaded
      // independently so a payroll/request/activity problem cannot blank the
      // whole Business Administration workspace.
      const [business,summary,account,config,members]=await Promise.all([
        api("/business/current"),
        api("/business-admin/summary"),
        api("/my-account/summary"),
        api("/business-admin/config"),
        api("/business-admin/members")
      ]);
      data.business=business;
      data.summary=summary;
      data.account=account;
      data.config=config;
      data.members=members.items||[];

      const secondary=await Promise.allSettled([
        api("/business-admin/activity?limit=150"),
        api("/business-admin/invitations"),
        api("/hr/payroll?limit=200"),
        api("/employee-requests?limit=200"),
        api("/business-admin/data-import/config")
      ]);
      const value=(i,fallback)=>secondary[i].status==="fulfilled"?secondary[i].value:fallback;
      data.activity=value(0,{items:[]}).items||[];
      data.invitations=value(1,{items:[]}).items||[];
      data.payroll=value(2,{items:[]}).items||[];
      data.requests=value(3,{items:[]}).items||[];
      data.importConfig=value(4,null);

      const failed=secondary.map((x,i)=>x.status==="rejected"?["Activity","Invitations","Payroll","Requests","Data Import"][i]:null).filter(Boolean);
      if(failed.length) flash(`${failed.join(", ")} could not be loaded. Other administration sections are still available.`,"err");
      head();
    }catch(err){
      root().innerHTML=`<div class="card admin-card"><h3>Business Administration</h3><p>${esc(err.message)}</p></div>`;
      flash(err.message,"err");
    }
  }
  document.getElementById("adminRefresh")?.addEventListener("click",load);
  window.addEventListener("resize",scheduleImportLinks);
  document.addEventListener("DOMContentLoaded",load);
})();
