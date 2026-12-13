"""Ferramentas disponíveis ao agente de viagens."""

from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from threading import Lock
from typing import Any, Literal

import httpx
from strands import tool
from strands.tools.decorator import DecoratedFunctionTool

from buyer.assinatura import AssinadorKMS
from buyer.compra import comprar_recurso
from buyer.configuracao import url_do_seller
from buyer.orcamento import OrcamentoDaTarefa
from buyer.servicos import ServicoPago


def criar_ferramentas(
    http: httpx.Client,
    orcamento: OrcamentoDaTarefa,
    criar_assinador: Callable[[ServicoPago], AssinadorKMS],
    confirmar_transferencia: Callable[[str, int], None],
    *,
    bloqueios: list[dict[str, Any]] | None = None,
    consultas: list[dict[str, Any]] | None = None,
) -> dict[str, DecoratedFunctionTool[..., dict[str, Any]]]:
    cache: dict[
        tuple[ServicoPago, tuple[tuple[str, str], ...]],
        dict[str, Any],
    ] = {}
    lock = Lock()
    referencias_atracoes: tuple[tuple[str, str], ...] | None = None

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
                        "orcamento": orcamento.estado(),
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
                            "orcamento": orcamento.estado(),
                        }

                estado = orcamento.estado()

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
                        "orcamento": estado,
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
                    "orcamento": orcamento.estado(),
                }

        except ValueError as erro:
            return {
                "status": "recusado",
                "motivo": str(erro),
                "orcamento": orcamento.estado(),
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
        estado = orcamento.estado()

        return {
            **estado,
            "disponivel_usdc": format(
                Decimal(estado["disponivel_unidades"]) / Decimal(1_000_000),
                ".6f",
            ),
        }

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
        """
        if meio not in ("carro", "onibus", "a_pe", "bicicleta"):
            return {
                "status": "recusado",
                "motivo": "Meio de transporte não suportado.",
            }

        try:
            horario = datetime.fromisoformat(saida)

            if horario.tzinfo is None or horario.utcoffset() is None:
                raise ValueError("Horário sem fuso.")

        except ValueError:
            return {
                "status": "recusado",
                "motivo": "Informe data e hora de saída com fuso.",
            }

        try:
            origem_id = resolver_atracao(origem)
            destino_id = resolver_atracao(destino)
        except ValueError as erro:
            return {
                "status": "recusado",
                "motivo": str(erro),
            }

        return executar_compra(
            ServicoPago.MOBILIDADE,
            {
                "origem": origem_id,
                "destino": destino_id,
                "saida": horario.isoformat(),
                "meio": meio,
            },
        )

    return {
        "consultar_catalogos": consultar_catalogos,
        "consultar_orcamento": consultar_orcamento,
        "comprar_agenda": comprar_agenda,
        "comprar_bilheteria": comprar_bilheteria,
        "comprar_mobilidade": comprar_mobilidade,
    }
