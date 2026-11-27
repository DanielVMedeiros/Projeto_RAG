"""Contexto do chunk: embutido com o trecho e lido pelo rerank, nunca exibido (spec 04, R04.8)."""


def contexto(tipo: str, municipio: str, data: str, titulo: str | None) -> str:
    """`"{tipo} | {municipio} | {data} | {titulo}"`, calculado na hora (R04.8)."""
    return f"{tipo} | {municipio} | {data} | {titulo or ''}".rstrip(" |")


def municipio_rotulo(nome: str, uf: str | None) -> str:
    return f"{nome} - {uf}" if uf else nome


def texto_com_contexto(
    tipo: str, municipio: str, data: str, titulo: str | None, texto_chunk: str
) -> str:
    """O que vai para o embedding e para o rerank (spec 03, "Contexto no embedding")."""
    return f"{contexto(tipo, municipio, data, titulo)}\n{texto_chunk}"
