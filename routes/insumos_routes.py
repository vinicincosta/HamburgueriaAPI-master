"""Insumos, entradas de estoque e ligacao lanche x insumo."""

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from auth import roles_required
from models import *

bp = Blueprint("insumos", __name__)


@bp.route('/update_insumo/<int:id_insumo>', methods=['PUT'])
@roles_required('admin')
def update_insumo(id_insumo):
    """
        PUT /update_insumo/<id_insumo>
        ----------------------------------------------------
        Atualiza os dados de um insumo existente.
        Apenas os campos enviados no JSON são modificados.

         Parâmetro:
            id_insumo (int) — ID do insumo a ser atualizado.

         Corpo da requisição (opcional):
        {
            "nome_insumo": "Queijo Mussarela",
            "qtd_insumo": 12,
            "custo": 5.80,
            "categoria_id": 1
        }

         Regras automáticas:
            - Se quantidade <= 5 → todos os lanches que usam esse insumo serão desativados.

         Exemplo de resposta:
        {
            "success": true,
            "message": "Insumo atualizado com sucesso.",
            "insumo": {
                "id_insumo": 3,
                "nome_insumo": "Queijo Mussarela",
                "qtd_insumo": 12,
                "categoria_id": 1
            }
        }
        """

    db_session = local_session()
    try:
        # Se não houver JSON, define um dicionário vazio
        data = request.get_json(silent=True) or {}

        insumo = db_session.execute(
            select(Insumo).filter_by(id_insumo=id_insumo)
        ).scalar_one_or_none()

        if not insumo:
            return jsonify({"error": "Insumo não encontrado"}), 404

        # Atualiza os dados apenas se vierem no JSON, senão mantém os atuais
        insumo.nome_insumo = data.get('nome_insumo', insumo.nome_insumo)
        insumo.qtd_insumo = data.get('qtd_insumo', insumo.qtd_insumo)
        insumo.custo = data.get('custo', insumo.custo)
        insumo.categoria_id = data.get('categoria_id', insumo.categoria_id)

        LIMITE_MINIMO = 5
        if insumo.qtd_insumo <= LIMITE_MINIMO:
            # pega todos os lanches que usam esse insumo
            lanches_relacionados = db_session.execute(select(Lanche)
                                                      .join(Lanche_insumo, Lanche.id_lanche == Lanche_insumo.lanche_id)
                                                      .filter(Lanche_insumo.insumo_id == insumo.id_insumo)).all()

            # desativa os lanches
            for lanche in lanches_relacionados:
                lanche.disponivel = False

        db_session.commit()
        return jsonify({
            "success": True,
            "message": "Insumo atualizado com sucesso.",
            "insumo": insumo.serialize()
        }), 200

    except Exception as e:
        db_session.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        db_session.close()


