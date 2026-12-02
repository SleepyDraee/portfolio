(() => {
  const viewer = document.querySelector(".certificate-zoom");
  if (!viewer) return;

  const image = viewer.querySelector(".certificate-zoom-image");
  const level = viewer.querySelector("[data-zoom-level]");
  const controls = viewer.querySelector(".certificate-zoom-controls");
  let zoom = 100;

  function setZoom(value) {
    zoom = Math.max(50, Math.min(300, value));
    image.style.width = `${zoom}%`;
    level.value = `${zoom}%`;
    level.textContent = `${zoom}%`;
  }

  controls.addEventListener("click", (event) => {
    const button = event.target.closest("[data-zoom-action]");
    if (!button) return;

    if (button.dataset.zoomAction === "in") setZoom(zoom + 25);
    if (button.dataset.zoomAction === "out") setZoom(zoom - 25);
    if (button.dataset.zoomAction === "reset") setZoom(100);
  });
})();
