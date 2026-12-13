(() => {
    "use strict";

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const formatNumber = new Intl.NumberFormat("de-DE");
    const status = document.getElementById("share-status");
    let statusTimeout;

    // Animate aggregate totals once, keeping the final value available to screen readers.
    function animateNumber(element) {
        const total = Number(element.dataset.count);
        if (reducedMotion || !Number.isFinite(total) || total < 1) return;
        element.setAttribute("aria-label", formatNumber.format(total));
        const startedAt = performance.now();
        function frame(time) {
            const progress = Math.min((time - startedAt) / 1000, 1);
            element.textContent = formatNumber.format(Math.round(total * (1 - (1 - progress) ** 3)));
            if (progress < 1) window.requestAnimationFrame(frame);
        }
        window.requestAnimationFrame(frame);
    }

    // Observe story chapters without making content depend on JavaScript.
    function observeStory() {
        if (!("IntersectionObserver" in window)) return;
        const counters = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                animateNumber(entry.target);
                counters.unobserve(entry.target);
            });
        }, { threshold: 0.6 });
        document.querySelectorAll("[data-count]").forEach((element) => counters.observe(element));

        const reveals = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                entry.target.classList.add("is-visible");
                reveals.unobserve(entry.target);
            });
        }, { threshold: 0.1 });
        document.querySelectorAll(".reveal").forEach((element) => reveals.observe(element));
    }

    // Reflect scroll position in the chapter navigation and progress line.
    function updateProgress() {
        const chapters = [...document.querySelectorAll("[data-chapter]")];
        const links = [...document.querySelectorAll(".chapter-nav a")];
        const progressLine = document.querySelector(".reading-progress");
        let scheduled = false;
        function renderProgress() {
            const height = document.documentElement.scrollHeight - window.innerHeight;
            progressLine.style.width = `${height > 0 ? Math.min(window.scrollY / height * 100, 100) : 0}%`;
            const current = chapters.filter((chapter) => chapter.getBoundingClientRect().top <= window.innerHeight * 0.4).pop();
            links.forEach((link) => {
                const active = link.hash === `#${current?.id || "wirkung"}`;
                link.classList.toggle("is-active", active);
                if (active) link.setAttribute("aria-current", "location");
                else link.removeAttribute("aria-current");
            });
            scheduled = false;
        }
        window.addEventListener("scroll", () => {
            if (scheduled) return;
            scheduled = true;
            window.requestAnimationFrame(renderProgress);
        }, { passive: true });
        window.addEventListener("resize", renderProgress);
        renderProgress();
    }

    // Share only the public page URL, excluding query parameters and fragments.
    async function shareRetrospective() {
        const url = new URL(window.location.pathname, window.location.origin).href;
        const shareData = { title: document.title, text: "Unser 2026: Kleine Pfoten. Große Wirkung.", url };
        try {
            if (navigator.share) {
                await navigator.share(shareData);
                return;
            }
            if (navigator.clipboard?.writeText) {
                await navigator.clipboard.writeText(url);
                showStatus("Link kopiert. Zusammenhalt darf sich herumsprechen.");
            } else {
                showStatus("Zum Teilen einfach die Seitenadresse aus der Adressleiste kopieren.");
            }
        } catch (error) {
            if (error.name !== "AbortError") showStatus("Zum Teilen bitte die Seitenadresse kopieren.");
        }
    }

    // Announce copy results without blocking the page with a dialog.
    function showStatus(message) {
        window.clearTimeout(statusTimeout);
        status.textContent = message;
        statusTimeout = window.setTimeout(() => { status.textContent = ""; }, 5500);
    }

    document.querySelectorAll("[data-share]").forEach((button) => {
        button.addEventListener("click", shareRetrospective);
    });
    observeStory();
    updateProgress();
})();
