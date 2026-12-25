document.addEventListener("DOMContentLoaded", () => {
  if (HotelAPI.getAccessToken()) {
    window.location.href = "/dashboard/";
    return;
  }

  const form = document.getElementById("signup-form");
  const errorBox = document.getElementById("signup-error");
  const submitBtn = document.getElementById("signup-submit");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorBox.classList.add("d-none");

    const payload = {
      business_name: document.getElementById("su-business-name").value.trim(),
      business_address: document.getElementById("su-business-address").value.trim(),
      business_phone: document.getElementById("su-business-phone").value.trim(),
      first_name: document.getElementById("su-first").value.trim(),
      last_name: document.getElementById("su-last").value.trim(),
      username: document.getElementById("su-username").value.trim(),
      email: document.getElementById("su-email").value.trim(),
      phone: document.getElementById("su-business-phone").value.trim(),
      password: document.getElementById("su-password").value,
      confirm_password: document.getElementById("su-confirm").value,
    };

    if (!payload.business_name || !payload.username || !payload.password) {
      errorBox.textContent = "Business name, username, and password are required.";
      errorBox.classList.remove("d-none");
      return;
    }
    if (payload.password !== payload.confirm_password) {
      errorBox.textContent = "Passwords do not match.";
      errorBox.classList.remove("d-none");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Setting up workspace...';

    try {
      const data = await HotelAPI.post("/api/v1/accounts/register/", payload);
      HotelAPI.setSession(data.access, data.refresh, data.user);
      window.location.href = "/dashboard/";
    } catch (err) {
      errorBox.textContent = err.message || "Could not create business workspace.";
      errorBox.classList.remove("d-none");
      submitBtn.disabled = false;
      submitBtn.innerHTML = '<i class="bi bi-building-check me-1"></i> Create Business Workspace';
    }
  });
});
