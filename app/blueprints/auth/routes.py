# Import des modules nécessaires -----------------------------------------------------------------------------
import json
from flask import current_app, flash, redirect, render_template, request, session, url_for, Response
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

# Import des routes et des blueprints -----------------------------------------------------------------------------
from app.blueprints.auth import auth_bp
from app.blueprints.auth.validation import est_destination_sure, valider_inscription
from app.extensions import db
from app.models import Utilisateur
from app.services.export_donnees import exporter_donnees

# Même message d'ereur pour un e-mail inconnu ou un mauvais mot de passe. On ne révèle pas quelles adresses ont un compte.
MESSAGE_CONNEXION_ECHEC = "E-mail ou mot de passe incorrect."
MESSAGE_EMAIL_INDISPONIBLE = "Impossible de créer un compte avec cette adresse e-mail."

# Hash d'un mot de passe bidon, vérifié quand l'e-mail est inconnu
# La réponse prend le même temps que pour un vrai compte
HASH_FACTICE = generate_password_hash("mot-de-passe-factice")


@auth_bp.route("/inscription", methods=["GET", "POST"])
def inscription():
    if current_user.is_authenticated:
        return redirect(url_for("analyse.tableau_de_bord"))

    email = ""
    if request.method == "POST":
        email = Utilisateur.normaliser_email(request.form.get("email"))
        mot_de_passe = request.form.get("mot_de_passe", "")
        consentement = request.form.get("consentement") == "on"

        erreurs = valider_inscription(email, mot_de_passe, consentement)

        if not erreurs:
            deja_pris = db.session.execute(
                db.select(Utilisateur.id_utilisateur).filter_by(email=email)
            ).first()
            if deja_pris:
                erreurs.append(MESSAGE_EMAIL_INDISPONIBLE)
            else:
                utilisateur = Utilisateur(email=email)
                utilisateur.definir_mot_de_passe(mot_de_passe)
                utilisateur.donner_consentement()
                db.session.add(utilisateur)
                try:
                    db.session.commit()
                except IntegrityError:
                    # Deux inscriptions simultanées avec le même e-mail : la BDD refuse la seconde.
                    db.session.rollback()
                    erreurs.append(MESSAGE_EMAIL_INDISPONIBLE)
                else:
                    flash("Votre compte a été créé. Vous pouvez maintenant vous connecter.", "success")
                    return redirect(url_for("auth.connexion"))

        for erreur in erreurs:
            flash(erreur, "danger")

    # Le mot de passe n'est jamais renvoyé dans la page mais l'e-mail oui, pour éviter de le retaper.
    return render_template("auth/inscription.html", email=email)


@auth_bp.route("/connexion", methods=["GET", "POST"])
def connexion():
    if current_user.is_authenticated:
        return redirect(url_for("analyse.tableau_de_bord"))

    if request.method == "POST":
        email = Utilisateur.normaliser_email(request.form.get("email"))
        mot_de_passe = request.form.get("mot_de_passe", "")
        se_souvenir = request.form.get("souvenir") == "on"

        utilisateur = db.session.execute(
            db.select(Utilisateur).filter_by(email=email)
        ).scalar_one_or_none()

        if utilisateur is not None:
            valide = utilisateur.verifier_mot_de_passe(mot_de_passe)
        else:
            check_password_hash(HASH_FACTICE, mot_de_passe)  # voir HASH_FACTICE
            valide = False

        if valide:
            # On repart d'une session vide : l'ancien id_session anonyme est abandonné, un nouveau sera créé.
            session.clear()
            login_user(utilisateur, remember=se_souvenir)
            flash("Vous êtes connecté.", "success")

            cible = request.args.get("next")
            if est_destination_sure(cible):
                return redirect(cible)
            return redirect(url_for("analyse.tableau_de_bord"))

        flash(MESSAGE_CONNEXION_ECHEC, "danger")

    return render_template("auth/connexion.html")


@auth_bp.route("/deconnexion", methods=["POST"])
@login_required
def deconnexion():
    # POST uniquement (avec jeton CSRF) : une simple image ou un lien piégé ne peut pas déconnecter quelqu'un.
    session.clear()  # le prochain visiteur de ce navigateur aura un nouvel id_session
    logout_user()
    flash("Vous êtes déconnecté.", "success")
    return redirect(url_for("main.home"))


@auth_bp.route("/mon-compte")
@login_required
def mon_compte():
    return render_template("auth/mon_compte.html")


@auth_bp.route("/supprimer", methods=["GET", "POST"])
@login_required
def supprimer_compte():
    """Droit à l'effacement : suppression définitive du compte de l'utilisateur connecté.

    GET affiche la page de confirmation et POST supprime le compte seulement si le mot de passe est correct et si la case de confirmation est cochée.
    """
    if request.method == "POST":
        mot_de_passe = request.form.get("mot_de_passe", "")
        confirme = request.form.get("confirmation") == "on"

        if not confirme:
            flash("Cochez la case pour confirmer la suppression définitive de votre compte.", "danger")
        elif not current_user.verifier_mot_de_passe(mot_de_passe):
            flash("Mot de passe incorrect : votre compte n'a pas été supprimé.", "danger")
        else:
            utilisateur = current_user._get_current_object()
            try:
                db.session.delete(utilisateur)
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                current_app.logger.exception("Suppression de compte impossible")
                flash(
                    "La suppression a échoué : votre compte n'a pas été supprimé. "
                    "Réessayez plus tard ou contactez-nous.",
                    "danger",
                )
            else:
                # Même ordre que la déconnexion : on vide la session, puis logout_user()
                # supprime aussi le cookie « se souvenir de moi ».
                session.clear()
                logout_user()
                flash(
                    "Votre compte a été supprimé. Votre adresse e-mail, votre mot de passe "
                    "et votre consentement ont été effacés.",
                    "success",
                )
                return redirect(url_for("main.home"))

    return render_template("auth/supprimer_compte.html")


@auth_bp.route("/exporter-mes-donnees")
@login_required
def exporter_mes_donnees():
    """Droit d'accès : télécharge au format JSON les données gardées sur le compte connecté."""
    utilisateur = db.session.get(Utilisateur, current_user.id_utilisateur)
    if utilisateur is None:
        logout_user()
        session.clear()
        return redirect(url_for("main.home"))

    contenu = json.dumps(exporter_donnees(utilisateur), ensure_ascii=False, indent=2)
    reponse = Response(contenu, mimetype="application/json")
    reponse.headers["Content-Disposition"] = 'attachment; filename="mes-donnees-climat-cultures.json"'
    reponse.headers["Cache-Control"] = "no-store"  # les données personnelles ne sont jamais gardées dans un cache
    reponse.headers["X-Content-Type-Options"] = "nosniff"
    return reponse