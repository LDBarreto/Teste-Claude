# main.py - TESTE DA GRADE COM FORMATAÇÃO EM CENTAVOS (v2)
import tkinter as tk
from tksheet import Sheet

MESES = ["Dezembro", "Janeiro", "Fevereiro", "Março", "Abril", "Maio",
         "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro"]

DIGITOS = "0123456789"
MAX_DIGITOS = 12          # limite de dígitos (R$ 9.999.999.999,99)


def so_digitos(texto):
    """Devolve apenas os caracteres de 0 a 9 do texto."""
    return "".join(c for c in str(texto) if c in DIGITOS)


def formatar_centavos(texto):
    """'1' -> '0,01' | '123' -> '1,23' | '121489' -> '1.214,89'"""
    d = so_digitos(texto)
    if not d:
        return ""                                    # célula vazia
    d = str(int(d))[:MAX_DIGITOS]                    # tira zeros à esquerda e limita
    reais, centavos = divmod(int(d), 100)
    return f"{reais:,}".replace(",", ".") + f",{centavos:02d}"


def tecla_permitida(char, texto_atual, tem_selecao=False):
    """Decide se uma tecla pode ser digitada na célula."""
    if not char or not char.isprintable():
        return True                                  # teclas de controle (Backspace, setas, Ctrl+V...)
    if char not in DIGITOS:
        return False                                 # letras, símbolos e espaço: bloqueados
    if tem_selecao:
        return True                                  # vai substituir o texto selecionado
    d = so_digitos(texto_atual)
    valor = int(d) if d else 0
    if char == "0" and d and valor == 0:
        return False                                 # já é 0,00: mais zeros não são aceitos
    if valor > 0 and len(str(valor)) >= MAX_DIGITOS:
        return False                                 # chegou ao limite de dígitos
    return True


def ao_pressionar(event):
    """Roda ANTES da tecla aparecer. Devolver 'break' cancela a tecla."""
    campo = event.widget
    try:
        texto = campo.get("1.0", "end-1c")
        selecao = bool(campo.tag_ranges("sel"))
    except tk.TclError:
        return None
    if not tecla_permitida(event.char, texto, selecao):
        return "break"
    return None


def ao_digitar(event):
    """Roda depois da tecla: reformata o texto (também cobre Ctrl+V dentro da célula)."""
    campo = event.widget
    try:
        atual = campo.get("1.0", "end-1c")
        novo = formatar_centavos(atual)
        if novo != atual:
            campo.delete("1.0", "end")
            campo.insert("1.0", novo)
            campo.mark_set("insert", "end-1c")       # cursor sempre no final
    except tk.TclError:
        pass


def ao_iniciar_edicao(event):
    """Roda quando a célula está selecionada e você digita sem abrir o editor.
    Devolver None impede o editor de abrir."""
    tecla = event.key
    if len(tecla) == 1 and tecla not in DIGITOS:
        return None                                  # letra ou símbolo: nem abre a edição
    return event.value


def validar_edicao(event):
    """Garantia extra ao confirmar (Enter) ou colar (Ctrl+V)."""
    return formatar_centavos(event.value)


janela = tk.Tk()
janela.title("Teste - Calculadora Simples Nacional")
janela.geometry("420x440")

grade = Sheet(
    janela,
    headers=["Mês", "Valores (R$)"],
    data=[[mes, ""] for mes in MESES],
)
grade.enable_bindings()
grade.readonly_columns([0])                          # meses não podem ser editados
grade.align_columns(1, align="e")                    # valores alinhados à direita
grade.bind_key_text_editor("<KeyPress>", ao_pressionar)
grade.bind_key_text_editor("<KeyRelease>", ao_digitar)
grade.extra_bindings("begin_edit_cell", ao_iniciar_edicao)
grade.edit_validation(validar_edicao)
grade.pack(fill="both", expand=True)

janela.mainloop()