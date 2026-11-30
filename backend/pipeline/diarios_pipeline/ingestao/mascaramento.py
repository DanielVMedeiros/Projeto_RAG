"""O mascaramento de CPF mora no core (`diarios_core.texto.mascaramento`), porque a API
também o usa. Este módulo só o reexporta para a ingestão."""

from diarios_core.texto.mascaramento import MARCA, cpf_valido, mascarar_cpf

__all__ = ["MARCA", "cpf_valido", "mascarar_cpf"]
