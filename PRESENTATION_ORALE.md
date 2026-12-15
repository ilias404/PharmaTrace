# Soutenance PharmaTrace — trame de 10 minutes

Cette trame prépare le contenu d'un diaporama. Elle ne prétend pas être un fichier de présentation ni une vidéo. Remplacer les emplacements « capture à faire » par des captures prises dans l'instance Odoo après répétition du scénario.

## Déroulé proposé

| Temps | Diapositive | Message principal | Visuel à préparer |
|---:|---|---|---|
| 0:00–0:40 | 1. PharmaTrace | Une démonstration Odoo relie le lot pharmaceutique aux contrôles et aux mouvements logistiques. | Titre sobre avec le nom du projet et Odoo 19 Community. |
| 0:40–1:35 | 2. Problème métier | Le stock, les retards, le froid et les résultats logistiques doivent se lire dans le même processus. | Schéma simple fournisseur → réception → stockage → pharmacie. |
| 1:35–2:25 | 3. Objectifs | Tracer chaque lot, isoler un écart de température, détecter les risques et calculer des indicateurs. | Quatre objectifs, un par ligne, associés aux écrans Odoo correspondants. |
| 2:25–3:15 | 4. Architecture | Odoo 19 CE héberge les flux natifs; PharmaTrace ajoute les contrôles spécialisés; PostgreSQL stocke les données. | Diagramme d'architecture du rapport de conception. |
| 3:15–4:00 | 5. Circulation des données | Une réception crée mouvements, lot, mesure et trace d'audit; une exception crée une alerte et isole le lot. | Diagramme de flux avec branche conforme/quarantaine. |
| 4:00–4:50 | 6. Réception contrôlée | Une mesure hors plage bloque la validation ordinaire et garde le lot en quarantaine. | Capture à faire : opération détaillée et température, sans données personnelles réelles. |
| 4:50–5:35 | 7. Stock et alertes | Le stock de quarantaine ne participe pas à la réservation client; les alertes sont assignées comme activités Odoo. | Captures à faire : emplacement Quarantine, liste d'alertes, activité. |
| 5:35–6:20 | 8. Traçabilité | Un lot conforme peut être relié à la réception fournisseur et à la livraison client. | Capture à faire : fiche de lot et ses mouvements. |
| 6:20–7:15 | 9. KPI | Les KPI ont une définition explicite et des objectifs visibles; sans opérations, zéro mesure ne veut pas dire performance observée. | Capture à faire : tableau de bord et compteurs. Ajouter les définitions du rapport. |
| 7:15–8:10 | 10. Vérifications | Les tests vérifient les contrôles critiques et l'installation sur une base vierge. | Résultat terminal : 11 tests, 0 échec, 0 erreur; mentionner qu'il s'agit de tests automatisés. |
| 8:10–9:05 | 11. Limites | Saisie manuelle, absence d'IoT, absence de libération qualité formelle et d'e-mails configurés. | Liste courte des limites et pistes futures. |
| 9:05–10:00 | 12. Conclusion | Le projet démontre un flux traçable et vérifiable; l'étape suivante est de répéter la démonstration Odoo et d'obtenir les preuves visuelles. | Résumé du résultat, puis ouverture de l'instance pour les questions. |

## Paroles à retenir

- Présenter les quantités d'ouverture comme des données de démonstration. Les lots froids initiaux portent le statut « conformité supposée » parce qu'aucun relevé ne documente leur réception.
- Décrire la réception à 12 °C comme une tentative non conforme bloquée. Pour afficher le stock isolé dans l'emplacement, cliquer **Receive into Quarantine** après le blocage.
- Utiliser un nouveau lot pour la réception conforme à 5 °C. Une mesure ultérieure ne libère pas automatiquement un lot rejeté.
- Le test automatique couvre le flux et ses règles; il ne constitue pas un enregistrement vidéo ni une preuve de navigation manuelle.
- Lorsqu'un KPI affiche 0 avec 0 opération, préciser que la base de démonstration n'a pas encore produit de résultat mesuré.

## Captures à produire dans Odoo

1. **PharmaTrace → KPI Dashboard** : prendre la capture après avoir vérifié les compteurs et objectifs.
2. **PharmaTrace → Operations → Logistics Alerts** : montrer une alerte de température haute générée pendant le scénario.
3. **Achats → Commandes → Réceptions** : capturer la ligne de réception 12 °C bloquée et l'action de quarantaine.
4. **Inventaire → Configuration → Emplacements** : montrer `OPD/Quarantine` à côté de `OPD/Stock` sous `OPD`.
5. **PharmaTrace → Operations → Temperature Audit** : montrer la température, l'heure, l'utilisateur de test et le résultat.
6. **Inventaire → Produits → Lots/Numéros de série** : montrer le lot rejeté en quarantaine, puis un autre lot conforme.
7. **Ventes → Commandes → Commandes** : montrer la commande client et le transfert livré avec le lot conforme.
8. **PharmaTrace → KPI History** : capturer un instantané après la séquence.

Utiliser uniquement des partenaires fictifs, masquer les identifiants de connexion et éviter les informations personnelles. Avant la capture, exécuter `scripts/backup_db.ps1`; répéter la démonstration dans une base restaurée depuis la sauvegarde si l'on veut pouvoir repartir de l'état initial.
