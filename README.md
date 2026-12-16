# Climat & Cultures

Application web réalisée par l'équipe 1 dans le cadre de la SAÉ 3.01 du BUT Informatique, à l'IUT de Créteil-Vitry : BOUSSAIDI Malik, DHALI Afnanmasud, EL AIDOUS Amine, ELGHOMARI--JABEUR Alaeddine et LIN Romaric (3 DEV, 2 DATA).

Elle montre comment le changement climatique pourrait modifier, d'ici 2050, les cultures possibles dans plusieurs communes françaises. L'utilisateur choisit une commune, une culture (maïs grain, tournesol, colza ou pomme de terre) et un horizon (période de référence 2015-2025 ou projection 2040-2050). L'application affiche alors :

- quatre indicateurs agroclimatiques : jours de gel, degrés-jours (GDD), jours de stress thermique et bilan hydrique ;
- un verdict de viabilité (viable, menacée ou non viable), avec les seuils propres à la culture ;
- la comparaison de deux modèles climatiques (MRI et CMCC), pour montrer l'incertitude ;
- une carte de l'évolution des zones de culture d'ici 2050.

Les données climatiques viennent de l'API [Open-Meteo](https://open-meteo.com/) (licence CC BY 4.0). Ce sont des projections, à lire comme des tendances et non comme des prévisions.

**Version en ligne :** https://sae301climat.alwaysdata.net/

## Technologies

- Python 3.13, Flask 3 (avec Flask-Login et Flask-WTF), SQLAlchemy
- MySQL (hébergé sur AlwaysData)
- Jinja2, Bootstrap 5, Bootstrap Icons et Chart.js pour l'affichage
- pytest pour les tests

## Installation

Prérequis : Python 3.13 et Git.

1. Récupérer le projet :

   ```bash
   git clone https://github.com/DhaliAfnanmasud/SAE-301_climat-cultures.git
   cd SAE-301_climat-cultures
   ```

2. Créer et activer un environnement virtuel :

   ```bash
   python -m venv venv
   source venv/Scripts/activate   # Windows (Git Bash)
   source venv/bin/activate       # macOS ou Linux
   ```

3. Installer les dépendances :

   ```bash
   pip install -r requirements.txt
   ```

4. Créer le fichier `.env` à partir du modèle, puis le remplir :

   ```bash
   cp .env.example .env
   ```

   | Variable | Rôle |
   |---|---|
   | `DB_HOST`, `DB_NAME` | Serveur et nom de la base MySQL (déjà remplis dans le modèle) |
   | `DB_USER`, `DB_PASSWORD` | Identifiants de la base (à demander à l'équipe) |
   | `SECRET_KEY` | Clé secrète de Flask (une longue chaîne aléatoire) |
   | `ENREGISTRER_FACT` | `1` pour enregistrer les nouveaux résultats en base, `0` sinon |

   Le fichier `.env` contient des mots de passe : il est ignoré par Git et ne doit jamais être commité.

## Lancer l'application

```bash
flask run --debug
```

L'application est alors disponible sur http://127.0.0.1:5000.

## Lancer les tests

```bash
pytest
```

Les tests n'ont besoin ni de la base de données ni d'Internet : la base et l'API Open-Meteo sont simulées.

## Organisation du code

```
app/
  blueprints/    Routes des pages : main (accueil, carte, pages d'information),
                 analyse (formulaire et résultats), auth (compte utilisateur)
  services/      Logique de l'application : client Open-Meteo, calcul des
                 indicateurs (module DATA), lecture de la base, seuils
  models/        Tables de la base (SQLAlchemy)
  templates/     Pages HTML (Jinja2)
  static/        CSS, JavaScript, images et données de la carte
  filtres.py     Filtre d'affichage des nombres à la française
data/            Données de référence (communes)
docs/            Contrat d'interface DEV/DATA, plan de tests, revues de sprint
scripts/         Scripts utilitaires
tests/           Tests automatisés (pytest)
wsgi.py          Point d'entrée de l'application (local et production)
```

## Déploiement

L'application est déployée sur AlwaysData (site de type Python WSGI) à partir de la branche `dev`, dans le dossier `~/www/SAE-301_climat-cultures` du serveur.

Pour mettre à jour la version en ligne :

1. Se connecter au serveur et aller dans le dossier du site :

   ```bash
   ssh sae301climat@ssh-sae301climat.alwaysdata.net
   cd ~/www/SAE-301_climat-cultures
   ```

2. Vérifier que le serveur n'a aucune modification locale (`git status` doit indiquer « nothing to commit »), puis récupérer la nouvelle version :

   ```bash
   git status
   git pull
   ```

3. Si `requirements.txt` a changé, réinstaller les dépendances :

   ```bash
   source venv/bin/activate
   python -m pip install -r requirements.txt
   ```

4. Redémarrer le site dans l'administration AlwaysData : **Web > Sites > Redémarrer**.

En production, les variables `FLASK_ENV=production`, `SECRET_KEY` et `DATABASE_URL` doivent être définies dans les variables d'environnement du site, sinon l'application refuse de démarrer. `ENREGISTRER_FACT=1` permet d'enregistrer les nouveaux résultats dans la base.

En cas d'erreur, le journal du serveur se lit avec :

```bash
tail -n 40 "$(ls -t ~/admin/logs/uwsgi/* | head -1)"
```