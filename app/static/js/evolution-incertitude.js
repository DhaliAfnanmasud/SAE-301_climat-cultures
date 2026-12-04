// Graphique multi-horizons : l'enveloppe HTML et les textes sont gérés par DEV C.
(function () {
  const indicateurs = {
    jours_gel: { nom: "Jours de gel", unite: "jours par an" },
    gdd: { nom: "Degrés-jours (GDD)", unite: "°C·jour par an" },
    jours_stress_thermique: { nom: "Jours de stress thermique", unite: "jours par an" },
    bilan_hydrique_mm: { nom: "Bilan hydrique", unite: "mm par an" },
  };

  function nombre(valeur) {
    // Une donnée manquante ne doit jamais devenir 0.
    return typeof valeur === "number" && Number.isFinite(valeur) ? valeur : null;
  }

  function preparerSeries(horizons, cle) {
    const valeurs = horizons.map(h => h.fourchette?.indicateurs?.[cle]);
    const borne = (v, nom) => v && v.nb_modeles >= 2 ? nombre(v[nom]) : null;
    return {
      labels: horizons.map(h => h.libelle),
      minimum: valeurs.map(v => borne(v, "min")),
      maximum: valeurs.map(v => borne(v, "max")),
      repere: valeurs.map(v => v && v.nb_modeles > 0 ? nombre(v.repere) : null),
      // Un modèle sans repère : point distinct, aucune fausse fourchette.
      unique: valeurs.map(v => v && v.nb_modeles === 1 && nombre(v.repere) === null
        ? nombre(v.min) : null),
    };
  }

  function configuration(horizons, cle, palette, mouvementReduit) {
    const s = preparerSeries(horizons, cle);
    function courbe(label, data, style, extra = {}) {
      return {
        label, data,
        borderColor: style.couleur,
        backgroundColor: style.couleur,
        borderWidth: 2,
        borderDash: style.tirets,
        pointStyle: style.point,
        pointRadius: style.rayon,
        pointHoverRadius: style.rayon + 2,
        tension: 0,
        spanGaps: false,
        clip: false,
        fill: false,
        ...extra,
      };
    }
    return {
      type: "line",
      data: {
        labels: s.labels,
        datasets: [
          courbe("Minimum", s.minimum, palette.minimum, { order: 1 }),
          courbe("Maximum", s.maximum, palette.maximum, {
            order: 2,
            fill: { target: 0, above: palette.bande.remplissage, below: palette.bande.remplissage },
          }),
          courbe("Repère MRI", s.repere, palette.repere, {
            order: 0, pointBackgroundColor: "transparent", pointBorderWidth: 2,
          }),
          { label: "Valeur unique (sans repère)", data: s.unique, showLine: false,
            pointStyle: "rect", pointRadius: 5, pointHoverRadius: 7,
            pointBackgroundColor: palette.bande.contour, borderColor: palette.bande.contour,
            spanGaps: false, clip: false, fill: false, order: 0 },
        ],
      },
      options: {
        locale: "fr-FR",
        animation: mouvementReduit ? false : { duration: 400 },
        responsive: true,
        maintainAspectRatio: false,
        layout: { padding: 10 },
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { offset: true, ticks: { font: { size: 12 } } },
          y: { min: cle === "bilan_hydrique_mm" ? undefined : 0,
            ticks: { font: { size: 12 } },
            title: { display: true, text: indicateurs[cle].unite, font: { size: 12 } } },
        },
        // La légende textuelle de DEV C suffit et reste lisible hors du canvas.
        plugins: { legend: { display: false }, tooltip: { callbacks: {
          label: c => `${c.dataset.label} : ${c.parsed.y.toLocaleString("fr-FR", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} ${indicateurs[cle].unite}`,
        } } },
      },
    };
  }

  function initialiser(doc, navigateur) {
    const canvas = doc.getElementById("graphique-evolution-incertitude");
    const source = doc.getElementById("donnees-evolution");
    if (!canvas || !source) return;
    const enveloppe = canvas.closest("[data-enveloppe-evolution]");
    if (!enveloppe) return;
    const radios = Array.from(enveloppe.querySelectorAll('input[name="indicateur-evolution"]'));
    const resumes = Array.from(enveloppe.querySelectorAll("[data-resume-indicateur]"));
    const annonce = doc.getElementById("annonce-evolution");
    const repli = doc.getElementById("repli-evolution");
    const palette = navigateur.PaletteCC?.evolution;
    const mouvementReduit = typeof navigateur.matchMedia === "function" &&
      navigateur.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let horizons;
    let graphique;
    try { horizons = JSON.parse(source.textContent); } catch { horizons = null; }

    function afficherRepli(message) {
      canvas.hidden = true;
      if (canvas.parentElement) canvas.parentElement.hidden = true;
      if (repli) { repli.textContent = message; repli.hidden = false; }
    }

    function afficher(cle, annoncer = false) {
      if (!Object.prototype.hasOwnProperty.call(indicateurs, cle)) return;
      for (const bloc of resumes) {
        bloc.hidden = bloc.dataset.resumeIndicateur !== cle;
        if (!bloc.hidden) canvas.setAttribute("aria-label", bloc.dataset.ariaLabel);
      }
      let rendu = false;
      if (!Array.isArray(horizons) || !palette || typeof navigateur.Chart !== "function") {
        afficherRepli("Graphique indisponible. Les données restent consultables dans les tableaux.");
      } else {
        const config = configuration(horizons, cle, palette, mouvementReduit);
        if (!config.data.datasets.some(d => d.data.some(v => v !== null))) {
          if (graphique) { graphique.destroy(); graphique = undefined; }
          afficherRepli("Aucune donnée disponible pour cet indicateur.");
        } else {
          canvas.hidden = false;
          if (canvas.parentElement) canvas.parentElement.hidden = false;
          if (repli) repli.hidden = true;
          if (graphique) {
            graphique.data = config.data;
            graphique.options = config.options;
            graphique.update(mouvementReduit ? "none" : undefined);
          } else {
            graphique = new navigateur.Chart(canvas, config);
          }
          rendu = true;
        }
      }
      if (annoncer && annonce) {
        annonce.textContent = rendu ? `Graphique mis à jour : ${indicateurs[cle].nom}.`
          : `Indicateur sélectionné : ${indicateurs[cle].nom}. Graphique indisponible.`;
      }
    }
    radios.forEach(radio => radio.addEventListener("change", () => {
      if (radio.checked) afficher(radio.value, true);
    }));
    afficher(radios.find(r => r.checked)?.value || "jours_gel");
  }

  // Les tests Node vérifient la configuration et le branchement sans navigateur.
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { preparerSeries, configuration, initialiser };
  } else {
    initialiser(document, window);
  }
})();
