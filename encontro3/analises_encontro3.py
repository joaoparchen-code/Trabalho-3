"""Exportação das células do notebook; execute com o MySQL iniciado."""

# %% Célula 2
from pathlib import Path
import sys, json, platform
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import seaborn as sns
from IPython.display import display, Markdown
from decimal import Decimal
from apoio import (ROOT, OUT, FIG, abrir_conexao, consultar, criar_dimtempo, carregar,
                   preparar, agregar, salvar_tabela, numero, normalizar, barras, finalizar)
sns.set_theme(style="whitegrid", font_scale=0.95)
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False})
def nota(texto):
    display(Markdown("**Interpretação:** " + texto))
print("Python:", platform.python_version(), "| Pandas:", pd.__version__)

# %% Célula 4
with abrir_conexao() as connection:
    dimtempo = criar_dimtempo(connection)
    bruto, dimensoes, controle_sql, cobertura_arquivo = carregar(connection)
tabela = preparar(bruto, dimensoes, dimtempo)
assert len(tabela) == int(controle_sql.loc[0, "registros"])
for campo, sqlcampo in [("pa_qtdpro", "qtdpro"), ("pa_qtdapr", "qtdapr")]:
    assert Decimal(int(tabela[campo].sum())) == Decimal(controle_sql.loc[0, sqlcampo])
for campo, sqlcampo in [("pa_valpro_centavos", "valpro"), ("pa_valapr_centavos", "valapr")]:
    assert Decimal(int(tabela[campo].sum())) == Decimal(controle_sql.loc[0, sqlcampo]) * 100
print(f"{len(tabela):,} registros de Ijuí; {len(bruto.columns)} colunas originais.")
print("Relacionamentos não multiplicaram registros e os totais conferem com o SQL.")
display(dimtempo[["anomes", "anobi", "anotri", "anosem"]].tail(6))
display(tabela[["pa_coduni", "estabelecimento", "pa_proc_id", "procedimento", "pa_qtdapr"]].head())
salvar_tabela(cobertura_arquivo, "cobertura_arquivos_movimento")

# %% Célula 6
qualidade = pd.DataFrame({
    "indicador": ["CID principal ausente/não informado", "CID informado sem descrição", "Idade não disponível", "Sexo não exigido", "Origem não identificada", "Repetições excedentes (62 campos)", "Quantidade produzida negativa", "Quantidade aprovada negativa"],
    "registros": [int((~tabela.cid_informado).sum()), int((tabela.cid_informado & tabela.diagnostico.isna()).sum()), int(tabela.idade_anos.isna().sum()), int(tabela.sexo.eq("Não exigido").sum()), int(tabela.origem.eq("Não identificada").sum()), int(bruto.duplicated().sum()), int(tabela.pa_qtdpro.lt(0).sum()), int(tabela.pa_qtdapr.lt(0).sum())]
})
salvar_tabela(qualidade, "qualidade"); display(qualidade)
barras(qualidade, "indicador", ["registros"], ["Registros"], "Qualidade do recorte de Ijuí", "01_qualidade", unidade="Número de registros")
nota(f"Há {numero(bruto.duplicated().sum())} repetições além da primeira ocorrência nos campos originais. Nenhuma foi removida. A distribuição de idade usa somente {numero(tabela.idade_anos.notna().sum())} registros com idade interpretável; não descreve pessoas únicas.")

