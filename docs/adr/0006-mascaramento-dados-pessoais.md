# 0006. Mascaramento de dados pessoais na ingestão

Status: aceita
Data: 2026-11-25

Esta é uma decisão técnica sobre o que o sistema grava. Não é parecer jurídico sobre a LGPD.

## Contexto

Diários oficiais são públicos, mas trazem CPF de servidores nomeados, de fornecedores pessoa física e de beneficiários. O projeto republica esse conteúdo de outras formas: warehouse e índice em releases públicos do GitHub, logs do Actions e resultados de busca na API. Um CPF que entra em qualquer etapa pode vazar por todas as seguintes. A regra do `CLAUDE.md` é que nada com CPF chegue ao warehouse, ao índice, aos logs ou ao release.

## Decisão

O texto de cada página é mascarado (`diarios_core.texto.mascaramento.mascarar_cpf`, no core desde a spec 02 porque a API também mascara a consulta antes de registrá-la no log) logo depois da extração e antes de qualquer gravação. Todo CPF com dígitos verificadores corretos vira `[CPF]`, formatado ou não, inclusive com o ruído típico de OCR: espaço em volta dos separadores, vírgula no lugar de ponto e travessão no lugar de hífen. CNPJ não é mascarado, porque identifica pessoa jurídica e é necessário para a extração de contratados (spec 06). Os logs registram só quantos CPFs foram mascarados, nunca o valor.

## Alternativas

| Alternativa | Por que não |
|-------------|-------------|
| Mascarar qualquer sequência de 11 dígitos | Apaga números de processo, protocolo e telefone que ajudam na busca. A verificação dos dígitos reduz falso positivo: um número aleatório de 11 dígitos tem cerca de 1% de chance de passar. |
| Mascarar na hora de indexar ou de responder | O warehouse, que é publicado em release, ficaria com o CPF. A regra exige mascarar antes da primeira gravação. |
| Trocar o CPF por um hash | Um hash de CPF pode ser revertido por força bruta (são só 10⁹ bases possíveis). Não protege e ainda dá a impressão de que protege. |
| Mascarar também nomes de pessoas | Nomes são o conteúdo do ato (quem foi nomeado, quem foi contratado). Remover tornaria a busca inútil para o caso de uso principal. |

## Consequências

- O PDF original não é persistido (R05.13), então não há cópia sem máscara fora da pasta descartável `data/pdfs/`, que fica fora do git.
- Um CPF com dígito verificador errado (erro de digitação na publicação, ou OCR que trocou um dígito) não é mascarado. Esse é o risco residual aceito. A métrica de qualidade (R05.7) ajuda a encontrar edições de OCR ruim para revisão.
- E-mail e telefone de pessoa física, que o R05.8 deixa como opcionais, ainda não são mascarados. Se forem, entram nesta mesma função, com teste próprio.
- Uma mudança na regra de mascaramento exige subir `VERSAO_INGESTAO`, para que as edições já gravadas sejam reprocessadas.

## Evidência

Testes em `backend/pipeline/tests/test_mascaramento.py`: CPF válido formatado, sem formatação e com cinco variações de ruído de OCR; CPF inválido; CNPJ formatado e sem formatação, inclusive um CNPJ cujos 11 primeiros dígitos formam um CPF válido. A taxa real de falso positivo e de falso negativo no corpus ainda não foi medida. Isso é hipótese até a primeira carga real.
