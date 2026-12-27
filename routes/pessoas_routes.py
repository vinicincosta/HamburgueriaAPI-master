"""Pessoas (funcionarios e clientes)."""

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from auth import roles_required
from models import *

bp = Blueprint("pessoas", __name__)


@bp.route('/pessoas', methods=['GET'])
@roles_required('admin')
def listar_pessoas():
    """
       GET /pessoas
       ---------------------------
       Lista todas as pessoas cadastradas no sistema.

       Exemplo de resposta:
       {
           "pessoas": [
               {
                   "id_pessoa": 1,
                   "nome_pessoa": "João Silva",
                   "email": "joao@gmail.com",
                   "papel": "garcom"
               }
           ],
           "success": "Listado com sucesso"
       }
       """
    db_session = local_session()
    try:
        sql_pessoa = select(Pessoa)
        resultado_pessoas = db_session.execute(sql_pessoa).scalars()
        pessoas = []
        for n in resultado_pessoas:
            pessoas.append(n.serialize())
            print(pessoas[-1])

        return jsonify({
            "pessoas": pessoas,
            "success": "Listado com sucesso"
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/id_pessoa/<id_pessoa>', methods=['GET'])
@roles_required('admin')
def listar_pessoa_by_id(id_pessoa):
    """
        GET /pessoas/pessoa<id_pessoa>
        -----------------------------------
        Retorna uma pessoa específica pelo ID.

        🔹 Exemplo de resposta:
        {
            "pessoa": {
                "id_pessoa": 3,
                "nome_pessoa": "Maria",
                "email": "maria@gmail.com"
            },
            "success": "Listado com sucesso"
        }
        """
    db_session = local_session()
    try:

        pessoa = db_session.execute(
            select(Pessoa).filter_by(id_pessoa=int(id_pessoa))
        ).scalar_one_or_none()

        # sql_pessoa = select(Pessoa).filter_by(id_pessoa=Pessoa.id_pessoa)
        # resultado_pessoa = db_session.execute(sql_pessoa).scalar()
        # pessoas = []
        # for n in resultado_pessoa:
        #     pessoas.append(n.serialize())
        #     print(pessoas[-1])

        return jsonify({
            "pessoa": pessoa.serialize(),
            "success": "Listado com sucesso"
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/pessoas/<id_pessoa>', methods=['PUT'])  #
@roles_required('admin')
def editar_pessoa(id_pessoa):
    """
       PUT /pessoas/<id_pessoa>
       ----------------------------------------------------
       Edita os dados completos de uma pessoa.

        Parâmetro:
           id_pessoa (int)

        Corpo esperado:
       {
           "nome_pessoa": "João",
           "cpf": "12345678900",
           "salario": 2200,
           "papel": "garcom",
           "senha_hash": "HASH...",
           "email": "teste@gmail.com",
           "status_pessoa": "Ativo"
       }

        O que faz:
           - Valida existência da pessoa.
           - Confere todos os campos obrigatórios.
           - Atualiza dados cadastrados.
           - Retorna dados atualizados.

        Exemplo:
       {
           "success": "Pessoa editada com sucesso",
           "pessoas": { ... }
       }
       """
    db_session = local_session()
    try:
        dados_editar_pessoa = request.get_json()

        pessoa_resultado = db_session.execute(select(Pessoa).filter_by(id_pessoa=int(id_pessoa))).scalar()
        print(pessoa_resultado)

        if not pessoa_resultado:
            return jsonify({"error": "Pessoa não encontrada"}), 400

        # campos_obrigatorios = ["nome_pessoa", "cpf", "salario", "papel", "senha_hash", "email"]

        # if not all(campo in dados_editar_pessoa for campo in campos_obrigatorios):
        #     return jsonify({"error": "Campo inexistente"}), 400

        # if any(not dados_editar_pessoa[campo] for campo in campos_obrigatorios):
        #     return jsonify({"error": "Preencher todos os campos"}), 400

        else:
            pessoa_resultado.nome_pessoa = dados_editar_pessoa['nome_pessoa']
            pessoa_resultado.cpf = dados_editar_pessoa['cpf']
            pessoa_resultado.salario = dados_editar_pessoa['salario']
            pessoa_resultado.papel = dados_editar_pessoa['papel']
            # pessoa_resultado.senha_hash = dados_editar_pessoa['senha_hash']
            pessoa_resultado.email = dados_editar_pessoa['email']
            pessoa_resultado.status_pessoa = dados_editar_pessoa['status_pessoa']
            pessoa_resultado.save(db_session)

            dicio = pessoa_resultado.serialize()
            resultado = {"success": "Pessoa editada com sucesso", "pessoas": dicio}

            return jsonify(resultado), 200

    except ValueError:
        return jsonify({
            "error": "Valor inserido inválido"
        })

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route("/deletar_pessoa/<id_pessoa>", methods=["DELETE"])
@roles_required('admin')
def deletar_pessoa(id_pessoa):
    db_session = local_session()

    try:
        pessoa_del = db_session.execute(select(Pessoa).filter_by(id_pessoa=int(id_pessoa))).scalar()

        if not pessoa_del:
            return jsonify({
                "error": 'Pessoa não encontrada'
            })

        pessoa_del.delete(db_session)
        return jsonify({
            "success": "Pessoa deletada com sucesso"
        })

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/clientes', methods=['GET'])
@roles_required('garcom', 'admin')
def listar_clientes():
    """
       GET /clientes
       ---------------------------
       Lista só os clientes ativos, com id, nome e e-mail (sem CPF nem salário).
       Usada pelo app do garçom para escolher o cliente da mesa.

       Exemplo de resposta:
       {
           "clientes": [
               {"id_pessoa": 3, "nome_pessoa": "Maria", "email": "maria@gmail.com"}
           ]
       }
    """
    db_session = local_session()
    try:
        pessoas = db_session.execute(select(Pessoa).where(Pessoa.papel == 'cliente')).scalars().all()
        clientes = [
            {"id_pessoa": p.id_pessoa, "nome_pessoa": p.nome_pessoa, "email": p.email}
            for p in pessoas if p.status_pessoa != "Inativo"
        ]
        return jsonify({"clientes": clientes}), 200
    finally:
        db_session.close()

