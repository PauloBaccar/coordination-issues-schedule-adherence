#!/usr/bin/env python3
"""

"""
import csv
import sys
from pathlib import Path
from tkinter import Tk, filedialog, messagebox

# Colunas lidas do arquivo original (nome normalizado: minúsculo, sem espaços/hífens)
ORIGEM = ["taskid", "taskname", "nlsfb"]
SAIDA = ["TaskID", "TaskName", "Nl-sfb", "subcontractor", "justification"]


def normalizar(nome):
    return (nome or "").strip().lower().replace("-", "").replace("_", "").replace(" ", "")


def detectar_delimitador(caminho, encoding):
    with open(caminho, newline="", encoding=encoding) as f:
        amostra = f.read(4096)
    try:
        return csv.Sniffer().sniff(amostra, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def converter(entrada, saida):
    encoding = "utf-8-sig"  # remove o BOM, se existir
    delimitador = detectar_delimitador(entrada, encoding)

    with open(entrada, newline="", encoding=encoding) as f_in:
        leitor = csv.DictReader(f_in, delimiter=delimitador)
        mapa = {normalizar(c): c for c in (leitor.fieldnames or [])}

        faltando = [c for c in ORIGEM if c not in mapa]
        if faltando:
            raise ValueError("Colunas não encontradas no arquivo: " + ", ".join(faltando))

        # Agrupa por (TaskID, TaskName), mantendo a ordem da primeira aparição.
        # Para cada grupo, guarda os valores de Nl-sfb sem repetir.
        grupos = {}
        lidas = 0
        for linha in leitor:
            lidas += 1
            task_id = linha[mapa["taskid"]].strip()
            task_name = linha[mapa["taskname"]].strip()
            nlsfb = linha[mapa["nlsfb"]].strip()
            valores = grupos.setdefault((task_id, task_name), [])
            if nlsfb and nlsfb not in valores:
                valores.append(nlsfb)

    # Separador dos valores dentro da célula (diferente do delimitador do CSV)
    separador = ", " if delimitador == ";" else "; "

    with open(saida, "w", newline="", encoding="utf-8") as f_out:
        escritor = csv.writer(f_out, delimiter=delimitador)
        escritor.writerow(SAIDA)
        for (task_id, task_name), valores in grupos.items():
            escritor.writerow([task_id, task_name, separador.join(valores), "", ""])

    total = len(grupos)
    return total, lidas - total


def main():
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    # 1) Escolher o arquivo original
    if len(sys.argv) > 1:
        entrada = sys.argv[1]
    else:
        entrada = filedialog.askopenfilename(
            title="Escolha o arquivo CSV original",
            filetypes=[("Arquivos CSV", "*.csv"), ("Todos os arquivos", "*.*")],
        )
    if not entrada:
        return  # cancelado

    # 2) O arquivo final sempre se chama crosswalk.csv, na mesma pasta do original
    entrada = Path(entrada)
    saida = entrada.parent / "crosswalk.csv"

    # 3) Converter
    try:
        total, repetidas = converter(entrada, saida)
        messagebox.showinfo(
            "Concluído",
            f"{total} linhas gravadas ({repetidas} linhas agrupadas) em:\n{saida}",
        )
    except Exception as e:
        messagebox.showerror("Erro", str(e))


if __name__ == "__main__":
    main()