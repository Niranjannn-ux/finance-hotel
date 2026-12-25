document.addEventListener("DOMContentLoaded", () => {
  // If user already has an active session, offer direct "Open Dashboard" buttons while keeping the Landing Page visible
  if (HotelAPI.getAccessToken()) {
    const navGuest = document.getElementById("nav-auth-guest");
    const navUser = document.getElementById("nav-auth-user");
    if (navGuest) navGuest.classList.add("d-none");
    if (navUser) navUser.classList.remove("d-none");

    const heroPrimary = document.getElementById("hero-primary-cta");
    if (heroPrimary) {
      heroPrimary.href = "/dashboard/";
      heroPrimary.innerHTML = '<i class="bi bi-speedometer2 me-2"></i>Open Dashboard';
    }
    const heroSignup = document.getElementById("hero-signup-cta");
    if (heroSignup) heroSignup.classList.add("d-none");

    const ctaSignin = document.getElementById("cta-signin-btn");
    if (ctaSignin) {
      ctaSignin.href = "/dashboard/";
      ctaSignin.innerHTML = '<i class="bi bi-speedometer2 me-2"></i>Go to Dashboard';
    }
    const ctaSignup = document.getElementById("cta-signup-btn");
    if (ctaSignup) ctaSignup.classList.add("d-none");
  }
});
