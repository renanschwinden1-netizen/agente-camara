import re
from youtube_transcript_api import YouTubeTranscriptApi
import yt_dlp

CANAL_CAMARA_STREAMS = "https://www.youtube.com/@CamaraSAI/streams"
CANAL_CAMARA_VIDEOS = "https://www.youtube.com/@CamaraSAI/videos"


def extrair_video_id(url_ou_id: str) -> str:
    """Aceita tanto o link completo do YouTube quanto apenas o ID do vídeo."""
    padrao = r"(?:v=|\/|youtu\.be\/)([0-9A-Za-z_-]{11})"
    match = re.search(padrao, url_ou_id)
    if match:
        return match.group(1)
    if len(url_ou_id.strip()) == 11:
        return url_ou_id.strip()
    raise ValueError(f"Não foi possível extrair o ID do vídeo de: {url_ou_id}")


def listar_ultimos_videos(url_canal: str = CANAL_CAMARA_STREAMS, limite: int = 8):
    """Lista os vídeos/transmissões mais recentes do canal @CamaraSAI sem precisar de chave de API."""
    opcoes = {
        "quiet": True,
        "extract_flat": True,
        "playlistend": limite,
    }
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        info = ydl.extract_info(url_canal, download=False)
        entradas = info.get("entries", []) if info else []

    videos = []
    for e in entradas:
        if not e:
            continue
        vid = e.get("id")
        if vid:
            videos.append({
                "id": vid,
                "titulo": e.get("title", "Sem título"),
                "url": f"https://www.youtube.com/watch?v={vid}",
            })
    return videos


def listar_ultimas_sessoes(limite: int = 8):
    """Busca primeiro na aba de transmissões ao vivo (/streams) e, se vazio, tenta /videos."""
    videos = listar_ultimos_videos(CANAL_CAMARA_STREAMS, limite=limite)
    if not videos:
        videos = listar_ultimos_videos(CANAL_CAMARA_VIDEOS, limite=limite)
    return videos


def baixar_transcricao(url_ou_id: str, idiomas=("pt", "pt-BR")):
    """Baixa a transcrição (legenda) do vídeo em português."""
    video_id = extrair_video_id(url_ou_id)
    api = YouTubeTranscriptApi()
    try:
        trechos = api.fetch(video_id, languages=list(idiomas))
        texto_completo = " ".join(t.text.strip() for t in trechos if t.text.strip())
        return texto_completo
    except Exception as e:
        raise RuntimeError(f"Erro ao baixar legenda do vídeo {video_id}: {e}")


if __name__ == "__main__":
    print("Buscando transmissões mais recentes em @CamaraSAI ...")
    ultimos = listar_ultimas_sessoes(limite=5)
    for i, v in enumerate(ultimos, start=1):
        print(f"{i}. {v['titulo']} — {v['url']}")

    if ultimos:
        escolha = input("\nQual número deseja baixar a transcrição? (Enter = 1): ").strip()
        idx = int(escolha) - 1 if escolha.isdigit() else 0
        escolhido = ultimos[idx]
        print(f"\nBaixando transcrição de: {escolhido['titulo']} ...")
        texto = baixar_transcricao(escolhido["url"])
        print(f"Sucesso! ({len(texto)} caracteres)")
        print("Prévia:\n", texto[:500], "...")
