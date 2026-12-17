-- ============================================================
-- SAE 3.01 - Climat & Cultures
-- Remplissage de Source_Seuil (tracabilite des seuils) - Pole DATA
-- ============================================================
-- Ordre a respecter : 1) creation_bdd.sql   2) sources_seuils.sql
-- Ce script peut etre relance : il vide la table avant de la remplir.
-- 39 seuils : 31 seuils agronomiques sources + 8 seuils calibres du verdict j4.5 (2 par culture, niveau_confiance = 'calibre').
-- Les valeurs "retenues" dans Dim_Culture sont indiquees dans la colonne remarque.

-- date de consultation de chaque source (deja presente si creation_bdd.sql a ete lance)
ALTER TABLE Source_Seuil ADD COLUMN IF NOT EXISTS date_consultee DATE;

-- on vide la table pour ne pas avoir de doublons
TRUNCATE TABLE Source_Seuil;

INSERT INTO Source_Seuil
(id_culture, nom_seuil, valeur, unite, stade_fenetre, source, niveau_confiance, remarque,
 source_url, date_consultee) VALUES

-- ---------- MAIS GRAIN (id 1) ----------
(1, 'temperature_base', '6', '°C', 'cumul plafonné à 30°C (Tx)', 'ARVALIS ; Isagri ; Chambre agri. HdF', 'verifiee', 'Convention française', 'https://www.arvalis.fr/infos-techniques/cultures/mais', '2026-09-22'),
(1, 'gdd_maturite', '1600 (1340 à 1655)', '°C.j base 6', 'semis -> maturité', 'ARVALIS', 'verifiee', 'Dépend de la précocité de la variété, valeur en haut de fourchette', 'https://www.arvalis.fr/infos-techniques/cultures/mais', '2026-09-22'),
(1, 'seuil_gel', '0', '°C', 'avant 5-6 feuilles', 'ARVALIS ; Semences de France', '2_sources', 'Dégâts irréversibles dès 0°C sur feuilles déployées. Le seuil dépend du stade', 'https://www.semencesdefrance.com/actualite-semences-de-france/mais-attention-aux-risques-de-froid-en-debut-de-cycle', '2026-09-22'),
(1, 'gel_degats_severes', '-3', '°C', 'avant 5-6 feuilles, 24h', 'ARVALIS ; Semences de France', '2_sources', '50% de mortalité. Durée de 24h non mesurable avec des séries journalières', 'https://www.semencesdefrance.com/actualite-semences-de-france/mais-attention-aux-risques-de-froid-en-debut-de-cycle', '2026-09-22'),
(1, 'temperature_optimale', '25 à 30', '°C', 'développement', 'ARVALIS ; Corteva', '2_sources', 'Corteva donne 25 à 33', 'https://www.corteva.com/ca-fr/resources/pole-agronomique/comprendre-impact-stress-thermique-mais.html', '2026-09-22'),
(1, 'seuil_stress_thermique', '35', '°C (Tx)', 'été', 'ARVALIS ; Corteva', '2_sources', 'Stress thermique dès 35°C ou plus', 'https://www.corteva.com/ca-fr/resources/pole-agronomique/comprendre-impact-stress-thermique-mais.html', '2026-09-22'),
(1, 'chaleur_critique_floraison', '36', '°C (Tx)', 'floraison (pollen)', 'ARVALIS ; Luciani 2004 (cité dans un mémoire)', '2_sources', 'Au-delà de 35°C le pollen est affecté. Lien du mémoire à retrouver', NULL, '2026-09-22'),
(1, 'besoin_eau_pointe', '7 à 8 (jusqu à 10)', 'mm/jour', 'floraison', 'ARVALIS ; Chambre agri. Tarn', '2_sources', 'Pas de total sur le cycle trouvé, donc besoin_eau reste NULL dans Dim_Culture', 'https://tarn.chambre-agriculture.fr', '2026-09-22'),

