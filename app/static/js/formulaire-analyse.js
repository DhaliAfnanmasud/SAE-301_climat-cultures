/* Animations pour les indicateurs de chargement du formulaire « Analyser une commune » :
 *
 * Avec plusieurs modèles climatiques, l'analyse peut durer plusieurs secondes.
 * Pendant ce temps le navigateur reste sur le formulaire : sans retour visuel, on croit que rien ne se passe et on clique plusieurs fois.
 *
 * - Le bouton affiche une roue et « Analyse en cours… ».
 * - Une zone cachée (role="status") l'annonce aux lecteurs d'écran.
 * - Un second envoi est bloqué. On utilise aria-disabled et non disabled :
 *   le bouton garde le focus clavier.
 */
(function () {
  "use strict";

  var formulaire = document.querySelector("[data-formulaire-analyse]");
  if (!formulaire) {
    return;
  }

  var bouton = formulaire.querySelector("[data-bouton-analyse]");
  var spinner = bouton.querySelector("[data-spinner]");
  var libelle = bouton.querySelector("[data-libelle]");
  var etat = document.getElementById("etat-analyse");
  var attente = document.querySelector("[data-attente]");
  var libelleInitial = libelle.textContent;
  var enCours = false;
  var minuteries = [];

  // Première consultation d'une commune : il faut interroger le service de données météo, ce qui peut être long.
  // On prévient plutôt que de laisser croire à un blocage.
  var MESSAGES_D_ATTENTE = [
    {
      apres: 8000,
      texte:
        "L'analyse est un peu longue : c'est sans doute la première consultation de cette commune. Merci de patienter.",
    },
    {
      apres: 25000,
      texte:
        "Le service de données météo répond lentement. Vous pouvez attendre encore un peu, ou réessayer dans un instant.",
    },
  ];

  // Le texte est annoncé aux lecteurs d'écran (zone « etat »), et affiché aux autres (paragraphe « attente », masqué pour les lecteurs d'écran afin de ne pas lire deux fois la même phrase).
  function annoncer(texte) {
    etat.textContent = texte;
    if (attente) {
      attente.textContent = texte;
      attente.hidden = false;
    }
  }

  function arreterLesMinuteries() {
    minuteries.forEach(function (minuterie) {
      clearTimeout(minuterie);
    });
    minuteries = [];
  }

  function reinitialiser() {
    enCours = false;
    bouton.removeAttribute("aria-disabled");
    bouton.classList.remove("disabled");
    spinner.classList.add("d-none");
    libelle.textContent = libelleInitial;
    formulaire.removeAttribute("aria-busy");
    etat.textContent = "";
    arreterLesMinuteries();
    if (attente) {
      attente.textContent = "";
      attente.hidden = true;
    }
  }

  // L'évènement « submit » n'a lieu que si les champs obligatoires sont remplis.
  formulaire.addEventListener("submit", function (evenement) {
    if (enCours) {
      evenement.preventDefault();
      return;
    }
    enCours = true;
    formulaire.setAttribute("aria-busy", "true");
    bouton.setAttribute("aria-disabled", "true");
    bouton.classList.add("disabled");
    spinner.classList.remove("d-none");
    libelle.textContent = "Analyse en cours…";
    etat.textContent = "Analyse en cours. Cela peut prendre quelques secondes.";
    MESSAGES_D_ATTENTE.forEach(function (message) {
      minuteries.push(
        setTimeout(function () {
          annoncer(message.texte);
        }, message.apres),
      );
    });
  });

  // Bouton « Précédent » : le navigateur peut restaurer la page telle qu'on l'a quittée, avec le bouton encore bloqué.
  window.addEventListener("pageshow", function (evenement) {
    if (evenement.persisted) {
      reinitialiser();
    }
  });
})();
