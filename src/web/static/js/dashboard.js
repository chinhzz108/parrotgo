(() => {
  "use strict";
  const $ = (id) => document.getElementById(id),
    form = $("booking-form");
  const device =
    sessionStorage.pgDevice || (sessionStorage.pgDevice = crypto.randomUUID());
  let csrf = "",
    email = "",
    demo = false,
    tab = "waiting",
    offset = 0,
    current = null,
    token = "",
    room = null,
    roomCallId = null,
    dirty = false,
    saveTimer = null,
    paused = false,
    ring = true,
    stream = null,
    payload = {},
    saving = null,
    editGeneration = 0,
    selectionVersion = 0,
    listPending = false, listTask = null, detailRequest = 0,
    refreshTimer = null, refreshBusy = false, refreshList = false, refreshDetail = false;
  const labels = {
    bot: "Bot đang hỗ trợ",
    waiting: "Đang chờ",
    connecting: "Đang kết nối",
    operator: "Tổng đài viên",
    reconnecting: "Đang nối lại",
    ended: "Đã kết thúc",
    collecting: "Đang thu thập",
    booked: "Đã đặt xe",
    canceled: "Đã hủy",
    operator_required: "Cần tổng đài viên",
    confirm: "Xác nhận",
    modify: "Sửa",
    cancel: "Hủy",
  };
  const label = (value) => labels[value] || value;
  function paintStatus() {
    if (current) {
      const start = current.rooms.at(-1)?.created_at || current.created_at,
        end = current.rooms.at(-1)?.ended_at || Date.now() / 1000;
      const seconds = Math.max(0, Math.floor(end - start));
      $("call-status").textContent =
        `${label(current.lifecycle)} · ${label(current.booking_status)} · ${Math.floor(seconds / 60)} phút ${seconds % 60} giây · ${time(current.created_at)}`;
    }
  }
  const time = (t) =>
    new Date(t * 1000).toLocaleString("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
    });
  function message(text) {
    $("message").textContent = text;
  }
  function setupDemo() {
    $("demo-scenarios").hidden = !demo;
    $("demo-login").hidden = !demo;
  }
  async function api(path, body, method = "POST", key) {
    const response = await fetch(path, {
      method: body === undefined ? "GET" : method,
      headers:
        body === undefined
          ? {}
          : {
              "Content-Type": "application/json",
              "X-CSRF-Token": csrf,
              "Idempotency-Key": key || crypto.randomUUID(),
            },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 401)
        message(
          "Phiên hết hạn. Đăng nhập lại trước thao tác mới; âm thanh đang nối được giữ.",
        );
      throw new Error(data.detail || "Yêu cầu thất bại");
    }
    return data;
  }
  function filters() {
    const p = new URLSearchParams({
      tab,
      query: $("query").value,
      offset,
      limit: 20,
    });
    if ($("since").value)
      p.set(
        "since",
        new Date($("since").value + "T00:00:00+07:00").getTime() / 1000,
      );
    if ($("until").value)
      p.set(
        "until",
        new Date($("until").value + "T23:59:59+07:00").getTime() / 1000,
      );
    return p;
  }
  async function list() {
    listPending = true;
    if (listTask) return listTask;
    listTask = (async () => {
      while (listPending) {
        listPending = false;
        const selected = filters().toString();
        const rows = await api("/api/dashboard/calls?" + selected);
        if (selected !== filters().toString()) { listPending = true; continue; }
        renderList(rows);
      }
    })();
    try { await listTask; } finally { listTask = null; }
  }
  function reconcile(container, nodes) {
    const keep = new Set(nodes);
    for (const child of [...container.children]) if (!keep.has(child)) child.remove();
    nodes.forEach((node, index) => {
      if (container.children[index] !== node) container.insertBefore(node, container.children[index] || null);
    });
  }
  function renderList(rows) {
    const existing = new Map([...$("call-list").children].map(b => [b.dataset.callId, b]));
    const nodes = [];
    for (const c of rows) {
      const b = existing.get(c.call_id) || document.createElement("button");
      nodes.push(b);
      if (!existing.has(c.call_id)) b.className = "call-row";
      b.dataset.lifecycle = c.lifecycle;
      b.dataset.callId = c.call_id;
      b.classList.toggle("is-open", current?.call_id === c.call_id);
      b.setAttribute("aria-pressed", String(current?.call_id === c.call_id));
      const signature = JSON.stringify([c.customer_phone, c.lifecycle, c.created_at, c.online, tab]);
      if (b.dataset.signature === signature) continue;
      b.dataset.signature = signature;
      const customer = document.createElement("span"),
        phone = document.createElement("strong"),
        reference = document.createElement("small"),
        status = document.createElement("span"),
        timestamp = document.createElement("span"),
        arrow = document.createElement("span");
      customer.className = "call-customer";
      phone.textContent = c.customer_phone || "Khách hàng";
      reference.textContent = "Mã " + c.call_id.slice(0, 12);
      customer.append(phone, reference);
      status.className = "status-badge";
      status.textContent = label(c.lifecycle);
      timestamp.className = "call-time";
      timestamp.textContent = time(c.created_at);
      if (tab === "callback") timestamp.textContent += c.online ? " · Đang mở trang" : " · Không trực tuyến";
      arrow.className = "row-arrow";
      arrow.textContent = "→";
      b.title = "Xem chi tiết cuộc gọi";
      arrow.setAttribute("aria-hidden", "true");
      b.replaceChildren(customer, status, timestamp, arrow);
      b.onclick = guard(() => open(c.call_id));

    }
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      const title = document.createElement("strong"), hint = document.createElement("p");
      title.textContent = "Chưa có cuộc gọi";
      hint.textContent = "Cuộc gọi sẽ xuất hiện tại đây. Bạn có thể đổi tab hoặc điều chỉnh bộ lọc.";
      empty.append(title, hint);
      nodes.push(existing.get(undefined) || empty);
    }
    reconcile($("call-list"), nodes);
    $("page").textContent = `Trang ${offset / 20 + 1}`;
    $("prev").disabled = !offset;
    $("next").disabled = rows.length < 20;
  }
  function field(name) {
    return form.elements.namedItem(name);
  }
  function fill(p) {
    payload = structuredClone(p);
    payload.slots = payload.slots || {};
    const s = payload.slots;
    field("name").value = p.name || "";
    field("phone").value = p.phone || "";
    for (const role of ["pickup", "destination"]) {
      field(role).value = s[role]?.raw || s[role]?.formatted || "";
      field(role + "_note").value = s[role]?.note || "";
      $(role + "-result").textContent =
        s[role]?.status === "confirmed" ? s[role].formatted : "Chưa xác nhận";
    }
    field("vehicle").value = s.vehicle_type?.value || "oto_4_cho";
    const pickupValue = s.pickup_time?.value;
    field("pickup_now").checked = !pickupValue || pickupValue === "now";
    field("pickup_time").value = !pickupValue || pickupValue === "now" ? "" : new Date(pickupValue).toLocaleString("sv-SE", {timeZone:"Asia/Ho_Chi_Minh"}).slice(0,16).replace(" ","T");
    field("passengers").value = s.passengers?.value || 1;
    field("stops").value = (s.stopovers || [])
      .map((x) => x.address.raw || x.address.formatted)
      .join("\n");
    field("note").value = s.general_note || "";
    dirty = false;
  }
  function read() {
    const s = payload.slots || {};
    for (const role of ["pickup", "destination"])
      s[role] = {
        ...s[role],
        raw: field(role).value,
        note: field(role + "_note").value,
      };
    s.vehicle_type = { value: field("vehicle").value, status: "confirmed" };
    s.pickup_time = {
      value: field("pickup_now").checked ? "now" : field("pickup_time").value + "+07:00",
      raw: field("pickup_now").checked ? "now" : field("pickup_time").value + "+07:00",
      status: "confirmed",
    };
    s.passengers = {
      value: Number(field("passengers").value),
      status: "confirmed",
    };
    s.general_note = field("note").value;
    return {
      ...payload,
      name: field("name").value,
      phone: field("phone").value,
      slots: s,
    };
  }
  function closeDetail() {
    window.pgAdminSelect?.(null);
    clearTimeout(saveTimer);
    selectionVersion++;
    current = null;
    token = "";
    dirty = false;
    $("detail").hidden = true;
    for (const row of document.querySelectorAll(".call-row")) {
      row.classList.remove("is-open");
      row.setAttribute("aria-pressed", "false");
    }
  }
  function revealDetail(refresh) {
    if (refresh) return;
    if (!window.matchMedia?.("(min-width: 1024px)").matches) $("detail").scrollIntoView({ block: "start" });
    $("call-title").focus({ preventScroll: true });
  }
  async function open(id, refresh = false) {
    if (!refresh && dirty && !confirm("Có nội dung chưa lưu. Chuyển cuộc gọi?"))
      return;
    const version = refresh ? selectionVersion : ++selectionVersion;
    const request = ++detailRequest;
    const previous = refresh && current?.call_id === id ? current.transcripts : [];
    const interim = previous.filter(t => !t.is_final);
    const cursor = interim.length ? Math.min(...interim.map(t => t.id)) : previous.at(-1)?.id || 0;
    const c = await api("/api/dashboard/calls/" + id + "?after_id=" + cursor);
    while (c.transcripts.length && c.transcripts.length % 1000 === 0) {
      const rows = await api(`/api/dashboard/transcripts/${id}?after_id=${c.transcripts.at(-1).id}&limit=1000`);
      if (version !== selectionVersion || request !== detailRequest) return;
      c.transcripts.push(...rows);
      if (rows.length < 1000) break;
    }
    if (version !== selectionVersion || request !== detailRequest) return;
    c.transcripts = [...new Map([...previous, ...c.transcripts].map(t => [t.id, t])).values()].sort((a,b) => a.id-b.id);
    if (refresh && current?.call_id === id && current.lifecycle !== "ended" && c.lifecycle === "ended" && !dirty && !saving) {
      const endedRoom = roomCallId === id ? room : null;
      if (endedRoom) { room = null; roomCallId = null; }
      closeDetail();
      if (endedRoom) await endedRoom.disconnect();
      await heartbeat();
      message("Cuộc gọi đã kết thúc. Xem lại trong Lịch sử hoặc Gọi lại.");
      return;
    }
    if (current?.call_id !== id) {
      token = "";
      fill(c.draft.payload);
      editGeneration++;
    } else if (!dirty && !saving) {
      if (JSON.stringify(payload) !== JSON.stringify(c.draft.payload)) fill(c.draft.payload);
    }
    else c.draft.revision = current.draft.revision;
    current = c;
    window.pgAdminSelect?.(c);
    for (const row of document.querySelectorAll(".call-row")) {
      const selected = row.dataset.callId === id;
      row.classList.toggle("is-open", selected);
      row.setAttribute("aria-pressed", String(selected));
    }
    $("detail").hidden = false;
    $("call-title").textContent = "Cuộc gọi " + id;
    $("call-status").textContent =
      `${label(c.lifecycle)} · ${c.booking_status} · ${time(c.created_at)}`;
    paintStatus();
    $("snapshot").textContent = JSON.stringify(
      { snapshot: c.snapshot, transcript_gaps: c.gaps },
      null,
      2,
    );
    const transcriptNodes = new Map([...$("transcript").children].map(el => [Number(el.dataset.id), el]));
    const utterances = [];
    for (const t of c.transcripts) {
      const el = transcriptNodes.get(t.id) || document.createElement("div");
      el.dataset.id = t.id;
      utterances.push(el);
      el.className = "utterance" + (t.is_final ? "" : " interim");
      el.dataset.speaker = t.speaker;
      const text = `${{ customer: "Khách", bot: "Bot", operator: "Tổng đài viên" }[t.speaker]} · ${time(t.occurred_at)}${t.is_final ? "" : " · tạm"}\n${t.text}`;
      if (el.textContent !== text) el.textContent = text;
    }
    reconcile($("transcript"), utterances);
    $("gaps").textContent = c.gaps.length
      ? "Cảnh báo: có khoảng thiếu transcript / audio; xem dữ liệu chi tiết."
      : "";
    $("audit").textContent = c.audit
      .map((a) => `${time(a.created_at)} · ${label(a.action)} · ${a.reason}`)
      .join("\n");
    const owned = c.owner_email === email && c.owner_device === device;
    $("claim").disabled = paused || c.lifecycle !== "waiting";
    $("join").disabled =
      !owned || !["operator", "reconnecting"].includes(c.lifecycle);
    $("transfer").disabled = c.owner_email !== email || owned;
    $("invite").disabled = paused || c.request?.status !== "callback";
    $("close-request").disabled = c.request?.status !== "callback";
    $("finish").disabled = !owned || c.lifecycle !== "operator";
    for (const el of form.elements)
      el.disabled = !owned || c.lifecycle !== "operator";
    field("pickup_time").disabled = !owned || c.lifecycle !== "operator" || field("pickup_now").checked;
    for (const id of ["claim", "join", "transfer", "invite", "close-request", "finish"]) $(id).hidden = $(id).disabled;
    $("outcome").hidden = $("finish").disabled;
    $("mute").hidden = !owned || c.lifecycle !== "operator";
    $("operator-text-form").hidden = !owned || c.lifecycle !== "operator";
    $("confirm-booking").hidden = c.booking_status === "booked";
    $("modify-booking").hidden = c.booking_status !== "booked";
    $("cancel-booking").hidden = c.booking_status !== "booked";
    $("reload-draft").disabled = false;
    if (owned && !token && c.lifecycle === "operator") {
      const data = await action("token");
      if (version === selectionVersion && request === detailRequest) token = data.claim_token;
    }
    if (version === selectionVersion && request === detailRequest) revealDetail(refresh);
  }
  async function action(name, extra = {}) {
    return api(`/api/dashboard/calls/${current.call_id}/${name}`, {
      device,
      claim_token: token,
      ...extra,
    });
  }
  async function save() {
    if (!dirty || !current || !token) return;
    if (saving) {
      await saving;
      return save();
    }
    const generation = editGeneration,
      call = current.call_id,
      revision = current.draft.revision,
      p = read();
    saving = api(`/api/dashboard/calls/${call}/draft`, {
      device,
      claim_token: token,
      payload: p,
      revision,
    });
    $("saved").textContent = "Đang lưu…";
    try {
      const r = await saving;
      if (current?.call_id === call) {
        current.draft.revision = r.revision;
        if (generation === editGeneration) dirty = false;
        $("saved").textContent = dirty
          ? "Có thay đổi mới chưa lưu"
          : "Đã lưu nháp";
      }
    } catch (e) {
      $("saved").textContent =
        "Lưu lỗi: " +
        e.message +
        " · Nội dung của bạn được giữ. Dùng Tải bản nháp mới để đối chiếu.";
      throw e;
    } finally {
      saving = null;
    }
  }
  async function join() {
    const callId = current.call_id;
    if (!demo) {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      mic.getTracks().forEach((t) => t.stop());
    }
    const data = await action("token");
    token = data.claim_token;
    if (data.demo) {
      message("Demo offline: tiếp quản đã xác nhận, không có âm thanh thật.");
      return;
    }
    if (room) await room.disconnect();
    room = new LivekitClient.Room();
    roomCallId = callId;
    room.on(LivekitClient.RoomEvent.TrackSubscribed, (track) => {
      if (track.kind === "audio") $("remote-audio").append(track.attach());
    });
    room.on(LivekitClient.RoomEvent.TrackUnsubscribed, (track) =>
      track.detach().forEach((el) => el.remove()),
    );
    room.on(LivekitClient.RoomEvent.Disconnected, () =>
      message("Âm thanh mất kết nối. Có thể nối lại trong 60 giây."),
    );
    await room.connect(data.url, data.token);
    await room.startAudio();
    for (
      let i = 0;
      i < 20 && !room.localParticipant.permissions?.canPublish;
      i++
    )
      await new Promise((r) => setTimeout(r, 500));
    await room.localParticipant.setMicrophoneEnabled(true);
    message("Đã nối âm thanh hai chiều.");
  }
  function guard(fn) {
    return async (...args) => {
      try {
        await fn(...args);
      } catch (e) {
        message(e.message);
      }
    };
  }
  $("demo-login").onclick = guard(async () => {
    await api("/api/auth/demo", {});
    await start();
  });
  $("demo-call").onclick = guard(async () => {
    const c = await api("/api/dashboard/demo/call", {});
    await list();
    await open(c.call_id);
    message(
      "Mở /dashboard-demo-customer để thử trang khách; mã khôi phục: " +
        c.access_token,
    );
  });
  $("search").onclick = guard(async () => {
    offset = 0;
    await list();
  });
  $("prev").onclick = guard(async () => {
    offset = Math.max(0, offset - 20);
    await list();
  });
  $("next").onclick = guard(async () => {
    offset += 20;
    await list();
  });
  $("operator-text-form").onsubmit = guard(async (event) => {
    event.preventDefault();
    const input = $("operator-text");
    const text = input.value.trim();
    if (!text || !current) return;
    if (input.dataset.pendingText !== text || input.dataset.pendingCall !== current.call_id) {
      delete input.dataset.pendingId;
    }
    const id = input.dataset.pendingId || crypto.randomUUID();
    input.dataset.pendingId = id;
    input.dataset.pendingText = text;
    input.dataset.pendingCall = current.call_id;
    await action("text", {text, message_id: id});
    input.value = "";
    delete input.dataset.pendingId;
  });
  $("export-call").onclick = () => {
    if (current) location.href = "/api/dashboard/export.zip?call_id=" + encodeURIComponent(current.call_id);
  };
  $("export").onclick = () =>
    (location.href = "/api/dashboard/export.zip?" + filters());
  $("export-all").onclick = () => {
    const selected = filters();
    selected.set('tab', 'all');
    location.href = '/api/dashboard/export.zip?' + selected;
  };
  for (const b of document.querySelectorAll("[data-tab]"))
    b.onclick = guard(async () => {
      tab = b.dataset.tab;
      offset = 0;
      document
        .querySelectorAll("[data-tab]")
        .forEach((x) => {
          x.classList.toggle("selected", x === b);
          x.setAttribute("aria-pressed", String(x === b));
        });
      await list();
    });
  $("claim").onclick = guard(async () => {
    if (!demo) {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      mic.getTracks().forEach((t) => t.stop());
    }
    const c = await action("claim");
    token = c.claim_token;
    message("Đang chờ worker dừng bot…");
    for (let i = 0; i < 30; i++) {
      await new Promise((r) => setTimeout(r, 500));
      const d = await api("/api/dashboard/calls/" + current.call_id);
      if (d.lifecycle === "operator") {
        await open(d.call_id, true);
        await join();
        return;
      }
    }
    await action("release");
    throw new Error("Worker chưa xác nhận; đã trả quyền nhận.");
  });
  $("join").onclick = guard(join);
  $("transfer").onclick = guard(async () => {
    if (!confirm("Thu hồi quyền thiết bị cũ và chuyển sang thiết bị này?"))
      return;
    const c = await action("transfer", { confirmed: true });
    token = c.claim_token;
    message("Đang chờ worker thu hồi quyền thiết bị cũ.");
  });
  $("invite").onclick = guard(async () => {
    await action("invite");
    message("Đã gửi lời mời, chờ tối đa 30 giây.");
  });
  $("close-request").onclick = guard(async () => {
    if (confirm("Đóng yêu cầu gọi lại?")) {
      await action("close");
      await list();
    }
  });
  $("finish").onclick = guard(async () => {
    await save();
    const outcome = $("outcome").value;
    if (!outcome) throw new Error("Chọn kết quả kết thúc.");
    const callId = current.call_id;
    await action("finish", { outcome });
    const finishedRoom = roomCallId === callId ? room : null;
    if (finishedRoom) { room = null; roomCallId = null; }
    closeDetail();
    if (finishedRoom) await finishedRoom.disconnect();
    await list();
    await heartbeat();
    message("Đã kết thúc cuộc gọi. Chọn cuộc tiếp theo; hồ sơ được giữ trong Lịch sử hoặc Gọi lại.");
    $("workspace").scrollIntoView({ block: "start" });
  });
  $("close-detail").onclick = guard(async () => {
    if (dirty && !confirm("Có nội dung chưa lưu. Đóng chi tiết?")) return;
    closeDetail();
    $("workspace").scrollIntoView({ block: "start" });
  });
  $("mute").onclick = guard(async () => {
    if (room) {
      const enabled = room.localParticipant.isMicrophoneEnabled;
      await room.localParticipant.setMicrophoneEnabled(!enabled);
      $("mute").textContent = enabled ? "Bật microphone" : "Tắt microphone";
    }
  });
  form.addEventListener("input", (e) => {
    if (e.target.name === "pickup_now") field("pickup_time").disabled = field("pickup_now").checked;
    dirty = true;
    editGeneration++;
    if (["pickup", "destination"].includes(e.target.name)) {
      const s = payload.slots || {};
      s[e.target.name] = { ...s[e.target.name], status: "extracted" };
      payload.slots = s;
      $(e.target.name + "-result").textContent = "Cần xác minh lại";
    }
    if (e.target.name === "stops") {
      payload.slots.stopovers = [];
    }
    $("saved").textContent = "Chưa lưu";
    clearTimeout(saveTimer);
    saveTimer = setTimeout(guard(save), 1000);
  });
  for (const b of document.querySelectorAll("[data-address]"))
    b.onclick = guard(async () => {
      const role = b.dataset.address,
        slot = await api("/api/dashboard/address", {
          raw: field(role).value,
          role,
        });
      if (!slot.service_area_allowed || !slot.formatted)
        throw new Error("Địa chỉ chưa đủ dữ liệu hoặc ngoài phạm vi.");
      if (!confirm("Xác nhận địa chỉ: " + slot.formatted + "?")) return;
      slot.status = "confirmed";
      slot.requires_confirmation = false;
      (payload.slots || (payload.slots = {}))[role] = slot;
      $(role + "-result").textContent = slot.formatted;
      dirty = true;
      editGeneration++;
      await save();
    });
  $("verify-stops").onclick = guard(async () => {
    const stops = [];
    for (const raw of field("stops")
      .value.split("\n")
      .map((s) => s.trim())
      .filter(Boolean)) {
      const a = await api("/api/dashboard/address", { raw, role: "stopover" });
      if (!a.service_area_allowed || !a.formatted)
        throw new Error("Điểm dừng chưa xác minh: " + raw);
      if (!confirm("Xác nhận điểm dừng: " + a.formatted + "?")) return;
      a.status = "confirmed";
      a.requires_confirmation = false;
      stops.push({ order: stops.length + 1, address: a });
    }
    payload.slots.stopovers = stops;
    $("stop-results").textContent = stops
      .map((x) => x.address.formatted)
      .join("; ");
    dirty = true;
    editGeneration++;
    await save();
  });
  for (const [id, name] of [
    ["confirm-booking", "confirm"],
    ["modify-booking", "modify"],
    ["cancel-booking", "cancel"],
  ])
    $(id).onclick = guard(async () => {
      if (field("stops").value.trim() && !payload.slots?.stopovers?.length)
        throw new Error("Cần xác minh điểm dừng.");
      await save();
      if (!confirm("Xác nhận thao tác booking?")) return;
      const result = await action(name, {
        payload: read(),
        revision: current.draft.revision,
        reason: field("reason").value,
      });
      message("Đã commit booking " + result.booking_id + " · " + result.status);
      await open(current.call_id, true);
    });
  $("reload-draft").onclick = guard(async () => {
    if (dirty) {
      const text = JSON.stringify(read(), null, 2);
      $("local-copy").textContent = text;
      $("draft-backup").hidden = false;
      if (
        !confirm(
          "Tải nháp mới? Nội dung hiện tại được giữ trong phần dữ liệu bên dưới.",
        )
      )
        return;
    }
    const c = await api("/api/dashboard/calls/" + current.call_id);
    current = c;
    window.pgAdminSelect?.(c);
    fill(c.draft.payload);
    $("saved").textContent = "Đã tải nháp mới";
  });
  $("pause").onclick = guard(async () => {
    paused = !paused;
    $("pause").setAttribute("aria-pressed", String(paused));
    $("pause").setAttribute("aria-label", paused ? "Sẵn sàng" : "Tạm nghỉ");
    $("pause").title = paused ? "Sẵn sàng" : "Tạm nghỉ";
    await heartbeat();
    if (current) await open(current.call_id, true);
  });
  $("ring").onclick = () => {
    ring = !ring;
    $("ring").setAttribute("aria-pressed", String(!ring));
    $("ring").setAttribute("aria-label", ring ? "Tắt chuông" : "Bật chuông");
    $("ring").title = ring ? "Tắt chuông" : "Bật chuông";
  };
  $("logout").onclick = guard(async () => {
    await window.pgAdminStop?.();
    await api("/api/auth/logout", {});
    stream?.close();
    csrf = "";
    $("workspace").hidden = true;
    $("login").hidden = false;
    message("Đã đăng xuất.");
  });
  async function heartbeat() {
    setupDemo();
    const busy = room || (current?.owner_email === email && ['connecting','operator','reconnecting'].includes(current.lifecycle));
    const status = busy ? 'busy' : paused ? 'paused' : 'ready';
    $("availability").textContent = {busy:'Bận',paused:'Tạm nghỉ',ready:'Sẵn sàng'}[status];
    if (csrf)
      await api("/api/dashboard/presence", {
        status,
      });
  }
  function scheduleRefresh(updateList, updateDetail) {
    refreshList ||= updateList;
    refreshDetail ||= updateDetail;
    if (refreshTimer || refreshBusy) return;
    refreshTimer = setTimeout(guard(async () => {
      refreshTimer = null;
      refreshBusy = true;
      const lists = refreshList, details = refreshDetail;
      refreshList = refreshDetail = false;
      try {
        if (lists) await list();
        if (details && current) await open(current.call_id, true);
      } finally {
        refreshBusy = false;
        if (refreshList || refreshDetail) scheduleRefresh(false, false);
      }
    }), 250);
  }
  async function start() {
    const s = await api("/api/auth/session");
    csrf = s.csrf;
    email = s.email;
    demo = s.demo;
    $("identity").textContent = email;
    $("mode").textContent = demo ? "Demo offline · không có âm thanh thật" : "";
    $("demo-call").hidden = !demo;
    $("login").hidden = true;
    $("workspace").hidden = false;
    await list();
    stream?.close();
    stream = new EventSource("/api/dashboard/events");
    stream.addEventListener("sync", () => scheduleRefresh(true, true));
    stream.addEventListener(
      "update",
      guard(async (e) => {
        const event = JSON.parse(e.data);
        const listChanged = !["transcript.updated", "transcript.gap", "draft.saved", "command.pending", "command.completed"].includes(event.topic);
        scheduleRefresh(listChanged, current?.call_id === event.call_id);
        if (ring && event.topic === "handoff.requested") {
          try {
            const a = new AudioContext(),
              o = a.createOscillator();
            o.connect(a.destination);
            o.start();
            o.stop(a.currentTime + 0.15);
            o.onended = () => a.close();
          } catch {}
        }
      }),
    );
    stream.addEventListener("auth_expired", () => {
      stream.close();
      message("Phiên hết hạn. Mở đăng nhập Google để tiếp tục.");
      $("login").hidden = false;
    });
    stream.onerror = () =>
      message("Realtime đang nối lại; dữ liệu đã lưu vẫn được giữ.");
    await heartbeat();
  }
  $("run-scenario").onclick = guard(async () => {
    await action("demo", { scenario: $("scenario").value });
    await open(current.call_id, true);
    await list();
  });
  setInterval(paintStatus, 1000);
  setInterval(() => guard(heartbeat)(), 10000);
  guard(async () => {
    const config = await api('/api/auth/config');
    demo = config.demo;
    setupDemo();
    await start();
    setupDemo();
  })();
})();
