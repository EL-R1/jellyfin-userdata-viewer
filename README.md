# Jellyfin Viewer

Application web standalone qui lit la base SQLite de Jellyfin pour afficher le contenu visionné par utilisateur, organisé par médiathèque (Animes, Séries, Films) avec navigation hiérarchique.

## Prérequis

- Python 3.10+
- Un serveur Jellyfin en fonctionnement (optionnel, requis pour l'auth API)
- Accès en lecture au fichier `jellyfin.db` du serveur Jellyfin

## Installation

```bash
# Cloner le dépôt
git clone <url> jellyfin-viewer
cd jellyfin-viewer

# (Optionnel) Environnement virtuel
python3 -m venv venv
source venv/bin/activate

# Installer les dépendances
pip install -r requirements.txt
```

## Configuration

Créez un fichier `config.json` à la racine du projet. Deux modes sont possibles :

### Mode local (pas de serveur Jellyfin requis)

```json
{
  "jellyfin_url": "",
  "jellyfin_db_path": "data/jellyfin.db",
  "secret_key": "<générez une clé hexadécimale de 64 caractères>",
  "port": 5000,
  "host": "127.0.0.1"
}
```

L'authentification se fait directement via la base de données locale (`data/jellyfin.db`).

### Mode service (avec serveur Jellyfin)

```json
{
  "jellyfin_url": "http://localhost:8096",
  "jellyfin_db_path": "/var/lib/jellyfin/data/jellyfin.db",
  "secret_key": "<générez une clé hexadécimale de 64 caractères>",
  "port": 5000,
  "host": "127.0.0.1"
}
```

L'authentification se fait via l'API Jellyfin, avec fallback sur la BDD locale si le serveur est injoignable.

### Variables d'environnement (alternative)

Tous les champs de `config.json` peuvent être définis via des variables d'environnement :

| Variable | Défaut |
|---|---|
| `JELLYFIN_URL` | `""` (vide = mode local) |
| `JELLYFIN_DB` | cherché dans les chemins courants (`data/jellyfin.db` d'abord) |
| `SECRET_KEY` | (vide) |
| `PORT` | `5000` |
| `HOST` | `0.0.0.0` |

### Générer une secret_key

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## Utilisation

```bash
python3 app.py
```

Puis ouvrez `http://localhost:5000` dans un navigateur.

## Structure du projet

```
jellyfin-viewer/
├── app.py              # Routes Flask
├── auth.py             # Authentification API Jellyfin + fallback BDD
├── config.py           # Chargement de la configuration
├── db.py               # Connexion SQLite (lecture seule)
├── queries.py          # Requêtes SQL (séries, saisons, épisodes, films, favoris)
├── config.json         # Configuration (ignoré par git)
├── requirements.txt    # Dépendances Python
├── templates/
│   ├── login.html      # Page de connexion
│   └── dashboard.html  # Tableau de bord
└── data/               # Base Jellyfin (ignorée par git)
    └── jellyfin.db
```

## Base de données

L'application lit le fichier `jellyfin.db` en mode read-only. Elle utilise les tables suivantes :

- **`BaseItems`** : tous les items médias (séries, saisons, épisodes, films)
- **`UserData`** : état de visionnage et favoris par utilisateur
- **`Users`** : authentification fallback

Les requêtes sont paramétrées (`?`), sans injection SQL possible.
