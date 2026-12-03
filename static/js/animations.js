/**
 * SkillBridge Light-Mode Animations:
 * Vanilla-Tilt, GSAP ScrollTrigger Chapter Reveals, Scroll Progress Bar, & Chapter Dot Spy
 */
(function () {
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function initScrollProgressAndChapterSpy() {
    const bar = document.getElementById("scroll-progress-bar");
    const dots = document.querySelectorAll(".chapter-dot");
    const chapters = document.querySelectorAll(".story-chapter[id]");

    function onScroll() {
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      if (bar && docHeight > 0) {
        bar.style.width = Math.min(100, (window.scrollY / docHeight) * 100) + "%";
      }
      if (chapters.length && dots.length) {
        let activeId = chapters[0].id;
        chapters.forEach((sec) => {
          const rect = sec.getBoundingClientRect();
          if (rect.top <= window.innerHeight * 0.42) {
            activeId = sec.id;
          }
        });
        dots.forEach((d) => {
          d.classList.toggle("active", d.getAttribute("href") === "#" + activeId);
        });
      }
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  function initTilt() {
    if (prefersReducedMotion || typeof VanillaTilt === "undefined" || window.innerWidth < 768) return;
    const tiltEls = document.querySelectorAll("[data-tilt-card]");
    if (tiltEls.length) {
      VanillaTilt.init(tiltEls, {
        max: 6,
        speed: 450,
        glare: true,
        "max-glare": 0.12,
      });
    }
  }

  function initGSAP() {
    if (prefersReducedMotion || typeof gsap === "undefined") return;
    if (typeof ScrollTrigger !== "undefined") {
      gsap.registerPlugin(ScrollTrigger);
    }

    // Chapter page-opening transition on scroll
    gsap.utils.toArray(".chapter-reveal").forEach((chapter) => {
      gsap.from(chapter, {
        y: 42,
        scale: 0.985,
        opacity: 0,
        duration: 0.75,
        ease: "power3.out",
        scrollTrigger: {
          trigger: chapter,
          start: "top 86%",
          once: true,
        },
      });
    });

    gsap.utils.toArray(".gsap-reveal").forEach((el) => {
      gsap.from(el, {
        y: 26,
        opacity: 0,
        duration: 0.65,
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
        scale: 0.92,
        y: 24,
        opacity: 0,
        duration: 0.55,
        delay: (idx % 4) * 0.1,
        ease: "back.out(1.3)",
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
        duration: 1.25,
        ease: "power2.out",
        scrollTrigger: {
          trigger: el,
          start: "top 92%",
          once: true,
        },
        onUpdate: () => {
          el.textContent = isFloat ? obj.val.toFixed(1) : Math.round(obj.val);
        },
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initScrollProgressAndChapterSpy();
    initTilt();
    initGSAP();
  });
})();
