import React, { useEffect, useMemo, useState } from 'react'
import { api, dateOnly, dateTime, getToken, money, setToken } from './api.js'

const NAV = [
  ['overview','Overview','◫'], ['businesses','Businesses','▦'], ['accounts','Accounts','◎'],
  ['subscriptions','Subscriptions','◇'], ['tax','Tax Administration','%'], ['security','Security','⌾'],
  ['audit','Audit','≡'], ['ai','AI / ML Monitoring','✦'],
]

function Badge({children, tone=''}){ return <span className={`badge ${tone}`}>{children ?? '—'}</span> }
function Btn({children,kind='',...p}){ return <button className={`btn ${kind}`} {...p}>{children}</button> }
function Card({title,sub,children,className=''}){ return <section className={`card ${className}`}><div className="card-head"><div><h3>{title}</h3>{sub&&<p>{sub}</p>}</div></div>{children}</section> }
function Empty({text='No records found.'}){ return <div className="empty">{text}</div> }
function Loading(){ return <div className="loading"><span></span>Loading platform data…</div> }
function ErrorBox({error}){ return error ? <div className="error-box">{error}</div> : null }
function Status({value}){ const v=String(value||'UNKNOWN').toUpperCase(); const tone=['ACTIVE','COMPLETED','SUCCESS','PAID','APPROVED'].includes(v)?'good':['FAILED','SUSPENDED','CANCELLED','REJECTED'].includes(v)?'bad':['PENDING','DRAFT','CHANGED'].includes(v)?'warn':''; return <Badge tone={tone}>{v}</Badge> }

function Logo({className=''}){ return <span className={`logo-mark ${className}`}><img src="/assets/logo.png" alt="SMEGROW" /></span> }
function ThemeButton(){return <button className="icon-btn theme-cycle" data-action="theme" title="Change theme" onClick={()=>window.SMETheme?.cycleTheme?.()}>◐</button>}