# %% Célula 8
ultimo = tabela.movimento.max().to_period("M")
meses_disponiveis = set(pd.to_datetime(cobertura_arquivo.movimento, format="%Y%m").dt.to_period("M"))
periodos = []
for nome, inicio, fim in [
    ("Último mês disponível", ultimo, ultimo),
    ("Bimestre de calendário", pd.Period(year=ultimo.year, month=((ultimo.month-1)//2)*2+1, freq="M"), pd.Period(year=ultimo.year, month=((ultimo.month-1)//2)*2+2, freq="M")),
    ("Trimestre de calendário", pd.Period(year=ultimo.year, month=((ultimo.month-1)//3)*3+1, freq="M"), pd.Period(year=ultimo.year, month=((ultimo.month-1)//3)*3+3, freq="M")),
    ("Janela móvel: 2 meses", ultimo-1, ultimo),
    ("Janela móvel: 3 meses", ultimo-2, ultimo)
]:
    esperados = set(pd.period_range(inicio, fim, freq="M"))
    observados = esperados & meses_disponiveis
    subset = tabela[tabela.movimento.dt.to_period("M").isin(esperados)]
    periodos.append({"periodo": nome, "inicio": str(inicio), "fim": str(fim),
        "meses_presentes": ", ".join(map(str, sorted(observados))),
        "meses_ausentes": ", ".join(map(str, sorted(esperados-observados))),
        "cobertura": f"{len(observados)}/{len(esperados)} meses",
        "situacao": "Arquivos presentes" if observados==esperados else "INCOMPLETO",
        "quantidade_produzida_observada": subset.pa_qtdpro.sum(),
        "quantidade_aprovada_observada": subset.pa_qtdapr.sum()})
periodos = salvar_tabela(pd.DataFrame(periodos), "periodos_e_cobertura")
display(periodos)
nota(f"O último movimento disponível é {ultimo}. Os totais observados de bimestre/trimestre só podem ser apresentados com sua cobertura. Se as somas coincidirem com o mês, isso decorre da ausência dos outros arquivos, não de produção zero nesses meses.")

# %% Célula 10
mensal = salvar_tabela(agregar(tabela, "movimento").sort_values("movimento"), "producao_por_movimento")
fig, axes = plt.subplots(2, 1, figsize=(11, 8), layout="constrained")
x = np.arange(len(mensal)); labels = mensal.movimento.dt.strftime("%Y-%m")
axes[0].bar(x-.18, mensal.qtd_produzida.astype(float), .36, label="Produzida", color="#4C78A8")
axes[0].bar(x+.18, mensal.qtd_aprovada.astype(float), .36, label="Aprovada", color="#20A387")
axes[0].set_xticks(x, labels); axes[0].set_ylabel("Quantidade"); axes[0].legend()
axes[0].set_title("Produção por mês de movimento disponível")
axes[0].yaxis.set_major_formatter(FuncFormatter(lambda x,pos:numero(x)))
axes[1].scatter(x, mensal.valor_medio_aprovado, s=90, color="#7656A3")
axes[1].set_xticks(x, labels); axes[1].set_ylabel("R$ aprovados / unidade aprovada")
axes[1].set_title("Valor médio aprovado — razão de totais")
axes[1].set_ylim(bottom=0,top=max(1,float(mensal.valor_medio_aprovado.max())*1.25))
axes[1].yaxis.set_major_formatter(FuncFormatter(lambda x,pos:numero(x,2)))
for i,valor in enumerate(mensal.valor_medio_aprovado):
    if pd.notna(valor): axes[1].annotate("R$ "+numero(valor,2),(i,valor),xytext=(0,10),textcoords="offset points",ha="center")
finalizar(fig, "02_temporal_e_valor_medio")
if len(mensal) < 2:
    nota("Há somente um mês de movimento. Picos, quedas e evolução do gasto médio não são estimáveis com esta cobertura. O notebook calculará essas comparações quando novos arquivos estiverem presentes.")
else:
    ordinais = mensal.movimento.dt.to_period("M").astype('int64')
    mensal["variacao_pct_consecutiva"] = (100*(mensal.qtd_aprovada/mensal.qtd_aprovada.shift().replace(0,np.nan)-1)).where(ordinais.diff().eq(1))
    display(mensal[["movimento", "qtd_aprovada", "variacao_pct_consecutiva"]])
    pico = mensal.loc[mensal.qtd_aprovada.idxmax()]
    nota(f"O maior total observado foi {numero(pico.qtd_aprovada)} no movimento {pico.movimento:%Y-%m}. A variação só é exibida para meses consecutivos; diferenças podem refletir processamento e composição da produção, não apenas demanda.")

# %% Célula 12
competencias = salvar_tabela(agregar(tabela, "competencia").sort_values("competencia"), "competencias_dentro_do_movimento")
competencias["rotulo"] = competencias.competencia.dt.strftime("%Y-%m")
barras(competencias, "rotulo", ["qtd_produzida", "qtd_aprovada"], ["Produzida", "Aprovada"], "Competências presentes no recorte — cobertura parcial", "03_competencias_parciais", n=20)
mesmo_mes = tabela.pa_mvm.eq(tabela.pa_cmp)
nota(f"{numero(100*mesmo_mes.mean(),1)}% dos registros têm competência igual ao mês de movimento; {numero((~mesmo_mes).sum())} pertencem a outras competências. Não interpretar o maior volume em agosto como crescimento em relação aos meses anteriores sem carregar seus arquivos de movimento.")

# %% Célula 14
procedimentos = salvar_tabela(agregar(tabela, ["pa_proc_id", "procedimento_rotulo"]).sort_values("qtd_aprovada", ascending=False), "ranking_procedimentos")
barras(procedimentos, "procedimento_rotulo", ["qtd_produzida", "qtd_aprovada"], ["Produzida", "Aprovada"], "10 procedimentos com maior quantidade aprovada", "04_procedimentos")
perfis = salvar_tabela(agregar(tabela, "perfil_procedimento"), "perfil_procedimentos")
barras(perfis, "perfil_procedimento", ["qtd_produzida", "qtd_aprovada"], ["Produzida", "Aprovada"], "Perfis de procedimentos — classificação exploratória", "05_perfis")
auditoria = tabela[["pa_proc_id","procedimento","pa_cbocod","ocupacao","pa_coduni","estabelecimento","perfil_procedimento","quimioterapia","radioterapia","saude_mental","atencao_basica","ubs_identificada"]].drop_duplicates()
salvar_tabela(auditoria, "auditoria_classificacao")
lider = procedimentos.iloc[0]
nota(f"O procedimento com maior quantidade aprovada é **{lider.procedimento_rotulo}**, com {numero(lider.qtd_aprovada)} unidades. Somar procedimentos diferentes caracteriza o volume administrativo; não equivale ao número de consultas ou de pessoas.")

# %% Célula 16
estabelecimentos = salvar_tabela(agregar(tabela, ["pa_coduni","estabelecimento_rotulo"]).sort_values("qtd_aprovada",ascending=False), "ranking_estabelecimentos")
barras(estabelecimentos, "estabelecimento_rotulo", ["qtd_produzida","qtd_aprovada"], ["Produzida","Aprovada"], "Estabelecimentos — quantidade produzida e aprovada", "06_estabelecimentos")
barras(estabelecimentos.sort_values("diferenca_qtd",ascending=False), "estabelecimento_rotulo", ["diferenca_qtd"], ["Produzida − aprovada"], "Maiores diferenças de quantidade por estabelecimento", "07_diferencas_estabelecimentos")
participacao_top3 = 100*estabelecimentos.head(3).qtd_aprovada.sum()/estabelecimentos.qtd_aprovada.sum()
lider_est = estabelecimentos.iloc[0]
nota(f"Os três primeiros estabelecimentos concentram {numero(participacao_top3,1)}% da quantidade aprovada. **{lider_est.estabelecimento_rotulo}** lidera com {numero(lider_est.qtd_aprovada)} unidades. Essa concentração deve ser analisada considerando o tipo de produção, especialmente dispensação de medicamentos; não é um ranking de qualidade assistencial.")

# %% Célula 18
sexo = salvar_tabela(agregar(tabela, "sexo"), "perfil_sexo")
faixas = salvar_tabela(agregar(tabela, "faixa_etaria"), "perfil_faixa_etaria")
barras(sexo, "sexo", ["registros"], ["Registros"], "Sexo informado nos registros", "08_sexo", unidade="Registros")
ordem_faixas = ["0–17","18–39","40–59","60–79","80–130","Não disponível"]
matriz = pd.crosstab(tabela.faixa_etaria, tabela.sexo).reindex(ordem_faixas,fill_value=0)
salvar_tabela(matriz.reset_index(), "matriz_idade_sexo")
fig,ax=plt.subplots(figsize=(10,6),layout="constrained")
sns.heatmap(matriz,annot=True,fmt="d",cmap="Blues",ax=ax)
ax.set_title("Registros por faixa etária e sexo"); ax.set_xlabel("Sexo"); ax.set_ylabel("")
ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
finalizar(fig,"09_idade_sexo")
idade_valida=tabela.idade_anos.dropna()
nota(f"Idade disponível em {numero(len(idade_valida))} registros ({numero(100*len(idade_valida)/len(tabela),1)}%). A mediana nesses registros é {numero(idade_valida.median(),1)} anos. Registros sem idade permanecem no grupo 'Não disponível'; o perfil não deve ser generalizado como distribuição da população de Ijuí.")

# %% Célula 20
com_cid = tabela[tabela.cid_informado]
diagnosticos = salvar_tabela(agregar(com_cid,["pa_cidpri","diagnostico_rotulo"]).sort_values("registros",ascending=False), "ranking_diagnosticos")
barras(diagnosticos,"diagnostico_rotulo",["registros"],["Registros"],"Diagnósticos principais mais frequentes", "10_diagnosticos", unidade="Registros com CID informado")
condicoes = salvar_tabela(agregar(tabela[tabela.grupo_diagnostico.ne("Outros/sem informação")], "grupo_diagnostico"), "condicoes_selecionadas")
display(condicoes[["grupo_diagnostico","registros","qtd_produzida","qtd_aprovada"]])
if len(condicoes):
    barras(condicoes,"grupo_diagnostico",["registros"],["Registros"],"Condições selecionadas no diagnóstico principal", "11_condicoes", unidade="Registros")
nota(f"Há {numero(len(com_cid))} registros com CID principal informado. Em {numero((com_cid.diagnostico.isna()).sum())} deles não foi encontrada descrição no catálogo. As condições selecionadas são apenas uma parte dos diagnósticos presentes.")

# %% Célula 22
origem = salvar_tabela(agregar(tabela,"origem"),"origem_local_externa")
municipios = salvar_tabela(agregar(tabela,["pa_munpcn","municipio_paciente"]).sort_values("registros",ascending=False),"ranking_municipios_origem")
municipios["rotulo"]=municipios.municipio_paciente.fillna("Não identificado")+" ["+municipios.pa_munpcn.fillna("?")+"]"
barras(municipios,"rotulo",["registros"],["Registros"],"Municípios de origem — dez maiores contagens", "12_origens",unidade="Registros")
barras(origem,"origem",["qtd_produzida","qtd_aprovada"],["Produzida","Aprovada"],"Produção por origem da residência", "13_origem_local_externa")
externos = tabela.origem.eq("Outros municípios")
nota(f"{numero(externos.sum())} registros ({numero(100*externos.mean(),1)}% do recorte) informam residência em outros municípios. Eles somam {numero(tabela.loc[externos,'pa_qtdapr'].sum())} unidades aprovadas. São {numero(tabela.loc[externos,'pa_munpcn'].nunique())} municípios externos identificados. Não são contagens de pacientes únicos nem uma medida isolada de dificuldade de acesso.")

# %% Célula 24
geral = agregar(tabela.assign(recorte="Ijuí"),"recorte")
salvar_tabela(geral,"indicadores_gerais");display(geral)
barras(geral,"recorte",["valor_produzido","valor_aprovado"],["Apresentado","Aprovado"],"Valores apresentados e aprovados — Ijuí", "14_financeiro", unidade="Reais (R$)")
g = geral.iloc[0]
nota(f"O recorte apresenta R$ {numero(g.valor_produzido,2)} e aprova R$ {numero(g.valor_aprovado,2)}. A diferença é R$ {numero(g.diferenca_reais,2)}; o valor aprovado corresponde a {numero(g.aprovacao_valor_pct,1)}% do apresentado. A razão valor/quantidade aprovada é R$ {numero(g.valor_medio_aprovado,2)} por unidade, influenciada pelo mix de procedimentos.")
zero_valor=tabela.pa_qtdapr.gt(0) & tabela.pa_valapr_centavos.eq(0)
nota(f"{numero(zero_valor.sum())} registros têm quantidade aprovada positiva e valor aprovado zero. Eles permanecem nos totais: valor zero não comprova ausência de prestação nem erro. A evolução do valor médio está no painel temporal; só poderá ser avaliada após ampliar os meses de movimento.")

# %% Célula 26
linhas=[]
for flag,nome in [("quimioterapia","Quimioterapia (triagem)"),("radioterapia","Radioterapia (triagem)"),("saude_mental","Saúde mental (triagem)"),("atencao_basica","Atenção básica (triagem)")]:
    subset=tabela[tabela[flag]]
    if len(subset):
        row=agregar(subset.assign(area=nome),"area").iloc[0].to_dict()
    else:
        row={"area":nome,"registros":0,"qtd_produzida":0,"qtd_aprovada":0,"valor_produzido":0.0,"valor_aprovado":0.0}
    linhas.append(row)
criticas=salvar_tabela(pd.DataFrame(linhas),"areas_criticas")
display(criticas[["area","registros","qtd_produzida","qtd_aprovada","valor_produzido","valor_aprovado"]])
barras(criticas,"area",["qtd_produzida","qtd_aprovada"],["Produzida","Aprovada"],"Áreas críticas — comparação pelos filtros explícitos", "15_areas_criticas")
mental=tabela[tabela.saude_mental]
mental_ocup=salvar_tabela(agregar(mental,["pa_cbocod","ocupacao"]),"saude_mental_por_ocupacao")
display(mental_ocup[["pa_cbocod","ocupacao","registros","qtd_aprovada"]])
cronicos_ab=tabela[tabela.atencao_basica & tabela.grupo_diagnostico.isin(["Hipertensão (I10–I15)","Diabetes (E10–E14)"])]
nota(f"A triagem identificou {numero(tabela.quimioterapia.sum())} registros de quimioterapia, {numero(tabela.radioterapia.sum())} de radioterapia, {numero(tabela.saude_mental.sum())} de saúde mental e {numero(tabela.atencao_basica.sum())} de atenção básica. O cruzamento de atenção básica com hipertensão/diabetes identifica {numero(len(cronicos_ab))} registros. Isso não comprova acompanhamento longitudinal de doenças crônicas.")
ubs=tabela[tabela.ubs_identificada]
salvar_tabela(agregar(ubs,["pa_coduni","estabelecimento_rotulo"]),"ubs_identificadas_por_nome")
nota(f"Foram identificadas {numero(ubs.pa_coduni.nunique())} unidades por termos UBS/ESF/posto/unidade básica no nome. A eventual produção consolidada sob secretaria, posto central ou outro nome exige revisão cadastral; não classificar automaticamente essas unidades como UBS.")

# %% Célula 28
concentracao=estabelecimentos[["estabelecimento_rotulo","qtd_aprovada"]].copy()
concentracao["participacao_pct"]=100*concentracao.qtd_aprovada/concentracao.qtd_aprovada.sum()
concentracao["acumulada_pct"]=concentracao.participacao_pct.cumsum()
salvar_tabela(concentracao,"concentracao_estabelecimentos")
fig,ax=plt.subplots(figsize=(11,5),layout="constrained")
ax.plot(np.arange(1,len(concentracao)+1),concentracao.acumulada_pct,marker="o",color="#7656A3")
ax.axhline(80,color="#D18A32",linestyle="--",label="80% da quantidade")
ax.set_xlabel("Número de estabelecimentos, do maior ao menor volume")
ax.set_ylabel("Participação acumulada (%)");ax.set_ylim(0,105);ax.legend()
ax.set_title("Concentração da quantidade aprovada")
finalizar(fig,"16_concentracao")
n80=int((concentracao.acumulada_pct<80).sum()+1)
nota(f"{n80} estabelecimentos concentram pelo menos 80% da quantidade aprovada. O resultado ajuda a priorizar conferência e planejamento da produção, mas depende fortemente da composição dos procedimentos.")
display(estabelecimentos[["estabelecimento_rotulo","qtd_produzida","qtd_aprovada","aprovacao_qtd_pct","diferenca_reais"]])

# %% Célula 30
sintese = f"""
### Principais resultados do recorte
- **Cobertura:** {len(meses_disponiveis)} mês(es) de movimento presente(s); último {ultimo}. Não há base para afirmar tendência quando há somente um mês.
- **Produção:** {numero(g.registros)} registros; {numero(g.qtd_produzida)} unidades produzidas/apresentadas e {numero(g.qtd_aprovada)} aprovadas ({numero(g.aprovacao_qtd_pct,1)}% da quantidade apresentada).
- **Finanças:** R$ {numero(g.valor_aprovado,2)} aprovados; diferença para o apresentado de R$ {numero(g.diferenca_reais,2)}. A diferença não recebe uma causa presumida.
- **Concentração:** os três maiores estabelecimentos reúnem {numero(participacao_top3,1)}% da quantidade aprovada.
- **Fluxo regional:** {numero(externos.sum())} registros de residentes de outros municípios, equivalentes a {numero(100*externos.mean(),1)}% do recorte.
- **Qualidade:** {numero(bruto.duplicated().sum())} repetições excedentes mantidas; códigos especiais de idade e sexo tratados explicitamente.

### O que investigar em seguida
1. Obter os arquivos de movimento ausentes para completar bimestres e trimestres e verificar revisões antes de comparar evolução.
2. Conferir as diferenças apresentado/aprovado por procedimento e regra administrativa antes de atribuir causas.
3. Validar a triagem das áreas críticas com a tabela oficial de procedimentos e a classificação do CNES.
4. Identificar o papel das unidades que concentram produção e o mix de medicamentos, exames e consultas.
5. Avaliar municípios de origem com dados complementares de encaminhamento e regulação; esta base não mede tempo de espera nem pacientes únicos.
"""
display(Markdown(sintese))
(OUT/'interpretacao.txt').write_text(sintese,encoding='utf-8')
validacao={"registros":len(tabela),"fonte":"MySQL / siasus.pars", "municipio":"431020", "dimtempo":"siasus.dimtempo_encontro3", "meses_dimtempo":len(dimtempo), "meses_movimento":sorted(map(str,meses_disponiveis)), "totais_conferem_sql":True, "relacionamentos_preservam_linhas":True, "linhas_excluidas":0, "graficos_png":len(list(FIG.glob('*.png'))),"classificacao_areas":"Triagem exploratória auditável; não oficial"}
(OUT/'validacao.json').write_text(json.dumps(validacao,ensure_ascii=False,indent=2))
print("Resultados e gráficos salvos em:",OUT)
