# PharmaTrace — Rapport de conception et de réalisation

## Résumé

PharmaTrace est une démonstration de gestion logistique pharmaceutique construite avec Odoo 19 Community. Elle s'appuie sur les applications natives Stock, Achats et Ventes et ajoute un module pour la traçabilité des lots, les contrôles de température, la quarantaine, les alertes et les indicateurs journaliers. Le projet illustre une démarche opérationnelle; il ne constitue ni une validation réglementaire ni un système qualité certifié.

## 1. Contexte et problématique

Une chaîne logistique pharmaceutique doit relier les fournisseurs, la réception, le stockage et la livraison à chaque lot. Les risques retenus pour la démonstration sont : visibilité insuffisante du stock, retards ou ruptures, difficulté à isoler un lot sensible reçu hors plage, et absence d'indicateurs logistiques consolidés.

L'étude utilise une entreprise fictive, Oriental Pharma Distribution, un entrepôt à Oujda et des partenaires de démonstration. Les quantités initiales sont des données d'exemple. Les lots réfrigérés de départ sont désormais indiqués « conformité supposée » : ce stock d'ouverture n'est pas présenté comme une réception réellement mesurée.

## 2. Objectifs et périmètre fonctionnel

- Relier les mouvements d'entrée et de sortie au produit, au lot et à la date d'expiration.
- Enregistrer une température pour chaque ligne de réception sensible et conserver qui l'a saisie et quand.
- Bloquer une réception réfrigérée si la mesure est absente ou hors limites.
- Diriger un lot non conforme vers un emplacement de quarantaine exclu du stock duquel les commandes client sont réservées.
- Déclencher une alerte de chaîne du froid à priorité haute avec activité assignée.
- Suivre les alertes de stock, retards et péremption ainsi que des KPI journaliers.
- Faciliter le travail quotidien avec les applications Odoo standards et des libellés PharmaTrace traduits en français.

Hors périmètre : capteurs IoT, codes-barres, envoi de courriels configuré, libération qualité avec double approbation et certification réglementaire.

## 3. Architecture et flux

```mermaid
flowchart LR
    Fournisseur[Fournisseur] --> Reception[Réception Odoo]
    Reception --> Controle{Température dans la plage ?}
    Controle -->|Oui| Froid[Cold Storage]
    Controle -->|Non / absente| Alerte[Alerte haute + activité]
    Alerte --> Quarantaine[Quarantine hors stock réservable]
    Froid --> Vente[Commande client Odoo]
    Vente --> Livraison[Livraison par lot]
    Livraison --> Trace[Traçabilité fournisseur vers client]
    Stock[Stock et règles de réapprovisionnement] --> KPI[Instantanés KPI journaliers]
    Reception --> KPI
    Livraison --> KPI
    Odoo[Odoo 19 Community + module PharmaTrace] --> PostgreSQL[(PostgreSQL 15)]
```

L'interface web Odoo utilise les modèles ORM du module et des applications standards. Docker Compose exécute Odoo 19 et PostgreSQL 15; le dossier `addons/pharmatrace` est monté dans Odoo. Les fichiers de démonstration et d'exploitation sont sous `scripts/`.

## 4. Réalisation

Le module `addons/pharmatrace` étend les produits, lots, lignes de mouvement, transferts et ventes; il introduit les modèles de journal de température, d'alerte et d'instantané KPI. Les vues et menus sont définis en XML, les droits dans `security/`, et deux tâches planifiées effectuent les contrôles journaliers.

Une mesure non conforme positionne de manière persistante l'exception du lot et la destination de la ligne en quarantaine. La validation ordinaire refuse le transfert; une action dédiée, qui vérifie le type de transfert et ses lignes, peut enregistrer la quantité isolée. Cette action ne s'appuie pas sur un indicateur de contexte modifiable par l'appelant. Une correction de température sur la même ligne ne libère pas le lot. Le stock Quarantine se trouve comme emplacement frère de Stock sous l'emplacement parent de l'entrepôt, ce qui le retire de la zone de réservation des ventes.

Les règles en double des sous-emplacements ont été désactivées; une règle active reste au niveau `OPD/Stock` pour chacun des quatre produits de démonstration. Le script de configuration est répétable et active le français. Les objectifs utilisés par le tableau sont `<2 %` pour les ruptures, `≤24 h` pour le délai, `≥95 %` pour le service et l'OTIF, et `100 %` pour la conformité du froid.

## 5. Scénario de validation

