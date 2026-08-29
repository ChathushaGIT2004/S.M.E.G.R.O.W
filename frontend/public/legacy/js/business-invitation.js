(() => {
  const qs = new URLSearchParams(window.location.search);
  const token = qs.get("token") || "";

  const box = document.getElementById("inviteContent");

  const esc = (value = "") =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (char) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#039;",
        })[char]
    );

  // =========================================================
  // MEDIA URL
  // =========================================================

  function media(url) {
    if (!url) return "";

    // Already absolute
    if (/^https?:\/\//i.test(url)) {
      return url;
    }

    // Backend media route is already proxied separately
    if (url.startsWith("/media/")) {
      return url;
    }

    // Already a public URL
    if (url.startsWith("/public/")) {
      return url;
    }

    return url.startsWith("/") ? url : `/${url}`;
  }

  // =========================================================
  // PUBLIC REQUEST
  // =========================================================

  async function request(path, options = {}) {
    /*
     * IMPORTANT:
     * Invitation endpoints are PUBLIC.
     *
     * Do NOT use apiFetch().
     * Do NOT send Authorization.
     * Do NOT send Permission.
     *
     * Correct URL:
     *
     * /public/business-invitations/{token}
     */

    const headers = {
      Accept: "application/json",
      ...(options.headers || {}),
    };

    if (
      options.body !== undefined &&
      !(options.body instanceof FormData) &&
      !headers["Content-Type"]
    ) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(path, {
      ...options,
      headers,
    });

    const text = await response.text();

    let body = {};

    try {
      body = text ? JSON.parse(text) : {};
    } catch {
      body = {
        message: text || `Request failed (${response.status})`,
      };
    }

    if (!response.ok || body?.success === false) {
      const detail = body?.detail;

      const message =
        typeof detail === "string"
          ? detail
          : detail?.message ||
            body?.message ||
            body?.error ||
            `Request failed (${response.status})`;

      const error = new Error(String(message));
      error.status = response.status;
      error.payload = body;

      throw error;
    }

    return body?.data ?? body;
  }

  // =========================================================
  // INVALID TOKEN UI
  // =========================================================

  function showInvalidInvitation() {
    if (!box) return;

    box.innerHTML = `
      <div class="invite-error">
        <h2>Invalid invitation</h2>
        <p>
          This invitation link does not contain a valid invitation token.
        </p>

        <div class="invite-actions">
          <a class="primary" href="/login">
            Go to SMEGROW Login
          </a>
        </div>
      </div>
    `;
  }

  // =========================================================
  // LOAD INVITATION
  // =========================================================

  async function load() {
    if (!box) {
      console.error(
        "SMEGROW invitation page: #inviteContent element was not found."
      );
      return;
    }

    if (!token) {
      showInvalidInvitation();
      return;
    }

    box.innerHTML = `
      <div class="invite-loading">
        <img
          src="/assets/logo.png"
          alt="SMEGROW"
        />

        <h2>Loading invitation…</h2>

        <p>
          Verifying your SMEGROW business invitation.
        </p>
      </div>
    `;

    try {
      /*
       * CORRECT:
       *
       * /public/business-invitations/TOKEN
       *
       * NOT:
       *
       * /public/public/business-invitations/TOKEN
       */

      const data = await request(
        `/public/business-invitations/${encodeURIComponent(token)}`
      );

      renderInvitation(data);
    } catch (error) {
      console.error("Invitation loading failed:", error);

      renderError(error);
    }
  }

  // =========================================================
  // RENDER INVITATION
  // =========================================================

  function renderInvitation(data) {
    if (!box) return;

    const businessName =
      data?.business_name || "this business";

    const inviteeName =
      data?.invitee_name || "there";

    const role =
      data?.role || "MEMBER";

    const email =
      data?.email || "";

    const status =
      data?.status || "PENDING";

    let expiry = "Not specified";

    if (data?.expires_at) {
      try {
        expiry = new Date(
          data.expires_at
        ).toLocaleString();
      } catch {
        expiry = String(data.expires_at);
      }
    }

    const logo = data?.business_logo_url
      ? `
        <img
          class="business-logo"
          src="${esc(media(data.business_logo_url))}"
          alt="${esc(businessName)} logo"
        />
      `
      : `
        <img
          class="business-logo"
          src="/assets/logo.png"
          alt="SMEGROW"
        />
      `;

    const alreadyAccepted =
      data?.already_accepted === true ||
      String(status).toUpperCase() === "ACCEPTED";

    box.innerHTML = `
      <div class="invite-hero">

        ${logo}

        <span class="invite-role">
          ${esc(role)}
        </span>

        <h1>
          Join ${esc(businessName)}
        </h1>

        <p>
          Hello ${esc(inviteeName)}.
          You have been invited to join
          <b>${esc(businessName)}</b>
          in SMEGROW as a
          <b>${esc(String(role).toLowerCase())}</b>.
        </p>

      </div>

      <div class="invite-details">

        <div>
          <span>Email</span>
          <b>${esc(email)}</b>
        </div>

        <div>
          <span>Role</span>
          <b>${esc(role)}</b>
        </div>

        <div>
          <span>Status</span>
          <b>${esc(status)}</b>
        </div>

        <div>
          <span>Expires</span>
          <b>${esc(expiry)}</b>
        </div>

      </div>

      <div class="invite-actions">

        ${
          alreadyAccepted
            ? `
              <a
                class="primary"
                href="/login"
              >
                Go to SMEGROW Login
              </a>
            `
            : `
              <button
                type="button"
                class="primary"
                id="acceptInvite"
              >
                Accept Invitation
              </button>
            `
        }

      </div>
    `;

    const acceptButton =
      document.getElementById("acceptInvite");

    if (acceptButton) {
      acceptButton.addEventListener(
        "click",
        accept
      );
    }
  }

  // =========================================================
  // ACCEPT INVITATION
  // =========================================================

  async function accept() {
    const button =
      document.getElementById("acceptInvite");

    if (button) {
      button.disabled = true;
      button.textContent =
        "Accepting invitation…";
    }

    try {
      const data = await request(
        `/public/business-invitations/${encodeURIComponent(
          token
        )}/accept`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );

      const businessName =
        data?.business_name ||
        "the business";

      const role =
        data?.role || "MEMBER";

      const email =
        data?.email || "";

      const loginUrl =
        data?.login_url || "/login";

      box.innerHTML = `
        <div class="invite-hero">

          <div class="success-mark">
            ✓
          </div>

          <h1>
            Invitation accepted
          </h1>

          <p>
            You are now a
            <b>${esc(
              String(role).toLowerCase()
            )}</b>
            of
            <b>${esc(businessName)}</b>.
          </p>

          ${
            email
              ? `
                <p>
                  Sign in using
                  <b>${esc(email)}</b>.
                </p>
              `
              : ""
          }

          <p>
            You can now continue to
            SMEGROW and access the features
            assigned to your business role.
          </p>

        </div>

        <div class="invite-actions">

          <a
            class="primary"
            href="${esc(loginUrl)}"
          >
            Sign in to SMEGROW
          </a>

        </div>
      `;
    } catch (error) {
      console.error(
        "Invitation acceptance failed:",
        error
      );

      if (button) {
        button.disabled = false;
        button.textContent =
          "Accept Invitation";
      }

      alert(
        error?.message ||
          "Unable to accept invitation."
      );
    }
  }

  // =========================================================
  // ERROR UI
  // =========================================================

  function renderError(error) {
    if (!box) return;

    const status = error?.status;

    let title = "Invitation unavailable";

    let message =
      error?.message ||
      "Unable to load this invitation.";

    if (status === 404) {
      title = "Invitation not found";

      message =
        "This invitation does not exist or the link is incorrect.";
    }

    if (status === 410) {
      title = "Invitation expired";

      message =
        "This invitation has expired. Ask the business owner to send a new invitation.";
    }

    if (status === 409) {
      title = "Invitation already used";

      message =
        error?.message ||
        "This invitation has already been accepted.";
    }

    if (status === 401) {
      /*
       * A PUBLIC invitation endpoint should not return this.
       *
       * If you see this after fixing the URL,
       * the backend invitation route is still protected.
       */

      title =
        "Invitation authentication error";

      message =
        "The invitation API is incorrectly requiring authentication. The /public/business-invitations endpoint must be public.";
    }

    if (status === 403) {
      title = "Invitation unavailable";

      message =
        error?.message ||
        "This invitation cannot be accessed.";
    }

    box.innerHTML = `
      <div class="invite-error">

        <h2>
          ${esc(title)}
        </h2>

        <p>
          ${esc(message)}
        </p>

        <div class="invite-actions">

          <button
            type="button"
            class="primary"
            id="retryInvitation"
          >
            Try again
          </button>

          <a
            href="/login"
          >
            Go to login
          </a>

        </div>

      </div>
    `;

    document
      .getElementById("retryInvitation")
      ?.addEventListener(
        "click",
        load
      );
  }

  // =========================================================
  // START
  // =========================================================

  load();
})();