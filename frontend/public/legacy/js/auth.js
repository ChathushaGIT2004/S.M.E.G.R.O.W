
let createdUserId = null;
let currentEmail = "";
let availableRoles = [];
let temporarySession = "";
let pendingBusinessSetup = null;
let signupPlans = [];
let signupPlanSelection = null;
let pendingSignupCheckout = null;
let pendingSignupContext = null;
let signupPlanStepSource = "POST_BUSINESS";
let businessTypeCatalog = null;

const auth$ = id => document.getElementById(id);

function backendRoot() { return ""; }
function apiBase() { return "/api"; }

const AUTH_VIEW_CONTEXT = {
  welcome:"Secure business management",
  signup:"Create your SMEGROW account",
  createPassword:"Secure your account",
  passwordLogin:"Sign in to SMEGROW",
  emailLogin:"Email verification sign in",
  otpVerify:"Verify your email",
  passwordResetRequest:"Recover your account",
  passwordResetConfirm:"Set a new password",
  roleSelect:"Choose a business workspace",
  createBusiness:"Create a business workspace",
  chooseSignupPlan:"Choose a subscription plan",
  signupSubscriptionCheckout:"Activate your subscription",
  openingFinancialSetup:"Set the opening financial position"
};

const AUTH_VIEW_STAGE = {
  welcome:["Secure access","Access"],
  passwordLogin:["Secure access","Sign in"],
  emailLogin:["Secure access","Email code"],
  otpVerify:["Secure access","Verify"],
  passwordResetRequest:["Account recovery","Reset"],
  passwordResetConfirm:["Account recovery","New password"],
  signup:["Account setup","Profile"],
  createPassword:["Account setup","Security"],
  roleSelect:["Workspace access","Choose business"],
  createBusiness:["Business setup","Workspace"],
  chooseSignupPlan:["Business setup","Plan"],
  signupSubscriptionCheckout:["Business setup","Activate"],
  openingFinancialSetup:["Business setup","Opening position"]
};

function updateAuthStageMeta(id){
  const [name,step]=AUTH_VIEW_STAGE[id]||["Secure access","Access"];
  const nameNode=auth$("authStageName");
  const stepNode=auth$("authStageStep");
  if(nameNode)nameNode.textContent=name;
  if(stepNode)stepNode.textContent=step;
}

function setAuthMode(id){
  let mode="access";
  if(["passwordResetRequest","passwordResetConfirm"].includes(id)){
    mode="recovery";
  }else if(["roleSelect"].includes(id)){
    mode="workspace";
  }else if([
    "signup",
    "createPassword",
    "createBusiness",
    "chooseSignupPlan",
    "signupSubscriptionCheckout",
    "openingFinancialSetup"
  ].includes(id)){
    mode="onboarding";
  }
  document.body.dataset.authMode=mode;
}

function resetAuthQuestionFlow(flowId){
  const flow=document.querySelector(`[data-auth-flow="${flowId}"]`);
  if(!flow)return;
  const questions=[...flow.querySelectorAll("[data-auth-question]")];
  questions.forEach((q,i)=>q.classList.toggle("active",i===0));
  updateAuthQuestionProgress(flow);
}

function updateAuthQuestionProgress(flow){
  if(!flow)return;
  const questions=[...flow.querySelectorAll("[data-auth-question]")];
  const index=Math.max(0,questions.findIndex(q=>q.classList.contains("active")));
  const count=flow.querySelector("[data-auth-flow-count]");
  const bar=flow.querySelector("[data-auth-flow-bar]");
  if(count)count.textContent=`${index+1} of ${questions.length}`;
  if(bar)bar.style.width=`${questions.length?((index+1)/questions.length)*100:0}%`;
}

function focusAuthQuestion(scope){
  requestAnimationFrame(()=>{
    const target=scope?.querySelector?.("[data-auth-autofocus]");
    if(target && target.type!=="hidden"){
      try{target.focus({preventScroll:true})}catch{target.focus()}
    }
  });
}

function authQuestionNext(flowId){
  clearAuthMessage();
  const flow=document.querySelector(`[data-auth-flow="${flowId}"]`);
  if(!flow)return;
  const questions=[...flow.querySelectorAll("[data-auth-question]")];
  const index=questions.findIndex(q=>q.classList.contains("active"));
  const current=questions[Math.max(0,index)];
  const requiredId=current?.dataset.requiredId;
  if(requiredId){
    const input=auth$(requiredId);
    const value=String(input?.value||"").trim();
    if(!value){
      showAuthMessage(current.dataset.requiredMessage||"Complete this question to continue.");
      input?.focus();
      return;
    }
    if(input?.type==="email" && input.validity && !input.validity.valid){
      showAuthMessage("Enter a valid email address.");
      input.focus();
      return;
    }
    if(["newPassword","resetPassword"].includes(requiredId) && value.length<8){
      showAuthMessage("Password must contain at least 8 characters.");
      input.focus();
      return;
    }
  }
  if(index<0 || index>=questions.length-1)return;
  current.classList.remove("active");
  questions[index+1].classList.add("active");
  updateAuthQuestionProgress(flow);
  focusAuthQuestion(questions[index+1]);
}

function authQuestionBack(flowId){
  clearAuthMessage();
  const flow=document.querySelector(`[data-auth-flow="${flowId}"]`);
  if(!flow)return;
  const questions=[...flow.querySelectorAll("[data-auth-question]")];
  const index=questions.findIndex(q=>q.classList.contains("active"));
  if(index<=0)return;
  questions[index].classList.remove("active");
  questions[index-1].classList.add("active");
  updateAuthQuestionProgress(flow);
  focusAuthQuestion(questions[index-1]);
}

function preparePasswordReset(){
  const loginEmail=String(auth$("loginEmail")?.value||"").trim();
  if(loginEmail && auth$("resetEmail"))auth$("resetEmail").value=loginEmail;
  showAuth("passwordResetRequest",1);
}

