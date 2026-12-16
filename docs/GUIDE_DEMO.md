# Vidéo de démonstration — parcours de 3 minutes

Ce document décrit le parcours prévu sur une base fraîche et indique les écrans à capturer. Les chiffres de départ ci-dessous viennent de l'instantané réel de `pharmatrace_demo`. Les valeurs après scénario sont des résultats attendus à vérifier sur la copie de prise.

## Préparation (avant d'enregistrer)

1. Créer la base fraîche `pharmatrace_demo` comme indiqué dans le README. Exécuter `.\scripts\setup_data.ps1 -DatabaseName pharmatrace_demo`, puis `.\scripts\backup_db.ps1 -DatabaseName pharmatrace_demo`une seule fois.
2. Se connecter avec `admin`. L'interface est en français.
3. Zoom du navigateur à 110–125 %, onglets inutiles fermés.
4. Garder à portée de main : lot **INS-2612-A** (12 °C) et lot **INS-2612-B** (4,8 °C).
5. Enregistrer 6 à 8 minutes, couper les attentes au montage, accélérer la saisie des formulaires.

Pour naviguer, utiliser le menu des applications (en haut à gauche), le fil d'Ariane et la barre de recherche, jamais le bouton « retour » du navigateur.

## Le parcours

| Temps | Écran | Action | Ce qu'on dit |
|---|---|---|---|
| 0:00–0:20 | **PharmaTrace → Tableau de bord KPI** | Montrer les 5 indicateurs face à leurs objectifs | « Sur les 30 derniers jours : environ 5 % de ruptures, 78 % de taux de service, 32 h de délai moyen, 74 % d'OTIF, 83 % de conformité froid. Tout est en rouge : c'est le diagnostic, chiffré par le système. » |
| 0:20–0:30 | **PharmaTrace → Opérations → Alertes logistiques** | Montrer les 2 alertes de péremption | « Le système surveille aussi les lots proches de la péremption. » |
| 0:30–0:50 | **Ventes → Nouveau** | Client *Clinique Nador Al Jadida*, produit *INS-100*, quantité 20 → **Confirmer** | « Une clinique commande 20 flacons d'insuline en urgence. » |
| 0:50–1:05 | **Achats → Commandes → Demandes de prix** | Ouvrir la demande de 64 unités chez *MedNord Laboratoires* | « Avec cette vente, le stock prévu passerait sous le minimum de 25. Odoo a créé tout seul, à la seconde, la demande de prix pour remonter au maximum de 80. La rupture est évitée avant même d'arriver. » |
| 1:05–1:15 | Même demande → **Confirmer la commande** → bouton **Réception** | | |
| 1:15–1:45 | Réception, onglet **Opérations** → icône de détail de la ligne | Lot `INS-2612-A`, date de péremption, quantité 64, **température 12** → **Valider** : message de blocage → **Réceptionner en quarantaine** | « Le lot est arrivé à 12 °C. Le système refuse la mise en stock, l'isole en quarantaine et crée une alerte. Ce lot ne pourra jamais être livré. » |
| 1:45–2:10 | **Inventaire → Opérations → Approvisionnement → Réassort** | Ligne INS-100 → **Commander**, puis confirmer et réceptionner le lot `INS-2612-B` à **4,8 °C** → **Valider** | « On recommande un lot conforme. Il rentre en chambre froide. » |
| 2:10–2:30 | **Ventes** → la commande → bouton **Livraison** → **Valider** | Montrer le lot choisi | « Odoo livre d'abord le lot qui périme le plus tôt (FEFO). » |
| 2:30–2:45 | **Inventaire → Produits → Lots / Numéros de série** → lot `HIST-INS-100-W5` → bouton **Traçabilité** | | « Si le fournisseur rappelle ce lot, on voit en un clic les livraisons et les clients qui l'ont reçu. » |
| 2:45–3:00 | **PharmaTrace → Tableau de bord KPI** → **Actualiser les KPI** | | « Les indicateurs se recalculent seuls. L'incident de froid a été détecté et bloqué, et il apparaît dans le KPI de conformité. » |