@bp.route("/entradas", methods=["POST"])
@roles_required('admin')
def cadastrar_entrada():
    """
        API para registrar entrada de estoque de insumos ou bebidas.

        # Endpoint:
        POST /entradas

        ## Corpo da Requisição (JSON)
        {
            "qtd_entrada": 10,
            "data_entrada": "2025-03-20",
            "nota_fiscal": "NF123",
            "valor_entrada": 150.0,
            "insumo_id": 2
        }

        ## Resposta (JSON)
        {
            "success": "Entrada cadastrada com sucesso",
            "entrada": { ... }
        }
        """
    db_session = local_session()
    try:
        dados = request.get_json()

        # Campos obrigatórios
        campos_obrigatorios = ["qtd_entrada", "data_entrada", "nota_fiscal", "valor_entrada"]

        if not all(campo in dados for campo in campos_obrigatorios):
            return jsonify({"error": "Campos obrigatórios ausentes"}), 400

        if any(dados[campo] == "" for campo in campos_obrigatorios):
            return jsonify({"error": "Preencha todos os campos"}), 400

            # Validações numéricas

        qtd = int(dados["qtd_entrada"])
        valor = float(dados["valor_entrada"])

        insumo_id = None
        bebida_id = None

        if qtd <= 0 or valor <= 0:
            return jsonify({"error": "Quantidade e valor devem ser maiores que zero"}), 400

        if 'insumo_id' in dados and 'bebida_id' in dados:
            return jsonify({"error": "Insira apenas o ID de um item"}), 400
        elif 'insumo_id' in dados:
            # Verificar se o insumo existe
            # insumo = local_session.query(Insumo).filter_by(id_insumo=dados["insumo_id"]).first()
            insumo = db_session.execute(select(Insumo).filter_by(id_insumo=dados["insumo_id"])).scalar()
            if not insumo:
                return jsonify({"error": "Não encontrado"}), 400
            insumo_id = dados['insumo_id']
            # Atualiza o estoque do insumo
            print("quantidade: ", insumo.qtd_insumo)
            insumo.qtd_insumo += qtd

            insumo.save(db_session)

        elif 'bebida_id' in dados:
            # bebida = local_session.query(Bebida).filter_by(id_bebida=dados["bebida_id"]).first()
            bebida = db_session.execute(select(Bebida).filter_by(id_bebida=dados["bebida_id"])).scalar_one_or_none()
            if not bebida:
                return jsonify({"error": "Não encontrado"}), 400
            bebida_id = dados['bebida_id']
            bebida.quantidade += qtd

            bebida.save(db_session)
        else:
            return jsonify({"error": "Não encontrado"}), 400

        # Cria a entrada
        nova_entrada = Entrada(
            nota_fiscal=dados["nota_fiscal"],
            data_entrada=dados["data_entrada"],
            qtd_entrada=qtd,
            valor_entrada=valor,
            insumo_id=insumo_id,
            bebida_id=bebida_id
        )

        nova_entrada.save(db_session)

        return jsonify({
            "success": "Entrada cadastrada com sucesso",
            "entrada": nova_entrada.serialize()
        }), 201

    except Exception as e:
        return jsonify({"error": f"Erro ao salvar entrada: {str(e)}"}), 500


