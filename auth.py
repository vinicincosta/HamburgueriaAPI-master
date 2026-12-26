from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import select

from models import Pessoa, local_session


def roles_required(*roles):
    """
    Exige um token válido (JWT) e um dos papéis informados.
    Já inclui o @jwt_required(), para ninguém esquecer de colocar os dois.

    Como funciona:
        - Lê o e-mail guardado no token (identity)
        - Busca a pessoa no banco e confere se o papel dela está em `roles`
        - Sem token ou token inválido -> 401 (resposta padrão do Flask-JWT-Extended)
        - Papel não permitido -> 403

    Exemplo (a ordem importa: primeiro a rota, depois o decorator):
        @bp.route('/insumos', methods=['POST'])
        @roles_required('admin')
        def cadastrar_insumo():
            ...
    """

    def wrapper(fn):
        @wraps(fn)
        @jwt_required()
        def decorated(*args, **kwargs):
            email = get_jwt_identity()
            db = local_session()
            try:
                user = db.execute(select(Pessoa).where(Pessoa.email == email)).scalar()
                if user and user.papel in roles:
                    return fn(*args, **kwargs)
                return jsonify(msg="Acesso negado: privilégios insuficientes"), 403
            finally:
                db.close()

        return decorated

    return wrapper
