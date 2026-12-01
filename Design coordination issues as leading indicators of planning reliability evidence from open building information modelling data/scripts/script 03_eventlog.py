#!/usr/bin/env python3
"""

Entrada : "Schependomlaan eventlog as planned data incl as built data.csv"
          (NAO use o arquivo com atores: segundo o README, os atores sao ficticios).
Saida   : tasks_adherence.csv (gravado na mesma pasta do arquivo escolhido)

Uso: rode o script; uma janela abre para voce escolher o arquivo CSV de entrada.
"""
import csv
from pathlib import Path

import pandas as pd

# ==========================================================================
# CONFIGURACAO
# ==========================================================================
# Pasta onde a janela de selecao abre (so um ponto de partida)
START_DIR = Path(r"D:\Documents")

# Nomes das colunas no CSV
COL_TASK_ID = "TaskID"
COL_TASK_NAME = "TaskName"                 # opcional: se nao existir, e ignorada
COL_START = "TaskStart"
COL_FINISH = "TaskFinish"
COL_STATUS = "Element on time or not"
LATE_VALUE = "Too late"                    # valor de COL_STATUS que conta como atraso


# --------------------------------------------------------------------------
# EQUACOES 3 e 4
# --------------------------------------------------------------------------
def eq3_late(n_late, n_obs):
    """Equacao 3 (LATE): n_late / n_obs."""
    return n_late / n_obs


def eq4_adh(n_late, n_obs):
    """Equacao 4 (ADH): 1 se n_late = 0 (nenhum registro atrasado); 0 nos demais casos."""
    return (n_late == 0).astype(int)
# --------------------------------------------------------------------------


def pick_file(title, initial_dir):
    """Abre uma janela para escolher o arquivo (se nao der, pede o caminho no console)."""
    chosen = ""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)          # evita a janela abrir escondida atras do Spyder
        start = initial_dir if initial_dir.is_dir() else Path.home()
        chosen = filedialog.askopenfilename(
            title=title, initialdir=str(start),
            filetypes=[("Arquivos CSV", "*.csv"), ("Todos os arquivos", "*.*")])
        root.destroy()
    except Exception:
        chosen = input(f"{title}\nCole o caminho do arquivo: ").strip().strip('"')
    if not chosen:
        raise SystemExit("Nenhum arquivo selecionado.")
    return Path(chosen)


def read_csv_auto(path):
    """Le o CSV detectando automaticamente a codificacao e o separador."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            with open(path, encoding=enc, newline="") as f:
                sample = f.read(20000)
            sep = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
            return pd.read_csv(path, sep=sep, encoding=enc, low_memory=False)
        except (UnicodeDecodeError, csv.Error):
            continue
    raise SystemExit("Nao consegui ler o CSV (codificacao ou separador desconhecidos).")


def main():
    """Retorna (df por registro, resultado por tarefa)."""
    path = pick_file("Escolha o CSV 'eventlog as planned data incl as built data'", START_DIR)
    if "actor" in path.name.lower():
        raise SystemExit("Este arquivo parece ser o que contem atores (ficticios segundo o README). "
                         "Escolha o arquivo sem atores.")
    print(f"Arquivo escolhido: {path}\n")

    df = read_csv_auto(path)
    df.columns = [c.strip() for c in df.columns]
    needed = [COL_TASK_ID, COL_START, COL_FINISH, COL_STATUS]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise SystemExit(f"Colunas nao encontradas: {missing}\nColunas do arquivo: {list(df.columns)}\n"
                         "Ajuste os nomes em CONFIGURACAO no topo do script.")
    print(f"{len(df)} registros, {df[COL_TASK_ID].nunique()} tarefas")

    # Passo 1: datas (dia primeiro)
    for col in (COL_START, COL_FINISH):
        df[col] = pd.to_datetime(df[col], dayfirst=True, errors="coerce")
        n_bad = int(df[col].isna().sum())
        if n_bad:
            print(f"AVISO: {n_bad} valores de {col} vazios ou nao convertidos.")

    # Passo 2: observed = status nao vazio
    status = df[COL_STATUS].astype("string").str.strip()
    df["observed"] = status.notna() & (status != "")
    df["is_late"] = df["observed"] & (status.str.casefold() == LATE_VALUE.casefold())

    # Passo 3: contagens por tarefa
    counts = df.groupby(COL_TASK_ID).agg(n_obs=("observed", "sum"), n_late=("is_late", "sum"))
    counts["n_obs"] = counts["n_obs"].astype(int)
    counts["n_late"] = counts["n_late"].astype(int)
    counts["observed"] = counts["n_obs"]                  # no. de registros com "Element on time or not" preenchido
    counts["LATE"] = float("nan")
    counts["ADH"] = float("nan")
    ok = counts["n_obs"] > 0                              # n_obs = 0 fica fora da aderencia (LATE/ADH vazios)
    counts.loc[ok, "LATE"] = eq3_late(counts.loc[ok, "n_late"], counts.loc[ok, "n_obs"])
    counts.loc[ok, "ADH"] = eq4_adh(counts.loc[ok, "n_late"], counts.loc[ok, "n_obs"])

    # Passo 4: datas planejadas e semana ISO do termino
    agg = {"planned_start": (COL_START, "first"), "planned_finish": (COL_FINISH, "first")}
    if COL_TASK_NAME in df.columns:
        agg["TaskName"] = (COL_TASK_NAME, "first")
    info = df.groupby(COL_TASK_ID).agg(**agg)
    varying = df.groupby(COL_TASK_ID)[[COL_START, COL_FINISH]].nunique(dropna=True).gt(1).any(axis=1).sum()
    if varying:
        print(f"AVISO: {varying} tarefa(s) com mais de uma data planejada; usada a primeira.")
    info["finish_iso_week"] = info["planned_finish"].dt.isocalendar().week
    for col in ("planned_start", "planned_finish"):
        info[col] = info[col].dt.strftime("%Y-%m-%d")

    result = info.join(counts).reset_index().rename(columns={COL_TASK_ID: "TaskID"})
    order = ["TaskID"] + (["TaskName"] if "TaskName" in result.columns else []) + [
        "planned_start", "planned_finish", "finish_iso_week",
        "observed", "n_obs", "n_late", "LATE", "ADH"]
    result = result[order]

    out = path.parent / "tasks_adherence.csv"
    result.to_csv(out, index=False, encoding="utf-8-sig")
    n_ok = int(result["ADH"].notna().sum())
    print(f"\n{out}: {len(result)} tarefas ({n_ok} na analise de aderencia, "
          f"{len(result) - n_ok} com n_obs = 0)")
    return df, result


if __name__ == "__main__":
    # df (com as colunas observed e is_late) e result ficam disponiveis no Variable Explorer do Spyder
    df, result = main()