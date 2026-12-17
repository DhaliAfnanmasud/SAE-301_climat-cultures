-- requetes_rgpd.sql (jalon 4.3, DATA)
-- remplace l'ancienne version de S45 (celle avec la cascade et la purge : ne plus la relancer,
-- elle touchait aux vraies lignes de Fact_Indicateur)
--
-- comment ca marche maintenant :
--  - Fact_Indicateur n'a plus aucune donnee perso (id_session = '' et id_utilisateur = NULL)
--  - la cle fk_fact_utilisateur est en ON DELETE SET NULL
--  - il n'y a que la table Utilisateur qui a des donnees perso (email, mot de passe hache, consentement)
-- dans phpMyAdmin, remplacer :id_utilisateur par un vrai numero

-- ---------- A. verifications (que des SELECT) ----------
-- A1. anonymisation : aucune ligne de Fact_Indicateur avec une donnee perso (on veut 0)
SELECT COUNT(*) AS lignes_avec_donnee_perso
FROM Fact_Indicateur
WHERE id_utilisateur IS NOT NULL
   OR (id_session <> '' AND id_session <> 'sample_export_s42');

-- A2. effacement : fk_fact_utilisateur doit etre en SET NULL
SELECT CONSTRAINT_NAME, DELETE_RULE
FROM information_schema.REFERENTIAL_CONSTRAINTS
WHERE CONSTRAINT_SCHEMA = 'sae301climat_datamart' AND TABLE_NAME = 'Fact_Indicateur';

-- A3. consentement : comptes = avec_consentement, et 0 consentement sans date
SELECT COUNT(*) AS comptes,
       SUM(consentement_rgpd = 1) AS avec_consentement,
       SUM(consentement_rgpd = 1 AND date_consentement IS NULL) AS consentement_sans_date
FROM Utilisateur;

-- ---------- B. droits des personnes (sur Utilisateur) ----------
-- B1. droit d'acces : ce qu'on a sur la personne (sans le mot de passe hache)
--     rien a chercher dans Fact_Indicateur, elle n'est plus reliee a la personne
SELECT id_utilisateur, email, date_creation, consentement_rgpd, date_consentement
FROM Utilisateur
WHERE id_utilisateur = :id_utilisateur;

-- B2. droit a l'effacement : on supprime le compte
--     les calculs restent (ils sont communs) grace au SET NULL
DELETE FROM Utilisateur
WHERE id_utilisateur = :id_utilisateur;

-- B3. anonymisation : on garde le compte mais on coupe le lien avec la personne
UPDATE Utilisateur
SET email = CONCAT('anonyme_', id_utilisateur, '@supprime.invalid'),
    mot_de_passe_hash = 'supprime',
    consentement_rgpd = 0,
    date_consentement = NULL
WHERE id_utilisateur = :id_utilisateur;

-- B4. purge des sessions anonymes : plus utile, id_session est toujours vide

-- ---------- C. tests ----------
-- ATTENTION : le test d'effacement modifie temporairement une VRAIE ligne de Fact_Indicateur
-- (commune 1, culture 3, horizon 2, modele 2 : id_session = 'TEST_RGPD', puis remise a '').
-- Ne pas le relancer a la legere sur la base partagee, et le lancer en une seule fois (pas ligne par ligne).
-- Si ca plante au milieu, verifier avec : SELECT COUNT(*) FROM Fact_Indicateur WHERE id_session = 'TEST_RGPD';  (attendu 0)
-- ils creent un faux compte en .invalid et le suppriment a la fin
-- a lancer en une fois dans l'onglet SQL, le resultat est dans le tableau tout en bas

-- test effacement : on supprime un compte, la ligne de calcul doit rester
INSERT INTO Utilisateur (email, mot_de_passe_hash, consentement_rgpd, date_consentement)
VALUES ('test_rgpd_efface@example.invalid', 'hash_factice', 1, NOW());
SET @uid = LAST_INSERT_ID();

-- on relie le faux compte a une ligne (commune 1, culture 3, horizon 2, modele 2)
UPDATE Fact_Indicateur SET id_utilisateur = @uid, id_session = 'TEST_RGPD'
WHERE id_commune = 1 AND id_culture = 3 AND id_temps = 2 AND id_modele = 2 AND id_session = '';
SET @avant = (SELECT COUNT(*) FROM Fact_Indicateur WHERE id_utilisateur = @uid);

DELETE FROM Utilisateur WHERE id_utilisateur = @uid;

SET @ligne_restee = (SELECT COUNT(*) FROM Fact_Indicateur
                     WHERE id_session = 'TEST_RGPD' AND id_utilisateur IS NULL);

-- on remet la ligne comme avant
UPDATE Fact_Indicateur SET id_session = '' WHERE id_session = 'TEST_RGPD';

SELECT '1 avant : lignes liees au faux compte (attendu 1)' AS etape, @avant AS valeur
UNION ALL SELECT '2 apres : faux compte restant (attendu 0)', COUNT(*) FROM Utilisateur WHERE email = 'test_rgpd_efface@example.invalid'
UNION ALL SELECT '3 apres : ligne de faits restee avec id_utilisateur NULL (attendu 1)', @ligne_restee
UNION ALL SELECT '4 total lignes Fact_Indicateur (attendu 256)', COUNT(*) FROM Fact_Indicateur;

-- test anonymisation d'un compte
INSERT INTO Utilisateur (email, mot_de_passe_hash, consentement_rgpd, date_consentement)
VALUES ('test_rgpd_anonymise@example.invalid', 'hash_factice', 1, NOW());
SET @uid2 = LAST_INSERT_ID();

UPDATE Utilisateur
SET email = CONCAT('anonyme_', id_utilisateur, '@supprime.invalid'),
    mot_de_passe_hash = 'supprime', consentement_rgpd = 0, date_consentement = NULL
WHERE id_utilisateur = @uid2;

SET @email_apres = (SELECT email FROM Utilisateur WHERE id_utilisateur = @uid2);
SET @consent_apres = (SELECT consentement_rgpd FROM Utilisateur WHERE id_utilisateur = @uid2);
SET @ancien_email = (SELECT COUNT(*) FROM Utilisateur WHERE email = 'test_rgpd_anonymise@example.invalid');

DELETE FROM Utilisateur WHERE id_utilisateur = @uid2;   -- on enleve le faux compte

SELECT '1 email apres anonymisation (attendu anonyme_<numero>@supprime.invalid)' AS etape, @email_apres AS valeur
UNION ALL SELECT '2 consentement apres (attendu 0)', @consent_apres
UNION ALL SELECT '3 comptes avec l''ancien email (attendu 0)', @ancien_email
UNION ALL SELECT '4 faux comptes restants apres nettoyage (attendu 0)', COUNT(*) FROM Utilisateur
WHERE email LIKE '%@example.invalid' OR email LIKE 'anonyme_%@supprime.invalid';
