"""Categorias."""

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from auth import roles_required
from models import *

bp = Blueprint("categorias", __name__)


@bp.route('/categorias', methods=['POST'])
@roles_required('admin')
def cadastrar_categoria():
    """
        API para cadastrar categorias de bebidas, lanches e insumos.

        # Endpoint:
        POST /categorias

        ## Corpo da Requisição (JSON)
        {
            "nome_categoria": "Refrigerantes"
        }

        ## Resposta (JSON)
        {
            "success": "Categoria cadastrada com sucesso",
            "categorias": { ... }
        }
        """
    db_session = local_session()
    try:
        dados_categoria = request.get_json()

        if not 'nome_categoria' in dados_categoria:
            return jsonify({
                "error": "Campo inexistente",
            })
        if dados_categoria['nome_categoria'] == "":
            return jsonify({
                "error": "Preencher todos os campos"
            })
        else:
            nome_categoria = dados_categoria['nome_categoria']
            form_nova_categoria = Categoria(
                nome_categoria=nome_categoria,
            )
            print(form_nova_categoria)
            form_nova_categoria.save(db_session)

            dicio = form_nova_categoria.serialize()
            resultado = {"success": "Categoria cadastrada com sucesso", "categorias": dicio}

            return jsonify(resultado), 201
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/categorias', methods=['GET'])
@roles_required('admin', 'cozinha')
def listar_categorias():
    """
       GET /categorias
       ---------------------------
       Lista todas as categorias de insumos.

        Exemplo de resposta:
       {
           "categorias": [
               {
                   "id_categoria": 1,
                   "nome_categoria": "Carnes"
               }
           ],
           "success": "Listado com sucesso"
       }
       """
    db_session = local_session()
    try:
        sql_categorias = select(Categoria)
        resultado_categorias = db_session.execute(sql_categorias).scalars()
        categorias = []
        for n in resultado_categorias:
            categorias.append(n.serialize())
            print(categorias[-1])
        return jsonify({
            "categorias": categorias,
            "success": "Listado com sucesso",
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/categorias/categoria<id_categoria>', methods=['GET'])
@roles_required('admin')
def listar_cateogira_by_id(id_categoria):
    """
       GET /categorias/categoria<id_categoria>
       ------------------------------------------------
       Retorna uma categoria específica.

        Exemplo de resposta:
       {
           "categoria": {
               "id_categoria": 1,
               "nome_categoria": "Verduras"
           },
           "success": "Listado com sucesso"
       }
       """
    db_session = local_session()
    try:
        categoria_del = db_session.execute(
            select(Categoria).filter_by(id_categoria=int(id_categoria))).scalar_one_or_none()
        # pessoas = []
        # for n in resultado_pessoas:
        #     pessoas.append(n.serialize())
        #     print(pessoas[-1])

        return jsonify({
            "categoria": categoria_del.serialize(),
            "success": "Listado com sucesso",
            "id_categoria": categoria_del.id_categoria,
            "nome_categoria": categoria_del.nome_categoria,
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/categorias/<id_categoria>', methods=['PUT'])  #
@roles_required('admin')
def editar_categoria(id_categoria):
    """
        PUT /categorias/<id_categoria>
        ----------------------------------------------------
        Edita o nome de uma categoria.

         Parâmetro:
            id_categoria (int)

         Corpo esperado:
        {
            "nome_categoria": "Bebidas"
        }

         O que faz:
            - Valida se a categoria existe.
            - Confere campo obrigatório.
            - Atualiza nome.
            - Retorna categoria atualizada.

         Exemplo de resposta:
        {
            "success": "categoria editada com sucesso",
            "categorias": { ... }
        }
        """
    db_session = local_session()
    try:
        dados_editar_categoria = request.get_json()

        categoria_resultado = db_session.execute(select(Categoria).filter_by(id_categoria=int(id_categoria))).scalar()
        print(categoria_resultado)

        if not categoria_resultado:
            return jsonify({
                "error": "Categoria não encontrada"
            })

        if not 'nome_categoria' in dados_editar_categoria:
            return jsonify({
                "error": "Campo inexistente"
            }), 400

        if dados_editar_categoria['nome_categoria'] == "":
            return jsonify({
                "error": "Preencher todos os campos"
            }), 400

        else:
            categoria_resultado.nome_categoria = dados_editar_categoria['nome_categoria']

            categoria_resultado.save(db_session)

            dicio = categoria_resultado.serialize()
            resultado = {"success": "categoria editado com sucesso", "categorias": dicio}

            return jsonify(resultado), 200

    except ValueError:
        return jsonify({
            "error": "Valor inserido inválido"
        }), 400

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route("/deletar_categoria/<id_categoria>", methods=["DELETE"])
@roles_required('admin')
def deletar_categoria(id_categoria):
    db_session = local_session()

    try:
        categoria_del = db_session.execute(select(Categoria).filter_by(id_categoria=int(id_categoria))).scalar()

        if not categoria_del:
            return jsonify({
                "error": 'Categoria não encontrada'
            })

        categoria_del.delete(db_session)
        return jsonify({
            "success": "Categoria deletada com sucesso"
        })

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()
