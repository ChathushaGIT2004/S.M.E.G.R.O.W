window.SMETheme = (() => {
  const STORAGE_KEY = "smegrow_theme";
  const REGISTRY_URL = "/assets/themes/themes.json";
  const LINK_ID = "smegrow-theme-css";
  let registry = null;
  let currentTheme = null;

  const migrations = {
    light: "white",
    dark: "black",
    midnight: "black",
    bluegreen: "darkblue"
  };

  async function loadRegistry() {
    if (registry) return registry;

    const response = await fetch(REGISTRY_URL, { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`Unable to load ${REGISTRY_URL} (${response.status})`);
    }

    registry = await response.json();
    return registry;
  }

  function exists(id) {
    return Boolean(registry?.themes?.[id]);
  }

  function normalize(id) {
    if (exists(id)) return id;
    if (migrations[id] && exists(migrations[id])) return migrations[id];
    return registry?.defaultTheme || registry?.themeOrder?.[0] || "darkblue";
  }

  function stylesheetLink() {
    let link = document.getElementById(LINK_ID);

    if (!link) {
      link = document.createElement("link");
      link.id = LINK_ID;
      link.rel = "stylesheet";
      document.head.appendChild(link);
    }

    return link;
  }

  function updateButtons(id) {
    const theme = registry?.themes?.[id];
    if (!theme) return;

    document.querySelectorAll(
      '[data-action="theme"], .theme-cycle, .auth-theme, .auth-mobile-theme'
    ).forEach(button => {
      button.textContent = theme.icon || "◐";
      button.title = `Theme: ${theme.name} — click to change`;
      button.setAttribute(
        "aria-label",
        `Change theme. Current theme: ${theme.name}`
      );
    });
  }

  function loadStylesheet(theme) {
    return new Promise((resolve, reject) => {
      const link = stylesheetLink();
      const target = new URL(theme.css, document.baseURI).href;

      if (link.href === target && link.sheet) {
        resolve();
        return;
      }

      link.onload = () => {
        link.onload = null;
        link.onerror = null;
        resolve();
      };

      link.onerror = () => {
        link.onload = null;
        link.onerror = null;
        reject(new Error(`Unable to load theme stylesheet: ${theme.css}`));
      };

      link.href = theme.css;
    });
  }

  async function applyTheme(id) {
    if (!registry) await loadRegistry();

    id = normalize(id);
    const theme = registry.themes[id];

    // Load the stylesheet first, then activate its data-theme selectors.
    await loadStylesheet(theme);

    document.documentElement.dataset.theme = id;
    document.documentElement.style.colorScheme = theme.colorScheme || "dark";
    localStorage.setItem(STORAGE_KEY, id);
    currentTheme = id;
    updateButtons(id);

    window.dispatchEvent(
      new CustomEvent("smegrow:theme-changed", {
        detail: { id, name: theme.name }
      })
    );
  }

  async function cycleTheme() {
    if (!registry) await loadRegistry();

    const order = (registry.themeOrder || []).filter(exists);
    if (!order.length) return;

    const current = normalize(
      currentTheme ||
      document.documentElement.dataset.theme ||
      localStorage.getItem(STORAGE_KEY)
    );

    const next = order[(order.indexOf(current) + 1) % order.length];
    await applyTheme(next);
  }

  function availableThemes() {
    if (!registry) return [];

    return (registry.themeOrder || [])
      .filter(exists)
      .map(id => ({ id, ...registry.themes[id] }));
  }

  async function init() {
    await loadRegistry();

    const saved = localStorage.getItem(STORAGE_KEY);
    const initial = normalize(saved || registry.defaultTheme);
    await applyTheme(initial);

    return initial;
  }

  return {
    init,
    applyTheme,
    cycleTheme,
    availableThemes,
    getCurrentTheme: () => currentTheme
  };
})();

window.SME_THEME_READY = window.SMETheme.init().catch(error => {
  console.error("SMEGROW theme initialization failed:", error);
});
