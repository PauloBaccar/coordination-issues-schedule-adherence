import pandas as pd
#ev = pd.read_csv(r"data_raw\DataSetSchependomlaan-master\Event log\Eventlog with As Built information\Schependomlaan eventlog as planned data incl as built data.csv").dropna(subset=["TaskID"])
#cw = pd.read_csv(r"data_processed\crosswalk.csv", encoding="cp1252")        # TaskID, subcontractor
#iss = pd.read_csv(r"data_processed\issues_coded.csv", encoding="cp1252")     # subcontractor, priority, recurrence, last_date

# D:\Paulo\Documents\PUC\Décimo período\Design coordination issues as leading indicators of planning reliability evidence from open building information modelling data\data_processed
ev = pd.read_csv(r"DataSetSchependomlaan-master\Event log\Eventlog with As Built information\Schependomlaan eventlog as planned data incl as built data.csv").dropna(subset=["TaskID"])
cw = pd.read_csv(r"data_processed\crosswalk_1.csv", encoding="cp1252")        # TaskID, subcontractor
iss = pd.read_csv(r"data_processed\issues_coded.csv", encoding="cp1252")     # subcontractor, priority, recurrence, last_date
# tarefas: n_obs, n_late, LATE, ADH

ev["TaskFinish"] = pd.to_datetime(ev["TaskFinish"], dayfirst=True)
ev = ev[ev["TaskFinish"].between("2015-06-22", "2015-09-18")]
ev["late"] = ev["Element on time or not"].eq("Too late")

tasks = ev.groupby("TaskID").agg(TaskName=("TaskName", "first"), start=("TaskStart", "first"),
                                 n_obs=("late", "size"), n_late=("late", "sum")).reset_index()
tasks["start"] = pd.to_datetime(tasks["start"], dayfirst=True)
tasks["LATE"] = tasks["n_late"] / tasks["n_obs"]
tasks["ADH"] = (tasks["n_late"] == 0).astype(int)
tasks = tasks.merge(cw[["TaskID", "subcontractor"]], on="TaskID", how="left")
 
# subempreiteiros: ISS, HIGH, REC, t_last, t_start, LEAD
iss["last_date"] = pd.to_datetime(iss["last_date"])
trades = iss.groupby("subcontractor").agg(ISS=("issue_id", "size"),
                                         HIGH=("priority", lambda s: (s == "Alta").sum()),
                                         REC=("recurrence", lambda s: (s > 1).sum()),
                                         t_last=("last_date", "max")).reset_index()
t_start = tasks.groupby("subcontractor")["start"].min().rename("t_start")
trades = trades.merge(t_start, on="subcontractor", how="left")
trades["LEAD"] = (trades["t_start"] - trades["t_last"]).dt.days
 
# cada tarefa recebe as variáveis do seu subempreiteiro
analysis = tasks.merge(trades, on="subcontractor", how="left")
#analysis.to_csv(r"data_processed\analysis_tasks.csv", index=False)
#trades.to_csv(r"data_processed\analysis_trades.csv", index=False)

analysis.to_csv(r"data_processed\analysis_tasks.csv", index=False)
trades.to_csv(r"data_processed\analysis_trades.csv", index=False)

# D:\Paulo\Documents\PUC\Décimo período\Design coordination issues as leading indicators of planning reliability evidence from open building information modelling data\