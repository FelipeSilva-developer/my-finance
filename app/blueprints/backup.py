from __future__ import annotations
import os
import shutil
import sqlite3
import tempfile
import io
from datetime import datetime
from flask import Blueprint, request, redirect, url_for, session, flash, send_file, current_app
from app.models import db
from app.blueprints.auth import login_required

backup_bp = Blueprint("backup", __name__)

def _get_sqlite_path() -> str | None:
    uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if uri.startswith("sqlite:///"):
        path = uri.replace("sqlite:///", "")
        if path == ":memory:":
            return None
        # Resolve path relative to instance or root if relative
        if not os.path.isabs(path):
            path = os.path.abspath(os.path.join(current_app.root_path, "..", path))
        return path
    return None

@backup_bp.route("/backup/download", methods=["GET"])
@login_required
def download_backup():
    db.session.commit()
    db_path = _get_sqlite_path()
    
    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    download_filename = f"financeiro-backup-{timestamp}.db"

    # Se estiver em memória (ex: testes) ou o arquivo físico não for encontrado diretamente
    if not db_path or not os.path.exists(db_path):
        raw_conn = db.session.connection().connection.driver_connection
        temp_disk = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        temp_disk.close()
        
        try:
            dest_conn = sqlite3.connect(temp_disk.name)
            raw_conn.backup(dest_conn)
            dest_conn.close()
            with open(temp_disk.name, "rb") as f:
                data = f.read()
            return send_file(
                io.BytesIO(data),
                as_attachment=True,
                download_name=download_filename,
                mimetype="application/x-sqlite3"
            )
        finally:
            if os.path.exists(temp_disk.name):
                os.remove(temp_disk.name)

    return send_file(
        db_path,
        as_attachment=True,
        download_name=download_filename,
        mimetype="application/x-sqlite3"
    )

@backup_bp.route("/backup/restore", methods=["POST"])
@login_required
def restore_backup():
    file = request.files.get("backup_file")
    if not file or not file.filename:
        flash("Nenhum arquivo de backup foi selecionado.", "warning")
        return redirect(url_for("auth.perfil"))

    # Validação de extensão
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".db", ".sqlite", ".sqlite3"]:
        flash("Arquivo inválido. Por favor, envie um arquivo de banco SQLite (.db ou .sqlite).", "danger")
        return redirect(url_for("auth.perfil"))

    # Salva em arquivo temporário para validação de integridade
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        file.save(tmp.name)
        temp_path = tmp.name

    try:
        # 1. Verifica header SQLite (magic bytes)
        with open(temp_path, "rb") as f:
            header = f.read(16)
        if not header.startswith(b"SQLite format 3\x00"):
            flash("Arquivo inválido. O arquivo enviado não é um banco de dados SQLite válido.", "danger")
            return redirect(url_for("auth.perfil"))

        # 2. Executa PRAGMA integrity_check
        test_conn = sqlite3.connect(temp_path)
        cursor = test_conn.cursor()
        cursor.execute("PRAGMA integrity_check;")
        check_result = cursor.fetchone()
        if not check_result or check_result[0] != "ok":
            test_conn.close()
            flash("O arquivo de banco de dados está corrompido e falhou no teste de integridade.", "danger")
            return redirect(url_for("auth.perfil"))

        # 3. Verifica presença de tabelas essenciais
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        test_conn.close()

        required_tables = {"user", "movimentacao", "conta_pagar"}
        if not required_tables.issubset(set(tables)):
            flash("O arquivo não contém a estrutura de tabelas necessária do My Finance.", "danger")
            return redirect(url_for("auth.perfil"))

        # 4. Substituição do banco de dados ativo
        db_path = _get_sqlite_path()
        if db_path:
            # Cria cópia de segurança antes da substituição
            if os.path.exists(db_path):
                shutil.copy2(db_path, f"{db_path}.bak")

            # Desconecta conexões ativas do SQLAlchemy
            db.session.remove()
            db.engine.dispose()

            # Substitui arquivo
            shutil.copy2(temp_path, db_path)
        else:
            # Em modo de teste in-memory
            raw_conn = db.session.connection().connection.driver_connection
            src_conn = sqlite3.connect(temp_path)
            src_conn.backup(raw_conn)
            src_conn.close()
            db.session.commit()

        flash("Backup restaurado com sucesso! Seus dados foram recuperados com integridade verificada.", "success")
        return redirect(url_for("dashboard.dashboard"))

    except Exception as e:
        flash(f"Erro ao restaurar backup: {str(e)}", "danger")
        return redirect(url_for("auth.perfil"))
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
