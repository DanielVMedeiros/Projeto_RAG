"""Segmentação de uma edição em atos (spec 04, R04.1 a R04.6 e R04.10).

1. Remove as linhas repetidas em mais de metade das páginas (cabeçalho e rodapé do jornal).
2. Percorre as linhas em ordem; uma linha que casa um padrão de cabeçalho inicia um ato,
   que vai até a linha anterior ao próximo cabeçalho ou até o fim da edição. Um cabeçalho
   com número que aparece 3 ou mais vezes na edição é citação ("nos termos da PORTARIA
   Nº 02 DE 01/01/2025"), não início de ato.
3. O trecho antes do primeiro cabeçalho não tem dono: vira atos `outro` por parágrafo
   (`fallback`), em pedaços de até 1500 caracteres, em vez de ser descartado.
"""

import hashlib
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from diarios_pipeline.segmentacao.normalizacao import normalizar_linha, remover_repetidas
from diarios_pipeline.segmentacao.padroes import Padrao, TipoAto, classificar

VERSAO_SEGMENTACAO = "1"  # suba ao mudar uma regra: as edições são resegmentadas (R04.11)
LIMITE_FALLBACK = 1500  # caracteres (R04.5)
# Um cabeçalho numerado repetido 3 ou mais vezes na edição é citação. Duas vezes
# acontece com republicação e anexo: fica.
MIN_REPETICOES_CITACAO = 3

MetodoSegmentacao = Literal["cabecalho", "fallback"]
Linha = tuple[int, str]  # (número da página, texto da linha)


@dataclass(frozen=True, slots=True)
class AtoSegmentado:
    id: str
    ordem: int
    tipo: TipoAto
    titulo: str | None
    texto: str
    pagina_inicio: int
    pagina_fim: int
    metodo_segmentacao: MetodoSegmentacao


@dataclass
class _Bloco:
    """Ato em construção."""

    tipo: TipoAto
    titulo: str | None
    metodo: MetodoSegmentacao
    linhas: list[Linha]


def normalizar_texto(texto: str) -> str:
    """Texto normalizado para o id do ato: a normalização de linha aplicada ao texto todo."""
    return normalizar_linha(texto)


def id_ato(edicao_id: str, texto: str) -> str:
    """`sha1(edicao_id + ':' + sha1(texto_normalizado))[:16]` (R04.10)."""
    interno = hashlib.sha1(normalizar_texto(texto).encode("utf-8")).hexdigest()
    return hashlib.sha1(f"{edicao_id}:{interno}".encode()).hexdigest()[:16]


