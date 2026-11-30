-- Adaptado do arquivo do professor: mesma granularidade mensal e atributos.
-- Nome próprio para preservar dimtempo e as views existentes; sem DROP TABLE.
-- DATE_FORMAT é calculado na carga, não em coluna gerada, para compatibilidade MySQL 8.
USE siasus;
SET lc_time_names = 'pt_BR';
CREATE TABLE IF NOT EXISTS dimtempo_encontro3 (
  Id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  di DATE NOT NULL UNIQUE, df DATE NOT NULL,
  mes TINYINT NOT NULL, mesext VARCHAR(20), ano SMALLINT NOT NULL,
  anomes CHAR(6) NOT NULL UNIQUE, MAExt VARCHAR(15),
  bimestre TINYINT, bi_inicio DATE, bi_fim DATE, biex_t VARCHAR(20), anobi CHAR(6),
  trimestre TINYINT, tri_inicio DATE, tri_fim DATE, triex_t VARCHAR(20), anotri CHAR(6),
  semestre TINYINT, sem_inicio DATE, sem_fim DATE, semex_t VARCHAR(20), anosem CHAR(6)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
INSERT IGNORE INTO dimtempo_encontro3
(di,df,mes,mesext,ano,anomes,MAExt,
bimestre,bi_inicio,bi_fim,biex_t,anobi,
trimestre,tri_inicio,tri_fim,triex_t,anotri,
semestre,sem_inicio,sem_fim,semex_t,anosem)
WITH RECURSIVE meses AS (
 SELECT DATE('2010-01-01') AS di
 UNION ALL SELECT DATE_ADD(di, INTERVAL 1 MONTH) FROM meses
 WHERE DATE_ADD(di, INTERVAL 1 MONTH) <= LAST_DAY(CURDATE())
)
SELECT di,LAST_DAY(di),MONTH(di),DATE_FORMAT(di,'%M'),YEAR(di),DATE_FORMAT(di,'%Y%m'),DATE_FORMAT(di,'%b-%Y'),
((MONTH(di)-1) DIV 2)+1,
DATE_ADD(MAKEDATE(YEAR(di),1), INTERVAL (((MONTH(di)-1) DIV 2)*2) MONTH),
LAST_DAY(DATE_ADD(MAKEDATE(YEAR(di),1), INTERVAL (((MONTH(di)-1) DIV 2)*2+1) MONTH)),
CONCAT(((MONTH(di)-1) DIV 2)+1,'º bimestre'),CONCAT(YEAR(di),'B',((MONTH(di)-1) DIV 2)+1),
QUARTER(di),DATE_ADD(MAKEDATE(YEAR(di),1),INTERVAL ((QUARTER(di)-1)*3) MONTH),
LAST_DAY(DATE_ADD(MAKEDATE(YEAR(di),1),INTERVAL ((QUARTER(di)-1)*3+2) MONTH)),
CONCAT(QUARTER(di),'º trimestre'),CONCAT(YEAR(di),'T',QUARTER(di)),
((MONTH(di)-1) DIV 6)+1,DATE_ADD(MAKEDATE(YEAR(di),1),INTERVAL (((MONTH(di)-1) DIV 6)*6) MONTH),
LAST_DAY(DATE_ADD(MAKEDATE(YEAR(di),1),INTERVAL (((MONTH(di)-1) DIV 6)*6+5) MONTH)),
CONCAT(((MONTH(di)-1) DIV 6)+1,'º semestre'),CONCAT(YEAR(di),'S',((MONTH(di)-1) DIV 6)+1)
FROM meses;
