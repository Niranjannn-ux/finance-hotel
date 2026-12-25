document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  if (user.role !== "ADMIN") {
    document.getElementById("admin-denied").classList.remove("d-none");
    return;
  }
  document.getElementById("admin-content").classList.remove("d-none");

  const bizForm = document.getElementById("business-profile-form");
  const bizLogoPreview = document.getElementById("biz-logo-preview");
  const bizLogoInput = document.getElementById("biz-logo-file");
  const form = document.getElementById("user-create-form");
  const usersTbody = document.getElementById("users-tbody");
  const auditTbody = document.getElementById("audit-tbody");

  function populateBusinessForm(biz) {
    if (!biz) return;
    document.getElementById("biz-name").value = biz.name || "";
    document.getElementById("biz-address").value = biz.address || "";
    document.getElementById("biz-phone").value = biz.phone || "";
    document.getElementById("biz-slug-badge").textContent = biz.slug ? `Workspace: ${biz.slug}` : "";
    if (biz.logo_url) {
      bizLogoPreview.src = biz.logo_url;
    }
  }

  async function loadBusinessProfile() {
    try {
      const biz = await HotelAPI.get("/api/v1/accounts/business/");
      populateBusinessForm(biz);
    } catch (err) {
      if (user.business) populateBusinessForm(user.business);
    }
  }

  if (bizLogoInput) {
    bizLogoInput.addEventListener("change", () => {
      const file = bizLogoInput.files && bizLogoInput.files[0];
      if (file) {
        bizLogoPreview.src = URL.createObjectURL(file);
      }
    });
  }

  if (bizForm) {
    bizForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const saveBtn = document.getElementById("biz-save-btn");
      saveBtn.disabled = true;
      try {
        const fd = new FormData();
        fd.append("name", document.getElementById("biz-name").value.trim());
        fd.append("address", document.getElementById("biz-address").value.trim());
        fd.append("phone", document.getElementById("biz-phone").value.trim());
        if (bizLogoInput && bizLogoInput.files && bizLogoInput.files[0]) {
          fd.append("logo", bizLogoInput.files[0]);
        }
        const updatedBiz = await HotelAPI.patchFormData("/api/v1/accounts/business/", fd);
        populateBusinessForm(updatedBiz);
        if (bizLogoInput) bizLogoInput.value = "";
        const cached = HotelAPI.getCurrentUser() || user;
        cached.business = updatedBiz;
        HotelAPI.setSession(null, null, cached);
        HotelAuth.applyBusinessBranding(updatedBiz);
        HotelAPI.showToast("Business profile & branding updated.");
      } catch (err) {
        HotelAPI.showToast(err.message, "danger");
      } finally {
        saveBtn.disabled = false;
      }
    });
  }

  async function loadUsers() {
    try {
      const data = await HotelAPI.get("/api/v1/accounts/users/?page_size=100");
      const rows = data.results || [];
      usersTbody.innerHTML = rows
        .map(
          (u) => `
          <tr>
            <td class="fw-semibold">${HotelAPI.escapeHtml(u.username)}<div class="small text-muted fw-normal">${HotelAPI.escapeHtml(u.full_name)} • ${HotelAPI.escapeHtml(u.email || "—")}</div></td>
            <td><span class="badge ${u.role === "ADMIN" ? "text-bg-primary" : "text-bg-secondary"}">${HotelAPI.escapeHtml(u.role_display)}</span></td>
            <td>${u.is_active ? '<span class="badge text-bg-success">Active</span>' : '<span class="badge text-bg-danger">Inactive</span>'}</td>
            <td class="text-end">
              ${
                u.id === user.id
                  ? '<span class="text-muted small">Current</span>'
                  : u.is_active
                  ? `<button class="btn btn-outline-danger btn-sm deactivate-u-btn" data-id="${u.id}">Deactivate</button>`
                  : `<button class="btn btn-outline-success btn-sm activate-u-btn" data-id="${u.id}">Activate</button>`
              }
            </td>
          </tr>`
        )
        .join("");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  async function loadAuditLogs() {
    try {
      const data = await HotelAPI.get("/api/v1/audit-logs/?page_size=30");
      const rows = data.results || [];
      auditTbody.innerHTML = rows.length
        ? rows
            .map(
              (a) => `
              <tr>
                <td class="text-nowrap">${HotelAPI.escapeHtml(new Date(a.timestamp).toLocaleString())}</td>
                <td>${HotelAPI.escapeHtml(a.user_display)}</td>
                <td><span class="badge text-bg-light border">${HotelAPI.escapeHtml(a.action)}</span></td>
                <td>${HotelAPI.escapeHtml(a.model_name)} #${HotelAPI.escapeHtml(a.object_id)}</td>
                <td class="text-muted">${HotelAPI.escapeHtml(a.reason || (a.new_data ? JSON.stringify(a.new_data).slice(0, 110) : "—"))}</td>
              </tr>`
            )
            .join("")
        : '<tr><td colspan="5" class="text-center text-muted py-3">No audit entries yet.</td></tr>';
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await HotelAPI.post("/api/v1/accounts/users/", {
        username: document.getElementById("u-username").value.trim(),
        first_name: document.getElementById("u-first").value.trim(),
        last_name: document.getElementById("u-last").value.trim(),
        email: document.getElementById("u-email").value.trim(),
        role: document.getElementById("u-role").value,
        phone: document.getElementById("u-phone").value.trim(),
        password: document.getElementById("u-password").value,
      });
      HotelAPI.showToast("User created successfully.");
      form.reset();
      await Promise.all([loadUsers(), loadAuditLogs()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  usersTbody.addEventListener("click", async (e) => {
    const deact = e.target.closest(".deactivate-u-btn");
    const act = e.target.closest(".activate-u-btn");
    try {
      if (deact) {
        await HotelAPI.del(`/api/v1/accounts/users/${deact.dataset.id}/`);
        HotelAPI.showToast("User deactivated.");
        await Promise.all([loadUsers(), loadAuditLogs()]);
      } else if (act) {
        await HotelAPI.patch(`/api/v1/accounts/users/${act.dataset.id}/`, { is_active: true });
        HotelAPI.showToast("User reactivated.");
        await Promise.all([loadUsers(), loadAuditLogs()]);
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  document.getElementById("audit-refresh-btn").addEventListener("click", loadAuditLogs);
  await Promise.all([loadBusinessProfile(), loadUsers(), loadAuditLogs()]);
});
