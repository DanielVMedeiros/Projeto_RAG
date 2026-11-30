# 0003. multilingual-e5-small em ONNX int8, tokenizado pelo SentencePiece

Status: aceita (a comparação de qualidade com outros modelos fica para a spec 07)
Data: 2026-11-27

## Contexto

O vetorial precisa de um modelo de embedding que entenda português, rode em CPU via ONNX Runtime e caiba nos orçamentos: índice de no máximo 150 MB (spec 03) e API em uma máquina com 512 MB de RAM (specs 03 e 09). O custo tem que ser zero: modelo aberto, baixado uma vez, sem API paga.

## Decisão

Usamos o `intfloat/multilingual-e5-small` quantizado em int8 (`model_quantized.onnx` da conversão `Xenova/multilingual-e5-small`, 118 MB, 384 dimensões), com os prefixos `query: ` e `passage: `. O vocabulário é lido do `sentencepiece.bpe.model` (5 MB) pela biblioteca `sentencepiece`, e não do `tokenizer.json` (17 MB) pela biblioteca `tokenizers`. A arena de memória do ONNX Runtime fica desligada.

Arquivos em `data/modelos/e5-small/` (fora do git): `model_quantized.onnx`, `sentencepiece.bpe.model`, `tokenizer.json` (só para o teste de equivalência) e `config.json`.

## Alternativas

| Alternativa | Por que não |
|-------------|-------------|
| `multilingual-e5-base` (768 dimensões, cerca de 280 MB em int8) | O dobro de bytes por vetor: com 80 mil chunks o índice passaria de 270 MB, quase o dobro da meta. Mais memória na API. Pode entrar se a spec 07 mostrar ganho que justifique um ADR de orçamento. |
| `bge-m3` (1024 dimensões, cerca de 570 MB) | Não cabe nos 512 MB da API. |
| `paraphrase-multilingual-MiniLM-L12-v2` (384 dimensões) | Treinado para paráfrase, não para recuperação de consulta curta contra trecho longo. É candidato para a comparação da spec 07, não para o padrão. |
| API de embeddings hospedada | Custo e chave, contra o invariante de custo zero. A consulta também sairia da máquina. |
| `tokenizer.json` pela biblioteca `tokenizers` | Mesmos ids, mas cerca de 250 MB de RAM para carregar o vocabulário de 250 mil peças, contra cerca de 40 MB do SentencePiece. Sozinho, isso levava o processo a 446 MB. |

## Consequências

- O `EmbedderOnnx` lê o `sentencepiece.bpe.model` quando ele existe e só cai no `tokenizer.json` para modelos de outra família (`diarios_core/busca/tokenizacao.py`). Os ids do XLM-R são os do SentencePiece mais 1, com `<s>`=0, `<pad>`=1, `</s>`=2 e `<unk>`=3.
- O teste de integração `test_r03_4_sentencepiece_gera_os_mesmos_ids_que_o_tokenizer_json` confere que os dois caminhos dão os mesmos ids e a mesma máscara. O preenchimento passou de 0 (padrão da biblioteca `tokenizers`) para 1 (o `<pad>` do XLM-R, como no `transformers`). A máscara o exclui da atenção, mas a quantização dinâmica calcula a escala sobre o tensor inteiro, então os vetores de um lote com preenchimento mudam até 0,012 por componente. Índices gerados antes desta mudança devem ser reconstruídos.
- `sentencepiece` entra como dependência do `diarios-core`.
- A qualidade do modelo ainda não tem número: o golden set e a ablação são da spec 07. Até lá, o README não faz alegação de qualidade sobre o vetorial.

## Evidência

Medido em 2026-11-27 no Windows 11, Python 3.12, onnxruntime e sentencepiece 0.2.3, com o índice de teste de 40 atos e 74 chunks de Jaru, São José dos Campos e Corumbá. Comandos e números completos estão em `docs/medidas.md`.

| Medida | `tokenizers` e arena ligada | SentencePiece e arena desligada |
|--------|-----------------------------|---------------------------------|
| RAM do processo com o modelo carregado | 446 MB | 233 MB |
| RAM após 30 buscas (pico) | 456 MB (531 MB) | 235 MB (316 MB) |
| Embedding da consulta, p50 | 1,8 ms | 1,8 ms |

- Teste de integração (`EMBEDDING_MODEL_DIR=data/modelos/e5-small pytest -m integration backend/core/tests/test_embedder_integracao.py`): 4 testes passam, incluindo o par conhecido (consulta sobre compra de alimentos mais próxima do aviso de merenda que da portaria de férias).
- Consulta "compra de comida para escola" no modo vetorial: o primeiro resultado é a ata de registro de preços de biscoitos e bebidas de São José dos Campos, que não tem as palavras "comida" nem "escola". No BM25 esse ato fica em 4º.
