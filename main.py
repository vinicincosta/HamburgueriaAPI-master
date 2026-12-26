import os

from dotenv import load_dotenv

# Lê o arquivo .env (se existir). Precisa vir ANTES de importar o models,
# porque o models lê DATABASE_URL assim que é importado.
load_dotenv()

from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from models import init_db
from routes import (auth_routes, bebidas_routes, categorias_routes, insumos_routes,
                    lanches_routes, pedidos_routes, pessoas_routes, vendas_routes)

app = Flask(__name__)

# Sem chave (ou chave curta), a API nem sobe: melhor falhar aqui do que rodar insegura.
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "")
if len(JWT_SECRET_KEY) < 32:
    raise RuntimeError(
        "Defina JWT_SECRET_KEY (mínimo 32 caracteres) no .env. "
        'Gere uma com: python -c "import secrets; print(secrets.token_hex(32))"'
    )
app.config["JWT_SECRET_KEY"] = JWT_SECRET_KEY
jwt = JWTManager(app)

# CORS só é necessário se um navegador chamar a API direto (ex.: front em JavaScript).
# Informe os endereços separados por vírgula: CORS_ORIGINS=https://meu-app.vercel.app,https://outro.com
cors_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
if cors_origins:
    CORS(app, origins=cors_origins)

for modulo in (auth_routes, pessoas_routes, categorias_routes, lanches_routes,
               bebidas_routes, insumos_routes, pedidos_routes, vendas_routes):
    app.register_blueprint(modulo.bp)

# Cria as tabelas que ainda não existem (não mexe nas que já existem)
init_db()


@app.route("/")
def pagina_inicial():
    return jsonify({"api": "Hamburgueria API"})


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("FLASK_DEBUG") == "1")
