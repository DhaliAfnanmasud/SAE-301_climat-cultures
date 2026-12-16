import os

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.blueprints.analyse import analyse_bp
from app.extensions import db
from app.models import DimCommune, DimCulture, DimTemps
from app.services.apercu import agreger_par_mois
from app.services.calcul_indicateurs import (
    INDICATEURS_FOURCHETTE, calculer_fourchette, calculer_indicateurs, ecrire_fact,
)
from app.services.payload import construire_payload
from app.services.references import lire_commune, lire_culture, lire_horizon, lire_horizons, lire_modele
from app.services.session_id import obtenir_id_session
from app.services.indicateurs import lire_indicateurs
from app.services.openmeteo_client import lire_series_cache, recuperer_climat, transformer_reponse
from app.services.seuils import seuils_culture

# Modèles comparés : 1 = MRI (repère, en premier), 2 = CMCC.
MODELES_COMPARES = [1, 2]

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


def _resultat_modele(commune, culture, horizon, refs, modele_ref, id_session, id_utilisateur):
    """Indicateurs et séries d'UN modèle : relus en base si possible, sinon calculés.
    """
    commune_ref, culture_ref, horizon_ref = refs["commune"], refs["culture"], refs["horizon"]
    identifiants = {
        "id_commune": commune_ref["id_commune"],
        "id_culture": culture_ref["id_culture"],
        "id_temps": horizon_ref["id_temps"],
        "id_modele": modele_ref["id_modele"],
    }

    # Cas 1 : résultat déjà calculé dans Fact_Indicateur.
    indicateurs = lire_indicateurs(**identifiants)
    if indicateurs is not None:
        # La ligne relue n'a ni les identifiants ni la saison 
        indicateurs.update(identifiants)
        # Fact_Indicateur renvoie des DECIMAL : on les remet en float, comme un résultat calculé (sinon ils deviennent du texte dans le JSON des graphiques).
        for cle in INDICATEURS_FOURCHETTE:
            if indicateurs.get(cle) is not None:
                indicateurs[cle] = float(indicateurs[cle])
        indicateurs["mois_debut"] = culture_ref["mois_debut"]
        indicateurs["mois_fin"] = culture_ref["mois_fin"]
        try:
            series = lire_series_cache(
                commune_ref["latitude"],
                commune_ref["longitude"],
                modele_ref["code_api"],
                horizon_ref["date_debut"],
                horizon_ref["date_fin"],
            )
        except Exception:
            current_app.logger.exception("Lecture du cache climatique impossible")
            series = None
        return {"indicateurs": indicateurs, "series": series, "reutilise": True}

    # Cas 2 : séries (cache ou Open-Meteo), calcul par DATA, enregistrement.
    payload = construire_payload(
        commune, culture, horizon, modele_ref["id_modele"],
        id_session,
        id_utilisateur=id_utilisateur,
    )
    indicateurs = calculer_indicateurs(payload)
    _enregistrer_resultat(indicateurs)
    return {"indicateurs": indicateurs, "series": payload["series"], "reutilise": False}

def _comparer_modeles(commune, culture, refs, id_session, id_utilisateur):
    """Compare les modèles de MODELES_COMPARES pour UN horizon (celui de refs).
    Un modèle qui échoue est noté dans modeles_en_echec sans bloquer les autres.
    """
    resultats, modeles_en_echec, erreurs = [], [], []
    for id_modele in MODELES_COMPARES:
        modele_ref = lire_modele(id_modele)
        if modele_ref is None:
            current_app.logger.error("Modèle %s absent de Dim_Modele", id_modele)
            modeles_en_echec.append(f"Modèle n° {id_modele}")
            continue
        try:
            resultat = _resultat_modele(
                commune, culture, refs["horizon"]["id_temps"], refs,
                modele_ref, id_session, id_utilisateur,
            )
        except Exception as erreur:
            current_app.logger.exception("Modèle %s indisponible", modele_ref["code_api"])
            modeles_en_echec.append(modele_ref["nom"])
            erreurs.append(erreur)
            continue
        resultat["modele"] = modele_ref
        resultats.append(resultat)

    fourchette = None
    if resultats:
        fourchette = calculer_fourchette(
            [r["indicateurs"] for r in resultats],
            id_modele_repere=MODELES_COMPARES[0],
        )
    return {"resultats": resultats, "modeles_en_echec": modeles_en_echec, "erreurs": erreurs, "fourchette": fourchette}

def _message_echec(erreurs):
    """Message de la page d'erreur quand aucun modèle n'a répondu."""
    erreur = erreurs[0] if erreurs else None
    if isinstance(erreur, RuntimeError):
        return str(erreur)  # Open-Meteo indisponible, trop lent ou quota dépassé
    if isinstance(erreur, ValueError):
        return ("Les données climatiques sont insuffisantes pour calculer "
                "les indicateurs de cette commune.")
    return "Une erreur inattendue est survenue. Veuillez réessayer."

