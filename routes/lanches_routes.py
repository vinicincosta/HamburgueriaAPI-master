"""Lanches e receita do lanche."""

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from auth import roles_required
from models import *

bp = Blueprint("lanches", __name__)


@bp.route('/lanches', methods=['POST'])
@roles_required('admin')
def cadastrar_lanche():
    """
       API para cadastrar um novo lanche.

       # Endpoint:
       POST /lanches

       ## Corpo da Requisição (JSON)
       {
           "nome_lanche": "X-Burguer",
           "descricao_lanche": "Pão, carne, queijo",
           "valor_lanche": 25.90
       }

       ## Resposta (JSON)
       {
           "success": "Cadastrado com sucesso",
           "lanches": { ... }
       }
       """
    db_session = local_session()
    try:
        dados_lanche = request.get_json()

        campos_obrigatorios = ["nome_lanche", "descricao_lanche", "valor_lanche"]

        if not all(campo in dados_lanche for campo in campos_obrigatorios):
            return jsonify({"error": "Campo inexistente"}), 400

        if any(not dados_lanche[campo] for campo in campos_obrigatorios):
            return jsonify({"error": "Preencher todos os campos"}), 400

        else:
            nome_lanche = dados_lanche['nome_lanche']
            descricao_lanche = dados_lanche['descricao_lanche']
            valor_lanche = dados_lanche['valor_lanche']
            form_novo_lanche = Lanche(
                nome_lanche=nome_lanche,
                descricao_lanche=descricao_lanche,
                valor_lanche=valor_lanche
            )
            print(form_novo_lanche)
            form_novo_lanche.save(db_session)
            dicio = form_novo_lanche.serialize()
            resultado = {"success": "Cadastrado com sucesso", "lanches": dicio}

            return jsonify(resultado), 201

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/lanches', methods=['GET'])
def listar_lanches():
    """
        GET /lanches
        ---------------------------
        Lista todos os lanches cadastrados.

         Exemplo de resposta:
        {
            "lanches": [
                {
                    "id_lanche": 1,
                    "nome_lanche": "X-Burger",
                    "descricao_lanche": "Pão, carne e queijo",
                    "valor_lanche": 25.90
                }
            ],
            "success": "Listado com sucesso"
        }
        """
    db_session = local_session()
    try:
        sql_lanche = select(Lanche)
        resultado_lanches = db_session.execute(sql_lanche).scalars()
        lanches = []

        for n in resultado_lanches:
            lanches.append(n.serialize())
            print(lanches[-1])
        return jsonify({
            "lanches": lanches,
            "success": "Listado com sucesso",
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/lanche_receita/<int:lanche_id>', methods=['GET'])
@roles_required('cliente', 'garcom', 'cozinha', 'admin')
def listar_receita_lanche(lanche_id):
    """
       GET /lanche_receita/<lanche_id>
       ---------------------------------------------
       Retorna a receita base de um lanche específico.

        Parâmetro:
           lanche_id (int) — ID do lanche.

        Exemplo de resposta:
       {
           "lanche_id": 2,
           "nome_lanche": "X-Burger",
           "receita": [
               {"insumo_id": 1, "nome_insumo": "Pão", "quantidade_base": 1},
               {"insumo_id": 2, "nome_insumo": "Carne", "quantidade_base": 1}
           ]
       }
       """
    db_session = local_session()
    try:
        # Verifica se o lanche existe
        # lanche = db_session.query(Lanche).filter_by(id_lanche=lanche_id).first()
        lanche = db_session.scalars(select(Lanche).filter_by(id_lanche=lanche_id)).first()
        if not lanche:
            return jsonify({"error": "Lanche não encontrado"}), 404

        # Pega os insumos do lanche
        # lanche_insumos = db_session.query(Lanche_insumo).filter_by(lanche_id=lanche_id).all()
        lanche_insumos = db_session.scalars(
            select(Lanche_insumo).filter_by(lanche_id=lanche_id)
        ).all()
        if not lanche_insumos:
            return jsonify({"error": "Este lanche não possui insumos cadastrados"}), 400

        # Monta a receita
        receita = []
        for item in lanche_insumos:
            # insumo = db_session.query(Insumo).filter_by(id_insumo=item.insumo_id).first()
            insumo = db_session.scalars(
                select(Insumo).filter_by(id_insumo=item.insumo_id)
            ).first()
            if insumo:
                receita.append({
                    "insumo_id": insumo.id_insumo,
                    "nome_insumo": insumo.nome_insumo,
                    "quantidade_base": item.qtd_insumo
                })

        return jsonify({
            "lanche_id": lanche.id_lanche,
            "nome_lanche": lanche.nome_lanche,
            "receita": receita
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        db_session.close()


@bp.route('/get_lanche_id/<id_lanche>', methods=['GET'])
def get_lanche_id(id_lanche):
    print("aaaaaaaa")
    db_session = local_session()
    try:
        lanche = db_session.execute(select(Lanche).filter_by(id_lanche=int(id_lanche))
                                    ).scalar_one_or_none()

        if not lanche:
            return jsonify({
                "error": "Lanche Não encontrado"
            }), 404

        return jsonify({
            "success": "Lanche encontrado com sucesso",
            "id_lanche": lanche.id_lanche,
            "nome_lanche": lanche.nome_lanche,
            "valor_lanche": lanche.valor_lanche,
            "disponivel": lanche.disponivel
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


@bp.route('/lanches/<id_lanche>', methods=['PUT'])
@roles_required('admin')
def editar_lanche(id_lanche):
    print("cmç editar lanche")
    """
          PUT /lanches/<id_lanche>
          ----------------------------------------------------
          Edita as informações de um lanche existente.

           Parâmetro:
              id_lanche (int)

           Corpo esperado:
          {
              "nome_lanche": "X-Burguer",
              "descricao_lanche": "Pão, carne e queijo",
              "valor_lanche": 15.90
          }

           O que faz:
              - Verifica se o lanche existe.
              - Valida campos obrigatórios.
              - Atualiza nome, descrição e valor.
              - Salva e retorna o lanche atualizado.

           Exemplo de resposta:
          {
              "success": "lanche editado com sucesso",
              "lanches": { ...dados... }
          }
          """

    db_session = local_session()

    try:
        dados = request.get_json()

        if not dados:
            return jsonify({"error": "JSON inválido"}), 400

        lanche = db_session.execute(
            select(Lanche).filter_by(id_lanche=int(id_lanche))
        ).scalar()

        if not lanche:
            return jsonify({"error": "Lanche não encontrado"}), 404

        campos = ["nome_lanche", "descricao_lanche", "valor_lanche", "disponivel"]

        if not all(campo in dados for campo in campos):
            return jsonify({"error": "Campo inexistente"}), 400

        if any(not dados[campo] for campo in ["nome_lanche", "descricao_lanche"]):
            return jsonify({"error": "Preencher todos os campos"}), 400
        else:

            lanche.nome_lanche = dados["nome_lanche"]
            lanche.descricao_lanche = dados["descricao_lanche"]
            lanche.valor_lanche = float(dados["valor_lanche"])

            if "disponivel" in dados:
                lanche.disponivel = True if str(dados["disponivel"]).lower() == "true" else False

            lanche.save(db_session)

        return jsonify({
            "success": "lanche editado com sucesso",
            "lanche": lanche.serialize()
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        db_session.close()
