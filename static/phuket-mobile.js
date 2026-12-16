(function () {
  function toast(msg) {
    let el = document.getElementById("arran-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "arran-toast";
      el.style.cssText =
        "position:fixed;left:12px;right:12px;bottom:12px;z-index:99999;" +
        "background:#0f172a;color:#ecfdf5;border:1px solid #10b981;" +
        "border-radius:10px;padding:10px 14px;font-size:13px;" +
        "box-shadow:0 6px 20px rgba(0,0,0,0.45);";
      document.body.appendChild(el);
    }
    el.textContent = msg;
    clearTimeout(window.__arranToastTimer);
    window.__arranToastTimer = setTimeout(() => {
      if (el && el.parentNode) el.parentNode.removeChild(el);
    }, 3500);
  }

  async function loadH123() {
    const box = document.getElementById("phuket-live-box");
    const meta = document.getElementById("grid-meta");
    if (!box) return;
    try {
      const res = await fetch("/api/nodes", { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || !data.nodes) {
        box.textContent = "โหลดสถานะโหนดไม่สำเร็จ (HTTP " + res.status + ")";
        return;
      }
      box.innerHTML = ["phuket-h1", "phuket-h2", "phuket-h3"]
        .map((id) => {
          const n = data.nodes[id] || {};
          const st = n.status || "ONLINE";
          const note = n.note || "-";
          const col =
            st === "ONLINE" ? "#22c55e" : st === "ALERT" ? "#f59e0b" : "#ef4444";
          return (
            "<div style='padding:5px 0;border-bottom:1px solid #1e293b;'>" +
            "<strong>" +
            id +
            "</strong> · " +
            "<span style='color:" +
            col +
            ";font-weight:bold;'>" +
            st +
            "</span> · " +
            "<span>" +
            note +
            "</span></div>"
          );
        })
        .join("");
      if (meta) {
        meta.textContent =
          "สถานะคำสั่งโหนด: อัปเดตสดแล้ว (" + (data.count || 15) + " โหนด)";
      }
    } catch (e) {
      box.textContent = "เชื่อมต่อ /api/nodes ไม่ได้: " + e.message;
    }
  }

  async function sendGrid(id, status, note) {
    toast("⏳ กำลังส่งคำสั่งไปที่ " + id + "...");
    try {
      const res = await fetch("/api/grid-command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, status, note }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.ok !== false) {
        toast("✅ " + id + " -> " + status + " (" + note + ")");
        await loadH123();
      } else {
        toast("⚠️ ไม่สำเร็จ: " + (data.error || data.message || res.status));
      }
    } catch (e) {
      toast("❌ เชื่อมต่อไม่ได้: " + e.message);
    }
  }

  document.addEventListener(
    "click",
    async function (e) {
      const btn = e.target.closest("button, [role='button'], a");
      if (!btn) return;
      const text = (btn.innerText || btn.textContent || "")
        .replace(/\s+/g, " ")
        .trim();
      if (!text) return;

      const nodeSel = document.getElementById("grid-node");
      const statusSel = document.getElementById("grid-status");
      const noteInp = document.getElementById("grid-note");
      const selectedNode = nodeSel && nodeSel.value ? nodeSel.value : "phuket-h1";

      if (text.includes("รีเฟรชสถานะ H1–H3") || text.includes("รีเฟรชทันที")) {
        e.preventDefault();
        toast("🔄 กำลังรีเฟรชสถานะ H1–H3...");
        await loadH123();
        toast("✅ อัปเดตสถานะ H1–H3 แล้ว");
        return;
      }
      if (text.includes("ดู Event ล่าสุด")) {
        e.preventDefault();
        try {
          const r = await fetch("/api/events", { cache: "no-store" });
          const d = await r.json();
          const ev = d && Array.isArray(d.events) ? d.events[0] : null;
          toast(
            ev
              ? "📜 ล่าสุด: [" + ev.node_id + "] " + ev.detail
              : "📜 ยังไม่มี Event"
          );
        } catch (err) {
          toast("❌ โหลด Event ไม่ได้: " + err.message);
        }
        return;
      }
      if (text.includes("ยิง ONLINE")) {
        e.preventDefault();
        if (statusSel) statusSel.value = "ONLINE";
        await sendGrid(selectedNode, "ONLINE", "Quick ONLINE");
        return;
      }
      if (text.includes("ยิง ALERT")) {
        e.preventDefault();
        if (statusSel) statusSel.value = "ALERT";
        await sendGrid(selectedNode, "ALERT", "Quick ALERT");
        return;
      }
      if (text.includes("ยิง OFFLINE")) {
        e.preventDefault();
        if (statusSel) statusSel.value = "OFFLINE";
        await sendGrid(selectedNode, "OFFLINE", "Quick OFFLINE");
        return;
      }
      if (text.includes("ส่งคำสั่งโหนดภูเก็ต")) {
        e.preventDefault();
        const st = statusSel && statusSel.value ? statusSel.value : "ONLINE";
        const nt =
          noteInp && noteInp.value && noteInp.value.trim()
            ? noteInp.value.trim()
            : "Command -> " + st;
        await sendGrid(selectedNode, st, nt);
        return;
      }
      if (text.includes("H1: แอร์ 24°C") || text.includes("แอร์ 24")) {
        e.preventDefault();
        await sendGrid("phuket-h1", "ONLINE", "แอร์ 24°C");
        return;
      }
      if (text.includes("H2: ล็อกบ้าน") || text.includes("ล็อกบ้าน")) {
        e.preventDefault();
        await sendGrid("phuket-h2", "ONLINE", "ล็อกบ้าน");
        return;
      }
      if (text.includes("H3: เปิดไฟ") || text.includes("เปิดไฟ")) {
        e.preventDefault();
        await sendGrid("phuket-h3", "ONLINE", "เปิดไฟ");
        return;
      }
    },
    true
  );

  loadH123();
  setInterval(loadH123, 15000);
})();
