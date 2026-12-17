-- decalage_2050.sql - jalon 4.3 (DATA) : decalage des zones de culture d'ici 2050
-- On compare le verdict de reference (2015-2025) et celui de 2050, par commune, culture et modele.
-- NB : la vue compare les id_verdict entre eux, donc elle suppose l'ordre 1 viable < 2 menacee < 3 non_viable
--      (c'est l'ordre d'insertion de Dim_Verdict dans creation_bdd.sql, il ne doit pas changer).
-- 1) a lancer une seule fois : cree la vue
CREATE OR REPLACE VIEW Vue_Decalage_2050 AS
SELECT c.id_commune, c.nom_commune, cu.id_culture, cu.nom_culture, m.id_modele, m.code_api AS modele,
       fr.id_verdict AS id_verdict_reference, vr.libelle AS verdict_reference,
       f5.id_verdict AS id_verdict_2050, v5.libelle AS verdict_2050,
       CASE WHEN f5.id_verdict > fr.id_verdict THEN 'se degrade'
            WHEN f5.id_verdict < fr.id_verdict THEN 's ameliore'
            ELSE 'stable' END AS evolution
FROM Fact_Indicateur fr
JOIN Dim_Temps tr ON tr.id_temps = fr.id_temps AND tr.horizon = 'reference'
JOIN Fact_Indicateur f5 ON f5.id_commune = fr.id_commune AND f5.id_culture = fr.id_culture
                       AND f5.id_modele = fr.id_modele AND f5.version_calcul = fr.version_calcul
JOIN Dim_Temps t5 ON t5.id_temps = f5.id_temps AND t5.horizon = '2050'
JOIN Dim_Commune c ON c.id_commune = fr.id_commune
JOIN Dim_Culture cu ON cu.id_culture = fr.id_culture
JOIN Dim_Modele m ON m.id_modele = fr.id_modele
JOIN Dim_Verdict vr ON vr.id_verdict = fr.id_verdict
JOIN Dim_Verdict v5 ON v5.id_verdict = f5.id_verdict;

-- 2) synthese par culture et par modele
SELECT nom_culture AS culture, modele,
       SUM(verdict_reference = 'viable') AS viables_reference,
       SUM(verdict_2050 = 'viable') AS viables_2050,
       SUM(evolution = 'se degrade') AS se_degrade,
       SUM(evolution = 'stable') AS stable,
       SUM(evolution = 's ameliore') AS s_ameliore
FROM Vue_Decalage_2050
GROUP BY nom_culture, modele
ORDER BY nom_culture, modele;

-- 3) detail : les communes dont le verdict change
SELECT nom_culture AS culture, modele, nom_commune AS commune, verdict_reference, verdict_2050, evolution
FROM Vue_Decalage_2050
WHERE evolution <> 'stable'
ORDER BY nom_culture, modele, id_verdict_2050 DESC, nom_commune;
