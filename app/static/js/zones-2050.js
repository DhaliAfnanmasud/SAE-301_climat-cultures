(() => {
  "use strict";

  const source = document.getElementById("donnees-zones-2050");
  const selecteur = document.getElementById("selecteur-culture");
  const annonce = document.getElementById("annonce-zones-2050");

  if (!source || !selecteur || !annonce) return;

  const cultures = JSON.parse(source.textContent);

  const sourceCategories = document.getElementById("categories-zones-2050");
  const marqueurs = document.getElementById("marqueurs-zones-2050");
  const selecteurCommune = document.getElementById("selecteur-commune-zones");
  const categories = sourceCategories ? JSON.parse(sourceCategories.textContent) : {};
  const verdicts = {
    viable: "Viable",
    menacee: "Menacée",
    non_viable: "Non viable"
  };
  const nomsModeles = {
    MRI_AGCM3_2_S: "MRI (repère)",
    CMCC_CM2_VHR4: "CMCC"
  };

  // Placement des noms pour les 16 communes étudiées.
  const positionsEtiquettes = {
    "Clermont-Ferrand": "gauche",
    Lille: "haut",
    Montpellier: "bas",
    Nancy: "haut",
    "Orléans": "bas",
    Paris: "gauche",
    Reims: "haut",
    Strasbourg: "bas",
    Toulouse: "gauche"
  };

  function categorieDe(ligne) {
    return Object.hasOwn(categories, ligne.evolution_globale)
      ? ligne.evolution_globale : "donnees_insuffisantes";
  }

  function position(ligne) {
    if (!Number.isFinite(ligne.lat) || !Number.isFinite(ligne.lon)) return null;
    const x = (ligne.lon + 5.6) * 38;
    const y = (51.8 - ligne.lat) * 55;
    if (x < 0 || x > 600 || y < 0 || y > 610) return null;
    return { x: x / 600 * 100, y: y / 610 * 100 };
  }

  function afficherCommune(lignes, index, annoncer = false) {
    const ligne = lignes[index];
    if (!ligne) return;
    const cle = categorieDe(ligne);
    const categorie = categories[cle];

    selecteurCommune.value = String(index);
    for (const bouton of marqueurs.querySelectorAll("button")) {
      bouton.setAttribute("aria-pressed", String(bouton.dataset.index === String(index)));
    }

    document.getElementById("nom-zone-2050").textContent = ligne.commune;
    document.getElementById("evolution-zone-2050").textContent =
      `${categorie.symbole} ${categorie.libelle}`;
    document.getElementById("accord-zone-2050").textContent =
      ligne.accord_modeles === true ? "Accord sur le sens de l'évolution." :
      ligne.accord_modeles === false ? "Les modèles divergent sur le sens de l'évolution." :
      "Accord impossible à établir.";

    const liste = document.getElementById("modeles-zone-2050");
    liste.replaceChildren();
    for (const modele of ligne.modeles || []) {
      const item = document.createElement("li");
      item.className = "mb-2";
      const nom = nomsModeles[modele.modele] || modele.modele;
      const ref = verdicts[modele.verdict_reference] || "Non disponible";
      const futur = verdicts[modele.verdict_2050] || "Non disponible";
      item.textContent = `${nom} : ${ref} (2015–2025) → ${futur} (2040–2050)`;
      liste.append(item);
    }
    if (!liste.children.length) {
      const item = document.createElement("li");
      item.textContent = "Aucun modèle comparable.";
      liste.append(item);
    }
    document.getElementById("qualite-zone-2050").textContent =
      ligne.qualite?.raison || "";
    const detailFourchettes = document.getElementById("fourchettes-zone-2050");
    const panneau = Array.from(document.querySelectorAll("[data-tableau-culture]"))
      .find(p => p.dataset.tableauCulture === selecteur.value);
    const tableau = panneau?.querySelector(`[data-index-zone="${index}"] .table-fourchettes-zone`);
    if (detailFourchettes) {
      detailFourchettes.replaceChildren();
      if (tableau) detailFourchettes.append(tableau.cloneNode(true));
    }
    if (annoncer) {
      document.getElementById("annonce-commune-zones").textContent =
        `${ligne.commune} : ${categorie.libelle}. Détail mis à jour.`;
    }
  }

  function actualiserCarte(lignes) {
    if (!marqueurs || !selecteurCommune || !sourceCategories) return;
    marqueurs.replaceChildren();
    selecteurCommune.replaceChildren();
    lignes.forEach((ligne, index) => {
      const option = document.createElement("option");
      option.value = String(index);
      option.textContent = ligne.commune;
      selecteurCommune.append(option);

      const p = position(ligne);
      if (!p) return;
      const cle = categorieDe(ligne);
      const categorie = categories[cle];
      const bouton = document.createElement("button");
      bouton.type = "button";
      bouton.className = `marqueur-zone symbole-zone zone-${cle}`;
      bouton.style.left = `${p.x}%`;
      bouton.style.top = `${p.y}%`;
      bouton.dataset.index = String(index);
      bouton.textContent = categorie.symbole;
      const etiquette = document.createElement("span");
      etiquette.className = `etiquette-zone ${positionsEtiquettes[ligne.commune] || "droite"}`;
      etiquette.textContent = ligne.commune;
      etiquette.setAttribute("aria-hidden", "true");
      bouton.append(etiquette);
      bouton.title = `${ligne.commune} : ${categorie.libelle}`;
      bouton.setAttribute("aria-label", bouton.title);
      bouton.setAttribute("aria-pressed", "false");
      bouton.addEventListener("click", () => afficherCommune(lignes, index, true));
      marqueurs.append(bouton);
    });
    selecteurCommune.onchange = () => afficherCommune(lignes, Number(selecteurCommune.value), true);
    if (lignes.length) afficherCommune(lignes, 0);
  }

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
    actualiserCarte(donnees.communes);
    for (const panneau of document.querySelectorAll("[data-tableau-culture]")) {
      panneau.hidden = panneau.dataset.tableauCulture !== culture;
    }
  }

  selecteur.addEventListener("change", actualiser);

  actualiser();
  document.getElementById("interface-zones-2050").hidden = false;
})();
