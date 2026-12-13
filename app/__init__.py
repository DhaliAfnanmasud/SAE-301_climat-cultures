from flask import Flask, render_template
from app.config import DevConfig
from app.extensions import db, csrf, login_manager
from flask_wtf.csrf import CSRFError

def create_app(config_class=DevConfig):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.config.from_object(config_class)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    @app.template_filter("nombre_fr")
    def nombre_fr(valeur):
        return f"{float(valeur):,.1f}".replace(",", "\u202f").replace(".", ",")

    # Enregistrements des blueprints
    from app.blueprints.main import main_bp
    app.register_blueprint(main_bp)

    from app.blueprints.auth import auth_bp
    app.register_blueprint(auth_bp)
    
    from app.blueprints.analyse import analyse_bp
    app.register_blueprint(analyse_bp)

    @app.errorhandler(404)
    def page_introuvable(erreur):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def erreur_serveur(erreur):
        return render_template('errors/500.html'), 500

    @app.errorhandler(CSRFError)
    def jeton_csrf_invalide(erreur):
        return render_template('errors/400.html'), 400

    return app