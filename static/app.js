(() => {
  "use strict";

  const DEFAULT_SETTINGS = {
    sensitivity: 1.6,
    scrollSpeed: 1.2,
    accel: true,
    naturalScroll: true,
    tapClick: true,
    tapDrag: false,
    haptics: true,
    forceLandscape: true,
    inverted: false,
    showButtons: false,
  };

  function loadSettings() {
    try {
      const saved = JSON.parse(localStorage.getItem("tp_settings") || "{}");
      return { ...DEFAULT_SETTINGS, ...saved };
    } catch {
      return { ...DEFAULT_SETTINGS };
    }
  }

  function saveSettings(settings) {
    try {
      localStorage.setItem("tp_settings", JSON.stringify(settings));
    } catch {
      // Ignore storage errors in private browsing.
    }
  }

  const settings = loadSettings();

  // DOM elements
  const appEl = document.getElementById("app");
  const pad = document.getElementById("pad");
  const padHint = document.getElementById("padHint");
  const gestureBadge = document.getElementById("gestureBadge");
  const statusDot = document.getElementById("statusDot");
  const statusText = document.getElementById("statusText");
  const pingText = document.getElementById("pingText");

  const btnInvert = document.getElementById("btnInvert");
  const btnKeyboard = document.getElementById("btnKeyboard");
  const btnMedia = document.getElementById("btnMedia");
  const btnFullscreen = document.getElementById("btnFullscreen");
  const btnSettings = document.getElementById("btnSettings");
  const btnExit = document.getElementById("btnExit");
  const btnCloseSettings = document.getElementById("btnCloseSettings");

  const mediaDrawer = document.getElementById("mediaDrawer");
  const keyboardDrawer = document.getElementById("keyboardDrawer");
  const kbdInput = document.getElementById("kbdInput");
  const btnEnterKey = document.getElementById("btnEnterKey");
  const btnBackspaceKey = document.getElementById("btnBackspaceKey");

  const mouseButtons = document.getElementById("mouseButtons");
  const btnLeft = document.getElementById("btnLeft");
  const btnDragLock = document.getElementById("btnDragLock");
  const btnRight = document.getElementById("btnRight");

  const settingsModal = document.getElementById("settingsModal");
  const endedModal = document.getElementById("endedModal");
  const btnInstallApp = document.getElementById("btnInstallApp");
  const optSensitivity = document.getElementById("optSensitivity");
  const optScroll = document.getElementById("optScroll");
  const optAccel = document.getElementById("optAccel");
  const optNatural = document.getElementById("optNatural");
  const optTapClick = document.getElementById("optTapClick");
  const optTapDrag = document.getElementById("optTapDrag");
  const optHaptics = document.getElementById("optHaptics");
  const optForceLandscape = document.getElementById("optForceLandscape");
  const optInvert = document.getElementById("optInvert");
  const optShowButtons = document.getElementById("optShowButtons");
  const valSensitivity = document.getElementById("valSensitivity");
  const valScroll = document.getElementById("valScroll");

  const pinModal = document.getElementById("pinModal");
  const pinForm = document.getElementById("pinForm");
  const pinInput = document.getElementById("pinInput");
  const pinError = document.getElementById("pinError");

  // Connection & batching state
  let ws = null;
  let authed = false;
  let shuttingDown = false;
  let shutdownToken = null;
  let backTrapPushed = false;
  let reconnectDelay = 500;
  let pingTimer = null;

  let pendingMoveX = 0;
  let pendingMoveY = 0;
  let pendingScrollX = 0;
  let pendingScrollY = 0;
  let pendingZoom = 0;
  let rafScheduled = false;

  let dragLock = false;
  let activeRotationDeg = 0;
  const activeModifiers = new Set();

  function applyOrientation() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    const isPortrait = w < h;
    const baseDeg = settings.forceLandscape && isPortrait ? 90 : 0;
    activeRotationDeg = (baseDeg + (settings.inverted ? 180 : 0)) % 360;

    if (activeRotationDeg === 90 || activeRotationDeg === 270) {
      appEl.style.width = `${h}px`;
      appEl.style.height = `${w}px`;
    } else {
      appEl.style.width = `${w}px`;
      appEl.style.height = `${h}px`;
    }
    appEl.style.transform = `translate(-50%, -50%) rotate(${activeRotationDeg}deg)`;
    btnInvert.classList.toggle("active", Boolean(settings.inverted));
    if (optInvert) optInvert.checked = Boolean(settings.inverted);
  }

  function mapDelta(rawDx, rawDy) {
    if (activeRotationDeg === 90) return { dx: rawDy, dy: -rawDx };
    if (activeRotationDeg === 180) return { dx: -rawDx, dy: -rawDy };
    if (activeRotationDeg === 270) return { dx: -rawDy, dy: rawDx };
    return { dx: rawDx, dy: rawDy };
  }

  function mapClientPoint(clientX, clientY) {
    const w = window.innerWidth;
    const h = window.innerHeight;
    const ux = clientX - w / 2;
    const uy = clientY - h / 2;
    if (activeRotationDeg === 90) return { x: h / 2 + uy, y: w / 2 - ux };
    if (activeRotationDeg === 180) return { x: w / 2 - ux, y: h / 2 - uy };
    if (activeRotationDeg === 270) return { x: h / 2 - uy, y: w / 2 + ux };
    return { x: clientX, y: clientY };
  }

  function vibrate(ms = 12) {
    if (settings.haptics && navigator.vibrate) {
      navigator.vibrate(ms);
    }
  }

  let badgeTimer = null;
  function showBadge(label) {
    gestureBadge.textContent = label;
    gestureBadge.classList.remove("hidden");
    clearTimeout(badgeTimer);
    badgeTimer = setTimeout(() => gestureBadge.classList.add("hidden"), 900);
  }

  function spawnRipple(clientX, clientY) {
    const pt = mapClientPoint(clientX, clientY);
    const el = document.createElement("span");
    el.className = "touch-ripple";
    el.style.left = `${pt.x}px`;
    el.style.top = `${pt.y}px`;
    pad.appendChild(el);
    setTimeout(() => el.remove(), 380);
  }

  function sendRaw(obj) {
    if (ws && ws.readyState === WebSocket.OPEN && (authed || obj.t === "auth")) {
      ws.send(JSON.stringify(obj));
    }
  }

  function flushMotion() {
    rafScheduled = false;
    if (!authed) {
      pendingMoveX = pendingMoveY = pendingScrollX = pendingScrollY = pendingZoom = 0;
      return;
    }
    if (pendingMoveX !== 0 || pendingMoveY !== 0) {
      sendRaw({ t: "m", x: +pendingMoveX.toFixed(2), y: +pendingMoveY.toFixed(2) });
      pendingMoveX = 0;
      pendingMoveY = 0;
    }
    if (pendingScrollX !== 0 || pendingScrollY !== 0) {
      sendRaw({ t: "s", x: +pendingScrollX.toFixed(3), y: +pendingScrollY.toFixed(3) });
      pendingScrollX = 0;
      pendingScrollY = 0;
    }
    if (pendingZoom !== 0) {
      sendRaw({ t: "z", d: +pendingZoom.toFixed(3) });
      pendingZoom = 0;
    }
  }

  function scheduleFlush() {
    if (!rafScheduled) {
      rafScheduled = true;
      requestAnimationFrame(flushMotion);
    }
  }

  function sendClick(button, action = "tap") {
    flushMotion();
    sendRaw({ t: "c", b: button, a: action });
  }

  function sendKey(key, mods = []) {
    flushMotion();
    const combinedMods = Array.from(new Set([...activeModifiers, ...mods]));
    sendRaw({ t: "k", key, mods: combinedMods });
    clearModifiers();
  }

  function clearModifiers() {
    if (activeModifiers.size === 0) return;
    activeModifiers.clear();
    document.querySelectorAll(".chip.mod").forEach((el) => el.classList.remove("active"));
  }

  function setStatus(mode, text) {
    statusDot.className = `dot ${mode}`;
    statusText.textContent = text;
  }

  function connect() {
    const params = new URLSearchParams(location.search);
    const urlPin = params.get("pin");
    if (urlPin) {
      sessionStorage.setItem("tp_pin", urlPin.trim());
      params.delete("pin");
      const cleanSearch = params.toString();
      const cleanUrl = location.pathname + (cleanSearch ? `?${cleanSearch}` : "") + location.hash;
      history.replaceState(null, "", cleanUrl);
    }

    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const savedPin = sessionStorage.getItem("tp_pin");
    const query = savedPin ? `?pin=${encodeURIComponent(savedPin)}` : "";
    ws = new WebSocket(`${proto}//${location.host}/ws${query}`);
    authed = false;
    setStatus("", "Connecting…");

    ws.onopen = () => {
      reconnectDelay = 500;
    };

    ws.onmessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      if (msg.t === "hello") {
        if (msg.shutdown_token) shutdownToken = msg.shutdown_token;
        if (msg.auth) {
          onAuthenticated();
        } else {
          setStatus("", "PIN Required");
          pinError.classList.add("hidden");
          pinModal.classList.remove("hidden");
          setTimeout(() => pinInput.focus(), 50);
        }
      } else if (msg.t === "auth_ok") {
        if (msg.shutdown_token) shutdownToken = msg.shutdown_token;
        sessionStorage.setItem("tp_pin", pinInput.value.trim());
        pinModal.classList.add("hidden");
        onAuthenticated();
      } else if (msg.t === "auth_err") {
        sessionStorage.removeItem("tp_pin");
        pinError.textContent = msg.msg || "Invalid PIN";
        pinError.classList.remove("hidden");
        pinModal.classList.remove("hidden");
        pinInput.select();
      } else if (msg.t === "pong" && typeof msg.ts === "number") {
        const rtt = Math.max(0, Math.round(performance.now() - msg.ts));
        pingText.textContent = `${rtt} ms`;
      } else if (msg.t === "err" && msg.msg) {
        setStatus("error", "Input Blocked");
        showBadge(msg.msg);
      } else if (msg.t === "bye") {
        showSessionEnded();
      }
    };

    ws.onclose = () => {
      authed = false;
      clearInterval(pingTimer);
      pingText.textContent = "";
      setDragLock(false);
      if (shuttingDown) {
        setStatus("error", "Closed");
        return;
      }
      setStatus("error", "Reconnecting…");
      setTimeout(connect, reconnectDelay);
      reconnectDelay = Math.min(3000, reconnectDelay * 1.5);
    };

    ws.onerror = () => {
      ws.close();
    };
  }

  function armBackTrap() {
    if (backTrapPushed) return;
    backTrapPushed = true;
    try {
      history.pushState({ touchpad: true }, "");
    } catch {
      // Ignore if browser blocks pushState.
    }
  }

  function showSessionEnded() {
    shuttingDown = true;
    authed = false;
    clearInterval(pingTimer);
    setStatus("error", "Closed");
    endedModal.classList.remove("hidden");
  }

  function endWholeProgram() {
    if (shuttingDown) return;
    shuttingDown = true;
    flushMotion();
    if (ws && ws.readyState === WebSocket.OPEN && authed) {
      sendRaw({ t: "shutdown" });
    }
    if (shutdownToken && navigator.sendBeacon) {
      navigator.sendBeacon(`/api/shutdown?token=${encodeURIComponent(shutdownToken)}`);
    } else if (shutdownToken) {
      fetch(`/api/shutdown?token=${encodeURIComponent(shutdownToken)}`, {
        method: "POST",
        keepalive: true,
      }).catch(() => {});
    }
    showSessionEnded();
    if (ws) {
      try {
        ws.close();
      } catch {
        // Ignore close error.
      }
    }
  }

  function onAuthenticated() {
    authed = true;
    armBackTrap();
    setStatus("connected", "Connected");
    clearInterval(pingTimer);
    sendRaw({ t: "ping", ts: performance.now() });
    pingTimer = setInterval(() => {
      sendRaw({ t: "ping", ts: performance.now() });
    }, 3000);
  }

  window.addEventListener("popstate", () => {
    if (backTrapPushed && !shuttingDown) {
      endWholeProgram();
    }
  });

  window.addEventListener("pagehide", () => {
    if (authed && !shuttingDown) {
      flushMotion();
      setDragLock(false);
    }
  });

  btnExit.addEventListener("click", () => {
    vibrate(18);
    endWholeProgram();
  });

  pinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const pin = pinInput.value.trim();
    if (!pin) return;
    sendRaw({ t: "auth", pin });
  });

  // Touch gesture state
  let gestureActive = false;
  let maxTouches = 0;
  let gestureStartTime = 0;
  let totalMoved = 0;
  let prevTouchCount = 0;
  let prevSingle = null;
  let prevMid = null;
  let prevPinchDist = null;
  let swipeStartMid = null;
  let prevThreeMid = null;
  let curThreeMid = null;
  let lastSingleTapTime = 0;
  let tapDragging = false;

  function touchPoint(t) {
    return { x: t.clientX, y: t.clientY };
  }

  function midpoint(t1, t2) {
    return { x: (t1.clientX + t2.clientX) / 2, y: (t1.clientY + t2.clientY) / 2 };
  }

  function avgPoint(touches) {
    let x = 0;
    let y = 0;
    for (let i = 0; i < touches.length; i++) {
      x += touches[i].clientX;
      y += touches[i].clientY;
    }
    return { x: x / touches.length, y: y / touches.length };
  }

  function distance(t1, t2) {
    return Math.hypot(t1.clientX - t2.clientX, t1.clientY - t2.clientY);
  }

  pad.addEventListener(
    "touchstart",
    (e) => {
      e.preventDefault();
      armBackTrap();
      padHint.classList.add("faded");
      const touches = e.touches;
      const count = touches.length;

      if (!gestureActive) {
        gestureActive = true;
        maxTouches = count;
        gestureStartTime = performance.now();
        totalMoved = 0;
        tapDragging = false;

        if (
          count === 1 &&
          settings.tapClick &&
          settings.tapDrag &&
          gestureStartTime - lastSingleTapTime < 250
        ) {
          tapDragging = true;
        }
      } else {
        maxTouches = Math.max(maxTouches, count);
      }

      if (count === 1) {
        prevSingle = touchPoint(touches[0]);
      } else if (count === 2) {
        prevMid = midpoint(touches[0], touches[1]);
        prevPinchDist = distance(touches[0], touches[1]);
      } else if (count >= 3) {
        swipeStartMid = avgPoint(touches);
        prevThreeMid = swipeStartMid;
        curThreeMid = swipeStartMid;
      }
      prevTouchCount = count;
    },
    { passive: false }
  );

  pad.addEventListener(
    "touchmove",
    (e) => {
      e.preventDefault();
      if (!gestureActive) return;

      const touches = e.touches;
      const count = touches.length;

      if (count !== prevTouchCount) {
        // Finger count transitioned mid-gesture; reset reference points to avoid jumps.
        if (count === 1) prevSingle = touchPoint(touches[0]);
        if (count === 2) {
          prevMid = midpoint(touches[0], touches[1]);
          prevPinchDist = distance(touches[0], touches[1]);
        }
        if (count >= 3) {
          swipeStartMid = avgPoint(touches);
          prevThreeMid = swipeStartMid;
          curThreeMid = swipeStartMid;
        }
        prevTouchCount = count;
        return;
      }

      if (count === 1 && prevSingle) {
        const cur = touchPoint(touches[0]);
        const { dx, dy } = mapDelta(cur.x - prevSingle.x, cur.y - prevSingle.y);
        const step = Math.hypot(dx, dy);
        totalMoved += step;
        prevSingle = cur;

        if (tapDragging && totalMoved > 6 && !pad.classList.contains("dragging")) {
          sendClick("left", "down");
          pad.classList.add("dragging");
          showBadge("Dragging");
          vibrate(10);
        }

        const gain = settings.accel
          ? settings.sensitivity * (0.75 + Math.min(2.6, Math.pow(step / 12, 0.55)))
          : settings.sensitivity;
        pendingMoveX += dx * gain;
        pendingMoveY += dy * gain;
        scheduleFlush();
      } else if (count === 2 && prevMid && prevPinchDist !== null) {
        const curMid = midpoint(touches[0], touches[1]);
        const curDist = distance(touches[0], touches[1]);
        const { dx: mdx, dy: mdy } = mapDelta(curMid.x - prevMid.x, curMid.y - prevMid.y);
        const dd = curDist - prevPinchDist;

        totalMoved += Math.hypot(mdx, mdy) + Math.abs(dd) * 0.5;
        prevMid = curMid;
        prevPinchDist = curDist;

        if (Math.abs(dd) > 2.5 && Math.abs(dd) > Math.hypot(mdx, mdy) * 0.75) {
          pendingZoom += dd * 0.03;
          showBadge("Pinch Zoom");
        } else {
          const dir = settings.naturalScroll ? 1 : -1;
          const scale = 0.045 * settings.scrollSpeed;
          pendingScrollX += -dir * mdx * scale;
          pendingScrollY += dir * mdy * scale;
        }
        scheduleFlush();
      } else if (count >= 3 && swipeStartMid) {
        const cur = avgPoint(touches);
        if (prevThreeMid) {
          totalMoved += Math.hypot(cur.x - prevThreeMid.x, cur.y - prevThreeMid.y);
        }
        prevThreeMid = cur;
        curThreeMid = cur;
      }
    },
    { passive: false }
  );

  function finishGesture(e) {
    e.preventDefault();
    const touches = e.touches;

    if (touches.length > 0) {
      // Some fingers still down; re-anchor references.
      if (touches.length === 1) prevSingle = touchPoint(touches[0]);
      if (touches.length === 2) {
        prevMid = midpoint(touches[0], touches[1]);
        prevPinchDist = distance(touches[0], touches[1]);
      }
      prevTouchCount = touches.length;
      return;
    }

    if (!gestureActive) return;

    const elapsed = performance.now() - gestureStartTime;

    if (tapDragging && pad.classList.contains("dragging")) {
      sendClick("left", "up");
      pad.classList.remove("dragging");
    } else if (maxTouches === 1 && totalMoved < 14 && elapsed < 260) {
      if (settings.tapClick) {
        const changed = e.changedTouches[0];
        if (changed) spawnRipple(changed.clientX, changed.clientY);
        sendClick("left", "tap");
        lastSingleTapTime = performance.now();
        vibrate(10);
      }
    } else if (maxTouches === 2 && totalMoved < 16 && elapsed < 280) {
      sendClick("right", "tap");
      showBadge("Right Click");
      vibrate(16);
    } else if (maxTouches === 3) {
      const endPoint = curThreeMid || (e.changedTouches[0] ? touchPoint(e.changedTouches[0]) : null);
      if (totalMoved < 20 && elapsed < 300) {
        sendClick("middle", "tap");
        showBadge("Middle Click");
        vibrate(16);
      } else if (swipeStartMid && endPoint) {
        const { dx, dy } = mapDelta(
          endPoint.x - swipeStartMid.x,
          endPoint.y - swipeStartMid.y
        );
        if (Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > 45) {
          if (dx < 0) {
            sendKey("browser_back");
            showBadge("Back");
          } else {
            sendKey("browser_forward");
            showBadge("Forward");
          }
          vibrate(14);
        } else if (Math.abs(dy) > 45) {
          if (dy < 0) {
            sendKey("tab", ["win"]);
            showBadge("Task View");
          } else {
            sendKey("d", ["win"]);
            showBadge("Desktop");
          }
          vibrate(14);
        }
      }
    }

    gestureActive = false;
    tapDragging = false;
    maxTouches = 0;
    prevTouchCount = 0;
    prevSingle = null;
    prevMid = null;
    prevPinchDist = null;
    swipeStartMid = null;
    prevThreeMid = null;
    curThreeMid = null;
  }

  pad.addEventListener("touchend", finishGesture, { passive: false });
  pad.addEventListener("touchcancel", finishGesture, { passive: false });

  // Desktop mouse fallback for quick local testing on laptop screen
  let mouseDownOnPad = false;
  let lastMousePos = null;
  let mouseMoved = 0;
  pad.addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    mouseDownOnPad = true;
    mouseMoved = 0;
    lastMousePos = { x: e.clientX, y: e.clientY };
  });
  window.addEventListener("mousemove", (e) => {
    if (!mouseDownOnPad || !lastMousePos) return;
    const { dx, dy } = mapDelta(e.clientX - lastMousePos.x, e.clientY - lastMousePos.y);
    mouseMoved += Math.hypot(dx, dy);
    lastMousePos = { x: e.clientX, y: e.clientY };
    pendingMoveX += dx * settings.sensitivity;
    pendingMoveY += dy * settings.sensitivity;
    scheduleFlush();
  });
  window.addEventListener("mouseup", (e) => {
    if (!mouseDownOnPad) return;
    mouseDownOnPad = false;
    if (mouseMoved < 5 && settings.tapClick) {
      spawnRipple(e.clientX, e.clientY);
      sendClick("left", "tap");
    }
  });

  // Physical-style mouse buttons (hold-capable for dragging)
  function bindHoldButton(btn, buttonName) {
    let pressed = false;
    btn.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      btn.setPointerCapture(e.pointerId);
      pressed = true;
      btn.classList.add("active");
      sendClick(buttonName, "down");
      vibrate(12);
    });
    const release = (e) => {
      if (!pressed) return;
      e.preventDefault();
      pressed = false;
      btn.classList.remove("active");
      sendClick(buttonName, "up");
    };
    btn.addEventListener("pointerup", release);
    btn.addEventListener("pointercancel", release);
  }

  bindHoldButton(btnLeft, "left");
  bindHoldButton(btnRight, "right");

  function setDragLock(enabled) {
    if (dragLock === enabled) return;
    dragLock = enabled;
    btnDragLock.classList.toggle("active", dragLock);
    pad.classList.toggle("dragging", dragLock);
    if (authed) {
      sendClick("left", dragLock ? "down" : "up");
    }
    showBadge(dragLock ? "Drag Lock ON" : "Drag Lock OFF");
    vibrate(14);
  }

  btnDragLock.addEventListener("click", () => setDragLock(!dragLock));

  // Top bar drawers
  btnKeyboard.addEventListener("click", () => {
    const open = keyboardDrawer.classList.toggle("hidden") === false;
    btnKeyboard.classList.toggle("active", open);
    if (open) {
      mediaDrawer.classList.add("hidden");
      btnMedia.classList.remove("active");
      setTimeout(() => kbdInput.focus(), 50);
    } else {
      kbdInput.blur();
    }
  });

  btnMedia.addEventListener("click", () => {
    const open = mediaDrawer.classList.toggle("hidden") === false;
    btnMedia.classList.toggle("active", open);
    if (open) {
      keyboardDrawer.classList.add("hidden");
      btnKeyboard.classList.remove("active");
    }
  });

  btnFullscreen.addEventListener("click", async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
        if (screen.orientation && screen.orientation.lock) {
          screen.orientation.lock("landscape").catch(() => {});
        }
      } else {
        await document.exitFullscreen();
      }
    } catch {
      // Fullscreen may be unsupported on iOS Safari outside Home Screen web app.
    }
  });

  function toggleInvert() {
    settings.inverted = !settings.inverted;
    saveSettings(settings);
    applyOrientation();
    showBadge(settings.inverted ? "Inverted 180°" : "Normal Orientation");
    vibrate(14);
  }

  btnInvert.addEventListener("click", toggleInvert);
  window.addEventListener("resize", applyOrientation);
  window.addEventListener("orientationchange", applyOrientation);

  // Keyboard & shortcut chips
  let composing = false;
  kbdInput.addEventListener("compositionstart", () => {
    composing = true;
  });
  kbdInput.addEventListener("compositionend", (e) => {
    composing = false;
    const text = e.data || kbdInput.value;
    if (text) {
      sendRaw({ t: "txt", v: text });
    }
    kbdInput.value = "";
  });

  kbdInput.addEventListener("input", (e) => {
    if (composing) return;
    if (e.inputType === "deleteContentBackward") {
      sendKey("backspace");
      kbdInput.value = "";
      return;
    }
    if (e.inputType === "insertLineBreak") {
      sendKey("enter");
      kbdInput.value = "";
      return;
    }
    const text = e.data ?? kbdInput.value;
    if (text) {
      if (activeModifiers.size > 0 && text.length === 1) {
        sendKey(text);
      } else {
        sendRaw({ t: "txt", v: text });
      }
    }
    kbdInput.value = "";
  });

  kbdInput.addEventListener("keydown", (e) => {
    if (e.key === "Backspace" && kbdInput.value === "") {
      e.preventDefault();
      sendKey("backspace");
    } else if (e.key === "Enter") {
      e.preventDefault();
      sendKey("enter");
      kbdInput.value = "";
    }
  });

  btnEnterKey.addEventListener("click", () => sendKey("enter"));
  btnBackspaceKey.addEventListener("click", () => sendKey("backspace"));

  document.querySelectorAll(".chip.mod").forEach((chip) => {
    chip.addEventListener("click", () => {
      const mod = chip.dataset.mod;
      if (activeModifiers.has(mod)) {
        activeModifiers.delete(mod);
        chip.classList.remove("active");
      } else {
        activeModifiers.add(mod);
        chip.classList.add("active");
      }
      vibrate(8);
    });
  });

  document.querySelectorAll(".chip[data-key]").forEach((chip) => {
    chip.addEventListener("click", () => {
      sendKey(chip.dataset.key);
      vibrate(8);
    });
  });

  document.querySelectorAll(".chip[data-combo]").forEach((chip) => {
    chip.addEventListener("click", () => {
      const parts = chip.dataset.combo.split("+");
      const key = parts.pop();
      sendKey(key, parts);
      vibrate(10);
    });
  });

  // Settings modal wiring
  function syncSettingsUI() {
    optSensitivity.value = settings.sensitivity;
    valSensitivity.textContent = `${Number(settings.sensitivity).toFixed(1)}x`;
    optScroll.value = settings.scrollSpeed;
    valScroll.textContent = `${Number(settings.scrollSpeed).toFixed(1)}x`;
    optAccel.checked = settings.accel;
    optNatural.checked = settings.naturalScroll;
    optTapClick.checked = settings.tapClick;
    optTapDrag.checked = Boolean(settings.tapDrag);
    optHaptics.checked = settings.haptics;
    optForceLandscape.checked = settings.forceLandscape !== false;
    optInvert.checked = Boolean(settings.inverted);
    optShowButtons.checked = Boolean(settings.showButtons);
    mouseButtons.classList.toggle("hidden", !settings.showButtons);
  }

  syncSettingsUI();
  applyOrientation();

  btnSettings.addEventListener("click", () => settingsModal.classList.remove("hidden"));
  btnCloseSettings.addEventListener("click", () => settingsModal.classList.add("hidden"));
  settingsModal.addEventListener("click", (e) => {
    if (e.target === settingsModal) settingsModal.classList.add("hidden");
  });

  optSensitivity.addEventListener("input", () => {
    settings.sensitivity = parseFloat(optSensitivity.value);
    valSensitivity.textContent = `${settings.sensitivity.toFixed(1)}x`;
    saveSettings(settings);
  });
  optScroll.addEventListener("input", () => {
    settings.scrollSpeed = parseFloat(optScroll.value);
    valScroll.textContent = `${settings.scrollSpeed.toFixed(1)}x`;
    saveSettings(settings);
  });
  optAccel.addEventListener("change", () => {
    settings.accel = optAccel.checked;
    saveSettings(settings);
  });
  optNatural.addEventListener("change", () => {
    settings.naturalScroll = optNatural.checked;
    saveSettings(settings);
  });
  optTapClick.addEventListener("change", () => {
    settings.tapClick = optTapClick.checked;
    saveSettings(settings);
  });
  optTapDrag.addEventListener("change", () => {
    settings.tapDrag = optTapDrag.checked;
    saveSettings(settings);
  });
  optHaptics.addEventListener("change", () => {
    settings.haptics = optHaptics.checked;
    saveSettings(settings);
  });
  optForceLandscape.addEventListener("change", () => {
    settings.forceLandscape = optForceLandscape.checked;
    saveSettings(settings);
    applyOrientation();
  });
  optInvert.addEventListener("change", () => {
    settings.inverted = optInvert.checked;
    saveSettings(settings);
    applyOrientation();
  });
  optShowButtons.addEventListener("change", () => {
    settings.showButtons = optShowButtons.checked;
    mouseButtons.classList.toggle("hidden", !settings.showButtons);
    saveSettings(settings);
  });

  // PWA install & service worker
  let deferredInstallPrompt = null;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredInstallPrompt = e;
    btnInstallApp.classList.remove("hidden");
  });
  btnInstallApp.addEventListener("click", async () => {
    if (!deferredInstallPrompt) return;
    deferredInstallPrompt.prompt();
    await deferredInstallPrompt.userChoice;
    deferredInstallPrompt = null;
    btnInstallApp.classList.add("hidden");
  });
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  connect();
})();
