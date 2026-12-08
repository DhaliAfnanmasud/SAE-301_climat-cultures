// Test de chart-defaults.js avec les mouvements réduit). 
// Lancement : node tests/js/chart-defaults.test.js
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const code = fs.readFileSync(
  path.join(__dirname, "..", "..", "app", "static", "js", "chart-defaults.js"),
  "utf8",
);

function lancer({
  reduit = false,
  avecChart = true,
  avecMatchMedia = true,
} = {}) {
  const Chart = { defaults: { font: {} }, instances: {} };
  const window = avecMatchMedia
    ? {
        matchMedia: (requete) => ({
          matches: reduit && requete.includes("prefers-reduced-motion"),
        }),
      }
    : {};
  const document = { body: {}, fonts: { load: () => Promise.resolve() } };
  vm.runInNewContext(code, {
    Chart: avecChart ? Chart : undefined,
    window,
    document,
    getComputedStyle: () => ({ fontFamily: "Inter" }),
  });
  return Chart;
}

// Mouvement réduit demandé : plus d'animation dans aucun graphique
assert.strictEqual(lancer({ reduit: true }).defaults.animation, false);

// Pas de demande particulière : les animations ne sont pas touchées
assert.strictEqual(lancer({ reduit: false }).defaults.animation, undefined);

// La police est toujours réglée
assert.strictEqual(lancer().defaults.font.family, "Inter");

// Navigateur sans matchMedia : aucune erreur
assert.doesNotThrow(() => lancer({ avecMatchMedia: false }));

// Chart.js non chargé : le script s'arrête sans erreur
assert.doesNotThrow(() => lancer({ avecChart: false }));

console.log("chart-defaults.js : 5 scénarios OK");
