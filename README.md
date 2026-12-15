# PharmaTrace

Solution logistique sous **Odoo 19 Community** pour un distributeur pharmaceutique fictif de l'Oriental, **Oriental Pharma Distribution** (Oujda). Projet du module Management logistique industriel, ENSAO.

PharmaTrace répond aux 4 problèmes du cas :

| Problème | Réponse |
|---|---|
| Manque de visibilité sur les stocks | Inventaire Odoo par emplacement (ambiant, froid, quarantaine) + alerte de stock bas |
| Retards de livraison | Réapprovisionnement automatique (règles min/max) + alerte de réception en retard |
| Traçabilité des produits sensibles | Lots et dates de péremption + contrôle de température à la réception + quarantaine |
| Absence d'indicateurs | Tableau de bord de 5 KPI calculés par le système, avec historique |

## Ce que fait le module `pharmatrace`

1. **Chaîne du froid.** Chaque produit réfrigéré a une plage de température (2–8 °C). À la réception, on saisit la température du lot :
   - dans la plage → le lot est **Conforme** et rentre en chambre froide ;
   - hors plage → la validation normale est **bloquée**, le lot passe en **Quarantaine**, une alerte est créée. Le bouton **Réceptionner en quarantaine** enregistre le stock isolé. Un lot en quarantaine ne peut **jamais** être livré à un client, même si on retape une bonne température.
2. **Alertes.** Stock sous le minimum, réception fournisseur en retard, lot proche de la péremption, incident de chaîne du froid. Chaque alerte crée une activité pour un responsable.
3. **KPI.** Calculés automatiquement chaque jour sur les 30 derniers jours :

| KPI | Calcul | Objectif |
|---|---|---|
| Taux de rupture | Lignes de commande non servies faute de stock ÷ lignes de commande | < 2 % |
| Taux de service | Quantités livrées complètes et à temps ÷ quantités commandées | ≥ 95 % |
| Délai moyen de livraison | Moyenne de (date de livraison − date de commande) | ≤ 24 h |
| OTIF | Livraisons complètes et à temps ÷ livraisons | ≥ 95 % |
| Conformité chaîne du froid | Réceptions réfrigérées dans la plage ÷ réceptions réfrigérées | 100 % |

« À temps » = livré au plus tard le jour promis au client.

## Installation (Windows)

Prérequis : Docker Desktop (WSL 2), Git.

```powershell
Copy-Item .env.example .env      # puis changer le mot de passe dans .env
docker compose up -d
```

Créer une base neuve avec les applications et le module (une seule fois). Pour garder toute base existante et préparer la démo, utilisez `pharmatrace_demo` :

```powershell
$DatabaseName = 'pharmatrace_demo'
$init = 'odoo --db_host="$HOST" --db_port="$PORT" --db_user="$USER" --db_password="$PASSWORD" --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons --database=' + $DatabaseName + ' --init=stock,purchase,sale_management,pharmatrace --load-language=fr_FR --without-demo=true --http-port=8070 --gevent-port=8073 --stop-after-init'
docker compose exec -T odoo sh -c $init
docker compose restart odoo
```

Charger l'entreprise de démonstration :

```powershell
.\scripts\setup_data.ps1 -DatabaseName $DatabaseName
```

Ouvrir http://localhost:8069, choisir la base `pharmatrace_demo`, puis se connecter avec l'administrateur de cette base. L'interface PharmaTrace est en français.

### Ce que crée `setup_data`

- L'entreprise, l'entrepôt d'Oujda et 3 emplacements : **Zone ambiante**, **Chambre froide**, **Quarantaine** (hors du stock vendable).
- 4 produits : insuline et vaccin ROR (réfrigérés), paracétamol et amoxicilline (ambiants), avec lots, péremption, FEFO et règles min/max.
- 3 fournisseurs et 3 clients (pharmacie, clinique, centre de santé).
- **45 jours d'historique** (commandes, réceptions, livraisons, dont des retards, 2 ruptures et 1 lot de vaccin reçu trop chaud) et un instantané KPI par jour. Le tableau de bord montre donc la situation **avant** amélioration :

| KPI | Valeur de départ | Objectif |
|---|---|---|
| Taux de rupture | 5,0 % | < 2 % |
| Taux de service | 78,4 % | ≥ 95 % |
| Délai moyen | 32 h | ≤ 24 h |
| OTIF | 73,8 % | ≥ 95 % |
| Chaîne du froid | 83,3 % | 100 % |

(Les valeurs exactes peuvent varier légèrement selon le jour d'exécution.)

L'historique n'est créé qu'une fois. Relancer le script remet seulement le stock de départ à ses quantités initiales.

## Mettre à jour le module après une modification du code

```powershell
$update = 'odoo --db_host="$HOST" --db_port="$PORT" --db_user="$USER" --db_password="$PASSWORD" --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons --database=' + $DatabaseName + ' --update=pharmatrace --stop-after-init --http-port=8070 --gevent-port=8073'
docker compose exec -T odoo sh -c $update
docker compose restart odoo
```

## Tests

```powershell
.\scripts\test_module.ps1 -DatabaseName pharmatrace_demo
```

12 tests : blocage hors plage, quarantaine, lot rejeté jamais libéré, stock de quarantaine non livrable, alertes, KPI, réapprovisionnement, traçabilité de bout en bout.

## Avant chaque prise de la vidéo

Une fois, juste après `setup_data` :

```powershell
.\scripts\backup_db.ps1 -DatabaseName pharmatrace_demo
```

Le script crée un fichier `backups\pharmatrace_demo-AAAAMMJJ-HHMMSS.dump`. Avant chaque nouvelle prise, restaurer ce fichier dans une nouvelle base (par exemple `prise2`), puis choisir cette base sur l'écran de connexion d'Odoo :

```powershell
.\scripts\restore_db.ps1 -BackupPath backups\pharmatrace_demo-AAAAMMJJ-HHMMSS.dump -TargetDatabase prise2
```

Le parcours de la démonstration est dans [docs/GUIDE_DEMO.md](docs/GUIDE_DEMO.md).

## Structure

```text
addons/pharmatrace/
  models/cold_chain.py       contrôle de température, quarantaine, blocages
  models/logistics_alert.py  alertes et activités
  models/logistics_kpi.py    calcul des 5 KPI
  views/                     écrans et menus
  data/logistics_cron.xml    tâches planifiées quotidiennes (alertes, KPI)
  i18n/fr.po                 traduction française
  tests/                     tests automatiques
scripts/                     installation des données, tests, sauvegarde
docs/GUIDE_DEMO.md           parcours de la vidéo de 3 minutes
```

## Limites

- Démonstration pour une entreprise fictive, pas un système validé pour l'industrie pharmaceutique.
- Températures saisies à la main (pas de capteurs connectés).
- Les alertes créent des activités Odoo ; l'envoi d'e-mails nécessite un serveur de messagerie non configuré ici.

Ne jamais utiliser `docker compose down -v` : cela supprime les données.
