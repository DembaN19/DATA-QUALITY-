# Data Quality - Data Engineer - Système de Détection des Anomalies

### Contexte réglementaire

Projet réalisé dans le cadre de la mise en conformité avec la facturation électronique (e-invoicing / e-reporting), impliquant :

l’identification fiable des entreprises (SIREN / SIRET),

la validation du numéro de TVA intracommunautaire,

la conformité des données requises pour les échanges avec les PDP et l’administration fiscale (DGFiP).

### Architecture / Stack
- **Langage**: SQL, Python
- **Base de données**: SQL Server
- **Configuration**: PyHocon
- **Architecture**: Pipeline de détection
- **Logging**: Module logging Python

### Travail technique détaillé
 - Développement d’un pipeline de détection d’anomalies de données de facturation
 - Implémentation de contrôles de qualité critiques pour la facturation électronique :validité SIREN / SIRET (référentiel INSEE),

- Existence et validité du numéro de TVA intracommunautaire (via API + VIES),

- Cohérence raison sociale ↔ identifiants,

- Contrôles d’adresses et codes postaux,

- Détection d’entreprises non assujetties ou en franchise de TVA

- Création de requêtes SQL spécialisées pour l’identification des écarts

- Orchestration des appels API et gestion des erreurs métier (TVA absente, invalide, inactive)

- Gestion des connexions, transactions et performances SQL Server

- Mise en place d’un système de reporting d’anomalies bloquantes pour l’émission de factures électroniques

- Traçabilité et audit des contrôles pour conformité réglementaire

### Résultat / livrable
- Système automatique de détection d’anomalies de données de facturation

- Sécurisation des flux avant émission des factures électroniques

- Rapports détaillés des anomalies bloquantes / non bloquantes

- Pipeline de qualité des données conforme aux exigences de la facturation électronique

- Documentation complète des contrôles et règles métiers implémentés
