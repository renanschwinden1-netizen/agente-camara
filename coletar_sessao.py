import datetime
import io
import json
import re
import sys
import requests
from pypdf import PdfReader

BASE_URL = "https://sapl.santoamarodaimperatriz.sc.leg.br/api"
ARQUIVO_REFERENCIA = "referencia_santo_amaro.json"


def carregar_referencia():
    try:
        with open(ARQUIVO_REFERENCIA, "r", encoding="utf-8") as f:
            dados = json.load(f)
        bairros = [
            b for b in dados.get("bairros_e_localidades", [])
            if b.lower() != "todo o município"
        ]
        politicos = dados.get("legislativo", []) + dados.get("executivo", [])
        return bairros, politicos
    except FileNotFoundError:
        return [], []


def detectar_bairros(ementa, texto_pdf, lista_bairros):
    ementa_lower = (ementa or "").lower()
    encontrados = [b for b in lista_bairros if b.lower() in ementa_lower]
    if encontrados:
        return encontrados

    if texto_pdf:
        texto_lower = texto_pdf.lower()
        encontrados = [
            b for b in lista_bairros
            if b.lower() != "centro" and b.lower() in texto_lower
        ]
        if encontrados:
            return encontrados

    return ["Todo o município"]


def buscar_partido_politico(nome_autor, politicos):
    if not nome_autor:
        return "Não identificado"
    nome_lower = nome_autor.lower()
    for p in politicos:
        nome_ref = p.get("nome", "").lower()
        apelido_ref = (p.get("apelido") or "").lower()
        if nome_ref in nome_lower or nome_lower in nome_ref or (apelido_ref and apelido_ref in nome_lower):
            return p.get("partido_atual") or p.get("partido_eleicao_2024", "Não identificado")
    return "Não identificado"


def buscar_mapa_tipos():
    url = f"{BASE_URL}/materia/tipomaterialegislativa/?page_size=100"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return {
        str(t["id"]): t.get("descricao", str(t["id"]))
        for t in resp.json().get("results", [])
    }


def buscar_autor_materia(materia_id, cache_autores):
    url = f"{BASE_URL}/materia/autoria/?materia={materia_id}"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        resultados = resp.json().get("results", [])
        if not resultados:
            return "Não informado"

        autor_id = resultados[0].get("autor")
        if autor_id in cache_autores:
            return cache_autores[autor_id]

        resp_autor = requests.get(f"{BASE_URL}/base/autor/{autor_id}/", timeout=15)
        resp_autor.raise_for_status()
        nome = resp_autor.json().get("nome", "Não informado")
        cache_autores[autor_id] = nome
        return nome
    except Exception:
        return "Não informado"


def extrair_texto_pdf(url_pdf):
    if not url_pdf:
        return ""
    url_segura = url_pdf.replace("http://", "https://", 1)
    try:
        resp = requests.get(url_segura, timeout=20)
        resp.raise_for_status()
        leitor = PdfReader(io.BytesIO(resp.content))
        return "\n".join(p.extract_text() or "" for p in leitor.pages).strip()
    except Exception:
        return ""


def extrair_pistas_pdf(texto_pdf):
    """Procura valores em R$ e números de leis citados no PDF."""
    if not texto_pdf:
        return "PDF sem texto extraível ou indisponível."
    
    valores = list(set(re.findall(r"R\$\s*[\d\.,]+", texto_pdf)))
    leis = list(set(re.findall(r"Lei(?:\s+Municipal|\s+Complementar)?\s*n[º°]?\s*[\d\./]+", texto_pdf, flags=re.IGNORECASE)))
    
    partes = [f"Texto extraído ({len(texto_pdf)} caracteres)."]
    if valores:
        partes.append(f"Valores citados: {', '.join(valores[:5])}.")
    if leis:
        partes.append(f"Leis citadas: {', '.join(leis[:5])}.")
    partes.append("Pendente de revisão editorial.")
    return " ".join(partes)


def buscar_ultima_data_apresentacao():
    """Consulta as matérias mais recentes na API do SAPL e retorna a última data."""
    url = f"{BASE_URL}/materia/materialegislativa/"
    params = {"o": "-data_apresentacao", "page_size": 10}
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    resultados = resp.json().get("results", [])
    if not resultados:
        raise ValueError("Nenhuma matéria encontrada na API do SAPL.")

    hoje = datetime.date.today().isoformat()
    for m in resultados:
        data_ap = m.get("data_apresentacao") or ""
        if data_ap and data_ap <= hoje:
            return data_ap

    return resultados[0].get("data_apresentacao")


def coletar_por_data(data_alvo):
    print(f"Buscando matérias apresentadas em {data_alvo} ...")
    bairros, politicos = carregar_referencia()
    mapa_tipos = buscar_mapa_tipos()
    cache_autores = {}

    url = f"{BASE_URL}/materia/materialegislativa/"
    params = {"data_apresentacao": data_alvo, "page_size": 50}
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    materias = resp.json().get("results", [])

    print(f"Encontradas {len(materias)} matérias. Processando...\n")
    itens = []

    for m in materias:
        m_id = m.get("id")
        tipo_nome = mapa_tipos.get(str(m.get("tipo")), f"Tipo {m.get('tipo')}")
        numero = f"{m.get('numero')}/{m.get('ano')}"
        ementa = (m.get("ementa") or "").strip()
        link_pdf = m.get("texto_original")
        if link_pdf:
            link_pdf = link_pdf.replace("http://", "https://", 1)

        autor = buscar_autor_materia(m_id, cache_autores)
        partido = buscar_partido_politico(autor, politicos)
        texto_pdf = extrair_texto_pdf(link_pdf)
        bairros_detectados = detectar_bairros(ementa, texto_pdf, bairros)

        print(f"  - {tipo_nome} {numero} | {autor} ({partido}) | Bairros: {bairros_detectados}")

        itens.append({
            "tipo": tipo_nome,
            "numero_materia": numero,
            "titulo": ementa[:90] + ("..." if len(ementa) > 90 else ""),
            "autor": autor,
            "partido_autor": partido,
            "bairros_afetados": bairros_detectados,
            "o_que_foi_dito": ementa,
            "o_que_diz_o_documento": extrair_pistas_pdf(texto_pdf),
            "status_checagem": "em_apuracao",
            "link_fonte_oficial": link_pdf or f"https://sapl.santoamarodaimperatriz.sc.leg.br/materia/{m_id}"
        })

    bloco_sessao = {
        "sessoes": [
            {
                "id": f"{data_alvo}-sessao",
                "data_sessao": data_alvo,
                "tipo": "Sessão Ordinária",
                "numero": None,
                "link_video": None,
                "status_publicacao": "rascunho",
                "link_opiniao": None,
                "resumo_geral": f"Rascunho automático com {len(itens)} matéria(s) apresentadas em {data_alvo}.",
                "itens": itens
            }
        ]
    }

    arquivo_saida = f"rascunho_sessao_{data_alvo}.json"
    with open(arquivo_saida, "w", encoding="utf-8") as f:
        json.dump(bloco_sessao, f, ensure_ascii=False, indent=2)

    print(f"\nPronto! Sessão completa salva em: {arquivo_saida}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        data_alvo = sys.argv[1]
        print(f"Usando data informada manualmente: {data_alvo}")
    else:
        data_alvo = buscar_ultima_data_apresentacao()
        print(f"Última data com matérias encontrada automaticamente: {data_alvo}")

    coletar_por_data(data_alvo)
