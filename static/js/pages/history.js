document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const startInput = document.getElementById("hist-start");
  const endInput = document.getElementById("hist-end");
  const loadBtn = document.getElementById("hist-load-btn");
  const tbody = document.getElementById("hist-tbody");

  const today = new Date();
  const past = new Date();
  past.setDate(today.getDate() - 29);

  endInput.value = HotelAPI.todayISO();
  startInput.value = `${past.getFullYear()}-${String(past.getMonth() + 1).padStart(2, "0")}-${String(past.getDate()).padStart(2, "0")}`;

  async function loadHistory() {
    try {
      const data = await HotelAPI.get(
        `/api/v1/daily-reports/range/?start_date=${encodeURIComponent(startInput.value)}&end_date=${encodeURIComponent(endInput.value)}`
      );
      document.getElementById("h-total-business").textContent = HotelAPI.formatINR(data.period_totals.total_business);
      document.getElementById("h-total-expense").textContent = HotelAPI.formatINR(data.period_totals.total_expense);
      document.getElementById("h-online-income").textContent = HotelAPI.formatINR(data.period_totals.total_online_income);
      document.getElementById("h-latest-balance").textContent = HotelAPI.formatINR(data.latest_balances.total_balance);
      document.getElementById("h-latest-date").textContent = data.latest_balances.as_of_date
        ? `As of ${data.latest_balances.as_of_date}`
        : "No records in range";

      if (!data.daily_reports.length) {
        tbody.innerHTML = '<tr><td colspan="10" class="text-center text-muted py-4">No financial records found in selected date range.</td></tr>';
        return;
      }

      tbody.innerHTML = data.daily_reports
        .slice()
        .reverse()
        .map(
          (d) => `
          <tr>
            <td class="fw-semibold">${HotelAPI.escapeHtml(d.date)}</td>
            <td class="text-end money">${HotelAPI.formatINR(d.total_cash_expense)}</td>
            <td class="text-end money">${HotelAPI.formatINR(d.physical_cash_balance)}</td>
            <td class="text-end money">${HotelAPI.formatINR(d.total_cash)}</td>
            <td class="text-end money">${HotelAPI.formatINR(d.total_online_expense)}</td>
            <td class="text-end money text-success">${HotelAPI.formatINR(d.total_online_income)}</td>
            <td class="text-end money">${HotelAPI.formatINR(d.online_closing_balance)}</td>
            <td class="text-end money text-primary">${HotelAPI.formatINR(d.total_business)}</td>
            <td class="text-end money text-success">${HotelAPI.formatINR(d.total_balance)}</td>
            <td class="text-end text-nowrap">
              <a href="/reports/daily/?date=${encodeURIComponent(d.date)}" class="btn btn-outline-primary btn-sm" title="Daily Report"><i class="bi bi-eye"></i></a>
              <a href="/printing/?date=${encodeURIComponent(d.date)}" class="btn btn-outline-dark btn-sm" title="58mm Receipt"><i class="bi bi-printer"></i></a>
            </td>
          </tr>`
        )
        .join("");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  loadBtn.addEventListener("click", loadHistory);
  loadHistory();
});
