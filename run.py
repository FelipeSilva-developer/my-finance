import os

from waitress import serve

from app import create_app

app = create_app()

# Por padrão só a própria máquina acessa (127.0.0.1).
# Para liberar a rede de casa, defina MYFINANCE_HOST com o IP interno do notebook
# (ex.: 192.168.0.20). Nunca use 0.0.0.0 num notebook conectado a rede pública.
HOST = os.environ.get("MYFINANCE_HOST", "127.0.0.1")
PORT = int(os.environ.get("MYFINANCE_PORT", "5005"))

if __name__ == "__main__":
    print(f"Contas em Dia em http://{HOST}:{PORT}  (Ctrl+C para parar)")
    serve(app, host=HOST, port=PORT, threads=8)
