# Plan de déploiement – Ambulance Management API (AmbuLink)

**Hypothèses (fictives) :** 500 ambulances, 1 mise à jour de position toutes les 5 s, pic d'activité ×3. Objectifs du projet : 99,5 % de disponibilité, temps de réponse stables, coûts maîtrisés.

## 1. Dimensionnement
1. 500 ÷ 5 s = **100 requêtes/s**
2. Pic d'activité : 100 × 3 = **300 requêtes/s**
3. Capacité d'une instance API supposée ≈ 100 req/s (à valider avec **k6**, voir §4)
4. 300 ÷ 100 = 3 instances, **+1 de réserve = 4 instances**
5. Écritures : 100 × 86 400 s ≈ **8,6 M lignes/jour** → partitionnement de la table des positions
6. Disponibilité 99,5 % : 30 × 24 × 60 = 43 200 min par mois ; 0,5 % = **≈ 216 min (3,6 h) d'indisponibilité tolérée**

## 2. Environnements
Principe : **la même image Docker partout** ; seules la configuration et les secrets changent (gestionnaire de secrets, jamais dans Git). L'infrastructure est décrite avec **Terraform** : reproductible et versionnée.

- **Dev** : poste du développeur, Docker Compose (`docker compose up`), données fictives, déploiement manuel.
- **Staging** : petit cluster Kubernetes créé par Terraform, données fictives ou anonymisées, déploiement automatique (CI/CD) à chaque merge.
- **Production** : Kubernetes managé multi-zones + PostgreSQL managé, créés par le même code Terraform (variables différentes), données réelles, déploiement sur tag validé (rolling update, rollback en 1 commande).

**Pourquoi Kubernetes en production :** Docker Compose ne tourne que sur un seul serveur. Kubernetes répartit l'API sur plusieurs machines, redémarre les conteneurs en panne et gère l'autoscaling. Compose reste l'outil de dev et de démonstration.

## 3. Mise à l'échelle et coûts
- API **stateless** → scaling **horizontal** : 4 instances sur 2 zones derrière un Load Balancer, autoscaling (HPA) sur CPU et latence, minimum 2 instances la nuit.
- Base : pooler de connexions (PgBouncer), puis réplica en lecture pour les tableaux de bord.
- **Haute disponibilité :** un primaire + un standby avec bascule automatique (service managé). Une seule instance PostgreSQL ne serait pas HA.
- **Temps réel :** à 100–300 msg/s, une file légère (NATS ou Redis Streams) et des WebSockets suffisent ; Kafka serait surdimensionné.
- **Coûts bas :** autoscaling (on ne paie que la charge utile), staging éteint hors des heures de travail, nœuds spot en staging, taille de la base ajustée après mesure.

## 4. Supervision, SLO et tests de charge
- **Métriques** (Prometheus + Grafana) : latence p95, erreurs 5xx, CPU/RAM, connexions et disque de la base. **Logs** JSON centralisés (Loki).
- **SLO :** disponibilité **99,5 %** (budget d'erreur ≈ 216 min/mois), p95 < 500 ms.
- **Alertes** (Alertmanager → Slack/SMS) : `/health` KO > 1 min ; 5xx > 2 % sur 5 min ; p95 > 500 ms ; disque DB > 80 % ; sauvegarde échouée ; 50 % du budget d'erreur consommé.
- **k6 :** test de charge simulant **500 ambulances** (100 req/s, puis pic à 300 req/s) avant chaque mise en production, pour valider l'hypothèse de capacité du §1.

## 5. Sauvegardes et restauration
- `pg_dump` quotidien **+ archivage continu des WAL** (restauration à la minute près).
- Règle **3-2-1** : 3 copies, 2 supports, 1 hors site, chiffrées, rétention définie.
- **RPO ≤ 5 min, RTO ≤ 1 h.** Un `pg_dump` seul (RPO 24 h) serait insuffisant. Un incident de 1 h consomme 60 ÷ 216 ≈ 28 % du budget d'erreur mensuel.
- **Un volume n'est pas une sauvegarde.** Test de restauration mensuel.

## 6. Sécurité (essentiel)
Secrets hors Git ; PostgreSQL non exposé à Internet ; authentification de l'API et HTTPS ; images et dépendances mises à jour régulièrement.
