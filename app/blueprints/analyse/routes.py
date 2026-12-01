import os

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.blueprints.analyse import analyse_bp
from app.extensions import db
from app.models import DimCommune, DimCulture, DimTemps
from app.services.apercu import agreger_par_mois
from app.services.calcul_indicateurs import calculer_indicateurs, ecrire_fact
from app.services.payload import construire_payload
from app.services.references import lire_commune, lire_culture, lire_horizon, lire_modele
from app.services.session_id import obtenir_id_session
from app.services.indicateurs import lire_indicateurs
from app.services.openmeteo_client import lire_series_cache

# Modèle climatique par défaut : le choix du modèle viendra en J4.
MODELE_PAR_DEFAUT = 1

# Affichage du verdict calculé par DATA : id_verdict -> (libellé, couleur Bootstrap).
VERDICTS_AFFICHAGE = {
    1: ("Viable", "success"),
    2: ("Menacée", "warning"),
    3: ("Non viable", "danger"),
}


def _id_utilisateur_connecte():
    """Renvoie l'identifiant du compte connecté ou None pour un visiteur anonyme.

    Cet identifiant est transmis à DATA lors d'un nouveau calcul.
    Depuis le contrat v1.7, il ne fait plus partie du grain
    de Fact_Indicateur : les résultats sont partagés entre les visiteurs.
    """
    if current_user.is_authenticated:
        return current_user.id_utilisateur
    return None


def _page_erreur(message):
    """Affiche la page de résultat avec un message d'erreur clair (HTTP 503)
    à la place d'une page 500 : l'utilisateur peut réessayer."""
    return render_template("analyse/resultat.html", erreur=message), 503


def _enregistrer_resultat(resultat):
    """Écrit le résultat dans Fact_Indicateur (fonction ecrire_fact de DATA).

    La table est partagée entre tous les visiteurs (contrat v1.7) : on n'y
    écrit AUCUNE identité. id_session et id_utilisateur sont neutralisés juste avant l'écriture. 
    
    Ainsi la ligne ne contient aucune
    donnée personnelle (minimisation RGPD), et supprimer un compte ne peut
    jamais effacer une ligne utilisée par d'autres visiteurs.
    """
    if os.environ.get("ENREGISTRER_FACT") != "1":
        return
    resultat_partage = {**resultat, "id_session": "", "id_utilisateur": None}
    try:
        connexion = db.engine.raw_connection()
        try:
            ecrire_fact(connexion, resultat_partage)
        finally:
            connexion.close()
    except Exception:
        current_app.logger.exception("Écriture dans Fact_Indicateur impossible")


