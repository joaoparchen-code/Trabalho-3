"""Executa a análise final e exporta a apresentação HTML, interrompendo em erros."""
from pathlib import Path
import os
import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter
ROOT=Path(__file__).resolve().parent
folder=ROOT/'encontro3_completo'
path=folder/'Encontro_3_Analises_Estrategicas_SIASUS.ipynb'
nb=nbformat.read(path,as_version=4)
client=NotebookClient(nb,timeout=1200,kernel_name='python3',resources={'metadata':{'path':str(folder)}})
# O kernel precisa incorporar os gráficos, mesmo quando o Compose usa Agg.
os.environ["MPLBACKEND"] = "module://matplotlib_inline.backend_inline"
client.execute()
images = sum("image/png" in output.get("data", {}) for cell in nb.cells for output in cell.get("outputs", []))
if images < 16:
    raise RuntimeError(f"Esperados pelo menos 16 gráficos incorporados, encontrados {images}.")
nbformat.write(nb,path)
exporter=HTMLExporter()
exporter.exclude_input=True
body,_=exporter.from_notebook_node(nb)
(folder/'Encontro_3_Apresentacao.html').write_text(body,encoding='utf8')
print('Notebook executado e apresentação HTML atualizada.')
