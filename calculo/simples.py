# calculo/simples.py
# Lógica de cálculo do Simples Nacional (sem interface). Tudo em Decimal.
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from config.carregador import carregar_tabela

ZERO = Decimal("0")


class ErroCalculo(ValueError):
    """Erro de cálculo com mensagem pronta para mostrar ao usuário."""


class ForaDoLimite(ErroCalculo):
    """RBT12 acima do limite da última faixa do anexo."""


@dataclass(frozen=True)
class ResultadoSimples:
    """Resultado completo do cálculo. Alíquotas são frações (0.14 = 14%)."""
    rbt12: Decimal
    faixa: int
    aliquota_nominal: Decimal
    valor_deduzir: Decimal
    valor_apos_deducao: Decimal          # RBT12 x nominal - deduzir
    aliquota_efetiva: Decimal
    aliquotas_tributos: dict             # {"IRPJ": Decimal, ...}
    aviso: str = ""


def arredondar(valor, casas=2):
    """Arredonda para exibição (meio para cima): arredondar(Decimal('0.123456'), 4) -> 0.1235"""
    return Decimal(valor).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def formatar_brl(valor):
    """Decimal('1065748.07') -> '1.065.748,07' (padrão brasileiro)."""
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def converter_valor_br(texto):
    """Converte o texto da grade ('121.489,25') em Decimal('121489.25'). Vazio vira 0."""
    limpo = str(texto or "").replace("R$", "").replace(" ", "").strip()
    if not limpo:
        return ZERO
    return _para_decimal(limpo.replace(".", "").replace(",", "."), texto)


def _para_decimal(valor, original=None):
    """Converte número/texto (com ponto decimal) em Decimal. Vazio ou None vira 0."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return ZERO
    try:
        numero = Decimal(str(valor).strip())
    except InvalidOperation:
        raise ErroCalculo(f"Valor inválido: {original if original is not None else valor!r}")
    if not numero.is_finite():
        raise ErroCalculo(f"Valor inválido: {original if original is not None else valor!r}")
    return numero


def somar_rbt12(valores_mensais):
    """Soma o faturamento dos 12 meses (Decimal, int ou texto com ponto decimal)."""
    valores = list(valores_mensais)
    if len(valores) != 12:
        raise ErroCalculo(f"São necessários 12 meses de faturamento (recebi {len(valores)}).")
    total = ZERO
    for valor in valores:
        numero = _para_decimal(valor)
        if numero < 0:
            raise ErroCalculo("O faturamento de um mês não pode ser negativo.")
        total += numero
    return total


def identificar_faixa(rbt12, tabela):
    """Devolve a faixa (dicionário) em que o RBT12 se encaixa."""
    if rbt12 < 0:
        raise ErroCalculo("O RBT12 não pode ser negativo.")
    limite = tabela["faixas"][-1]["limite_superior"]
    if rbt12 > limite:
        raise ForaDoLimite(f"RBT12 acima de R$ {formatar_brl(limite)}: ultrapassa o limite do Simples Nacional.")
    for faixa in tabela["faixas"]:
        if rbt12 <= faixa["limite_superior"]:
            return faixa


def calcular_valor_apos_deducao(rbt12, faixa):
    """RBT12 x alíquota nominal - valor a deduzir."""
    return rbt12 * faixa["aliquota_nominal"] - faixa["valor_deduzir"]


def calcular_aliquota_efetiva(rbt12, faixa):
    """(RBT12 x nominal - deduzir) / RBT12. Com RBT12 = 0 devolve 0 (nada a calcular)."""
    if rbt12 == 0:
        return ZERO
    return calcular_valor_apos_deducao(rbt12, faixa) / rbt12


def calcular_tributos(aliquota_efetiva, faixa):
    """Alíquota de cada tributo = alíquota efetiva x percentual de repartição da faixa."""
    return {nome: aliquota_efetiva * parte for nome, parte in faixa["reparticao"].items()}


def calcular_simples(valores_mensais, tabela=None):
    """Faz o cálculo completo a partir dos 12 valores mensais."""
    tabela = tabela or carregar_tabela()
    rbt12 = somar_rbt12(valores_mensais)
    faixa = identificar_faixa(rbt12, tabela)
    efetiva = calcular_aliquota_efetiva(rbt12, faixa)
    return ResultadoSimples(
        rbt12=rbt12,
        faixa=faixa["numero"],
        aliquota_nominal=faixa["aliquota_nominal"],
        valor_deduzir=faixa["valor_deduzir"],
        valor_apos_deducao=calcular_valor_apos_deducao(rbt12, faixa),
        aliquota_efetiva=efetiva,
        aliquotas_tributos=calcular_tributos(efetiva, faixa),
        aviso="Informe o faturamento dos meses." if rbt12 == 0 else "",
    )


if __name__ == "__main__":
    # Teste rápido com o caso das suas imagens: python -m calculo.simples
    meses = ["121.489,25", "41.400,00", "34.767,90", "81.900,00", "49.518,52", "82.974,64",
             "108.477,94", "92.057,35", "78.586,06", "121.434,70", "91.467,85", "161.673,86"]
    r = calcular_simples([converter_valor_br(m) for m in meses])
    print(f"RBT12 ................ R$ {formatar_brl(r.rbt12)}")
    print(f"Faixa ................ {r.faixa}ª (nominal {r.aliquota_nominal * 100:.2f}%, deduzir R$ {formatar_brl(r.valor_deduzir)})")
    print(f"RBT12 x nominal - ded. R$ {formatar_brl(arredondar(r.valor_apos_deducao))}")
    print(f"Alíquota efetiva ..... {r.aliquota_efetiva:.10f}  ({arredondar(r.aliquota_efetiva * 100, 4)}%)")
    for nome, aliquota in r.aliquotas_tributos.items():
        print(f"  {nome:<10} {arredondar(aliquota * 100, 4)}%")
    print(f"Soma dos tributos .... {arredondar(sum(r.aliquotas_tributos.values()) * 100, 4)}%")