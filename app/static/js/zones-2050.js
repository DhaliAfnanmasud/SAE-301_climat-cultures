(() => {
  "use strict";

  const source = document.getElementById("donnees-zones-2050");
  const selecteur = document.getElementById("selecteur-culture");
  const annonce = document.getElementById("annonce-zones-2050");

  if (!source || !selecteur || !annonce) return;

  const cultures = JSON.parse(source.textContent);

  function actualiser() {
    const culture = selecteur.value;
    const donnees = cultures[culture];

    if (!donnees) return;

    for (const [categorie, nombre] of Object.entries(donnees.compteurs)) {
      const compteur = document.getElementById(`compteur-${categorie}`);

      if (compteur) {
        compteur.textContent = nombre;
      }
    }

    annonce.textContent = `${culture} : ${donnees.communes.length} communes étudiées.`;
  }

  selecteur.addEventListener("change", actualiser);

  actualiser();
})();
