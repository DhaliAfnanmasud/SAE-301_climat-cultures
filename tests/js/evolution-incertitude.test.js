const assert = require("node:assert/strict");
const {
  preparerSeries,
  configuration,
  configurationBarres,
  initialiser,
} = require("../../app/static/js/evolution-incertitude.js");
const palette = require("../../app/static/js/palette-accessible.js");
const horizons = require("../fixtures/evolution_toulouse.json");
const cles = [
  "jours_gel",
  "gdd",
  "jours_stress_thermique",
  "bilan_hydrique_mm",
];
const clone = () => structuredClone(horizons);
const valeur = (h, cle) => h.fourchette.indicateurs[cle];
let total = 0;
function test(nom, fn) {
  fn();
  total++;
  console.log("OK : " + nom);
}

test("deux horizons DATA", () => {
  const s = preparerSeries(horizons, "jours_stress_thermique");
  assert.deepEqual(s.minimum, [6.8, 14.7]);
  assert.deepEqual(s.maximum, [12, 20.7]);
  assert.deepEqual(s.repere, [6.8, 14.7]);
  assert.deepEqual(s.unique, [null, null]);
});
test("horizon sans modele et interruption", () => {
  const h = clone();
  h.splice(1, 0, { libelle: "Intermediaire", fourchette: null });
  const c = configuration(h, "gdd", palette.evolution, true);
  for (const d of c.data.datasets) {
    assert.equal(d.data[1], null);
    assert.equal(d.spanGaps, false);
  }
  assert.equal(c.data.labels.length, 3);
});
test("modele unique MRI", () => {
  const h = clone();
  Object.assign(valeur(h[0], "jours_gel"), {
    min: 0.2,
    max: 0.2,
    repere: 0.2,
    nb_modeles: 1,
  });
  const s = preparerSeries(h, "jours_gel");
  assert.equal(s.minimum[0], null);
  assert.equal(s.maximum[0], null);
  assert.equal(s.repere[0], 0.2);
  assert.equal(s.unique[0], null);
});
test("modele unique sans MRI", () => {
  const h = clone();
  Object.assign(valeur(h[0], "jours_gel"), {
    min: 0,
    max: 0,
    repere: null,
    nb_modeles: 1,
  });
  const s = preparerSeries(h, "jours_gel");
  assert.equal(s.minimum[0], null);
  assert.equal(s.maximum[0], null);
  assert.equal(s.repere[0], null);
  assert.equal(s.unique[0], 0);
});
test("deux modeles sans repere", () => {
  const h = clone();
  valeur(h[0], "gdd").repere = null;
  const s = preparerSeries(h, "gdd");
  assert.equal(s.repere[0], null);
  assert.equal(s.minimum[0], 2560.3);
  assert.equal(s.maximum[0], 2688.1);
});
test("bilan absent et bilan negatif", () => {
  const h = clone();
  Object.assign(valeur(h[0], "bilan_hydrique_mm"), {
    min: null,
    max: null,
    repere: null,
    nb_modeles: 0,
  });
  const c = configuration(h, "bilan_hydrique_mm", palette.evolution, false);
  assert.deepEqual(c.data.datasets[0].data, [null, -419.2]);
  assert.equal(c.options.scales.y.min, undefined);
});
test("trois modeles et concordance exacte", () => {
  const h = clone();
  Object.assign(valeur(h[0], "jours_gel"), {
    min: 0,
    max: 0,
    repere: 0,
    nb_modeles: 3,
  });
  const s = preparerSeries(h, "jours_gel");
  assert.equal(s.minimum[0], 0);
  assert.equal(s.maximum[0], 0);
});
test("palette, remplissage, mouvement et locale", () => {
  const c = configuration(horizons, "gdd", palette.evolution, true);
  ["minimum", "maximum", "repere"].forEach((cle, i) => {
    const d = c.data.datasets[i];
    assert.equal(d.borderColor, palette.evolution[cle].couleur);
    assert.deepEqual(d.borderDash, palette.evolution[cle].tirets);
    assert.equal(d.pointStyle, palette.evolution[cle].point);
  });
  assert.equal(c.data.datasets[1].fill.target, 0);
  assert.equal(
    c.data.datasets[1].fill.above,
    palette.evolution.bande.remplissage,
  );
  assert.equal(c.options.animation, false);
  assert.equal(c.options.locale, "fr-FR");
  assert.equal(c.options.scales.y.title.text, "°C·jour par an");
});

