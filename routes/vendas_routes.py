"""Vendas e relatorios (graficos, faturamento)."""
import json
from datetime import datetime
from collections import defaultdict

from flask import Blueprint, jsonify, request
from sqlalchemy import select, func, and_, not_

from auth import roles_required
from models import *
from services.receita_service import (
    processar_receita,
    ajustes_para_json,
    LancheSeReceita,
    InsumoNaoEncontrado,
    EstoqueInsuficiente,
)

bp = Blueprint("vendas", __name__)


@bp.route('/vendas', methods=['POST'])
@roles_required('cliente', 'garcom', 'cozinha', 'admin')
def cadastrar_venda():
    """
    POST /vendas
    ------------
    Registra uma venda avulsa (ex: delivery via balcão sem pedido prévio).

    Comportamento:
      - Valida campos obrigatórios e a existência da pessoa responsável.
      - Se houver lanche: delega ao ReceitaService o processamento completo
        (ajustes, estoque, baixa). Não duplica lógica de receita.
      - Persiste a Venda com ajustes no formato padronizado.
      - Retorna a venda criada.

    Payload esperado:
      {
        "data_venda":      "2025-01-25 12:30:00",
        "pessoa_id":       5,
        "lanche_id":       2,          (opcional)
        "bebida_id":       1,          (opcional)
        "qtd_lanche":      1,
        "detalhamento":    "Mesa 3",
        "endereco":        "Presencial",
        "forma_pagamento": "Débito",
        "valor_venda":     18.50,
        "observacoes": {
          "adicionar": [],
          "remover":   []
        }
      }
    """
    db_session = local_session()

    try:
        dados = request.get_json()

        if not dados:
            return jsonify({"error": "JSON inválido"}), 400

        campos = ["data_venda", "pessoa_id", "qtd_lanche", "detalhamento"]
        if not all(campo in dados for campo in campos):
            return jsonify({"error": "Campos obrigatórios não informados"}), 400

        # --- Campos ---
        lanche_id      = dados.get("lanche_id")
        pessoa_id      = dados["pessoa_id"]
        bebida_id      = dados.get("bebida_id")
        data_venda     = dados["data_venda"]
        detalhamento   = dados["detalhamento"]
        qtd_lanche     = int(dados["qtd_lanche"])
        endereco       = dados.get("endereco", "Presencial")
        forma_pagamento = dados.get("forma_pagamento", "Indefinido")
        observacoes    = dados.get("observacoes") or {"adicionar": [], "remover": []}
        valor_venda    = float(dados.get("valor_venda", 0))
        tipo_venda = dados.get("tipo_venda")

        # --- Validar pessoa ---
        pessoa = db_session.execute(
            select(Pessoa).filter_by(id_pessoa=pessoa_id)
        ).scalar_one_or_none()

        if not pessoa:
            return jsonify({"error": "Pessoa não encontrada"}), 404

        # --- Normalizar IDs nulos ---
        lanche_id = lanche_id if lanche_id not in ("", None, "null") else None
        bebida_id = bebida_id if bebida_id not in ("", None, "null") else None

        # --- Processamento do lanche via ReceitaService ---
        # Substitui o bloco duplicado: receita base → ajustes → estoque → baixa.
        ajustes_formatados = []

        if lanche_id:
            lanche = db_session.execute(
                select(Lanche).filter_by(id_lanche=lanche_id)
            ).scalar_one_or_none()

            if not lanche:
                return jsonify({"error": "Lanche não encontrado"}), 404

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

        # --- Persistir venda ---
        nova_venda = Venda(
            data_venda=data_venda,
            lanche_id=lanche_id,
            tipo_venda=tipo_venda,
            pessoa_id=pessoa_id,
            bebida_id=bebida_id,
            valor_venda=valor_venda,
            detalhamento=detalhamento,
            status_venda=True,
            endereco=endereco,
            forma_pagamento=forma_pagamento,
            ajustes_receita=ajustes_para_json(ajustes_formatados)
        )

        nova_venda.save(db_session)

        venda_dict = nova_venda.serialize()
        # O campo ajustes_receita retorna a lista formatada diretamente
        venda_dict["ajustes_receita"] = ajustes_formatados

        return jsonify({
            "success": "Venda registrada com sucesso",
            "venda": venda_dict
        }), 201

    except Exception as e:
        db_session.rollback()
        print("ERRO cadastrar_venda:", str(e))
        return jsonify({"error": str(e)}), 500

    finally:
        db_session.close()


