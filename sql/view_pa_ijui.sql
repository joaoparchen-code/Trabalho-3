-- Pré-requisito: executar carregar_cid.sql no mesmo banco.
-- Tempo por mês de MOVIMENTO (PA_MVM), como na view fornecida.
-- AnoBimestre: AAAABn; AnoTrimestre: AAAATn.
USE siasus;
CREATE OR REPLACE SQL SECURITY INVOKER VIEW siasus.pa_ijui AS
SELECT
    dt.ano AS Ano,
    dt.mes AS Mes,
    CONCAT(dt.ano, 'B', dt.bimestre) AS AnoBimestre,
    CONCAT(dt.ano, 'T', dt.trimestre) AS AnoTrimestre,
    ca.FANTASIA AS Estabelecimento,
    pro.IP_DSCR AS Procedimento,
    cb.DS_CBO AS Ocupacao,
    pa.PA_SEXO AS pa_sexo,
    pa.PA_IDADE AS pa_idade,
    pa.PA_CIDPRI AS pa_cidpri,
    cid.cd_descr AS Diagnostico,
    mun_est.DS_NOME AS MunicipioEstabelecimento,
    mun_pac.DS_NOME AS MunicipioPaciente,
    pa.PA_QTDPRO AS pa_qtdpro,
    pa.PA_QTDAPR AS pa_qtdapr,
    pa.PA_VALPRO AS pa_valpro,
    pa.PA_VALAPR AS pa_valapr
FROM siasus.pars pa
LEFT JOIN siasus.cadgerrs ca ON pa.PA_CODUNI = ca.CNES
LEFT JOIN siasus.tb_sigtaw pro ON pa.PA_PROC_ID = pro.IP_COD
LEFT JOIN siasus.cbo cb ON pa.PA_CBOCOD = cb.CBO
LEFT JOIN siasus.cid cid ON pa.PA_CIDPRI COLLATE utf8mb4_bin = cid.cd_cod
LEFT JOIN siasus.tb_municip mun_est ON pa.PA_UFMUN = mun_est.CO_MUNICIP
LEFT JOIN siasus.tb_municip mun_pac ON pa.PA_MUNPCN = mun_pac.CO_MUNICIP
LEFT JOIN siasus.dimtempo dt ON pa.PA_MVM = dt.competencia
WHERE pa.PA_UFMUN = '431020';
SELECT COUNT(*) AS registros FROM siasus.pa_ijui;
SELECT * FROM siasus.pa_ijui LIMIT 5;
