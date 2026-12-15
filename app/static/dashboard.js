// The dashboard's two interactive parts (step 3.7): the Leaflet map with its week slider, and the
// readout when the pointer or keyboard is on a week of the trend chart. The page works without this
// file: the charts are SVG from the server and the numbers are also in a table.
"use strict";

const data = JSON.parse(document.getElementById("map-data").textContent);

// ------------------------------------------------------------------ the map

const map = L.map("map", { scrollWheelZoom: false,   // a page that scrolls shouldn't zoom the map by accident
                          zoomSnap: 0.25 });          // quarter steps: the routes fill the map's width
// OpenStreetMap's tile policy: this exact URL, the attribution visible on the map, no bulk downloading.
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · Simulated data',
}).addTo(map);

// The same two colours as the chart's CSS. Read from CSS they'd come back as the text "light-dark(...)",
// which Leaflet can't draw with, so pick here.
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
const colour = { true: dark ? "#338ced" : "#257de0", false: dark ? "#e76624" : "#f47230" };
const lines = data.routes.map((route) =>
  L.polyline(route.line, { color: colour[route.tagged], weight: 6, opacity: 0.9 }).addTo(map));
// Each route's name sits just west of its first cart, always shown: the colour alone shouldn't say which
// is which. (A line's own tooltip would sit at its middle and cover half the carts.)
for (const route of data.routes) {
  L.tooltip({ permanent: true, direction: "left", className: "route-name", offset: [-6, 0] })
    .setLatLng(route.line[0]).setContent(`${route.id} · ${route.tagged ? "tagged" : "no tags"}`).addTo(map);
}
map.fitBounds(L.featureGroup(lines).getBounds(),
              { paddingTopLeft: [84, 64], paddingBottomRight: [16, 56] });   // room for names, zoom buttons, attribution

const tagged = Object.fromEntries(data.routes.map((r) => [r.id, r.tagged]));
const dots = data.carts.map((cart) => {
  const dot = L.circleMarker([cart.latitude, cart.longitude], { radius: 4, weight: 1.5 }).addTo(map);
  dot.bindPopup("");
  dot.cart = cart;
  return dot;
});

function showWeek(week) {
  document.getElementById("week-out").textContent = `${week} · ${data.dates[week - 1]}`;
  for (const dot of dots) {
    const dirty = dot.cart.contaminated_in.includes(week);
    // Yellow with a dark ring = contaminated that week (the app's tag colour).
    // Clean = a small white dot on the route's own colour, so the line stays readable.
    dot.setStyle(dirty ? { radius: 5, color: "#141414", weight: 1.5, fillColor: "#ffd400", fillOpacity: 1 }
                       : { radius: 2, color: "#ffffff", weight: 1, fillColor: "#ffffff", fillOpacity: 0.9 });
    if (dirty) dot.bringToFront();
    const c = dot.cart;
    dot.setPopupContent(
      `<b>Cart ${c.cart}</b><br>Route ${c.route}, ${tagged[c.route] ? "tagged" : "no tags"}<br>` +
      `Week ${week}: ${dirty ? "contaminated" : "clean"}<br>` +
      `Contaminated in ${c.weeks_contaminated} of ${data.dates.length} weeks`);
  }
}
const slider = document.getElementById("week");
slider.addEventListener("input", () => showWeek(Number(slider.value)));
showWeek(Number(slider.value));

// ------------------------------------------------------------------ the trend chart's readout

const svg = document.querySelector("svg.trend");
const tip = document.getElementById("tip");

function showTip(hit) {
  tip.replaceChildren();                       // built with textContent: no HTML from data attributes
  const head = document.createElement("div");
  head.className = "text-muted";
  head.textContent = `Week of ${hit.dataset.date}`;
  tip.append(head);
  for (const row of hit.dataset.values.split(";")) {
    const [key, name, value] = row.split("|");
    const line = document.createElement("div");
    const keyMark = document.createElement("span");
    keyMark.className = `key ${key}`;
    const strong = document.createElement("b");
    strong.textContent = ` ${value} `;
    line.append(keyMark, strong, document.createTextNode(name));
    tip.append(line);
  }
  tip.classList.remove("hidden");
  // Place it beside the week's line, flipped to the left in the right half so it stays on screen.
  const box = svg.getBoundingClientRect();
  const x = (Number(hit.dataset.x) / svg.viewBox.baseVal.width) * box.width;
  const right = x > box.width / 2;
  tip.style.left = right ? "" : `${x + 12}px`;
  tip.style.right = right ? `${box.width - x + 12}px` : "";
  tip.style.top = "0px";
}

for (const hit of svg.querySelectorAll(".hit")) {
  hit.addEventListener("pointerenter", () => showTip(hit));
  hit.addEventListener("focus", () => showTip(hit));
}
svg.addEventListener("pointerleave", () => tip.classList.add("hidden"));
svg.addEventListener("focusout", () => tip.classList.add("hidden"));
