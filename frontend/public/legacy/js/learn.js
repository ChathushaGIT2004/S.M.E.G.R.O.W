
const SMEGuide = (() => {
  let onboarding = null;
  let guideIndex = 0;
  let guideSteps = [];

  const TERMS = [
    {term:"Capital",cat:"Money",text:"Money or other resources the owner puts into the business. Capital is not sales revenue and is not profit.",example:"You put Rs. 500,000 of your own money into the business. Cash increases and Owner Capital increases by Rs. 500,000."},
    {term:"Drawings",cat:"Money",text:"Money or assets the owner takes out of the business for personal use. Drawings reduce owner equity; they are not a normal business expense.",example:"The owner takes Rs. 20,000 from business cash for personal use. Record it as Drawings, not Rent or Salary Expense."},
    {term:"Revenue / Sales",cat:"Performance",text:"Income earned from selling goods or services to customers before subtracting costs and expenses.",example:"Selling goods worth Rs. 150,000 creates Rs. 150,000 of sales revenue."},
    {term:"Cost of Goods Sold",cat:"Performance",text:"The cost of the products that were actually sold during the period.",example:"If items sold for Rs. 150,000 originally cost the business Rs. 95,000, COGS is Rs. 95,000."},
    {term:"Gross Profit",cat:"Performance",text:"Sales revenue minus cost of goods sold. It shows what remains before operating expenses.",example:"Sales Rs. 150,000 − COGS Rs. 95,000 = Gross Profit Rs. 55,000."},
    {term:"Expense",cat:"Money",text:"A cost incurred to operate the business, such as rent, electricity, transport or salaries.",example:"Paying Rs. 15,000 electricity is an expense. Buying a long-term machine may be an asset instead."},
    {term:"Net Profit",cat:"Performance",text:"What remains after subtracting cost of sales and operating/finance expenses from revenue.",example:"Gross Profit Rs. 55,000 − Expenses Rs. 30,000 = Net Profit Rs. 25,000."},
    {term:"Cash Flow",cat:"Money",text:"The movement of actual cash into and out of the business. Profit and cash flow are not the same thing.",example:"You can make a profitable credit sale today but receive the cash next month."},
    {term:"Asset",cat:"Accounting",text:"A resource controlled by the business that is expected to provide future value.",example:"Cash, bank balances, inventory, accounts receivable, machinery and vehicles can be assets."},
    {term:"Liability",cat:"Accounting",text:"An amount or obligation the business owes to another party.",example:"A bank loan or a confirmed supplier payable is a liability."},
    {term:"Equity",cat:"Accounting",text:"The owner's residual interest in the business after liabilities are deducted from assets.",example:"Assets Rs. 1,000,000 − Liabilities Rs. 300,000 = Equity Rs. 700,000."},
    {term:"Accounts Receivable",cat:"Sales",text:"Money customers still owe the business for invoices already issued.",example:"Invoice Rs. 40,000, customer paid Rs. 25,000 → Receivable Rs. 15,000."},
    {term:"Accounts Payable",cat:"Purchasing",text:"Confirmed amounts the business owes suppliers for goods or services received.",example:"A supplier invoice for Rs. 80,000 that has not been paid creates a payable."},
    {term:"Inventory",cat:"Operations",text:"Goods and materials the business holds for sale, production or use in operations.",example:"30 packets of Chilli Powder on hand are part of current inventory."},
    {term:"Reorder Level",cat:"Operations",text:"A stock threshold that tells the business when it should consider ordering more inventory.",example:"If reorder level is 20 and stock falls to 18, SMEGROW can flag the item for attention."},
    {term:"Quotation",cat:"Sales",text:"A proposed price offered to a customer before the sale becomes an invoice.",example:"A quotation can be accepted and then converted into an invoice."},
    {term:"Invoice",cat:"Sales",text:"A formal sales document showing what the customer bought, the amount due, payments and outstanding balance.",example:"Invoice total Rs. 50,000, paid Rs. 20,000 → outstanding Rs. 30,000."},
    {term:"Journal Entry",cat:"Accounting",text:"The accounting record of a business event using debit and credit lines whose totals must balance.",example:"Cash sale: Debit Cash Rs. 10,000; Credit Sales Revenue Rs. 10,000."},
    {term:"Debit",cat:"Accounting",text:"The left side of a journal entry. Debit does not automatically mean money out.",example:"Cash received can increase an asset with a Debit to Cash."},
    {term:"Credit",cat:"Accounting",text:"The right side of a journal entry. Credit does not automatically mean money in.",example:"Sales revenue normally increases with a Credit to Sales Revenue."},
    {term:"General Ledger",cat:"Accounting",text:"The detailed accounting record that organizes posted journal lines by account.",example:"All Cash account debits and credits appear together in the Cash ledger."},
    {term:"Trial Balance",cat:"Accounting",text:"A list of ledger account balances used to check whether total debits equal total credits.",example:"If total debits and credits differ, accounting records need review."},
    {term:"Income Statement",cat:"Accounting",text:"A report showing revenue, costs, expenses and profit for a selected period.",example:"Use it to understand whether the business made a profit during August."},
    {term:"Statement of Financial Position",cat:"Accounting",text:"Also called the Balance Sheet. It shows assets, liabilities and equity at a specific date.",example:"It answers: What does the business own, what does it owe, and what belongs to the owners?"},
    {term:"Cash Flow Statement",cat:"Accounting",text:"A report explaining changes in cash from operating, investing and financing activities.",example:"Buying machinery uses investing cash even if it is not fully treated as an expense immediately."},
    {term:"Depreciation",cat:"Accounting",text:"The systematic allocation of a long-term asset's cost over its useful life.",example:"A machine can remain an asset while part of its cost is recognized as depreciation over time."},
    {term:"Outstanding",cat:"Sales",text:"The part of an invoice or obligation that has not yet been paid.",example:"Total Rs. 60,000 − Paid Rs. 45,000 = Outstanding Rs. 15,000."},
    {term:"Gross Margin",cat:"Performance",text:"Gross profit expressed as a percentage of sales revenue.",example:"Gross Profit Rs. 40,000 on Sales Rs. 100,000 gives a 40% gross margin."},
    {term:"AI Insight",cat:"AI",text:"A saved analytical prediction or recommendation produced from business data. It supports decisions but does not change physical stock or post accounting entries by itself.",example:"SMEGROW may suggest a reorder quantity, but the user still controls real purchasing and stock movements."},
  ];

  const MODULES = [
    {icon:"⌂",title:"Dashboard",text:"A quick picture of sales, expenses, stock, customers and important business alerts.",href:"/dashboard"},
    {icon:"▤",title:"Sales",text:"Create quotations and invoices, issue documents, record payments and track customer outstanding balances.",href:"/sales"},
    {icon:"▦",title:"Inventory",text:"Manage products and physical stock. AI planning can suggest demand, reorder levels and stock actions without changing real stock automatically.",href:"/inventory"},
    {icon:"◎",title:"Customers",text:"Maintain customer information, review sales relationships and follow receivables.",href:"/customers"},
    {icon:"◈",title:"Suppliers",text:"Manage suppliers and purchase-related information used for stock and lead-time planning.",href:"/suppliers"},
    {icon:"◒",title:"Expenses",text:"Record operating costs, classify them and move approved business costs into the accounting workflow.",href:"/expenses"},
    {icon:"₨",title:"Finance",text:"Understand cash movements, capital, loans and financial transactions. Cash movement is different from accounting profit.",href:"/finance"},
    {icon:"≡",title:"Accounting",text:"Review journal drafts, confirm balanced entries, inspect the ledger and maintain formal accounting records.",href:"/accounting"},
    {icon:"▧",title:"Reports",text:"Build custom business reports and formal accounting statements from permitted business data.",href:"/reports"},
    {icon:"✦",title:"AI Insights",text:"View saved forecasts, risks and recommendations generated from SMEGROW business data.",href:"/ai"},
    {icon:"●",title:"My Account",text:"Manage your personal profile, see your access, payments, requests and private messages.",href:"/my-account"},
    {icon:"♜",title:"Business Administration",text:"Owner-only area for business details, people, payroll, requests, permissions and administration activity.",href:"/business-admin",owner:true},
  ];

  function ownerSteps() {
    return [
      {icon:"👋",title:"Welcome to your business workspace",text:"SMEGROW brings daily operations, finance, accounting, reports and AI insights into one business workspace.",points:["Your dashboard summarizes what needs attention.","Your business data stays separated by the selected working station.","Use Learn SMEGROW whenever a business term or workflow is unfamiliar."],links:[["Open Dashboard","/dashboard"]]},
      {icon:"🏢",title:"Set up the business foundation",text:"Start with the business identity and the people who are allowed to work in this workspace.",points:["Complete Business Administration → Business information and logo.","Add Owners, Partners or Employees only when they need a relationship with the business.","Permissions decide what each member can view or change."],links:[["Business Administration","/business-admin"],["My Account","/my-account"]]},
      {icon:"₨",title:"Understand capital before recording money",text:"Capital is money or assets you put into the business as an owner. It is not sales revenue and should not be recorded as an expense.",points:["Owner invests Rs. 500,000 → Cash increases and Owner Capital increases.","Owner takes money for personal use → record Drawings, not a business expense.","A loan brings in cash too, but it creates a liability rather than owner capital."],links:[["Finance","/finance"],["Accounting","/accounting"]]},
      {icon:"▦",title:"Build the operating records",text:"Add the products, inventory, customers and suppliers that SMEGROW needs for daily sales and analysis.",points:["Products define what you sell.","Inventory stores actual physical stock.","Customers connect to invoices and receivables.","Suppliers support purchasing and lead-time planning."],links:[["Inventory","/inventory"],["Customers","/customers"],["Suppliers","/suppliers"]]},
      {icon:"🧾",title:"Sales creates business activity",text:"Create quotations, convert them to invoices, issue invoices and record customer payments. Historical invoice values stay frozen even when product prices change later.",points:["Quotation = proposal; Invoice = actual sales document.","Outstanding balance = invoice total minus payments.","Issued sales can create accounting drafts for review."],links:[["Sales","/sales"]]},
      {icon:"≡",title:"Review accounting before it becomes official",text:"Automated accounting can prepare draft journal entries, but formal reports should be based on reviewed and posted accounting records.",points:["Debit and Credit are accounting sides, not simply money out/in.","A journal must balance: Total Debit = Total Credit.","Use Accounting → Journal Inbox → Review → Post or Reject.","Posted entries feed the ledger, trial balance and formal reports."],links:[["Accounting","/accounting"],["Reports","/reports?tab=standard"]]},
      {icon:"✦",title:"Use reports and AI to make decisions",text:"Once reliable operational and accounting data exists, use custom reports, formal statements and saved AI insights to understand performance.",points:["Reports answer what happened and how the business is performing.","AI can forecast or recommend, but it does not change physical stock by itself.","Keep reviewing unusual results instead of treating every suggestion as an automatic action."],links:[["Reports","/reports"],["AI Insights","/ai"]]},
    ];
  }

  function partnerSteps() {
    return [
      {icon:"👋",title:"Welcome to SMEGROW",text:"Your partner workspace shows only the parts of the business that your access profile allows.",points:["The selected working station determines which business data you are viewing.","Your permissions may differ from another partner.","My Account always shows your own access and messages."],links:[["My Account","/my-account"]]},
      {icon:"🔐",title:"Know what you can access",text:"Business permissions protect financial, operational and administrative information.",points:["Use My Account → Access to see your effective permissions.","You cannot grant yourself additional permissions.","Owner-only security and ownership actions remain protected."],links:[["My Account","/my-account?tab=access"]]},
      {icon:"📈",title:"Read business performance correctly",text:"Sales, profit and cash are related but different.",points:["Revenue is the value earned from sales.","Profit is revenue minus costs and expenses.","Cash flow is when money actually enters or leaves the business.","A profitable credit sale can increase receivables before cash is received."],links:[["Dashboard","/dashboard"],["Reports","/reports"]]},
      {icon:"≡",title:"Accounting records explain the numbers",text:"Posted journals feed the formal ledger and accounting statements.",points:["Assets = resources controlled by the business.","Liabilities = obligations owed by the business.","Equity = Assets − Liabilities.","Formal reports should come from reviewed accounting data."],links:[["Accounting","/accounting"],["Learn Accounting","#accounting"]]},
      {icon:"✦",title:"Use reports and insights within your permissions",text:"Custom reports and AI insights are permission-aware, so they cannot be used to bypass restricted modules.",points:["Use Reports for filtered business analysis.","Use AI Insights as decision support.","Use Learn SMEGROW anytime you need a definition."],links:[["Reports","/reports"],["AI Insights","/ai"]]},
    ];
  }

  function employeeSteps() {
    return [
      {icon:"👋",title:"Welcome to your SMEGROW workspace",text:"Your account is connected to a business role. You only see the modules your Owner or manager has allowed.",points:["Always check the business name in the sidebar before entering data.","Your access is controlled by the business, not by your personal profile.","Use My Account for personal information, requests, payments and messages."],links:[["My Account","/my-account"]]},
      {icon:"🔐",title:"Understand your access",text:"If a page or action is unavailable, it may be outside your assigned permission profile.",points:["My Account → Access shows exactly what you are allowed to do.","You cannot change your own role or permissions.","Ask the business Owner if your work responsibilities change."],links:[["My Access","/my-account?tab=access"]]},
      {icon:"🧭",title:"Follow the daily workflow",text:"Use the assigned operational modules carefully because your entries become part of the business records.",points:["Sales: create customer documents and payments when permitted.","Inventory: use actual physical quantities and approved stock actions.","Customers/Suppliers: keep contact information accurate.","Expenses: enter real business costs with clear descriptions."],links:[["Dashboard","/dashboard"]]},
      {icon:"●",title:"Your personal workspace",text:"My Account separates your personal information from business administration.",points:["Edit your own name, phone, address and profile picture.","See payroll/payments that belong to you.","Submit requests and read private messages.","Email and business permissions are not editable from your profile."],links:[["My Account","/my-account"]]},
      {icon:"💡",title:"Learn the words used in SMEGROW",text:"You do not need to be an accountant to use the system, but knowing a few terms helps prevent mistakes.",points:["Revenue = value earned from sales.","Expense = cost of operating the business.","Outstanding = amount not yet paid.","Inventory = goods/materials the business currently holds.","Debit and Credit are accounting sides—not simply money in and money out."],links:[["Open Glossary","#glossary"]]},
      {icon:"✓",title:"You are ready",text:"Work only in the modules assigned to you, keep records accurate, and use Learn SMEGROW for concepts or Help for step-by-step tasks.",points:["Check before posting or approving sensitive records.","Do not guess accounting classifications if you are unsure.","Messages and requests keep business communication traceable."],links:[["Open Help","/help"],["Go to Dashboard","/dashboard"]]},
    ];
  }

  function stepsForRole(role) {
    const r = String(role || SME.state.role || "").toUpperCase();
    if (r === "OWNER") return ownerSteps();
    if (r === "PARTNER") return partnerSteps();
    return employeeSteps();
  }

  function roleIntro(role) {
    const r = String(role || "").toUpperCase();
    if (r === "OWNER") return {
      title:"Owner learning path",
      text:"Set up the business correctly, understand money and accounting, then use reports and AI for decisions."
    };
    if (r === "PARTNER") return {
      title:"Partner learning path",
      text:"Understand your permitted business areas, key performance concepts, accounting records and reports."
    };
    return {
      title:"Employee learning path",
      text:"Understand your access, daily workflow, personal account, payments, requests and the business terms you see at work."
    };
  }

  function renderRolePath() {
    const info = roleIntro(onboarding?.role || SME.state.role);
    const steps = stepsForRole(onboarding?.role || SME.state.role);
    return `<div class="role-card">
      <span class="eyebrow">${SME.esc(onboarding?.role || SME.state.role || "Member")}</span>
      <strong>${SME.esc(info.title)}</strong>
      <small>${SME.esc(info.text)}</small>
      <div class="role-path" style="margin-top:14px">
        ${steps.slice(0,4).map((s,i)=>`<div class="role-path-item"><span>${i+1}</span><div><b>${SME.esc(s.title)}</b><small>${SME.esc(s.text)}</small></div></div>`).join("")}
      </div>
    </div>`;
  }

  function renderGlossary(filter="") {
    const q = String(filter || "").trim().toLowerCase();
    const items = TERMS.filter(x => !q || `${x.term} ${x.cat} ${x.text} ${x.example}`.toLowerCase().includes(q));
    const root = document.getElementById("glossaryGrid");
    if (!root) return;
    root.innerHTML = items.length ? items.map(x=>`
      <article class="term-card">
        <h4><span>${SME.esc(x.term)}</span><span class="term-tag">${SME.esc(x.cat)}</span></h4>
        <p>${SME.esc(x.text)}</p>
        <div class="example"><b>Example:</b> ${SME.esc(x.example)}</div>
      </article>`).join("") : `<div class="empty">No matching term found.</div>`;
  }

  function render() {
    const root = document.getElementById("pageRoot");
    const role = String(onboarding?.role || SME.state.role || "Member").toUpperCase();
    const roleInfo = roleIntro(role);
    root.innerHTML = `
      <section class="learn-hero">
        <div class="learn-hero-grid">
          <div>
            <span class="eyebrow">Understand the system before you use it</span>
            <h2>Business software without the confusing words.</h2>
            <p>Learn what each SMEGROW area does, understand the business and accounting terms used on the screens, and follow a guided path designed for your ${SME.esc(SME.pretty(role))} role.</p>
            <div class="learn-actions">
              <button class="primary" id="startGuide">${onboarding?.completed ? "Restart My Guide" : "Start My Guide"}</button>
              <a class="secondary button" href="#accounting">Accounting Basics</a>
              <a class="secondary button" href="#glossary">Business Glossary</a>
              <a class="secondary button" href="/help">Help</a>
            </div>
          </div>
          ${renderRolePath()}
        </div>
      </section>

      <section class="learn-section">
        <div class="learn-section-head"><div><span class="eyebrow">System Map</span><h3>How SMEGROW fits together</h3><p>Good reports and AI start with accurate daily business records.</p></div></div>
        <div class="system-map">
          <div class="system-step"><b>1. Daily Operations</b><small>Sales, products, stock, customers, suppliers and expenses.</small></div>
          <div class="system-step"><b>2. Finance</b><small>Cash movements, capital, loans, payments and obligations.</small></div>
          <div class="system-step"><b>3. Accounting</b><small>Review balanced journal drafts and post reliable accounting records.</small></div>
          <div class="system-step"><b>4. Reports</b><small>Business reports and formal accounting statements explain performance.</small></div>
          <div class="system-step"><b>5. AI Insights</b><small>Forecasts and recommendations support decisions using saved business data.</small></div>
        </div>
      </section>

      <section class="learn-section">
        <div class="learn-section-head"><div><span class="eyebrow">Explore SMEGROW</span><h3>What each part of the system does</h3><p>Open a module when you are ready to use it.</p></div></div>
        <div class="learn-grid">
          ${MODULES.filter(m=>!m.owner || role==="OWNER").map(m=>`
            <article class="learn-card">
              <div class="learn-icon">${m.icon}</div>
              <h4>${SME.esc(m.title)}</h4>
              <p>${SME.esc(m.text)}</p>
              <a class="text-link" href="${m.href}">Open ${SME.esc(m.title)} →</a>
            </article>`).join("")}
        </div>
      </section>

      <section class="learn-section" id="accounting">
        <div class="learn-section-head"><div><span class="eyebrow">Accounting Made Simple</span><h3>What happens after a business transaction?</h3><p>SMEGROW separates operational records from formal accounting so you can review accounting before posting it.</p></div></div>
        <div class="accounting-explainer">
          <div class="accounting-flow">
            <h4>Accounting workflow</h4>
            <div class="flow-row"><span class="flow-node">Invoice / Expense / Payroll / Capital</span><span class="flow-arrow">→</span><span class="flow-node">Journal Draft</span><span class="flow-arrow">→</span><span class="flow-node">Review</span><span class="flow-arrow">→</span><span class="flow-node">Post</span></div>
            <div class="flow-row"><span class="flow-node">Posted Journal</span><span class="flow-arrow">→</span><span class="flow-node">General Ledger</span><span class="flow-arrow">→</span><span class="flow-node">Trial Balance</span><span class="flow-arrow">→</span><span class="flow-node">Financial Statements</span></div>
            <div class="callout"><strong>Why review drafts?</strong>Automated accounting can prepare entries, but a user should confirm that the accounts and debit/credit amounts are correct before the entry becomes part of formal reports.</div>
            <div class="callout" style="margin-top:10px"><strong>Capital is not revenue.</strong>Owner investment increases business resources and owner equity. Revenue is earned from selling goods or services.</div>
            <div class="callout" style="margin-top:10px"><strong>Profit is not the same as cash.</strong>A credit sale can create profit and a customer receivable today while the cash arrives later.</div>
          </div>
          <div class="debit-credit">
            <h4>Debit & Credit — the useful shortcut</h4>
            <p style="color:var(--muted);line-height:1.55">They are the two sides of accounting. Neither side automatically means good/bad or money in/out.</p>
            <table>
              <thead><tr><th>Account type</th><th>Usually increases with</th></tr></thead>
              <tbody>
                <tr><td>Assets</td><td>Debit</td></tr>
                <tr><td>Expenses</td><td>Debit</td></tr>
                <tr><td>Liabilities</td><td>Credit</td></tr>
                <tr><td>Owner Equity / Capital</td><td>Credit</td></tr>
                <tr><td>Revenue</td><td>Credit</td></tr>
              </tbody>
            </table>
            <div class="example"><b>Cash Sale Rs. 10,000</b><br>Debit Cash Rs. 10,000<br>Credit Sales Revenue Rs. 10,000<br><br>Total Debit = Total Credit.</div>
            <div class="guide-link-row"><a class="secondary button" href="/accounting">Open Accounting</a><a class="secondary button" href="/reports?tab=standard">Accounting Reports</a></div>
          </div>
        </div>
      </section>

      <section class="learn-section" id="glossary">
        <div class="learn-section-head"><div><span class="eyebrow">Business Glossary</span><h3>Search a word you see in SMEGROW</h3><p>Short explanations with practical business examples.</p></div></div>
        <div class="glossary-tools"><input id="termSearch" type="search" placeholder="Try: capital, gross profit, receivable, journal, debit, inventory…"></div>
        <div id="glossaryGrid" class="glossary"></div>
      </section>

      <section class="learn-section">
        <div class="callout"><strong>Need help while working?</strong>Use <b>Learn SMEGROW</b> when you want to understand a concept, and <b>Help</b> when you want step-by-step instructions or troubleshooting. Both pages remain available permanently. <a class="text-link" href="/help">Open Help →</a></div>
      </section>
    `;

    document.getElementById("startGuide")?.addEventListener("click",()=>openGuide(0));
    document.getElementById("termSearch")?.addEventListener("input",e=>renderGlossary(e.target.value));
    renderGlossary();
  }

  function openGuide(index=0) {
    guideSteps = stepsForRole(onboarding?.role || SME.state.role);
    guideIndex = Math.max(0, Math.min(index, guideSteps.length-1));
    renderGuide();
    const overlay = document.getElementById("guideOverlay");
    overlay.classList.add("show");
    overlay.setAttribute("aria-hidden","false");
  }

  function closeGuide() {
    const overlay = document.getElementById("guideOverlay");
    overlay.classList.remove("show");
    overlay.setAttribute("aria-hidden","true");
  }

  function linkButton([label,href]) {
    if(String(href).startsWith("#")) return `<a class="secondary button" href="${href}" data-guide-close>${SME.esc(label)}</a>`;
    return `<a class="secondary button" href="${href}">${SME.esc(label)}</a>`;
  }

  function renderGuide() {
    const overlay = document.getElementById("guideOverlay");
    const step = guideSteps[guideIndex];
    const isLast = guideIndex === guideSteps.length-1;
    overlay.innerHTML = `<div class="guide-panel">
      <span class="eyebrow">First-time guide · ${SME.esc(SME.pretty(onboarding?.role || SME.state.role || "Member"))}</span>
      <div class="guide-progress">${guideSteps.map((_,i)=>`<i class="${i<=guideIndex?"done":""}"></i>`).join("")}</div>
      <div class="guide-step">
        <div class="guide-step-icon">${step.icon}</div>
        <div>
          <h2>${SME.esc(step.title)}</h2>
          <p>${SME.esc(step.text)}</p>
          <ul class="guide-points">${step.points.map(x=>`<li>${SME.esc(x)}</li>`).join("")}</ul>
          <div class="guide-link-row">${(step.links||[]).map(linkButton).join("")}</div>
        </div>
      </div>
      <div class="guide-actions">
        <button class="text-link" id="skipGuide">Skip introduction</button>
        <div class="guide-actions-right">
          ${guideIndex>0?`<button class="secondary" id="guideBack">Back</button>`:""}
          <button class="primary" id="guideNext">${isLast?"Finish & Go to Dashboard":"Next"}</button>
        </div>
      </div>
    </div>`;
    overlay.querySelector("#guideBack")?.addEventListener("click",()=>{guideIndex--;renderGuide()});
    overlay.querySelector("#guideNext")?.addEventListener("click",async()=>{
      if(isLast){await finishGuide();return}
      guideIndex++;renderGuide();
    });
    overlay.querySelector("#skipGuide")?.addEventListener("click",async()=>{await finishGuide()});
    overlay.querySelectorAll("[data-guide-close]").forEach(x=>x.addEventListener("click",()=>closeGuide()));
  }

  async function finishGuide() {
    try {
      onboarding = await SME.api("/my-account/onboarding/complete",{method:"POST"});
      sessionStorage.setItem(`smegrow_onboarding_checked_${encodeURIComponent(`${SME.state.businessName||"business"}|${SME.state.role||"role"}`)}`,"1");
      closeGuide();
      location.href="/dashboard";
    } catch(e) {
      SME.flash(e.message,"err");
    }
  }

  async function load() {
    try {
      onboarding = await SME.api("/my-account/onboarding");
      render();
      const params = new URLSearchParams(location.search);
      if(params.get("welcome")==="1" && onboarding.completed===false){
        setTimeout(()=>openGuide(0),100);
      }
    } catch(e) {
      document.getElementById("pageRoot").innerHTML = `<div class="empty"><b>Unable to load the learning guide.</b><br>${SME.esc(e.message)}</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded",load);
  return {load,openGuide};
})();