@analyse_bp.route("/resultat")
def resultat():
    """Page de résultat : aperçu des séries climatiques (graphique) et
    indicateurs calculés par le module de DATA.

    Exemple : /analyse/resultat?commune=13&culture=1&horizon=2
    """
    commune = request.args.get("commune")
    culture = request.args.get("culture")
    horizon = request.args.get("horizon")

    # Vérification des paramètres obligatoires avant de lancer l'analyse.
    # Si un paramètre manque, on retourne au formulaire de sélection.
    if not commune or not culture or not horizon:
        flash("Veuillez choisir une commune, une culture et un horizon.", "warning")
        return redirect(url_for("analyse.tableau_de_bord"))

    try:
        # Vérification des références en base avant toute recherche
        # d'un résultat existant ou tout appel à Open-Meteo.
        # Les paramètres de l'URL peuvent avoir été modifiés.
        culture_ref = lire_culture(culture)
        if culture_ref is None:
            raise ValueError("Culture inconnue.")

        commune_ref = lire_commune(commune)
        if commune_ref is None:
            raise ValueError("Commune inconnue.")

        horizon_ref = lire_horizon(horizon)
        if horizon_ref is None:
            raise ValueError("Horizon temporel inconnu.")

        modele_ref = lire_modele(MODELE_PAR_DEFAUT)
        if modele_ref is None:
            raise ValueError("Modèle climatique inconnu.")

        id_session = obtenir_id_session()
        id_utilisateur = _id_utilisateur_connecte()

        # Recherche d'un résultat partagé entre tous les visiteurs
        indicateurs_existants = lire_indicateurs(
            id_commune=commune_ref["id_commune"],
            id_culture=culture_ref["id_culture"],
            id_temps=horizon_ref["id_temps"],
            id_modele=modele_ref["id_modele"],
        )

        # Si un résultat existe, inutile de rappeler l'API
        # ou de refaire le calcul DATA.
        if indicateurs_existants is not None:
            # La saison est définie dans Dim_Culture,
            # et non dans la table Fact_Indicateur.
            indicateurs_existants["mois_debut"] = culture_ref["mois_debut"]
            indicateurs_existants["mois_fin"] = culture_ref["mois_fin"]
            # Récupération des séries climatiques sans appel à Open-Meteo
            try:
                series_cache = lire_series_cache(
                    commune_ref["latitude"],
                    commune_ref["longitude"],
                    modele_ref["code_api"],
                    horizon_ref["date_debut"],
                    horizon_ref["date_fin"],
                )
            except Exception:
                current_app.logger.exception("Lecture du cache climatique impossible")
                series_cache = None

            libelle_verdict, classe_verdict = VERDICTS_AFFICHAGE.get(
                indicateurs_existants["id_verdict"],
                ("Indéterminé", "secondary")
            )

            return render_template(
                "analyse/resultat.html",
                erreur=None,
                indicateurs=indicateurs_existants,
                libelle_verdict=libelle_verdict,
                classe_verdict=classe_verdict,
                nom_commune=commune_ref["nom"],
                nom_culture=culture_ref["nom"],
                libelle_horizon=horizon_ref["libelle"],
                resultat_reutilise=True,
                nb_jours=len(series_cache) if series_cache else None,
                donnees=agreger_par_mois(series_cache) if series_cache else None,
            )

        # Construction du payload du contrat (appel Open-Meteo, cache inclus).
        payload = construire_payload(
            commune, culture, horizon, MODELE_PAR_DEFAUT,
            id_session,
            id_utilisateur=id_utilisateur,
        )

        # Noms à afficher dans le rappel du choix.
        nom_commune = lire_commune(payload["id_commune"])["nom"]
        horizon_ref = lire_horizon(payload["id_temps"])
    
    except ValueError as erreur:
        # Entrée invalide (id inconnu ou modifié) : message clair + retour.
        flash(str(erreur), "danger")
        return redirect(url_for("analyse.tableau_de_bord"))
    
    except RuntimeError as erreur:
        # Open-Meteo indisponible, trop lent ou quota dépassé.
        return _page_erreur(str(erreur))
    
    except Exception:
        # Jamais de page 500 pour l'utilisateur (base injoignable, bug...).
        current_app.logger.exception("Erreur inattendue sur /analyse/resultat")
        return _page_erreur("Une erreur inattendue est survenue. Veuillez réessayer.")

    # Calcul des indicateurs par le module de DATA (à partir du payload du contrat).
    try:
        indicateurs = calculer_indicateurs(payload)
    except ValueError as erreur:
        # Le module refuse le payload (ex. aucun jour exploitable).
        current_app.logger.warning("Calcul des indicateurs refusé : %s", erreur)
        return _page_erreur(
            "Les données climatiques sont insuffisantes pour calculer "
            "les indicateurs de cette commune."
        )
    except Exception:
        current_app.logger.exception("Erreur inattendue dans calculer_indicateurs")
        return _page_erreur("Une erreur inattendue est survenue. Veuillez réessayer.")

    _enregistrer_resultat(indicateurs)
    libelle_verdict, classe_verdict = VERDICTS_AFFICHAGE.get(
        indicateurs["id_verdict"], ("Indéterminé", "secondary")
    )

    # Données de la page : rappel du choix, graphique Chart.js et indicateurs.
    return render_template(
        "analyse/resultat.html",
        erreur=None,
        indicateurs=indicateurs,
        libelle_verdict=libelle_verdict,
        classe_verdict=classe_verdict,
        nom_commune=nom_commune,
        nom_culture=culture_ref["nom"],
        libelle_horizon=horizon_ref["libelle"],
        nb_jours=len(payload["series"]),
        donnees=agreger_par_mois(payload["series"]),
    )


@analyse_bp.route("/", methods=["GET", "POST"])
def tableau_de_bord():
    communes = DimCommune.query.order_by(DimCommune.nom_commune).all()
    cultures = DimCulture.query.order_by(DimCulture.nom_culture).all()
    horizons = DimTemps.query.order_by(DimTemps.id_temps).all()

    if request.method == "POST":
        commune = request.form.get("commune")
        culture = request.form.get("culture")
        horizon = request.form.get("horizon")

        # Vérifie que les trois champs sont présents
        if not commune or not culture or not horizon:
            flash("Tous les champs sont obligatoires.", "danger")
            return redirect(url_for("analyse.tableau_de_bord"))

        # Vérifie que les valeurs reçues sont bien des entiers
        try:
            id_commune = int(commune)
            id_culture = int(culture)
            id_temps = int(horizon)
        except ValueError:
            flash("Les paramètres envoyés sont invalides.", "danger")
            return redirect(url_for("analyse.tableau_de_bord"))

        # Vérifie que les identifiants existent réellement dans la BDD
        commune_bdd = db.session.get(DimCommune, id_commune)
        culture_bdd = db.session.get(DimCulture, id_culture)
        temps_bdd = db.session.get(DimTemps, id_temps)

        if commune_bdd is None:
            flash("Commune inconnue.", "danger")
            return redirect(url_for("analyse.tableau_de_bord"))

        if culture_bdd is None:
            flash("Culture inconnue.", "danger")
            return redirect(url_for("analyse.tableau_de_bord"))

        if temps_bdd is None:
            flash("Horizon temporel inconnu.", "danger")
            return redirect(url_for("analyse.tableau_de_bord"))

        # Les identifiants sont valides : redirection vers la page de résultat.
        return redirect(
            url_for(
                "analyse.resultat",
                commune=id_commune,
                culture=id_culture,
                horizon=id_temps,
            )
        )

    return render_template(
        "analyse/tableau_de_bord.html",
        communes=communes,
        cultures=cultures,
        horizons=horizons,
    )