/* LinkPulse dashboard behaviour: create, copy, pause, delete, chart. */
(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  const toastEl = $("#toast");
  let toastTimer;
  function toast(message, isError = false) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.toggle("error", isError);
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 3200);
  }

  async function api(path, options = {}) {
    const response = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (response.status === 204) return null;
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(body.error || `Request failed (${response.status})`);
    }
    return body;
  }

  /* ---------- health pill ---------- */
  (async () => {
    const pill = $("#api-status");
    if (!pill) return;
    try {
      const response = await fetch("/health/ready");
      const body = await response.json();
      if (!response.ok) throw new Error("not ready");
      pill.innerHTML = `<span class="dot"></span> ${body.status}`;
    } catch {
      pill.innerHTML = `<span class="dot" style="background:#b42318;box-shadow:0 0 0 3px rgba(180,35,24,.16)"></span> not ready`;
    }
  })();

  /* ---------- create ---------- */
  const form = $("#create-form");
  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("button[type=submit]", form);
    const payload = {
      target_url: $("#target_url").value,
      slug: $("#slug").value.trim() || undefined,
      title: $("#title").value.trim() || undefined,
    };
    button.disabled = true;
    button.textContent = "Creating…";
    try {
      const { link } = await api("/api/links", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast(`Created ${link.short_url}`);
      setTimeout(() => window.location.reload(), 550);
    } catch (error) {
      toast(error.message, true);
      button.disabled = false;
      button.textContent = "Shorten link";
    }
  });

  /* ---------- row actions ---------- */
  document.addEventListener("click", async (event) => {
    const button = event.target.closest("button");
    if (!button) return;

    if (button.classList.contains("copy")) {
      const value = button.dataset.url;
      try {
        await navigator.clipboard.writeText(value);
        toast("Short URL copied");
      } catch {
        toast(value);
      }
      return;
    }

    const row = button.closest("tr");
    const slug = row?.dataset.slug;
    if (!slug) return;

    if (button.classList.contains("toggle")) {
      const active = button.dataset.active !== "true";
      button.disabled = true;
      try {
        await api(`/api/links/${slug}`, {
          method: "PATCH",
          body: JSON.stringify({ is_active: active }),
        });
        toast(active ? "Link resumed" : "Link paused");
        setTimeout(() => window.location.reload(), 450);
      } catch (error) {
        toast(error.message, true);
        button.disabled = false;
      }
      return;
    }

    if (button.classList.contains("delete")) {
      if (!window.confirm(`Delete /s/${slug}? Click history is removed too.`)) return;
      button.disabled = true;
      try {
        await api(`/api/links/${slug}`, { method: "DELETE" });
        toast("Link deleted");
        setTimeout(() => window.location.reload(), 400);
      } catch (error) {
        toast(error.message, true);
        button.disabled = false;
      }
    }
  });

  /* ---------- filtering ---------- */
  const search = $("#search");
  const statusFilter = $("#status-filter");
  function applyFilter() {
    const term = (search?.value || "").toLowerCase();
    const status = statusFilter?.value || "";
    let visible = 0;
    $$("#links-table tbody tr[data-slug]").forEach((row) => {
      const text = row.textContent.toLowerCase();
      const state = row.querySelector(".state")?.textContent.trim();
      const matches = (!term || text.includes(term)) && (!status || state === status);
      row.style.display = matches ? "" : "none";
      if (matches) visible += 1;
    });
    const count = $("#link-count");
    if (count) count.textContent = `${visible}`;
  }
  search?.addEventListener("input", applyFilter);
  statusFilter?.addEventListener("change", applyFilter);

  /* ---------- chart ---------- */
  function drawChart() {
    const canvas = $("#clicks-chart");
    if (!canvas) return;
    const series = JSON.parse(canvas.dataset.series || "[]");
    if (!series.length) return;

    const ratio = window.devicePixelRatio || 1;
    const cssWidth = canvas.clientWidth || 640;
    const cssHeight = canvas.clientHeight || 220;
    canvas.width = cssWidth * ratio;
    canvas.height = cssHeight * ratio;

    const ctx = canvas.getContext("2d");
    ctx.scale(ratio, ratio);
    ctx.clearRect(0, 0, cssWidth, cssHeight);

    const pad = { top: 16, right: 8, bottom: 26, left: 28 };
    const width = cssWidth - pad.left - pad.right;
    const height = cssHeight - pad.top - pad.bottom;
    const max = Math.max(4, ...series.map((point) => point.clicks));
    const stepX = series.length > 1 ? width / (series.length - 1) : width;

    const x = (index) => pad.left + index * stepX;
    const y = (value) => pad.top + height - (value / max) * height;

    // grid
    ctx.strokeStyle = "#eef3f4";
    ctx.lineWidth = 1;
    for (let line = 0; line <= 3; line += 1) {
      const gy = pad.top + (height / 3) * line;
      ctx.beginPath();
      ctx.moveTo(pad.left, gy);
      ctx.lineTo(cssWidth - pad.right, gy);
      ctx.stroke();
    }

    // area
    const gradient = ctx.createLinearGradient(0, pad.top, 0, pad.top + height);
    gradient.addColorStop(0, "rgba(22,126,121,.20)");
    gradient.addColorStop(1, "rgba(22,126,121,0)");
    ctx.beginPath();
    series.forEach((point, index) => {
      if (index === 0) ctx.moveTo(x(index), y(point.clicks));
      else ctx.lineTo(x(index), y(point.clicks));
    });
    ctx.lineTo(x(series.length - 1), pad.top + height);
    ctx.lineTo(x(0), pad.top + height);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    // line
    ctx.beginPath();
    series.forEach((point, index) => {
      if (index === 0) ctx.moveTo(x(index), y(point.clicks));
      else ctx.lineTo(x(index), y(point.clicks));
    });
    ctx.strokeStyle = "#167e79";
    ctx.lineWidth = 2;
    ctx.lineJoin = "round";
    ctx.stroke();

    // labels
    ctx.fillStyle = "#64798a";
    ctx.font = "10px ui-monospace, Menlo, monospace";
    ctx.textAlign = "center";
    series.forEach((point, index) => {
      if (index % 2 === 0 || index === series.length - 1) {
        const label = point.day.slice(5);
        ctx.fillText(label, x(index), cssHeight - 8);
      }
    });
    ctx.textAlign = "right";
    ctx.fillText(String(max), pad.left - 6, pad.top + 8);
    ctx.fillText("0", pad.left - 6, pad.top + height);
  }

  drawChart();
  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(drawChart, 120);
  });
})();