Les tests automatisés créent leurs propres emplacements et règles requises, afin de pouvoir tourner sans la base de démonstration. Le scénario testé crée un produit réfrigéré et une réception à 12 °C : la validation standard est bloquée, la ligne et le lot restent en quarantaine, un événement d'audit et une alerte haute sont créés, et la réception physique isolée peut être enregistrée. La tentative de contourner le blocage via une valeur de contexte RPC est aussi rejetée. Une seconde mesure à 5 °C sur le lot rejeté ne l'enlève pas de quarantaine. Un test vérifie également qu'un stock de quarantaine n'est ni réservé ni livré.

Le test E2E crée une commande de 40 unités contre 36 unités en stock initial, confirme la rupture, puis couvre une réception non conforme, une réception de remplacement conforme et la livraison traçable. Les deux commandes d'achat de ce test sont créées explicitement pour contrôler le scénario. Un test distinct appelle le réapprovisionnement standard Odoo et vérifie qu'une demande fournisseur unique est générée à la quantité attendue. Une transaction de contrôle sur les données semées a également confirmé qu'une vente de 20 unités, après 36 en stock, déclenche une proposition de RFQ de 64 unités pour atteindre le maximum de 80. La transaction a été annulée, donc aucun document de contrôle n'a été ajouté à la base active. Les tests ne constituent pas une capture de démonstration visuelle. Le scénario opérationnel pas-à-pas pour une présentation est décrit dans [GUIDE_UTILISATEUR.md](GUIDE_UTILISATEUR.md).

## 6. Indicateurs et interprétation

| Indicateur | Définition dans ce projet | Objectif |
|---|---|---:|
| Rupture | Lignes storable confirmées marquées en insuffisance / lignes storable confirmées | `<2 %` |
| Service | Quantité commandée des lignes entièrement livrées à temps / quantité commandée | `≥95 %` |
| Délai moyen | Heures entre la date de commande client et le transfert sortant terminé | `≤24 h` |
| OTIF | Transferts sortants terminés, complets et à temps / transferts sortants terminés | `≥95 %` |
| Conformité froid | Mesures conformes / tentatives de réception sensibles, y compris les essais bloqués | `100 %` |

Les snapshots sont calculés par entreprise et par jour. Une conformité à 0 % avec zéro tentative signifie que le scénario n'a pas encore généré de relevé; les compteurs doivent accompagner la lecture du pourcentage. Le taux de rupture compte des lignes affectées, et non le volume manquant. Le service complet est calculé à l'échelle de la ligne de vente; OTIF et délai sont comptés par transfert sortant.

## 7. Vérifications effectuées

- Installation et mise à jour de l'addon sur l'instance Odoo existante; fichier de tâche planifiée inclus dans le dépôt.
- Installation fraîche des applications requises et de PharmaTrace sur une base dédiée, sans les données de démonstration; les 12 méthodes de test passent (0 échec, 0 erreur).
- Même suite sur la base active : 12 méthodes, 0 échec, 0 erreur.
- Contrôle de la configuration Docker Compose et vérification `git diff --check`.
- Contrôle ORM de la langue active, de l'emplacement parent Quarantine, des quatre règles de réapprovisionnement, des statuts des huit lots initiaux et des objectifs KPI.
- Création d'une sauvegarde PostgreSQL et restauration réussie dans une autre base, sans remplacer la base active.

## 8. Limites et suites possibles

- Les captures d'écran et l'enregistrement vidéo doivent être faits dans l'interface Odoo réelle. Aucun média n'est intégré à cette version; les contrôles visuels API ne remplacent pas ces preuves.
- Le standard Odoo a généré un RFQ de 64 unités pour le cas semé (prévision 16, maximum 80) dans une transaction annulée. Le test automatique vérifie aussi la génération d'une demande; une capture du parcours visuel reste à produire.
- Les mesures sont saisies manuellement. Le module n'intègre pas de sonde physique ni de signature électronique réglementée.
- La quarantaine est isolée et auditée, mais le retour fournisseur et la libération qualité avec autorisation ne sont pas modélisés.
- Les définitions KPI doivent être confirmées par le métier avant toute décision opérationnelle réelle.

## Annexes pour la démonstration

Voir le [guide utilisateur](GUIDE_UTILISATEUR.md) pour les chemins de menu et les gestes de réception/livraison. La procédure de sauvegarde est `scripts/backup_db.ps1`; la restauration crée une base cible séparée via `scripts/restore_db.ps1`.
