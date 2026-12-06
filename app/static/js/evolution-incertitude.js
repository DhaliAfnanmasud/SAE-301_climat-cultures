// Graphique multi-horizons : l'enveloppe HTML et les textes sont gérés par DEV C.
(function () {
  const indicateurs = {
    jours_gel: { nom: "Jours de gel", unite: "jours par an" },
    gdd: { nom: "Degrés-jours (GDD)", unite: "°C·jour par an" },
    jours_stress_thermique: {
      nom: "Jours de stress thermique",
      unite: "jours par an",
    },
    bilan_hydrique_mm: { nom: "Bilan hydrique", unite: "mm par an" },
  };

  function nombre(valeur) {
    // Une donnée manquante ne doit jamais devenir 0.
    return typeof valeur === "number" && Number.isFinite(valeur)
      ? valeur
      : null;
  }

  function preparerSeries(horizons, cle) {
    const valeurs = horizons.map((h) => h.fourchette?.indicateurs?.[cle]);
    const borne = (v, nom) => (v && v.nb_modeles >= 2 ? nombre(v[nom]) : null);
    return {
      labels: horizons.map((h) => h.libelle),
      minimum: valeurs.map((v) => borne(v, "min")),
      maximum: valeurs.map((v) => borne(v, "max")),
      repere: valeurs.map((v) =>
        v && v.nb_modeles > 0 ? nombre(v.repere) : null,
      ),
      // Un modèle sans repère : point distinct, aucune fausse fourchette.
      unique: valeurs.map((v) =>
        v && v.nb_modeles === 1 && nombre(v.repere) === null
          ? nombre(v.min)
          : null,
      ),
    };
  }

  function configuration(horizons, cle, palette, mouvementReduit) {
    const s = preparerSeries(horizons, cle);
    function courbe(label, data, style, extra = {}) {
      return {
        label,
        data,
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
            fill: {
              target: 0,
              above: palette.bande.remplissage,
              below: palette.bande.remplissage,
            },
          }),
          courbe("Repère MRI", s.repere, palette.repere, {
            order: 0,
            pointBackgroundColor: "transparent",
            pointBorderWidth: 2,
          }),
          {
            label: "Valeur unique (sans repère)",
            data: s.unique,
            showLine: false,
            pointStyle: "rect",
            pointRadius: 5,
            pointHoverRadius: 7,
            pointBackgroundColor: palette.bande.contour,
            borderColor: palette.bande.contour,
            spanGaps: false,
            clip: false,
            fill: false,
            order: 0,
          },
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
          y: {
            min: cle === "bilan_hydrique_mm" ? undefined : 0,
            ticks: { font: { size: 12 } },
            title: {
              display: true,
              text: indicateurs[cle].unite,
              font: { size: 12 },
            },
          },
        },
        // La légende textuelle de DEV C suffit et reste lisible hors du canvas.
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (c) =>
                `${c.dataset.label} : ${c.parsed.y.toLocaleString("fr-FR", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} ${indicateurs[cle].unite}`,
            },
          },
        },
      },
    };
  }

  // Une barre flottante par horizon, sur une même échelle pour comparer.
  function configurationBarres(horizons, cle, palette, mouvementReduit) {
    const s = preparerSeries(horizons, cle);
    const valeurs = s.minimum
      .concat(s.maximum, s.repere, s.unique)
      .filter((v) => v !== null);
    const min = Math.min(...valeurs);
    const max = Math.max(...valeurs);
    const points = (valeurs) =>
      valeurs.flatMap((x, i) => (x === null ? [] : [{ x, y: i }]));
    const marqueur = (label, valeurs, style, extra = {}) => ({
      type: "scatter",
      label,
      data: points(valeurs),
      parsing: false,
      xAxisID: "x",
      yAxisID: "y",
      indexAxis: "y",
      showLine: false,
      backgroundColor: style.couleur,
      borderColor: style.couleur,
      pointStyle: style.point,
      pointRadius: style.rayon,
      pointHoverRadius: style.rayon + 2,
      clip: false,
      order: 1,
      ...extra,
    });
    return {
      type: "bar",
      data: {
        labels: s.labels,
        datasets: [
          {
            label: "Fourchette",
            data: s.minimum.map((min, i) =>
              min === null || s.maximum[i] === null
                ? null
                : [min, s.maximum[i]],
            ),
            backgroundColor: palette.bande.remplissage,
            borderColor: palette.bande.contour,
            borderWidth: 2,
            borderSkipped: false,
            barThickness: 18,
            order: 2,
          },
          marqueur("Minimum", s.minimum, palette.minimum),
          marqueur("Maximum", s.maximum, palette.maximum),
          marqueur("Repère MRI", s.repere, palette.repere, {
            pointBackgroundColor: "transparent",
            pointBorderWidth: 2,
            pointRadius: palette.repere.rayon + 4,
            order: 0,
          }),
          marqueur("Valeur unique (sans repère)", s.unique, {
            couleur: palette.bande.contour,
            point: "rect",
            rayon: 5,
          }),
        ],
      },
      options: {
        indexAxis: "y",
        locale: "fr-FR",
        responsive: true,
        maintainAspectRatio: false,
        animation: mouvementReduit ? false : { duration: 400 },
        layout: { padding: 12 },
        interaction: { mode: "nearest", intersect: false },
        scales: {
          x: {
            type: "linear",
            beginAtZero: false,
            grace: "10%",
            // Pour le gel, le GDD et le stress, ne jamais afficher de valeur négative.
            min:
              cle === "bilan_hydrique_mm"
                ? undefined
                : valeurs.length && min <= (max - min) * 0.15
                  ? 0
                  : undefined,
            ticks: { font: { size: 12 }, maxTicksLimit: 6 },
            title: {
              display: true,
              text: indicateurs[cle].unite,
              font: { size: 12 },
            },
          },
          y: {
            type: "category",
            offset: true,
            ticks: {
              font: { size: 12 },
              autoSkip: false,
              callback: function (v) {
                return s.labels[v]?.replace(/\s*\(/, "\n(").split("\n") || "";
              },
            },
          },
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (c) => {
                const fmt = (n) =>
                  n.toLocaleString("fr-FR", {
                    minimumFractionDigits: 1,
                    maximumFractionDigits: 1,
                  });
                return Array.isArray(c.raw)
                  ? `Fourchette : ${fmt(c.raw[0])} à ${fmt(c.raw[1])} ${indicateurs[cle].unite}`
                  : `${c.dataset.label} : ${fmt(c.parsed.x)} ${indicateurs[cle].unite}`;
              },
            },
          },
        },
      },
    };
  }

  function initialiser(doc, navigateur) {
    const canvas = doc.getElementById("graphique-evolution-incertitude");
    const source = doc.getElementById("donnees-evolution");
    if (!canvas || !source) return;
    const enveloppe = canvas.closest("[data-enveloppe-evolution]");
    if (!enveloppe) return;
    const radios = Array.from(
      enveloppe.querySelectorAll('input[name="indicateur-evolution"]'),
    );
    const resumes = Array.from(
      enveloppe.querySelectorAll("[data-resume-indicateur]"),
    );
    const annonce = doc.getElementById("annonce-evolution");
    const repli = doc.getElementById("repli-evolution");
    const palette = navigateur.PaletteCC?.evolution;
    const mouvementReduit =
      typeof navigateur.matchMedia === "function" &&
      navigateur.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let horizons;
    let graphique;
    let graphiqueBarres;
    const canvasBarres = doc.getElementById("graphique-fourchettes-horizons");
    const repliBarres = doc.getElementById("repli-fourchettes-horizons");

    function afficherBarres(cle) {
      if (!canvasBarres) return;
      const config =
        Array.isArray(horizons) &&
        palette &&
        typeof navigateur.Chart === "function"
          ? configurationBarres(horizons, cle, palette, mouvementReduit)
          : null;
      const disponible =
        config &&
        config.data.datasets.some((d) => d.data.some((v) => v !== null));
      if (!disponible) {
        if (graphiqueBarres) {
          graphiqueBarres.destroy();
          graphiqueBarres = undefined;
        }
        canvasBarres.hidden = true;
        canvasBarres.parentElement.hidden = true;
        if (repliBarres) repliBarres.hidden = false;
        return;
      }
      canvasBarres.hidden = false;
      canvasBarres.parentElement.hidden = false;
      if (repliBarres) repliBarres.hidden = true;
      // La hauteur suit le nombre d'horizons, même si l'un est indisponible.
      canvasBarres.parentElement.style.height = `${Math.max(180, 90 + horizons.length * 52)}px`;
      if (graphiqueBarres) {
        graphiqueBarres.data = config.data;
        graphiqueBarres.options = config.options;
        graphiqueBarres.update(mouvementReduit ? "none" : undefined);
      } else {
        graphiqueBarres = new navigateur.Chart(canvasBarres, config);
      }
    }
    try {
      horizons = JSON.parse(source.textContent);
    } catch {
      horizons = null;
    }

    function afficherRepli(message) {
      canvas.hidden = true;
      if (canvas.parentElement) canvas.parentElement.hidden = true;
      if (repli) {
        repli.textContent = message;
        repli.hidden = false;
      }
    }

    function afficher(cle, annoncer = false) {
      if (!Object.prototype.hasOwnProperty.call(indicateurs, cle)) return;
      for (const bloc of resumes) {
        bloc.hidden = bloc.dataset.resumeIndicateur !== cle;
        if (!bloc.hidden) {
          canvas.setAttribute("aria-label", bloc.dataset.ariaLabel);
          if (canvasBarres)
            canvasBarres.setAttribute(
              "aria-label",
              `Comparaison des fourchettes par horizon. ${bloc.dataset.ariaLabel}`,
            );
        }
      }
      let rendu = false;
      if (
        !Array.isArray(horizons) ||
        !palette ||
        typeof navigateur.Chart !== "function"
      ) {
        afficherRepli(
          "Graphique indisponible. Les données restent consultables dans les tableaux.",
        );
      } else {
        const config = configuration(horizons, cle, palette, mouvementReduit);
        if (!config.data.datasets.some((d) => d.data.some((v) => v !== null))) {
          if (graphique) {
            graphique.destroy();
            graphique = undefined;
          }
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
      afficherBarres(cle);
      if (annoncer && annonce) {
        annonce.textContent = rendu
          ? `Graphique mis à jour : ${indicateurs[cle].nom}.`
          : `Indicateur sélectionné : ${indicateurs[cle].nom}. Graphique indisponible.`;
      }
    }
    radios.forEach((radio) =>
      radio.addEventListener("change", () => {
        if (radio.checked) afficher(radio.value, true);
      }),
    );
    afficher(radios.find((r) => r.checked)?.value || "jours_gel");
  }

  // Les tests Node vérifient la configuration et le branchement sans navigateur.
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      preparerSeries,
      configuration,
      configurationBarres,
      initialiser,
    };
  } else {
    initialiser(document, window);
  }
})();
