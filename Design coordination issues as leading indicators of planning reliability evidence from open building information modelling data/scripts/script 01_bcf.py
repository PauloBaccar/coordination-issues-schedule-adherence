#!/usr/bin/env python3
"""
Extrai issues de arquivos .bcfzip (pasta Checks/BCF) e gera:
  - issues_raw.csv : uma linha por TOPICO (esperado: 93 linhas)
  - issues.csv     : issues deduplicadas por subempreiteiro (esperado: 84 linhas)

Uso: rode o script; uma janela abre para voce escolher a pasta "BCF"
(com os .bcfzip). Os CSVs sao gravados nessa mesma pasta.
"""
import csv
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

# Pasta onde a janela de selecao abre (so um ponto de partida; voce escolhe a pasta na janela)
START_DIR = Path(r"D:\Documents")

EXPECTED_RAW = 93
EXPECTED_ISSUES = 84
FILE_PREFIX = "Controle"   # palavra inicial dos arquivos, ignorada ao achar o subempreiteiro
SEP = " || "               # separador quando um topico tem mais de um comentario
EXCEL_CELL_LIMIT = 32000   # Excel aceita 32.767 caracteres por celula; o excesso vira linhas extras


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

def local(tag):
    """Remove namespace de uma tag XML: '{ns}Topic' -> 'Topic'."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else tag


def child(elem, name):
    for c in elem:
        if local(c.tag) == name:
            return c
    return None


def child_text(elem, name):
    c = child(elem, name)
    return (c.text or "").strip() if c is not None else ""


def clean_ws(text):
    """Troca quebras de linha e espacos repetidos por um unico espaco."""
    return re.sub(r"\s+", " ", text or "").strip()


def parse_filename(path):
    """
    'Controle_Linden_11-05-2015.bcfzip'     -> ('Linden', '2015-05-11')
    'Controle Geelen V3+Dak 20-03-2015...'  -> ('Geelen', '2015-03-20')
    Subempreiteiro = primeira palavra depois de 'Controle' (versoes como V1/V2
    e sufixos como Dak/BG sao ignorados). Data aceita: DD-MM-YYYY ou YYYY-MM-DD.
    """
    stem = path.stem
    m = re.search(r"(?<!\d)(\d{2})[-_.](\d{2})[-_.](\d{4})(?!\d)", stem)
    if m:
        d, mo, y = m.groups()
    else:
        m = re.search(r"(?<!\d)(\d{4})[-_.]?(\d{2})[-_.]?(\d{2})(?!\d)", stem)
        if not m:
            return stem, ""
        y, mo, d = m.groups()
    check_date = f"{y}-{mo}-{d}"

    tokens = [t for t in re.split(r"[\s_+]+", stem[: m.start()]) if t]
    if tokens and tokens[0].lower() == FILE_PREFIX.lower():
        tokens = tokens[1:]
    return (tokens[0] if tokens else stem), check_date


def to_date(value):
    """Converte data ISO (com ou sem hora/fuso/fracao) para 'YYYY-MM-DD'."""
    value = (value or "").strip()
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return value[:10]


def strip_numbering(text):
    """Remove numeracao inicial tipo '#01', '#02 -', '#6De...' e normaliza espacos."""
    return clean_ws(re.sub(r"^\s*#\s*\d+\s*[:.\-)]*\s*", "", text or ""))


# --------------------------------------------------------------------------
# Leitura dos BCF
# --------------------------------------------------------------------------
def read_markup(xml_bytes):
    """Retorna (guid, title, [(texto, data, status), ...], viewpoints)."""
    root = ET.fromstring(xml_bytes)

    topic = next((e for e in root.iter() if local(e.tag) == "Topic"), None)
    guid = title = topic_status = ""
    if topic is not None:
        guid = topic.get("Guid", "")
        title = child_text(topic, "Title")
        topic_status = topic.get("TopicStatus") or child_text(topic, "Status")

    # Comentario "externo" = elemento Comment que possui filho Date
    # (o Comment interno, que guarda o texto, nao tem filhos)
    comments = []
    for e in root.iter():
        if local(e.tag) == "Comment" and child(e, "Date") is not None:
            comments.append((
                clean_ws(child_text(e, "Comment")),
                to_date(child_text(e, "Date")),
                child_text(e, "Status") or topic_status,
            ))

    viewpoints = []
    for e in root.iter():
        if local(e.tag) == "Viewpoints":
            vp = child_text(e, "Viewpoint")
            if vp:
                viewpoints.append(vp)
    return guid, title, comments, viewpoints


def read_components(xml_bytes):
    """Lista de IfcGuid dos elementos Component (sem repeticao, mantendo ordem)."""
    root = ET.fromstring(xml_bytes)
    guids = [e.get("IfcGuid") for e in root.iter()
             if local(e.tag) == "Component" and e.get("IfcGuid")]
    return list(OrderedDict.fromkeys(guids))


def process_bcf(path):
    """Uma linha por topico; comentarios do mesmo topico sao juntados com SEP."""
    subcontractor, check_date = parse_filename(path)
    rows = []

    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        for markup_name in sorted(n for n in names if n.lower().endswith("markup.bcf")):
            folder = markup_name[: -len("markup.bcf")]
            guid, title, comments, vps = read_markup(zf.read(markup_name))
            guid = guid or folder.strip("/")

            candidates = [folder + "viewpoint.bcfv"] + [folder + v for v in vps]
            candidates += [n for n in names if n.startswith(folder) and n.lower().endswith(".bcfv")]
            vp_name = next((c for c in candidates if c in names), None)
            components = read_components(zf.read(vp_name)) if vp_name else []

            rows.append({
                "topic_guid": guid,
                "title": title,
                "comment": SEP.join(c[0] for c in comments),
                "comment_date": SEP.join(c[1] for c in comments),
                "status": comments[-1][2] if comments else "",   # status do ultimo comentario
                "component_guids": ";".join(components),
                "subcontractor": subcontractor,
                "check_date": check_date,
                "source_file": path.name,
                # campos internos (nao vao para o CSV)
                "_first_comment": comments[0][0] if comments else "",
                "_dates": [c[1] for c in comments if c[1]],
            })
    return rows


# --------------------------------------------------------------------------
# Deduplicacao
# --------------------------------------------------------------------------
def deduplicate(raw_rows):
    groups = OrderedDict()
    for r in raw_rows:
        # o texto da issue e o comentario original (1o); respostas posteriores nao contam
        text = strip_numbering(r["_first_comment"])
        key = (r["subcontractor"], text.casefold())
        g = groups.setdefault(key, {
            "subcontractor": r["subcontractor"],
            "text_nl": text,
            "dates": [],
            "checks": set(),
            "guids": OrderedDict(),
            "topic_guids": OrderedDict(),
        })
        g["dates"] += r["_dates"] or ([r["check_date"]] if r["check_date"] else [])
        g["topic_guids"][r["topic_guid"]] = None   # GUIDs dos topicos que formam esta issue
        g["checks"].add(r["source_file"])          # checagens distintas (arquivos)
        for guid in filter(None, r["component_guids"].split(";")):
            g["guids"][guid] = None

    ids = {key: f"ISS-{i:03d}" for i, key in enumerate(groups, start=1)}
    for r in raw_rows:
        r["_issue_id"] = ids[(r["subcontractor"], strip_numbering(r["_first_comment"]).casefold())]

    issues = []
    for i, g in enumerate(groups.values(), start=1):
        dates = sorted(g["dates"])
        issues.append({
            "issue_id": f"ISS-{i:03d}",
            "subcontractor": g["subcontractor"],
            "text_nl": g["text_nl"],
            "first_date": dates[0] if dates else "",
            "last_date": dates[-1] if dates else "",
            "recurrence": len(g["checks"]),
            "component_guids": ";".join(g["guids"]),
            "topic_guids": ";".join(g["topic_guids"]),
        })
    return issues


def fit_cell(value):
    """Corta a lista de GUIDs no ultimo ';' que cabe numa celula do Excel."""
    if len(value) <= EXCEL_CELL_LIMIT:
        return value
    return value[:EXCEL_CELL_LIMIT].rsplit(";", 1)[0]


def write_csv(path, rows, fields):
    truncated = 0
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r = dict(r)
            if len(r.get("component_guids", "")) > EXCEL_CELL_LIMIT:
                r["component_guids"] = fit_cell(r["component_guids"])
                truncated += 1
            w.writerow(r)
    return truncated


# --------------------------------------------------------------------------
def main():
    in_dir = pick_folder('Escolha a pasta "BCF" (com os arquivos .bcfzip)', START_DIR)
    out_dir = in_dir                     # os CSVs sao gravados na mesma pasta
    print(f"Pasta escolhida: {in_dir}\n")

    files = sorted(p for p in in_dir.iterdir() if p.suffix.lower() in (".bcfzip", ".bcf"))
    if not files:
        raise SystemExit(f"Nenhum .bcfzip encontrado em {in_dir.resolve()}")

    raw = []
    for f in files:
        rows = process_bcf(f)
        print(f"{f.name}: {len(rows)} topicos")
        raw.extend(rows)

    raw_fields = ["topic_guid", "title", "comment", "comment_date", "status",
                  "component_guids", "subcontractor", "check_date", "source_file"]
    n_cut_raw = write_csv(out_dir / "issues_raw.csv", raw, raw_fields)
    print(f"\nissues_raw.csv: {len(raw)} linhas (esperado: {EXPECTED_RAW})")
    if len(raw) != EXPECTED_RAW:
        print("  AVISO: contagem diferente do esperado.")

    issues = deduplicate(raw)
    issue_fields = ["issue_id", "subcontractor", "text_nl", "first_date",
                    "last_date", "recurrence", "component_guids", "topic_guids"]
    n_cut = write_csv(out_dir / "issues.csv", issues, issue_fields)
    print(f"issues.csv: {len(issues)} linhas (esperado: {EXPECTED_ISSUES})")
    if len(issues) != EXPECTED_ISSUES:
        print("  AVISO: contagem diferente do esperado.")

    # Listas de GUIDs grandes demais para uma celula do Excel: lista completa em formato longo
    overflow = [{"issue_id": r["_issue_id"], "topic_guid": r["topic_guid"],
                 "source_file": r["source_file"], "ifc_guid": g}
                for r in raw if len(r["component_guids"]) > EXCEL_CELL_LIMIT
                for g in r["component_guids"].split(";")]
    if overflow:
        write_csv(out_dir / "component_guids_overflow.csv", overflow,
                  ["issue_id", "topic_guid", "source_file", "ifc_guid"])
        print(f"\nAVISO: {n_cut_raw} linha(s) de issues_raw.csv e {n_cut} de issues.csv tinham "
              f"component_guids acima do limite do Excel e foram cortadas.\n"
              f"Lista completa em component_guids_overflow.csv ({len(overflow)} GUIDs).")


if __name__ == "__main__":
    main()