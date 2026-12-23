document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const form = document.getElementById("inc-cat-form");
  const tbody = document.getElementById("ic-tbody");
  const searchInput = document.getElementById("ic-search");

  async function loadSources() {
    const q = searchInput.value.trim();
    const url = `/api/v1/income-categories/?page_size=100${q ? "&search=" + encodeURIComponent(q) : ""}`;
    try {
      const data = await HotelAPI.get(url);
      const rows = data.results || [];
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="3" class="text-center text-muted py-4">No income sources found.</td></tr>';
        return;
      }
      tbody.innerHTML = rows
        .map(
          (c) => `
          <tr>
            <td class="fw-semibold">${HotelAPI.escapeHtml(c.name)}<div class="small text-muted fw-normal">${HotelAPI.escapeHtml(c.description || "")}</div></td>
            <td>${c.is_active ? '<span class="badge text-bg-success">Active</span>' : '<span class="badge text-bg-secondary">Inactive</span>'}</td>
            <td class="text-end">
              ${
                c.is_active
                  ? `<button class="btn btn-outline-danger btn-sm deactivate-ic-btn" data-id="${c.id}">Deactivate</button>`
                  : `<button class="btn btn-outline-success btn-sm reactivate-ic-btn" data-id="${c.id}">Activate</button>`
              }
            </td>
          </tr>`
        )
        .join("");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await HotelAPI.post("/api/v1/income-categories/", {
        name: document.getElementById("ic-name").value.trim(),
        description: document.getElementById("ic-desc").value.trim(),
      });
      HotelAPI.showToast("Income source saved.");
      form.reset();
      await loadSources();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  tbody.addEventListener("click", async (e) => {
    const deact = e.target.closest(".deactivate-ic-btn");
    const react = e.target.closest(".reactivate-ic-btn");
    try {
      if (deact) {
        await HotelAPI.del(`/api/v1/income-categories/${deact.dataset.id}/`);
        HotelAPI.showToast("Income source deactivated.");
        await loadSources();
      } else if (react) {
        await HotelAPI.patch(`/api/v1/income-categories/${react.dataset.id}/`, { is_active: true });
        HotelAPI.showToast("Income source reactivated.");
        await loadSources();
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  searchInput.addEventListener("input", loadSources);
  loadSources();
});
