/**
 * Client-side auth guard, user badge population, role visibility,
 * responsive mobile drawer & desktop collapsible sidebar, and logout handler.
 */
window.HotelAuth = (function () {
  const SIDEBAR_PREF_KEY = "hf_desktop_sidebar_collapsed";

  async function requireAuth() {
    const token = HotelAPI.getAccessToken();
    if (!token) {
      window.location.href = "/login/";
      return null;
    }
    try {
      const user = await HotelAPI.get("/api/v1/accounts/me/");
      HotelAPI.setSession(null, null, user);
      applyUserUI(user);
      return user;
    } catch {
      HotelAPI.clearSession();
      window.location.href = "/login/";
      return null;
    }
  }

  const DEFAULT_LOGO_URL = "/static/img/platform-logo.svg";

  function applyBusinessBranding(business) {
    if (!business) return;
    const bizName = business.name || "HotelFinance";
    const logoUrl = business.logo_url || DEFAULT_LOGO_URL;

    const brandNameEl = document.getElementById("hf-brand-name");
    if (brandNameEl) brandNameEl.textContent = bizName;

    const brandLogoEl = document.getElementById("hf-brand-logo");
    if (brandLogoEl) {
      brandLogoEl.src = logoUrl;
      brandLogoEl.alt = `${bizName} Logo`;
    }

    const topbarLogoEl = document.getElementById("hf-topbar-logo");
    if (topbarLogoEl) {
      topbarLogoEl.src = logoUrl;
      topbarLogoEl.alt = bizName;
    }

    const faviconEl = document.getElementById("hf-favicon");
    if (faviconEl) {
      faviconEl.href = logoUrl;
      faviconEl.type = logoUrl.endsWith(".svg") ? "image/svg+xml" : "image/png";
    }

    const pageTitle = document.body ? document.body.dataset.pageTitle : "";
    if (pageTitle) {
      document.title = `${pageTitle} | ${bizName}`;
    }
  }

  function applyUserUI(user) {
    const displayName = user.full_name || user.username;
    const roleLabel = user.role_display || user.role;
    const badgeClass = `badge ${user.role === "ADMIN" ? "text-bg-primary" : "text-bg-secondary"}`;

    if (user.business) {
      applyBusinessBranding(user.business);
    }

    const nameEl = document.getElementById("hf-user-name");
    const roleEl = document.getElementById("hf-user-role");
    if (nameEl) nameEl.textContent = displayName;
    if (roleEl) {
      roleEl.textContent = roleLabel;
      roleEl.className = badgeClass;
    }

    const mobNameEl = document.getElementById("hf-mobile-user-name");
    const mobRoleEl = document.getElementById("hf-mobile-user-role");
    if (mobNameEl) mobNameEl.textContent = displayName;
    if (mobRoleEl) {
      mobRoleEl.textContent = roleLabel;
      mobRoleEl.className = `${badgeClass} mt-1`;
    }

    // Hide Admin-only navigation/elements for non-admin staff
    document.querySelectorAll("[data-admin-only]").forEach((el) => {
      if (user.role === "ADMIN") {
        el.classList.remove("d-none");
      } else {
        el.classList.add("d-none");
      }
    });
  }

  async function logout() {
    const refresh = HotelAPI.getRefreshToken();
    try {
      if (refresh) {
        await HotelAPI.post("/api/v1/accounts/logout/", { refresh });
      }
    } catch {
      // Ignore network/token errors on logout; always clear local session
    } finally {
      HotelAPI.clearSession();
      window.location.href = "/login/";
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const cachedUser = HotelAPI.getCurrentUser();
    if (cachedUser && cachedUser.business) {
      applyBusinessBranding(cachedUser.business);
    }

    const logoutBtn = document.getElementById("hf-logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", (e) => {
        e.preventDefault();
        logout();
      });
    }

    // Mobile drawer controls
    const sidebar = document.getElementById("hf-sidebar");
    const backdrop = document.getElementById("hf-sidebar-backdrop");
    const sidebarToggle = document.getElementById("hf-sidebar-toggle");
    const sidebarClose = document.getElementById("hf-sidebar-close");

    function openMobileSidebar() {
      if (!sidebar) return;
      sidebar.classList.add("open");
      if (backdrop) backdrop.classList.add("show");
      document.body.classList.add("hf-no-scroll");
    }

    function closeMobileSidebar() {
      if (!sidebar) return;
      sidebar.classList.remove("open");
      if (backdrop) backdrop.classList.remove("show");
      document.body.classList.remove("hf-no-scroll");
    }

    if (sidebarToggle) {
      sidebarToggle.addEventListener("click", () => {
        if (sidebar.classList.contains("open")) closeMobileSidebar();
        else openMobileSidebar();
      });
    }
    if (sidebarClose) sidebarClose.addEventListener("click", closeMobileSidebar);
    if (backdrop) backdrop.addEventListener("click", closeMobileSidebar);

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeMobileSidebar();
    });

    if (sidebar) {
      sidebar.querySelectorAll(".nav-link").forEach((link) => {
        link.addEventListener("click", () => {
          if (window.innerWidth < 992) closeMobileSidebar();
        });
      });
    }

    window.addEventListener("resize", () => {
      if (window.innerWidth >= 992) closeMobileSidebar();
    });

    // Desktop collapsible sidebar toggle (persisted)
    const desktopToggle = document.getElementById("hf-desktop-sidebar-toggle");
    if (localStorage.getItem(SIDEBAR_PREF_KEY) === "1") {
      document.body.classList.add("hf-sidebar-collapsed");
    }
    if (desktopToggle) {
      desktopToggle.addEventListener("click", () => {
        const collapsed = document.body.classList.toggle("hf-sidebar-collapsed");
        localStorage.setItem(SIDEBAR_PREF_KEY, collapsed ? "1" : "0");
      });
    }
  });

  return { requireAuth, logout, applyBusinessBranding };
})();
