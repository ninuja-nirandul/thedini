/* Small progressive enhancements for the NCoET repository. */
(function () {
    "use strict";

    function confirmSubmissions() {
        document.querySelectorAll("form[data-confirm]").forEach(function (form) {
            form.addEventListener("submit", function (event) {
                if (!window.confirm(form.dataset.confirm)) {
                    event.preventDefault();
                }
            });
        });
    }

    function updateCountdowns() {
        var nodes = document.querySelectorAll("[data-deadline][data-countdown]");
        if (!nodes.length) {
            return;
        }

        function tick() {
            nodes.forEach(function (node) {
                var deadline = new Date(node.dataset.deadline);
                if (Number.isNaN(deadline.getTime())) {
                    return;
                }
                var remaining = deadline.getTime() - Date.now();
                if (remaining <= 0) {
                    node.textContent = "Overdue";
                    node.classList.add("deadline-overdue");
                    node.classList.remove("deadline-active");
                    return;
                }
                var days = Math.floor(remaining / 86400000);
                var hours = Math.floor((remaining % 86400000) / 3600000);
                node.textContent = days > 0 ? days + "d " + hours + "h" : hours + "h";
            });
        }

        tick();
        window.setInterval(tick, 60000);
    }

    document.addEventListener("DOMContentLoaded", function () {
        confirmSubmissions();
        updateCountdowns();
    });
})();