def _par_modele(comparaison):
    """Valeurs et verdict de chaque modèle qui a répondu"""
    par_modele = []
    for r in comparaison["resultats"]:
        modele, indicateurs = r["modele"], r["indicateurs"]
        libelle_verdict, classe_verdict = VERDICTS_AFFICHAGE.get(
            indicateurs["id_verdict"], ("Indéterminé", "secondary")
        )
        par_modele.append({
            "id_modele": modele["id_modele"],
            "code_api": modele["code_api"],
            "nom": modele["nom"],
            "est_repere": modele["id_modele"] == MODELES_COMPARES[0],
            "jours_gel": indicateurs.get("jours_gel"),
            "gdd": indicateurs.get("gdd"),
            "jours_stress_thermique": indicateurs.get("jours_stress_thermique"),
            "bilan_hydrique_mm": indicateurs.get("bilan_hydrique_mm"),
            "id_verdict": indicateurs["id_verdict"],
            "libelle_verdict": libelle_verdict,
            "classe_verdict": classe_verdict,
        })
    return par_modele

@analyse_bp.route("/resultat")
def resultat():
    """Page de résultat : indicateurs de chaque modèle climatique, fourchette
    et graphique des séries, pour la commune, la culture et l'horizon choisis.

    Tous les horizons sont calculés (courbes d'évolution) ; la page détaille
    l'horizon choisi. Exemple : /analyse/resultat?commune=13&culture=1&horizon=2
    """
    commune = request.args.get("commune")
    culture = request.args.get("culture")
    horizon = request.args.get("horizon")

    if not commune or not culture or not horizon:
        flash("Veuillez choisir une commune, une culture et un horizon.", "warning")
        return redirect(url_for("analyse.tableau_de_bord"))

    try:
        # Paramètres de l'URL vérifiés en base avant tout appel à Open-Meteo.
        culture_ref = lire_culture(culture)
        if culture_ref is None:
            raise ValueError("Culture inconnue.")
        commune_ref = lire_commune(commune)
        if commune_ref is None:
            raise ValueError("Commune inconnue.")
        horizon_ref = lire_horizon(horizon)
        if horizon_ref is None:
            raise ValueError("Horizon temporel inconnu.")

        id_session = obtenir_id_session()
        id_utilisateur = _id_utilisateur_connecte()

        # Une comparaison des modèles par horizon, l'horizon choisi compris.
        comparaisons = []
        for horizon_h in lire_horizons():
            refs = {"commune": commune_ref, "culture": culture_ref, "horizon": horizon_h}
            comparaison = _comparer_modeles(commune, culture, refs, id_session, id_utilisateur)
            comparaison["horizon"] = horizon_h
            comparaisons.append(comparaison)

    except ValueError as erreur:
        flash(str(erreur), "danger")
        return redirect(url_for("analyse.tableau_de_bord"))
    except Exception:
        current_app.logger.exception("Erreur inattendue sur /analyse/resultat")
        return _page_erreur("Une erreur inattendue est survenue. Veuillez réessayer.")

    choisie = next(
        (c for c in comparaisons if c["horizon"]["id_temps"] == horizon_ref["id_temps"]),
        None,
    )
    if choisie is None or not choisie["resultats"]:
        return _page_erreur(_message_echec(choisie["erreurs"] if choisie else []))

     # Modèle principal : le repère s'il a répondu, sinon le premier disponible.
    principal = choisie["resultats"][0]
    indicateurs = principal["indicateurs"]
    series = principal["series"]
    if series is None:
        try:
            series = transformer_reponse(recuperer_climat(
                commune_ref["latitude"],
                commune_ref["longitude"],
                principal["modele"]["code_api"],
                choisie["horizon"]["date_debut"],
                choisie["horizon"]["date_fin"],
            ))
        except Exception:
            current_app.logger.exception("Séries climatiques indisponibles pour le graphique")
            series = None
    libelle_verdict, classe_verdict = VERDICTS_AFFICHAGE.get(
        indicateurs["id_verdict"], ("Indéterminé", "secondary")
    )

    # Une entrée par horizon, pour les courbes d'évolution de DEV B.
    par_horizon = [
        {
            "id_temps": c["horizon"]["id_temps"],
            "libelle": c["horizon"]["libelle"],
            "est_selectionne": c is choisie,
            "fourchette": c["fourchette"],
            "par_modele": _par_modele(c),
            "modeles_en_echec": c["modeles_en_echec"],
        }
        for c in comparaisons
    ]

    return render_template(
        "analyse/resultat.html",
        erreur=None,
        indicateurs=indicateurs,
        libelle_verdict=libelle_verdict,
        classe_verdict=classe_verdict,
        nom_commune=commune_ref["nom"],
        nom_culture=culture_ref["nom"],
        seuils=seuils_culture(culture_ref["id_culture"]),
        libelle_horizon=horizon_ref["libelle"],
        resultat_reutilise=all(r["reutilise"] for r in choisie["resultats"]),
        nb_jours=len(series) if series else None,
        donnees=agreger_par_mois(series) if series else None,
        # Comparaison des modèles, pour l'horizon choisi.
        fourchette=choisie["fourchette"],
        par_modele=_par_modele(choisie),
        modeles_en_echec=choisie["modeles_en_echec"],
        modele_graphique=principal["modele"]["nom"],
        par_horizon=par_horizon,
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