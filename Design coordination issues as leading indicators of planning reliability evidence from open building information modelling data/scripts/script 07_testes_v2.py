"""
Etapa G (versão 2) – testes alinhados às hipóteses do manuscrito.

Entradas (ajuste os caminhos se necessário):
  analysis_tasks_1.csv  – tarefas com término planejado na janela de observação
  analysis_tasks.csv    – todas as 72 tarefas (usado só para a data de início da 1ª tarefa de cada subempreiteiro)
  crosswalk_1.csv       – matriz de correspondência corrigida
  issues_coded.csv      – 84 issues com a prioridade revisada

Saídas: tabelas impressas na tela e CSVs na pasta outputs/
"""
import os
import sys
import numpy as np
import pandas as pd
from scipy import stats

PASTA = sys.argv[1] if len(sys.argv) > 1 else "data_processed"
SAIDA = sys.argv[2] if len(sys.argv) > 2 else "outputs"
os.makedirs(SAIDA, exist_ok=True)
N_BOOT, SEED = 10_000, 2026

ler = lambda nome, **kw: pd.read_csv(os.path.join(PASTA, nome), **kw)
tasks = ler("analysis_tasks_1.csv")
todas = ler("analysis_tasks.csv")
cw = ler("crosswalk_1.csv", encoding="latin-1")
iss = ler("issues_coded.csv", encoding="latin-1").iloc[:, :6]

# ---------------------------------------------------------------- preparação
# ST00950 repete os 171 elementos da ST00980: sai da análise (ver método)
tasks = tasks[tasks["TaskID"] != "ST00950"].copy()
tasks["sub"] = tasks["subcontractor"].fillna("none").str.strip().str.lower()
tasks["exposed"] = (tasks["sub"] != "none").astype(int)
tasks["start"] = pd.to_datetime(tasks["start"])

iss["sub"] = iss["subcontractor"].str.strip().str.lower()
iss["last_date"] = pd.to_datetime(iss["last_date"])
iss["high"] = iss["priority"].astype(str).str.startswith("Alta")
trades = iss.groupby("sub").agg(ISS=("issue_id", "size"), HIGH=("high", "sum"),
                                t_last=("last_date", "max"), t_first=("last_date", "min"))

# LEAD do subempreiteiro (descritivo, Chart 5): 1ª tarefa do subempreiteiro em TODO o cronograma
todas["start"] = pd.to_datetime(todas["start"])
cw["sub"] = cw["subcontractor"].str.strip().str.lower()
inicio = todas.merge(cw[["TaskID", "sub"]], on="TaskID").query("sub != 'none'").groupby("sub")["start"].min()
trades["t_start_first"] = inicio
trades["LEAD_trade"] = (trades["t_start_first"] - trades["t_last"]).dt.days

# LEAD da tarefa (H2, Equação 2): início planejado da tarefa menos a data da última issue do subempreiteiro
tasks = tasks.drop(columns=[c for c in ["ISS", "HIGH", "REC", "t_last", "t_start", "LEAD"] if c in tasks.columns])
tasks = tasks.merge(trades[["ISS", "HIGH", "t_last"]], left_on="sub", right_index=True, how="left")
tasks["LEAD"] = (tasks["start"] - tasks["t_last"]).dt.days
exp = tasks[tasks["exposed"] == 1].copy()

# ---------------------------------------------------------------- funções
def rank_biserial(x_late, x_on):
    """r_rb = 2*U/(n1*n2) - 1, com U do grupo atrasado. Positivo: tarefas atrasadas têm valores maiores."""
    u = stats.mannwhitneyu(x_late, x_on, alternative="two-sided")
    return u.statistic, u.pvalue, 2 * u.statistic / (len(x_late) * len(x_on)) - 1

def boot_cluster(df, x, y, grupo="sub"):
    """IC de 95% do Spearman reamostrando subempreiteiros (bootstrap em clusters)."""
    idx = list(df.groupby(grupo).indices.values())
    xv, yv = df[x].to_numpy(), df[y].to_numpy()
    rng, rhos = np.random.default_rng(SEED), []
    for _ in range(N_BOOT):
        pos = np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])
        if np.ptp(xv[pos]) > 0 and np.ptp(yv[pos]) > 0:
            rhos.append(stats.spearmanr(xv[pos], yv[pos])[0])
    return np.percentile(rhos, [2.5, 97.5]), N_BOOT - len(rhos)

def or_haldane(a, b, c, d):
    """Razão de chances com correção de Haldane (0,5 em cada célula) e IC de Woolf. a=expostas atrasadas, b=expostas no prazo, c=não expostas atrasadas, d=não expostas no prazo."""
    a, b, c, d = [v + 0.5 for v in (a, b, c, d)]
    orr = a * d / (b * c)
    se = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return orr, np.exp(np.log(orr) - 1.96 * se), np.exp(np.log(orr) + 1.96 * se)

linhas = []
def registra(hip, exposicao, desfecho, teste, estat, ic, p, efeito, n):
    linhas.append(dict(hypothesis=hip, exposure_outcome=f"{exposicao} → {desfecho}", test=teste,
                       statistic=estat, ci95=ic, p=round(p, 3), effect_size=efeito, n=n))

# ---------------------------------------------------------------- 1. descritivas
print("=" * 70, "\n1. AMOSTRA NA JANELA DE OBSERVAÇÃO\n" + "=" * 70)
print(f"Tarefas: {len(tasks)} | expostas: {tasks.exposed.sum()} | não expostas: {(1 - tasks.exposed).sum()} | "
      f"com algum elemento atrasado: {(tasks.ADH == 0).sum()}")
