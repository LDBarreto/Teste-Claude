# config/carregador.py
# Lê o arquivo JSON do anexo, converte tudo para Decimal e confere se os dados fazem sentido.
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

PASTA_CONFIG = Path(__file__).parent
ARQUIVO_PADRAO = PASTA_CONFIG / "anexo_iv.json"
CEM = Decimal("100")
UM_CENTAVO = Decimal("0.01")


def _dec(valor):
    """Converte texto do JSON em Decimal (nunca float, para não ter erro de arredondamento)."""
    return Decimal(str(valor))


def carregar_tabela(caminho=ARQUIVO_PADRAO):
    """Devolve a tabela do anexo pronta para o cálculo.
    Percentuais viram frações: '14.00' -> Decimal('0.14')."""
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            bruto = json.load(arquivo)

        tributos = list(bruto["tributos"])
        faixas = []
        for item in bruto["faixas"]:
            faixas.append({
                "numero": int(item["faixa"]),
                "limite_inferior": _dec(item["limite_inferior"]),
                "limite_superior": _dec(item["limite_superior"]),
                "aliquota_nominal": _dec(item["aliquota_nominal"]) / CEM,
                "valor_deduzir": _dec(item["valor_deduzir"]),
                "reparticao": {nome: _dec(item["reparticao"][nome]) / CEM for nome in tributos},
            })

        tabela = {
            "anexo": bruto["anexo"],
            "ano": bruto["ano"],
            "fonte": bruto.get("fonte", ""),
            "tributos": tributos,
            "faixas": faixas,
        }
    except FileNotFoundError:
        raise ValueError(f"Arquivo de configuração não encontrado: {caminho}")
    except json.JSONDecodeError as erro:
        raise ValueError(f"O JSON está com erro de escrita (linha {erro.lineno}): {erro.msg}")
    except KeyError as erro:
        raise ValueError(f"Está faltando o campo {erro} no arquivo de configuração.")
    except InvalidOperation:
        raise ValueError("Há um número inválido no arquivo de configuração.")

    _validar(tabela)
    return tabela


def _validar(tabela):
    """Confere os dados e avisa com mensagem clara se algo estiver errado."""
    faixas = tabela["faixas"]
    if not faixas:
        raise ValueError("A tabela não tem nenhuma faixa.")

    if faixas[0]["limite_inferior"] != 0:
        raise ValueError("A 1ª faixa deve começar em 0,00.")

    anterior = None
    for faixa in faixas:
        n = faixa["numero"]
        if faixa["limite_superior"] <= faixa["limite_inferior"]:
            raise ValueError(f"Faixa {n}: o limite superior deve ser maior que o inferior.")
        if not (0 < faixa["aliquota_nominal"] <= 1):
            raise ValueError(f"Faixa {n}: alíquota nominal fora do intervalo esperado.")
        if sum(faixa["reparticao"].values()) != 1:
            raise ValueError(f"Faixa {n}: a repartição dos tributos deve somar 100%.")
        if anterior is not None and faixa["limite_inferior"] != anterior["limite_superior"] + UM_CENTAVO:
            raise ValueError(f"Faixa {n}: deve começar 1 centavo depois do fim da faixa anterior.")
        anterior = faixa


if __name__ == "__main__":
    # Teste rápido: python -m config.carregador
    tabela = carregar_tabela()
    print(f"Anexo {tabela['anexo']} - {tabela['ano']} ({tabela['fonte']})")
    print("Tributos:", ", ".join(tabela["tributos"]))
    for f in tabela["faixas"]:
        print(f"{f['numero']}ª faixa: {f['limite_inferior']} a {f['limite_superior']} | "
              f"nominal {f['aliquota_nominal'] * 100:.2f}% | deduzir {f['valor_deduzir']}")
    print("Tabela carregada e validada com sucesso.")