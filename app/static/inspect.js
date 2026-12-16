// The few things the server can't do for the inspector's screen. Everything else is HTML from the server.
//   1. remember the city, route and cart between photos (and between visits)
//   2. attach the phone's location to each photo, if the inspector allows it
//   3. show real upload progress, then "checking", while the photo is being analysed
//   4. show the confirmation time in the phone's own time zone
//   5. say so when the photo didn't go through, and send the same photo again (M33)
(function () {
  "use strict";
  var form = document.getElementById("capture");
  var photo = document.getElementById("photo");
  var KEY = "curbsight.setup";

  // ---- 1. Remember the setup. On a saved inspection's page the form shows that inspection's
  // choices, so nothing is restored there (data-restore is only set on the empty screen).
  function saveSetup() {
    var checked = form.querySelector("input[name=bin_type]:checked");
    var setup = { city: form.city.value, route: form.route.value, bin_type: checked ? checked.value : "" };
    try { localStorage.setItem(KEY, JSON.stringify(setup)); } catch (e) { /* private mode: just don't remember */ }
  }
  function restoreSetup() {
    var setup;
    try { setup = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { setup = null; }
    if (!setup) return;
    if (form.city.querySelector('option[value="' + CSS.escape(setup.city) + '"]')) form.city.value = setup.city;
    form.route.value = setup.route || "";
    var radio = document.getElementById("bin-" + setup.bin_type);
    if (radio) radio.checked = true;
  }
  if (form.dataset.restore !== undefined) restoreSetup();
  form.addEventListener("change", function (e) { if (e.target !== photo) saveSetup(); });
  form.route.addEventListener("input", saveSetup);

  // ---- 2. Location. The two hidden inputs stay disabled (so they are not sent) until a fix arrives.
  // "Location off" always says why and what to do, with "Try again" where trying again can help (M21).
  var gps = document.getElementById("gps");
  var help = document.getElementById("gps-help");
  var retry = document.getElementById("gps-retry");
  var REASONS = { 1: "denied", 2: "unavailable", 3: "timeout" };   // GeolocationPositionError.code
  var watchId = null;

  function locationOff(reason) {
    form.latitude.disabled = form.longitude.disabled = true;
    gps.textContent = "Location off";
    help.querySelectorAll("[data-reason]").forEach(function (p) { p.hidden = p.dataset.reason !== reason; });
    // After a Block the browser won't ask again: site settings must change first (concept 15), then "Try again"
    // (where the permission's change event doesn't exist, the tap is the only way back). Trying again can't
    // help a page that isn't https, or a browser without location.
    retry.hidden = reason === "insecure" || reason === "unsupported";
    help.hidden = false;
  }
  function onPosition(pos) {
    form.latitude.value = pos.coords.latitude.toFixed(6);    // 6 decimals is about 10 cm: plenty
    form.longitude.value = pos.coords.longitude.toFixed(6);
    form.latitude.disabled = form.longitude.disabled = false;
    gps.textContent = "Location on · ±" + Math.round(pos.coords.accuracy) + " m";
    help.hidden = true;
  }
  function askForLocation() {
    // A fresh watch each time: the old one may still be waiting after a timeout (only a denial ends a watch).
    if (watchId !== null) navigator.geolocation.clearWatch(watchId);
    gps.textContent = "Location: checking…";
    help.hidden = true;
    watchId = navigator.geolocation.watchPosition(onPosition, function (err) {
      locationOff(REASONS[err.code] || "unavailable");
    }, { enableHighAccuracy: true, maximumAge: 15000, timeout: 20000 });
  }

  if (gps.dataset.publicDemo !== undefined) {
    // a public demo keeps no locations (D32), so don't ask the phone for one
  } else if (!window.isSecureContext) {
    locationOff("insecure");            // phones only give location to https pages (or localhost)
  } else if (!("geolocation" in navigator)) {
    locationOff("unsupported");
  } else {
    retry.addEventListener("click", askForLocation);
    askForLocation();
    // When the inspector allows location in site settings and comes back, ask again without a tap. Not every
    // browser has this event ("limited availability"), so it's a bonus: the hint works without it.
    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions.query({ name: "geolocation" }).then(function (status) {
        status.addEventListener("change", function () {
          if (status.state === "granted") askForLocation();
        });
      }).catch(function () { /* this browser can't report the permission: fine */ });
    }
  }

  // ---- 3. Progress. HTMX passes on the browser's progress events, for the upload and then for the
  // (small) answer, under the same name. So the bar only ever moves forward.
  var bar = document.getElementById("progress");
  var text = document.getElementById("checking-text");
  var sent = 0;
  form.addEventListener("htmx:beforeRequest", function () {
    sent = 0;
    bar.style.width = "0";
    text.textContent = "Sending the photo…";
  });
  form.addEventListener("htmx:xhr:progress", function (e) {
    if (!e.detail.lengthComputable || e.detail.total === 0) return;
    sent = Math.max(sent, e.detail.loaded / e.detail.total);
    bar.style.width = Math.round(sent * 100) + "%";
    if (sent >= 1) text.textContent = "Checking the photo…";   // uploaded; the server is looking at it
  });
  form.addEventListener("htmx:afterRequest", function (e) {
    // After an answer (a result, or a refusal like "not an image"), forget the photo, so the same file can
    // be chosen again. After a server failure (5xx) or no answer at all (status 0), the photo was fine:
    // keep it for "Send again".
    var status = e.detail.xhr ? e.detail.xhr.status : 0;
    if (status > 0 && status < 500) photo.value = "";
  });

  // ---- 4. Local times. The server writes UTC; the phone knows its own time zone.
  function localTimes(root) {
    root.querySelectorAll("time[data-local-time]").forEach(function (el) {
      var when = new Date(el.getAttribute("datetime"));
      if (!isNaN(when)) el.textContent = when.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    });
  }
  localTimes(document);
  document.body.addEventListener("htmx:afterSettle", function () { localTimes(document); offerResend(); });

  // ---- 5. Failures. Our own 503 is swapped in by HTMX with its message (base.html). Anything else, an
  // answer that isn't ours (FastAPI's bare 500, the host's proxy page) or no answer at all, HTMX drops;
  // then show the page's own message instead of nothing.
  function showFailed() {
    var work = document.getElementById("work");
    var panel = document.getElementById("send-failed").content.firstElementChild.cloneNode(true);
    work.replaceWith(panel);
    offerResend();
  }
  function offerResend() {   // "Send again" only while the file input still holds the photo
    document.querySelectorAll("[data-resend]").forEach(function (button) {
      button.hidden = photo.files.length === 0;
    });
  }
  ["htmx:responseError", "htmx:sendError", "htmx:timeout"].forEach(function (name) {
    form.addEventListener(name, showFailed);
  });
  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-resend]") && photo.files.length) {
      photo.dispatchEvent(new Event("change", { bubbles: true }));   // what choosing a photo does: hx-trigger
    }
  });
})();
