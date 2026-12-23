document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const dateInput = document.getElementById("dash-date");
  const monthInput = document.getElementById("dash-month");
  const refreshBtn = document.getElementById("dash-refresh");

  const today = HotelAPI.todayISO();
  dateInput.value = today;
  monthInput.value = today.slice(0, 7);

  let historyChart = null;
  let expenseChart = null;
  let incomeChart = null;

  const palette = ["#1e3a5f", "#0d9488", "#d97706", "#e11d48", "#4f46e5", "#059669", "#0284c7", "#9333ea"];

  async function loadDashboard() {
    const selectedDate = dateInput.value || today;
    const selectedMonth = monthInput.value || selectedDate.slice(0, 7);

    try {
      const data = await HotelAPI.get(
        `/api/v1/dashboard/overview/?date=${encodeURIComponent(selectedDate)}&month=${encodeURIComponent(selectedMonth)}&days=14`
      );
      renderAlerts(data.today, selectedDate);
      renderKPIs(data.today);
      renderMonthly(data.monthly_summary);
      renderHistoryChart(data.daily_history);
      renderExpenseBreakdown(data.expense_breakdown);
      renderIncomeBreakdown(data.income_breakdown);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  function renderAlerts(t, selectedDate) {
    const el = document.getElementById("dash-alerts");
    const alerts = [];
    if (!t.is_cash_balance_entered) {
      alerts.push(
        `<div class="alert alert-warning py-2 small mb-2">
          <i class="bi bi-exclamation-triangle me-1"></i>
          Physical Cash Balance has not been entered for <strong>${HotelAPI.escapeHtml(selectedDate)}</strong>.
          <a href="/cash/" class="alert-link ms-1">Enter Physical Cash Balance</a>
        </div>`
      );
    }
    if (!t.is_opening_balance_set) {
      alerts.push(
        `<div class="alert alert-info py-2 small mb-0">
          <i class="bi bi-info-circle me-1"></i>
          Online Payments Opening Balance is not set for <strong>${HotelAPI.escapeHtml(selectedDate)}</strong> (explicitly assumed ₹0.00).
          <a href="/reports/daily/?date=${encodeURIComponent(selectedDate)}" class="alert-link ms-1">Set Opening Balance</a>
        </div>`
      );
    }
    el.innerHTML = alerts.join("");
  }

  function renderKPIs(t) {
    document.getElementById("kpi-total-business").textContent = HotelAPI.formatINR(t.total_business);
    document.getElementById("kpi-cash-expense").textContent = HotelAPI.formatINR(t.total_cash_expense);
    document.getElementById("kpi-online-expense").textContent = HotelAPI.formatINR(t.total_online_expense);
    document.getElementById("kpi-online-income").textContent = HotelAPI.formatINR(t.total_online_income);
    document.getElementById("kpi-physical-cash").textContent = HotelAPI.formatINR(t.physical_cash_balance);
    document.getElementById("kpi-online-closing").textContent = HotelAPI.formatINR(t.online_closing_balance);
    document.getElementById("kpi-total-balance").textContent = HotelAPI.formatINR(t.total_balance);
  }

  function renderMonthly(m) {
    document.getElementById("monthly-label").textContent = m.month;
    document.getElementById("m-active-days").textContent = m.active_days;
    document.getElementById("m-total-business").textContent = HotelAPI.formatINR(m.period_totals.total_business);
    document.getElementById("m-avg-business").textContent = HotelAPI.formatINR(m.average_daily_business);
    document.getElementById("m-cash-exp").textContent = HotelAPI.formatINR(m.period_totals.total_cash_expense);
    document.getElementById("m-online-exp").textContent = HotelAPI.formatINR(m.period_totals.total_online_expense);
    document.getElementById("m-online-inc").textContent = HotelAPI.formatINR(m.period_totals.total_online_income);
    document.getElementById("m-total-exp").textContent = HotelAPI.formatINR(m.period_totals.total_expense);
  }

  function renderHistoryChart(history) {
    const labels = history.map((d) => d.date.slice(5));
    const business = history.map((d) => Number(d.total_business));
    const expenses = history.map((d) => Number(d.total_expense));

    const ctx = document.getElementById("history-chart");
    if (historyChart) historyChart.destroy();
    historyChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Total Business (₹)",
            data: business,
            backgroundColor: "rgba(30, 58, 95, 0.85)",
            borderRadius: 6,
          },
          {
            label: "Total Expense (₹)",
            data: expenses,
            backgroundColor: "rgba(225, 29, 72, 0.72)",
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "top" } },
        scales: { y: { beginAtZero: true } },
      },
    });
  }

  function renderExpenseBreakdown(rows) {
    const tbody = document.getElementById("expense-breakdown-body");
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-3">No expenses recorded for this month.</td></tr>';
    } else {
      tbody.innerHTML = rows
        .map(
          (r) => `
          <tr>
            <td>${HotelAPI.escapeHtml(r.category_name)}</td>
            <td class="text-end money">${HotelAPI.formatINR(r.cash_amount)}</td>
            <td class="text-end money">${HotelAPI.formatINR(r.online_amount)}</td>
            <td class="text-end money">${HotelAPI.formatINR(r.total_amount)}</td>
          </tr>`
        )
        .join("");
    }

    const ctx = document.getElementById("expense-chart");
    if (expenseChart) expenseChart.destroy();
    expenseChart = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: rows.length ? rows.map((r) => r.category_name) : ["No Data"],
        datasets: [
          {
            data: rows.length ? rows.map((r) => Number(r.total_amount)) : [1],
            backgroundColor: rows.length ? rows.map((_, i) => palette[i % palette.length]) : ["#e2e8f0"],
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } },
    });
  }

  function renderIncomeBreakdown(rows) {
    const tbody = document.getElementById("income-breakdown-body");
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="3" class="text-center text-muted py-3">No online income recorded for this month.</td></tr>';
    } else {
      tbody.innerHTML = rows
        .map(
          (r) => `
          <tr>
            <td>${HotelAPI.escapeHtml(r.income_source_name)}</td>
            <td class="text-end">${r.transaction_count}</td>
            <td class="text-end money text-success">${HotelAPI.formatINR(r.total_amount)}</td>
          </tr>`
        )
        .join("");
    }

    const ctx = document.getElementById("income-chart");
    if (incomeChart) incomeChart.destroy();
    incomeChart = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: rows.length ? rows.map((r) => r.income_source_name) : ["No Data"],
        datasets: [
          {
            data: rows.length ? rows.map((r) => Number(r.total_amount)) : [1],
            backgroundColor: rows.length ? rows.map((_, i) => palette[(i + 1) % palette.length]) : ["#e2e8f0"],
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } },
    });
  }

  refreshBtn.addEventListener("click", loadDashboard);
  dateInput.addEventListener("change", () => {
    monthInput.value = dateInput.value.slice(0, 7);
    loadDashboard();
  });
  monthInput.addEventListener("change", loadDashboard);

  loadDashboard();
});
