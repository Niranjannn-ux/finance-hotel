document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const dateFilter = document.getElementById("oe-date-filter");
  const catSelect = document.getElementById("oe-category-select");
  const catNew = document.getElementById("oe-category-new");
  const amountInput = document.getElementById("oe-amount");
  const noteInput = document.getElementById("oe-note");
  const expenseForm = document.getElementById("online-expense-form");
  const tbody = document.getElementById("oe-tbody");
  const editModalEl = document.getElementById("editOnlineExpenseModal");
  const editForm = document.getElementById("edit-oe-form");
  const editIdInput = document.getElementById("edit-oe-id");
  const editCatSelect = document.getElementById("edit-oe-category");
  const editCatNew = document.getElementById("edit-oe-category-new");
  const editAmountInput = document.getElementById("edit-oe-amount");
  const editNoteInput = document.getElementById("edit-oe-note");
  let currentExpenses = [];

  dateFilter.value = HotelAPI.todayISO();

  async function loadCategories() {
    try {
      const resp = await HotelAPI.get("/api/v1/expense-categories/?scope=ONLINE&active_only=true&page_size=100");
      const items = resp.results || [];
      const optionsHtml = items
        .map((c) => `<option value="${c.id}">${HotelAPI.escapeHtml(c.name)}</option>`)
        .join("");
      catSelect.innerHTML =
        '<option value="">— Choose category or enter new below —</option>' + optionsHtml;
      if (editCatSelect) {
        editCatSelect.innerHTML = optionsHtml;
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  async function loadOnlineSummary() {
    const selectedDate = dateFilter.value || HotelAPI.todayISO();
    try {
      const data = await HotelAPI.get(`/api/v1/online-payments/summary/?date=${encodeURIComponent(selectedDate)}`);
      document.getElementById("oe-total-expense").textContent = HotelAPI.formatINR(data.total_online_expense);
      document.getElementById("oe-total-income").textContent = HotelAPI.formatINR(data.total_online_income);
      document.getElementById("oe-gross-volume").textContent = HotelAPI.formatINR(data.total_online_payment_income);

      currentExpenses = data.expenses || [];
      if (!currentExpenses.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-4">No online expenses recorded for this date.</td></tr>';
      } else {
        tbody.innerHTML = currentExpenses
          .map(
            (e) => `
            <tr>
              <td class="fw-semibold">${HotelAPI.escapeHtml(e.category_name)}</td>
              <td class="text-muted">${HotelAPI.escapeHtml(e.note || "—")}</td>
              <td><span class="badge text-bg-light border">${HotelAPI.escapeHtml(e.created_by || "—")}</span></td>
              <td class="text-end money">${HotelAPI.formatINR(e.amount)}</td>
              <td class="text-end text-nowrap">
                <button class="btn btn-outline-primary btn-sm edit-oe-btn me-1" data-id="${e.id}" title="Edit expense">
                  <i class="bi bi-pencil"></i>
                </button>
                <button class="btn btn-outline-danger btn-sm cancel-oe-btn" data-id="${e.id}" title="Cancel transaction">
                  <i class="bi bi-x-circle"></i>
                </button>
              </td>
            </tr>`
          )
          .join("");
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  expenseForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const selectedDate = dateFilter.value || HotelAPI.todayISO();
    const categoryId = catSelect.value;
    const categoryName = catNew.value.trim();

    if (!categoryId && !categoryName) {
      HotelAPI.showToast("Select an existing category or type a new expense name.", "warning");
      return;
    }

    const payload = {
      date: selectedDate,
      amount: amountInput.value.trim(),
      note: noteInput.value.trim(),
      client_request_id: HotelAPI.generateRequestId(),
    };
    if (categoryName) payload.category_name = categoryName;
    else payload.category = Number(categoryId);

    const btn = document.getElementById("oe-submit-btn");
    btn.disabled = true;
    try {
      await HotelAPI.post("/api/v1/online-payments/expenses/", payload);
      HotelAPI.showToast("Online expense recorded.");
      amountInput.value = "";
      noteInput.value = "";
      catNew.value = "";
      await Promise.all([loadCategories(), loadOnlineSummary()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    } finally {
      btn.disabled = false;
    }
  });

  tbody.addEventListener("click", async (e) => {
    const editBtn = e.target.closest(".edit-oe-btn");
    if (editBtn) {
      const item = currentExpenses.find((x) => String(x.id) === String(editBtn.dataset.id));
      if (!item) return;
      editIdInput.value = item.id;
      editCatSelect.value = String(item.category_id);
      editCatNew.value = "";
      editAmountInput.value = item.amount;
      editNoteInput.value = item.note || "";
      bootstrap.Modal.getOrCreateInstance(editModalEl).show();
      return;
    }

    const btn = e.target.closest(".cancel-oe-btn");
    if (!btn) return;
    const reason = window.prompt("Enter cancellation reason:", "Correction");
    if (reason === null) return;
    try {
      await HotelAPI.del(`/api/v1/online-payments/expenses/${btn.dataset.id}/`, { reason });
      HotelAPI.showToast("Online expense cancelled.");
      await loadOnlineSummary();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = editIdInput.value;
    const newName = editCatNew.value.trim();
    const payload = {
      amount: editAmountInput.value.trim(),
      note: editNoteInput.value.trim(),
    };
    if (newName) {
      payload.category = null;
      payload.category_name = newName;
    } else {
      payload.category = Number(editCatSelect.value);
    }
    const saveBtn = document.getElementById("edit-oe-save-btn");
    saveBtn.disabled = true;
    try {
      await HotelAPI.patch(`/api/v1/online-payments/expenses/${id}/`, payload);
      bootstrap.Modal.getOrCreateInstance(editModalEl).hide();
      HotelAPI.showToast("Online expense updated.");
      await Promise.all([loadCategories(), loadOnlineSummary()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    } finally {
      saveBtn.disabled = false;
    }
  });

  dateFilter.addEventListener("change", loadOnlineSummary);

  await Promise.all([loadCategories(), loadOnlineSummary()]);
});
