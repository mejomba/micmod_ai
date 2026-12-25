/* Progressive enhancement for Gregorian exception date inputs. No dependencies or network. */
(function () {
    "use strict";
    function initialize() {
        var root = document.querySelector("[data-scheduling-jalali]");
        if (!root || !window.Intl || !Intl.DateTimeFormat.prototype.formatToParts) return;
        var input = root.querySelector('input[name="date"]');
        var toggle = root.querySelector("[data-jalali-toggle]");
        var panel = root.querySelector("[data-jalali-panel]");
        var summary = root.querySelector("[data-jalali-summary]");
        if (!input || !toggle || !panel || !summary) return;
        var fa = root.getAttribute("data-fa") === "1";
        var partsFormatter, titleFormatter, numberFormatter;
        try {
            partsFormatter = new Intl.DateTimeFormat("en-US-u-ca-persian-nu-latn", {
                timeZone: "UTC", year: "numeric", month: "numeric", day: "numeric"
            });
            titleFormatter = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
                timeZone: "UTC", year: "numeric", month: "long"
            });
            numberFormatter = new Intl.NumberFormat("fa-IR");
            if (partsFormatter.resolvedOptions().calendar !== "persian") return;
        } catch (_err) { return; }
        var MS_DAY = 86400000;
        function plusDays(day, n) { return new Date(day.getTime() + n * MS_DAY); }
        function parts(day) {
            var fields = {};
            partsFormatter.formatToParts(day).forEach(function (item) {
                if (item.type === "year" || item.type === "month" || item.type === "day") {
                    fields[item.type] = Number(item.value);
                }
            });
            return fields;
        }
        function iso(day) { return day.toISOString().slice(0, 10); }
        function parseISO(value) {
            if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return null;
            var day = new Date(value + "T00:00:00Z");
            return isNaN(day.getTime()) || iso(day) !== value ? null : day;
        }
        function todayUTC() {
            var now = new Date();
            return new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
        }
        function startOfMonth(day) {
            var first = day;
            for (var n = 0; n < 32 && parts(first).day !== 1; n++) first = plusDays(first, -1);
            return first;
        }
        function nextMonth(first) {
            var key = parts(first), day = plusDays(first, 28);
            for (var n = 0; n < 6; n++) {
                var value = parts(day);
                if (value.year !== key.year || value.month !== key.month) return day;
                day = plusDays(day, 1);
            }
            return day;
        }
        function element(tag, cls, value) {
            var node = document.createElement(tag);
            if (cls) node.className = cls;
            if (value !== undefined) node.textContent = value;
            return node;
        }
        function updateSummary() {
            var day = parseISO(input.value);
            if (!day) { summary.textContent = ""; return; }
            var p = parts(day);
            summary.textContent = (fa ? "معادل شمسی: " : "Jalali: ") +
                numberFormatter.format(p.year) + "/" +
                numberFormatter.format(p.month) + "/" + numberFormatter.format(p.day);
        }
        var anchor = parseISO(input.value) || todayUTC();
        function render() {
            var first = startOfMonth(anchor);
            var end = nextMonth(first);
            var selected = input.value;
            panel.replaceChildren();
            var bar = element("div", "d-flex align-items-center justify-content-between gap-2 mb-3");
            var previous = element("button", "btn btn-sm btn-light", "‹");
            previous.type = "button";
            previous.setAttribute("aria-label", fa ? "ماه قبل" : "Previous month");
            previous.addEventListener("click", function () { anchor = plusDays(first, -1); render(); });
            var heading = element("strong", "text-center", titleFormatter.format(first));
            var following = element("button", "btn btn-sm btn-light", "›");
            following.type = "button";
            following.setAttribute("aria-label", fa ? "ماه بعد" : "Next month");
            following.addEventListener("click", function () { anchor = end; render(); });
            bar.append(previous, heading, following);
            panel.appendChild(bar);
            var grid = element("div", "d-grid gap-1");
            grid.style.gridTemplateColumns = "repeat(7, minmax(0, 1fr))";
            ["ش", "ی", "د", "س", "چ", "پ", "ج"].forEach(function (label) {
                grid.appendChild(element("span", "text-muted text-center small", label));
            });
            var leading = (first.getUTCDay() + 1) % 7;
            for (var a = 0; a < leading; a++) grid.appendChild(element("span", ""));
            for (var day = first; day.getTime() < end.getTime(); day = plusDays(day, 1)) {
                var value = iso(day);
                var cell = element("button",
                    "btn btn-sm " + (selected === value ? "btn-primary" : "btn-light"),
                    numberFormatter.format(parts(day).day));
                cell.type = "button";
                cell.setAttribute("aria-label", titleFormatter.format(day) + " " + numberFormatter.format(parts(day).day));
                cell.setAttribute("aria-pressed", selected === value ? "true" : "false");
                cell.dataset.iso = value;
                cell.addEventListener("click", function () {
                    input.value = this.dataset.iso;
                    input.dispatchEvent(new Event("change", { bubbles: true }));
                    panel.hidden = true;
                    toggle.setAttribute("aria-expanded", "false");
                    toggle.focus();
                });
                grid.appendChild(cell);
            }
            panel.appendChild(grid);
        }
        toggle.addEventListener("click", function () {
            if (panel.hidden) {
                anchor = parseISO(input.value) || todayUTC();
                render();
            }
            panel.hidden = !panel.hidden;
            toggle.setAttribute("aria-expanded", panel.hidden ? "false" : "true");
        });
        input.addEventListener("input", updateSummary);
        input.addEventListener("change", function () {
            updateSummary();
            if (!panel.hidden) { anchor = parseISO(input.value) || todayUTC(); render(); }
        });
        panel.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                panel.hidden = true;
                toggle.setAttribute("aria-expanded", "false");
                toggle.focus();
            }
        });
        updateSummary();
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initialize);
    } else {
        initialize();
    }
}());