### Repartir de l'état initial avant chaque prise

Restaurer la sauvegarde maître dans une nouvelle base. Donner un nom différent à chaque prise, car le script ne remplace jamais une base existante :

```powershell
.\scripts\restore_db.ps1 -BackupPath .\backups\pharmatrace_demo-AAAAMMJJ-HHMMSS.dump -TargetDatabase prise01
```

Sur l'écran de connexion, choisir la base `prise01`. Remplacer le nom par `prise02`, `prise03`, etc. aux prises suivantes. Ne pas relancer `setup_data.ps1` sur la copie de prise : la sauvegarde contient déjà les 45 jours d'historique et le stock d'ouverture.

## Captures d'écran à enregistrer pendant la prise

Régler le zoom du navigateur entre 110 % et 125 %, puis enregistrer ces 15 écrans en français :

1. Tableau de bord KPI avant la démonstration.
2. Liste des alertes logistiques.
3. Fiche produit INS-100, onglet Chaîne du froid, plage 2–8 °C.
4. Règle de réapprovisionnement INS-100, minimum 25 et maximum 80.
5. Commande client confirmée, 20 unités d'insuline pour Clinique Nador Al Jadida.
6. Demande de prix automatique de 64 unités.
7. Réception du lot INS-2612-A à 12 °C avec le blocage de validation visible.
8. Réception isolée en Quarantaine et alerte « Incident de chaîne du froid ».
9. Journal de température avec le relevé et son résultat.
10. Réassort affichant l'action **Commander**.
11. Réception conforme du lot INS-2612-B à 4,8 °C en Chambre froide.
12. Livraison avec le lot choisi selon FEFO.
13. Rapport de traçabilité du lot `HIST-INS-100-W5` (bouton **Traçabilité** sur la fiche du lot).
14. Tableau de bord KPI après la démonstration.
15. Historique des KPI, vue graphique.

Utiliser uniquement les données fictives de la base de démonstration. Masquer les identifiants de connexion si une capture montre l'écran de connexion.

## Résultats attendus après le scénario

Ces résultats correspondent aux valeurs inscrites dans la trame. Ils restent à confirmer dans la base de prise après la démonstration.

| Élément | Avant | Après |
|---|---|---|
| Alertes | 2 alertes de péremption | + « Incident de chaîne du froid : INS-2612-A ». Pas d'alerte « Stock faible » : la demande de prix automatique a déjà couvert le besoin. |
| Stock vendable d'insuline | 36 | 80 (36 + 64 reçus en chambre froide − 20 livrés) |
| Quarantaine | 10 vaccins (lot rejeté dans l'historique) | + 64 insulines (lot INS-2612-A) |
| Taux de service / OTIF | ≈ 78 % / 74 % | environ + 1 point chacun |
| Conformité chaîne du froid | 83,3 % | 75,0 % (l'incident est compté : c'est voulu) |

Les valeurs exactes bougent un peu selon le jour, car les KPI couvrent toujours les 30 derniers jours.

Note : la fiche produit affiche un stock total qui inclut la quarantaine. Pour montrer le stock vendable, ouvrir **Inventaire → Analyse → Emplacements** et regarder la chambre froide.

## Questions probables du jury

- **Pourquoi un module développé et pas Odoo standard ?** Odoo standard ne contrôle pas la température à la réception et ne calcule ni taux de rupture, ni OTIF, ni conformité froid.
- **Taux de service ou OTIF ?** Le taux de service compte les **quantités** livrées complètes et à temps ; l'OTIF compte les **livraisons**.
- **Que devient un lot en quarantaine ?** Il reste isolé, hors du stock vendable. Il ne peut pas être livré, même si on saisit une nouvelle température. Dans la réalité : retour fournisseur ou destruction.
- **Pourquoi Community et pas Enterprise ?** Gratuit, suffisant pour le besoin. Les codes-barres et les capteurs connectés sont des évolutions possibles.
- **D'où viennent les chiffres de départ ?** D'un historique de 45 jours créé par le script de démonstration, avec les flux normaux d'Odoo. Les KPI sont calculés par le système sur ces données, pas saisis à la main.
