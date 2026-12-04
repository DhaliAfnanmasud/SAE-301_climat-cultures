/* Réglages communs de la police dans les graphiques Chart.js.
 */
(function () {
  if (typeof Chart === "undefined") return;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  if (document.fonts && document.fonts.load) {
    document.fonts.load('16px "Inter"').then(function () {
      Object.keys(Chart.instances || {}).forEach(function (id) {
        Chart.instances[id].update();
      });
    });
  }
})();
