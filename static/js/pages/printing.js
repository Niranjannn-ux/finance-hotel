document.addEventListener("DOMContentLoaded", async () => {
  const user = await HotelAuth.requireAuth();
  if (!user) return;

  const params = new URLSearchParams(window.location.search);
  const dateInput = document.getElementById("pr-date");
  const paper = document.getElementById("thermal-receipt-paper");
  const meta = document.getElementById("pr-meta");
  const cfgForm = document.getElementById("printer-config-form");
  const jobsTbody = document.getElementById("pr-jobs-tbody");

  let lastEscposBase64 = "";

  dateInput.value = params.get("date") || HotelAPI.todayISO();

  if (user.role !== "ADMIN") {
    document.getElementById("cfg-readonly-note").classList.remove("d-none");
    cfgForm.querySelectorAll("input, select").forEach((el) => (el.disabled = true));
  }

  async function loadPreview() {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    try {
      const data = await HotelAPI.get(`/api/v1/printing/preview/?date=${encodeURIComponent(selectedDate)}`);
      paper.textContent = data.preview_text;
      lastEscposBase64 = data.escpos_base64 || "";
      meta.textContent = `Paper: ${data.paper_size} (${data.paper_width_chars} chars/line) • ESC/POS payload: ${data.escpos_byte_length} bytes`;
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  async function loadConfig() {
    try {
      const cfg = await HotelAPI.get("/api/v1/printing/config/");
      document.getElementById("pr-mode-badge").textContent = cfg.connection_type_display;
      document.getElementById("cfg-hotel-name").value = cfg.hotel_name || "";
      document.getElementById("cfg-hotel-address").value = cfg.hotel_address || "";
      document.getElementById("cfg-hotel-phone").value = cfg.hotel_phone || "";
      document.getElementById("cfg-conn-type").value = cfg.connection_type;
      document.getElementById("cfg-width").value = cfg.paper_width_chars;
      document.getElementById("cfg-net-host").value = cfg.network_host || "";
      document.getElementById("cfg-net-port").value = cfg.network_port || 9100;
      document.getElementById("cfg-usb-vid").value = cfg.usb_vendor_id || "";
      document.getElementById("cfg-usb-pid").value = cfg.usb_product_id || "";
      document.getElementById("cfg-serial-port").value = cfg.serial_port || "";
      document.getElementById("cfg-serial-baud").value = cfg.serial_baudrate || 9600;
      document.getElementById("cfg-dev-file").value = cfg.device_file_path || "";
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  async function loadJobs() {
    try {
      const data = await HotelAPI.get("/api/v1/printing/jobs/?page_size=15");
      const rows = data.results || [];
      jobsTbody.innerHTML = rows.length
        ? rows
            .map(
              (j) => `
              <tr>
                <td class="text-nowrap">${HotelAPI.escapeHtml(new Date(j.created_at).toLocaleString())}</td>
                <td>${HotelAPI.escapeHtml(j.job_type)}</td>
                <td>${HotelAPI.escapeHtml(j.report_date || "—")}</td>
                <td>${HotelAPI.escapeHtml(j.connection_type)}</td>
                <td><span class="badge ${j.status === "FAILED" ? "text-bg-danger" : j.status === "SUCCESS" ? "text-bg-success" : "text-bg-info text-dark"}">${HotelAPI.escapeHtml(j.status)}</span></td>
                <td>${HotelAPI.escapeHtml(j.printed_by_username || "—")}</td>
              </tr>`
            )
            .join("")
        : '<tr><td colspan="6" class="text-center text-muted py-3">No print jobs recorded yet.</td></tr>';
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  }

  document.getElementById("pr-print-btn").addEventListener("click", async () => {
    try {
      const res = await HotelAPI.post("/api/v1/printing/print/", {
        date: dateInput.value || HotelAPI.todayISO(),
      });
      HotelAPI.showToast(`Print job #${res.job_id} completed with status: ${res.status}`);
      await loadJobs();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
      await loadJobs();
    }
  });

  document.getElementById("pr-rawbt-btn").addEventListener("click", () => {
    if (!lastEscposBase64) {
      HotelAPI.showToast("Receipt preview is still loading.", "warning");
      return;
    }
    window.location.href = `rawbt:base64,${lastEscposBase64}`;
  });

  document.getElementById("pr-test-btn").addEventListener("click", async () => {
    try {
      const res = await HotelAPI.post("/api/v1/printing/test-print/", { test_mode: true });
      paper.textContent = res.preview_text;
      HotelAPI.showToast(`Test print job #${res.job_id} executed (${res.status}).`);
      await loadJobs();
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  cfgForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await HotelAPI.patch("/api/v1/printing/config/", {
        hotel_name: document.getElementById("cfg-hotel-name").value.trim(),
        hotel_address: document.getElementById("cfg-hotel-address").value.trim(),
        hotel_phone: document.getElementById("cfg-hotel-phone").value.trim(),
        connection_type: document.getElementById("cfg-conn-type").value,
        paper_width_chars: Number(document.getElementById("cfg-width").value || 32),
        network_host: document.getElementById("cfg-net-host").value.trim(),
        network_port: Number(document.getElementById("cfg-net-port").value || 9100),
        usb_vendor_id: document.getElementById("cfg-usb-vid").value.trim(),
        usb_product_id: document.getElementById("cfg-usb-pid").value.trim(),
        serial_port: document.getElementById("cfg-serial-port").value.trim(),
        serial_baudrate: Number(document.getElementById("cfg-serial-baud").value || 9600),
        device_file_path: document.getElementById("cfg-dev-file").value.trim(),
      });
      HotelAPI.showToast("Printer configuration updated.");
      await Promise.all([loadConfig(), loadPreview()]);
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  document.getElementById("pr-wa-btn").addEventListener("click", async () => {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    try {
      const data = await HotelAPI.get(
        `/api/v1/daily-reports/export/whatsapp-text/?date=${encodeURIComponent(selectedDate)}`
      );
      window.open(`https://wa.me/?text=${encodeURIComponent(data.text)}`, "_blank", "noopener");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  function getBusinessMeta() {
    const current = HotelAPI.getCurrentUser() || user;
    const name = (current && current.business && current.business.name) || "HotelFinance";
    const prefix = name.replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_|_$/g, "") || "HotelFinance";
    return { name, prefix };
  }

  document.getElementById("pr-save-pdf-btn").addEventListener("click", async () => {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    const { prefix } = getBusinessMeta();
    try {
      const blob = await HotelAPI.fetchBlob(
        `/api/v1/daily-reports/export/pdf/?date=${encodeURIComponent(selectedDate)}`
      );
      HotelAPI.saveBlobAsFile(blob, `${prefix}_Daily_Report_${selectedDate}.pdf`);
      HotelAPI.showToast("PDF report downloaded.");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  document.getElementById("pr-save-img-btn").addEventListener("click", async () => {
    const selectedDate = dateInput.value || HotelAPI.todayISO();
    const { name: bizName, prefix } = getBusinessMeta();
    try {
      const blob = await HotelAPI.fetchBlob(
        `/api/v1/daily-reports/export/image/?date=${encodeURIComponent(selectedDate)}`
      );
      const outcome = await HotelAPI.shareFileOrDownload({
        blob,
        filename: `${prefix}_Daily_Report_${selectedDate}.png`,
        mimeType: "image/png",
        title: `${bizName} Daily Report (${selectedDate})`,
        text: `${bizName} Daily Financial Report for ${selectedDate}`,
      });
      if (outcome === "downloaded") HotelAPI.showToast("PNG report image downloaded.");
    } catch (err) {
      HotelAPI.showToast(err.message, "danger");
    }
  });

  dateInput.addEventListener("change", loadPreview);
  await Promise.all([loadConfig(), loadPreview(), loadJobs()]);
});