function showAuth(id, step=1) {
  document.body.dataset.authView=id;
  setAuthMode(id);
  document.querySelectorAll(".auth-view").forEach(v => {v.classList.remove("active","auth-view-in")});
  const view=auth$(id);
  view?.classList.add("active");
  document.querySelector(".auth-card")?.classList.toggle("auth-card-wide", ["chooseSignupPlan","createBusiness","signupSubscriptionCheckout","openingFinancialSetup"].includes(id));
  for (let i=1;i<=4;i++) auth$("p"+i)?.classList.toggle("active", i<=step);
  const context=auth$("authCardContext");
  if(context)context.textContent=AUTH_VIEW_CONTEXT[id]||"Secure business management";
  updateAuthStageMeta(id);
  clearAuthMessage();
  resetAuthQuestionFlow(id);
  requestAnimationFrame(()=>{view?.classList.add("auth-view-in");focusAuthQuestion(view)});
  if(id==="createBusiness"){
    loadBusinessTypes().catch(err=>{
      const status=auth$("businessTypeStatus");
      if(status)status.textContent=err.message||"Unable to load business types.";
    });
  }
}
function showAuthMessage(text, type="err") {
  const el=auth$("authFlash"); if(!el)return;
  el.textContent=text; el.className=`flash show ${type==="success"?"ok":"err"}`;
}
function clearAuthMessage() {
  const el=auth$("authFlash"); if(el){el.textContent="";el.className="flash";}
}
function togglePassword(id, button) {
  const input=auth$(id); if(!input)return;
  input.type=input.type==="password"?"text":"password";
  button.textContent=input.type==="password"?"Show":"Hide";
}
function setBusy(button, busy, label="Working…") {
  if(!button)return;
  if(busy){button.dataset.old=button.innerHTML;button.disabled=true;button.innerHTML=`<span class="auth-spinner"></span>${label}`;}
  else{button.disabled=false;button.innerHTML=button.dataset.old||button.innerHTML;}
}
async function rawRequest(path, {method="GET",body,token,root=false}={}) {
  const headers={Accept:"application/json"};
  if(body!==undefined) headers["Content-Type"]="application/json";
  if(token) headers.Authorization=`Bearer ${token}`;
  const permission=window.SMEPermissions?.resolve?.(path,method);
  if(token&&permission)headers.Permission=permission;
  const url=(root?backendRoot():apiBase())+path;
  const res=await fetch(url,{method,headers,body:body!==undefined?JSON.stringify(body):undefined});
  const raw=await res.text();
  let json=null;
  try{json=raw?JSON.parse(raw):null}catch{json={raw}}
  if(!res.ok || json?.success===false) {
    let detail=json?.detail?.message||json?.detail?.error||json?.detail||json?.message||json?.error||raw||`HTTP ${res.status}`;
    if(typeof detail!=="string") detail=JSON.stringify(detail);
    const err=new Error(detail); err.status=res.status; throw err;
  }
  return json?.data!==undefined?json.data:json;
}

async function testBackend() {
  const status=auth$("backendStatus");
  try{
    status.textContent="Testing…";status.className="mini-status";
    const res=await fetch("/health");
    if(!res.ok)throw new Error("Health check failed");
    localStorage.setItem(SME.STORE.base, "/api");
    SME.state.base="/api";
    status.textContent="Connected";status.className="mini-status good";
    showAuthMessage("Backend connection successful.","success");
  }catch(e){
    status.textContent="Unavailable";status.className="mini-status bad";
    showAuthMessage("Cannot connect to the backend.");
  }
}

async function createUser() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    const name=auth$("signupName").value.trim(), email=auth$("signupEmail").value.trim();
    if(!name||!email)throw new Error("Full name and email are required.");
    setBusy(btn,true,"Creating…");
    const data=await rawRequest("/users",{method:"POST",body:{
      name,email,
      nic:auth$("signupNic").value.trim()||null,
      dob:auth$("signupDob").value||null,
      bank_acc_no:auth$("signupBank").value.trim()||null,
      status:"ACTIVE"
    }});
    createdUserId=data?.user_id??data?.id??data?.record_id;
    if(!createdUserId)throw new Error("User created but user_id was not returned.");
    currentEmail=email;
    signupPlans=[]; signupPlanSelection=null; signupPlanStepSource="POST_BUSINESS";
    sessionStorage.removeItem("smegrow_signup_plan");
    auth$("loginEmail").value=email;auth$("otpEmail").value=email;auth$("resetEmail").value=email;
    showAuth("createPassword",2);
    showAuthMessage("Account created successfully. Create your password to continue.","success");
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

async function createCredential() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    const pw=auth$("newPassword").value,confirm=auth$("confirmPassword").value;
    if(pw.length<8)throw new Error("Password must contain at least 8 characters.");
    if(pw!==confirm)throw new Error("Passwords do not match.");
    if(!createdUserId)throw new Error("Create your user account first.");
    setBusy(btn,true,"Securing…");
    await rawRequest("/authentication/credentials",{method:"POST",body:{user_id:createdUserId,password:pw}});
    auth$("loginPassword").value=pw;
    const data=await rawRequest("/authentication/login/password",{method:"POST",body:{email:currentEmail||auth$("loginEmail").value.trim(),password:pw}});
    handleLoginSuccess(data);
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

async function loginPassword() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    setBusy(btn,true,"Signing in…");
    const data=await rawRequest("/authentication/login/password",{method:"POST",body:{
      email:auth$("loginEmail").value.trim(),password:auth$("loginPassword").value
    }});
    handleLoginSuccess(data);
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

async function requestOtp() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    const email=auth$("otpEmail").value.trim();
    if(!email)throw new Error("Enter your email address.");
    setBusy(btn,true,"Sending…");
    await rawRequest("/authentication/login/email/request",{method:"POST",body:{email}});
    currentEmail=email;
    auth$("otpEmailLabel").textContent=email;
    showAuth("otpVerify",2);
    showAuthMessage("Verification code sent to your email.","success");
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

async function verifyOtp() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    setBusy(btn,true,"Verifying…");
    const data=await rawRequest("/authentication/login/email/verify",{method:"POST",body:{
      email:currentEmail||auth$("otpEmail").value.trim(),otp:auth$("otpCode").value.trim()
    }});
    handleLoginSuccess(data);
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

async function requestPasswordReset() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    const email=auth$("resetEmail").value.trim();
    if(!email)throw new Error("Enter your registered email.");
    setBusy(btn,true,"Sending…");
    await rawRequest("/authentication/password-reset/request",{method:"POST",body:{email}});
    currentEmail=email;
    showAuth("passwordResetConfirm",2);
    showAuthMessage("Password reset code sent to your email.","success");
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

