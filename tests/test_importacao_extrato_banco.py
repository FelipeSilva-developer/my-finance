from datetime import date
from decimal import Decimal

from app.services.importacao import parse_extrato_csv

EXTRATO_BANCO = """Extrato de: Ag: 93 | Conta: 392142-5;;;;;
Data;Histórico;Docto.;Crédito (R$);Débito (R$);Saldo (R$)
02/12/2026;TED C SAL P/ C CORRENTE;2964160;6.206,17; ;5.208,80
02/12/2026;ENCARGOS LIMITE DE CRED;5893912; ;51,16;5.157,64
02/12/2026;IOF S/ UTILIZACAO LIMITE;5893912; ;6,70;5.150,94
02/12/2026;PIX ENVIADO;1806590; ;5.157,64;6,70
04/12/2026;PIX RECEBIDO;904365;309,12; ;302,42
04/12/2026;PIX ENVIADO;1828487; ;400,00;97,58
04/12/2026;PIX QR CODE DINAMICO;905331; ;618,24;715,82
11/12/2026;PIX ENVIADO;744315; ;29,00;744,82
11/12/2026;PIX ENVIADO;746442; ;93,00;837,82
;;;;;
;;;;;
Os dados acima tem como base 11/12/2026 às 09:09 e estão sujeitos a alterações.;;;;;
;;;;;
;;;;;
Lançamentos periódicos;;;;;
Data;Histórico;Docto.;Crédito (R$);Débito (R$);
;;;;Não há lançamentos disponíveis;;;;

;;Total;0,00;0,00;0,00;
"""


def test_extrato_de_banco_usa_credito_menos_debito_e_ignora_saldo():
    linhas, erros = parse_extrato_csv(EXTRATO_BANCO)
    assert erros == []
    valores = [(l["data"], l["descricao"], l["valor"]) for l in linhas]
    assert valores == [
        (date(2026, 12, 2), "TED C SAL P/ C CORRENTE", Decimal("6206.17")),
        (date(2026, 12, 2), "ENCARGOS LIMITE DE CRED", Decimal("-51.16")),
        (date(2026, 12, 2), "IOF S/ UTILIZACAO LIMITE", Decimal("-6.70")),
        (date(2026, 12, 2), "PIX ENVIADO", Decimal("-5157.64")),
        (date(2026, 12, 4), "PIX RECEBIDO", Decimal("309.12")),
        (date(2026, 12, 4), "PIX ENVIADO", Decimal("-400.00")),
        (date(2026, 12, 4), "PIX QR CODE DINAMICO", Decimal("-618.24")),
        (date(2026, 12, 11), "PIX ENVIADO", Decimal("-29.00")),
        (date(2026, 12, 11), "PIX ENVIADO", Decimal("-93.00")),
    ]


def test_linhas_de_metadados_e_totais_nao_viram_lancamentos():
    linhas, _ = parse_extrato_csv(EXTRATO_BANCO)
    assert all(l["descricao"] not in ("Total", "Lançamentos periódicos") for l in linhas)
    assert len(linhas) == 9


def test_formato_simples_data_descricao_valor_continua_funcionando():
    linhas, erros = parse_extrato_csv("data;descricao;valor\n01/12/2026;Salário;3000,00\n02/12/2026;Mercado;-150,00\n")
    assert erros == []
    assert [l["valor"] for l in linhas] == [Decimal("3000.00"), Decimal("-150.00")]
