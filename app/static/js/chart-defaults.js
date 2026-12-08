/* Réglages communs de la police dans les graphiques Chart.js.
 */
(function () {
  if (typeof Chart === "undefined") return;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;

  // Mode mouvement réduit
  // Si l'utilisateur l'a demandé dans son système, les graphiques s'affichent sans animation
  if (
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    Chart.defaults.animation = false;
  }
  if (document.fonts && document.fonts.load) {
    document.fonts.load('16px "Inter"').then(function () {
      Object.keys(Chart.instances || {}).forEach(function (id) {
        Chart.instances[id].update();
      });
    });
  }
})();