def chave_citacao(linha: str) -> str:
    """Chave para comparar cabeçalhos repetidos: sem pontuação, sem "NO" e sem zeros à
    esquerda, para que "PORTARIA “P” Nº 02 DE 01/01/2025." e "... N° 002 DE 01/01/2025>"
    contem como a mesma linha."""
    texto = re.sub(r"[^A-Z0-9 ]+", " ", normalizar_linha(linha))
    texto = re.sub(r"\bN ?O\b", " ", texto)
    texto = re.sub(r"\b0+(\d)", r"\1", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _texto(linhas: Sequence[Linha]) -> str:
    """Junta as linhas, sem espaços nas pontas e sem linhas em branco em sequência."""
    texto = "\n".join(li.rstrip() for _, li in linhas)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def _paragrafos(linhas: Sequence[Linha]) -> list[list[Linha]]:
    """Divide em parágrafos nas linhas em branco (os blocos do PDF vêm separados assim)."""
    paragrafos: list[list[Linha]] = []
    atual: list[Linha] = []
    for pagina, linha in linhas:
        if linha.strip():
            atual.append((pagina, linha))
        elif atual:
            paragrafos.append(atual)
            atual = []
    if atual:
        paragrafos.append(atual)
    return paragrafos


def _fallback(linhas: list[Linha]) -> list[_Bloco]:
    """Trecho sem cabeçalho: um ato `outro` se for curto; se passar de 1500 caracteres,
    parágrafos agrupados em atos de até 1500 caracteres (R04.5). Um parágrafo maior que
    o limite vira um ato sozinho: ele não é cortado no meio."""
    if len(_texto(linhas)) <= LIMITE_FALLBACK:
        return [_Bloco("outro", None, "fallback", linhas)]
    blocos: list[_Bloco] = []
    atual: list[Linha] = []
    for paragrafo in _paragrafos(linhas):
        candidato = [*atual, (paragrafo[0][0], ""), *paragrafo] if atual else paragrafo
        if atual and len(_texto(candidato)) > LIMITE_FALLBACK:
            blocos.append(_Bloco("outro", None, "fallback", atual))
            atual = paragrafo
        else:
            atual = candidato
    if atual:
        blocos.append(_Bloco("outro", None, "fallback", atual))
    return blocos


def _cabecalhos(
    linhas_por_pagina: Sequence[Sequence[str]], padroes: tuple[Padrao, ...] | None
) -> dict[tuple[int, int], TipoAto]:
    """Posição (página, linha) de cada cabeçalho e seu tipo, já sem as citações."""
    candidatos = {
        (i, j): tipo
        for i, linhas in enumerate(linhas_por_pagina)
        for j, linha in enumerate(linhas)
        if linha.strip() and (tipo := classificar(linha, padroes)) is not None
    }
    chaves = {pos: chave_citacao(linhas_por_pagina[pos[0]][pos[1]]) for pos in candidatos}
    repeticoes = Counter(chaves.values())
    return {
        pos: tipo
        for pos, tipo in candidatos.items()
        if repeticoes[chaves[pos]] < MIN_REPETICOES_CITACAO or not re.search(r"\d", chaves[pos])
    }


def segmentar(
    edicao_id: str,
    paginas: Sequence[str],
    *,
    primeira_pagina: int = 1,
    padroes: tuple[Padrao, ...] | None = None,
) -> list[AtoSegmentado]:
    """Atos da edição, em ordem de leitura (R04.1).

    `paginas[i]` é a página `primeira_pagina + i`.
    """
    linhas_por_pagina = remover_repetidas(paginas)
    cabecalhos = _cabecalhos(linhas_por_pagina, padroes)

    blocos: list[_Bloco] = []
    sem_dono: list[Linha] = []
    atual: _Bloco | None = None
    for i, linhas in enumerate(linhas_por_pagina):
        numero = primeira_pagina + i
        for j, linha in enumerate(linhas):
            tipo = cabecalhos.get((i, j))
            if tipo is not None:
                atual = _Bloco(tipo, linha.strip(), "cabecalho", [(numero, linha)])
                blocos.append(atual)
            elif atual is not None:
                atual.linhas.append((numero, linha))
            else:
                sem_dono.append((numero, linha))

    if _texto(sem_dono):
        blocos = _fallback(sem_dono) + blocos

    atos: list[AtoSegmentado] = []
    vistos: Counter[str] = Counter()
    for bloco in blocos:
        texto = _texto(bloco.linhas)
        if not texto:
            continue
        paginas_com_texto = [p for p, li in bloco.linhas if li.strip()]
        ato_id = id_ato(edicao_id, texto)
        # Dois atos idênticos na mesma edição teriam o mesmo id: o segundo entra com o
        # número da repetição na conta.
        repeticao = vistos[ato_id]
        vistos[ato_id] += 1
        if repeticao:
            ato_id = id_ato(edicao_id, f"{texto}\n#{repeticao}")
        atos.append(
            AtoSegmentado(
                id=ato_id,
                ordem=len(atos),
                tipo=bloco.tipo,
                titulo=bloco.titulo,
                texto=texto,
                pagina_inicio=min(paginas_com_texto),
                pagina_fim=max(paginas_com_texto),
                metodo_segmentacao=bloco.metodo,
            )
        )
    return atos
