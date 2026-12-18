"""Ferramentas disponíveis ao agente de viagens."""

from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from threading import Lock
from typing import Any, Literal

import httpx
from strands import tool
from strands.tools.decorator import DecoratedFunctionTool

from buyer.agente.escopo import pedido_vincula_trajeto_a_sessao
from buyer.agente.horarios import FUSO, descrever_margem, diferenca_minutos, validar_instante
from buyer.agente.planejamento import bilheteria_descarta_todas, restricoes
from buyer.configuracao import url_do_seller
from buyer.orcamento.memoria import OrcamentoDaTarefa
from buyer.pagamentos.assinatura import AssinadorKMS
from buyer.pagamentos.compra import comprar_recurso
from buyer.pagamentos.diagnostico_pagamento import PagamentoNaoConfirmado
from buyer.pagamentos.servicos import ServicoPago


def _orcamento_formatado(estado: dict[str, int]) -> dict[str, int | str]:
    """Acrescenta valores exatos em USDC sem alterar as unidades do controle."""
    return {
        **estado,
        **{
            campo.removesuffix("_unidades") + "_usdc": format(
                Decimal(estado[campo]) / Decimal(1_000_000), ".6f"
            )
            for campo in (
                "teto_unidades",
                "gasto_confirmado_unidades",
                "reservado_unidades",
                "disponivel_unidades",
            )
        },
    }