@bp.route('/vendas/receitas', methods=['GET'])
@roles_required('cozinha', 'admin')
def listar_receitas_vendas():
    """
       GET /vendas/receitas
       ---------------------------------
       Retorna todas as vendas ativas com suas receitas completas,
       incluindo ajustes feitos na venda.

        Exemplo de resposta:
       {
           "vendas_receitas": [
               {
                   "venda_id": 10,
                   "lanche": "X-Burger",
                   "pessoa_id": 4,
                   "receita_completa": [
                       {"insumo_id": 1, "nome": "Pão", "quantidade": 1},
                       {"insumo_id": 2, "nome": "Carne", "quantidade": 1}
                   ]
               }
           ]
       }
       """
    db_session = local_session()
    try:
        # Pega apenas vendas ativas
        # vendas = db_session.query(Venda).filter_by(status_venda=True).all()
        vendas = db_session.execute(select(Venda).filter_by(status_venda=True)).all()
        vendas_receitas = []

        for venda in vendas:
            # lanche = db_session.query(Lanche).filter_by(id_lanche=venda.lanche_id).first()
            lanche = db_session.execute(select(Lanche).filter_by(id_lanche=venda.lanche_id)).first()
            if not lanche:
                continue

            # Receita base do lanche
            # receita_base = db_session.query(Lanche_insumo).filter_by(lanche_id=lanche.id_lanche).all()
            receita_base = db_session.execute(select(Lanche_insumo).filter_by(lanche_id=lanche.id_lanche)).all()
            receita_dict = {str(item.insumo_id): item.qtd_insumo for item in receita_base}

            # Aplicar ajustes da venda
            if hasattr(venda, "ajustes_receita") and venda.ajustes_receita:
                ajustes = json.loads(venda.ajustes_receita)
                for insumo_id, qtd in ajustes.items():
                    receita_dict[str(insumo_id)] = qtd  # sobrescreve ou adiciona

            # Transformar em lista de insumos com nome
            receita_completa = []
            for insumo_id, qtd in receita_dict.items():
                # insumo = db_session.query(Insumo).filter_by(id_insumo=int(insumo_id)).first()
                insumo = db_session.execute(select(Insumo).filter_by(id_insumo=int(insumo_id))).first()
                if insumo:
                    receita_completa.append({
                        "insumo_id": insumo.id_insumo,
                        "nome": insumo.nome_insumo,
                        "quantidade": qtd
                    })

            vendas_receitas.append({
                "venda_id": venda.id_venda,
                "lanche": lanche.nome_lanche,
                "pessoa_id": venda.pessoa_id,
                "receita_completa": receita_completa
            })

        return jsonify({"vendas_receitas": vendas_receitas}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        db_session.close()


@bp.route('/vendas_id/<id_mesa>', methods=['GET'])
@roles_required('admin')
def listar_vendas_id(id_mesa):
    """
      GET /vendas_id/<id_mesa>
      -----------------------------------
      Retorna a venda vinculada a uma mesa específica.

       Parâmetro:
          id_mesa (int)

       Exemplo de resposta:
      {
          "sucesso": "venda encontrada com sucesso",
          "id_venda": 12,
          "data_venda": "2025-03-10",
          "valor_venda": 39.90,
          "status_venda": true,
          "mesa": 5,
          "lanche_id": 1,
          "pessoa_id": 3
      }
      """
    db_session = local_session()
    try:
        sql_vendas = db_session.execute(select(Venda).where(mesa=id_mesa)).scalar()
        if not sql_vendas:
            return jsonify({'error': 'venda não encontrada'})
        return jsonify({"sucesso": "venda encontrada com sucesso",
                        "id_venda": sql_vendas.id_venda,
                        "data_venda": sql_vendas.data_venda,
                        "valor_venda": sql_vendas.valor_venda,
                        "status_venda": sql_vendas.status_venda,
                        "mesa": sql_vendas.mesa,
                        "lanche_id": sql_vendas.lanche_id,
                        "pessoa_id": sql_vendas.pessoa_id})

    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/vendas', methods=['GET'])
@roles_required('admin')
def listar_vendas():
    """
     GET /vendas
     ---------------------------
     Lista todas as vendas cadastradas.

      Exemplo de resposta:
     {
         "vendas": [
             {
                 "id_venda": 12,
                 "mesa": 5,
                 "valor_venda": 39.90,
                 "status_venda": true
             }
         ]
     }
     """
    db_session = local_session()
    try:
        sql_vendas = select(Venda).order_by(Venda.id_venda.desc())

        venda_resultado = db_session.execute(sql_vendas).scalars()
        vendas = []
        for n in venda_resultado:
            vendas.append(n.serialize())
            print(vendas[-1])
        return jsonify({
            "vendas": vendas
        })
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()


@bp.route('/dados_grafico')
@roles_required('admin')
def dados_grafico():
    """
       GET /dados_grafico
       ----------------------------------------------------
       Retorna dados agregados de vendas por mês
       para exibição em gráficos de faturamento simples.

        O que faz:
           - Agrupa vendas por ano/mês.
           - Soma valor total de vendas.
           - Retorna labels e valores prontos para gráfico.

        Exemplo de resposta:
       {
           "labels": ["11/2025", "12/2025"],
           "values": [1200.50, 845.30]
       }
       """
    session = local_session()

    vendas = session.query(Venda).all()

    agrupado = {}

    for v in vendas:
        data = v.data_venda

        # Se veio como string, converter
        if isinstance(data, str):
            data = datetime.strptime(data, "%Y-%m-%d %H:%M:%S")

        ano = data.year
        mes = data.month
        chave = (ano, mes)

        if chave not in agrupado:
            agrupado[chave] = 0

        agrupado[chave] += v.valor_venda

    agrupado_ordenado = dict(sorted(agrupado.items()))

    labels = [f"{mes:02d}/{ano}" for (ano, mes) in agrupado_ordenado.keys()]
    valores = list(agrupado_ordenado.values())

    return jsonify({"labels": labels, "values": valores})


@bp.route("/faturamento_mensal", methods=["GET"])
@roles_required('admin')
def faturamento_mensal():
    """
       GET /faturamento_mensal
       ----------------------------------------------------
       Retorna o faturamento mensal agregado (soma das vendas).

        O que faz:
           - Agrupa as vendas por mês.
           - Soma valores do mês.
           - Retorna lista com mês e valor.

        Exemplo de resposta:
       [
           {"mes": "2025-10", "faturamento": 1540.00},
           {"mes": "2025-11", "faturamento": 1870.90}
       ]
       """
    # vendas = local_session.query(Venda).all()
    db_session = local_session()
    # vendas = db_session.execute(select(Venda)).all()
    vendas = db_session.query(Venda).all()

    faturamento = defaultdict(float)

    for venda in vendas:
        try:
            # Converte string para datetime com hora
            data = datetime.strptime(venda.data_venda, "%Y-%m-%d %H:%M:%S")

            # Agrupa por ano-mês (ex: "2025-11")
            chave_mes = data.strftime("%Y-%m")

            faturamento[chave_mes] += venda.valor_venda

        except Exception as e:
            print("Erro:", venda.data_venda, e)

    resposta = [
        {"mes": mes, "faturamento": round(valor, 2)}
        for mes, valor in sorted(faturamento.items())
    ]
    return jsonify(resposta)


@bp.route('/vendas_valor_por_funcionario_mes', methods=['GET'])
@roles_required('admin')
def vendas_valor_por_funcionario_mes():
    month_str = request.args.get('month') or datetime.now().strftime('%Y-%m')
    include_delivery = request.args.get('include_delivery', 'false').lower() == 'true'
    include_zeros = request.args.get('include_zeros', 'false').lower() == 'true'

    db = local_session()
    try:
        qry = db.query(
            Pessoa.id_pessoa,
            Pessoa.nome_pessoa,
            func.count(Venda.id_venda).label('qtd'),
            func.coalesce(func.sum(Venda.valor_venda), 0).label('total')
        ).join(Pessoa, Pessoa.id_pessoa == Venda.pessoa_id) \
            .filter(func.substr(Venda.data_venda, 1, 7) == month_str) \
            .filter(func.lower(Pessoa.papel) == 'garcom')  # ✅ FILTRO FIXO

        # excluir delivery
        if not include_delivery:
            if 'pedido_id' in Venda.__table__.columns and 'numero_mesa' in Pedido.__table__.columns:
                qry = qry.join(Pedido, Pedido.id_pedido == Venda.pedido_id) \
                    .filter(Pedido.numero_mesa != 0)
            else:
                qry = qry.filter(
                    and_(
                        not_(Venda.endereco.ilike('%delivery%')),
                        not_(Venda.endereco.ilike('%entrega%')),
                        Venda.endereco != '0',
                        Venda.endereco != ''
                    )
                )

        rows = qry.group_by(Pessoa.id_pessoa, Pessoa.nome_pessoa) \
            .order_by(func.sum(Venda.valor_venda).desc()) \
            .all()

        labels = []
        counts = []
        totals = []
        ids_present = set()

        for pid, nome, qtd, total in rows:
            labels.append(nome)
            counts.append(int(qtd))
            totals.append(float(total or 0))
            ids_present.add(pid)

        # incluir garçons com 0 vendas
        if include_zeros:
            pessoas = db.query(Pessoa) \
                .filter(func.lower(Pessoa.papel) == 'garcom') \
                .all()

            for p in pessoas:
                if p.id_pessoa not in ids_present:
                    labels.append(p.nome_pessoa)
                    counts.append(0)
                    totals.append(0.0)

        return jsonify({
            "month": month_str,
            "labels": labels,
            "counts": counts,
            "totals": totals
        })

    finally:
        db.close()


@bp.route('/vendas_hoje_por_funcionario', methods=['GET'])
@roles_required('admin')
def vendas_hoje_por_funcionario():

    hoje = datetime.now().strftime('%Y-%m-%d')

    db = local_session()

    try:
        qry = db.query(
            Venda.pessoa_id.label('pessoa_id'),
            Pessoa.nome_pessoa.label('nome'),

            func.count(func.distinct(Venda.id_venda)).label('qtd'),
            func.coalesce(func.sum(Venda.valor_venda), 0).label('total')
        ).join(
            Pessoa, Pessoa.id_pessoa == Venda.pessoa_id
        ).filter(
            func.lower(Pessoa.papel) == 'garcom'
        ).filter(
            Venda.data_venda.like(f"{hoje}%")
        )

        # Exibir APENAS vendas presenciais de garçons
        if 'pedido_id' in Venda.__table__.columns and 'numero_mesa' in Pedido.__table__.columns:

            qry = qry.join(
                Pedido, Pedido.id_pedido == Venda.pedido_id
            ).filter(
                Pedido.numero_mesa != 0
            )

        rows = qry.group_by(
            Venda.pessoa_id,
            Pessoa.nome_pessoa
        ).all()

        labels = []
        counts = []
        totals = []
        ids = []

        for pid, nome, qtd, total in rows:
            ids.append(pid)
            labels.append(nome)
            counts.append(int(qtd))
            totals.append(float(total or 0))

        return jsonify({
            "date": hoje,
            "labels": labels,
            "counts": counts,
            "totals": totals,
            "ids": ids
        })

    finally:
        db.close()
