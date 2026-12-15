# Vidéo de démonstration — parcours de 3 minutes

Ce parcours a été rejoué de bout en bout sur une base fraîche. Chaque étape ci-dessous correspond à ce qui s'affiche réellement à l'écran.

## Préparation (avant d'enregistrer)

1. Base fraîche + `.\scripts\setup_data.ps1`, puis `.\scripts\backup_db.ps1`.
2. Se connecter avec `admin`. L'interface est en français.
3. Zoom du navigateur à 110–125 %, onglets inutiles fermés.
4. Garder à portée de main : lot **INS-2612-A** (12 °C) et lot **INS-2612-B** (4,8 °C).
5. Enregistrer 6 à 8 minutes, couper les attentes au montage, accélérer la saisie des formulaires.

Pour naviguer, utiliser le menu des applications (en haut à gauche), le fil d'Ariane et la barre de recherche, jamais le bouton « retour » du navigateur.

## Le parcours

| Temps | Écran | Action | Ce qu'on dit |
|---|---|---|---|
| 0:00–0:20 | **PharmaTrace → Tableau de bord KPI** | Montrer les 5 indicateurs face à leurs objectifs | « Sur les 30 derniers jours : 5 % de ruptures, 78 % de taux de service, 32 h de délai, 74 % d'OTIF, 83 % de conformité froid. C'est le diagnostic, chiffré par le système. » |
| 0:20–0:30 | **PharmaTrace → Opérations → Alertes logistiques** | Montrer les 2 alertes de péremption | « Le système surveille aussi les lots proches de la péremption. » |
| 0:30–0:50 | **Ventes → Nouveau** | Client *Clinique Nador Al Jadida*, produit *INS-100*, quantité 20 → **Confirmer** | « Une clinique commande 20 flacons d'insuline en urgence. » |
| 0:50–1:05 | **Achats → Commandes → Demandes de prix** | Ouvrir la demande de 64 unités chez *MedNord Laboratoires* | « Le stock passe sous le minimum de 25 : Odoo a créé tout seul la demande de prix pour remonter au maximum de 80. Pas de rupture. » |
| 1:05–1:15 | Même demande → **Confirmer la commande** → bouton **Réception** | | |
| 1:15–1:45 | Réception, onglet **Opérations** → icône de détail de la ligne | Lot `INS-2612-A`, date de péremption, quantité 64, **température 12** → **Valider** : message de blocage → **Réceptionner en quarantaine** | « Le lot est arrivé à 12 °C. Le système refuse la mise en stock, l'isole en quarantaine et crée une alerte. Ce lot ne pourra jamais être livré. » |
| 1:45–2:10 | **Inventaire → Opérations → Approvisionnement → Réassort** | Ligne INS-100 → **Commander**, puis confirmer et réceptionner le lot `INS-2612-B` à **4,8 °C** → **Valider** | « On recommande un lot conforme. Il rentre en chambre froide. » |
| 2:10–2:30 | **Ventes** → la commande → bouton **Livraison** → **Valider** | Montrer le lot choisi | « Odoo livre d'abord le lot qui périme le plus tôt (FEFO). » |
| 2:30–2:45 | **Inventaire → Produits → Lots / Numéros de série** → lot livré → bouton **Transferts** | | « Traçabilité complète : de la réception jusqu'à la clinique. » |
| 2:45–3:00 | **PharmaTrace → Tableau de bord KPI** → **Actualiser les KPI** | | « Les indicateurs se recalculent seuls. L'incident de froid a été détecté et bloqué, et il apparaît dans le KPI de conformité. » |

## Ce qui change à l'écran pendant la démo

| Élément | Avant | Après |
|---|---|---|
| Alertes | 2 alertes de péremption | + « Stock faible » après la vente, qui disparaît après la réception conforme ; + « Incident de chaîne du froid : INS-2612-A » |
| Stock vendable d'insuline | 36 | 80 (36 + 64 reçus en chambre froide − 20 livrés) |
| Quarantaine | 10 vaccins (lot rejeté dans l'historique) | + 64 insulines (lot INS-2612-A) |
| Taux de service / OTIF | 78,4 % / 73,8 % | 79,7 % / 74,4 % |
| Conformité chaîne du froid | 83,3 % | 75,0 % (l'incident est compté : c'est voulu) |

Note : la fiche produit affiche un stock total qui inclut la quarantaine. Pour montrer le stock vendable, ouvrir **Inventaire → Analyse → Emplacements** et regarder la chambre froide.

## Questions probables du jury

- **Pourquoi un module développé et pas Odoo standard ?** Odoo standard ne contrôle pas la température à la réception et ne calcule ni taux de rupture, ni OTIF, ni conformité froid.
- **Taux de service ou OTIF ?** Le taux de service compte les **quantités** livrées complètes et à temps ; l'OTIF compte les **livraisons**.
- **Que devient un lot en quarantaine ?** Il reste isolé, hors du stock vendable. Il ne peut pas être livré, même si on saisit une nouvelle température. Dans la réalité : retour fournisseur ou destruction.
- **Pourquoi Community et pas Enterprise ?** Gratuit, suffisant pour le besoin. Les codes-barres et les capteurs connectés sont des évolutions possibles.
- **D'où viennent les chiffres de départ ?** D'un historique de 45 jours créé par le script de démonstration, avec les flux normaux d'Odoo. Les KPI sont calculés par le système sur ces données, pas saisis à la main.
