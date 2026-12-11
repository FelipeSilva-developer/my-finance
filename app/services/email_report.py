from __future__ import annotations
import logging
import os
import smtplib
from email.message import EmailMessage

log = logging.getLogger(__name__)


def smtp_configurado() -> bool:
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))


def enviar_email_relatorio(destino: str, assunto: str, corpo_html: str, anexo: bytes, anexo_nome: str) -> bool:
    """Envia o relatório por SMTP. Retorna False sem tentar nada se o SMTP não estiver configurado.

    Variáveis: SMTP_HOST, SMTP_PORT (padrão 587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM.
    """
    if not smtp_configurado():
        return False
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = os.environ["SMTP_FROM"]
    msg["To"] = destino
    msg.set_content("Seu relatório está em anexo. Abra o HTML para ver a versão formatada.")
    msg.add_alternative(corpo_html, subtype="html")
    msg.add_attachment(anexo, maintype="application", subtype="octet-stream", filename=anexo_nome)

    porta = int(os.environ.get("SMTP_PORT", "587"))
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], porta, timeout=20) as s:
            s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            s.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError):
        log.exception("Falha ao enviar relatório por e-mail")
        return False
