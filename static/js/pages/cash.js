document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const dateFilter = document.getElementById("cash-date-filter");
  const catSelect = document.getElementById("cash-category-select");
  const catNew = document.getElementById("cash-category-new");
  const amountInput = document.getElementById("cash-amount");
  const noteInput = document.getElementById("cash-note");
  const expenseForm = document.getElementById("cash-expense-form");
  const balanceForm = document.getElementById("cash-balance-form");
  const physInput = document.getElementById("physical-cash-input");
  const physNote = document.getElementById("physical-cash-note");
  const tbody = document.getElementById("cash-expenses-tbody");
  const editModalEl = document.getElementById("editCashModal");
  const editForm = document.getElementById("edit-cash-form");
  const editIdInput = document.getElementById("edit-cash-id");
  const editCatSelect = document.getElementById("edit-cash-category");
  const editCatNew = document.getElementById("edit-cash-category-new");
  const editAmountInput = document.getElementById("edit-cash-amount");
  const editNoteInput = document.getElementById("edit-cash-note");
  let currentExpenses = [];

  dateFilter.value = HotelAPI.todayISO();

  async function loadCategories() {
    try {
      const resp = await HotelAPI.get("/api/v1/expense-categories/?scope=CASH&active_only=true&page_size=100");
      const items = resp.results || [];
      const optionsHtml = items
        .map((c) => `<option value="${c.id}">${HotelAPI.escapeHtml(c.name)}</option>`)
        .join("");
      catSelect.innerHTML =
        '<option value="">— Choose category or type a new one below —</option>' + optionsHtml;
      if (editCatSelect) {
        editCatSelect.innerHTML = optionsHtml;
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  async function loadCashSummary() {
    const selectedDate = dateFilter.value || HotelAPI.todayISO();
    try {
      const data = await HotelAPI.get(`/api/v1/cash/summary/?date=${encodeURIComponent(selectedDate)}`);
      document.getElementById("sum-cash-expense").textContent = HotelAPI.formatINR(data.total_cash_expense);
      document.getElementById("sum-physical-cash").textContent = HotelAPI.formatINR(data.physical_cash_balance);
      document.getElementById("sum-total-cash").textContent = HotelAPI.formatINR(data.total_cash);

      const statusEl = document.getElementById("sum-physical-cash-status");
      if (data.is_cash_balance_entered) {
        statusEl.textContent = "Recorded for " + selectedDate;
        statusEl.className = "hf-kpi-sub text-success";
        physInput.value = data.physical_cash_balance;
        physNote.value = data.cash_balance_note || "";
      } else {
        statusEl.textContent = "Not entered yet for " + selectedDate;
        statusEl.className = "hf-kpi-sub text-warning";
        physInput.value = "";
        physNote.value = "";
      }

      currentExpenses = data.expenses || [];
      if (!currentExpenses.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-4">No cash expenses recorded for this date.</td></tr>';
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
                <button class="btn btn-outline-primary btn-sm edit-cash-btn me-1" data-id="${e.id}" title="Edit expense">
                  <i class="bi bi-pencil"></i>
                </button>
                <button class="btn btn-outline-danger btn-sm cancel-cash-btn" data-id="${e.id}" title="Cancel transaction">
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
    const amount = amountInput.value.trim();
    const note = noteInput.value.trim();

    if (!categoryId && !categoryName) {
      HotelAPI.showToast("Select an existing expense category or enter a new name.", "warning");
      return;
    }

    const payload = {
      date: selectedDate,
      amount,
      note,
      client_request_id: HotelAPI.generateRequestId(),
    };
    if (categoryName) {
      payload.category_name = categoryName;
    } else {
      payload.category = Number(categoryId);
    }

    const btn = document.getElementById("cash-submit-btn");
    btn.disabled = true;
    try {
      await HotelAPI.post("/api/v1/cash/expenses/", payload);
      HotelAPI.showToast("Cash expense recorded successfully.");
      amountInput.value = "";
      noteInput.value = "";
      catNew.value = "";
      await Promise.all([loadCategories(), loadCashSummary()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    } finally {
      btn.disabled = false;
    }
  });

  balanceForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const selectedDate = dateFilter.value || HotelAPI.todayISO();
    try {
      await HotelAPI.post("/api/v1/cash/balances/upsert/", {
        date: selectedDate,
        physical_cash_balance: physInput.value.trim(),
        note: physNote.value.trim(),
      });
      HotelAPI.showToast("Physical cash balance saved.");
      await loadCashSummary();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  tbody.addEventListener("click", async (e) => {
    const editBtn = e.target.closest(".edit-cash-btn");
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

    const btn = e.target.closest(".cancel-cash-btn");
    if (!btn) return;
    const id = btn.dataset.id;
    const reason = window.prompt("Enter cancellation reason (transaction is safely soft-cancelled for audit):", "Correction");
    if (reason === null) return;
    try {
      await HotelAPI.del(`/api/v1/cash/expenses/${id}/`, { reason });
      HotelAPI.showToast("Cash expense cancelled and logged.");
      await loadCashSummary();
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
    const saveBtn = document.getElementById("edit-cash-save-btn");
    saveBtn.disabled = true;
    try {
      await HotelAPI.patch(`/api/v1/cash/expenses/${id}/`, payload);
      bootstrap.Modal.getOrCreateInstance(editModalEl).hide();
      HotelAPI.showToast("Cash expense updated.");
      await Promise.all([loadCategories(), loadCashSummary()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    } finally {
      saveBtn.disabled = false;
    }
  });

  dateFilter.addEventListener("change", loadCashSummary);

  await Promise.all([loadCategories(), loadCashSummary()]);
});
