(() => {
  "use strict";
  const panel = document.getElementById("dashboard-customer");
  if (!panel) return;
  // Keep callback invitations visible when the active call returns to setup.
  const activeScreen = document.getElementById("screen-active-call");
  function placePanel() {
    if (!activeScreen) return;
    const anchor = activeScreen.style.display === "none"
      ? document.getElementById("setup-support-anchor")
      : document.getElementById("active-support-anchor");
    if (anchor && (panel.parentNode !== anchor.parentNode || panel.nextElementSibling !== anchor))
      anchor.parentNode.insertBefore(panel, anchor);
  }
  if (activeScreen) {
    new MutationObserver(placePanel).observe(activeScreen, {attributes:true, attributeFilter:["style"]});
    placePanel();
  }
  const status = document.createElement("p"),
    controls = document.createElement("div");
  panel.append(status, controls);
  let source = null,
    callbackRoom = null,
    last = null, controlsSignature = "", updateTask = null, updatePending = false;
  function button(text, run) {
    const b = document.createElement("button");
    b.textContent = text;
    b.className = "account-button";
    b.onclick = async () => {
      b.disabled = true;
      try {
        await run();
      } catch (e) {
        status.textContent = e.message;
      } finally {
        b.disabled = false;
      }
    };
    return b;
  }
  async function api(action, body = {}) {
    const r = await fetch("/api/customer/" + action, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Customer-Request": "1",
        "Idempotency-Key": crypto.randomUUID(),
      },
      body: JSON.stringify(body),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "Yêu cầu thất bại");
    return d;
  }
  async function callback(data) {
    if (data.demo) {
      status.textContent =
        "Demo offline: đã nhận gọi lại, không có âm thanh thật.";
      return;
    }
    if (!window.LivekitClient) throw new Error("LiveKit Client chưa sẵn sàng");
    
    callbackRoom = new LivekitClient.Room();
    callbackRoom.on(LivekitClient.RoomEvent.TrackSubscribed, (track) => {
      if (track.kind === "audio") panel.append(track.attach());
    });
    callbackRoom.on(LivekitClient.RoomEvent.TrackUnsubscribed, (track) =>
      track.detach().forEach((el) => el.remove()),
    );
    await callbackRoom.connect(data.url, data.token);
    await callbackRoom.startAudio();
    await callbackRoom.localParticipant.setMicrophoneEnabled(!document.getElementById('start-typed')?.checked);
    const joined = callbackRoom;
    callbackRoom.on(LivekitClient.RoomEvent.Disconnected, () => {
      if (callbackRoom === joined) callbackRoom = null;
      window.dispatchEvent(new CustomEvent('parrotgo:callback-ended', {detail:{room:joined}}));
    });
    window.dispatchEvent(new CustomEvent('parrotgo:callback-connected', {detail:{room:joined}}));
  }
  async function update() {
    updatePending = true;
    if (updateTask) return updateTask;
    updateTask = (async () => {
      while (updatePending) { updatePending = false; await readStatus(); }
    })();
    try { await updateTask; } finally { updateTask = null; }
  }
  async function readStatus() {
    const r = await fetch("/api/customer/status");
    if (!r.ok) return;
    last = await r.json();
    const req = last.request;
    // Ended calls without pending support have no action on the setup form.
    panel.hidden = last.lifecycle === 'ended' && !last.invite && !callbackRoom && !['waiting', 'claimed', 'callback'].includes(req?.status);
    status.textContent = last.demo ? "Demo offline · " : "";
    status.textContent += {
      bot: "Đang nói với ParrotGo",
      waiting: "Đang chờ tổng đài viên",
      connecting: "Đang kết nối tổng đài viên",
      operator: "Tổng đài viên đang hỗ trợ",
      reconnecting: "Tổng đài viên đang nối lại",
      ended:
        req?.status === "callback"
          ? "Đã ngắt thoại. Giữ trang mở để nhận gọi lại."
          : "Cuộc gọi đã kết thúc",
    }[last.lifecycle];
    panel.dataset.lifecycle = last.lifecycle;
    if (last.lifecycle === "bot") status.textContent = "";
    window.dispatchEvent(
      new CustomEvent("parrotgo:lifecycle", { detail: last }),
    );
    if (last.invite) status.textContent += " · Có lời mời gọi lại (30 giây)";
    const signature = JSON.stringify([last.call_id, last.lifecycle, req?.status, last.invite?.invite_id, Boolean(callbackRoom), callbackRoom?.localParticipant.isMicrophoneEnabled]);
    if (signature === controlsSignature) return;
    controlsSignature = signature;
    controls.replaceChildren();
    if (last.lifecycle === "bot")
      controls.append(
        button("Cần tổng đài viên hỗ trợ?", async () => {
          await api("handoff");
          await update();
        }),
      );
    if (["waiting", "claimed", "callback"].includes(req?.status))
      controls.append(
        button("Hủy yêu cầu", async () => {
          if (
            confirm("Hủy yêu cầu hỗ trợ? Booking đã xác nhận vẫn được giữ.")
          ) {
            await api("cancel");
            await update();
          }
        }),
      );
    if (last.invite) {
      controls.append(
        button("Nhận", async () => {
          const invite = last.invite;
          const data = await api("answer", {
            invite_id: invite.invite_id,
            accept: true,
          });
          await callback(data);
          await update();
        }),
        button("Từ chối", async () => {
          await api("answer", {
            invite_id: last.invite.invite_id,
            accept: false,
          });
          await update();
        }),
      );
    }
    if (callbackRoom) {
      controls.append(
        button(
          callbackRoom.localParticipant.isMicrophoneEnabled
            ? "Tắt microphone"
            : "Bật microphone",
          async () => {
            await callbackRoom.localParticipant.setMicrophoneEnabled(
              !callbackRoom.localParticipant.isMicrophoneEnabled,
            );
            await update();
          },
        ),
        button("Ngắt máy", async () => {
          await callbackRoom.disconnect();
          callbackRoom = null;
          await update();
        }),
      );
    }
  }
  async function loadBooking() {
    // Only the signed-in owner gets a summary; anyone else receives 404 and nothing is shown.
    const r = await fetch("/api/customer/booking", { cache: "no-store" });
    if (!r.ok) return;
    const summary = await r.json();
    if (summary.booking_status === "booked")
      window.dispatchEvent(new CustomEvent("parrotgo:booking-summary", { detail: summary }));
  }
  async function restore(token, reload = false) {
    await api("restore", { access_token: token });
    localStorage.pgCustomerAccess = token;
    await update();
    if (reload) await loadBooking().catch(() => {});
    await api("heartbeat");
    source?.close();
    source = new EventSource("/api/customer/events");
    source.addEventListener("sync", () => update().catch(() => {}));
    source.addEventListener("update", () => update().catch(() => {}));
  }
  window.addEventListener("parrotgo:call-created", (event) =>
    restore(event.detail.access_token).catch(
      (e) => (status.textContent = e.message),
    ),
  );
  const restoreButton = document.getElementById("restore-button");
  if (restoreButton)
    restoreButton.onclick = () =>
      restore(document.getElementById("restore-token").value).catch(
        (e) =>
          (document.getElementById("restore-error").textContent = e.message),
      );
  if (localStorage.pgCustomerAccess)
    restore(localStorage.pgCustomerAccess, true).catch(() => {});
  setInterval(() => {
    if (last) {
      api("heartbeat").catch(() => {});
      update().catch(() => {});
    }
  }, 10000);
})();
