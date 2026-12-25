const idx = source.selected.indices;
if (idx.length === 0) { div.text = ""; return; }

const i = idx[0];
const d = source.data;

var involved = [];
if (d.DRUNK_DR[i] > 0) involved.push("Drunk Driver");
if (d.PEDS[i]    > 0) involved.push("Pedestrian");
if (d.PBICYC[i]  > 0) involved.push("Cyclist");
if (involved.length === 0) involved.push("None flagged");

const x = d.x[i];
const y = d.y[i];
const k = 6378137;
const lng = (x / k) * (180 / Math.PI);
const lat = (2 * Math.atan(Math.exp(y / k)) - Math.PI / 2) * (180 / Math.PI);

const svThumb = "https://maps.googleapis.com/maps/api/streetview?size=400x220&location=" + lat + "," + lng + "&fov=80&heading=70&pitch=0&key=" + apiKey;

function mkRow(label, value, color) {
    var c = color ? color : "#e0e0e0";
    return "<tr><td style='color:#555;font-size:10px;text-transform:uppercase;padding:3px 0;width:90px;'>" + label + "</td><td style='color:" + c + ";font-size:11px;font-weight:500;padding:3px 0;'>" + value + "</td></tr>";
}

window._sv_lat = lat;
window._sv_lng = lng;
window._sv_key = apiKey;

window._sv_open = function() {
    var old = document.getElementById("sv-overlay");
    if (old) old.remove();

    var ov = document.createElement("div");
    ov.id = "sv-overlay";
    ov.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,0.88);z-index:99999;display:flex;flex-direction:column;align-items:center;justify-content:center;";

    var panoDiv = document.createElement("div");
    panoDiv.id = "sv-pano";
    panoDiv.style.cssText = "width:90vw;height:80vh;border-radius:10px;overflow:hidden;";

    var btn = document.createElement("button");
    btn.textContent = "Close";
    btn.style.cssText = "margin-top:16px;background:#1a1a2e;color:#e0e0e0;border:1px solid #2a2a4a;border-radius:20px;padding:8px 28px;font-size:13px;cursor:pointer;";
    btn.onclick = function() { ov.remove(); };

    ov.appendChild(panoDiv);
    ov.appendChild(btn);
    document.body.appendChild(ov);

    function initPano() {
        var pano = new google.maps.StreetViewPanorama(panoDiv, {
            position: { lat: window._sv_lat, lng: window._sv_lng },
            pov: { heading: 70, pitch: 0 },
            zoom: 1,
            addressControl: false,
            fullscreenControl: false
        });
    }

    if (typeof google !== "undefined" && google.maps) {
        initPano();
    } else {
        var script = document.createElement("script");
        script.src = "https://maps.googleapis.com/maps/api/js?key=" + window._sv_key + "&callback=_sv_initPano";
        window._sv_initPano = initPano;
        document.head.appendChild(script);
    }
};

var html = "<div style='font-family:sans-serif;padding:10px 0;'>";
html += "<p style='color:#4a90d9;font-size:10px;text-transform:uppercase;font-weight:600;margin:0 0 8px;'>Crash Details</p>";
html += "<table style='width:100%;border-collapse:collapse;'>";
html += mkRow("State",      d.STATE_NAME[i]);
html += mkRow("Date",       d.MONTH[i] + "/" + d.DAY[i] + "/" + d.YEAR[i]);
html += mkRow("Time",       d.HOUR_STR[i]);
html += mkRow("Fatalities", d.FATALS[i], "#ff4444");
html += mkRow("Involved",   involved.join(", "), "#ffd700");
html += "</table>";
html += "<div style='margin-top:12px;'>";
html += "<p style='color:#555;font-size:10px;text-transform:uppercase;margin:0 0 6px;'>Street View</p>";
html += "<img src='" + svThumb + "' onclick='window._sv_open()' style='width:100%;border-radius:6px;border:1px solid #2a2a4a;display:block;cursor:pointer;' />";
html += "<p style='color:#555;font-size:10px;margin:5px 0 0;text-align:center;'>Click image to explore Street View</p>";
html += "</div></div>";

div.text = html;
