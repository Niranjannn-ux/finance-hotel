document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const form = document.getElementById("exp-cat-form");
  const tbody = document.getElementById("ec-tbody");
  const searchInput = document.getElementById("ec-search");

  async function loadCategories() {
    const q = searchInput.value.trim();
    const url = `/api/v1/expense-categories/?page_size=100${q ? "&search=" + encodeURIComponent(q) : ""}`;
    try {
      const data = await HotelAPI.get(url);
      const rows = data.results || [];
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-4">No expense categories found.</td></tr>';
        return;
      }
      tbody.innerHTML = rows
        .map(
          (c) => `
          <tr>
            <td class="fw-semibold">${HotelAPI.escapeHtml(c.name)}<div class="small text-muted fw-normal">${HotelAPI.escapeHtml(c.description || "")}</div></td>
            <td><span class="badge text-bg-light border">${HotelAPI.escapeHtml(c.category_type_display)}</span></td>
            <td>${c.is_active ? '<span class="badge text-bg-success">Active</span>' : '<span class="badge text-bg-secondary">Inactive</span>'}</td>
            <td class="text-end">
              ${
                c.is_active
                  ? `<button class="btn btn-outline-danger btn-sm deactivate-ec-btn" data-id="${c.id}">Deactivate</button>`
                  : `<button class="btn btn-outline-success btn-sm reactivate-ec-btn" data-id="${c.id}">Activate</button>`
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
      await HotelAPI.post("/api/v1/expense-categories/", {
        name: document.getElementById("ec-name").value.trim(),
        category_type: document.getElementById("ec-type").value,
        description: document.getElementById("ec-desc").value.trim(),
      });
      HotelAPI.showToast("Expense category saved.");
      form.reset();
      await loadCategories();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  tbody.addEventListener("click", async (e) => {
    const deact = e.target.closest(".deactivate-ec-btn");
    const react = e.target.closest(".reactivate-ec-btn");
    try {
      if (deact) {
        await HotelAPI.del(`/api/v1/expense-categories/${deact.dataset.id}/`);
        HotelAPI.showToast("Category deactivated.");
        await loadCategories();
      } else if (react) {
        await HotelAPI.patch(`/api/v1/expense-categories/${react.dataset.id}/`, { is_active: true });
        HotelAPI.showToast("Category reactivated.");
        await loadCategories();
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  searchInput.addEventListener("input", loadCategories);
  loadCategories();
});
