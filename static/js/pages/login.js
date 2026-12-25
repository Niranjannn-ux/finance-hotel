document.addEventListener("DOMContentLoaded", () => {
  if (HotelAPI.getAccessToken()) {
    window.location.href = "/dashboard/";
    return;
  }

  const form = document.getElementById("login-form");
  const errorBox = document.getElementById("login-error");
  const submitBtn = document.getElementById("login-submit");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorBox.classList.add("d-none");

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    if (!username || !password) {
      errorBox.textContent = "Please enter both username and password.";
      errorBox.classList.remove("d-none");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Signing in...';

    try {
      const data = await HotelAPI.post("/api/v1/accounts/login/", { username, password });
      HotelAPI.setSession(data.access, data.refresh, data.user);
      window.location.href = "/dashboard/";
    } catch (err) {
      errorBox.textContent = err.message || "Invalid credentials.";
      errorBox.classList.remove("d-none");
      submitBtn.disabled = false;
      submitBtn.innerHTML = '<i class="bi bi-box-arrow-in-right me-1"></i> Sign In';
    }
  });
});