-- ---------- TOURNESOL (id 2) ----------
(2, 'temperature_base', '6 (4,8 à 7)', '°C', NULL, 'Terres Inovia ; CRA-W (Wallonie)', 'verifiee', 'Autres bases citées : 7 (Isagri), 4,8 (Maïsadour). Ne pas mélanger', 'https://www.terresinovia.fr/fr/informations-techniques/tournesol', '2026-09-22'),
(2, 'gdd_maturite', '1500 (1450 à 1518)', '°C.j base 6', 'semis -> maturité, variétés précoces', 'CRA-W / SPW Wallonie ; INRAE Toulouse (projet IPHARD)', '2_sources', 'INRAE donne 1518 en moyenne', 'https://agriculture.wallonie.be', '2026-09-22'),
(2, 'seuil_gel', '-7 à -2', '°C', 'stade cotylédons', 'Agridea (2007) ; Terres Inovia', 'divergente', 'Terres Inovia donne -5 à -7 mais pour les repousses. -4 retenu dans Dim_Culture (valeur intermédiaire, pas la plus prudente)', NULL, '2026-09-22'),
(2, 'gel_1re_paire_feuilles', '-8 à 0', '°C', '1re paire de feuilles', 'Agridea (2007) ; Terres Inovia', 'divergente', 'Écart fort entre les deux sources', NULL, '2026-09-22'),
(2, 'chaleur_critique_floraison', '33 à 35', '°C (Tx)', 'floraison', 'Terres Inovia ; RAGT Seeds', '2_sources', 'Pollen et avortement de grains. 34 retenu dans Dim_Culture (milieu)', 'https://www.terresinovia.fr/fr/actualites/coup-de-chaud-sur-les-tournesols-lapproche-de-la-floraison', '2026-09-22'),
(2, 'besoin_eau_floraison_remplissage', '230', 'mm', 'floraison -> fin remplissage', 'Terres Inovia (guide 2026)', '2_sources', 'Pas comparable avec l amorçage (cycle entier)', 'https://www.terresinovia.fr/sites/default/files/2026-02/guide_culture_tournesol_2026_terres_inovia.pdf', '2026-09-22'),
(2, 'irrigation_totale', '40 à 120', 'mm', 'cycle', 'Terres Inovia (guide 2026) ; Réussir.fr', '2_sources', 'Unité corrigée : mm et pas mm/ha', 'https://www.terresinovia.fr/sites/default/files/2026-02/guide_culture_tournesol_2026_terres_inovia.pdf', '2026-09-22'),
(2, 'temperature_optimale', '20 à 27 (18 à 27)', '°C', 'germination -> croissance', 'MAS Seeds ; Wikifarmer', '2_sources', 'Sol à 8°C pour la germination', 'https://www.masseeds.fr/wp-content/uploads/sites/2/2024/05/fr_sunflower_lv.pdf', '2026-09-22'),

-- ---------- COLZA (id 3) ----------
(3, 'temperature_base', '0', '°C', NULL, 'SEMAE Pédagogie ; Isagri', 'divergente', 'Isagri donne 6. On garde base et GDD du même auteur (SEMAE)', 'https://www.semae-pedagogie.org/sujet/implantation-et-developpement', '2026-09-22'),
(3, 'gdd_maturite', '2330', '°C.j base 0', 'cycle complet 250 à 310 jours', 'SEMAE Pédagogie', 'source_unique', 'L amorçage (2200) était en base 5 : pas comparable', 'https://www.semae-pedagogie.org/sujet/implantation-et-developpement', '2026-09-22'),
(3, 'seuil_gel', '-15 / -18', '°C', 'hiver, colza bien implanté', 'Terres Inovia ; DRAAF BFC (BSV 2012)', 'verifiee', '-15 = dégâts, -18 = létal (sans neige)', 'https://www.terresinovia.fr/fr/guides/colza-guide-de-culture', '2026-09-22'),
(3, 'gel_floraison', '0', '°C', 'fleurs ouvertes', 'Eure Agricole ; APASEC', '2_sources', 'APASEC non revérifié le 22/09, à confirmer. Boutons fermés : -5/-6', 'https://www.eure-agricole.fr/apres-les-meligethes-et-le-gel-quelles-consequences-pour-le-colza', '2026-09-22'),
(3, 'seuil_stress_thermique', '25 / 29', '°C (Tx)', 'floraison, formation des grains', 'Terres Inovia ; Terrenet.fr', '2_sources', '25 = alerte précoce, 29 = seuil critique (29 retenu)', 'https://www.terresinovia.fr/fr/informations-techniques/adaptation-au-changement-climatique', '2026-09-22'),
(3, 'vernalisation', '6 à 8 semaines entre 3 et 7', '°C / semaines', 'hiver', 'SEMAE Pédagogie ; Perspectives Agricoles / INRAE', '2_sources', 'À part de la tolérance au gel. Indicateur possible pour le sprint 2', 'https://www.semae-pedagogie.org/sujet/implantation-et-developpement', '2026-09-22'),
(3, 'besoin_eau', '600 à 650', 'mm/cycle', 'cycle (grand max)', 'Terres Inovia', 'source_unique', 'Écart fort avec l amorçage (450). Préciser grand max ou moyenne', 'https://www.terresinovia.fr/fr/guides/colza-guide-de-culture', '2026-09-22'),
(3, 'temperature_optimale', '10 à 30 (cœur 12 à 25)', '°C', 'croissance', 'ICL Growing Solutions ; Yara France', '2_sources', NULL, 'https://www.icl-growingsolutions.com/fr-fr/agriculture/crops/oil-seed-rape', '2026-09-22'),

