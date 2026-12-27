"""Login, cadastros e rota de teste do token."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, jwt_required
from sqlalchemy import select

from auth import roles_required
from models import *

bp = Blueprint("auth", __name__)


@bp.route('/login', methods=['POST'])
def login():
    """
        POST /login
        ----------------------------------------------------
        Realiza login do usuário e retorna:
        - token de acesso (JWT)
        - papel do usuário
        - nome do usuário

         Corpo da requisição:
        {
            "email": "usuario@email.com",
            "senha": "123456"
        }

         Exemplo de resposta:
        {
            "access_token": "<TOKEN_JWT>",
            "papel": "admin",
            "nome": "João Silva"
        }
        """
    dados = request.get_json()
    email = dados.get('email')
    senha = dados.get('senha')

    db_session = local_session()

    try:
        # Verifica se email e senha foram fornecidos
        if not email or not senha:
            return jsonify({'msg': 'Email e senha são obrigatórios'}), 400

        # Consulta o usuário pelo CPF
        sql = select(Pessoa).where(Pessoa.email == email)
        user = db_session.execute(sql).scalar()

        # Verifica se o usuário existe e se a senha está correta
        if user and user.check_password_hash(senha):
            if user.status_pessoa == "Inativo":
                return jsonify({'msg': 'Usuário inativo'}), 401
            access_token = create_access_token(
                identity=email,
                additional_claims={
                    "id_usuario": user.id_pessoa,
                    "papel": user.papel
                }
            )
            papel = user.papel  # Obtém o papel do usuário
            nome = user.nome_pessoa  # Obtém o nome do usuário
            print(f"Login bem-sucedido: {nome}, Papel: {papel}")  # Diagnóstico
            # login_user(user)
            return jsonify(access_token=access_token, papel=papel, nome=nome)  # Retorna o nome também
        print("Credenciais inválidas.")  # Diagnóstico
        return jsonify({'msg': 'Credenciais inválidas'}), 401
    finally:
        db_session.close()


@bp.route('/cadastro_pessoas_login', methods=['POST'])
@roles_required('admin')
def cadastro():
    """
        POST /cadastro_pessoas_login
        ----------------------------------------------------
        Cadastra um novo usuário no sistema.
        Se papel não for informado, assume "cliente".
        CPF somente é usado se papel = "admin".

         Corpo da requisição:
        {
            "nome_pessoa": "Maria",
            "cpf": "12345678901",
            "email": "maria@gmail.com",
            "papel": "admin",
            "senha": "123456",
            "salario": 2500
        }

         Exemplo de resposta:
        {
            "msg": "Usuário criado com sucesso",
            "user_id": 7
        }
        """
    dados = request.get_json()
    nome_pessoa = dados['nome_pessoa']
    cpf = dados['cpf']
    email = dados['email']
    papel = dados.get('papel', 'cliente')  # padrão vira cliente
    senha = dados['senha']
    salario = dados['salario']

    # 🔹 Sempre força status como "Ativo"
    status_pessoa = "Ativo"

    if not nome_pessoa or not email or not senha:
        return jsonify({"msg": "Nome, Email e senha são obrigatórios"}), 400

    # 🔹 Se o papel for admin → valida CPF
    if papel == "admin":
        if not cpf or len(cpf) != 11 or not cpf.isdigit():
            return jsonify({"msg": "O CPF do admin deve conter exatamente 11 dígitos numéricos."}), 400
    else:
        # 🔹 Se não for admin → ignora CPF e zera para evitar lixo
        cpf = None

    db_session = local_session()
    try:
        # Verificar se o usuário já existe
        user_check = select(Pessoa).where(Pessoa.email == email)
        usuario_existente = db_session.execute(user_check).scalar()

        if usuario_existente:
            return jsonify({"msg": "Usuário já existe"}), 400

        novo_usuario = Pessoa(
            nome_pessoa=nome_pessoa,
            cpf=cpf,
            papel=papel,
            salario=salario,
            status_pessoa=status_pessoa,  # sempre "Ativo"
            email=email
        )
        novo_usuario.set_senha_hash(senha)
        db_session.add(novo_usuario)
        db_session.commit()

        user_id = novo_usuario.id_pessoa
        return jsonify({"msg": "Usuário criado com sucesso", "user_id": user_id}), 201

    except Exception as e:
        db_session.rollback()
        return jsonify({"msg": f"Erro ao registrar usuário: {str(e)}"}), 500
    finally:
        db_session.close()


@bp.route('/usuarios', methods=['POST'])
def cadastro_usuarios():
    """
        API para cadastrar novos usuários no sistema.

        # Endpoint:
        POST /usuarios

        ## Corpo da Requisição (JSON)
        {
            "nome_pessoa": "Carlos Souza",
            "email": "carlos@email.com",
            "papel": "cliente",
            "senha": "123456",
            "cpf": "00011122233"
        }

        ## Resposta (JSON)
        {
            "msg": "Usuário criado com sucesso",
            "user_id": 12
        }
        """
    dados = request.get_json()
    nome_pessoa = dados['nome_pessoa']
    email = dados['email']
    papel = 'cliente'  # cadastro público: o papel nunca vem do cliente
    senha = dados['senha']
    cpf = dados['cpf']
    # salario = dados['salario']

    if not nome_pessoa or not email or not senha:
        return jsonify({"msg": "Nome de usuário, email e senha são obrigatórios"}), 400

    banco = local_session()
    try:
        # Verificar se o usuário já existe
        user_check = select(Pessoa).where(Pessoa.nome_pessoa == nome_pessoa)
        usuario_existente = banco.execute(user_check).scalar()

        if usuario_existente:
            return jsonify({"msg": "Usuário já existe"}), 400

        novo_usuario = Pessoa(nome_pessoa=nome_pessoa, email=email, papel=papel)
        novo_usuario.set_senha_hash(senha)
        banco.add(novo_usuario)
        banco.commit()

        user_id = novo_usuario.id_pessoa
        return jsonify({"msg": "Usuário criado com sucesso", "user_id": user_id}), 201
    except Exception as e:
        banco.rollback()
        return jsonify({"msg": f"Erro ao registrar usuário: {str(e)}"}), 500
    finally:
        banco.close()


@bp.route('/teste', methods=['GET'])
@jwt_required()
def rota_teste():
    db_session = local_session()
    try:
        claims = get_jwt()
        id_usuario = claims['id_usuario']
        return jsonify({'sucesso': id_usuario}), 200
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db_session.close()