// Simule uniquement le DOM et Chart.js : les tests visuels restent nécessaires.
function simuler({ chart = true, donnees = horizons, barres = false } = {}) {
  const instances = [];
  const radios = cles.map((value, i) => ({
    value,
    checked: i === 0,
    addEventListener(_, fn) {
      this.change = fn;
    },
  }));
  const resumes = cles.map((cle) => ({
    dataset: { resumeIndicateur: cle, ariaLabel: `Resume ${cle}` },
    hidden: true,
  }));
  const annonce = { textContent: "" };
  const repli = { hidden: true, textContent: "" };
  const enveloppe = {
    querySelectorAll: (s) => (s.includes("input") ? radios : resumes),
  };
  const canvas = {
    hidden: false,
    parentElement: { hidden: false },
    closest: () => enveloppe,
    setAttribute(cle, valeur) {
      this[cle] = valeur;
    },
  };
  const ids = {
    "graphique-evolution-incertitude": canvas,
    "donnees-evolution": { textContent: JSON.stringify(donnees) },
    "annonce-evolution": annonce,
    "repli-evolution": repli,
  };
  const canvasBarres = {
    hidden: false,
    parentElement: { hidden: false, style: {} },
    setAttribute(cle, valeur) {
      this[cle] = valeur;
    },
  };
  const repliBarres = { hidden: true };
  if (barres) {
    ids["graphique-fourchettes-horizons"] = canvasBarres;
    ids["repli-fourchettes-horizons"] = repliBarres;
  }
  const navigateur = {
    PaletteCC: palette,
    matchMedia: () => ({ matches: true }),
  };
  if (chart)
    navigateur.Chart = class {
      constructor(_, config) {
        this.data = config.data;
        this.options = config.options;
        instances.push(this);
      }
      update() {
        this.updated = true;
      }
      destroy() {
        this.destroyed = true;
      }
    };
  initialiser({ getElementById: (id) => ids[id] }, navigateur);
  function changer(i) {
    radios.forEach((r, j) => (r.checked = i === j));
    radios[i].change();
  }
  return {
    instances,
    radios,
    resumes,
    annonce,
    repli,
    canvas,
    canvasBarres,
    repliBarres,
    changer,
  };
}
test("radio, resume, aria-label, annonce et donnees", () => {
  const s = simuler();
  assert.equal(s.instances.length, 1);
  assert.equal(s.canvas["aria-label"], "Resume jours_gel");
  s.changer(2);
  assert.equal(s.instances.length, 1);
  assert.equal(s.instances[0].updated, true);
  assert.deepEqual(
    s.resumes.map((b) => b.hidden),
    [true, true, false, true],
  );
  assert.equal(s.canvas["aria-label"], "Resume jours_stress_thermique");
  assert.equal(
    s.annonce.textContent,
    "Graphique mis à jour : Jours de stress thermique.",
  );
  assert.deepEqual(s.instances[0].data.datasets[1].data, [12, 20.7]);
});
test("repli si Chart.js absent et radios toujours fonctionnels", () => {
  const s = simuler({ chart: false });
  assert.equal(s.canvas.hidden, true);
  assert.equal(s.repli.hidden, false);
  s.changer(3);
  assert.equal(s.canvas["aria-label"], "Resume bilan_hydrique_mm");
  assert.match(s.annonce.textContent, /Graphique indisponible/);
});
test("indicateur sans aucune valeur puis retour a un indicateur disponible", () => {
  const h = clone();
  h.forEach((x) =>
    Object.assign(valeur(x, "bilan_hydrique_mm"), {
      min: null,
      max: null,
      repere: null,
      nb_modeles: 0,
    }),
  );
  const s = simuler({ donnees: h });
  s.changer(3);
  assert.equal(s.instances[0].destroyed, true);
  assert.equal(s.repli.hidden, false);
  s.changer(1);
  assert.equal(s.instances.length, 2);
  assert.equal(s.canvas.hidden, false);
  assert.equal(s.repli.hidden, true);
});
test("barres flottantes : deux horizons sur une meme echelle", () => {
  const c = configurationBarres(
    horizons,
    "jours_stress_thermique",
    palette.evolution,
    true,
  );
  assert.equal(c.options.indexAxis, "y");
  assert.deepEqual(c.data.datasets[0].data, [
    [6.8, 12],
    [14.7, 20.7],
  ]);
  assert.deepEqual(c.data.datasets[3].data, [
    { x: 6.8, y: 0 },
    { x: 14.7, y: 1 },
  ]);
  assert.equal(c.data.datasets[0].borderColor, palette.evolution.bande.contour);
  assert.equal(c.options.animation, false);
});
test("barres : valeurs negatives et axe des jours de gel", () => {
  const c = configurationBarres(
    horizons,
    "bilan_hydrique_mm",
    palette.evolution,
    false,
  );
  assert.deepEqual(c.data.datasets[0].data, [
    [-328, -312.8],
    [-419.2, -351],
  ]);
  assert.equal(c.options.scales.x.min, undefined);
  assert.equal(
    configurationBarres(horizons, "jours_gel", palette.evolution, false).options
      .scales.x.min,
    0,
  );
});
test("barres : horizon absent et modele unique sans fausse fourchette", () => {
  const h = clone();

  h.splice(1, 0, {
    libelle: "Absent",
    fourchette: null,
  });

  Object.assign(valeur(h[0], "jours_gel"), {
    min: 0,
    max: 0,
    repere: null,
    nb_modeles: 1,
  });

  const c = configurationBarres(h, "jours_gel", palette.evolution, true);

  assert.deepEqual(c.data.datasets[0].data, [null, null, [0, 0.2]]);
  assert.deepEqual(c.data.datasets[1].data, [{ x: 0, y: 2 }]);
  assert.deepEqual(c.data.datasets[2].data, [{ x: 0.2, y: 2 }]);
  assert.deepEqual(c.data.datasets[3].data, [{ x: 0, y: 2 }]);
  assert.deepEqual(c.data.datasets[4].data, [{ x: 0, y: 0 }]);
  assert.equal(c.data.labels.length, 3);

  // Les marqueurs doivent conserver leur horizon réel,
  // même lorsqu'un horizon intermédiaire est indisponible.
  for (const dataset of c.data.datasets.slice(1)) {
    assert.equal(dataset.parsing, false);
    assert.ok(dataset.data.every((point) => point.y !== 1));
  }
});
test("barres : changement de radio et aria-label synchronises", () => {
  const s = simuler({ barres: true });
  assert.equal(s.instances.length, 2);
  s.changer(2);
  assert.equal(s.instances.length, 2);
  assert.deepEqual(s.instances[1].data.datasets[0].data, [
    [6.8, 12],
    [14.7, 20.7],
  ]);
  assert.equal(s.instances[1].updated, true);
  assert.match(s.canvasBarres["aria-label"], /jours_stress_thermique/);
});
test("barres : repli puis retour aux donnees", () => {
  const h = clone();
  h.forEach((x) =>
    Object.assign(valeur(x, "bilan_hydrique_mm"), {
      min: null,
      max: null,
      repere: null,
      nb_modeles: 0,
    }),
  );
  const s = simuler({ barres: true, donnees: h });
  s.changer(3);
  assert.equal(s.instances[1].destroyed, true);
  assert.equal(s.repliBarres.hidden, false);
  s.changer(0);
  assert.equal(s.instances.length, 4);
  assert.equal(s.repliBarres.hidden, true);
  const sans = simuler({ barres: true, chart: false });
  assert.equal(sans.canvasBarres.hidden, true);
});
console.log(`evolution-incertitude.js : ${total} scenarios OK`);
