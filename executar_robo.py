import os
import coletar_sessao as cs
import coletar_youtube as cy
import resumir_sessao as rs


def main():
    print("=== 1. Coletando matérias do SAPL ===")
    try:
        ultima_data = cs.buscar_ultima_data_apresentacao()
        print(f"Última data encontrada: {ultima_data}")
        cs.coletar_por_data(ultima_data)
    except Exception as e:
        print(f"Erro na coleta do SAPL: {e}")

    print("\n=== 2. Buscando última sessão no YouTube (@CamaraSAI) ===")
    try:
        videos = cy.listar_ultimas_sessoes(limite=3)
        if not videos:
            print("Nenhum vídeo encontrado.")
            return

        video = videos[0]
        print(f"Vídeo mais recente: {video['titulo']} ({video['url']})")

        transcricao = cy.baixar_transcricao(video["url"])
        print(f"Transcrição obtida: {len(transcricao)} caracteres")

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            print("Aviso: GEMINI_API_KEY não configurada. Pulando resumo.")
            return

        resumo = rs.gerar_resumo_sessao(
            transcricao=transcricao,
            titulo_video=video["titulo"],
            api_key=api_key,
        )

        arquivo_resumo = f"resumo_{video['id']}.md"
        with open(arquivo_resumo, "w", encoding="utf-8") as f:
            f.write(f"# {video['titulo']}\n\n")
            f.write(f"Link: {video['url']}\n\n")
            f.write(resumo)

        print(f"Resumo salvo com sucesso em: {arquivo_resumo}")
    except Exception as e:
        print(f"Erro no processamento do YouTube/Resumo: {e}")


if __name__ == "__main__":
    main()
