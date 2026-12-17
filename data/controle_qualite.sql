-- controle_qualite.sql (jalon 4.3, DATA)
-- que des SELECT, ca ne change rien dans la base

-- 1) nb de lignes par version de calcul : on doit avoir 256 en 'j4.5-seuils-calibres' et rien d'autre
SELECT version_calcul, COUNT(*) AS nb_lignes
FROM Fact_Indicateur GROUP BY version_calcul;

-- 2) combinaisons qui manquent : 16 x 4 x 2 x 2 = 256, donc on veut 0 ligne
SELECT c.nom_commune, cu.nom_culture, t.horizon, m.code_api
FROM Dim_Commune c
CROSS JOIN Dim_Culture cu CROSS JOIN Dim_Temps t CROSS JOIN Dim_Modele m
LEFT JOIN Fact_Indicateur f ON f.id_commune=c.id_commune AND f.id_culture=cu.id_culture
     AND f.id_temps=t.id_temps AND f.id_modele=m.id_modele
WHERE f.id_fait IS NULL;

-- 3) series pas completes (jours ignores, moins de 11 annees : 2015-2025 et 2040-2050 font 11 ans chacune)
--    il y en a quelques-unes, c'est normal (jours sans valeur dans l'API), on regarde juste lesquelles
SELECT id_fait, id_commune, id_culture, id_temps, id_modele,
       nb_annees, nb_annees_incompletes, nb_jours_ignores, serie_incomplete
FROM Fact_Indicateur
WHERE serie_incomplete = 1 OR nb_jours_ignores > 0 OR nb_annees < 11;

-- 4) valeurs impossibles : on veut 0 ligne
SELECT id_fait, jours_gel, gdd, jours_stress_thermique, bilan_hydrique_mm
FROM Fact_Indicateur
WHERE jours_gel < 0 OR jours_stress_thermique < 0 OR gdd < 0
   OR jours_gel > 366 OR jours_stress_thermique > 366
   OR bilan_hydrique_mm IS NULL;

-- 5) lignes qui ne sont pas en 'j4.5-seuils-calibres' : on veut 0 ligne
--    si y en a, une vieille version a ecrit dans la base : couper l'ecriture de l'ancienne
--    version puis relancer calcul_tous.py --ecrire
SELECT id_fait, id_commune, id_culture, id_temps, id_modele, gdd, version_calcul
FROM Fact_Indicateur
WHERE version_calcul IS NULL OR version_calcul <> 'j4.5-seuils-calibres';
