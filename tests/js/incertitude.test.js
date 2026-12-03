const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const code = fs.readFileSync(
  path.join(__dirname, "../../app/static/js/incertitude.js"),
  "utf8",
);

// Simulation du navigateur et de Chart.js.
function genererGraphique(minimum, maximum, repere, indicateur) {
  const graphiques = [];

  const canvas = {
    dataset: {
      min: String(minimum),
      max: String(maximum),
      repere: repere === null ? "" : String(repere),
      unite: "unite par an",
      indicateur: indicateur,
    },
  };

  vm.runInNewContext(code, {
    document: {
      querySelectorAll: () => [canvas],
    },
    Chart: class {
      constructor(canvas, configuration) {
        graphiques.push(configuration);
      }
    },
  });

  assert.equal(graphiques.length, 1);

  return graphiques[0];
}

// 1. Fourchette avec deux valeurs différentes.
{
  const graphique = genererGraphique(
    14.7,
    20.7,
    14.7,
    "jours_stress_thermique",
  );

  const barre = graphique.data.datasets[0];

  assert.equal(barre.data[0][0], 14.7);
  assert.equal(barre.data[0][1], 20.7);
  assert.equal(graphique.data.datasets.length, 4);
}

// 2. Modèle repère indisponible.
{
  const graphique = genererGraphique(10, 20, null, "jours_stress_thermique");

  assert.equal(graphique.data.datasets.length, 3);

  assert.ok(
    !graphique.data.datasets.some((dataset) => dataset.label === "Repère MRI"),
  );
}

// 3. Valeurs négatives du bilan hydrique.
{
  const graphique = genererGraphique(
    -419.2,
    -351.0,
    -351.0,
    "bilan_hydrique_mm",
  );

  assert.equal(graphique.data.datasets[0].data[0][0], -419.2);
  assert.equal(graphique.options.scales.x.min, undefined);
}

// 4. Axe non négatif pour les jours de gel.
{
  const graphique = genererGraphique(0, 0.2, 0, "jours_gel");

  assert.equal(graphique.options.scales.x.min, 0);
}

// 5. Modèles donnant exactement la même valeur.
{
  const graphique = genererGraphique(5, 5, 5, "jours_gel");

  assert.equal(graphique.data.datasets[0].data[0][0], 5);
  assert.equal(graphique.data.datasets[0].data[0][1], 5);
}

// 6. Respect de la charte graphique et des formes.
{
  const graphique = genererGraphique(0, 0.2, 0, "jours_gel");

  const minimum = graphique.data.datasets.find(
    (dataset) => dataset.label === "Minimum",
  );

  const maximum = graphique.data.datasets.find(
    (dataset) => dataset.label === "Maximum",
  );

  const repere = graphique.data.datasets.find(
    (dataset) => dataset.label === "Repère MRI",
  );

  assert.equal(minimum.backgroundColor, "#1565c0");
  assert.equal(maximum.backgroundColor, "#c62828");
  assert.equal(repere.borderColor, "#2e7d32");

  assert.equal(minimum.pointStyle, "triangle");
  assert.equal(maximum.pointStyle, "rectRot");
  assert.equal(repere.pointStyle, "circle");

  assert.equal(minimum.clip, false);
  assert.equal(maximum.clip, false);
  assert.equal(repere.clip, false);
}

console.log("incertitude.js : 6 scénarios OK");
