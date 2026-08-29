export const AUTH_PAGE = {
  title: 'SMEGROW | Secure Access',
  bodyClass: 'auth-body',
  bodyPage: '',
  html: `
<div class="ambient a"></div>
<div class="ambient b"></div>
<div class="auth-orb orb-one"></div>
<div class="auth-orb orb-two"></div>
<div class="auth-shell">
<aside class="auth-hero glass-dark">
<div class="auth-hero-top">
<a class="brand auth-brand" href="/">
<span class="brand-mark logo-mark"><img alt="SMEGROW logo" onerror="this.style.display='none'" src="/assets/logo.png"/></span>
<span><b>SMEGROW</b><small>Business OS</small></span>
</a>
<button aria-label="Change theme" class="auth-theme" onclick="SME.cycleTheme()" type="button">◐</button>
</div>
<div class="auth-hero-copy">
<div class="hero-badge"><span></span> Secure SME Operations</div>
<h1>Manage smarter.<br/><em>Grow with clarity.</em></h1>
<p>One protected workspace for sales, inventory, finance, accounting, customers, tax, analytics and AI-assisted business decisions.</p>
<div class="auth-feature-grid">
<article class="auth-feature"><span>01</span><div><b>Business-scoped sessions</b><small>Every request stays inside the selected SME workspace.</small></div></article>
<article class="auth-feature"><span>02</span><div><b>Role-based access</b><small>Owners, managers, accountants and employees see the right tools.</small></div></article>
<article class="auth-feature"><span>03</span><div><b>Audit-ready workflows</b><small>Operational actions connect to finance, accounting and activity history.</small></div></article>
</div>
</div>
<div class="auth-hero-footer"><span>SMEGROW 2.6</span><span>Small &amp; Medium Enterprise Growth Research &amp; Optimization Wing</span></div>
</aside>
<main class="auth-area">
<section class="auth-card glass-panel auth-rise">
          <div class="auth-card-head">
<div><span class="eyebrow">SMEGROW ACCESS</span><strong id="authCardContext">Secure business management</strong></div>
<button class="icon-btn auth-mobile-theme" onclick="SME.cycleTheme()" type="button">◐</button>
</div>
          <div aria-hidden="true" class="auth-progress">
            <div class="auth-progress-bar active" id="p1"></div>
            <div class="auth-progress-bar" id="p2"></div>
            <div class="auth-progress-bar" id="p3"></div>
            <div class="auth-progress-bar" id="p4"></div>
          </div>
          <div class="flash" id="authFlash"></div>

          <section class="auth-view active" id="welcome">
<span class="eyebrow">Welcome</span>
<h2>Access your workspace</h2>
<p class="auth-subtitle">Sign in securely or create a new SMEGROW account.</p>
<button class="auth-action primary" onclick="showAuth('passwordLogin', 1)">
<span class="action-icon">→</span><span><b>Sign in with password</b><small>Use your email and SMEGROW password</small></span>
</button>
<div class="auth-divider"><span>or</span></div>
<button class="auth-action secondary" onclick="showAuth('emailLogin', 1)">
<span class="action-icon">✉</span><span><b>Sign in with email verification</b><small>Receive a one-time code by email</small></span>
</button>
<div class="auth-divider"><span>New to SMEGROW?</span></div>
<button class="ghost full auth-create" onclick="showAuth('signup', 1)">Create your account</button>
<input id="baseUrl" type="hidden" value="/api"/>
</section>

          <section class="auth-view" id="signup">
            <span class="eyebrow">Create account</span>
            <h2>First, tell us about you.</h2>
            <p class="auth-subtitle">We will ask five short questions. Optional details can be left empty.</p>
            <div class="auth-question-flow" data-auth-flow="signup">
              <div class="auth-question-progress"><span data-auth-flow-count>1 of 5</span><div><i data-auth-flow-bar></i></div></div>
              <article class="auth-question active" data-auth-question data-required-id="signupName" data-required-message="Enter your full name to continue.">
                <span class="auth-question-number">Question 1</span><h3>What is your full name?</h3><p>This is the name SMEGROW will use for your account.</p>
                <label class="auth-question-label" for="signupName">Full name</label><input autocomplete="name" id="signupName" placeholder="e.g. Chathusha Dewmith" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="text-link" onclick="showAuth('welcome',1)" type="button">← Back</button><button class="primary" onclick="authQuestionNext('signup')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question data-required-id="signupEmail" data-required-message="Enter your email address to continue.">
                <span class="auth-question-number">Question 2</span><h3>What email should we use?</h3><p>You will use this email to sign in and receive verification messages.</p>
                <label class="auth-question-label" for="signupEmail">Email address</label><input autocomplete="email" id="signupEmail" placeholder="you@example.com" type="email" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('signup')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('signup')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Question 3 · Optional</span><h3>What is your NIC number?</h3><p>You can leave this empty if you do not want to add it now.</p>
                <label class="auth-question-label" for="signupNic">NIC</label><input id="signupNic" placeholder="Optional" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('signup')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('signup')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Question 4 · Optional</span><h3>What is your date of birth?</h3><p>This can be left empty and completed later if needed.</p>
                <label class="auth-question-label" for="signupDob">Date of birth</label><input id="signupDob" type="date" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('signup')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('signup')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Question 5 · Optional</span><h3>Do you want to add a bank account number?</h3><p>This is optional. Leaving it empty will not stop account creation.</p>
                <label class="auth-question-label" for="signupBank">Bank account number</label><input id="signupBank" placeholder="Optional" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('signup')" type="button">← Back</button><button class="primary" onclick="createUser()" type="button">Create account →</button></div>
              </article>
            </div>
          </section>

          <section class="auth-view" id="createPassword">
            <span class="eyebrow">Secure your account</span><h2>Create your password.</h2><p class="auth-subtitle">Two short steps, then SMEGROW will continue with your business setup.</p>
            <div class="auth-question-flow" data-auth-flow="createPassword">
              <div class="auth-question-progress"><span data-auth-flow-count>1 of 2</span><div><i data-auth-flow-bar></i></div></div>
              <article class="auth-question active" data-auth-question data-required-id="newPassword" data-required-message="Enter a password with at least 8 characters.">
                <span class="auth-question-number">Security 1</span><h3>Choose a password.</h3><p>Use at least 8 characters. A mix of letters, numbers, and symbols is stronger.</p>
                <label class="auth-question-label" for="newPassword">Password</label><div class="password-wrap"><input autocomplete="new-password" id="newPassword" type="password" data-auth-autofocus/><button onclick="togglePassword('newPassword',this)" type="button">Show</button></div>
                <div class="password-strength" id="passwordStrength"><i></i><span>Enter a password</span></div>
                <div class="auth-question-actions"><button class="text-link" onclick="showAuth('signup',1)" type="button">← Account details</button><button class="primary" onclick="authQuestionNext('createPassword')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question data-required-id="confirmPassword" data-required-message="Confirm your password to continue.">
                <span class="auth-question-number">Security 2</span><h3>Confirm your password.</h3><p>Re-enter the same password to make sure there are no typing mistakes.</p>
                <label class="auth-question-label" for="confirmPassword">Confirm password</label><div class="password-wrap"><input autocomplete="new-password" id="confirmPassword" type="password" data-auth-autofocus/><button onclick="togglePassword('confirmPassword',this)" type="button">Show</button></div>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('createPassword')" type="button">← Back</button><button class="primary" onclick="createCredential()" type="button">Secure account →</button></div>
              </article>
            </div>
          </section>

          <section class="auth-view" id="passwordLogin">
            <span class="eyebrow">Sign in</span><h2>Welcome back.</h2><p class="auth-subtitle">Two questions and you are in.</p>
            <div class="auth-question-flow" data-auth-flow="passwordLogin">
              <div class="auth-question-progress"><span data-auth-flow-count>1 of 2</span><div><i data-auth-flow-bar></i></div></div>
              <article class="auth-question active" data-auth-question data-required-id="loginEmail" data-required-message="Enter your registered email address.">
                <span class="auth-question-number">Sign in 1</span><h3>What is your email?</h3><p>Use the email registered with your SMEGROW account.</p>
                <label class="auth-question-label" for="loginEmail">Email address</label><input autocomplete="email" id="loginEmail" placeholder="you@example.com" type="email" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="text-link" onclick="showAuth('welcome',1)" type="button">← Back</button><button class="primary" onclick="authQuestionNext('passwordLogin')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question data-required-id="loginPassword" data-required-message="Enter your password.">
                <span class="auth-question-number">Sign in 2</span><h3>What is your password?</h3><p>Your password is only sent through the existing protected login request.</p>
                <label class="auth-question-label" for="loginPassword">Password</label><div class="password-wrap"><input autocomplete="current-password" id="loginPassword" type="password" data-auth-autofocus/><button onclick="togglePassword('loginPassword',this)" type="button">Show</button></div>
                <div class="auth-question-actions auth-question-actions-split"><button class="secondary" onclick="authQuestionBack('passwordLogin')" type="button">← Back</button><button class="primary auth-submit" onclick="loginPassword()" type="button">Sign in →</button></div>
                <button class="text-link auth-question-help" onclick="preparePasswordReset()" type="button">Forgot password?</button>
              </article>
            </div>
          </section>

          <section class="auth-view" id="emailLogin">
            <span class="eyebrow">Email verification</span><h2>Where should we send the code?</h2><p class="auth-subtitle">Enter your registered email. SMEGROW will send the same one-time verification code as before.</p>
            <div class="auth-single-question"><label class="auth-question-label" for="otpEmail">Email address</label><input autocomplete="email" id="otpEmail" placeholder="you@example.com" type="email" data-auth-autofocus/>
              <div class="auth-question-actions"><button class="text-link" onclick="showAuth('welcome',1)" type="button">← Back</button><button class="primary" onclick="requestOtp()" type="button">Send code →</button></div></div>
          </section>

          <section class="auth-view" id="otpVerify">
            <span class="eyebrow">Verification</span><h2>What code did you receive?</h2><p class="auth-subtitle">Enter the verification code sent to <strong id="otpEmailLabel">your email</strong>.</p>
            <div class="auth-single-question"><label class="auth-question-label" for="otpCode">Verification code</label><input autocomplete="one-time-code" class="otp-input" id="otpCode" inputmode="numeric" maxlength="8" placeholder="••••••" data-auth-autofocus/>
              <div class="auth-question-actions"><button class="secondary" onclick="showAuth('emailLogin',1)" type="button">Change email</button><button class="primary" onclick="verifyOtp()" type="button">Verify →</button></div><button class="text-link auth-question-help" onclick="requestOtp()" type="button">Resend code</button></div>
          </section>

          <section class="auth-view" id="passwordResetRequest">
            <span class="eyebrow">Password reset</span><h2>Which account needs a new password?</h2><p class="auth-subtitle">We will send a reset code to your registered email.</p>
            <div class="auth-single-question"><label class="auth-question-label" for="resetEmail">Email address</label><input autocomplete="email" id="resetEmail" placeholder="you@example.com" type="email" data-auth-autofocus/>
              <div class="auth-question-actions"><button class="text-link" onclick="showAuth('passwordLogin',1)" type="button">← Sign in</button><button class="primary" onclick="requestPasswordReset()" type="button">Send reset code →</button></div></div>
          </section>

          <section class="auth-view" id="passwordResetConfirm">
            <span class="eyebrow">Set new password</span><h2>Reset your password.</h2><p class="auth-subtitle">One question at a time: code, new password, then confirmation.</p>
            <div class="auth-question-flow" data-auth-flow="passwordResetConfirm">
              <div class="auth-question-progress"><span data-auth-flow-count>1 of 3</span><div><i data-auth-flow-bar></i></div></div>
              <article class="auth-question active" data-auth-question data-required-id="resetCode" data-required-message="Enter the reset code from your email.">
                <span class="auth-question-number">Reset 1</span><h3>What is your reset code?</h3><label class="auth-question-label" for="resetCode">Reset code</label><input autocomplete="one-time-code" class="otp-input" id="resetCode" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="text-link" onclick="showAuth('passwordResetRequest',1)" type="button">← Request another</button><button class="primary" onclick="authQuestionNext('passwordResetConfirm')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question data-required-id="resetPassword" data-required-message="Enter a new password with at least 8 characters.">
                <span class="auth-question-number">Reset 2</span><h3>Choose your new password.</h3><label class="auth-question-label" for="resetPassword">New password</label><div class="password-wrap"><input autocomplete="new-password" id="resetPassword" type="password" data-auth-autofocus/><button onclick="togglePassword('resetPassword',this)" type="button">Show</button></div>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('passwordResetConfirm')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('passwordResetConfirm')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question data-required-id="resetPasswordConfirm" data-required-message="Confirm your new password.">
                <span class="auth-question-number">Reset 3</span><h3>Confirm your new password.</h3><label class="auth-question-label" for="resetPasswordConfirm">Confirm password</label><div class="password-wrap"><input autocomplete="new-password" id="resetPasswordConfirm" type="password" data-auth-autofocus/><button onclick="togglePassword('resetPasswordConfirm',this)" type="button">Show</button></div>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('passwordResetConfirm')" type="button">← Back</button><button class="primary" onclick="confirmPasswordReset()" type="button">Update password →</button></div>
              </article>
            </div>
          </section>

          <section class="auth-view auth-business-select-view" id="roleSelect">
            <span class="eyebrow">Your businesses</span><h2>Which business do you want to open?</h2><p class="auth-subtitle">Choose a business workspace. Your existing role and permissions will be applied automatically.</p>
            <div class="auth-roles auth-stations auth-business-choice-list" id="roles"></div>
            <button class="auth-create-business-choice" onclick="openCreateBusinessFromStations()" type="button"><span>＋</span><p><b>Create a new business</b><small>Add another SMEGROW workspace</small></p><i>→</i></button>
            <div class="auth-station-foot"><small>You can select another business the next time you sign in.</small><button class="text-link" onclick="logoutTemporary()" type="button">Sign out</button></div>
          </section>

          <section class="auth-view auth-create-business-view" id="createBusiness">
            <span class="eyebrow">Create business</span><h2>Now, tell us about the business.</h2><p class="auth-subtitle">Six short questions. Only the business name and business type are required by the current flow.</p>
            <div class="auth-question-flow" data-auth-flow="createBusiness">
              <div class="auth-question-progress"><span data-auth-flow-count>1 of 6</span><div><i data-auth-flow-bar></i></div></div>
              <article class="auth-question active" data-auth-question data-required-id="businessName" data-required-message="Enter the business name to continue.">
                <span class="auth-question-number">Business 1</span><h3>What is the business name?</h3><p>This is how the workspace will appear throughout SMEGROW.</p><label class="auth-question-label" for="businessName">Business name</label><input id="businessName" placeholder="Your Business Name" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="text-link" id="backToStations" onclick="backToStations()" type="button">← Back</button><button class="primary" onclick="authQuestionNext('createBusiness')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Business 2 · Optional</span><h3>Does it have a registration number?</h3><p>Add it now or leave this empty.</p><label class="auth-question-label" for="businessReg">Registration number</label><input id="businessReg" placeholder="Optional" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('createBusiness')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('createBusiness')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Business 3 · Optional</span><h3>What is the business address?</h3><p>You can complete this later if you do not have the full address now.</p><label class="auth-question-label" for="businessAddress">Address</label><input id="businessAddress" placeholder="Business address" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('createBusiness')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('createBusiness')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Business 4 · Optional</span><h3>What contact number should the business use?</h3><label class="auth-question-label" for="businessContact">Contact number</label><input id="businessContact" placeholder="Optional" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('createBusiness')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('createBusiness')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question" data-auth-question>
                <span class="auth-question-number">Business 5 · Optional</span><h3>Does the business have its own email?</h3><label class="auth-question-label" for="businessEmail">Business email</label><input id="businessEmail" placeholder="business@example.com" type="email" data-auth-autofocus/>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('createBusiness')" type="button">← Back</button><button class="primary" onclick="authQuestionNext('createBusiness')" type="button">Continue →</button></div>
              </article>
              <article class="auth-question auth-question-wide" data-auth-question data-required-id="businessIndustry" data-required-message="Choose the closest business type to continue.">
                <span class="auth-question-number">Business 6</span><h3>What type of business is this?</h3><p>Choose the closest category. These are the same SMEGROW categories used by the existing trained sales model.</p>
                <input id="businessIndustry" type="hidden"/>
                <div class="auth-business-type-field auth-business-type-question"><div class="business-type-field-head"><div><span class="business-type-title">Business type</span><small>Select one category below.</small></div><span class="business-type-model-badge">ML aligned</span></div><div class="business-type-status" id="businessTypeStatus">Loading SMEGROW business types…</div><div class="business-type-groups" id="businessTypeGroups"></div><div class="business-type-selected" id="businessTypeSelected">No business type selected yet.</div></div>
                <div class="auth-question-actions"><button class="secondary" onclick="authQuestionBack('createBusiness')" type="button">← Back</button><button class="primary" onclick="createBusiness()" type="button">Create business →</button></div>
                <button class="text-link auth-question-help" onclick="logoutTemporary()" type="button">Sign out instead</button>
              </article>
            </div>
          </section>
<section class="auth-view auth-plan-view" id="chooseSignupPlan">
<span class="eyebrow">Business created</span>
<h2>Choose a plan for your business</h2>
<p class="auth-subtitle">Your business workspace has been created. Now choose its subscription plan. Plans, prices and included features are loaded directly from the SMEGROW database, and you can manage the plan later from Business Administration → Subscription.</p>
<div class="signup-plan-picker signup-plan-picker-standalone">
<div class="signup-plan-head"><div><span class="eyebrow">Available plans</span><h3>Choose what fits your business</h3><p id="signupPlanDatabaseNote">Loading current plans from SMEGROW…</p></div><div class="signup-cycle-toggle"><button class="active" data-signup-cycle="MONTHLY" type="button">Monthly</button><button data-signup-cycle="ANNUAL" type="button">Annual</button></div></div>
<div class="signup-plan-grid" id="signupPlanGrid"><div class="auth-empty">Loading plans from database…</div></div>
<div class="signup-plan-selected" id="signupPlanSelected">Choose one plan to continue.</div>
</div>
<div class="auth-form-actions">
<button class="secondary" onclick="backFromSignupPlan()" type="button">Sign out</button>
<button class="primary" id="continueSignupPlan" onclick="continueSignupAfterPlan()" type="button">Activate selected plan</button>
</div>
</section>
<section class="auth-view auth-subscription-checkout" id="signupSubscriptionCheckout">
<span class="eyebrow">Subscription checkout</span>
<h2>Activate <span id="signupCheckoutPlanName">your plan</span></h2>
<p class="auth-subtitle">Complete the selected plan for <span id="signupCheckoutBusinessName">your business</span>. You can manage it later only from Business Administration → Subscription.</p>
<div class="signup-checkout-summary"><div><small>Plan</small><b id="signupCheckoutPlan">—</b></div><div><small>Billing</small><b id="signupCheckoutCycle">—</b></div><div><small>Amount</small><b id="signupCheckoutAmount">—</b></div></div>
<div class="signup-checkout-form" id="signupCheckoutForm">
<label>Cardholder name<input autocomplete="cc-name" id="signupCardName" placeholder="Name on card"/></label>
<label class="span2">Card number<input autocomplete="cc-number" id="signupCardNumber" inputmode="numeric" maxlength="23" placeholder="4242 4242 4242 4242"/></label>
<div class="auth-two"><label>Expiry<input autocomplete="cc-exp" id="signupCardExpiry" inputmode="numeric" maxlength="5" placeholder="MM/YY"/></label><label>CVV<input autocomplete="cc-csc" id="signupCardCvv" inputmode="numeric" maxlength="4" placeholder="123" type="password"/></label></div>
<div class="checkout-security-note">🔒 Full card numbers and CVV are not sent to or stored by the SMEGROW backend.</div>
<div class="auth-form-actions"><button class="secondary" id="finishSubscriptionLater" type="button">Finish subscription later</button><button class="primary" id="completeSignupCheckout" type="button">Pay &amp; activate plan</button></div>
</div>
<div class="signup-subscription-success" hidden="" id="signupSubscriptionSuccess"><div class="subscription-success-icon">✓</div><h3 id="signupSubscriptionSuccessTitle">You're subscribed</h3><p id="signupSubscriptionSuccessText">Your plan is active.</p><div id="signupSubscriptionEmailStatus"></div><button class="primary full" id="continueAfterSignupSubscription" type="button">Continue business setup</button></div>
</section>
<section class="auth-view opening-financial-view" id="openingFinancialSetup">
<span class="eyebrow">Business financial guide</span>
<h2>Set the starting position for <span id="openingBusinessName">your business</span></h2>
<p class="auth-subtitle">This one-time owner guide explains the basic accounting ideas, asks for the values you already have, and saves them as the business's opening financial position.</p>
<div class="opening-guide-grid">
<article><b>Assets</b><small>Things the business owns or is owed: cash, bank money, stock, machines, vehicles and customer balances.</small></article>
<article><b>Liabilities</b><small>Amounts the business must pay: loans, supplier balances, taxes and other debts.</small></article>
<article><b>Capital</b><small>Money or value the owner originally invested into the business. Capital is not the same as profit.</small></article>
<article><b>Owner's Equity</b><small>What belongs to the owner after liabilities are deducted from assets: Assets − Liabilities.</small></article>
</div>
<div class="opening-stage-choice">
<label class="opening-choice selected"><input checked="" name="openingBusinessStage" type="radio" value="EXISTING"/><span><b>Existing business</b><small>I already have money, stock, assets or debts.</small></span></label>
<label class="opening-choice"><input name="openingBusinessStage" type="radio" value="NEW"/><span><b>Brand-new business</b><small>I am starting now and mainly have owner capital.</small></span></label>
</div>
<div class="opening-section">
<div class="opening-section-head"><div><span>01</span><h3>Money &amp; balances</h3></div><p>Start with the balances already available when you enter SMEGROW.</p></div>
<div class="auth-two">
<label>Opening date<small class="field-help">The date these starting figures are true.</small><input id="openingDate" type="date"/></label>
<label>Cash on hand (Rs.)<small class="field-help">Physical cash kept by the business.</small><input id="openingCash" min="0" step="0.01" type="number" value="0"/></label>
<label>Bank balance (Rs.)<small class="field-help">Money currently in business bank accounts.</small><input id="openingBank" min="0" step="0.01" type="number" value="0"/></label>
<label>Inventory value (Rs.)<small class="field-help">Estimated value of stock you already own. Item quantities can be added or imported later.</small><input id="openingInventory" min="0" step="0.01" type="number" value="0"/></label>
<label>Customers owe you (Rs.)<small class="field-help">Unpaid customer balances / accounts receivable.</small><input id="openingReceivables" min="0" step="0.01" type="number" value="0"/></label>
<label>Owner capital invested (Rs.)<small class="field-help">Money or value invested by the owner. This is not the same as profit.</small><input id="openingCapital" min="0" step="0.01" type="number" value="0"/></label>
</div>
</div>
<div class="opening-section">
<div class="opening-section-head"><div><span>02</span><h3>Assets the business already owns</h3></div><p>Long-term things the business owns, such as machines, furniture or vehicles.</p></div>
<div class="opening-list" id="openingAssets"></div>
<button class="secondary opening-add-row" id="addOpeningAsset" type="button">＋ Add an asset</button>
</div>
<div class="opening-section">
<div class="opening-section-head"><div><span>03</span><h3>Liabilities / amounts the business owes</h3></div><p>Loans, supplier balances, taxes or other unpaid obligations.</p></div>
<div class="opening-list" id="openingLiabilities"></div>
<button class="secondary opening-add-row" id="addOpeningLiability" type="button">＋ Add a liability</button>
</div>
<div class="opening-summary">
<div class="opening-summary-title"><span class="eyebrow">Live financial position</span><h3>Assets = Liabilities + Owner's Equity</h3><p>SMEGROW calculates equity from what the business owns minus what it owes.</p></div>
<div class="opening-equation">
<article><small>Total assets</small><strong id="openingTotalAssets">Rs. 0.00</strong></article><span>=</span>
<article><small>Total liabilities</small><strong id="openingTotalLiabilities">Rs. 0.00</strong></article><span>+</span>
<article><small>Owner's equity</small><strong id="openingOwnerEquity">Rs. 0.00</strong></article>
</div>
<div class="opening-capital-bridge"><span>Owner capital <b id="openingCapitalSummary">Rs. 0.00</b></span><span>Retained profit / (loss) <b id="openingRetainedSummary">Rs. 0.00</b></span></div>
<p class="opening-explain">For an existing business, the difference between current equity and original owner capital represents accumulated profit or loss.</p>
</div>
<div class="auth-form-actions opening-actions">
<button class="secondary" id="skipOpeningFinancialSetup" type="button">I’ll enter these values later</button>
<button class="primary" id="saveOpeningFinancialSetup" type="button">Save &amp; continue to business</button>
</div>
</section>
          <div class="auth-security-note"><span>●</span><p>Session tokens are used for protected requests. Browser-supplied business IDs or roles are not treated as identity proof.</p></div>
</section>
</main>
</div>
`,
  scripts: ['theme.js','permission.js','core.js','auth.js'],
};
