document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const params = new URLSearchParams(window.location.search);
  const dateInput = document.getElementById("dr-date");
  const loadBtn = document.getElementById("dr-load-btn");
  const finalizeBtn = document.getElementById("dr-finalize-btn");
  const thermalLink = document.getElementById("dr-thermal-link");

  dateInput.value = params.get("date") || HotelAPI.todayISO();

  async function loadReport() {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    thermalLink.href = `/printing/?date=${encodeURIComponent(selectedDate)}`;
    document.getElementById("dr-date-badge").textContent = selectedDate;
    const headingDate = document.getElementById("dr-selected-date-heading");
    if (headingDate) headingDate.textContent = selectedDate;

    try {
      const rep = await HotelAPI.get(`/api/v1/daily-reports/daily/?date=${encodeURIComponent(selectedDate)}`);
      const cash = rep.cash_section;
      const online = rep.online_payments_section;
      const summary = rep.final_summary;

      // Banners / explicit assumptions
      const banners = [];
      if (!cash.is_cash_balance_entered) {
        banners.push(`<div class="alert alert-warning py-2 small mb-2">Physical Cash Balance has not been entered for ${HotelAPI.escapeHtml(selectedDate)} (defaulted to ₹0.00).</div>`);
      }
      if (online.opening_balance_assumption) {
        banners.push(`<div class="alert alert-info py-2 small mb-2">${HotelAPI.escapeHtml(online.opening_balance_assumption)}</div>`);
      }
      if (rep.snapshot.is_finalized) {
        if (rep.snapshot.is_stale) {
          banners.push(`<div class="alert alert-danger py-2 small mb-0"><i class="bi bi-exclamation-octagon me-1"></i>Transactions or balances changed after this snapshot was finalized. Displayed figures show live database totals — click <strong>Save / Finalize Snapshot</strong> to re-sync.</div>`);
        } else {
          banners.push(`<div class="alert alert-success py-2 small mb-0"><i class="bi bi-check-circle me-1"></i>Snapshot finalized by <strong>${HotelAPI.escapeHtml(rep.snapshot.finalized_by)}</strong> and reconciled with live database records.</div>`);
        }
      }
      document.getElementById("dr-status-banner").innerHTML = banners.join("");

      // Cash expenses table
      const cashBody = document.getElementById("dr-cash-expenses");
      cashBody.innerHTML = cash.expenses.length
        ? cash.expenses
            .map(
              (e) => `
              <tr>
                <td class="fw-semibold">${HotelAPI.escapeHtml(e.category_name)}</td>
                <td class="text-muted">${HotelAPI.escapeHtml(e.note || "—")}</td>
                <td>${HotelAPI.escapeHtml(e.created_by || "—")}</td>
                <td class="text-end money">${HotelAPI.formatINR(e.amount)}</td>
              </tr>`
            )
            .join("")
        : '<tr><td colspan="4" class="text-center text-muted py-3">No cash expenses recorded.</td></tr>';

      document.getElementById("dr-total-cash-exp").textContent = HotelAPI.formatINR(cash.total_cash_expense);
      document.getElementById("dr-physical-cash").textContent = HotelAPI.formatINR(cash.physical_cash_balance);
      document.getElementById("dr-total-cash").textContent = HotelAPI.formatINR(cash.total_cash);

      // Online expenses table
      const oeBody = document.getElementById("dr-online-expenses");
      oeBody.innerHTML = online.expenses.length
        ? online.expenses
            .map(
              (e) => `
              <tr>
                <td class="fw-semibold">${HotelAPI.escapeHtml(e.category_name)}</td>
                <td class="text-muted">${HotelAPI.escapeHtml(e.note || "—")}</td>
                <td class="text-end money">${HotelAPI.formatINR(e.amount)}</td>
              </tr>`
            )
            .join("")
        : '<tr><td colspan="3" class="text-center text-muted py-3">No online expenses recorded.</td></tr>';

      // Online incomes table
      const oiBody = document.getElementById("dr-online-incomes");
      oiBody.innerHTML = online.incomes.length
        ? online.incomes
            .map(
              (i) => `
              <tr>
                <td class="fw-semibold">${HotelAPI.escapeHtml(i.income_source_name)}</td>
                <td class="text-muted">${HotelAPI.escapeHtml(i.note || "—")}</td>
                <td class="text-end money text-success">${HotelAPI.formatINR(i.amount)}</td>
              </tr>`
            )
            .join("")
        : '<tr><td colspan="3" class="text-center text-muted py-3">No online income recorded.</td></tr>';

      document.getElementById("dr-total-online-exp").textContent = HotelAPI.formatINR(online.total_online_expense);
      document.getElementById("dr-total-online-inc").textContent = HotelAPI.formatINR(online.total_online_income);
      document.getElementById("dr-total-online-pay-inc").textContent = HotelAPI.formatINR(online.total_online_payment_income);
      document.getElementById("dr-online-open").textContent = HotelAPI.formatINR(online.online_opening_balance);
      document.getElementById("dr-online-net").textContent = HotelAPI.formatINR(online.online_net_movement);
      document.getElementById("dr-online-close").textContent = HotelAPI.formatINR(online.online_closing_balance);

      document.getElementById("dr-modal-date").textContent = selectedDate;
      document.getElementById("dr-opening-input").value = online.is_opening_balance_set
        ? online.online_opening_balance
        : "";
      document.getElementById("dr-opening-note-input").value = online.opening_balance_note || "";

      // Final summary
      document.getElementById("dr-total-business").textContent = HotelAPI.formatINR(summary.total_business);
      document.getElementById("dr-total-expense").textContent = HotelAPI.formatINR(summary.total_expense);
      document.getElementById("dr-total-balance").textContent = HotelAPI.formatINR(summary.total_balance);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  finalizeBtn.addEventListener("click", async () => {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    const notes = window.prompt("Optional closing note for this daily snapshot:", "") ?? "";
    try {
      await HotelAPI.post("/api/v1/daily-reports/snapshots/finalize/", {
        date: selectedDate,
        notes,
        finalize: true,
      });
      HotelAPI.showToast("Daily report snapshot finalized and saved.");
      await loadReport();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  document.getElementById("dr-opening-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    try {
      await HotelAPI.post("/api/v1/online-payments/opening-balances/upsert/", {
        date: selectedDate,
        opening_balance: document.getElementById("dr-opening-input").value.trim(),
        note: document.getElementById("dr-opening-note-input").value.trim(),
      });
      const modalEl = document.getElementById("openingBalanceModal");
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();
      HotelAPI.showToast("Online Payments opening balance saved.");
      await loadReport();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  document.getElementById("dr-fetch-prev-btn").addEventListener("click", async () => {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    try {
      const prev = await HotelAPI.get(
        `/api/v1/online-payments/opening-balances/previous/?date=${encodeURIComponent(selectedDate)}`
      );
      if (!prev.has_previous) {
        HotelAPI.showToast("No prior recorded online balance found.", "info");
        return;
      }
      document.getElementById("dr-opening-input").value = prev.previous_closing_balance;
      document.getElementById("dr-opening-note-input").value = `Carried forward from ${prev.previous_date} closing balance`;
      HotelAPI.showToast(`Loaded closing balance from ${prev.previous_date}. Click Save to confirm.`, "info");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  loadBtn.addEventListener("click", loadReport);
  dateInput.addEventListener("change", loadReport);
  loadReport();
});
