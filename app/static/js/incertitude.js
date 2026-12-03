// Couleurs définies avec DEV C pour l'accessibilité.
const couleursIncertitude = {
  minimum: "#1565c0",
  repere: "#2e7d32",
  maximum: "#c62828",
  fourchette: "#dbe6dd",
};

function afficherFourchettes() {
  const graphiques = document.querySelectorAll(".graphique-fourchette");

  // Message de repli si Chart.js est indisponible.
  if (typeof Chart === "undefined") {
    graphiques.forEach((canvas) => {
      canvas.hidden = true;

      const message = document.createElement("p");
      message.className = "small text-muted";
      message.textContent =
        "Graphique indisponible. Les valeurs restent consultables dans cette carte.";

      canvas.parentElement.appendChild(message);
    });

    return;
  }

  graphiques.forEach((canvas) => {
    const minimum = Number(canvas.dataset.min);
    const maximum = Number(canvas.dataset.max);
    const repere =
      canvas.dataset.repere === "" ? null : Number(canvas.dataset.repere);

    const unite = canvas.dataset.unite;

    // Seul le bilan hydrique peut prendre des valeurs négatives.
    const nonNegatif = canvas.dataset.indicateur !== "bilan_hydrique_mm";
    const marge = (maximum - minimum) * 0.15;

    const datasets = [
      {
        type: "bar",
        label: "Fourchette des modèles",
        data: [[minimum, maximum]],
        backgroundColor: couleursIncertitude.fourchette,
        borderColor: "#6b8f71",
        borderWidth: 2,
        borderSkipped: false,
        barThickness: 14,
        clip: false,
        order: 2,
      },
      {
        type: "scatter",
        label: "Minimum",
        data: [{ x: minimum, y: "Modèles" }],
        backgroundColor: couleursIncertitude.minimum,
        pointStyle: "triangle",
        pointRadius: 5,
        clip: false,
        order: 1,
      },
      {
        type: "scatter",
        label: "Maximum",
        data: [{ x: maximum, y: "Modèles" }],
        backgroundColor: couleursIncertitude.maximum,
        pointStyle: "rectRot",
        pointRadius: 5,
        clip: false,
        order: 1,
      },
    ];

    // Le repère n'est affiché que si MRI fournit une valeur.
    if (repere !== null) {
      datasets.push({
        type: "scatter",
        label: "Repère MRI",
        data: [{ x: repere, y: "Modèles" }],
        backgroundColor: "transparent",
        borderColor: couleursIncertitude.repere,
        borderWidth: 2,
        pointStyle: "circle",
        pointRadius: 8,
        clip: false,
        order: 0,
      });
    }

    new Chart(canvas, {
      type: "bar",
      data: {
        labels: ["Modèles"],
        datasets: datasets,
      },
      options: {
        locale: "fr-FR",
        animation:
          typeof window !== "undefined" &&
          typeof window.matchMedia === "function" &&
          window.matchMedia("(prefers-reduced-motion: reduce)").matches
            ? false
            : { duration: 400 },

        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,

        layout: {
          padding: {
            left: 10,
            right: 10,
          },
        },

        scales: {
          x: {
            type: "linear",
            beginAtZero: false,
            min: nonNegatif && minimum <= marge ? 0 : undefined,
            grace: "15%",
            ticks: {
              maxTicksLimit: 4,
              font: {
                size: 12,
              },
            },
            title: {
              display: true,
              text: unite,
              font: {
                size: 12,
              },
            },
          },
          y: {
            type: "category",
            display: false,
          },
        },

        plugins: {
          legend: {
            display: false,
          },
          tooltip: {
            callbacks: {
              label: function (context) {
                if (context.dataset.type === "bar") {
                  return `${minimum.toLocaleString("fr-FR")} à ${maximum.toLocaleString("fr-FR")} ${unite}`;
                }

                return `${context.dataset.label} : ${context.parsed.x.toLocaleString("fr-FR")} ${unite}`;
              },
            },
          },
        },
      },
    });
  });
}

afficherFourchettes();
