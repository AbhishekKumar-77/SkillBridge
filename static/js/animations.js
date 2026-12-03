/**
 * SkillBridge UI Animations: Vanilla-Tilt, GSAP ScrollTrigger, Count-Up, Dark Mode Toggle
 */
(function () {
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Theme Toggle (persisted in localStorage)
  function initThemeToggle() {
    const saved = localStorage.getItem("sb-theme") || "dark";
    document.documentElement.setAttribute("data-theme", saved);
    const btn = document.getElementById("theme-toggle-btn");
    if (!btn) return;
    const updateIcon = (theme) => {
      btn.innerHTML = theme === "light" ? '<i class="bi bi-moon-stars-fill"></i>' : '<i class="bi bi-sun-fill"></i>';
    };
    updateIcon(saved);
    btn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("sb-theme", next);
      updateIcon(next);
    });
  }

  // Vanilla-Tilt on cards
  function initTilt() {
    if (prefersReducedMotion || typeof VanillaTilt === "undefined" || window.innerWidth < 768) return;
    const tiltEls = document.querySelectorAll("[data-tilt-card]");
    if (tiltEls.length) {
      VanillaTilt.init(tiltEls, {
        max: 8,
        speed: 400,
        glare: true,
        "max-glare": 0.15,
      });
    }
  }

  // GSAP ScrollTrigger animations + Count-Up numbers
  function initGSAP() {
    if (prefersReducedMotion || typeof gsap === "undefined") return;
    if (typeof ScrollTrigger !== "undefined") {
      gsap.registerPlugin(ScrollTrigger);
    }

    gsap.utils.toArray(".gsap-reveal").forEach((el) => {
      gsap.from(el, {
        y: 28,
        opacity: 0,
        duration: 0.7,
        ease: "power2.out",
        scrollTrigger: {
          trigger: el,
          start: "top 88%",
          once: true,
        },
      });
    });

    gsap.utils.toArray(".loop-step").forEach((step, idx) => {
      gsap.from(step, {
        scale: 0.88,
        opacity: 0,
        duration: 0.55,
        delay: idx * 0.12,
        ease: "back.out(1.4)",
        scrollTrigger: {
          trigger: step,
          start: "top 88%",
          once: true,
        },
      });
    });

    document.querySelectorAll("[data-countup]").forEach((el) => {
      const target = parseFloat(el.getAttribute("data-countup"));
      if (isNaN(target)) return;
      const isFloat = String(el.getAttribute("data-countup")).includes(".");
      const obj = { val: 0 };
      gsap.to(obj, {
        val: target,
        duration: 1.2,
        ease: "power2.out",
        onUpdate: () => {
          el.textContent = isFloat ? obj.val.toFixed(1) : Math.round(obj.val);
        },
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initThemeToggle();
    initTilt();
    initGSAP();
  });
})();
