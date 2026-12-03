/**
 * SkillBridge Three.js 3D Scenes (Light-Mode Editorial Palette)
 * 1. Global subtle particle constellation (#global-bg-canvas)
 * 2. Landing hero 3D neural network + wireframe icosahedron (#hero-three-canvas)
 */
(function () {
  if (typeof THREE === "undefined") return;

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isMobile = window.innerWidth < 768;
  if (prefersReducedMotion) return;

  let isTabVisible = !document.hidden;
  document.addEventListener("visibilitychange", () => {
    isTabVisible = !document.hidden;
  });

  // 1. Global Subtle Light-Mode Constellation
  function initGlobalBackground() {
    const canvas = document.getElementById("global-bg-canvas");
    if (!canvas) return;

    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setSize(window.innerWidth, window.innerHeight);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
    camera.position.z = 50;

    const count = isMobile ? 120 : 280;
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const c1 = new THREE.Color(0x2563eb);
    const c2 = new THREE.Color(0x0284c7);

    for (let i = 0; i < count; i++) {
      positions[i * 3] = (Math.random() - 0.5) * 140;
      positions[i * 3 + 1] = (Math.random() - 0.5) * 100;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 80;
      const mixed = c1.clone().lerp(c2, Math.random());
      colors[i * 3] = mixed.r;
      colors[i * 3 + 1] = mixed.g;
      colors[i * 3 + 2] = mixed.b;
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));

    const material = new THREE.PointsMaterial({
      size: 0.45,
      vertexColors: true,
      transparent: true,
      opacity: 0.45,
    });

    const points = new THREE.Points(geometry, material);
    scene.add(points);

    window.addEventListener("resize", () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    });

    function animate() {
      requestAnimationFrame(animate);
      if (!isTabVisible) return;
      points.rotation.y += 0.0004;
      points.rotation.x += 0.00015;
      renderer.render(scene, camera);
    }
    animate();
  }

  // 2. Hero Neural Network + Wireframe Crystal (Crisp Cobalt/Indigo on Light)
  function initHeroScene() {
    const canvas = document.getElementById("hero-three-canvas");
    if (!canvas || isMobile) return;

    const container = canvas.parentElement;
    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || window.innerHeight * 0.85;

    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(55, width / height, 0.1, 500);
    camera.position.z = 36;

    const group = new THREE.Group();
    scene.add(group);

    const icoGeo = new THREE.IcosahedronGeometry(7.2, 1);
    const icoMat = new THREE.MeshBasicMaterial({
      color: 0x2563eb,
      wireframe: true,
      transparent: true,
      opacity: 0.22,
    });
    const icosahedron = new THREE.Mesh(icoGeo, icoMat);
    icosahedron.position.set(12, 0, -4);
    group.add(icosahedron);

    const coreGeo = new THREE.IcosahedronGeometry(4.0, 0);
    const coreMat = new THREE.MeshBasicMaterial({
      color: 0x0284c7,
      wireframe: true,
      transparent: true,
      opacity: 0.35,
    });
    const innerCore = new THREE.Mesh(coreGeo, coreMat);
    innerCore.position.copy(icosahedron.position);
    group.add(innerCore);

    const nodeCount = 48;
    const nodes = [];
    const nodeGeo = new THREE.BufferGeometry();
    const nodePos = new Float32Array(nodeCount * 3);

    for (let i = 0; i < nodeCount; i++) {
      const x = (Math.random() - 0.5) * 48;
      const y = (Math.random() - 0.5) * 28;
      const z = (Math.random() - 0.5) * 20;
      nodes.push(new THREE.Vector3(x, y, z));
      nodePos[i * 3] = x;
      nodePos[i * 3 + 1] = y;
      nodePos[i * 3 + 2] = z;
    }
    nodeGeo.setAttribute("position", new THREE.BufferAttribute(nodePos, 3));
    const nodeMat = new THREE.PointsMaterial({ color: 0x2563eb, size: 0.42, transparent: true, opacity: 0.55 });
    group.add(new THREE.Points(nodeGeo, nodeMat));

    const linePositions = [];
    for (let i = 0; i < nodeCount; i++) {
      for (let j = i + 1; j < nodeCount; j++) {
        if (nodes[i].distanceTo(nodes[j]) < 11) {
          linePositions.push(nodes[i].x, nodes[i].y, nodes[i].z);
          linePositions.push(nodes[j].x, nodes[j].y, nodes[j].z);
        }
      }
    }
    const lineGeo = new THREE.BufferGeometry();
    lineGeo.setAttribute("position", new THREE.Float32BufferAttribute(linePositions, 3));
    const lineMat = new THREE.LineBasicMaterial({
      color: 0x4f46e5,
      transparent: true,
      opacity: 0.16,
    });
    group.add(new THREE.LineSegments(lineGeo, lineMat));

    let mouseX = 0;
    let mouseY = 0;
    window.addEventListener("mousemove", (e) => {
      mouseX = (e.clientX / window.innerWidth - 0.5) * 2;
      mouseY = (e.clientY / window.innerHeight - 0.5) * 2;
    });

    window.addEventListener("resize", () => {
      const w = container.clientWidth || window.innerWidth;
      const h = container.clientHeight || window.innerHeight * 0.85;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });

    function animate() {
      requestAnimationFrame(animate);
      if (!isTabVisible) return;

      icosahedron.rotation.y += 0.004;
      icosahedron.rotation.x += 0.002;
      innerCore.rotation.y -= 0.006;
      group.rotation.y += (mouseX * 0.22 - group.rotation.y) * 0.03;
      group.rotation.x += (-mouseY * 0.15 - group.rotation.x) * 0.03;

      renderer.render(scene, camera);
    }
    animate();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initGlobalBackground();
    initHeroScene();
  });
})();
