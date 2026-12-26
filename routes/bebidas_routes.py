"""Bebidas."""

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from auth import roles_required
from models import *

bp = Blueprint("bebidas", __name__)


@bp.route('/update_bebida/<int:id_bebida>', methods=['PUT'])
@roles_required('admin')
def update_bebida(id_bebida):
    """
        PUT /update_bebida/<id_bebida>
        ----------------------------------------------------
        Atualiza os dados de uma bebida.
        Apenas os campos enviados no JSON serão modificados.

         Parâmetro:
            id_bebida (int)

         Corpo da requisição (opcional):
        {
            "nome_bebida": "Guaraná",
            "descricao": "350ml",
            "valor": 6.50,
            "quantidade": 20,
            "categoria": "Refrigerante"
        }

        Regra automática:
            - Se quantidade > 5 → status_bebida = True
            - Caso contrário → status_bebida = False

        Exemplo de resposta:
        {
            "success": true,
            "message": "Bebida atualizada com sucesso.",
            "bebida": {
                "id_bebida": 4,
                "nome_bebida": "Guaraná",
                "quantidade": 20
            }
        }
        """
    db_session = local_session()
    try:
        data = request.get_json(silent=True) or {}

        bebida = db_session.execute(
            select(Bebida).filter_by(id_bebida=id_bebida)
        ).scalar_one_or_none()

        if not bebida:
            return jsonify({"error": "Bebida não encontrada"}), 404

        # Atualiza apenas os campos enviados
        bebida.nome_bebida = data.get('nome_bebida', bebida.nome_bebida)
        bebida.descricao = data.get('descricao', bebida.descricao)
        bebida.valor = data.get('valor', bebida.valor)
        bebida.quantidade = data.get('quantidade', bebida.quantidade)
        bebida.categoria = data.get('categoria', bebida.categoria)

        # Define limite mínimo
        LIMITE_MINIMO = 5
        bebida.status_bebida = bebida.quantidade > LIMITE_MINIMO

        db_session.commit()

        return jsonify({
            "success": True,
            "message": "Bebida atualizada com sucesso.",
            "bebida": bebida.serialize()
        }), 200

    except Exception as e:
        db_session.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        db_session.close()


@bp.route("/bebidas", methods=["POST"])
@roles_required('admin')
def cadastrar_bebida():
    db_session = local_session()
    try:
        dados = request.get_json()
        print("DADOS RECEBIDOS:", dados)

        if not dados:
            return jsonify({"error": "JSON inválido"}), 400

        campos_obrigatorios = ["nome_bebida", "valor", "id_categoria"]
        faltando = [c for c in campos_obrigatorios if c not in dados]

        if faltando:
            return jsonify({
                "error": "Campos obrigatórios ausentes",
                "faltando": faltando
            }), 400

        nome_bebida = dados["nome_bebida"]
        descricao = dados.get("descricao")
        id_categoria = int(dados["id_categoria"])
        valor = float(dados["valor"])
        quantidade = 0

        nova_bebida = Bebida(
            nome_bebida=nome_bebida,
            descricao=descricao,
            categoria=id_categoria,
            valor=valor,
            quantidade=quantidade
        )

        nova_bebida.save(db_session)

        return jsonify({
            "success": "Cadastrado com sucesso",
            "bebida": nova_bebida.serialize()
        }), 201

    except Exception as e:
        print("ERRO API:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        db_session.close()


@bp.route('/bebidas', methods=['GET'])
def listar_bebidas():
    db_session = local_session()
    try:
        sql_bebidas = select(Bebida)
        resultado_bebidas = db_session.execute(sql_bebidas).scalars()
        bebidas = []

        for n in resultado_bebidas:
            bebidas.append(n.serialize())
            print(bebidas[-1])
        return jsonify({
            "bebidas": bebidas,
            "success": "Listado com sucesso",
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/get_bebida_id/<id_bebida>', methods=['GET'])
def get_bebida_id(id_bebida):
    db_session = local_session()

    try:
        bebida_result = db_session.execute(select(
            Bebida).filter_by(id_bebida=int(id_bebida))).scalar_one_or_none()

        if not bebida_result:
            return jsonify({
                "error": "Bebida não encotrada"
            }), 404

        else:
            return jsonify({
                "success": "Bebida encontrada com sucesso",
                "bebida": bebida_result.serialize()
            })

    except ValueError:
        return jsonify({
            "error": "ID do insumo deve ser numérico"
        }), 400

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

    finally:
        db_session.close()


@bp.route('/bebidas/<id_bebida>', methods=['PUT'])
@roles_required('admin')
def editar_bebida(id_bebida):
    print("cmç API editar bebida")
    db_session = local_session()
    try:
        dados = request.get_json()

        if not dados:
            return jsonify({"error": "JSON inválido"}), 400

        bebida_filtro = db_session.execute(
            select(Bebida).filter_by(id_bebida=int(id_bebida))
        ).scalar()

        if not bebida_filtro:
            return jsonify({"error": "Bebida não encotrada"}), 400

        campos = ["nome_bebida", "descricao", "valor", "quantidade", "categoria", "status_bebida"]

        if not all(campos in dados for campos in campos):
            return jsonify({"error": "Campo inexistente"}), 400

        if any(not dados[campo] for campo in campos):
            return jsonify({"error": "Preencher todos os campos"}), 400

        else:
            bebida_filtro.nome_bebida = dados["nome_bebida"]
            bebida_filtro.descricao = dados["descricao"]
            bebida_filtro.quantidade = int(dados["quantidade"])
            bebida_filtro.valor = dados["valor"]
            bebida_filtro.categoria = dados["categoria"]

            if "status_bebida" in dados:
                bebida_filtro.status_bebida = True if str(dados["status_bebida"]).lower() == "true" else False

            bebida_filtro.save(db_session)

        return jsonify({
            "success": "Bebida editada com sucesso",
            "bebida": bebida_filtro.serialize()
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        db_session.close()
