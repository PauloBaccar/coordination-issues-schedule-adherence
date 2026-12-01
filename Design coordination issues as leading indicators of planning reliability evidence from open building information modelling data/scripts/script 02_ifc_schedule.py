#!/usr/bin/env python3
"""
 
Le as datas planejadas de cada tarefa (IfcTask) nas versoes do cronograma
(semanas 26, 27, 28, 29, 30 e 37) e grava schedule_versions.csv com uma linha
por tarefa e versao:
 
    version_week, TaskID, TaskName, planned_start, planned_finish
 
COMO USAR: rode o script (F5 no Spyder); uma janela abre para voce escolher a pasta
"As Planned models". O schedule_versions.csv e gravado nessa mesma pasta.
Pre-requisito: pip install ifcopenshell
"""
import csv
import re
from datetime import datetime, timezone
from pathlib import Path
 
import ifcopenshell
 
# ==========================================================================
# CONFIGURACAO - edite aqui
# ==========================================================================
# Pasta onde a janela de selecao abre (so um ponto de partida; voce escolhe a pasta na janela)
START_DIR = Path(r"D:\Documents")
 
WEEKS = [26, 27, 28, 29, 30, 37]
 
# Padrao do nome: "Week 26 26 june IFC Schependomlaan incl planningsdata.ifc"
# A semana e o PRIMEIRO numero depois de "Week" (o segundo numero e o dia do mes).
FILENAME_PATTERN = re.compile(r"^week\s+(\d{1,2})\b.*planningsdata\.ifc$", re.IGNORECASE)
# ==========================================================================
 
 
# --------------------------------------------------------------------------
# Utilitarios
# --------------------------------------------------------------------------
 
def pick_folder(title, initial_dir):
    """Abre uma janela para escolher a pasta (se nao der, pede o caminho no console)."""
    chosen = ""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)          # evita a janela abrir escondida atras do Spyder
        start = initial_dir if initial_dir.is_dir() else Path.home()
        chosen = filedialog.askdirectory(title=title, initialdir=str(start), mustexist=True)
        root.destroy()
    except Exception:
        chosen = input(f"{title}\nCole o caminho da pasta: ").strip().strip('"')
    if not chosen:
        raise SystemExit("Nenhuma pasta selecionada.")
    return Path(chosen)
 
def attr(entity, name, default=None):
    """Le um atributo IFC sem quebrar se ele nao existir neste schema."""
    try:
        value = getattr(entity, name)
    except (AttributeError, RuntimeError):
        return default
    return default if value is None else value
 
 
def to_iso(value):
    """
    Converte qualquer representacao de data IFC em 'YYYY-MM-DD':
      - IFC2x3: IfcCalendarDate, IfcDateAndTime (entidades)
      - IFC4:   IfcDateTime como texto ISO ('2015-06-22T08:00:00')
      - IfcTimeStamp (segundos desde 1970)
    Retorna '' se nao houver data.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()[:10]
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).date().isoformat()
    if hasattr(value, "is_a"):
        if value.is_a("IfcCalendarDate"):
            return (f"{int(value.YearComponent):04d}-"
                    f"{int(value.MonthComponent):02d}-"
                    f"{int(value.DayComponent):02d}")
        if value.is_a("IfcDateAndTime"):
            return to_iso(value.DateComponent)
        if value.is_a("IfcLocalTime"):
            return ""                       # so hora, sem data
        wrapped = attr(value, "wrappedValue")
        if wrapped is not None:
            return to_iso(wrapped)
    return ""
 
 
def find_version_files(in_dir):
    """Acha, na pasta, os IFC 'Week NN ... planningsdata.ifc' das semanas desejadas."""
    if not in_dir.is_dir():
        raise SystemExit(f"Pasta nao encontrada: {in_dir}")
    found = {}
    for p in sorted(in_dir.iterdir()):
        m = FILENAME_PATTERN.match(p.name)
        if not m:
            continue                         # outros arquivos da pasta: ignorados
        week = int(m.group(1))
        if week not in WEEKS:
            continue
        if week in found:
            print(f"AVISO: semana {week} em mais de um arquivo "
                  f"({found[week].name} e {p.name}); usando o primeiro.")
            continue
        found[week] = p
    return found
 
 
# --------------------------------------------------------------------------
# Leitura do cronograma
# --------------------------------------------------------------------------
def time_controls(model):
    """
    {id da tarefa: [IfcScheduleTimeControl]}, vindo de IfcRelAssignsTasks (IFC2x3):
    RelatedObjects = tarefas, TimeForTask = IfcScheduleTimeControl.
    """
    result = {}
    for rel in model.by_type("IfcRelAssignsTasks"):
        stc = attr(rel, "TimeForTask")
        if stc is None:
            continue
        for obj in attr(rel, "RelatedObjects", ()) or ():
            if obj.is_a("IfcTask"):
                result.setdefault(obj.id(), []).append(stc)
    return result
 
 
def planned_dates(task, controls):
    """(planned_start, planned_finish) de uma tarefa."""
    # IFC2x3: IfcScheduleTimeControl.ScheduleStart / ScheduleFinish
    for stc in controls.get(task.id(), []):
        start = to_iso(attr(stc, "ScheduleStart"))
        finish = to_iso(attr(stc, "ScheduleFinish"))
        if start or finish:
            return start, finish
    # IFC4: IfcTask.TaskTime (IfcTaskTime)
    task_time = attr(task, "TaskTime")
    if task_time is not None:
        return (to_iso(attr(task_time, "ScheduleStart")),
                to_iso(attr(task_time, "ScheduleFinish")))
    return "", ""
 
 
def read_version(week, path):
    model = ifcopenshell.open(str(path))
    controls = time_controls(model)
    rows = []
    for task in model.by_type("IfcTask"):
        start, finish = planned_dates(task, controls)
        rows.append({
            "version_week": week,
            # IFC2x3 usa TaskId; IFC4 usa Identification
            "TaskID": attr(task, "TaskId") or attr(task, "Identification") or task.GlobalId,
            "TaskName": attr(task, "Name", ""),
            "planned_start": start,
            "planned_finish": finish,
        })
    return rows
 
 
# --------------------------------------------------------------------------
def main():
    in_dir = pick_folder('Escolha a pasta "As Planned models" (com os IFC)', START_DIR)
    out_dir = in_dir                     # o CSV e gravado na mesma pasta
    print(f"Pasta escolhida: {in_dir}\n")
 
    files = find_version_files(in_dir)
    missing = [w for w in WEEKS if w not in files]
    if missing:
        print(f"AVISO: sem arquivo para a(s) semana(s): {missing}")
    if not files:
        raise SystemExit(f"Nenhum IFC 'Week NN ... planningsdata.ifc' em {in_dir}")
 
    all_rows = []
    for week in WEEKS:                       # laco sobre as versoes
        if week not in files:
            continue
        print(f"Lendo semana {week}: {files[week].name} ...")
        rows = read_version(week, files[week])
        no_dates = sum(1 for r in rows if not r["planned_start"] or not r["planned_finish"])
        print(f"  {len(rows)} tarefas" + (f", {no_dates} sem data completa" if no_dates else ""))
        all_rows.extend(rows)
 
    fields = ["version_week", "TaskID", "TaskName", "planned_start", "planned_finish"]
    out = out_dir / "schedule_versions.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(all_rows)
    print(f"\n{out}: {len(all_rows)} linhas")
 
 
if __name__ == "__main__":
    main()