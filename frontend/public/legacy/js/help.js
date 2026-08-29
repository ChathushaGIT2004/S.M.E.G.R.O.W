const SMEHelp = (() => {
  const GUIDES = [
    {id:"invoice",icon:"▤",cat:"Sales",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Create and issue an invoice",summary:"Use the full-page POS workspace to add products, customer, payment terms and issue the invoice.",href:"/sales/new?type=INVOICE",steps:[
      ["Open Sales","Choose New Invoice to open the sales workspace."],
      ["Add the customer","Select an existing customer or continue with the permitted customer workflow."],
      ["Add products","Search or click products. Check quantity, price type, discount and tax."],
      ["Check totals","Review subtotal, discount, tax, total and payment terms."],
      ["Save or issue","Save Draft if it still needs review. Create & Issue when the sale is ready."],
      ["Record payment","For an issued invoice, record full or partial payment from Invoice View."]],note:"Issuing an invoice can affect stock and create accounting records. Do not issue test documents in a live business unless you intend to keep them."},
    {id:"quotation",icon:"▧",cat:"Sales",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Create a quotation and convert it to an invoice",summary:"Prepare a customer offer first, then convert the accepted quotation without retyping the products.",href:"/sales/new?type=QUOTATION",steps:[["Create quotation","Open Sales → New Quotation."],["Set validity","Choose customer, products, prices and Valid Until date."],["Issue quotation","Issue when it is ready to send to the customer."],["Convert","Open the quotation and choose Convert to Invoice after acceptance."],["Review invoice","Confirm due date and payment terms before issuing the invoice."]]},
    {id:"product",icon:"▦",cat:"Inventory",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Add a product and product image",summary:"Create the product/inventory record, set physical stock and upload a primary product photo.",href:"/inventory",steps:[["Open Inventory","Choose Add Product."],["Enter product details","Name, SKU, unit, cost and selling prices should describe the real item."],["Set physical stock","Current Stock is real stock. AI planning never changes it automatically."],["Open Product View","Click the product after creating it."],["Upload image","Add PNG/JPEG/WEBP photos and choose a primary image."]]},
    {id:"stock",icon:"↻",cat:"Inventory",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Understand stock, reorder and AI suggestions",summary:"Know the difference between physical stock, manual reorder level and AI planning values.",href:"/inventory",steps:[["Current Stock","This is the physical quantity actually on hand."],["Base Reorder","Your manually configured threshold."],["Dynamic Reorder","An AI planning value based on demand and lead time."],["Suggested Order","A recommendation only; it does not purchase stock or change Current Stock."],["Movement","FAST/NORMAL/SLOW/DEAD helps explain how the product is moving."]]},
    {id:"expense",icon:"◒",cat:"Expenses",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Record a business expense",summary:"Enter an operating cost clearly so expense analysis and accounting can use it correctly.",href:"/expenses",steps:[["Open Expenses","Choose Add Expense."],["Describe it clearly","Use a real description such as Electricity - August instead of vague text."],["Enter amount/date","Use the actual business amount and transaction date."],["Review classification","If SMEGROW suggests a category, confirm it before relying on the result."],["Accounting","Approved expenses can create accounting drafts for review/posting."]]},
    {id:"journal",icon:"≡",cat:"Accounting",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Review and post an automated accounting draft",summary:"Automated accounting prepares a balanced draft; an authorized user reviews it before formal posting.",href:"/accounting",steps:[["Open Journal Inbox","Go to Accounting → Journal Inbox."],["Review","Open the draft and inspect source, description, debit lines and credit lines."],["Check balance","Total Debit must equal Total Credit."],["Post","Choose Confirm & Post when the accounts and amounts are correct."],["Reject","If it is wrong, reject it with a reason instead of deleting the history."],["Reports","POSTED journals feed the ledger, trial balance and formal accounting statements."]],note:"Debit does not simply mean money out and Credit does not simply mean money in. Use Learn SMEGROW → Accounting Basics if you are unsure."},
    {id:"reports",icon:"▧",cat:"Reports",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Generate a custom business report",summary:"Choose the data, period, fields, filters, grouping, KPIs and export format you need.",href:"/reports",steps:[["Choose data source","Only sources you have permission to access are available."],["Choose period","Use quick periods or a custom From/To range."],["Select fields","Include only the columns useful for the report."],["Add filters/grouping","Narrow the report and group by product, customer, month or another supported field."],["Preview","Check KPIs, table and visuals before exporting."],["Export or save","Download PDF/Excel/CSV, print it, or save the configuration as a template."]]},
    {id:"empty-report",icon:"!",cat:"Reports",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Why does my accounting report show zero or no values?",summary:"Formal statements only use accounting records that are actually posted for the selected period.",href:"/accounting",steps:[["Check the report period","Make sure transactions exist inside the selected date range."],["Open Accounting","Go to Journal Inbox and check pending drafts."],["Review and post","Balanced drafts must be confirmed before formal accounting reports use them."],["Re-run the report","Posted journals feed the ledger and statements."],["Check operational reports separately","Sales/Expenses reports read operational data; formal statements read accounting data."]]},
    {id:"invite",icon:"♜",cat:"Administration",roles:["OWNER"],title:"Invite an owner, partner or employee",summary:"Give someone business access without creating or knowing their password.",href:"/business-admin?tab=people",steps:[["Open Business Administration","Go to People."],["Invite Member","Choose Owner, Partner or Employee."],["Set access","Choose the permission profile and employment details where relevant."],["Send invitation","SMEGROW creates a secure expiring link and attempts email delivery."],["If email fails","Copy the secure invitation link from Invitations and send it manually."],["Acceptance","After acceptance the membership becomes active and normal RBAC applies."]]},
    {id:"payroll",icon:"₨",cat:"Administration",roles:["OWNER"],title:"Process employee payroll",summary:"Generate payroll, review it, approve it and record payment from the owner-side administration area.",href:"/business-admin?tab=payroll",steps:[["Check employee pay setup","Employment and salary settings should be correct first."],["Generate payroll","Create the payroll for the selected period."],["Review","Check basic pay, overtime, allowances, deductions and net pay."],["Approve","Approve only after checking the calculation."],["Record payment","Enter the amount/date/payment details."],["Employee view","The employee sees the result in My Account → Payments and receives a private message."]]},
    {id:"request",icon:"●",cat:"My Account",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Submit and follow a request",summary:"Use My Account for leave, salary advance, overtime, reimbursement or general requests.",href:"/my-account?tab=requests",steps:[["Open My Account","Choose Requests."],["New request","Select the appropriate request type."],["Provide details","Enter dates, amount and reason where relevant."],["Submit","The request is sent to the business administration workflow."],["Follow status","Pending/Approved/Rejected status remains visible in My Requests."],["Read decision","Decision messages appear in My Account → Messages."]]},
    {id:"digital",icon:"✉",cat:"Invoices",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Send a digital invoice and collect a review",summary:"Email the PDF plus a secure customer-facing digital invoice link with a purchase review form.",href:"/sales",steps:[["Open an issued invoice","Choose the invoice from Sales."],["Send Digital Invoice","Enter the customer's email and send the PDF/link."],["Customer opens link","No SMEGROW login is required for the signed public invoice link."],["Review","The customer can submit one review tied to that invoice."],["Feedback","The review enters SMEGROW feedback data for CRM/sentiment analysis."]],note:"For another phone/computer, PUBLIC_APP_URL and PUBLIC_API_URL must be reachable addresses. 127.0.0.1 works only on the same computer."},
    {id:"profile",icon:"●",cat:"My Account",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Update my personal profile",summary:"Edit your own personal information and photo without changing authentication-owned email or business permissions.",href:"/my-account?tab=profile",steps:[["Open My Account","Choose Profile."],["Edit personal details","Update name, phone, address and other permitted personal fields."],["Profile photo","Upload or remove your own profile image."],["Email","Email is displayed but cannot be changed from this page."],["Business access","Role and permissions are visible in My Access but changed only by authorized Business Administration users."]]},
    {id:"ai",icon:"✦",cat:"AI",roles:["OWNER","PARTNER","EMPLOYEE"],title:"Understand AI suggestions safely",summary:"Use AI as decision support while keeping physical stock and accounting decisions under user control.",href:"/ai",steps:[["Read the context","Check what period/product/business area the insight refers to."],["Check confidence/status","Treat low-confidence suggestions more cautiously."],["Compare with real business conditions","Supplier issues, unusual orders and one-off events may need human judgment."],["Do not confuse suggestion with action","AI does not automatically change Current Stock or post journals."],["Refresh when permitted","Premium/Pro on-demand refresh updates saved planning values, not physical stock."]]},
  ];

  const TROUBLE = [
    {title:"Report has no values",text:"The period may contain no records, or a formal accounting report may have no POSTED journals.",fix:"Check the date range. For accounting statements, open Accounting → Journal Inbox and review/post valid drafts.",guide:"empty-report"},
    {title:"I cannot post an accounting draft",text:"Posting requires appropriate accounting permission and a balanced pending journal.",fix:"Open Review, confirm Total Debit = Total Credit, then use Confirm & Post. Reject incorrect drafts with a reason.",guide:"journal"},
    {title:"Invoice / invitation email failed",text:"The business record can be correct even when SMTP delivery fails.",fix:"Check the returned error, SMTP_HOST/PORT/USERNAME/App Password and TLS/SSL mode. A secure invitation/digital link can still be copied manually when available.",guide:"digital"},
    {title:"Logo or product image does not load",text:"The media path must be reachable through the backend /media route.",fix:"Open the returned /media/... URL directly. If it is 404, check the stored file; if 401, verify the current backend includes public GET/HEAD media handling."},
    {title:"I see Permission Required / Forbidden",text:"Your business role or permission profile does not allow that operation.",fix:"Open My Account → Access to see your effective permissions. An Owner can change allowed access in Business Administration."},
    {title:"Digital link works only on my PC",text:"127.0.0.1 always refers to the device opening the link.",fix:"For another device, configure PUBLIC_APP_URL and PUBLIC_API_URL with a LAN/deployed address that the recipient can reach.",guide:"digital"},
  ];

  const FAQS = [
    ["What is the difference between Learn SMEGROW and Help?","Learn SMEGROW explains concepts and how the system fits together. Help gives step-by-step instructions for doing a task or solving a problem."],
    ["Why can I see a value but not edit it?","Some information is intentionally read-only. For example, My Account shows your permissions and email, but business access is changed by authorized Business Administration users and email belongs to authentication."],
    ["Does AI change my physical stock?","No. AI can store demand, reorder and event-planning suggestions, but Current Stock changes only through real inventory/business movements."],
    ["Why are automated accounting entries drafts?","Automation can prepare the debit/credit entry, but formal accounting should be reviewed. A balanced draft becomes part of the ledger and financial statements only after an authorized user posts it."],
    ["Is capital the same as sales or profit?","No. Capital is money/assets invested by owners. Sales revenue is earned from customers. Profit is revenue minus costs and expenses."],
    ["Can an employee see payroll for other employees?","No. My Account shows the logged-in member's own payments. Owner-side payroll administration is permission controlled."],
    ["Can reports bypass permissions?","No. Report sources and generation are permission-aware. A user without Finance/Accounting access cannot use Reports to retrieve those restricted records."],
    ["What should I do before using SMEGROW with real business data?","Set the correct business profile, users/permissions, products/opening stock, customers/suppliers and accounting accounts. Keep test/demo records separate from real business records."],
  ];

  function allowed(g){return !g.roles || g.roles.includes(String(SME.state.role||"").toUpperCase())}
  function openGuide(id){
    const g=GUIDES.find(x=>x.id===id && allowed(x)); if(!g)return;
    SME.modal(g.title,`<div class="guide-modal"><p style="color:var(--muted);line-height:1.6">${SME.esc(g.summary)}</p><div class="guide-steps">${g.steps.map(([t,d])=>`<div class="guide-step-row"><div><b>${SME.esc(t)}</b><small>${SME.esc(d)}</small></div></div>`).join("")}</div>${g.note?`<div class="guide-note"><b>Important</b><br>${SME.esc(g.note)}</div>`:""}<div class="guide-actions"><a class="primary button" href="${SME.esc(g.href)}">Open Relevant Page</a><a class="secondary button" href="/learn">Learn the Concepts</a></div></div>`,`How to · ${g.cat}`);
  }
  function renderGuides(filter=""){
    const q=String(filter||"").trim().toLowerCase();
    const items=GUIDES.filter(allowed).filter(g=>!q||`${g.title} ${g.summary} ${g.cat} ${g.steps.flat().join(" ")}`.toLowerCase().includes(q));
    const el=document.getElementById("guideGrid"); if(!el)return;
    el.innerHTML=items.length?items.map(g=>`<article class="help-card"><div class="help-card-icon">${g.icon}</div><div class="help-meta"><span class="help-tag">${SME.esc(g.cat)}</span></div><h4>${SME.esc(g.title)}</h4><p>${SME.esc(g.summary)}</p><button class="text-link" data-guide="${SME.esc(g.id)}">Show steps →</button></article>`).join(""):`<div class="help-empty">No help topic matched your search. Try a shorter word such as <b>invoice</b>, <b>stock</b>, <b>accounting</b>, <b>report</b> or <b>employee</b>.</div>`;
    el.querySelectorAll("[data-guide]").forEach(b=>b.addEventListener("click",()=>openGuide(b.dataset.guide)));
  }
  function render(){
    const root=document.getElementById("pageRoot");
    root.innerHTML=`
      <section class="help-hero">
        <span class="eyebrow">Get an answer without guessing</span>
        <h2>What are you trying to do?</h2>
        <p>Search for a task or problem. Help gives you the practical steps; Learn SMEGROW explains the business/accounting concepts behind those steps.</p>
        <div class="help-search"><input id="helpSearch" type="search" placeholder="Try: create invoice, post journal, report empty, invite employee, salary, product image…"><a class="secondary button" href="/learn">Learn SMEGROW</a></div>
      </section>

      <section class="help-section">
        <div class="help-head"><div><span class="eyebrow">Guided Tasks</span><h3>Step-by-step help</h3><p>Only topics relevant to your current role are shown.</p></div></div>
        <div id="guideGrid" class="help-grid"></div>
      </section>

      <section class="help-section">
        <div class="help-head"><div><span class="eyebrow">Troubleshooting</span><h3>Common problems</h3><p>Use these checks before changing data or configuration.</p></div></div>
        <div class="trouble-grid">${TROUBLE.map(t=>`<article class="trouble-card"><h4>${SME.esc(t.title)}</h4><p>${SME.esc(t.text)}</p><div class="fix"><b>What to do:</b> ${SME.esc(t.fix)}</div>${t.guide?`<button class="text-link" style="margin-top:10px" data-guide="${SME.esc(t.guide)}">Open related guide →</button>`:""}</article>`).join("")}</div>
      </section>

      <section class="help-section">
        <div class="help-head"><div><span class="eyebrow">FAQ</span><h3>Common questions about SMEGROW</h3><p>Short answers to questions users often have while learning the system.</p></div></div>
        <div class="faq-list">${FAQS.map(([q,a],i)=>`<article class="faq-item"><button class="faq-q" data-faq="${i}"><span>${SME.esc(q)}</span><span>+</span></button><div class="faq-a">${SME.esc(a)}</div></article>`).join("")}</div>
      </section>

      <section class="help-section">
        <div class="callout learn-help-callout"><div><strong>Still not sure what a business term means?</strong>Open Learn SMEGROW for Capital, Revenue, Profit, Cash Flow, Assets, Liabilities, Equity, Receivables, Journals, Debit/Credit and other concepts.</div><div class="actions"><a class="primary button" href="/learn">Open Learn SMEGROW</a><a class="secondary button" href="/learn#glossary">Open Glossary</a></div></div>
      </section>`;
    const search=document.getElementById("helpSearch"); search?.addEventListener("input",e=>renderGuides(e.target.value));
    document.querySelectorAll("[data-guide]").forEach(b=>b.addEventListener("click",()=>openGuide(b.dataset.guide)));
    document.querySelectorAll("[data-faq]").forEach(b=>b.addEventListener("click",()=>b.closest(".faq-item")?.classList.toggle("open")));
    renderGuides();
    const q=new URLSearchParams(location.search).get("q"); if(q&&search){search.value=q;renderGuides(q)}
  }
  document.addEventListener("DOMContentLoaded",render);
  return {render,openGuide};
})();
