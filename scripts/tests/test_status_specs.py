"""Gerador de status das specs (scripts/status_specs.py)."""

import importlib.util
import io
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

_CAMINHO = Path(__file__).resolve().parents[1] / "status_specs.py"


def _carregar() -> ModuleType:
    spec = importlib.util.spec_from_file_location("status_specs", _CAMINHO)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["status_specs"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


ss = _carregar()


def _spec(tmp_path: Path, marcadores: str) -> object:
    tarefas = "\n".join(f"- [{m}] tarefa {i}" for i, m in enumerate(marcadores))
    arquivo = tmp_path / "07-teste.md"
    arquivo.write_text(
        "# 07. Teste\n\nStatus: velho\nDepende de: 00\n\n"
        f"## Tarefas\n\n{tarefas}\n\n## Outra\n\n- [x] fora\n",
        encoding="utf-8",
    )
    return ss.ler_spec(arquivo)


@pytest.mark.parametrize(
    ("marcadores", "esperado"),
    [
        ("   ", "NAO_INICIADA"),
        ("xxx", "PRONTA"),
        ("x?x", "AGUARDANDO"),
        ("???", "AGUARDANDO"),
        ("x> ", "EM_ANDAMENTO"),
        ("??>", "EM_ANDAMENTO"),
        ("x  ", "PARCIAL"),
        ("~  ", "PARCIAL"),
        ("? ~", "PARCIAL"),
        ("", "NAO_INICIADA"),
    ],
)
def test_estado_da_spec_derivado_das_tarefas(
    tmp_path: Path, marcadores: str, esperado: str
) -> None:
    assert _spec(tmp_path, marcadores).estado is ss.Estado[esperado]  # type: ignore[attr-defined]


def test_so_le_tarefas_da_secao_tarefas(tmp_path: Path) -> None:
    assert len(_spec(tmp_path, "  ").tarefas) == 2  # type: ignore[attr-defined]


def test_marcador_invalido_informa_arquivo_e_linha(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"07-teste\.md:\d+: marcador desconhecido"):
        _spec(tmp_path, " !")


def test_linha_status_e_resumo(tmp_path: Path) -> None:
    spec = _spec(tmp_path, "x?~~ ")
    assert ss.linha_status(spec) == (
        "Status: 🟨 parcial (2/5 feitas, 1 aguardando aprovação, 2 parciais)"
    )


def test_repositorio_esta_atualizado() -> None:
    """`make status` foi rodado depois da última mudança de marcador."""
    assert ss.main(["--check"]) == 0


def test_geracao_e_idempotente() -> None:
    specs = ss.ler_specs()
    assert ss.planejar(specs) == ss.planejar(specs)


def test_hook_ignora_arquivo_fora_de_specs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    evento = {"tool_name": "Edit", "tool_input": {"file_path": str(_CAMINHO)}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(evento)))
    chamado = False

    def _falhar(*_: object) -> None:
        nonlocal chamado
        chamado = True

    monkeypatch.setattr(ss, "gravar", _falhar)
    assert ss.main(["--hook"]) == 0
    assert not chamado
    assert capsys.readouterr().out == ""


def test_hook_tolera_stdin_invalido(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("não é json"))
    assert ss.main(["--hook"]) == 0


def test_hook_roda_apos_comando_de_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    evento = {"tool_name": "Bash", "tool_input": {"command": "sed -i ... docs/specs/05.md"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(evento)))
    chamado = False

    def _gravar(*_: object) -> list[Path]:
        nonlocal chamado
        chamado = True
        return []

    monkeypatch.setattr(ss, "gravar", _gravar)
    assert ss.main(["--hook"]) == 0
    assert chamado


def test_hook_avisa_o_modelo_para_reenviar_o_painel(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    evento = {"tool_name": "PowerShell", "tool_input": {"command": "x"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(evento)))
    monkeypatch.setattr(ss, "gravar", lambda *_: [ss.STATUS_MD])
    assert ss.main(["--hook"]) == 0
    saida = json.loads(capsys.readouterr().out)
    assert "docs/status.md" in saida["systemMessage"]
    contexto = saida["hookSpecificOutput"]
    assert contexto["hookEventName"] == "PostToolUse"
    assert "painel" in contexto["additionalContext"]


def test_hook_silencioso_quando_nada_mudou(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    evento = {"tool_name": "Bash", "tool_input": {"command": "ls"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(evento)))
    monkeypatch.setattr(ss, "gravar", lambda *_: [])
    assert ss.main(["--hook"]) == 0
    assert capsys.readouterr().out == ""