async function confirmPasswordReset() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  const pw=auth$("resetPassword").value,confirm=auth$("resetPasswordConfirm").value;
  try{
    if(pw.length<8)throw new Error("New password must contain at least 8 characters.");
    if(pw!==confirm)throw new Error("Passwords do not match.");
    setBusy(btn,true,"Updating…");
    const common={email:currentEmail||auth$("resetEmail").value.trim(),otp:auth$("resetCode").value.trim()};
    try{
      await rawRequest("/authentication/password-reset/confirm",{method:"POST",body:{...common,new_password:pw}});
    }catch(e){
      if(e.status!==422)throw e;
      await rawRequest("/authentication/password-reset/confirm",{method:"POST",body:{...common,password:pw}});
    }
    auth$("loginEmail").value=common.email;
    showAuth("passwordLogin",2);
    showAuthMessage("Password updated successfully. Sign in with your new password.","success");
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

function handleLoginSuccess(data) {
  if(!data?.session_token)throw new Error("Session token was not returned.");
  temporarySession=data.session_token;
  availableRoles=data.business_roles||[];
  sessionStorage.setItem("smegrow_temp_session",temporarySession);

  if(data.next_action==="CREATE_BUSINESS" || (!availableRoles.length && data.next_action!=="SELECT_BUSINESS")){
    signupPlanSelection=null; signupPlans=[];
    sessionStorage.removeItem("smegrow_signup_plan");
    showAuth("createBusiness",3);
    const back = auth$("backToStations");
    if (back) back.style.display = "none";
    showAuthMessage("Signed in. Create your business workspace to continue.","success");
    return;
  }
  if(data.next_action==="SELECT_BUSINESS" || availableRoles.length){
    renderRoles(availableRoles);
    showAuth("roleSelect",3);
    return;
  }
  throw new Error("The backend returned an unsupported login next_action.");
}


function openCreateBusinessFromStations() {
  signupPlanSelection=null; signupPlans=[]; pendingSignupContext=null;
  sessionStorage.removeItem("smegrow_signup_plan");
  showAuth("createBusiness",3);
  const back=auth$("backToStations");
  if(back)back.style.display=availableRoles.length?"inline-flex":"none";
  showAuthMessage("Create the business first. You will choose its subscription plan next.","success");
}

function backToStations() {
  if (availableRoles.length) {
    renderRoles(availableRoles);
    showAuth("roleSelect", 3);
  } else {
    showAuth("welcome", 1);
  }
}

function authAssetUrl(url) {
  if(!url)return "";
  if(/^https?:\/\//i.test(url)||url.startsWith("data:")||url.startsWith("blob:"))return url;
  const origin=apiBase().replace(/\/api\/?$/i,"");
  return origin+(url.startsWith("/")?url:`/${url}`);
}

function renderRoles(roles) {
  const container=auth$("roles");
  if(!roles?.length){
    container.innerHTML=`<div class="auth-empty">No business roles are available.</div>`;
    return;
  }
  container.innerHTML=roles.map((r,i)=>`
    <button class="auth-role-card" type="button" data-switch-index="${i}" style="--delay:${i*45}ms" aria-label="Open ${escapeAuth(r.business_name||"business")} workspace">
      <span class="role-avatar role-business-logo">${r.logo_url?`<img src="${escapeAuth(authAssetUrl(r.logo_url))}" alt="${escapeAuth(r.business_name||'Business')} logo">`:escapeAuth(r.business_name||"B").charAt(0).toUpperCase()}</span>
      <span class="role-copy"><b>${escapeAuth(r.business_name||"Business")}</b><small>${escapeAuth(r.role||"Role")} · Your permissions load automatically</small><em>${escapeAuth(r.status||"ACTIVE")}</em></span>
      <span class="role-arrow">→</span>
    </button>`).join("");
  container.querySelectorAll("[data-switch-index]").forEach(button=>{
    const role=roles[Number(button.dataset.switchIndex)];
    button.addEventListener("click",()=>selectBusiness(role?.switch_ref));
  });
}

function normaliseBusinessContext(data={}) {
  return {
    session_token:data.session_token||temporarySession||SME.state.token,
    business_name:data.business_name||SME.state.businessName||"Business",
    role:data.role||SME.state.role||""
  };
}

function openOpeningFinancialGuide(context, business={}) {
  pendingBusinessSetup=normaliseBusinessContext(context);
  sessionStorage.setItem("smegrow_pending_business_setup",JSON.stringify(pendingBusinessSetup));
  const title=auth$("openingBusinessName");
  if(title)title.textContent=business.name||pendingBusinessSetup.business_name||"this business";
  initialiseOpeningFinancialSetup();
  showAuth("openingFinancialSetup",4);
  showAuthMessage("Before entering the workspace, add the business's starting financial position. You can set it up later if you do not know the figures yet.","success");
}

async function maybeRunOpeningFinancialSetup(data, {force=false}={}) {
  const context=normaliseBusinessContext(data);
  if(!context.session_token)throw new Error("The protected business session was not returned.");
  if(String(context.role||"").toUpperCase()!=="OWNER"){
    enterApplication(context);
    return;
  }
  const currentSubscription=await rawRequest("/subscriptions/current",{token:context.session_token});
  if(!currentSubscription?.subscription){
    pendingSignupContext=context;
    sessionStorage.setItem("smegrow_pending_subscription_business",JSON.stringify(context));
    signupPlanSelection=null; signupPlans=[];
    sessionStorage.removeItem("smegrow_signup_plan");
    await openSignupPlanStep("POST_BUSINESS",{reset:true});
    showAuthMessage(`Choose a subscription plan for ${context.business_name||"this business"} to continue.`,"success");
    return;
  }
  const business=await rawRequest("/business/current",{token:context.session_token});
  if(force || business?.opening_financial_setup_completed===false){
    openOpeningFinancialGuide(context,business||{});
    return;
  }
  enterApplication(context);
}

async function selectBusiness(switchRef) {
  clearAuthMessage();
  try{
    if(!switchRef)throw new Error("This business option is missing its secure switch reference. Sign in again.");
    const data=await rawRequest("/authentication/select-business",{method:"POST",body:{switch_ref:switchRef},token:temporarySession});
    await maybeRunOpeningFinancialSetup(data);
  }catch(e){showAuthMessage(e.message)}
}


function signupPlanPrice(plan, cycle="MONTHLY") {
  const pricing=plan?.planpricing||{};
  const keys=cycle==="ANNUAL"
    ? ["annual_lkr","annual","annual_price","yearly_lkr","yearly"]
    : ["monthly_lkr","monthly","monthly_price"];
  let value=null;
  for(const key of keys){if(pricing[key]!=null){value=Number(pricing[key]);break}}
  if(value==null)value=Number(pricing.price||0);
  return Number.isFinite(value)?value:0;
}
function signupPlanFeatures(plan){
  const f=plan?.planfeatures||{};
  const out=[];
  [["sales","Sales"],["inventory","Inventory"],["customers","Customers"],["accounting","Accounting"],["reports","Reports"],["payroll","Payroll"],["tax","Tax"]].forEach(([key,label])=>{if(f[key]===true)out.push(label)});
  if(Array.isArray(f.ai_insights)&&f.ai_insights.length)out.push(`${f.ai_insights.length} AI insight types`);
  if(f.max_users!=null)out.push(`Up to ${f.max_users} users`);
  return out.slice(0,6);
}
function signupMoney(value){return `Rs. ${Number(value||0).toLocaleString("en-LK",{minimumFractionDigits:2,maximumFractionDigits:2})}`}
function restoreSignupPlanSelection(){
  try{
    const saved=JSON.parse(sessionStorage.getItem("smegrow_signup_plan")||"null");
    if(saved?.plan_id&&signupPlans.some(p=>Number(p.plan_id)===Number(saved.plan_id))){
      signupPlanSelection={plan_id:Number(saved.plan_id),billing_cycle:saved.billing_cycle==="ANNUAL"?"ANNUAL":"MONTHLY"};
    }
  }catch{}
}
async function loadSignupPlans({force=false}={}){
  if(signupPlans.length&&!force){restoreSignupPlanSelection();return signupPlans}
  const plans=await rawRequest("/subscription-plans");
  signupPlans=Array.isArray(plans)?plans:(plans?.items||[]);
  if(!Array.isArray(signupPlans))signupPlans=[];
  restoreSignupPlanSelection();
  return signupPlans;
}
function selectedSignupPlan(){return signupPlans.find(p=>Number(p.plan_id)===Number(signupPlanSelection?.plan_id))||null}
function selectSignupPlan(planId,cycle){
  const plan=signupPlans.find(p=>Number(p.plan_id)===Number(planId));
  if(!plan)return;
  signupPlanSelection={plan_id:Number(plan.plan_id),billing_cycle:cycle||signupPlanSelection?.billing_cycle||"MONTHLY"};
  sessionStorage.setItem("smegrow_signup_plan",JSON.stringify(signupPlanSelection));
  renderSignupPlans();
}
function signupCycle(){return signupPlanSelection?.billing_cycle||document.querySelector('[data-signup-cycle].active')?.dataset.signupCycle||"MONTHLY"}
function renderSignupPlans(){
  const host=auth$("signupPlanGrid"); if(!host)return;
  const cycle=signupCycle();
  document.querySelectorAll('[data-signup-cycle]').forEach(btn=>btn.classList.toggle("active",btn.dataset.signupCycle===cycle));
  const note=auth$("signupPlanDatabaseNote");
  if(note)note.textContent=signupPlans.length?`${signupPlans.length} current plan${signupPlans.length===1?"":"s"} loaded from SMEGROW.`:"No plans are currently available.";
  if(!signupPlans.length){host.innerHTML='<div class="auth-empty">No subscription plans are available. Add plans in the subscription_plans table first.</div>';return}
  host.innerHTML=signupPlans.map(plan=>{
    const selected=Number(signupPlanSelection?.plan_id)===Number(plan.plan_id);
    const amount=signupPlanPrice(plan,cycle);
    const cycleLabel=cycle==="ANNUAL"?"year":"month";
    return `<button class="signup-plan-card ${selected?"selected":""}" type="button" data-signup-plan="${Number(plan.plan_id)}"><span class="signup-plan-check">${selected?"✓":""}</span><span class="eyebrow">${escapeAuth(plan.plan_name||`Plan ${plan.plan_id}`)}</span><strong>${signupMoney(amount)} <small>/ ${cycleLabel}</small></strong><p>${escapeAuth(plan.plan_description||"SMEGROW business plan")}</p><div class="signup-plan-features">${signupPlanFeatures(plan).map(x=>`<span>✓ ${escapeAuth(x)}</span>`).join("")||"<span>✓ SMEGROW access</span>"}</div></button>`;
  }).join("");
  host.querySelectorAll('[data-signup-plan]').forEach(btn=>btn.addEventListener("click",()=>selectSignupPlan(Number(btn.dataset.signupPlan),cycle)));
  const selected=selectedSignupPlan(), summary=auth$("signupPlanSelected");
  if(summary)summary.innerHTML=selected?`Selected: <b>${escapeAuth(selected.plan_name)}</b> · ${escapeAuth(cycle==="ANNUAL"?"Annual":"Monthly")} · <b>${signupMoney(signupPlanPrice(selected,cycle))}</b>`:"Choose one plan to continue.";
}
async function ensureSignupPlans({force=false}={}){
  const host=auth$("signupPlanGrid");
  document.querySelectorAll('[data-signup-cycle]').forEach(btn=>{
    if(btn.dataset.bound)return; btn.dataset.bound="1";
    btn.addEventListener("click",()=>{
      const cycle=btn.dataset.signupCycle;
      signupPlanSelection={...(signupPlanSelection||{}),billing_cycle:cycle};
      if(signupPlanSelection.plan_id)sessionStorage.setItem("smegrow_signup_plan",JSON.stringify(signupPlanSelection));
      renderSignupPlans();
    });
  });
  try{
    await loadSignupPlans({force});
    renderSignupPlans();
  }catch(e){
    signupPlans=[];
    if(host)host.innerHTML=`<div class="auth-empty">Could not load subscription plans from the database. ${escapeAuth(e.message)}</div>`;
    const note=auth$("signupPlanDatabaseNote"); if(note)note.textContent="Unable to load current subscription plans.";
  }
}
async function openSignupPlanStep(source="FIRST_BUSINESS",{reset=false}={}){
  signupPlanStepSource=source;
  if(reset){signupPlanSelection=null;signupPlans=[];sessionStorage.removeItem("smegrow_signup_plan")}
  showAuth("chooseSignupPlan",3);
  await ensureSignupPlans({force:true});
}
function backFromSignupPlan(){
  if(signupPlanStepSource==="POST_BUSINESS"){logoutTemporary();return}
  backToStations();
}
async function continueSignupAfterPlan(){
  const button=auth$("continueSignupPlan");
  clearAuthMessage();
  try{
    await loadSignupPlans();
    const plan=selectedSignupPlan();
    if(!plan)throw new Error("Choose a subscription plan to continue.");
    sessionStorage.setItem("smegrow_signup_plan",JSON.stringify(signupPlanSelection));
    if(signupPlanStepSource==="POST_BUSINESS"){
      if(!pendingSignupContext?.session_token)throw new Error("The new business session is missing. Sign in to the business again.");
      await startNewBusinessSubscription(pendingSignupContext);
      return;
    }
    throw new Error("Plan selection is only available after a business has been created.");
  }catch(e){showAuthMessage(e.message)}finally{setBusy(button,false)}
}
function signupCardDigits(value){return String(value||"").replace(/\D/g,"").slice(0,19)}
function signupCardBrand(number){if(/^4/.test(number))return"VISA";if(/^(5[1-5]|2[2-7])/.test(number))return"MASTERCARD";if(/^3[47]/.test(number))return"AMEX";return"CARD"}
function signupLuhn(number){let sum=0,alt=false;for(let i=number.length-1;i>=0;i--){let n=Number(number[i]);if(alt){n*=2;if(n>9)n-=9}sum+=n;alt=!alt}return number.length>=13&&sum%10===0}
function signupExpiryValid(value){const m=String(value||"").trim().match(/^(0[1-9]|1[0-2])\/(\d{2})$/);if(!m)return false;const month=Number(m[1]),year=2000+Number(m[2]),now=new Date();return year>now.getFullYear()||(year===now.getFullYear()&&month>=now.getMonth()+1)}
function bindSignupCheckoutInputs(){
  const number=auth$("signupCardNumber"); if(number&&!number.dataset.bound){number.dataset.bound="1";number.addEventListener("input",()=>{const d=signupCardDigits(number.value);number.value=d.replace(/(.{4})/g,"$1 ").trim()})}
  const expiry=auth$("signupCardExpiry"); if(expiry&&!expiry.dataset.bound){expiry.dataset.bound="1";expiry.addEventListener("input",()=>{let d=String(expiry.value||"").replace(/\D/g,"").slice(0,4);if(d.length>2)d=d.slice(0,2)+"/"+d.slice(2);expiry.value=d})}
  const cvv=auth$("signupCardCvv"); if(cvv&&!cvv.dataset.bound){cvv.dataset.bound="1";cvv.addEventListener("input",()=>{cvv.value=String(cvv.value||"").replace(/\D/g,"").slice(0,4)})}
  const complete=auth$("completeSignupCheckout"); if(complete&&!complete.dataset.bound){complete.dataset.bound="1";complete.addEventListener("click",completeSignupCheckout)}
  const later=auth$("finishSubscriptionLater"); if(later&&!later.dataset.bound){later.dataset.bound="1";later.addEventListener("click",finishSubscriptionLater)}
  const cont=auth$("continueAfterSignupSubscription"); if(cont&&!cont.dataset.bound){cont.dataset.bound="1";cont.addEventListener("click",()=>{if(pendingSignupContext)maybeRunOpeningFinancialSetup(pendingSignupContext,{force:true})})}
}
function showSignupCheckout(checkout,context){
  pendingSignupCheckout=checkout; pendingSignupContext=context;
  auth$("signupCheckoutPlanName").textContent=checkout.target_plan_name||"your plan";
  auth$("signupCheckoutBusinessName").textContent=context.business_name||"your business";
  auth$("signupCheckoutPlan").textContent=checkout.target_plan_name||"—";
  auth$("signupCheckoutCycle").textContent=checkout.billing_cycle==="ANNUAL"?"Annual":"Monthly";
  auth$("signupCheckoutAmount").textContent=`${checkout.currency||"LKR"} ${Number(checkout.amount||0).toLocaleString("en-LK",{minimumFractionDigits:2,maximumFractionDigits:2})}`;
  auth$("signupCheckoutForm").hidden=false; auth$("signupSubscriptionSuccess").hidden=true;
  showAuth("signupSubscriptionCheckout",4); bindSignupCheckoutInputs();
}
async function startNewBusinessSubscription(context){
  const plan=selectedSignupPlan(); const cycle=signupPlanSelection?.billing_cycle||"MONTHLY";
  if(!plan)throw new Error("Choose a subscription plan for this business to continue.");
  const amount=signupPlanPrice(plan,cycle);
  pendingSignupContext=context;
  if(amount<=0){
    const out=await rawRequest("/subscriptions",{method:"POST",token:context.session_token,body:{plan_id:Number(plan.plan_id),billing_cycle:cycle}});
    sessionStorage.removeItem("smegrow_signup_plan");
    sessionStorage.removeItem("smegrow_pending_subscription_business");
    signupPlanSelection=null;
    showAuthMessage(out?.message||`You're subscribed to ${plan.plan_name}.`,"success");
    await maybeRunOpeningFinancialSetup(context,{force:true});
    return;
  }
  const checkout=await rawRequest("/subscriptions/checkout",{method:"POST",token:context.session_token,body:{plan_id:Number(plan.plan_id),billing_cycle:cycle}});
  showSignupCheckout(checkout,context);
}
async function completeSignupCheckout(){
  if(!pendingSignupCheckout||!pendingSignupContext)return showAuthMessage("Checkout information is missing. Create or select the plan again.");
  const cardholder=String(auth$("signupCardName")?.value||"").trim();
  const number=signupCardDigits(auth$("signupCardNumber")?.value); const expiry=String(auth$("signupCardExpiry")?.value||"").trim(); const cvv=String(auth$("signupCardCvv")?.value||"").trim();
  if(cardholder.length<2)return showAuthMessage("Enter the cardholder name.");
  if(!signupLuhn(number))return showAuthMessage("Enter a valid card number.");
  if(!signupExpiryValid(expiry))return showAuthMessage("Enter a valid future expiry date.");
  if(!/^\d{3,4}$/.test(cvv))return showAuthMessage("Enter a valid CVV.");
  const button=auth$("completeSignupCheckout"); setBusy(button,true,"Processing…");
  try{
    const out=await rawRequest(`/subscriptions/checkout/${encodeURIComponent(pendingSignupCheckout.checkout_id)}/complete`,{method:"POST",token:pendingSignupContext.session_token,body:{cardholder_name:cardholder,payment_brand:signupCardBrand(number),card_last4:number.slice(-4)}});
    sessionStorage.removeItem("smegrow_signup_plan");
    sessionStorage.removeItem("smegrow_pending_subscription_business");
    signupPlanSelection=null;
    auth$("signupCheckoutForm").hidden=true; auth$("signupSubscriptionSuccess").hidden=false;
    const planName=pendingSignupCheckout.target_plan_name||"your plan";
    auth$("signupSubscriptionSuccessTitle").textContent=`You're subscribed to ${planName}`;
    auth$("signupSubscriptionSuccessText").textContent="Your business subscription is active and ready to use.";
    const email=out?.email, emailNode=auth$("signupSubscriptionEmailStatus");
    if(emailNode)emailNode.innerHTML=email?.sent?`<div class="subscription-success-email">✓ Confirmation email sent to <b>${escapeAuth(email.to||"")}</b></div>`:email?.to?`<div class="subscription-warning">Your plan is active, but the confirmation email could not be sent.</div>`:"";
    showAuthMessage(`You're subscribed to ${planName}.`,"success");
  }catch(e){showAuthMessage(e.message)}finally{setBusy(button,false)}
}
async function finishSubscriptionLater(){
  if(!pendingSignupContext)return;
  try{if(pendingSignupCheckout?.checkout_id)await rawRequest(`/subscriptions/checkout/${encodeURIComponent(pendingSignupCheckout.checkout_id)}/cancel`,{method:"POST",token:pendingSignupContext.session_token});}catch{}
  pendingSignupCheckout=null;
  sessionStorage.removeItem("smegrow_signup_plan"); signupPlanSelection=null; signupPlans=[];
  await openSignupPlanStep("POST_BUSINESS",{reset:true});
  showAuthMessage("Checkout cancelled. Choose a plan to continue, or sign out and finish the subscription later.","success");
}

function businessTypeRows(){
  return (businessTypeCatalog?.groups||[]).flatMap(group=>(group.business_types||[]).map(item=>({...item,group_label:group.label})));
}

async function loadBusinessTypes({force=false}={}){
  if(businessTypeCatalog&&!force){renderBusinessTypes();return businessTypeCatalog;}
  const status=auth$("businessTypeStatus");
  if(status)status.textContent="Loading business types…";
  const data=await rawRequest("/public/business-types",{root:true});
  businessTypeCatalog=data||{groups:[]};
  renderBusinessTypes();
  return businessTypeCatalog;
}

function selectBusinessType(code){
  const input=auth$("businessIndustry");
  if(!input)return;
  input.value=String(code||"").toUpperCase();
  renderBusinessTypes();
}

function renderBusinessTypes(){
  const host=auth$("businessTypeGroups");
  const status=auth$("businessTypeStatus");
  const selectedNode=auth$("businessTypeSelected");
  if(!host)return;
  const groups=businessTypeCatalog?.groups||[];
  const selected=String(auth$("businessIndustry")?.value||"").toUpperCase();
  if(!groups.length){
    host.innerHTML='<div class="auth-empty">No SMEGROW business types are available.</div>';
    if(status)status.textContent="No business types available.";
    return;
  }
  host.innerHTML=groups.map(group=>`
    <section class="business-type-group">
      <div class="business-type-group-head"><b>${escapeAuth(group.label||"Business types")}</b><span>${(group.business_types||[]).length}</span></div>
      <div class="business-type-card-grid">${(group.business_types||[]).map(item=>{
        const active=selected===String(item.code||"").toUpperCase();
        const label=String(item.label||item.code||"Business");
        const initial=label.trim().charAt(0).toUpperCase()||"B";
        return `<button type="button" class="business-type-card ${active?"selected":""}" data-business-type="${escapeAuth(item.code||"")}" aria-pressed="${active?"true":"false"}">
          <span class="business-type-card-icon">${escapeAuth(initial)}</span>
          <strong>${escapeAuth(label)}</strong>
          <span class="business-type-card-check">${active?"✓":""}</span>
        </button>`;
      }).join("")}</div>
    </section>`).join("");
  host.querySelectorAll("[data-business-type]").forEach(btn=>btn.addEventListener("click",()=>selectBusinessType(btn.dataset.businessType)));
  const item=businessTypeRows().find(x=>String(x.code||"").toUpperCase()===selected);
  if(status)status.textContent="Choose one business type.";
  if(selectedNode)selectedNode.innerHTML=item?`Selected: <b>${escapeAuth(item.label||item.code)}</b>`:"Select a business type to continue.";
}

async function createBusiness() {
  const btn=event?.currentTarget;
  clearAuthMessage();
  try{
    if(!temporarySession)throw new Error("Your temporary login session is missing. Sign in again.");
    if(!auth$("businessName").value.trim())throw new Error("Business name is required.");
    const industry=String(auth$("businessIndustry")?.value||"").trim();
    if(!industry)throw new Error("Choose a business type before continuing.");
    setBusy(btn,true,"Creating…");
    const data=await rawRequest("/business",{method:"POST",token:temporarySession,body:{
      name:auth$("businessName").value.trim(),
      registration_no:auth$("businessReg").value.trim()||null,
      address:auth$("businessAddress").value.trim()||null,
      contact_number:auth$("businessContact").value.trim()||null,
      email:auth$("businessEmail").value.trim()||null,
      industry
    }});
    const business=data?.business||data||{};
    const owner=data?.owner||{};
    const sessionToken=data?.session_token||"";
    if(!sessionToken)throw new Error("Business was created, but the new protected business session was not returned.");
    const createdContext={
      session_token:sessionToken,
      business_name:business.name||data?.business_name||auth$("businessName").value.trim(),
      role:owner.role||data?.role||"OWNER"
    };
    pendingSignupContext=createdContext;
    sessionStorage.setItem("smegrow_pending_subscription_business",JSON.stringify(createdContext));
    signupPlanSelection=null; signupPlans=[];
    sessionStorage.removeItem("smegrow_signup_plan");
    await openSignupPlanStep("POST_BUSINESS",{reset:true});
    showAuthMessage(`Business created successfully. Choose a subscription plan for ${createdContext.business_name}.`,"success");
  }catch(e){showAuthMessage(e.message)}
  finally{setBusy(btn,false)}
}

function openingNumber(id){
  const n=Number(auth$(id)?.value||0);
  return Number.isFinite(n)&&n>0?n:0;
}
function openingMoney(value){
  return `Rs. ${Number(value||0).toLocaleString("en-LK",{minimumFractionDigits:2,maximumFractionDigits:2})}`;
}
function openingRowId(prefix){return `${prefix}_${Date.now()}_${Math.random().toString(16).slice(2)}`}
function addOpeningAssetRow(seed={}){
  const host=auth$("openingAssets"); if(!host)return;
  const row=document.createElement("div"); row.className="opening-row"; row.dataset.openingAsset="1"; row.id=openingRowId("asset");
  row.innerHTML=`<div class="opening-row-grid asset-row-grid"><label>Asset name<input data-field="name" placeholder="e.g. Grinder machine" value="${escapeAuth(seed.name||"")}"></label><label>Type<select data-field="category"><option value="EQUIPMENT">Equipment / machine</option><option value="FURNITURE">Furniture</option><option value="VEHICLE">Vehicle</option><option value="OTHER">Other fixed asset</option></select></label><label>Current value (Rs.)<input data-field="current_value" min="0" step="0.01" type="number" value="${Number(seed.current_value||0)}"></label><button class="opening-remove-row" type="button" aria-label="Remove asset">×</button></div>`;
  const assetSelect=row.querySelector("select"); if(assetSelect)assetSelect.value=seed.category||"EQUIPMENT";
  row.querySelector(".opening-remove-row")?.addEventListener("click",()=>{row.remove();updateOpeningFinancialSummary()});
  row.querySelectorAll("input,select").forEach(el=>el.addEventListener("input",updateOpeningFinancialSummary));
  host.appendChild(row); updateOpeningFinancialSummary();
}
function addOpeningLiabilityRow(seed={}){
  const host=auth$("openingLiabilities"); if(!host)return;
  const row=document.createElement("div"); row.className="opening-row"; row.dataset.openingLiability="1"; row.id=openingRowId("liability");
  row.innerHTML=`<div class="opening-row-grid liability-row-grid"><label>Name<input data-field="name" placeholder="e.g. Business loan" value="${escapeAuth(seed.name||"")}"></label><label>Type<select data-field="liability_type"><option value="LOAN">Loan</option><option value="SUPPLIER_PAYABLE">Supplier payable</option><option value="TAX_PAYABLE">Tax payable</option><option value="OTHER">Other amount owed</option></select></label><label>Amount owed (Rs.)<input data-field="outstanding_amount" min="0" step="0.01" type="number" value="${Number(seed.outstanding_amount||0)}"></label><label>Lender / payee<input data-field="lender_or_payee" placeholder="Optional" value="${escapeAuth(seed.lender_or_payee||"")}"></label><button class="opening-remove-row" type="button" aria-label="Remove liability">×</button></div>`;
  const liabilitySelect=row.querySelector("select"); if(liabilitySelect)liabilitySelect.value=seed.liability_type||"LOAN";
  row.querySelector(".opening-remove-row")?.addEventListener("click",()=>{row.remove();updateOpeningFinancialSummary()});
  row.querySelectorAll("input,select").forEach(el=>el.addEventListener("input",updateOpeningFinancialSummary));
  host.appendChild(row); updateOpeningFinancialSummary();
}
function collectOpeningAssets(validate=false){
  return [...document.querySelectorAll("[data-opening-asset]")].map(row=>{
    const get=k=>row.querySelector(`[data-field="${k}"]`), name=String(get("name")?.value||"").trim(), value=Number(get("current_value")?.value||0);
    if(validate&&(!name||!(value>0)))throw new Error("Every asset needs a name and a current value greater than zero.");
    return {name,category:get("category")?.value||"EQUIPMENT",current_value:value,description:null};
  }).filter(x=>x.name||x.current_value>0);
}
function collectOpeningLiabilities(validate=false){
  return [...document.querySelectorAll("[data-opening-liability]")].map(row=>{
    const get=k=>row.querySelector(`[data-field="${k}"]`), name=String(get("name")?.value||"").trim(), amount=Number(get("outstanding_amount")?.value||0);
    if(validate&&(!name||!(amount>0)))throw new Error("Every liability needs a name and an amount greater than zero.");
    return {name,liability_type:get("liability_type")?.value||"LOAN",outstanding_amount:amount,lender_or_payee:String(get("lender_or_payee")?.value||"").trim()||null,interest_rate:null,description:null};
  }).filter(x=>x.name||x.outstanding_amount>0);
}
function updateOpeningFinancialSummary(){
  const assets=collectOpeningAssets(false), liabilities=collectOpeningLiabilities(false);
  const totalAssets=openingNumber("openingCash")+openingNumber("openingBank")+openingNumber("openingInventory")+openingNumber("openingReceivables")+assets.reduce((a,x)=>a+Number(x.current_value||0),0);
  const totalLiabilities=liabilities.reduce((a,x)=>a+Number(x.outstanding_amount||0),0), equity=totalAssets-totalLiabilities, capital=openingNumber("openingCapital"), retained=equity-capital;
  auth$("openingTotalAssets")&&(auth$("openingTotalAssets").textContent=openingMoney(totalAssets));
  auth$("openingTotalLiabilities")&&(auth$("openingTotalLiabilities").textContent=openingMoney(totalLiabilities));
  auth$("openingOwnerEquity")&&(auth$("openingOwnerEquity").textContent=openingMoney(equity));
  auth$("openingCapitalSummary")&&(auth$("openingCapitalSummary").textContent=openingMoney(capital));
  if(auth$("openingRetainedSummary")){auth$("openingRetainedSummary").textContent=openingMoney(retained);auth$("openingRetainedSummary").classList.toggle("negative",retained<0)}
}
function initialiseOpeningFinancialSetup(){
  const dateInput=auth$("openingDate"); if(dateInput&&!dateInput.value)dateInput.value=new Date().toISOString().slice(0,10);
  ["openingCash","openingBank","openingInventory","openingReceivables","openingCapital"].forEach(id=>{const el=auth$(id);if(el&&!el.dataset.bound){el.dataset.bound="1";el.addEventListener("input",updateOpeningFinancialSummary)}});
  document.querySelectorAll('input[name="openingBusinessStage"]').forEach(r=>{if(!r.dataset.bound){r.dataset.bound="1";r.addEventListener("change",()=>{document.querySelectorAll(".opening-choice").forEach(x=>x.classList.toggle("selected",x.querySelector("input")?.checked));updateOpeningFinancialSummary()})}});
  const addAsset=auth$("addOpeningAsset"); if(addAsset&&!addAsset.dataset.bound){addAsset.dataset.bound="1";addAsset.addEventListener("click",()=>addOpeningAssetRow())}
  const addLiability=auth$("addOpeningLiability"); if(addLiability&&!addLiability.dataset.bound){addLiability.dataset.bound="1";addLiability.addEventListener("click",()=>addOpeningLiabilityRow())}
  const save=auth$("saveOpeningFinancialSetup"); if(save&&!save.dataset.bound){save.dataset.bound="1";save.addEventListener("click",saveOpeningFinancialSetup)}
  const skip=auth$("skipOpeningFinancialSetup"); if(skip&&!skip.dataset.bound){skip.dataset.bound="1";skip.addEventListener("click",skipOpeningFinancialSetup)}
  updateOpeningFinancialSummary();
}
async function saveOpeningFinancialSetup(){
  const btn=auth$("saveOpeningFinancialSetup"); clearAuthMessage();
  try{
    if(!pendingBusinessSetup?.session_token)throw new Error("The new business session is missing. Create or select the business again.");
    const payload={business_stage:document.querySelector('input[name="openingBusinessStage"]:checked')?.value||"EXISTING",opening_date:auth$("openingDate")?.value||new Date().toISOString().slice(0,10),cash_on_hand:openingNumber("openingCash"),bank_balance:openingNumber("openingBank"),inventory_value:openingNumber("openingInventory"),accounts_receivable:openingNumber("openingReceivables"),owner_capital:openingNumber("openingCapital"),assets:collectOpeningAssets(true),liabilities:collectOpeningLiabilities(true)};
    setBusy(btn,true,"Saving opening position…");
    const result=await rawRequest("/business/opening-financial-position",{method:"POST",token:pendingBusinessSetup.session_token,body:payload});
    sessionStorage.removeItem("smegrow_pending_business_setup");
    showAuthMessage(`Opening position saved. Assets ${openingMoney(result.total_assets)}, liabilities ${openingMoney(result.total_liabilities)}, equity ${openingMoney(result.calculated_owner_equity)}.`,"success");
    enterApplication(pendingBusinessSetup);
  }catch(e){showAuthMessage(e.message)}finally{setBusy(btn,false)}
}
function skipOpeningFinancialSetup(){if(!pendingBusinessSetup)return;sessionStorage.removeItem("smegrow_pending_business_setup");enterApplication(pendingBusinessSetup)}

function enterApplication(data) {
  const selected={
    session_token:data.session_token||temporarySession,
    business_name:data.business_name||"Business",
    role:data.role||""
  };
  SME.state.base="/api";
  localStorage.setItem(SME.STORE.base,SME.state.base);
  SME.setSession(selected);
  sessionStorage.removeItem("smegrow_temp_session");
  location.href="/dashboard";
}

function logoutTemporary() {
  temporarySession="";
  signupPlanSelection=null; signupPlans=[]; signupPlanStepSource="POST_BUSINESS";
  sessionStorage.removeItem("smegrow_temp_session");
  sessionStorage.removeItem("smegrow_signup_plan");
  sessionStorage.removeItem("smegrow_pending_subscription_business");
  pendingSignupContext=null; pendingSignupCheckout=null;
  showAuth("welcome",1);
}

function escapeAuth(v=""){
  return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));
}

