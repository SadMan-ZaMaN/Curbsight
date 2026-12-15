// The few things the server can't do for the inspector's screen. Everything else is HTML from the server.
//   1. remember the city, route and cart between photos (and between visits)
//   2. attach the phone's location to each photo, if the inspector allows it
//   3. show real upload progress, then "checking", while the photo is being analysed
//   4. show the confirmation time in the phone's own time zone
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
  var gps = document.getElementById("gps");
  if (gps.dataset.publicDemo !== undefined) {
    // a public demo keeps no locations (D32), so don't ask the phone for one
  } else if (!("geolocation" in navigator) || !window.isSecureContext) {
    gps.textContent = "Location off";   // phones only give location to https pages (or localhost)
  } else {
    navigator.geolocation.watchPosition(function (pos) {
      form.latitude.value = pos.coords.latitude.toFixed(6);    // 6 decimals is about 10 cm: plenty
      form.longitude.value = pos.coords.longitude.toFixed(6);
      form.latitude.disabled = form.longitude.disabled = false;
      gps.textContent = "Location on · ±" + Math.round(pos.coords.accuracy) + " m";
    }, function () {
      form.latitude.disabled = form.longitude.disabled = true;
      gps.textContent = "Location off";
    }, { enableHighAccuracy: true, maximumAge: 15000, timeout: 20000 });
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
  form.addEventListener("htmx:afterRequest", function () {
    photo.value = "";   // so the same photo can be chosen again after a failed upload
  });

  // ---- 4. Local times. The server writes UTC; the phone knows its own time zone.
  function localTimes(root) {
    root.querySelectorAll("time[data-local-time]").forEach(function (el) {
      var when = new Date(el.getAttribute("datetime"));
      if (!isNaN(when)) el.textContent = when.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    });
  }
  localTimes(document);
  document.body.addEventListener("htmx:afterSettle", function () { localTimes(document); });
})();
