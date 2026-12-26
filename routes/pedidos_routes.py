"""Pedidos e status do pedido."""
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from auth import roles_required
from models import *
from services.receita_service import (
    processar_receita,
    ajustes_para_json,
    LancheSeReceita,
    InsumoNaoEncontrado,
    EstoqueInsuficiente,
)

bp = Blueprint("pedidos", __name__)


@bp.route('/pedidos', methods=['POST'])
@roles_required('cliente', 'garcom', 'admin')
def cadastrar_pedido():
    """
    POST /pedidos
    -------------
    Registra um novo pedido vinculado a uma venda.

    Regras:
      - O tipo da venda NÃO é inferido pelo pedido.
      - O tipo_venda vem da tabela vendas via id_venda.
      - numero_mesa continua existindo apenas para controle interno.
    """

    db_session = local_session()

    try:
        dados = request.get_json()

        if not dados:
            return jsonify({"error": "JSON inválido"}), 400

        # ======================================================
        # CAMPOS OBRIGATÓRIOS
        # ======================================================

        for campo in ["id_pessoa"]:
            if campo not in dados or dados[campo] in [None, ""]:
                return jsonify({
                    "error": f"Campo obrigatório ausente: {campo}"
                }), 400

        # ======================================================
        # DADOS BÁSICOS
        # ======================================================

        id_venda = dados.get("id_venda")

        id_pessoa = int(dados["id_pessoa"])

        qtd_lanche = int(dados.get("qtd_lanche", 1))

        qtd_bebida = int(
            dados.get("qtd_bebida", 1 if dados.get("id_bebida") else 0)
        )

        data_pedido = dados.get(
            "data_pedido",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        detalhamento = dados.get("detalhamento", "")

        observacoes = dados.get("observacoes") or {
            "adicionar": [],
            "remover": []
        }

        # ======================================================
        # NÚMERO DA MESA
        # ======================================================

        numero_mesa_raw = dados.get("numero_mesa", 0)

        try:
            numero_mesa = int(numero_mesa_raw)
        except (ValueError, TypeError):
            numero_mesa = 0

        # ======================================================
        # BUSCAR VENDA
        # ======================================================

        tipo_venda = "Presencial"

        venda = None

        if id_venda:

            venda = db_session.execute(
                select(Venda).filter_by(id_venda=id_venda)
            ).scalar_one_or_none()

            if not venda:
                return jsonify({
                    "error": "Venda não encontrada"
                }), 404

            tipo_venda = venda.tipo_venda

        # ======================================================
        # IDS
        # ======================================================

        id_lanche_raw = dados.get("id_lanche")
        id_bebida_raw = dados.get("id_bebida")

        id_lanche = (
            int(id_lanche_raw)
            if id_lanche_raw not in [None, "", 0]
            else None
        )

        id_bebida = (
            int(id_bebida_raw)
            if id_bebida_raw not in [None, "", 0]
            else None
        )

        if not id_lanche and not id_bebida:
            return jsonify({
                "error": "Informe um lanche ou bebida"
            }), 400

        # ======================================================
        # PROCESSAR LANCHE
        # ======================================================

        ajustes_formatados = None

        if id_lanche:

            lanche = db_session.execute(
                select(Lanche).filter_by(id_lanche=id_lanche)
            ).scalar_one_or_none()

            if not lanche:
                return jsonify({
                    "error": "Lanche não encontrado"
                }), 404

            try:

                ajustes_formatados = processar_receita(
                    db_session=db_session,
                    lanche_id=id_lanche,
                    observacoes=observacoes,
                    qtd_lanche=qtd_lanche
                )

            except LancheSeReceita as e:
                return jsonify({"error": str(e)}), 400

            except InsumoNaoEncontrado as e:
                return jsonify({"error": str(e)}), 404

            except EstoqueInsuficiente as e:
                return jsonify({"error": str(e)}), 400

        # ======================================================
        # PROCESSAR BEBIDA
        # ======================================================

        if id_bebida:

            bebida = db_session.execute(
                select(Bebida).filter_by(id_bebida=id_bebida)
            ).scalar_one_or_none()

            if not bebida:
                return jsonify({
                    "error": "Bebida não encontrada"
                }), 404

            if qtd_bebida <= 0:
                qtd_bebida = 1

            if bebida.quantidade < qtd_bebida:
                return jsonify({
                    "error": f"Estoque insuficiente para bebida: "
                             f"{bebida.nome_bebida}"
                }), 400

            bebida.quantidade -= qtd_bebida

            db_session.add(bebida)

        # ======================================================
        # PERSISTIR PEDIDO
        # ======================================================

        novo_pedido = Pedido(
            data_pedido=data_pedido,
            numero_mesa=numero_mesa,
            id_lanche=id_lanche,
            id_bebida=id_bebida,
            id_pessoa=id_pessoa,
            qtd_lanche=qtd_lanche,
            qtd_bebida=qtd_bebida,
            detalhamento=detalhamento,
            ajustes_receita=(
                ajustes_para_json(ajustes_formatados)
                if ajustes_formatados else None
            ),
            id_venda=id_venda,
            status=False,
            status_fechado=False
        )

        db_session.add(novo_pedido)

        db_session.commit()

        # ======================================================
        # SERIALIZAÇÃO
        # ======================================================

        pedido_dict = novo_pedido.serialize()

        pedido_dict["tipo_venda"] = tipo_venda

        return jsonify({
            "success": f"Pedido registrado com sucesso ({tipo_venda})",
            "pedido": pedido_dict
        }), 201

    except Exception as e:

        db_session.rollback()

        print("ERRO cadastrar_pedido:", e)

        return jsonify({
            "error": str(e)
        }), 500

    finally:
        db_session.close()


@bp.route('/pedidos', methods=['GET'])
@roles_required('garcom', 'cozinha', 'admin')
def pedidos():
    db_session = local_session()

    try:
        query = (
            select(Pedido, Venda)
            .join(Venda, Pedido.id_venda == Venda.id_venda)
            .order_by(Pedido.id_pedido.desc())
        )

        resultado = db_session.execute(query).all()

        vendas_map = {}

        for pedido, venda in resultado:

            id_venda = venda.id_venda

            if id_venda not in vendas_map:
                vendas_map[id_venda] = {
                    "id_venda": id_venda,
                    "tipo_venda": venda.tipo_venda,
                    "mesa": pedido.numero_mesa,
                    "horario": pedido.data_pedido[11:16],
                    "pedidos": []
                }

            vendas_map[id_venda]["pedidos"].append(pedido.serialize())

        return jsonify({
            "vendas": list(vendas_map.values())
        })

    except Exception as e:
        return jsonify({"error": str(e)})

    finally:
        db_session.close()


@bp.route('/pedidos/mesa', methods=['PUT'])
@roles_required('garcom', 'admin')
def editar_pedidos_numero_mesa():  # Função para fechar a conta
    """
       PUT /pedidos/mesa
       ----------------------------------------------------
       Retorna todos os pedidos associados a uma mesa específica.

        Corpo da requisição (JSON):
       {
           "numero_mesa": 7
       }

        O que faz:
           - Recebe o número da mesa.
           - Busca no banco todos os pedidos daquela mesa.
           - Serializa e retorna os pedidos encontrados.

        Exemplo de resposta:
       {
           "pedidos": [
               {
                   "id_pedido": 3,
                   "numero_mesa": 7,
                   "lanche_id": 2,
                   "status": true
               }
           ]
       }
       """
    try:
        db_session = local_session()
        dados = request.get_json()
        pedidos_ = db_session.execute(
            select(Pedido).filter_by(numero_mesa=int(dados['numero_mesa']))).scalars()
        resultado = []
        for p in pedidos_:
            resultado.append(p.serialize())
            itens_total = []
        for pedidos_ in resultado:
            return jsonify({"pedidos": resultado})
    except Exception as e:
        return jsonify({'error': f'{e}'})


@bp.route('/pedidos/<id_pedido>', methods=['PUT'])
@roles_required('garcom', 'cozinha', 'admin')
def editar_pedido_status(id_pedido):
    """
    PUT /pedidos/<id_pedido>
    ------------------------
    Fecha um pedido existente: processa a receita, baixa o estoque
    e registra as vendas correspondentes à quantidade de lanches.

    Comportamento:
      - Valida campos obrigatórios, lanche e pessoa.
      - Delega ao ReceitaService o processamento completo de receita
        (ajustes, validação de estoque, baixa). Não duplica lógica.
      - Cria uma Venda para cada unidade de qtd_lanche.
      - Retorna todas as vendas registradas.

    Payload esperado:
      {
        "data_venda":      "2025-01-25 12:30:00",
        "lanche_id":       3,
        "pessoa_id":       5,
        "qtd_lanche":      2,
        "detalhamento":    "Pedido mesa 7",
        "endereco":        "Retirada no balcão",
        "forma_pagamento": "Crédito",
        "observacoes": {
          "adicionar": [{"insumo_id": 1, "qtd": 1}],
          "remover":   [{"insumo_id": 2, "qtd": 1}]
        }
      }

    Exemplo de resposta:
      {
        "success": "2 vendas registradas com sucesso",
        "vendas": [
          {"id_venda": 20, "valor_venda": 18.50, "ajustes_receita": [...]}
        ]
      }
    """
    db_session = local_session()

    try:
        dados = request.get_json()

        campos = ["data_venda", "lanche_id", "pessoa_id", "qtd_lanche", "detalhamento"]
        if not all(campo in dados for campo in campos):
            return jsonify({"error": "Campos obrigatórios não informados"}), 400

        lanche_id       = dados["lanche_id"]
        pessoa_id       = dados["pessoa_id"]
        data_venda      = dados["data_venda"]
        detalhamento    = dados["detalhamento"]
        qtd_lanche      = int(dados["qtd_lanche"])
        endereco        = dados["endereco"]
        forma_pagamento = dados["forma_pagamento"]
        observacoes     = dados.get("observacoes") or {"adicionar": [], "remover": []}

        # --- Validar lanche e pessoa ---
        lanche = db_session.execute(
            select(Lanche).filter_by(id_lanche=lanche_id)
        ).scalar_one_or_none()

        if not lanche:
            return jsonify({"error": "Lanche não encontrado"}), 404

        pessoa = db_session.execute(
            select(Pessoa).filter_by(id_pessoa=pessoa_id)
        ).scalar_one_or_none()

        if not pessoa:
            return jsonify({"error": "Pessoa não encontrada"}), 404

        # --- Processamento de receita via ReceitaService ---
        # Substitui: carregar receita, aplicar ajustes, verificar estoque, dar baixa.
        try:
            ajustes_formatados = processar_receita(
                db_session=db_session,
                lanche_id=lanche_id,
                observacoes=observacoes,
                qtd_lanche=qtd_lanche
            )
        except LancheSeReceita as e:
            return jsonify({"error": str(e)}), 400
        except InsumoNaoEncontrado as e:
            return jsonify({"error": str(e)}), 404
        except EstoqueInsuficiente as e:
            return jsonify({"error": str(e)}), 400

        # --- Registrar uma Venda por unidade de lanche ---
        ajustes_json = ajustes_para_json(ajustes_formatados)
        vendas_registradas = []

        for _ in range(qtd_lanche):
            nova_venda = Venda(
                data_venda=data_venda,
                lanche_id=lanche_id,
                pessoa_id=pessoa_id,
                valor_venda=lanche.valor_lanche,
                detalhamento=detalhamento,
                status_venda=True,
                endereco=endereco,
                forma_pagamento=forma_pagamento,
                ajustes_receita=ajustes_json
            )
            nova_venda.save(db_session)

            venda_dict = nova_venda.serialize()
            # Retorna a lista formatada diretamente (não mais dict com chave string)
            venda_dict["ajustes_receita"] = ajustes_formatados
            vendas_registradas.append(venda_dict)

        return jsonify({
            "success": f"{qtd_lanche} vendas registradas com sucesso",
            "vendas": vendas_registradas
        }), 201

    except Exception as e:
        db_session.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        db_session.close()


@bp.route('/pedido/status/<int:id_pedido>', methods=['PUT'])
@roles_required('cozinha', 'garcom', 'admin')
def atualizar_status_pedido(id_pedido):
    try:
        db_session = local_session()

        pedido = db_session.get(Pedido, id_pedido)

        if not pedido:
            return jsonify({"error": "Pedido não encontrado"}), 404

        dados = request.get_json()

        novo_status = dados.get("status")

        if novo_status not in [1, 2]:
            return jsonify({"error": "Status inválido"}), 400

        pedido.status = novo_status
        db_session.commit()

        return jsonify({"success": "Status atualizado com sucesso"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 400