document.addEventListener("DOMContentLoaded",()=>{
  const initialAuthView=document.querySelector(".auth-view.active")?.id||"welcome";
  document.body.dataset.authView=initialAuthView;
  setAuthMode(initialAuthView);
  updateAuthStageMeta(initialAuthView);
  document.querySelector(".auth-view.active")?.classList.add("auth-view-in");
  const saved=localStorage.getItem(SME.STORE.base);
  if(saved) auth$("baseUrl").value=saved.replace(/\/api$/,"");
  temporarySession=sessionStorage.getItem("smegrow_temp_session")||"";
  const createAnotherBusiness=new URLSearchParams(location.search).get("create-business")==="1";
  if(createAnotherBusiness && SME.state.token){
    // Business creation is allowed from an authenticated BUSINESS session.
    // Reuse the protected session token; no User/BusinessUser id is exposed.
    temporarySession=SME.state.token;
    showAuth("createBusiness",3);
    const back=auth$("backToStations");
    if(back)back.style.display="none";
    showAuthMessage("Create another business workspace. Your current account remains the authenticated owner.","success");
    return;
  }
  const resumeSubscription=sessionStorage.getItem("smegrow_pending_subscription_business");
  if(resumeSubscription){
    try{pendingSignupContext=JSON.parse(resumeSubscription)}catch{pendingSignupContext=null}
    if(pendingSignupContext?.session_token){
      openSignupPlanStep("POST_BUSINESS",{reset:false});
      return;
    }
  }
  const resumePending=sessionStorage.getItem("smegrow_pending_business_setup");
  if(resumePending){
    try{pendingBusinessSetup=JSON.parse(resumePending)}catch{pendingBusinessSetup=null}
    if(pendingBusinessSetup?.session_token){
      openOpeningFinancialGuide(pendingBusinessSetup,{name:pendingBusinessSetup.business_name});
      return;
    }
  }

  auth$("newPassword")?.addEventListener("input",()=>{
    const pw=auth$("newPassword").value,wrap=auth$("passwordStrength"),bar=wrap.querySelector("i"),label=wrap.querySelector("span");
    let score=0;
    if(pw.length>=8)score++; if(/[A-Z]/.test(pw)&&/[a-z]/.test(pw))score++; if(/\d/.test(pw))score++; if(/[^A-Za-z0-9]/.test(pw))score++;
    const pct=[0,25,50,75,100][score];bar.style.width=pct+"%";
    wrap.dataset.score=score;label.textContent=!pw?"Enter a password":["Very weak","Weak","Fair","Good","Strong"][score];
  });

  document.querySelectorAll("[data-auth-flow]").forEach(updateAuthQuestionProgress);
  document.querySelector(".auth-flow-card")?.addEventListener("keydown",e=>{
    if(e.key!=="Enter" || e.shiftKey || e.ctrlKey || e.metaKey || e.altKey)return;
    const target=e.target;
    if(!target?.matches?.("input,select"))return;
    const question=target.closest("[data-auth-question],.auth-single-question");
    const primary=question?.querySelector("button.primary:not([disabled])");
    if(primary){e.preventDefault();primary.click()}
  });
  focusAuthQuestion(document.querySelector(".auth-view.active"));

  if(SME.state.token){
    // Existing protected business session: verify it and resume the opening guide
    // for owners who have not completed their starting financial position yet.
    rawRequest("/security/session",{token:SME.state.token})
      .then(()=>maybeRunOpeningFinancialSetup({
        session_token:SME.state.token,
        business_name:SME.state.businessName,
        role:SME.state.role
      }))
      .catch(()=>SME.clearSession());
  }
});
