import os
from google import genai


def gerar_resumo_sessao(transcricao: str, titulo_video: str = "", api_key: str = "") -> str:
    """Envia a transcrição completa para o Gemini e retorna um resumo estruturado."""
    chave = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not chave:
        raise ValueError("Informe a GEMINI_API_KEY para gerar o resumo.")

    client = genai.Client(api_key=chave)

    prompt = f"""
Você é um assistente de jornalismo de dados e transparência pública para o portal Monitor Santo Amaro da Imperatriz (SC).
Analise a transcrição abaixo da sessão da Câmara Municipal e ignore trechos do hino, músicas e falas puramente protocolares.

Título da transmissão: {titulo_video}

Entregue o resumo em português, de forma clara, neutra e estruturada com estes tópicos:
1. **Resumo geral da sessão** (1 parágrafo curto, pronto para publicação).
2. **Principais matérias e pautas discutidas** (lista com número de projeto/indicação/requerimento, quando citado, e o que trata).
3. **Destaques dos vereadores** (principais cobranças, posicionamentos, denúncias ou promessas relevantes, citando o nome do vereador apenas quando estiver claro na transcrição).
4. **Pontos que merecem checagem** (valores em R$, obras, prazos, bairros afetados ou afirmações factuais que valem conferir nos documentos oficiais).

Transcrição:
{transcricao}
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text or "Não foi possível gerar o resumo."