-- ---------- POMME DE TERRE (id 4) ----------
(4, 'temperature_base', '5 à 7', '°C', NULL, 'iSAGRI ; Chambre agri. Ain', '2_sources', 'La fiche retient 6. On utilise 5 dans Dim_Culture pour rester cohérent avec le GDD (base 5). Pas d institut de filière trouvé', 'https://www.isagri.fr/ressources/articles/temps-thermique-lindicateur-cle', '2026-09-22'),
(4, 'gdd_maturite', '1000 à 1100', '°C.j base 5', 'semis -> récolte', 'Heritage NL (Terre-Neuve)', 'fragile', 'Une seule source directe et non institutionnelle. À vérifier avec ARVALIS', 'https://www.heritage.nf.ca/articles/en-francais/environment/applications-climatologie.php', '2026-09-22'),
(4, 'temperature_optimale', '18', '°C', NULL, 'ARVALIS ; Chambre agri. Ain ; AgriRéseau Québec', '2_sources', NULL, 'https://agrireseau.net/pdt/documents/stresspdt.pdf', '2026-09-22'),
(4, 'seuil_stress_thermique', '28', '°C (Tx)', NULL, 'ARVALIS ; Chambre agri. Ain', '2_sources', 'La Chambre de l Ain situe l arrêt de croissance à 29', 'https://www.arvalis.fr/infos-techniques/cultures/pommes-de-terre', '2026-09-22'),
(4, 'temperature_tuberisation', '23 à 25', '°C', 'soir / nuit', 'ARVALIS', 'source_unique', 'Sens (favorable ou défavorable) pas donné, à clarifier', 'https://www.arvalis.fr/infos-techniques/cultures/pommes-de-terre', '2026-09-22'),
(4, 'seuil_gel', '-2', '°C', 'feuillage', 'Plantes & Jardins ; Support IVY', '2_sources', 'Médiane de -1 à -3. Sources grand public, INRAE ephytia confirme le mécanisme sans chiffre', 'https://www.plantes-jardins.fr/feuille-de-pomme-de-terre-gelee-que-faire', '2026-09-22'),
(4, 'besoin_eau', '350 à 450', 'mm/saison', 'cycle complet', 'iSAGRI ; AgriRéseau Québec', '2_sources', 'La fourchette 500-700 correspond à un climat plus chaud, ne pas l appliquer', 'https://agrireseau.net/pdt/documents/patrice_thibault.pdf', '2026-09-22'),

-- ---------- seuils CALIBRES (verdict j4.5) : jours de stress et de gel toleres par an, par culture ----------
(1, 'stress_jours_tolere_calibre', '18', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Strasbourg, Bordeaux, Toulouse). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(1, 'gel_jours_tolere_calibre', '3', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Strasbourg, Bordeaux, Toulouse). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(2, 'stress_jours_tolere_calibre', '22', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Toulouse, Orléans). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(2, 'gel_jours_tolere_calibre', '0', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Toulouse, Orléans). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(3, 'stress_jours_tolere_calibre', '20', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Reims, Dijon, Nancy, Orléans). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(3, 'gel_jours_tolere_calibre', '0', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Reims, Dijon, Nancy, Orléans). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(4, 'stress_jours_tolere_calibre', '30', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Lille, Reims, Brest, Orléans). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL),
(4, 'gel_jours_tolere_calibre', '5', 'jours/an', 'saison de culture', 'Calibrage DATA (calibrer_seuils.py) : quantile 90 % des jours annuels, 2015-2025', 'calibre', 'Pas de source agronomique directe. Calibré sur les zones de production actuelles (Lille, Reims, Brest, Orléans). Zones à confirmer (INSEE 2024 / Agreste) avant de citer dans le rapport', NULL, NULL);

-- Verification : doit renvoyer 39
SELECT COUNT(*) AS nb_seuils FROM Source_Seuil;
