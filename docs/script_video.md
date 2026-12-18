# Script de la capsule vidéo (environ 7 minutes)

À lire à voix haute, pas à réciter mot pour mot. Préparer avant d'enregistrer : Kestra démarré, une exécution `mbongo_backfill` déjà réussie, le tableau de bord ouvert, la console BigQuery ouverte sur le projet.

## 0:00 à 0:45 : le problème

*Écran : README, diagramme d'architecture.*

« Bonjour, nous sommes le groupe Banque. Notre projet s'appelle Mbongo, l'argent en lingala.

Dans une banque, l'activité des agences et le risque de crédit sont souvent suivis avec des fichiers Excel envoyés en fin de mois. Quand un district commence à mal rembourser, la direction le voit trop tard. Nous avons construit une plateforme qui fait ce travail toute seule, chaque mois, de la base de la banque jusqu'au tableau de bord. »

## 0:45 à 1:30 : les données

*Écran : page du jeu de données, puis le tableau des tables dans le README.*

« Nous travaillons sur la base PKDD'99 : les vraies données, anonymisées, d'une banque tchèque, de 1993 à 1998. Huit tables, un peu plus d'un million de lignes. Nous ne téléchargeons pas un fichier : nous nous connectons à la base MariaDB de la banque, comme le ferait une équipe data dans une vraie institution. »

## 1:30 à 2:30 : l'infrastructure

*Écran : terminal.*

Taper `make infra-plan`, montrer la liste des ressources, puis `make infra`.

« Terraform crée le bucket Cloud Storage et nos trois datasets BigQuery : raw, staging et marts. Rien n'est créé à la main dans la console. »

Montrer ensuite `docker-compose.yml` en deux phrases : Postgres, Kestra, et le tableau de bord.

## 2:30 à 4:00 : l'orchestration

*Écran : Kestra, http://localhost:8080.*

1. Ouvrir le flux `mbongo_backfill`, onglet **Topologie** : quatre tâches.
2. Montrer le YAML : les entrées `start_month` et `end_month`, le bloc `retry`, le bloc `pluginDefaults` où les secrets passent par `secret()`.
3. Lancer une exécution courte, par exemple de `1998-01` à `1998-03`, pour que la démo reste rapide.
4. Ouvrir l'onglet **Logs** pendant que ça tourne.

« Chaque mois est écrit dans son propre fichier Parquet. Si on relance le même mois, on écrase le même fichier et la même partition : pas de doublons. C'est ce qu'on appelle l'idempotence. »

5. Montrer le flux `mbongo_monthly` et son déclencheur cron, le 1er du mois à 6 h, heure de Kinshasa. Expliquer en une phrase le décalage de 28 ans.

## 4:00 à 4:40 : le Data Lake et l'entrepôt

*Écran : console GCP.*

- Cloud Storage : ouvrir `bronze/trans/year=1998/month=01/`.
- BigQuery : ouvrir `fact_transactions`, onglet **Détails** : « Partitionnée par mois sur trans_date, clusterisée par district, type d'opération et compte ».
- Coller les deux requêtes de `docs/preuve_partitionnement.sql` et montrer l'écart d'octets traités.

## 4:40 à 5:40 : dbt

*Écran : terminal puis navigateur.*

- Montrer les logs de la tâche `dbt_build` dans Kestra : les modèles construits, les tests passés.
- `make dbt-docs`, ouvrir le graphe de lignage, cliquer sur `fact_transactions` puis remonter jusqu'à la source `trans`.

« La couche staging traduit les codes tchèques en français. Les marts forment un schéma en étoile avec deux tables de faits. Et 57 tests vérifient les clés, les liens entre tables et les règles métier, par exemple qu'aucun prêt n'est accordé avant l'ouverture du compte. »

## 5:40 à 6:40 : le tableau de bord

*Écran : http://localhost:8501.*

1. Les quatre chiffres clés.
2. La courbe des entrées et des sorties : survoler un mois.
3. Filtrer sur une région : tout se met à jour.
4. Le graphique du taux de défaut par région : citer la région la plus exposée (chiffre réel lu à l'écran).
5. Le tableau des prêts en cours à surveiller : « Ce score vient d'un modèle de régression logistique entraîné directement dans BigQuery ML. »

## 6:40 à 7:00 : conclusion

*Écran : GitHub Actions, toutes les étapes au vert.*

« Le dépôt contient aussi une intégration continue qui teste le code Python, valide dbt et Terraform, et cherche les secrets oubliés. Tout se reproduit depuis un clone vierge avec `make all`. Merci. »