function Login({onAuthenticated}){
  const [step,setStep]=useState('password'), [email,setEmail]=useState(''), [password,setPassword]=useState(''), [code,setCode]=useState(''), [challenge,setChallenge]=useState(null), [masked,setMasked]=useState(''), [busy,setBusy]=useState(false), [error,setError]=useState(''), [devOtp,setDevOtp]=useState('')
  useEffect(()=>{document.body.classList.add('auth-body');return()=>document.body.classList.remove('auth-body')},[])
  async function submitLogin(e){
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const d = await api('/system-admin/auth/login', {method:'POST', body:JSON.stringify({email:email.trim(), password})})
      const challengeId = Number(d?.challenge_id)
      if (!Number.isInteger(challengeId) || challengeId <= 0) throw new Error('The administrator verification challenge was not created correctly. Please sign in again.')
      setChallenge(challengeId)
      setMasked(d?.email || email.trim())
      setDevOtp(d?.development_otp || '')
      setCode('')
      setStep('otp')
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  async function submitOtp(e){
    e.preventDefault()
    if (!Number.isInteger(Number(challenge)) || Number(challenge) <= 0) {
      setError('Your verification session is missing. Go back and sign in again.')
      return
    }
    const cleanCode = String(code || '').replace(/\D/g, '').slice(0, 6)
    if (cleanCode.length !== 6) {
      setError('Enter the complete 6-digit verification code.')
      return
    }
    setBusy(true); setError('')
    try {
      const d = await api('/system-admin/auth/verify-otp', {method:'POST', body:JSON.stringify({challenge_id:Number(challenge), code:cleanCode})})
      if (!d?.session_token) throw new Error('Verification succeeded but no administrator session was returned. Please sign in again.')
      setToken(d.session_token)
      // Confirm the new token before switching the React application into admin mode.
      // This prevents a silent/no-op state when a token cannot be used by the middleware.
      const admin = await api('/system-admin/auth/me')
      onAuthenticated(admin)
    } catch (e) {
      setToken('')
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return <div className="auth-shell admin-auth-shell">
    <section className="auth-hero admin-auth-hero">
      <div className="auth-hero-top">
        <div className="brand auth-brand"><Logo/><div><strong>SMEGROW</strong><small>System Administration</small></div></div>
        <ThemeButton/>
      </div>
      <div className="auth-hero-copy">
        <span className="hero-badge"><span></span>Protected platform operations</span>
        <h1>Control the platform.<br/><em>Respect every business.</em></h1>
        <p>Manage SMEGROW subscriptions, platform security, tax configuration and operational health without opening the private contents of SME workspaces.</p>
        <div className="auth-feature-grid">
          <div className="auth-feature"><span>01</span><div><b>Platform Security</b><small>Dedicated admin session with password and OTP.</small></div></div>
          <div className="auth-feature"><span>02</span><div><b>Privacy Boundary</b><small>No customer, payroll, sales or journal records.</small></div></div>
          <div className="auth-feature"><span>03</span><div><b>Audited Control</b><small>Administrative changes remain traceable.</small></div></div>
        </div>
      </div>
      <div className="auth-hero-footer"><span>SMEGROW Platform Control</span><span>Administrator access only</span></div>
    </section>
    <section className="auth-area">
      <div className="auth-card admin-auth-card auth-rise">
        <div className="auth-card-head"><div className="brand"><Logo/><div><b>SMEGROW</b><strong>System Administrator</strong></div></div><div className="auth-mobile-theme"><ThemeButton/></div></div>
        <div className="auth-progress"><span className="auth-progress-bar active"></span><span className={`auth-progress-bar ${step==='otp'?'active':''}`}></span></div>
        {step==='password'?<form onSubmit={submitLogin} className="auth-view active auth-view-in">
          <div className="eyebrow">SECURE SIGN IN</div><h2>Administrator access</h2><p className="auth-subtitle">Use your dedicated system administrator credentials. Normal business sessions cannot enter this portal.</p>
          <label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required autoFocus /></label>
          <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength="8" /></label>
          <ErrorBox error={error}/><button type="submit" className="primary full" disabled={busy}>{busy?'Checking…':'Continue to verification'}</button>
        </form>:<form onSubmit={submitOtp} className="auth-view active auth-view-in">
          <button type="button" className="text-link" onClick={()=>setStep('password')}>← Back to password</button>
          <div className="eyebrow">SECOND FACTOR</div><h2>Verify your identity</h2><p className="auth-subtitle">Enter the six-digit code sent to <strong>{masked}</strong>.</p>
          {devOtp&&<div className="note dev-otp">Development OTP: <strong>{devOtp}</strong></div>}
          <label>Verification code<input className="otp-input" inputMode="numeric" maxLength="6" value={code} onChange={e=>setCode(e.target.value.replace(/\D/g,''))} required autoFocus /></label>
          <ErrorBox error={error}/><button type="submit" className="primary full" disabled={busy||code.length!==6}>{busy?'Verifying administrator…':'Enter administration'}</button>
        </form>}
        <div className="auth-security-note"><span>●</span><p>This portal intentionally excludes customer records, sales, payroll, accounting journals, private business documents and other SME operational data.</p></div>
      </div>
    </section>
  </div>
}

function Shell({admin,onLogout}){
  const [page,setPage]=useState(()=>location.hash.replace('#/','')||'overview')
  const [menuOpen,setMenuOpen]=useState(false)
  useEffect(()=>{
    document.body.classList.remove('auth-body')
    document.body.classList.add('system-admin-body')
    const f=()=>{setPage(location.hash.replace('#/','')||'overview');setMenuOpen(false)}
    addEventListener('hashchange',f)
    return()=>{removeEventListener('hashchange',f);document.body.classList.remove('system-admin-body')}
  },[])
  useEffect(()=>{
    const active=document.querySelector('.admin-nav button.active')
    active?.scrollIntoView?.({block:'nearest'})
  },[page])
  function go(key){location.hash=`#/${key}`;setMenuOpen(false)}
  const title=page.startsWith('plan-editor/')?(page==='plan-editor/new'?'Create Subscription Plan':'Edit Subscription Plan'):(NAV.find(x=>x[0]===page)?.[1]||'Overview')
  return <div className="app-shell admin-app-shell">
    <aside className={`sidebar admin-sidebar ${menuOpen?'open':''}`} aria-label="System administration navigation">
      <div className="admin-sidebar-head">
        <div className="brand admin-brand"><Logo/><div><strong>SMEGROW</strong><small>System Administration</small></div></div>
        <div className="business-chip admin-control-chip"><b>Platform Control</b><small>Privacy-restricted administrator</small></div>
      </div>
      <nav className="nav admin-nav">
        <div className="nav-group">Platform</div>
        {NAV.slice(0,3).map(([k,l,i])=><button key={k} className={page===k?'active':''} onClick={()=>go(k)}><b className="ico">{i}</b><span>{l}</span></button>)}
        <div className="nav-group">Governance</div>
        {NAV.slice(3,6).map(([k,l,i])=><button key={k} className={page===k?'active':''} onClick={()=>go(k)}><b className="ico">{i}</b><span>{l}</span></button>)}
        <div className="nav-group">Operations</div>
        {NAV.slice(6).map(([k,l,i])=><button key={k} className={page===k?'active':''} onClick={()=>go(k)}><b className="ico">{i}</b><span>{l}</span></button>)}
      </nav>
      <div className="side-foot admin-side-foot">
        <div className="privacy-lock"><b>Privacy boundary</b><span>Private SME operational records are not available to this portal.</span></div>
        <button className="side-link danger-text" onClick={onLogout}>↪ Sign out</button>
      </div>
    </aside>
    {menuOpen&&<button className="admin-nav-backdrop" aria-label="Close navigation" onClick={()=>setMenuOpen(false)}></button>}
    <main className="main admin-main">
      <header className="topbar admin-topbar">
        <div className="top-left"><button className="icon-btn admin-menu-btn" aria-label="Open navigation" aria-expanded={menuOpen} onClick={()=>setMenuOpen(x=>!x)}>☰</button><div><div className="eyebrow">PLATFORM CONTROL</div><h1>{title}</h1></div></div>
        <div className="top-actions"><span className="pill ok"><i></i>Secure admin session</span><ThemeButton/><div className="profile admin-profile"><span>{admin?.name||'Administrator'}</span><small>System Administrator</small></div></div>
      </header>
      <div className="content admin-content"><div className="page-head admin-page-head"><div><h2>{title}</h2><p>{page==='overview'?'Monitor SMEGROW platform health, subscriptions and security without accessing private business data.':'Platform-level administration with enforced privacy boundaries.'}</p></div></div><Page page={page}/></div>
    </main>
  </div>
}

function Page({page}){ if(page.startsWith('plan-editor/')) return <PlanEditor route={page}/>; switch(page){case'businesses':return <Businesses/>;case'accounts':return <Accounts/>;case'subscriptions':return <Subscriptions/>;case'tax':return <Taxes/>;case'security':return <Security/>;case'audit':return <Audit/>;case'ai':return <AI/>;default:return <Overview/>} }

function useLoad(path,deps=[]){const[data,setData]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(true),[tick,setTick]=useState(0);useEffect(()=>{let ok=true;setLoading(true);api(path).then(x=>ok&&setData(x)).catch(e=>ok&&setError(e.message)).finally(()=>ok&&setLoading(false));return()=>{ok=false}},[path,tick,...deps]);return{data,error,loading,reload:()=>setTick(x=>x+1)}}

function Overview(){const{data,error,loading}=useLoad('/system-admin/dashboard');if(loading)return<Loading/>;if(error)return<ErrorBox error={error}/>;const m=data?.metrics||{};return <><div className="metric-grid"><Metric label="Businesses" value={m.businesses?.total} note={`${m.businesses?.active||0} active`} icon="▦"/><Metric label="Accounts" value={m.accounts?.total} note={`${m.accounts?.active||0} active`} icon="◎"/><Metric label="Active subscriptions" value={m.subscriptions?.active} note={`${m.subscriptions?.failed_payments||0} failed payments`} icon="◇"/><Metric label="Active sessions" value={m.security?.active_sessions} note={`${m.security?.failed_logins_24h||0} failed logins / 24h`} icon="⌾"/></div><div className="two-col"><Card title="Subscription distribution" sub="Active businesses by platform plan"><div className="bars">{(data.subscription_distribution||[]).map(x=><div className="bar-row" key={x.plan}><span>{x.plan}</span><div><i style={{width:`${Math.max(8,Math.min(100,x.count*8))}%`}}></i></div><b>{x.count}</b></div>)}</div></Card><Card title="Recent platform events" sub="Operational metadata only"><div className="timeline">{(data.recent_events||[]).map(x=><div key={x.id}><i></i><div><strong>{x.action.replaceAll('_',' ')}</strong><span>{x.description||'Platform event'}</span><small>{dateTime(x.created_at)}</small></div><Status value={x.status}/></div>)}</div></Card></div></>}
function Metric({label,value,note,icon}){return <div className="metric"><span>{icon}</span><div><small>{label}</small><strong>{value??0}</strong><p>{note}</p></div></div>}

function Businesses(){const[q,setQ]=useState(''),[status,setStatus]=useState(''),[error,setError]=useState(''),[tick,setTick]=useState(0);const path=`/system-admin/businesses?q=${encodeURIComponent(q)}${status?`&status=${status}`:''}`;const{data,loading,reload}=useLoad(path,[tick]);async function change(b){const next=b.status==='ACTIVE'?'SUSPENDED':'ACTIVE';if(!confirm(`${next==='SUSPENDED'?'Suspend':'Reactivate'} ${b.name}?`))return;try{await api(`/system-admin/businesses/${b.business_id}/status`,{method:'PATCH',body:JSON.stringify({status:next,reason:'System administrator action'})});reload()}catch(e){setError(e.message)}}return <Card title="Business registry" sub="Platform status, subscription and aggregate membership only"><Toolbar q={q} setQ={setQ} status={status} setStatus={setStatus}/><ErrorBox error={error}/>{loading?<Loading/>:<Table headers={['Business','Industry','Members','Plan','Billing','Payment','Status','Created','']} rows={(data||[]).map(b=>[<div><strong>{b.name}</strong><small>Business #{b.business_id}</small></div>,b.industry||'—',b.member_count,b.plan,b.billing_cycle||'—',<Status value={b.payment_status}/>,<Status value={b.status}/>,dateOnly(String(b.created_at).slice(0,10)),<Btn kind="small ghost" onClick={()=>change(b)}>{b.status==='ACTIVE'?'Suspend':'Reactivate'}</Btn>])}/>}</Card>}
function Toolbar({q,setQ,status,setStatus}){return <div className="toolbar"><input placeholder="Search by name or ID" value={q} onChange={e=>setQ(e.target.value)}/><select value={status} onChange={e=>setStatus(e.target.value)}><option value="">All statuses</option><option>ACTIVE</option><option>SUSPENDED</option></select></div>}

function Accounts(){const[q,setQ]=useState(''),[status,setStatus]=useState(''),[error,setError]=useState('');const{data,loading,reload}=useLoad(`/system-admin/accounts?q=${encodeURIComponent(q)}${status?`&status=${status}`:''}`,[q,status]);async function act(u,a){if(!confirm(`${a.replace('-',' ')} ${u.identity}?`))return;try{await api(`/system-admin/accounts/${u.account_id}/${a}`,{method:'POST',body:JSON.stringify({reason:'System administrator security action'})});reload()}catch(e){setError(e.message)}}return <Card title="Account security" sub="Privacy-limited identities. Personal profile fields are intentionally unavailable."><Toolbar q={q} setQ={setQ} status={status} setStatus={setStatus}/><ErrorBox error={error}/>{loading?<Loading/>:<Table headers={['Account','Masked email','Businesses','Sessions','Failed logins','Last seen','Status','Security actions']} rows={(data||[]).map(u=>[<div><strong>{u.identity}</strong><small>Created {dateOnly(String(u.created_at).slice(0,10))}</small></div>,u.email,u.business_count,u.active_sessions,u.failed_login_attempts,dateTime(u.last_seen),<Status value={u.locked_until?'LOCKED':u.status}/>,<div className="actions"><Btn kind="tiny ghost" onClick={()=>act(u,u.locked_until?'unlock':'lock')}>{u.locked_until?'Unlock':'Lock'}</Btn><Btn kind="tiny ghost" onClick={()=>act(u,'revoke-sessions')}>Revoke sessions</Btn><Btn kind="tiny danger" onClick={()=>act(u,u.status==='ACTIVE'?'suspend':'reactivate')}>{u.status==='ACTIVE'?'Suspend':'Reactivate'}</Btn></div>])}/>}</Card>}

function Subscriptions(){const[tab,setTab]=useState('plans');return <><div className="tabs"><button className={tab==='plans'?'active':''} onClick={()=>setTab('plans')}>Plans</button><button className={tab==='features'?'active':''} onClick={()=>setTab('features')}>Plan features</button><button className={tab==='subs'?'active':''} onClick={()=>setTab('subs')}>Business subscriptions</button><button className={tab==='billing'?'active':''} onClick={()=>setTab('billing')}>Billing</button></div>{tab==='plans'?<Plans/>:tab==='features'?<CatalogManager kinds={['FEATURE','AI']} defaultKind="FEATURE" title="Plan feature catalog" sub="Reusable feature and AI tags are the only catalog entries used to build subscription plan feature JSON."/>:tab==='subs'?<SubscriptionList/>:<Billing/>}</>}
function Plans(){const{data,loading}=useLoad('/system-admin/subscription-plans');if(loading)return<Loading/>;return <Card title="Subscription plans" sub="Open a plan in the full workspace to edit pricing, limits, feature tags and AI entitlements."><div className="card-actions-top"><Btn onClick={()=>{location.hash='#/plan-editor/new'}}>+ Add plan</Btn></div><div className="plan-grid">{(data||[]).map(p=><div className={`plan ${p.is_active?'':'disabled'}`} key={p.plan_id}><div className="plan-top"><div><small>PLAN #{p.plan_id}</small><h3>{p.plan_name}</h3></div><Status value={p.is_active?'ACTIVE':'INACTIVE'}/></div><p>{p.plan_description||'No description'}</p><div className="price"><strong>{money(p.planpricing?.monthly_lkr||0)}</strong><span>/ month</span></div><div className="plan-meta"><span>{p.active_subscriptions} active businesses</span><span>Annual {money(p.planpricing?.annual_lkr||0)}</span></div><Btn kind="ghost" onClick={()=>{location.hash=`#/plan-editor/${p.plan_id}`}}>Open plan editor</Btn></div>)}</div></Card>}
function jsonObject(raw){try{const x=JSON.parse(raw||'{}');return x&&typeof x==='object'&&!Array.isArray(x)?x:{}}catch{return {}}}
function PlanEditor({route}){
  const rawId=route.split('/')[1]
  const isNew=rawId==='new'
  const planId=isNew?null:Number(rawId)
  const{data:plans,loading:plansLoading}=useLoad('/system-admin/subscription-plans')
  const{data:catalog,loading:catalogLoading}=useLoad('/system-admin/configuration/catalog')
  const plan=isNew?{planfeatures:{},planpricing:{},is_active:true}:(plans||[]).find(x=>Number(x.plan_id)===planId)
  if(plansLoading||catalogLoading)return <Loading/>
  if(!plan)return <ErrorBox error="Subscription plan was not found."/>
  return <PlanEditorForm key={isNew?'new':plan.plan_id} plan={plan} catalog={catalog} isNew={isNew}/>
}
function PlanEditorForm({plan,catalog,isNew}){
  const[name,setName]=useState(plan.plan_name||''),[desc,setDesc]=useState(plan.plan_description||''),[monthly,setMonthly]=useState(plan.planpricing?.monthly_lkr||0),[annual,setAnnual]=useState(plan.planpricing?.annual_lkr||0),[active,setActive]=useState(plan.is_active!==false),[features,setFeatures]=useState(JSON.stringify(plan.planfeatures||{},null,2)),[error,setError]=useState(''),[saving,setSaving]=useState(false),[featureSearch,setFeatureSearch]=useState('')
  const featureObj=useMemo(()=>jsonObject(features),[features])
  const featureTags=(catalog?.feature_tags||[]).filter(x=>x.active!==false&&(!featureSearch||`${x.key} ${x.label} ${x.category||''}`.toLowerCase().includes(featureSearch.toLowerCase())))
  const aiTags=(catalog?.ai_tags||[]).filter(x=>x.active!==false&&(!featureSearch||`${x.key} ${x.label} ${x.category||''}`.toLowerCase().includes(featureSearch.toLowerCase())))
  const categories=[...new Set(featureTags.map(x=>x.category||'Other'))]
  function updateFeature(key,value){const next={...featureObj,[key]:value};setFeatures(JSON.stringify(next,null,2))}
  function toggleList(field,key){const current=Array.isArray(featureObj[field])?featureObj[field]:[];const next=current.includes(key)?current.filter(x=>x!==key):[...current,key];updateFeature(field,next)}
  async function save(){setSaving(true);setError('');try{const f=JSON.parse(features||'{}');if(!name.trim())throw new Error('Plan name is required.');const body={plan_name:name.trim(),plan_description:desc.trim()||null,planfeatures:f,planpricing:{...(plan.planpricing||{}),currency:'LKR',monthly_lkr:Number(monthly||0),annual_lkr:Number(annual||0)},is_active:active};await api(isNew?'/system-admin/subscription-plans':`/system-admin/subscription-plans/${plan.plan_id}`,{method:isNew?'POST':'PATCH',body:JSON.stringify(body)});location.hash='#/subscriptions'}catch(e){setError(e.message)}finally{setSaving(false)}}
  const selectedFeatureCount=featureTags.filter(t=>t.value_type==='boolean'&&featureObj[t.key]===true).length
  const modelCount=Array.isArray(featureObj.ai_models)?featureObj.ai_models.length:0
  const insightCount=Array.isArray(featureObj.ai_insights)?featureObj.ai_insights.length:0
  return <div className="plan-editor-page">
    <div className="editor-toolbar"><div><button className="text-link" onClick={()=>{location.hash='#/subscriptions'}}>← Back to subscriptions</button><h2>{isNew?'Create subscription plan':`Edit ${plan.plan_name}`}</h2><p>Configure plan identity, pricing, limits and entitlements from the reusable platform feature catalog.</p></div><div className="editor-toolbar-actions"><Btn kind="ghost" onClick={()=>{location.hash='#/subscriptions'}}>Cancel</Btn><Btn onClick={save} disabled={saving}>{saving?'Saving…':'Save plan'}</Btn></div></div>
    <div className="editor-summary-grid"><div><small>Status</small><Status value={active?'ACTIVE':'INACTIVE'}/></div><div><small>Enabled features</small><strong>{selectedFeatureCount}</strong></div><div><small>AI models</small><strong>{modelCount}</strong></div><div><small>AI insights</small><strong>{insightCount}</strong></div></div>
    <div className="plan-editor-grid">
      <div className="plan-editor-main">
        <Card title="Plan information" sub="Public identity and pricing shown to businesses during plan selection."><div className="form-grid"><label>Plan name<input value={name} onChange={e=>setName(e.target.value)}/></label><label>Status<select value={active?'ACTIVE':'INACTIVE'} onChange={e=>setActive(e.target.value==='ACTIVE')}><option>ACTIVE</option><option>INACTIVE</option></select></label><label className="wide">Description<textarea rows="4" value={desc} onChange={e=>setDesc(e.target.value)}/></label><label>Monthly LKR<input type="number" min="0" value={monthly} onChange={e=>setMonthly(e.target.value)}/></label><label>Annual LKR<input type="number" min="0" value={annual} onChange={e=>setAnnual(e.target.value)}/></label></div></Card>
        <Card title="Plan features" sub="These tags write directly into subscription_plans.planfeatures JSON. Unknown historical keys are preserved."><div className="feature-editor-head"><input placeholder="Find plan feature" value={featureSearch} onChange={e=>setFeatureSearch(e.target.value)}/><span className="badge">Managed in Subscriptions → Plan features</span></div><div className="tag-groups">{categories.map(category=>{const rows=featureTags.filter(x=>(x.category||'Other')===category);return <div className="tag-group feature-category" key={category}><b>{category}</b><div className="tag-cloud">{rows.map(t=>(t.value_type||'boolean')==='boolean'?<button type="button" key={t.key} className={`config-tag ${featureObj[t.key]===true?'selected':''}`} onClick={()=>updateFeature(t.key,featureObj[t.key]!==true)}>{t.label}<small>{t.key}</small></button>:<label className="tag-value" key={t.key}><span>{t.label}<small>{t.key}</small></span><input type={t.value_type==='number'?'number':'text'} value={featureObj[t.key]??t.default??''} onChange={e=>updateFeature(t.key,t.value_type==='number'?Number(e.target.value):e.target.value)}/></label>)}</div></div>})}</div></Card>
        <Card title="AI entitlements" sub="AI tags are maintained in the Plan Features catalog and assigned here only when a plan should expose them."><div className="tag-group"><b>AI models</b><div className="tag-cloud">{aiTags.filter(x=>x.group==='MODEL').map(t=><button type="button" key={t.key} className={`config-tag ${Array.isArray(featureObj.ai_models)&&featureObj.ai_models.includes(t.key)?'selected':''}`} onClick={()=>toggleList('ai_models',t.key)}>{t.label}<small>{t.key}</small></button>)}</div></div><div className="tag-group"><b>AI insights</b><div className="tag-cloud">{aiTags.filter(x=>x.group==='INSIGHT').map(t=><button type="button" key={t.key} className={`config-tag ${Array.isArray(featureObj.ai_insights)&&featureObj.ai_insights.includes(t.key)?'selected':''}`} onClick={()=>toggleList('ai_insights',t.key)}>{t.label}<small>{t.key}</small></button>)}</div></div></Card>
        <details className="advanced-json editor-json"><summary>Advanced planfeatures JSON</summary><div className="callout">Use this only for compatibility or fields not yet represented by a tag. Existing unknown keys are preserved when visual tags are changed.</div><textarea rows="16" className="code" value={features} onChange={e=>setFeatures(e.target.value)}/></details>
        <ErrorBox error={error}/>
      </div>
      <aside className="plan-editor-side"><Card title="Plan preview" sub="Current business-facing configuration"><div className={`plan preview-plan ${active?'':'disabled'}`}><div className="plan-top"><div><small>{isNew?'NEW PLAN':`PLAN #${plan.plan_id}`}</small><h3>{name||'Untitled plan'}</h3></div><Status value={active?'ACTIVE':'INACTIVE'}/></div><p>{desc||'Add a short plan description.'}</p><div className="price"><strong>{money(Number(monthly||0))}</strong><span>/ month</span></div><div className="preview-list"><span>Annual <b>{money(Number(annual||0))}</b></span><span>Features <b>{selectedFeatureCount}</b></span><span>AI models <b>{modelCount}</b></span><span>AI insights <b>{insightCount}</b></span></div></div></Card><Card title="Security boundary" sub="Plan features control entitlement, not administrator authorization."><p className="muted-copy">Role profiles and permission tags are maintained under <b>Security → Roles & Permissions</b>. Subscription plans cannot grant SYSTEM_ADMIN access or change OWNER/PARTNER/EMPLOYEE security semantics.</p></Card></aside>
    </div>
    <div className="editor-sticky-actions"><Btn kind="ghost" onClick={()=>{location.hash='#/subscriptions'}}>Cancel</Btn><Btn onClick={save} disabled={saving}>{saving?'Saving…':'Save plan'}</Btn></div>
  </div>
}
function SubscriptionList(){const{data,loading,reload}=useLoad('/system-admin/subscriptions');const[error,setError]=useState('');async function cancel(s){if(!confirm(`Emergency-cancel ${s.plan} for ${s.business_name}? This ends platform access immediately.`))return;try{await api(`/system-admin/subscriptions/${s.subscription_id}/cancel`,{method:'POST',body:JSON.stringify({reason:'Cancelled by system administrator'})});reload()}catch(e){setError(e.message)}}return <Card title="Business subscriptions" sub="No business sales or financial accounts are exposed. Emergency cancellation is audited."><ErrorBox error={error}/>{loading?<Loading/>:<Table headers={['Business','Plan','Cycle','Payment','Next billing','Auto renew','Status','']} rows={(data||[]).map(s=>[<div><strong>{s.business_name}</strong><small>Business #{s.business_id}</small></div>,s.plan,s.billing_cycle,<Status value={s.payment_status}/>,dateOnly(s.next_billing_date),s.auto_renew?'On':'Off',<Status value={s.status}/>,s.status==='ACTIVE'?<Btn kind="tiny danger" onClick={()=>cancel(s)}>Cancel</Btn>:'—'])}/>}</Card>}
function Billing(){const{data,loading}=useLoad('/system-admin/billing');return <Card title="Subscription billing" sub="Receipt and payment status only; no full card credentials.">{loading?<Loading/>:<Table headers={['Date','Business','Plan','Amount','Method','Receipt','Status']} rows={(data||[]).map(x=>[dateOnly(x.date),x.business_name,x.plan||'—',money(x.amount),x.method,x.receipt||'—',<Status value={x.status}/>])}/>}</Card>}


function CatalogManager({kinds,defaultKind,title,sub}){
  const{data,loading,error,reload}=useLoad('/system-admin/configuration/catalog')
  const[tab,setTab]=useState(defaultKind||kinds[0]),[query,setQuery]=useState(''),[edit,setEdit]=useState(null)
  if(loading)return <Loading/>
  if(error)return <ErrorBox error={error}/>
  const map={FEATURE:'feature_tags',ROLE_PROFILE:'role_profiles',PERMISSION:'permission_tags',AI:'ai_tags',ROLE:'role_tags'}
  const labels={FEATURE:'Feature tags',AI:'AI tags',ROLE_PROFILE:'Role profiles',PERMISSION:'Permission tags',ROLE:'Core roles'}
  const rows=(data?.[map[tab]]||[]).filter(x=>!query||`${x.key} ${x.label} ${x.category||''}`.toLowerCase().includes(query.toLowerCase()))
  async function remove(item){if(item.locked||!confirm(`Delete ${item.label||item.key}? Existing JSON values will be preserved.`))return;try{await api(`/system-admin/configuration/tags/${tab}/${encodeURIComponent(item.key)}`,{method:'DELETE'});reload()}catch(e){alert(e.message)}}
  return <>
    {kinds.length>1&&<div className="tabs config-tabs">{kinds.map(k=><button key={k} className={tab===k?'active':''} onClick={()=>setTab(k)}>{labels[k]}</button>)}</div>}
    <Card title={title||'Platform configuration'} sub={sub||'Reusable platform configuration tags.'}>
      <div className="config-toolbar"><input placeholder="Find by key, label or category" value={query} onChange={e=>setQuery(e.target.value)}/>{tab!=='ROLE'&&<Btn onClick={()=>setEdit({kind:tab,item:null})}>+ Create {tab==='ROLE_PROFILE'?'role profile':'tag'}</Btn>}</div>
      <div className="catalog-note"><b>Catalog version {data?.version||1}</b><span>{tab==='FEATURE'||tab==='AI'?'These entries are consumed by subscription planfeatures JSON.':'Authorization tags are managed here and cannot grant SYSTEM_ADMIN access.'}</span></div>
      <div className="catalog-grid">{rows.map(item=><div className={`catalog-card ${item.active===false?'disabled':''}`} key={`${tab}-${item.key}`}><div className="catalog-card-top"><div><small>{item.category||tab.replace('_',' ')}</small><h3>{item.label||item.key}</h3></div><Status value={item.active===false?'INACTIVE':'ACTIVE'}/></div><code>{item.key}</code><p>{item.description||'Reusable platform configuration tag.'}</p>{tab==='ROLE_PROFILE'&&<><div className="profile-role"><Badge>{item.role}</Badge><span>{(item.permissions||[]).length} permissions</span></div><div className="mini-tags">{(item.permissions||[]).slice(0,6).map(p=><span key={p}>{p}</span>)}{(item.permissions||[]).length>6&&<span>+{item.permissions.length-6}</span>}</div></>}{tab==='PERMISSION'&&<div className="mini-tags">{(item.roles||[]).map(r=><span key={r}>{r}</span>)}</div>}{tab==='AI'&&<Badge>{item.group}</Badge>}{tab==='FEATURE'&&<Badge>{item.value_type||'boolean'}</Badge>}<div className="catalog-actions"><Btn kind="tiny ghost" onClick={()=>setEdit({kind:tab,item})}>Edit</Btn>{!item.locked&&<Btn kind="tiny danger" onClick={()=>remove(item)}>Delete</Btn>}{item.locked&&<Badge>PROTECTED</Badge>}</div></div>)}</div>
      {!rows.length&&<Empty text="No matching configuration entries."/>}
      {edit&&<TagModal kind={edit.kind} item={edit.item} catalog={data} close={()=>setEdit(null)} done={()=>{setEdit(null);reload()}}/>}
    </Card>
  </>
}

function TagModal({kind,item,catalog,close,done}){
  const isNew=!item
  const[key,setKey]=useState(item?.key||''),[label,setLabel]=useState(item?.label||''),[category,setCategory]=useState(item?.category||''),[description,setDescription]=useState(item?.description||''),[active,setActive]=useState(item?.active!==false),[valueType,setValueType]=useState(item?.value_type||'boolean'),[defaultValue,setDefaultValue]=useState(item?.default??''),[group,setGroup]=useState(item?.group||'MODEL'),[role,setRole]=useState(item?.role||'EMPLOYEE'),[roles,setRoles]=useState(item?.roles||[]),[permissions,setPermissions]=useState(item?.permissions||[]),[error,setError]=useState(''),[search,setSearch]=useState('')
  const permissionTags=(catalog?.permission_tags||[]).filter(x=>x.active!==false&&(!search||`${x.key} ${x.label} ${x.category}`.toLowerCase().includes(search.toLowerCase())))
  function toggle(arr,setter,value){setter(arr.includes(value)?arr.filter(x=>x!==value):[...arr,value])}
  async function save(){try{let def=defaultValue;if(kind==='FEATURE'&&valueType==='boolean')def=defaultValue===true||defaultValue==='true';if(kind==='FEATURE'&&valueType==='number')def=Number(defaultValue||0);const body={key,label:label||key,category:category||null,description:description||null,active,value_type:kind==='FEATURE'?valueType:null,default:kind==='FEATURE'?def:null,group:kind==='AI'?group:null,roles:kind==='PERMISSION'?roles:[],role:kind==='ROLE_PROFILE'?role:null,permissions:kind==='ROLE_PROFILE'?permissions:[]};await api(isNew?`/system-admin/configuration/tags/${kind}`:`/system-admin/configuration/tags/${kind}/${encodeURIComponent(item.key)}`,{method:isNew?'POST':'PATCH',body:JSON.stringify(body)});done()}catch(e){setError(e.message)}}
  return <Modal title={`${isNew?'Create':'Edit'} ${kind.replace('_',' ').toLowerCase()}`} close={close}><div className="form-grid"><label>Key<input value={key} disabled={item?.locked} onChange={e=>setKey(e.target.value)}/></label><label>Label<input value={label} onChange={e=>setLabel(e.target.value)}/></label><label>Category<input value={category} onChange={e=>setCategory(e.target.value)}/></label><label>Status<select value={active?'ACTIVE':'INACTIVE'} onChange={e=>setActive(e.target.value==='ACTIVE')}><option>ACTIVE</option><option>INACTIVE</option></select></label><label className="wide">Description<textarea value={description} onChange={e=>setDescription(e.target.value)}/></label>{kind==='FEATURE'&&<><label>Value type<select value={valueType} onChange={e=>setValueType(e.target.value)}><option value="boolean">Boolean</option><option value="number">Number</option><option value="text">Text</option></select></label><label>Default value<input value={String(defaultValue)} onChange={e=>setDefaultValue(e.target.value)}/></label></>}{kind==='AI'&&<label>AI group<select value={group} onChange={e=>setGroup(e.target.value)}><option>MODEL</option><option>INSIGHT</option></select></label>}{kind==='PERMISSION'&&<div className="wide"><b>Assignable to</b><div className="tag-cloud"><button type="button" className={`config-tag ${roles.includes('EMPLOYEE')?'selected':''}`} onClick={()=>toggle(roles,setRoles,'EMPLOYEE')}>Employee</button><button type="button" className={`config-tag ${roles.includes('PARTNER')?'selected':''}`} onClick={()=>toggle(roles,setRoles,'PARTNER')}>Partner</button></div></div>}{kind==='ROLE_PROFILE'&&<><label>Role<select value={role} onChange={e=>setRole(e.target.value)}><option>EMPLOYEE</option><option>PARTNER</option></select></label><div className="wide permission-picker"><div className="picker-head"><b>Permissions</b><input placeholder="Find permission tag" value={search} onChange={e=>setSearch(e.target.value)}/></div><div className="tag-cloud scroll-tags">{permissionTags.filter(p=>!(p.roles||[]).length||(p.roles||[]).includes(role)).map(p=><button type="button" key={p.key} className={`config-tag ${permissions.includes(p.key)?'selected':''}`} onClick={()=>toggle(permissions,setPermissions,p.key)}>{p.label}<small>{p.key}</small></button>)}</div><small>{permissions.length} permission tags selected</small></div></>}</div><ErrorBox error={error}/><div className="modal-actions"><Btn kind="ghost" onClick={close}>Cancel</Btn><Btn onClick={save}>Save configuration</Btn></div></Modal>
}

function Taxes(){const[tab,setTab]=useState('taxes');return <><div className="tabs"><button className={tab==='taxes'?'active':''} onClick={()=>setTab('taxes')}>Tax master</button><button className={tab==='candidates'?'active':''} onClick={()=>setTab('candidates')}>Update candidates</button></div>{tab==='taxes'?<TaxMaster/>:<TaxCandidates/>}</>}
function TaxMaster(){const{data,loading,reload}=useLoad('/system-admin/taxes');const[selected,setSelected]=useState(null),[adding,setAdding]=useState(false);return <Card title="Tax master" sub="Rates are versioned. Publishing a new rate never overwrites historical periods."><div className="card-actions-top"><Btn onClick={()=>setAdding(true)}>+ Add tax definition</Btn></div>{loading?<Loading/>:<Table headers={['Code','Tax','Type','Current rate','Effective from','Status','']} rows={(data||[]).map(t=>[<strong>{t.tax_code}</strong>,t.tax_name,t.tax_type,t.current_rate!=null?`${t.current_rate}%`:'—',dateOnly(t.effective_from),<Status value={t.is_active?'ACTIVE':'INACTIVE'}/>,<Btn kind="small ghost" onClick={()=>setSelected(t)}>Publish new rate</Btn>])}/>} {selected&&<RateModal tax={selected} close={()=>setSelected(null)} done={()=>{setSelected(null);reload()}}/>}{adding&&<TaxModal close={()=>setAdding(false)} done={()=>{setAdding(false);reload()}}/>}</Card>}
function TaxModal({close,done}){const[name,setName]=useState(''),[code,setCode]=useState(''),[type,setType]=useState('VAT'),[desc,setDesc]=useState(''),[applies,setApplies]=useState(''),[error,setError]=useState('');async function save(){try{await api('/system-admin/taxes',{method:'POST',body:JSON.stringify({tax_name:name,tax_code:code,tax_type:type,description:desc||null,applicable_to:applies||null})});done()}catch(e){setError(e.message)}}return <Modal title="Add tax definition" close={close}><div className="form-grid"><label>Tax name<input value={name} onChange={e=>setName(e.target.value)}/></label><label>Tax code<input value={code} onChange={e=>setCode(e.target.value.toUpperCase())}/></label><label>Tax type<input value={type} onChange={e=>setType(e.target.value)}/></label><label>Applicable to<input value={applies} onChange={e=>setApplies(e.target.value)}/></label><label className="wide">Description<textarea value={desc} onChange={e=>setDesc(e.target.value)}/></label></div><ErrorBox error={error}/><div className="modal-actions"><Btn kind="ghost" onClick={close}>Cancel</Btn><Btn onClick={save}>Create tax</Btn></div></Modal>}
function RateModal({tax,close,done}){const[rate,setRate]=useState(tax.current_rate??0),[effective,setEffective]=useState(new Date().toISOString().slice(0,10)),[notes,setNotes]=useState(''),[error,setError]=useState('');async function save(){try{await api(`/system-admin/taxes/${tax.tax_id}/rates`,{method:'POST',body:JSON.stringify({rate_percentage:Number(rate),effective_from:effective,notes})});done()}catch(e){setError(e.message)}}return <Modal title={`Publish ${tax.tax_code} rate`} close={close}><div className="callout">Current rate: <strong>{tax.current_rate??'—'}%</strong>. The previous version will be closed on the day before the new effective date.</div><div className="form-grid"><label>New rate %<input type="number" step="0.01" value={rate} onChange={e=>setRate(e.target.value)}/></label><label>Effective from<input type="date" value={effective} onChange={e=>setEffective(e.target.value)}/></label><label className="wide">Notes<textarea value={notes} onChange={e=>setNotes(e.target.value)}/></label></div><ErrorBox error={error}/><div className="modal-actions"><Btn kind="ghost" onClick={close}>Cancel</Btn><Btn onClick={save}>Publish version</Btn></div></Modal>}
function TaxCandidates(){const{data,loading,reload}=useLoad('/system-admin/tax-update-candidates');async function review(x,d){const notes=prompt(`Review notes for ${d}:`,'')??null;if(notes===null)return;await api(`/system-admin/tax-update-candidates/${x.candidate_id}`,{method:'PATCH',body:JSON.stringify({decision:d,review_notes:notes})});reload()}return <Card title="Tax update candidates" sub="Review potential regulatory changes before publishing a tax version.">{loading?<Loading/>:<Table headers={['Candidate','Tax','Published','Detected','Status','Review']} rows={(data||[]).map(x=>[<div><strong>{x.document_title}</strong><small>{x.source_url}</small></div>,x.tax_code||'—',dateOnly(x.published_date),dateTime(x.detected_at),<Status value={x.status}/>,<div className="actions"><Btn kind="tiny" onClick={()=>review(x,'APPROVED')}>Approve</Btn><Btn kind="tiny ghost" onClick={()=>review(x,'DRAFT')}>Draft</Btn><Btn kind="tiny danger" onClick={()=>review(x,'REJECTED')}>Reject</Btn></div>])}/>}</Card>}

function Security(){const[tab,setTab]=useState('sessions');return <><div className="tabs"><button className={tab==='sessions'?'active':''} onClick={()=>setTab('sessions')}>Sessions</button><button className={tab==='events'?'active':''} onClick={()=>setTab('events')}>Security events</button><button className={tab==='roles'?'active':''} onClick={()=>setTab('roles')}>Roles & profiles</button><button className={tab==='permissions'?'active':''} onClick={()=>setTab('permissions')}>Permission tags</button></div>{tab==='sessions'?<Sessions/>:tab==='events'?<Events/>:tab==='roles'?<CatalogManager kinds={['ROLE_PROFILE','ROLE']} defaultKind="ROLE_PROFILE" title="Roles & access profiles" sub="Editable business access profiles built from reusable permission tags. Core roles remain protected."/>:<CatalogManager kinds={['PERMISSION']} defaultKind="PERMISSION" title="Permission catalog" sub="Reusable permissions used by employee and partner role profiles."/>}</>}
function Sessions(){const{data,loading}=useLoad('/system-admin/security/sessions');return <Card title="Platform sessions" sub="Session metadata for incident response; private profile fields are hidden.">{loading?<Loading/>:<Table headers={['Account','Type','IP','Device','Last seen','Expires','State']} rows={(data||[]).map(s=>[<div><strong>Account #{s.account_id}</strong><small>{s.email}</small></div>,s.session_type,s.ip_address||'—',<span className="truncate" title={s.device}>{s.device||'—'}</span>,dateTime(s.last_seen_at),dateTime(s.expires_at),<Status value={s.is_active?'ACTIVE':'REVOKED'}/>])}/>}</Card>}
function Events(){const{data,loading}=useLoad('/system-admin/security/events');return <Card title="Security events" sub="Authentication and session telemetry.">{loading?<Loading/>:<Table headers={['Time','Action','Description','IP','Result']} rows={(data||[]).map(x=>[dateTime(x.created_at),x.action.replaceAll('_',' '),x.description||x.failure_reason||'—',x.ip_address||'—',<Status value={x.status}/>])}/>}</Card>}
function Audit(){const{data,loading}=useLoad('/system-admin/audit');return <Card title="Administrator audit trail" sub="Every platform-level administrative change is recorded.">{loading?<Loading/>:<Table headers={['Time','Action','Target','Description','Result']} rows={(data||[]).map(x=>[dateTime(x.created_at),x.action.replace('SYSTEM_ADMIN_','').replaceAll('_',' '),x.entity_type?`${x.entity_type} #${x.entity_id??'—'}`:'Platform',x.description||'—',<Status value={x.status}/>])}/>}</Card>}
function metricTitle(key){const names={accuracy:'Accuracy',precision_weighted:'Precision',recall_weighted:'Recall',f1_weighted:'F1 weighted',f1_macro:'F1 macro',mae:'MAE',rmse:'RMSE',wape:'WAPE',r2:'R²',quality:'Quality',valid:'Validation',event_records:'Event records',event_types:'Event types',context_rows:'Context rows',avg_mae:'Avg MAE',avg_rmse:'Avg RMSE',avg_wape:'Avg WAPE',avg_accuracy:'Avg accuracy',avg_f1_weighted:'Avg F1',avg_f1_macro:'Avg macro F1',avg_precision_weighted:'Avg precision',avg_recall_weighted:'Avg recall',avg_quality:'Avg quality',avg_training_rows:'Avg training rows',submodels:'Submodels'};return names[key]||key.replaceAll('_',' ')}
function metricValue(key,value){if(value===null||value===undefined)return'—';if(typeof value==='boolean')return value?'PASS':'FAIL';const n=Number(value);if(!Number.isFinite(n))return String(value);if(/accuracy|precision|recall|f1|quality|wape|r2/i.test(key))return `${(n*100).toFixed(2)}%`;if(Number.isInteger(n)&&n>20)return n.toLocaleString();return n.toFixed(n<10?4:2)}
function primaryMetrics(metrics={}){const preferred=['accuracy','f1_weighted','f1_macro','precision_weighted','recall_weighted','mae','rmse','wape','r2','avg_accuracy','avg_f1_weighted','avg_f1_macro','avg_precision_weighted','avg_recall_weighted','avg_quality','avg_training_rows','avg_mae','avg_rmse','avg_wape','valid','event_records','event_types','context_rows'];const out=[];for(const key of preferred){if(metrics[key]!==undefined&&metrics[key]!==null)out.push([key,metrics[key]]);if(out.length>=5)break}if(!out.length){for(const [key,value] of Object.entries(metrics)){if((typeof value==='number'||typeof value==='boolean')&&out.length<5)out.push([key,value])}}return out}
function trainingModeLabel(mode){return mode==='MANUAL'?'Manual training':mode==='MANUAL_OPTIONAL'?'Manual / configured dataset':mode==='AUTO_BUSINESS'?'Auto-trained per business':mode==='DERIVED'?'Derived / no trainer':mode||'—'}
function modelOperationalStatus(m){const run=m?.last_training_run;if(run?.status==='RUNNING'||run?.status==='QUEUED')return run.status;if(!m?.package_available)return'UNAVAILABLE';if(m?.artifact_available||m?.training_mode==='DERIVED'||m?.training_mode==='AUTO_BUSINESS')return'AVAILABLE';return'NOT TRAINED'}
function ModelResults({model,close}){if(!model)return null;const metrics=model.metrics||{};return <Modal title={`${model.model_id} · ${model.name}`} close={close}><div className="model-detail-head"><div><Badge>{model.domain}</Badge><h3>{model.name}</h3><p>{model.description}</p></div><Status value={modelOperationalStatus(model)}/></div><div className="callout"><b>Read-only model monitoring</b><span>Training and retraining are handled by SMEGROW's existing ML scripts, pipelines and automatic model workflows. System Administration cannot start training jobs.</span></div><div className="model-detail-grid"><div><small>Training mode</small><strong>{trainingModeLabel(model.training_mode)}</strong></div><div><small>Version</small><strong>{model.model_version||'—'}</strong></div><div><small>Algorithm</small><strong>{model.algorithm||'—'}</strong></div><div><small>Last trained</small><strong>{dateTime(model.trained_at)}</strong></div><div><small>Model instances</small><strong>{model.instance_count||0}</strong></div><div><small>Package</small><strong>{model.package_available?'Available':'Missing'}</strong></div></div><div className="model-metrics"><h4>Latest evaluation results</h4>{primaryMetrics(metrics).length?<div className="metric-chip-grid">{primaryMetrics(metrics).map(([k,v])=><div className="metric-chip" key={k}><small>{metricTitle(k)}</small><strong>{metricValue(k,v)}</strong></div>)}</div>:<Empty text="No evaluation metrics have been written for this model yet."/>}</div>{model.training_sources&&<div className="model-sources"><h4>Training source summary</h4><pre>{JSON.stringify(model.training_sources,null,2)}</pre></div>}<div className="model-runs"><h4>Recent training history</h4>{(model.training_runs||[]).length?<Table headers={['Run','Started','Completed','Status']} rows={model.training_runs.slice(0,8).map(r=>[r.run_id,dateTime(r.started_at||r.created_at),dateTime(r.completed_at),<Status value={r.status}/>])}/>:<Empty text="No recorded training history is available for this model."/>}</div><div className="modal-actions"><Btn kind="ghost" onClick={close}>Close</Btn></div></Modal>}
function AI(){
  const[models,setModels]=useState([]),[runs,setRuns]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState(''),[selected,setSelected]=useState(null)
  async function load(){setLoading(true);setError('');try{const[m,r]=await Promise.all([api('/system-admin/ml/models'),api('/system-admin/ai-runs')]);setModels(m||[]);setRuns(r||null)}catch(e){setError(e.message)}finally{setLoading(false)}}
  useEffect(()=>{load()},[])
  async function openResults(m){try{setError('');const d=await api(`/system-admin/ml/models/${m.model_id}`);setSelected(d)}catch(e){setError(e.message)}}
  if(loading)return <Loading/>
  return <><ErrorBox error={error}/><div className="callout"><b>Monitoring only</b><span>Model training is intentionally not exposed through the System Administrator web application. Continue using the existing SMEGROW ML training scripts, pipelines and automatic per-business training workflows.</span></div><div className="ml-summary"><Metric label="Registered models" value={models.length} note="read-only model registry" icon="✦"/><Metric label="Trained artifacts" value={models.filter(x=>x.artifact_available).length} note="active model folders" icon="◫"/><Metric label="Auto / derived" value={models.filter(x=>['AUTO_BUSINESS','DERIVED'].includes(x.training_mode)).length} note="managed by existing ML workflow" icon="⌁"/><Metric label="Recent inference runs" value={(runs?.runs||[]).length} note="operational metadata" icon="≡"/></div><Card title="Model registry & evaluation" sub="Read-only operational view of model availability, versions and the latest metrics written by existing trainers. Classification uses F1/precision/recall; forecasting uses MAE/RMSE/WAPE."><div className="ml-model-grid">{models.map(m=>{const status=modelOperationalStatus(m);return <article className="ml-model-card" key={m.model_id}><div className="ml-model-top"><div><span className="model-id">{m.model_id}</span><Badge>{m.domain}</Badge></div><Status value={status}/></div><h3>{m.name}</h3><p>{m.description}</p><div className="ml-model-meta"><span><small>Mode</small><b>{trainingModeLabel(m.training_mode)}</b></span><span><small>Version</small><b>{m.model_version||'—'}</b></span><span><small>Last trained</small><b>{m.trained_at?dateOnly(String(m.trained_at).slice(0,10)):'—'}</b></span></div><div className="ml-card-metrics">{primaryMetrics(m.metrics||{}).slice(0,3).map(([k,v])=><div key={k}><small>{metricTitle(k)}</small><b>{metricValue(k,v)}</b></div>)}</div><div className="ml-model-actions"><Btn kind="ghost" onClick={()=>openResults(m)}>View results</Btn><Badge>{trainingModeLabel(m.training_mode)}</Badge></div></article>})}</div></Card><Card title="Recent AI / ML inference runs" sub="Operational run metadata only. Prediction inputs and private business insight content remain hidden.">{runs?.summary?.length>0&&<div className="metric-grid compact">{runs.summary.map(x=><Metric key={x.status} label={x.status} value={x.count} note="model runs" icon="✦"/>)}</div>}<Table headers={['Run','Business','Prediction','Model','Duration','Created','Status']} rows={(runs?.runs||[]).map(r=>[`#${r.run_id}`,<div><strong>{r.business_name}</strong><small>Business #{r.business_id}</small></div>,r.prediction_type,<div><strong>{r.model_name||'—'}</strong><small>{r.model_version||''}</small></div>,r.duration_ms!=null?`${r.duration_ms} ms`:'—',dateTime(r.created_at),<Status value={r.status}/>])}/></Card>{selected&&<ModelResults model={selected} close={()=>setSelected(null)}/>}</>
}

function Table({headers,rows}){if(!rows?.length)return<Empty/>;return <div className="table-wrap"><table><thead><tr>{headers.map((h,i)=><th key={i}>{h}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{r.map((c,j)=><td key={j}>{c}</td>)}</tr>)}</tbody></table></div>}
function Modal({title,children,close}){return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&close()}><div className="modal"><div className="modal-head"><h2>{title}</h2><button onClick={close}>×</button></div>{children}</div></div>}

export default function App(){const[admin,setAdmin]=useState(null),[checking,setChecking]=useState(Boolean(getToken()));useEffect(()=>{if(!getToken()){setChecking(false);return}api('/system-admin/auth/me').then(setAdmin).catch(()=>setToken('')).finally(()=>setChecking(false))},[]);async function logout(){try{await api('/system-admin/auth/logout',{method:'POST'})}catch{}setToken('');setAdmin(null)}if(checking)return<div className="boot">SMEGROW <span>System Administration</span></div>;return admin?<Shell admin={admin} onLogout={logout}/>:<Login onAuthenticated={setAdmin}/>}
