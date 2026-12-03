# Ambulance Management API – AmbuLink

Prototype d'une API de gestion d'ambulances développé avec FastAPI, PostgreSQL et Docker Compose.

Première étape vers une plateforme cloud-native capable de gérer plus de 500 ambulances (objectifs : disponibilité de 99,5 %, scalabilité, temps de réponse stables). Les données utilisées sont entièrement fictives.

> Ce dépôt contient l'implémentation Docker Compose demandée. Le [plan de déploiement](deployment-plan.md) décrit la cible de production.

## Architecture

```text
Client / Swagger UI
        |  port 8000
        v
Conteneur FastAPI --(réseau Docker)--> Conteneur PostgreSQL --> Volume postgres_data
```

## Prérequis

Docker Desktop (Docker Compose inclus).

## Lancer

```bash
cp .env.example .env          # PowerShell : Copy-Item .env.example .env
docker compose up --build -d
docker compose ps             # api et db doivent être "healthy"
```

Documentation interactive : http://localhost:8000/docs

## Tester (PowerShell)

```powershell
# Créer
Invoke-RestMethod -Method Post -Uri http://localhost:8000/ambulances -ContentType "application/json" -Body '{"name":"Ambulance-001","status":"available","location":"Sousse"}'
# Lister
Invoke-RestMethod http://localhost:8000/ambulances
# Changer le statut
Invoke-RestMethod -Method Put -Uri "http://localhost:8000/ambulances/1/status?status=busy"
# Supprimer
Invoke-RestMethod -Method Delete -Uri http://localhost:8000/ambulances/1
```

Test de persistance : créer une ambulance, exécuter `docker compose down` puis `docker compose up -d`, et relire `http://localhost:8000/ambulances`. L'ambulance doit toujours être présente.

## Arrêter

```bash
docker compose down       # arrête les conteneurs ; le volume (donc les données) est conservé
docker compose down -v    # ATTENTION : supprime aussi le volume, donc toutes les données
```

## Endpoints

| Méthode | Route | Rôle |
|---|---|---|
| GET | /health | état de l'API et de la base |
| GET | /ambulances | lister |
| POST | /ambulances | créer |
| PUT | /ambulances/{id}/status?status=busy | changer le statut (available, busy, offline) |
| DELETE | /ambulances/{id} | supprimer |

## Choix techniques

- **healthcheck + `service_healthy`** : l'API démarre seulement quand PostgreSQL est prêt.
- **Volume `postgres_data`** : les données survivent à `docker compose down`. Un volume n'est pas une sauvegarde (voir le plan).
- **Port 5432 non exposé** : seule l'API accède à la base.
- **Secrets dans `.env`** (non versionné) ; seul `.env.example` est publié.
- **Pas de `container_name` et un seul service API** : le scaling horizontal est prévu en production avec Kubernetes (voir le plan), pas avec Compose.
- **Statuts validés** (`available`, `busy`, `offline`) : une valeur invalide renvoie une erreur 422.

## Limites volontaires

Pas d'authentification ni de migrations (Alembic) dans ce test ; voir le plan pour la production.
