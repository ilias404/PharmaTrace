# Guide utilisateur PharmaTrace (Odoo)

Ce guide suit les menus et les libellés installés dans PharmaTrace. Les traductions françaises s'affichent après la mise à jour du module et l'activation de `Français` dans votre profil.

## 1. Se connecter et comprendre la navigation

1. Démarrer Docker Desktop, puis ouvrir un terminal PowerShell à la racine du projet.
2. Vérifier les services : `docker compose ps`. S'ils sont arrêtés, lancer `docker compose up -d`.
3. Ouvrir [http://localhost:8069](http://localhost:8069) et se connecter à la base `pharmatrace`.
4. Le menu **PharmaTrace** regroupe le tableau de bord, l'historique et les opérations de suivi. Les achats, ventes et mouvements physiques restent dans les applications natives **Achats**, **Ventes** et **Inventaire**.

Pour afficher les menus en français : avatar en haut à droite → **My Profile / Préférences** → **Language / Langue** → **Français** → enregistrer, puis actualiser la page. Un administrateur peut aussi ouvrir **Paramètres → Utilisateurs et sociétés → Utilisateurs**, sélectionner l'utilisateur puis modifier sa langue.

## 2. La routine quotidienne

### Au début de la journée : état logistique

1. Ouvrir **PharmaTrace → KPI Dashboard**. Vérifier les cartes de rupture, service, délai moyen, OTIF et conformité de la chaîne du froid avec leurs objectifs.
2. Ouvrir **PharmaTrace → Operations → Logistics Alerts**. Traiter les alertes de stock, retards, péremption et température; ouvrir une alerte pour lire sa source et son activité assignée.
3. Pour un contrôle immédiat après une opération, utiliser **PharmaTrace → Operations → Check for Alerts Now**. Le contrôle planifié s'exécute également quotidiennement.
4. Ouvrir **PharmaTrace → KPI History** pour comparer les instantanés journaliers. Un tableau de bord à zéro indique souvent qu'aucune opération n'a encore alimenté ce KPI; vérifier aussi les compteurs avant d'interpréter un pourcentage.

### Réception d'un médicament réfrigéré

1. Dans **Achats → Commandes → Demandes de prix**, créer une demande et choisir un fournisseur. Ajouter le produit sensible, la quantité et confirmer la commande.
2. Depuis la commande, ouvrir le transfert entrant (**Réception**). Dans les opérations détaillées, saisir le lot, la date de péremption, la quantité et la température mesurée.
3. Une température dans la plage du produit (ex. 2–8 °C pour l'insuline de démonstration) permet la validation. Le système conserve la mesure, l'horodatage et l'utilisateur; le lot conforme va au stockage prévu.
4. Une mesure hors plage ou absente bloque la validation normale. PharmaTrace marque le lot en quarantaine et enregistre l'exception. Pour matérialiser la réception isolée dans le stock, utiliser le bouton **Receive into Quarantine / Réceptionner en quarantaine** sur le transfert entrant. Vérifier que les quantités sont en **Quarantine** avant toute décision qualité.
5. Une mesure ultérieure conforme ne libère pas automatiquement le lot rejeté. Conserver la traçabilité et suivre le processus qualité de l'organisation; cette démonstration n'implémente pas une libération qualité avec double validation.

### Préparer une commande client

1. Dans **Ventes → Commandes → Devis**, choisir un client, ajouter le médicament et confirmer la commande.
2. Ouvrir le transfert sortant et vérifier le produit, la quantité et le lot sélectionné. Les stocks en **Quarantine** sont hors de l'emplacement de stock réservable et ne doivent pas être livrés.
3. Pour les produits à péremption, la stratégie FEFO privilégie la date d'expiration la plus proche dans les emplacements configurés.
4. Valider le transfert pour terminer la livraison. Le lot permet ensuite de remonter des mouvements à la livraison client.

### Vérifier les lots et les mesures

- **Inventaire → Produits → Lots/Numéros de série** : rechercher un produit ou un lot, vérifier sa péremption, son statut et ses quantités par emplacement.
- **PharmaTrace → Operations → Temperature Audit** : consulter les mesures de réception; les utilisateurs standards ont accès en lecture à cette piste d'audit.
- Sur une fiche de transfert, consulter les opérations détaillées pour relier réception, lot et emplacement.

## 3. Comprendre les KPI

- **Taux de rupture** : lignes de vente storable marquées en manque / lignes confirmées storable. Objectif du projet : inférieur à 2 %.
- **Taux de service** : quantité commandée des lignes entièrement livrées à temps / quantité commandée totale.
- **Délai moyen** : moyenne des heures entre la commande client et le transfert sortant terminé. Objectif : au plus 24 h.
- **OTIF** : transferts sortants terminés, complets et dans le délai / transferts sortants terminés. Objectif : au moins 95 %.
- **Conformité froid** : mesures conformes / tentatives de réception de produits sensibles. Objectif : 100 %. Une valeur 0 avec 0 tentative signifie « pas encore mesuré », pas une non-conformité constatée.

Ce sont des indicateurs opérationnels de démonstration, à valider avant un usage métier réel.

## 4. Alertes, activités et réapprovisionnement

Les alertes sont des enregistrements Odoo avec une activité assignée; elles ne déclenchent pas d'e-mail sans serveur sortant configuré. Les règles de réapprovisionnement se trouvent dans **Inventaire → Opérations → Réapprovisionnement** (ou via la fiche produit). Contrôler la prévision, l'emplacement et les seuils minimum/maximum avant de lancer **Commander**. Dans le scénario semé, une vente de 20 unités d'insuline laisse une prévision de 16, sous le minimum de 25; Odoo propose alors un RFQ de 64 unités pour atteindre le maximum de 80. Cette quantité a été observée dans une transaction explicitement annulée. Un test automatise aussi la génération standard d'une demande fournisseur. Le résultat dépend des fournisseurs, des règles de stock et de la configuration native d'Achats.

## 5. Sauvegarde et retour arrière

Créer une sauvegarde de PostgreSQL avant une démonstration ou une modification de données :

```powershell
.\scripts\backup_db.ps1
```

Les archives sont écrites dans `backups/`, dossier ignoré par Git. Pour restaurer, le script crée une base distincte et conserve la base courante :

```powershell
.\scripts\restore_db.ps1 -BackupPath .\backups\pharmatrace-AAAAMMJJ-HHMMSS.dump
```

Ne pas utiliser `docker compose down -v` pour arrêter le projet : l'option `-v` supprime les volumes de données.

## 6. Dépannage simple

- Odoo inaccessible : `docker compose ps`, puis `docker compose logs --tail 100 odoo`.
- Les modifications de code ne sont pas visibles : lancer `.\scripts\test_module.ps1` (met à jour l'addon et exécute les tests), puis `docker compose restart odoo`.
- La base n'existe pas : suivre d'abord la procédure d'initialisation dans `README.md`; `setup_data.ps1` suppose Odoo, la base et le module déjà installés.
- Pour vérifier l'architecture et les dossiers : consulter la section « Repository structure » du `README.md`.

## 7. Parcours de démonstration conseillé

Afficher successivement : le tableau KPI → les alertes → une fiche produit sensible → une réception à température incorrecte isolée en quarantaine → la piste d'audit → une réception conforme sur un nouveau lot → la commande client et sa livraison → le lot et son historique → l'historique KPI. Pour une démonstration reproductible, restaurer une sauvegarde préparée avant la capture.

**Limites :** l'interface traduit le module PharmaTrace; les libellés standards Odoo peuvent rester partiellement dans une autre langue si les traductions standard ne sont pas installées. La libération qualité de quarantaine, les capteurs IoT, l'envoi e-mail et une conformité réglementaire certifiée ne sont pas fournis.
