document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const dateFilter = document.getElementById("oi-date-filter");
  const sourceSelect = document.getElementById("oi-source-select");
  const sourceNew = document.getElementById("oi-source-new");
  const amountInput = document.getElementById("oi-amount");
  const noteInput = document.getElementById("oi-note");
  const form = document.getElementById("online-income-form");
  const tbody = document.getElementById("oi-tbody");
  const editModalEl = document.getElementById("editOnlineIncomeModal");
  const editForm = document.getElementById("edit-oi-form");
  const editIdInput = document.getElementById("edit-oi-id");
  const editSourceSelect = document.getElementById("edit-oi-source");
  const editSourceNew = document.getElementById("edit-oi-source-new");
  const editAmountInput = document.getElementById("edit-oi-amount");
  const editNoteInput = document.getElementById("edit-oi-note");
  let currentIncomes = [];

  dateFilter.value = HotelAPI.todayISO();

  async function loadSources() {
    try {
      const resp = await HotelAPI.get("/api/v1/income-categories/?active_only=true&page_size=100");
      const items = resp.results || [];
      const optionsHtml = items
        .map((c) => `<option value="${c.id}">${HotelAPI.escapeHtml(c.name)}</option>`)
        .join("");
      sourceSelect.innerHTML =
        '<option value="">— Choose income source or enter new below —</option>' + optionsHtml;
      if (editSourceSelect) {
        editSourceSelect.innerHTML = optionsHtml;
      }
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  async function loadOnlineSummary() {
    const selectedDate = dateFilter.value || HotelAPI.todayISO();
    try {
      const data = await HotelAPI.get(`/api/v1/online-payments/summary/?date=${encodeURIComponent(selectedDate)}`);
      document.getElementById("oi-total-income").textContent = HotelAPI.formatINR(data.total_online_income);
      document.getElementById("oi-total-expense").textContent = HotelAPI.formatINR(data.total_online_expense);
      document.getElementById("oi-gross-volume").textContent = HotelAPI.formatINR(data.total_online_payment_income);
      document.getElementById("oi-closing-bal").textContent = HotelAPI.formatINR(data.online_closing_balance);

      currentIncomes = data.incomes || [];
      if (!currentIncomes.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-4">No online income recorded for this date.</td></tr>';
      } else {
        tbody.innerHTML = currentIncomes
          .map(
            (i) => `
            <tr>
              <td class="fw-semibold">${HotelAPI.escapeHtml(i.income_source_name)}</td>
              <td class="text-muted">${HotelAPI.escapeHtml(i.note || "—")}</td>
              <td><span class="badge text-bg-light border">${HotelAPI.escapeHtml(i.created_by || "—")}</span></td>
              <td class="text-end money text-success">${HotelAPI.formatINR(i.amount)}</td>
              <td class="text-end text-nowrap">
                <button class="btn btn-outline-primary btn-sm edit-oi-btn me-1" data-id="${i.id}" title="Edit income">
                  <i class="bi bi-pencil"></i>
                </button>
                <button class="btn btn-outline-danger btn-sm cancel-oi-btn" data-id="${i.id}" title="Cancel transaction">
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

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const selectedDate = dateFilter.value || HotelAPI.todayISO();
    const sourceId = sourceSelect.value;
    const sourceName = sourceNew.value.trim();

    if (!sourceId && !sourceName) {
      HotelAPI.showToast("Select an existing income source or enter a new name.", "warning");
      return;
    }

    const payload = {
      date: selectedDate,
      amount: amountInput.value.trim(),
      note: noteInput.value.trim(),
      client_request_id: HotelAPI.generateRequestId(),
    };
    if (sourceName) payload.income_source_name = sourceName;
    else payload.income_source = Number(sourceId);

    const btn = document.getElementById("oi-submit-btn");
    btn.disabled = true;
    try {
      await HotelAPI.post("/api/v1/online-payments/income/", payload);
      HotelAPI.showToast("Online income recorded.");
      amountInput.value = "";
      noteInput.value = "";
      sourceNew.value = "";
      await Promise.all([loadSources(), loadOnlineSummary()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    } finally {
      btn.disabled = false;
    }
  });

  tbody.addEventListener("click", async (e) => {
    const editBtn = e.target.closest(".edit-oi-btn");
    if (editBtn) {
      const item = currentIncomes.find((x) => String(x.id) === String(editBtn.dataset.id));
      if (!item) return;
      editIdInput.value = item.id;
      editSourceSelect.value = String(item.income_source_id);
      editSourceNew.value = "";
      editAmountInput.value = item.amount;
      editNoteInput.value = item.note || "";
      bootstrap.Modal.getOrCreateInstance(editModalEl).show();
      return;
    }

    const btn = e.target.closest(".cancel-oi-btn");
    if (!btn) return;
    const reason = window.prompt("Enter cancellation reason:", "Correction");
    if (reason === null) return;
    try {
      await HotelAPI.del(`/api/v1/online-payments/income/${btn.dataset.id}/`, { reason });
      HotelAPI.showToast("Online income entry cancelled.");
      await loadOnlineSummary();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = editIdInput.value;
    const newName = editSourceNew.value.trim();
    const payload = {
      amount: editAmountInput.value.trim(),
      note: editNoteInput.value.trim(),
    };
    if (newName) {
      payload.income_source = null;
      payload.income_source_name = newName;
    } else {
      payload.income_source = Number(editSourceSelect.value);
    }
    const saveBtn = document.getElementById("edit-oi-save-btn");
    saveBtn.disabled = true;
    try {
      await HotelAPI.patch(`/api/v1/online-payments/income/${id}/`, payload);
      bootstrap.Modal.getOrCreateInstance(editModalEl).hide();
      HotelAPI.showToast("Online income updated.");
      await Promise.all([loadSources(), loadOnlineSummary()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    } finally {
      saveBtn.disabled = false;
    }
  });

  dateFilter.addEventListener("change", loadOnlineSummary);

  await Promise.all([loadSources(), loadOnlineSummary()]);
});
