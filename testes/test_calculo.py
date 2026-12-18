# testes/test_calculo.py
# Testes automáticos do cálculo do Simples Nacional - Anexo IV.
import json
from decimal import Decimal as D

import pytest

from calculo.simples import (
    ErroCalculo,
    ForaDoLimite,
    arredondar,
    calcular_simples,
    converter_valor_br,
    formatar_brl,
    identificar_faixa,
    somar_rbt12,
)
from config.carregador import carregar_tabela

# Os 12 meses da planilha de referência (Dezembro ... Novembro)
MESES_PLANILHA = [
    "121489.25", "41400.00", "34767.90", "81900.00", "49518.52", "82974.64",
    "108477.94", "92057.35", "78586.06", "121434.70", "91467.85", "161673.86",
]


@pytest.fixture(scope="module")
def tabela():
    return carregar_tabela()


def meses_com_total(total):
    """Monta 12 meses cuja soma é o total (tudo no 1º mês, o resto zero)."""
    return [D(total)] + [D(0)] * 11


# ---------- 1) Caso de teste da planilha ----------

def test_caso_da_planilha():
    r = calcular_simples(MESES_PLANILHA)
    assert r.rbt12 == D("1065748.07")
    assert r.faixa == 4
    assert r.aliquota_nominal == D("0.14")
    assert r.valor_deduzir == D("39780.00")
    assert arredondar(r.valor_apos_deducao) == D("109424.73")
    assert arredondar(r.aliquota_efetiva, 10) == D("0.1026741055")


def test_aliquota_de_cada_tributo_da_planilha():
    r = calcular_simples(MESES_PLANILHA)
    esperado = {
        "IRPJ": D("1.8276"), "CSLL": D("1.9713"), "Cofins": D("1.9405"),
        "PIS/Pasep": D("0.4210"), "ISS": D("4.1070"),
    }
    obtido = {nome: arredondar(valor * 100, 4) for nome, valor in r.aliquotas_tributos.items()}
    assert obtido == esperado


def test_soma_dos_tributos_igual_a_aliquota_efetiva():
    r = calcular_simples(MESES_PLANILHA)
    assert abs(sum(r.aliquotas_tributos.values()) - r.aliquota_efetiva) < D("1e-20")


def test_aceita_texto_ou_decimal():
    como_texto = calcular_simples(MESES_PLANILHA)
    como_decimal = calcular_simples([D(m) for m in MESES_PLANILHA])
    assert como_texto == como_decimal


# ---------- 2) Fronteiras de cada faixa ----------

@pytest.mark.parametrize("rbt12, faixa", [
    ("0.00", 1),
    ("180000.00", 1), ("180000.01", 2),
    ("360000.00", 2), ("360000.01", 3),
    ("720000.00", 3), ("720000.01", 4),
    ("1800000.00", 4), ("1800000.01", 5),
    ("3600000.00", 5), ("3600000.01", 6),
    ("4800000.00", 6),
])
def test_fronteiras_das_faixas(tabela, rbt12, faixa):
    assert identificar_faixa(D(rbt12), tabela)["numero"] == faixa


def test_primeira_faixa_aliquota_efetiva_igual_a_nominal():
    # Na 1ª faixa não há dedução, então a efetiva é igual à nominal (4,50%)
    r = calcular_simples(meses_com_total("100000.00"))
    assert r.faixa == 1
    assert r.aliquota_efetiva == D("0.045")


def test_ultima_faixa_no_limite():
    r = calcular_simples(meses_com_total("4800000.00"))
    assert r.faixa == 6
    assert r.aliquotas_tributos["ISS"] == 0          # 6ª faixa não tem ISS na tabela


# ---------- 3) Casos extremos ----------

def test_rbt12_zero_nao_quebra():
    r = calcular_simples([0] * 12)
    assert r.rbt12 == 0
    assert r.faixa == 1
    assert r.aliquota_efetiva == 0
    assert all(valor == 0 for valor in r.aliquotas_tributos.values())
    assert r.aviso != ""


def test_meses_vazios_contam_como_zero():
    r = calcular_simples([None, "", "1000.00"] + [0] * 9)
    assert r.rbt12 == D("1000.00")


def test_acima_do_limite():
    with pytest.raises(ForaDoLimite):
        calcular_simples(meses_com_total("4800000.01"))


def test_valor_negativo():
    with pytest.raises(ErroCalculo):
        calcular_simples([-1] + [0] * 11)


def test_quantidade_de_meses_errada():
    with pytest.raises(ErroCalculo):
        somar_rbt12([1] * 11)


@pytest.mark.parametrize("lixo", ["abc", "12a", "NaN", "Infinity"])
def test_valor_invalido(lixo):
    with pytest.raises(ErroCalculo):
        somar_rbt12([lixo] + [0] * 11)


# ---------- 4) Conversão e formatação ----------

@pytest.mark.parametrize("texto, esperado", [
    ("121.489,25", D("121489.25")),
    ("1.065.748,07", D("1065748.07")),
    ("0,01", D("0.01")),
    ("", D("0")),
    (None, D("0")),
    ("R$ 1.234,56", D("1234.56")),
])
def test_converter_valor_br(texto, esperado):
    assert converter_valor_br(texto) == esperado


def test_converter_valor_br_invalido():
    with pytest.raises(ErroCalculo):
        converter_valor_br("abc")


def test_formatar_brl():
    assert formatar_brl(D("1065748.07")) == "1.065.748,07"
    assert formatar_brl(D("0.5")) == "0,50"


# ---------- 5) Arquivo de configuração ----------

def test_tabela_tem_6_faixas_e_reparticao_100(tabela):
    assert len(tabela["faixas"]) == 6
    for faixa in tabela["faixas"]:
        assert sum(faixa["reparticao"].values()) == 1


def _json_com_alteracao(tmp_path, alterar):
    dados = json.loads(open("config/anexo_iv.json", encoding="utf-8").read())
    alterar(dados)
    caminho = tmp_path / "ruim.json"
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    return caminho


def test_config_com_reparticao_errada(tmp_path):
    caminho = _json_com_alteracao(tmp_path, lambda d: d["faixas"][3]["reparticao"].update({"ISS": "41.00"}))
    with pytest.raises(ValueError, match="somar 100%"):
        carregar_tabela(caminho)


def test_config_com_lacuna_entre_faixas(tmp_path):
    caminho = _json_com_alteracao(tmp_path, lambda d: d["faixas"][2].update({"limite_superior": "700000.00"}))
    with pytest.raises(ValueError, match="1 centavo"):
        carregar_tabela(caminho)


def test_config_arquivo_inexistente(tmp_path):
    with pytest.raises(ValueError, match="não encontrado"):
        carregar_tabela(tmp_path / "nao_existe.json")