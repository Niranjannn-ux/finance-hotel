/**
 * Shared REST API client with JWT auth, automatic token refresh,
 * Indian Rupee formatting, and UI toast notifications.
 */
window.HotelAPI = (function () {
  const ACCESS_KEY = "hf_access_token";
  const REFRESH_KEY = "hf_refresh_token";
  const USER_KEY = "hf_current_user";

  function getAccessToken() {
    return localStorage.getItem(ACCESS_KEY);
  }

  function getRefreshToken() {
    return localStorage.getItem(REFRESH_KEY);
  }

  function getCurrentUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function setSession(access, refresh, user) {
    if (access) localStorage.setItem(ACCESS_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(USER_KEY);
  }

  function todayISO() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function formatINR(value) {
    const num = Number(value || 0);
    if (Number.isNaN(num)) return "₹0.00";
    const sign = num < 0 ? "-" : "";
    const formatted = Math.abs(num).toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    return `${sign}₹${formatted}`;
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function generateRequestId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }

  function showToast(message, type = "success") {
    const container = document.getElementById("hf-toast-container");
    if (!container) return;
    const colorMap = {
      success: "text-bg-success",
      danger: "text-bg-danger",
      warning: "text-bg-warning",
      info: "text-bg-info",
    };
    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center border-0 mb-2 ${colorMap[type] || "text-bg-dark"}`;
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">${escapeHtml(message)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>
    `;
    container.appendChild(toastEl);
    const toast = new bootstrap.Toast(toastEl, { delay: 4000 });
    toast.show();
    toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
  }

  function extractErrorMessage(data, fallback = "Request failed.") {
    if (!data) return fallback;
    if (typeof data === "string") return data;
    if (data.detail) return data.detail;
    const parts = [];
    for (const [k, v] of Object.entries(data)) {
      if (Array.isArray(v)) {
        parts.push(`${k}: ${v.join(", ")}`);
      } else if (typeof v === "string") {
        parts.push(`${k}: ${v}`);
      }
    }
    return parts.length ? parts.join(" | ") : fallback;
  }

  async function refreshAccessToken() {
    const refresh = getRefreshToken();
    if (!refresh) return false;
    const resp = await fetch("/api/v1/accounts/token/refresh/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!resp.ok) {
      clearSession();
      return false;
    }
    const data = await resp.json();
    setSession(data.access, data.refresh || refresh, null);
    return true;
  }

  async function request(url, options = {}, retry = true) {
    const isFormData = options.body instanceof FormData;
    const defaultHeaders = isFormData ? {} : { "Content-Type": "application/json" };
    const headers = Object.assign(defaultHeaders, options.headers || {});
    const token = getAccessToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const resp = await fetch(url, { ...options, headers });

    if (resp.status === 401 && retry && getRefreshToken()) {
      const refreshed = await refreshAccessToken();
      if (refreshed) {
        return request(url, options, false);
      }
      clearSession();
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = "/login/";
      }
      throw new Error("Session expired. Please sign in again.");
    }

    if (resp.status === 204) return null;

    let data = null;
    const contentType = resp.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await resp.json();
    } else {
      data = await resp.text();
    }

    if (!resp.ok) {
      const msg = extractErrorMessage(data, `Error ${resp.status}`);
      const err = new Error(msg);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async function fetchBlob(url, retry = true) {
    const headers = {};
    const token = getAccessToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    const resp = await fetch(url, { method: "GET", headers });
    if (resp.status === 401 && retry && getRefreshToken()) {
      const refreshed = await refreshAccessToken();
      if (refreshed) return fetchBlob(url, false);
      clearSession();
      window.location.href = "/login/";
      throw new Error("Session expired. Please sign in again.");
    }
    if (!resp.ok) {
      throw new Error(`Export failed (${resp.status}).`);
    }
    return resp.blob();
  }

  function saveBlobAsFile(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  async function shareFileOrDownload({ blob, filename, mimeType, title, text }) {
    const file = new File([blob], filename, { type: mimeType });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title, text });
        return "shared";
      } catch (err) {
        if (err && err.name === "AbortError") return "cancelled";
      }
    }
    saveBlobAsFile(blob, filename);
    return "downloaded";
  }

  return {
    getAccessToken,
    getRefreshToken,
    getCurrentUser,
    setSession,
    clearSession,
    todayISO,
    formatINR,
    escapeHtml,
    generateRequestId,
    showToast,
    fetchBlob,
    saveBlobAsFile,
    shareFileOrDownload,
    get: (url) => request(url, { method: "GET" }),
    post: (url, body) => request(url, { method: "POST", body: JSON.stringify(body) }),
    put: (url, body) => request(url, { method: "PUT", body: JSON.stringify(body) }),
    patch: (url, body) => request(url, { method: "PATCH", body: JSON.stringify(body) }),
    patchFormData: (url, formData) => request(url, { method: "PATCH", body: formData }),
    del: (url, body) =>
      request(url, {
        method: "DELETE",
        body: body ? JSON.stringify(body) : undefined,
      }),
  };
})();