@bp.route('/insumos', methods=['POST'])
@roles_required('admin')
def cadastrar_insumo():
    """
       API para cadastrar novos insumos utilizados nos lanches.

       # Endpoint:
       POST /insumos

       ## Corpo da Requisição (JSON)
       {
           "nome_insumo": "Tomate",
           "categoria_id": 1,
           "custo": 5.40
       }

       ## Resposta (JSON)
       {
           "success": "Insumo cadastrado com sucesso",
           "insumos": { ... }
       }
       """
    db_session = local_session()
    try:
        dados_insumo = request.get_json()

        campos_obrigatorios = ["nome_insumo", "categoria_id", "custo"]

        if not all(campo in dados_insumo for campo in campos_obrigatorios):
            return jsonify({"error": "Campo inexistente"}), 400

        if any(not dados_insumo[campo] for campo in campos_obrigatorios):
            return jsonify({"error": "Preencher todos os campos"}), 400

        else:
            form_novo_insumo = Insumo(
                nome_insumo=dados_insumo['nome_insumo'],
                categoria_id=dados_insumo['categoria_id'],
                custo=dados_insumo['custo'],
            )
            print(form_novo_insumo)
            form_novo_insumo.save(db_session)

            dicio = form_novo_insumo.serialize()
            resultado = {"success": "Insumo cadastrado com sucesso", "insumos": dicio}

            return jsonify(resultado), 201

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route("/lanche_insumos", methods=["POST"])
@roles_required('admin')
def cadastrar_lanche_insumo():
    """
        API para vincular um insumo à receita de um lanche.

        # Endpoint:
        POST /lanche_insumos

        ## Corpo da Requisição (JSON)
        {
            "lanche_id": 1,
            "insumo_id": 3,
            "qtd_insumo": 100
        }

        ## Resposta (JSON)
        {
            "success": "Insumo adicionado à receita do lanche com sucesso",
            "lanche_insumo": { ... }
        }
        """
    dados = request.json
    # Verificar campos obrigatórios
    campos_obrigatorios = ["lanche_id", "insumo_id", "qtd_insumo"]
    if not all(campo in dados for campo in campos_obrigatorios):
        return jsonify({"error": "Campos obrigatórios não informados"}), 400

    if any(dados[campo] == "" for campo in campos_obrigatorios):
        return jsonify({"error": "Preencher todos os campos"}), 400

    lanche_id = dados["lanche_id"]
    insumo_id = dados["insumo_id"]
    qtd_insumo = dados["qtd_insumo"]

    # Verificar se o lanche existe
    # lanche = local_session.query(Lanche).filter_by(id_lanche=lanche_id).first()
    lanche = local_session.execute(select(Lanche).filter_by(id_lanche=lanche_id)).first()
    if not lanche:
        return jsonify({"error": "Lanche não encontrado"}), 404

    # Verificar se o insumo existe
    # insumo = local_session.query(Insumo).filter_by(id_insumo=insumo_id).first()
    insumo = local_session.execute(select(Insumo).filter_by(id_insumo=insumo_id)).first()
    if not insumo:
        return jsonify({"error": "Insumo não encontrado"}), 404

    # Verificar se esse insumo já está vinculado ao lanche
    # ja_existe = local_session.query(Lanche_insumo).filter_by(
    #     lanche_id=lanche_id, insumo_id=insumo_id
    # ).first()
    ja_existe = local_session.execute(select(Lanche_insumo).filter_by(lanche_id=lanche_id, insumo_id=insumo_id)).first()

    if ja_existe:
        return jsonify({"error": "Esse insumo já está vinculado a esse lanche"}), 409

    try:
        qtd = int(qtd_insumo)
        if qtd <= 0:
            return jsonify({"error": "Quantidade deve ser maior que zero"}), 400
    except ValueError:
        return jsonify({"error": "Quantidade deve ser numérica"}), 400

    # Criar o vínculo lanche-insumo
    novo_item_receita = Lanche_insumo(
        lanche_id=lanche_id,
        insumo_id=insumo_id,
        qtd_insumo=qtd
    )

    try:
        novo_item_receita.save(local_session)
        return jsonify({
            "success": "Insumo adicionado à receita do lanche com sucesso",
            "lanche_insumo": novo_item_receita.serialize()
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/insumos', methods=['GET'])
@roles_required('cliente', 'garcom', 'cozinha', 'admin')
def listar_insumos():
    """
        GET /insumos
        ---------------------------
        Lista todos os insumos cadastrados.

         Exemplo de resposta:
        {
            "insumos": [
                {
                    "id_insumo": 3,
                    "nome_insumo": "Queijo",
                    "qtd_insumo": 20,
                    "validade": "2025-04-20",
                    "categoria_id": 1
                }
            ],
            "success": "Listado com sucesso"
        }
        """
    db_session = local_session()
    try:

        sql_insumos = select(Insumo)
        resultado_insumos = db_session.execute(sql_insumos).scalars()
        insumos = []
        for n in resultado_insumos:
            insumos.append(n.serialize())
            print(insumos[-1])
        return jsonify({
            "insumos": insumos,
            "success": "Listado com sucesso",
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/lanche_insumos', methods=['GET'])
@roles_required('admin', 'cozinha')
def listar_lanche_insumos():
    """
       GET /lanche_insumos
       ---------------------------
       Lista a tabela que relaciona lanches e insumos.

       Exemplo de resposta:
       {
           "lanche_insumos": [
               {
                   "id": 1,
                   "lanche_id": 2,
                   "insumo_id": 3,
                   "qtd_insumo": 1
               }
           ],
           "success": "Listado com sucesso"
       }
       """
    db_session = local_session()
    try:

        sql_lanche_insumo = select(Lanche_insumo)
        resultado_lanche_insumos = db_session.execute(sql_lanche_insumo).scalars()
        lanche_insumos = []

        for n in resultado_lanche_insumos:
            lanche_insumos.append(n.serialize())
            print(lanche_insumos[-1])
        return jsonify({
            "lanche_insumos": lanche_insumos,
            "success": "Listado com sucesso",
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/entradas', methods=['GET'])
@roles_required('admin')
def listar_entradas():
    """
    GET /entradas
    ---------------------------
    Lista todas as entradas de estoque registradas.

     Exemplo de resposta:
    {
        "entradas": [
            {
                "id_entrada": 5,
                "qtd_entrada": 10,
                "data_entrada": "2025-03-10",
                "valor_entrada": 150,
                "insumo_id": 2
            }
        ],
        "success": "Listado com sucesso"
    }
    """
    db_session = local_session()
    try:
        sql_entradas = select(Entrada)
        resultado_entradas = db_session.execute(sql_entradas).scalars()
        entradas = []
        for n in resultado_entradas:
            entradas.append(n.serialize())
            print(entradas[-1])
        return jsonify({
            "entradas": entradas,
            "success": "Listado com sucesso",
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/get_insumo_id/<id_insumo>', methods=['GET'])
@roles_required('admin')
def get_insumo_id(id_insumo):
    db_session = local_session()
    try:
        insumo = db_session.execute(
            select(Insumo).filter_by(id_insumo=int(id_insumo))
        ).scalar_one_or_none()

        if not insumo:
            return jsonify({
                "error": "Insumo não encontrado"
            }), 404

        return jsonify({
            "success": "Insumo encontrado com sucesso",
            "id_insumo": insumo.id_insumo,
            "nome_insumo": insumo.nome_insumo,
            "qtd_insumo": insumo.qtd_insumo,
            "custo": insumo.custo,
            "categoria_id": insumo.categoria_id,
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


@bp.route('/insumos/<id_insumo>', methods=['PUT'])  #
@roles_required('admin')
def editar_insumo(id_insumo):
    """
        PUT /insumos/<id_insumo>
        ----------------------------------------------------
        Edita informações de um insumo.

         Parâmetro:
            id_insumo (int)

         Corpo esperado:
        {
            "nome_insumo": "Tomate",
            "categoria_id": 1
        }

         O que faz:
            - Verifica se o insumo existe.
            - Confere campos obrigatórios.
            - Atualiza nome e categoria.
            - Retorna insumo atualizado.

         Exemplo de resposta:
        {
            "success": "insumo editado com sucesso",
            "insumos": { ... }
        }
        """
    db_session = local_session()
    try:
        dados_editar_insumo = request.get_json()

        insumo_resultado = db_session.execute(select(Insumo).filter_by(id_insumo=int(id_insumo))).scalar()
        print(insumo_resultado)

        if not insumo_resultado:
            return jsonify({"error": "Insumo não encontrado"}), 400

        campos_obrigatorios = ["nome_insumo", "categoria_id"]

        if not all(campo in dados_editar_insumo for campo in campos_obrigatorios):
            return jsonify({"error": "Campo inexistente"}), 400

        if any(not dados_editar_insumo[campo] for campo in campos_obrigatorios):
            return jsonify({"error": "Preencher todos os campos"}), 400

        else:
            insumo_resultado.nome_insumo = dados_editar_insumo['nome_insumo']
            insumo_resultado.categoria_id = dados_editar_insumo['categoria_id']

            insumo_resultado.save(db_session)
            dicio = insumo_resultado.serialize()
            resultado = {"success": "insumo editado com sucesso", "insumos": dicio}

            return jsonify(resultado), 201

    except ValueError:
        return jsonify({
            "error": "Valor inserido inválido"
        }), 400

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route("/lanche_insumo", methods=["DELETE"])
@roles_required('admin')
def deletar_lanche_insumo():
    print("aaaaaaaaaaaaaaaaa")
    """
        DELETE /lanche_insumo
        ----------------------------------------------------
        Remove o vínculo entre um lanche e um insumo.

         Corpo da requisição:
        {
            "lanche_id": 3,
            "insumo_id": 8
        }

         O que faz:
            - Verifica se o vínculo existe.
            - Caso exista, remove.
            - Retorna confirmação.

         Exemplo de resposta:
        {
            "success": "Relacionamento removido com sucesso"
        }
        """
    dados = request.json

    # Verificação dos campos obrigatórios
    if not dados or "lanche_id" not in dados or "insumo_id" not in dados:
        return jsonify({"error": "Informe 'lanche_id' e 'insumo_id' no corpo da requisição"}), 400

    lanche_id = dados["lanche_id"]
    insumo_id = dados["insumo_id"]

    # Verificar se o vínculo existe
    # relacionamento = local_session.query(Lanche_insumo).filter_by(
    #     lanche_id=lanche_id, insumo_id=insumo_id
    # ).first()

    # Trazendo objeto
    relacionamento = local_session.execute(
        select(Lanche_insumo).filter_by(
            lanche_id=lanche_id,
            insumo_id=insumo_id
        )
    ).scalars().first()

    if not relacionamento:
        return jsonify({"error": "Esse insumo não está vinculado a esse lanche"}), 404

    try:
        local_session.delete(relacionamento)
        local_session.commit()
        return jsonify({"success": "Relacionamento removido com sucesso"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