chart6 = tasks.groupby("sub").agg(tasks=("TaskID", "size"), observed_records=("n_obs", "sum"),
                                  late_records=("n_late", "sum"), completed_as_planned=("ADH", "sum"))
chart6.loc["total"] = chart6.sum()
chart6["late_records_pct"] = (100 * chart6["late_records"] / chart6["observed_records"]).round(1)
print(chart6.to_string()); chart6.to_csv(os.path.join(SAIDA, "chart6_adherence_by_trade.csv"))

print("\nChart 5 – issues e LEAD por subempreiteiro (descritivo, RQ1)")
c5 = trades[["ISS", "HIGH", "t_first", "t_last", "t_start_first", "LEAD_trade"]]
print(c5.to_string()); c5.to_csv(os.path.join(SAIDA, "chart5_issues_by_trade.csv"))
print(f"LEAD_trade: mediana = {c5.LEAD_trade.median():.0f} dias; "
      f"IIQ = {c5.LEAD_trade.quantile(.25):.0f}–{c5.LEAD_trade.quantile(.75):.0f} dias")

# ---------------------------------------------------------------- 2. H1a: expostas x não expostas
print("\n" + "=" * 70, "\n2. H1a – tarefas expostas x não expostas\n" + "=" * 70)
tab = pd.crosstab(tasks["exposed"], tasks["ADH"]).reindex(index=[1, 0], columns=[0, 1], fill_value=0)
print(tab.rename(index={1: "expostas", 0: "não expostas"}, columns={0: "atrasada", 1: "no prazo"}))
p_f = stats.fisher_exact(tab.to_numpy())[1]
orr, lo, hi = or_haldane(*tab.to_numpy().ravel())
print(f"Fisher: p = {p_f:.4f} | OR (Haldane) = {orr:.1f}; IC95% [{lo:.1f}; {hi:.1f}]")
registra("H1a", "exposed (yes/no)", "ADH", "Fisher (Haldane OR)", f"OR = {orr:.1f}", f"[{lo:.1f}, {hi:.1f}]", p_f, "—", len(tasks))

U, p, r = rank_biserial(tasks.loc[tasks.exposed == 1, "LATE"], tasks.loc[tasks.exposed == 0, "LATE"])
print(f"Mann-Whitney LATE (expostas x não expostas): U = {U:.1f}; p = {p:.4f}; r_rb = {r:.2f}")
registra("H1a", "exposed (yes/no)", "LATE", "Mann–Whitney", f"U = {U:.1f}", "—", p, f"r = {r:.2f}", len(tasks))

print("\nSensibilidade: estratos de tamanho (n_obs até a mediana x acima)")
med = tasks["n_obs"].median()
tasks["porte"] = np.where(tasks["n_obs"] > med, f"> {med:.0f} elementos", f"<= {med:.0f} elementos")
for porte, d in tasks.groupby("porte"):
    t2 = pd.crosstab(d["exposed"], d["ADH"]).reindex(index=[1, 0], columns=[0, 1], fill_value=0).to_numpy()
    print(f"  {porte}: expostas atrasadas {t2[0, 0]}/{t2[0].sum()}, não expostas atrasadas {t2[1, 0]}/{t2[1].sum()}, "
          f"Fisher p = {stats.fisher_exact(t2)[1]:.3f}")

# ---------------------------------------------------------------- 3. H1b e H2: só tarefas expostas
print("\n" + "=" * 70, "\n3. H1b e H2 – apenas tarefas expostas\n" + "=" * 70)
print(exp[["TaskID", "TaskName", "sub", "start", "n_obs", "LATE", "ADH", "ISS", "HIGH", "LEAD"]].to_string(index=False))
for hip, v in [("H1b", "HIGH"), ("H2", "LEAD")]:
    rho, p = stats.spearmanr(exp[v], exp["LATE"])
    (lo, hi), descart = boot_cluster(exp, v, "LATE")
    print(f"\n{hip}: Spearman {v} x LATE: rho = {rho:.2f}; IC95% bootstrap em clusters [{lo:.2f}; {hi:.2f}] "
          f"({exp['sub'].nunique()} subempreiteiros; {descart} réplicas descartadas); p = {p:.3f}")
    registra(hip, v, "LATE", "Spearman (cluster bootstrap)", f"ρ = {rho:.2f}", f"[{lo:.2f}, {hi:.2f}]", p, "—", len(exp))
    U, p, r = rank_biserial(exp.loc[exp.ADH == 0, v], exp.loc[exp.ADH == 1, v])
    print(f"{hip}: Mann-Whitney {v} (atrasadas x no prazo): U = {U:.1f}; p = {p:.3f}; r_rb = {r:.2f}")
    registra(hip, v, "ADH", "Mann–Whitney", f"U = {U:.1f}", "—", p, f"r = {r:.2f}", len(exp))

# ---------------------------------------------------------------- 4. nível de subempreiteiro (só descritivo)
print("\n" + "=" * 70, "\n4. Subempreiteiros (descritivo, sem teste)\n" + "=" * 70)
nivel = exp.groupby("sub").agg(tasks=("TaskID", "size"), LATE_mean=("LATE", "mean"), ISS=("ISS", "first"), HIGH=("HIGH", "first"))
print(nivel.sort_values("LATE_mean", ascending=False).round(3).to_string())

chart7 = pd.DataFrame(linhas)
print("\nChart 7\n" + chart7.to_string(index=False))
chart7.to_csv(os.path.join(SAIDA, "chart7_tests.csv"), index=False)
