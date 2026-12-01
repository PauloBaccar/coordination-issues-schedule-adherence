import pandas as pd
issues = pd.read_csv(r"data_processed\issues.csv")
ev = pd.read_csv(r"data_raw\eventlog_asbuilt.csv")
 
# component_guids guarda os GUIDs separados por ";"
guids_bcf = {g for lista in issues["component_guids"].dropna() for g in lista.split(";")}
guids_ev = set(ev["GUID"].dropna())
comuns = guids_bcf & guids_ev
print(len(guids_bcf), len(comuns), round(100 * len(comuns) / len(guids_bcf), 1))