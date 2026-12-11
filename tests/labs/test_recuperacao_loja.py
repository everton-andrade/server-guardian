from companies.labs.sectors.validation.response45.recuperacao_loja import execute


def test_customer_recovery_outcomes():
    rows = execute()
    assert len(rows) == 6 and all(row["esperado_confirmado"] for row in rows)
    assert [row["arquivos_integros"] for row in rows] == [75, 100, 100, 75, 75, 100]
    assert rows[-1]["escritas_na_retentativa"] == 0
