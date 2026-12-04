/* Palette accessible des graphiques 
  Une seule source pour tous les graphiques Chart.js.
 */

(function () {
  const PaletteCC = {
    traits: {
      maximum: "#c62828", // 5,62:1
      repere: "#2e7d32", // 5,13:1
      minimum: "#1565c0", // 5,75:1
      contourBande: "#3f5f47",
    },
    remplissages: {
      bande: "#dbe6dd", // bande d'incertitude et barres de précipitations (toujours avec contourBande)
    },
    series: {
      t_max: { couleur: "#c62828", tirets: [], point: "rectRot", rayon: 4 }, // continu, ◆
      t_moy: { couleur: "#2e7d32", tirets: [8, 4], point: "circle", rayon: 4 }, // tirets, ○
      t_min: {
        couleur: "#1565c0",
        tirets: [2, 3],
        point: "triangle",
        rayon: 4,
      }, // pointillés, ▲
    },
    // Graphique d'évolution de l'incertitude (courbes minimum / repère / maximum + bande) : mêmes formes que la légende
    // de _enveloppe_graphique.html (◆ maximum trait continu, ○ repère tirets, ▲ minimum pointillés).
    evolution: {
      maximum: { couleur: "#c62828", tirets: [], point: "rectRot", rayon: 4 },
      repere: { couleur: "#2e7d32", tirets: [8, 4], point: "circle", rayon: 4 },
      minimum: {
        couleur: "#1565c0",
        tirets: [2, 3],
        point: "triangle",
        rayon: 4,
      },
      bande: { remplissage: "#dbe6dd", contour: "#3f5f47" },
    },
    precipitations: {
      remplissage: "#dbe6dd",
      contour: "#3f5f47",
      epaisseurContour: 1,
    },
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = PaletteCC;
  } else {
    window.PaletteCC = PaletteCC;
  }
})();