def criar_ferramentas(
    http: httpx.Client,
    orcamento: OrcamentoDaTarefa,
    criar_assinador: Callable[[ServicoPago], AssinadorKMS],
    confirmar_transferencia: Callable[[str, int], None],
    *,
    bloqueios: list[dict[str, Any]] | None = None,
    consultas: list[dict[str, Any]] | None = None,
    pedido: str = "",
    comparacoes: list[str] | None = None,
    recusas: list[str] | None = None,
) -> dict[str, DecoratedFunctionTool[..., dict[str, Any]]]:
    cache: dict[
        tuple[ServicoPago, tuple[tuple[str, str], ...]],
        dict[str, Any],
    ] = {}
    lock = Lock()
    referencias_atracoes: tuple[tuple[str, str], ...] | None = None
    trajetos: set[frozenset[str]] | None = None

    def recusar(motivo: str) -> dict[str, Any]:
        if recusas is not None:
            recusas.append(motivo)
        return {"status": "recusado", "motivo": motivo}

    def validar_cobertura(origem: str, destino: str) -> None:
        nonlocal trajetos
        if origem == destino:
            return
        if trajetos is None:
            resposta = http.get(url_do_seller("/catalogo/ofertas"), follow_redirects=False)
            resposta.raise_for_status()
            trajetos = {
                frozenset(par)
                for oferta in resposta.json()["ofertas"]
                if oferta["id"] == "mobilidade"
                for par in oferta.get("trajetos", [])
                if len(par) == 2 and all(isinstance(item, str) for item in par)
            }
        if frozenset((origem, destino)) not in trajetos:
            raise ValueError(
                "Trajeto sem cobertura confirmada no catálogo gratuito. Não houve compra."
            )

    def resolver_atracao(entrada: str) -> str:
        nonlocal referencias_atracoes

        if referencias_atracoes is None:
            resposta = http.get(
                url_do_seller("/catalogo/atracoes"),
                follow_redirects=False,
            )
            resposta.raise_for_status()
            referencias_atracoes = tuple(
                (str(atracao["id"]), str(atracao["nome"]))
                for atracao in resposta.json()["atracoes"]
            )

        valor = entrada.strip().casefold()
        correspondencias = [
            identificador
            for identificador, nome in referencias_atracoes
            if valor in {identificador.casefold(), nome.casefold()}
        ]

        if len(correspondencias) != 1:
            raise ValueError(
                "Atração não identificada de forma única. "
                "Use um identificador do catálogo gratuito."
            )

        return correspondencias[0]

    def executar_compra(
        servico: ServicoPago,
        parametros: dict[str, str],
    ) -> dict[str, Any]:
        identificador = (servico, tuple(sorted(parametros.items())))

        try:
            with lock:
                if identificador in cache:
                    return {
                        **cache[identificador],
                        "reutilizado": True,
                        "gasto_nesta_chamada_usdc": "0.00",
                        "orcamento": _orcamento_formatado(orcamento.estado()),
                    }

                if servico is ServicoPago.AGENDA:
                    consulta_bilheteria = (
                        ServicoPago.BILHETERIA,
                        tuple(sorted(parametros.items())),
                    )

                    if consulta_bilheteria in cache:
                        return {
                            "status": "dados_ja_disponiveis",
                            "fonte": "bilheteria",
                            "motivo": (
                                "A bilheteria já forneceu horários, preço final "
                                "e vagas para esta data. Nesta demonstração, "
                                "não compramos também a agenda da mesma data. "
                                "Use os dados disponíveis e preserve o saldo "
                                "para informações complementares."
                            ),
                            "dados_recebidos": cache[consulta_bilheteria]["dados_recebidos"],
                            "gasto_nesta_chamada_usdc": "0.00",
                            "orcamento": _orcamento_formatado(orcamento.estado()),
                        }

                estado = orcamento.estado()

                if estado["reservado_unidades"]:
                    return {
                        **recusar(
                            "Há pagamento sem confirmação nesta tarefa. Novas compras foram "
                            "bloqueadas antes de assinar; confira a liquidação antes de repetir."
                        ),
                        "orcamento": _orcamento_formatado(estado),
                    }

                if estado["disponivel_unidades"] < servico.preco_unidades:
                    if bloqueios is not None:
                        bloqueios.append(
                            {
                                "servico": servico.name.lower(),
                                "motivo": "teto_insuficiente",
                                "valor_solicitado_unidades": servico.preco_unidades,
                                "assinatura_solicitada": False,
                                "orcamento": estado,
                            }
                        )

                    return {
                        "status": "bloqueado",
                        "motivo": "Teto insuficiente para esta consulta.",
                        "orcamento": _orcamento_formatado(estado),
                    }

                assinador = criar_assinador(servico)

                resultado = comprar_recurso(
                    http,
                    assinador,
                    orcamento,
                    parametros,
                    confirmar_transferencia,
                )

                cache[identificador] = resultado
                if consultas is not None:
                    consultas.append(
                        {
                            "servico": servico.name.lower(),
                            "pedido": parametros,
                            "dados_recebidos": resultado["dados_recebidos"],
                            "transacao": resultado["transacao"],
                        }
                    )

                return {
                    **resultado,
                    "reutilizado": False,
                    "gasto_nesta_chamada_usdc": resultado["gasto_usdc_teste"],
                    "orcamento": _orcamento_formatado(orcamento.estado()),
                }

        except PagamentoNaoConfirmado as erro:
            return {
                **recusar(str(erro)),
                "orcamento": _orcamento_formatado(orcamento.estado()),
            }
        except httpx.HTTPError:
            return {
                **recusar(
                    "Falha de comunicação durante a consulta; o resultado do pagamento "
                    "não foi confirmado. Confira gastos e reservas antes de repetir."
                ),
                "orcamento": _orcamento_formatado(orcamento.estado()),
            }
        except ValueError as erro:
            return {
                "status": "recusado",
                "motivo": str(erro),
                "orcamento": _orcamento_formatado(orcamento.estado()),
            }

    def comprar_por_data(
        servico: ServicoPago,
        data_visita: str,
    ) -> dict[str, Any]:
        try:
            data_normalizada = date.fromisoformat(data_visita).isoformat()
        except ValueError:
            return {
                "status": "recusado",
                "motivo": "Informe a data no formato AAAA-MM-DD.",
            }

        return executar_compra(servico, {"data": data_normalizada})

    @tool
    def consultar_catalogos() -> dict[str, Any]:
        """Consulta gratuitamente atrações e ofertas disponíveis.

        Mostra preços das consultas, cobertura e atualização.
        Use antes de decidir comprar. Não entrega dados das rotas pagas.
        """
        atracoes = http.get(
            url_do_seller("/catalogo/atracoes"),
            follow_redirects=False,
        )
        atracoes.raise_for_status()

        ofertas = http.get(
            url_do_seller("/catalogo/ofertas"),
            follow_redirects=False,
        )
        ofertas.raise_for_status()

        return {
            "atracoes": atracoes.json()["atracoes"],
            "ofertas": ofertas.json()["ofertas"],
            "gasto_nesta_chamada_usdc": "0.00",
        }

    @tool
    def consultar_orcamento() -> dict[str, Any]:
        """Consulta o orçamento da tarefa sem alterá-lo.

        Mostra gastos confirmados, reservas e saldo disponível.
        """
        return _orcamento_formatado(orcamento.estado())

    @tool
    def comprar_agenda(data_visita: str) -> dict[str, Any]:
        """Compra programação e preços de referência por 0,01 USDC de teste.

        Use quando a programação bastar, como em planejamento flexível.
        Não confirma vagas. Confira a cobertura no catálogo gratuito.

        Args:
            data_visita: Data da visita no formato AAAA-MM-DD.
        """
        return comprar_por_data(ServicoPago.AGENDA, data_visita)

    @tool
    def comprar_bilheteria(data_visita: str) -> dict[str, Any]:
        """Compra preço final e vagas por sessão por 0,03 USDC de teste.

        Use quando precisar verificar se uma sessão comporta o grupo.
        Confira a cobertura no catálogo gratuito.

        Args:
            data_visita: Data da visita no formato AAAA-MM-DD.
        """
        return comprar_por_data(ServicoPago.BILHETERIA, data_visita)

    @tool
    def comprar_mobilidade(
        origem: str,
        destino: str,
        saida: str,
        meio: Literal["carro", "onibus", "a_pe", "bicicleta"] = "carro",
        finalidade: Literal["trajeto", "sessao"] = "trajeto",
    ) -> dict[str, Any]:
        """Compra um trajeto para um meio de transporte por 0,02 USDC de teste.

        Use se o deslocamento puder mudar a escolha de sessão.
        Confira os trajetos cobertos no catálogo gratuito.
        Cada meio consultado é uma compra separada. Respeite o transporte
        escolhido pelo usuário; não consulte todos automaticamente.

        Args:
            origem: Identificador ou nome exato da atração no catálogo gratuito.
            destino: Identificador ou nome exato da atração no catálogo gratuito.
            saida: Data e hora com fuso, como 2026-12-14T14:00:00-03:00.
            meio: carro, onibus, a_pe (a pé) ou bicicleta.
            finalidade: sessao para avaliar chegada ao espetáculo no dia da saída;
                trajeto quando o deslocamento for desejado independentemente.
        """
        if meio not in ("carro", "onibus", "a_pe", "bicicleta"):
            return recusar("Meio de transporte não suportado.")
        if finalidade not in ("trajeto", "sessao"):
            return recusar("Finalidade de consulta não suportada.")

        try:
            horario = datetime.fromisoformat(saida)

            if horario.tzinfo is None or horario.utcoffset() is None:
                raise ValueError("Horário sem fuso.")

            validar_instante(horario, pedido)

        except ValueError as erro:
            return recusar(f"Informe data e hora de saída com fuso. {erro}")

        try:
            origem_id = resolver_atracao(origem)
            destino_id = resolver_atracao(destino)
            validar_cobertura(origem_id, destino_id)
        except ValueError as erro:
            return recusar(str(erro))

        if finalidade == "sessao" or pedido_vincula_trajeto_a_sessao(pedido):
            data_visita = horario.astimezone(FUSO).date().isoformat()
            with lock:
                bilheteria = cache.get((ServicoPago.BILHETERIA, (("data", data_visita),)))
            if bilheteria is None:
                return {
                    "status": "consulta_previa_necessaria",
                    "motivo": (
                        "Consulte primeiro a bilheteria desta data para avaliar "
                        "vagas e preço antes de comprar mobilidade para a sessão."
                    ),
                    "gasto_nesta_chamada_usdc": "0.00",
                    "orcamento": _orcamento_formatado(orcamento.estado()),
                }

            pessoas, limite = restricoes(pedido)
            if bilheteria_descarta_todas(
                bilheteria["dados_recebidos"], destino_id, pessoas, limite
            ):
                return {
                    "status": "dados_ja_suficientes",
                    "motivo": (
                        "A bilheteria já eliminou todas as sessões por vagas ou preço. "
                        "A mobilidade foi dispensada. Explique por que nenhuma sessão atende."
                    ),
                    "gasto_nesta_chamada_usdc": "0.00",
                    "orcamento": _orcamento_formatado(orcamento.estado()),
                }

        return executar_compra(
            ServicoPago.MOBILIDADE,
            {
                "origem": origem_id,
                "destino": destino_id,
                "saida": horario.astimezone(FUSO).isoformat(),
                "meio": meio,
            },
        )

    @tool
    def comparar_horarios(chegada: str, inicio: str) -> dict[str, Any]:
        """Calcula antecedência ou atraso sem comprar informações.

        Use também ao explicar horários de uma conversa anterior. Copie os
        instantes dos dados disponíveis, com data e fuso; não invente horários.
        Args:
            chegada: Chegada estimada no formato ISO com data e fuso.
            inicio: Início da sessão no formato ISO com data e fuso.
        """
        try:
            minutos = diferenca_minutos(
                datetime.fromisoformat(chegada), datetime.fromisoformat(inicio)
            )
        except ValueError as erro:
            return {"status": "recusado", "motivo": str(erro)}
        texto = f"Chegada {chegada}; início {inicio}: {descrever_margem(minutos)}. " + (
            "A chegada ocorre após o início."
            if minutos < 0
            else "A chegada não ocorre após o início."
        )
        if comparacoes is not None:
            comparacoes.append(texto)
        return {
            "antecedencia_minutos": minutos,
            "chegada_apos_inicio": minutos < 0,
            "resposta": texto,
        }

    return {
        "consultar_catalogos": consultar_catalogos,
        "consultar_orcamento": consultar_orcamento,
        "comprar_agenda": comprar_agenda,
        "comprar_bilheteria": comprar_bilheteria,
        "comprar_mobilidade": comprar_mobilidade,
        "comparar_horarios": comparar_horarios,
    }
