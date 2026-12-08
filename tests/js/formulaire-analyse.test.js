// Test du comportement de formulaire-analyse.js avec un faux DOM (aucune dépendance).
// Lancement : node tests/js/formulaire-analyse.test.js
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const code = fs.readFileSync(path.join(__dirname, "..", "..", "app", "static", "js", "formulaire-analyse.js"), "utf8");

function element(extra = {}) {
  const classes = new Set(extra.classes || []);
  const attributs = {};
  const ecouteurs = {};
  return Object.assign({
    textContent: extra.texte || "",
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c) },
    setAttribute: (n, v) => { attributs[n] = String(v); },
    removeAttribute: (n) => { delete attributs[n]; },
    getAttribute: (n) => (n in attributs ? attributs[n] : null),
    addEventListener: (type, f) => { ecouteurs[type] = f; },
    declencher: (type, evenement) => ecouteurs[type](evenement),
  }, extra.proprietes || {});
}

// Fausses minuteries : rien n'attend vraiment, les tests déclenchent les rappels eux-mêmes.
function minuteries() {
  const planifiees = [];
  return {
    planifiees,
    setTimeout: (rappel, delai) => { planifiees.push({ rappel, delai, annulee: false }); return planifiees.length - 1; },
    clearTimeout: (id) => { if (planifiees[id]) planifiees[id].annulee = true; },
  };
}

function monter() {
  const spinner = element({ classes: ["d-none"] });
  const libelle = element({ texte: "Analyser" });
  const bouton = element();
  bouton.querySelector = (sel) => (sel === "[data-spinner]" ? spinner : libelle);
  const formulaire = element();
  formulaire.querySelector = () => bouton;
  const etat = element();
  const attente = element({ proprietes: { hidden: true } });
  const ecouteursFenetre = {};
  const faux = minuteries();
  const document = {
    querySelector: (sel) => (sel === "[data-attente]" ? attente : formulaire),
    getElementById: (id) => (id === "etat-analyse" ? etat : null),
  };
  const window = { addEventListener: (type, f) => { ecouteursFenetre[type] = f; } };
  vm.runInNewContext(code, { document, window, setTimeout: faux.setTimeout, clearTimeout: faux.clearTimeout });
  return { formulaire, bouton, spinner, libelle, etat, attente, fenetre: ecouteursFenetre, faux };
}

function envoi() {
  return { bloque: false, preventDefault() { this.bloque = true; } };
}

// 1. Un envoi affiche le chargement et l'annonce
{
  const { formulaire, bouton, spinner, libelle, etat } = monter();
  const e = envoi();
  formulaire.declencher("submit", e);
  assert.strictEqual(e.bloque, false, "le premier envoi doit partir");
  assert.strictEqual(bouton.getAttribute("aria-disabled"), "true");
  assert.strictEqual(bouton.classList.contains("disabled"), true);
  assert.strictEqual(spinner.classList.contains("d-none"), false, "la roue doit apparaître");
  assert.strictEqual(libelle.textContent, "Analyse en cours…");
  assert.ok(etat.textContent.includes("Analyse en cours"), "annonce pour les lecteurs d'écran");
  assert.strictEqual(formulaire.getAttribute("aria-busy"), "true");
}

// 2. Un second envoi pendant le chargement est bloqué
{
  const { formulaire } = monter();
  formulaire.declencher("submit", envoi());
  const e = envoi();
  formulaire.declencher("submit", e);
  assert.strictEqual(e.bloque, true, "le double envoi doit être bloqué");
}

// 3. Retour arrière (page restaurée) : tout est réinitialisé, un nouvel envoi est possible
{
  const { formulaire, bouton, spinner, libelle, etat, fenetre } = monter();
  formulaire.declencher("submit", envoi());
  fenetre.pageshow({ persisted: true });
  assert.strictEqual(bouton.getAttribute("aria-disabled"), null);
  assert.strictEqual(bouton.classList.contains("disabled"), false);
  assert.strictEqual(spinner.classList.contains("d-none"), true);
  assert.strictEqual(libelle.textContent, "Analyser");
  assert.strictEqual(etat.textContent, "");
  assert.strictEqual(formulaire.getAttribute("aria-busy"), null);
  const e = envoi();
  formulaire.declencher("submit", e);
  assert.strictEqual(e.bloque, false, "après le retour, l'envoi doit de nouveau partir");
}

// 4. Un affichage normal de la page (pas une restauration) ne réinitialise rien
{
  const { formulaire, bouton, fenetre } = monter();
  formulaire.declencher("submit", envoi());
  fenetre.pageshow({ persisted: false });
  assert.strictEqual(bouton.getAttribute("aria-disabled"), "true");
}

// 5. Sur une page sans ce formulaire, le script ne plante pas
{
  const document = { querySelector: () => null, getElementById: () => null };
  vm.runInNewContext(code, { document, window: { addEventListener() {} }, setTimeout() {}, clearTimeout() {} });
}

// 6. Analyse longue : deux messages d'attente, annoncés ET affichés, au bout de 8 s puis de 25 s
{
  const { formulaire, etat, attente, faux } = monter();
  assert.strictEqual(faux.planifiees.length, 0, "rien n'est planifié avant l'envoi");
  formulaire.declencher("submit", envoi());
  assert.deepStrictEqual(faux.planifiees.map((p) => p.delai), [8000, 25000]);
  assert.strictEqual(attente.hidden, true, "pas de message d'attente tout de suite");

  faux.planifiees[0].rappel();
  assert.ok(etat.textContent.includes("un peu longue"), "annoncé aux lecteurs d'écran");
  assert.strictEqual(attente.textContent, etat.textContent, "même texte affiché à l'écran");
  assert.strictEqual(attente.hidden, false);

  faux.planifiees[1].rappel();
  assert.ok(etat.textContent.includes("répond lentement"));
  assert.strictEqual(attente.textContent, etat.textContent);
}

// 7. Retour arrière : les messages d'attente prévus sont annulés et le message affiché disparaît
{
  const { formulaire, etat, attente, fenetre, faux } = monter();
  formulaire.declencher("submit", envoi());
  faux.planifiees[0].rappel();
  fenetre.pageshow({ persisted: true });
  assert.strictEqual(faux.planifiees.every((p) => p.annulee), true, "les minuteries doivent être annulées");
  assert.strictEqual(attente.hidden, true);
  assert.strictEqual(attente.textContent, "");
  assert.strictEqual(etat.textContent, "");
}

console.log("formulaire-analyse.js : 7 scénarios OK");