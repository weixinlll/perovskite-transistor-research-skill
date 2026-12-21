#!/usr/bin/env python3
"""Minimal-touch perovskite FET lab MVP: protocol, synthetic replay, ingest, QC, substrate-level analysis and decision card."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

SCHEMA = """
CREATE TABLE IF NOT EXISTS protocols (
  protocol_id TEXT PRIMARY KEY,
  version TEXT,
  payload_json TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS batches (
  batch_id TEXT PRIMARY KEY,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS substrates (
  substrate_id TEXT PRIMARY KEY,
  batch_id TEXT,
  blind_code TEXT,
  FOREIGN KEY(batch_id) REFERENCES batches(batch_id)
);
CREATE TABLE IF NOT EXISTS devices (
  device_id TEXT PRIMARY KEY,
  substrate_id TEXT,
  stress_type TEXT,
  FOREIGN KEY(substrate_id) REFERENCES substrates(substrate_id)
);
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY,
  device_id TEXT,
  phase TEXT,
  raw_path TEXT,
  sha256 TEXT,
  status TEXT,
  error_code TEXT,
  created_at TEXT,
  FOREIGN KEY(device_id) REFERENCES devices(device_id)
);
CREATE TABLE IF NOT EXISTS metrics (
  metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT,
  vth_forward_V REAL,
  vth_reverse_V REAL,
  vth_mean_V REAL,
  hysteresis_V REAL,
  on_current_A REAL,
  fit_r2 REAL,
  qc_status TEXT,
  FOREIGN KEY(run_id) REFERENCES runs(run_id)
);
CREATE TABLE IF NOT EXISTS qc_events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT,
  severity TEXT,
  code TEXT,
  detail TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS decisions (
  decision_id TEXT PRIMARY KEY,
  payload_json TEXT,
  created_at TEXT
);
"""

DEFAULT_PROTOCOL = {
    "protocol_id": "csni3-snf2-stress-v1",
    "version": "1.0",
    "material": "CsSnI3",
    "treatment": "SnF2",
    "primary_endpoint": "delta_vth_V",
    "analysis_unit": "substrate",
    "delta_star_V": 3.0,
    "epsilon_on_current_retention": 0.20,
    "mde_V": 2.5,
    "batches_planned": 2,
    "substrates_per_condition_per_batch": 2,
    "stress_devices_per_substrate": 3,
    "no_stress_devices_per_substrate": 1,
    "sweep": {"vg_min_V": -60.0, "vg_max_V": 60.0, "points": 121},
    "stress": {"vgs_V": -40.0, "vds_V": -5.0, "duration_s": 3600},
    "qc": {"min_points": 80, "min_fit_r2": 0.95, "max_duplicate_hash": 0},
    "notes": "Synthetic replay only; replace raw CSV with real instrument exports before scientific use.",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def connect(root):
    path = root / "lab_mvp.sqlite"
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def init_root(root):
    root.mkdir(parents=True, exist_ok=True)
    for name in ("raw", "reports", "quarantine"):
        (root / name).mkdir(exist_ok=True)
    con = connect(root)
    con.execute(
        "INSERT OR REPLACE INTO protocols(protocol_id,version,payload_json,created_at) VALUES(?,?,?,?)",
        (DEFAULT_PROTOCOL["protocol_id"], DEFAULT_PROTOCOL["version"], json.dumps(DEFAULT_PROTOCOL, indent=2), now()),
    )
    con.commit()
    con.close()
    (root / "protocol.json").write_text(json.dumps(DEFAULT_PROTOCOL, indent=2), encoding="utf-8")
    (root / "blinding_key.csv").write_text("blind_code,condition\n", encoding="utf-8")
    (root / "samples.csv").write_text("batch_id,substrate_id,device_id,blind_code,stress_type\n", encoding="utf-8")
    print(json.dumps({"status": "initialized", "root": str(root), "protocol_id": DEFAULT_PROTOCOL["protocol_id"]}))


def synthetic_curve(vg, vth, beta, off, rng, noise):
    ids = off + beta * np.maximum(vg - vth, 0.0) ** 2
    ids = ids + rng.normal(0.0, noise, size=len(vg))
    return np.maximum(ids, off * 0.05)


def simulate(root, batches=2, seed=42):
    rng = np.random.default_rng(seed)
    protocol = json.loads((root / "protocol.json").read_text(encoding="utf-8"))
    vg = np.linspace(protocol["sweep"]["vg_min_V"], protocol["sweep"]["vg_max_V"], protocol["sweep"]["points"])
    sample_rows = []
    key_rows = []
    for b in range(1, batches + 1):
        batch_id = f"B{b:02d}"
        batch_offset = rng.normal(0.0, 0.35)
        for condition in ("control", "treated"):
            for s in range(1, protocol["substrates_per_condition_per_batch"] + 1):
                substrate_id = f"{batch_id}-S{condition[0].upper()}{s:02d}"
                blind_code = f"X{len(key_rows)+1:03d}"
                key_rows.append({"blind_code": blind_code, "condition": condition})
                substrate_vth = 10.0 + batch_offset + rng.normal(0.0, 0.8)
                beta = 2.5e-5 * (1.0 + rng.normal(0.0, 0.05))
                if condition == "treated":
                    beta *= 0.95
                true_delta = 8.0 if condition == "control" else 3.0
                for d in range(1, protocol["stress_devices_per_substrate"] + 1):
                    sample_rows.append({"batch_id": batch_id, "substrate_id": substrate_id, "device_id": f"{substrate_id}-D{d:02d}", "blind_code": blind_code, "stress_type": "stress"})
                sample_rows.append({"batch_id": batch_id, "substrate_id": substrate_id, "device_id": f"{substrate_id}-N01", "blind_code": blind_code, "stress_type": "no_stress"})
                for row in [r for r in sample_rows if r["substrate_id"] == substrate_id]:
                    device_id = row["device_id"]
                    device_vth = substrate_vth + rng.normal(0.0, 0.55)
                    hysteresis = abs(rng.normal(1.2, 0.25))
                    delta = true_delta + rng.normal(0.0, 0.65) if row["stress_type"] == "stress" else rng.normal(0.0, 0.15)
                    for phase in ("pre", "post"):
                        vth = device_vth + (delta if phase == "post" else 0.0)
                        off = 1e-11 * (1.0 + rng.normal(0.0, 0.08))
                        run_id = f"{device_id}-{phase}"
                        frames = []
                        for sweep, shift in (("forward", -hysteresis / 2), ("reverse", hysteresis / 2)):
                            ids = synthetic_curve(vg, vth + shift, beta, off, rng, noise=2e-12)
                            if sweep == "reverse":
                                ids = ids[::-1]
                            for x, y in zip(vg if sweep == "forward" else vg[::-1], ids):
                                frames.append({"run_id": run_id, "device_id": device_id, "phase": phase, "sweep": sweep, "vg_V": x, "id_A": y, "protocol_id": protocol["protocol_id"], "instrument_id": "SYNTHETIC", "timestamp": now()})
                        pd.DataFrame(frames).to_csv(root / "raw" / f"{run_id}.csv", index=False)
    # One intentionally malformed no-stress file to exercise quarantine/QC without blocking the main stress analysis.
    bad_path = next((root / "raw").glob("*-N01-pre.csv"))
    bad_path.write_text("run_id,device_id\nbroken,broken\n", encoding="utf-8")
    pd.DataFrame(sample_rows).to_csv(root / "samples.csv", index=False)
    pd.DataFrame(key_rows).to_csv(root / "blinding_key.csv", index=False)
    print(json.dumps({"status": "simulated", "batches": batches, "devices": len(sample_rows), "raw_files": len(list((root / "raw").glob("*.csv"))), "intentional_bad_file": bad_path.name}))


def extract_metrics(path, protocol):
    df = pd.read_csv(path)
    required = {"run_id", "device_id", "phase", "sweep", "vg_V", "id_A", "protocol_id", "instrument_id", "timestamp"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"missing_columns:{','.join(sorted(missing))}")
    for col in ("run_id", "device_id", "phase", "protocol_id"):
        if df[col].isna().any() or df[col].nunique() != 1:
            raise ValueError(f"{col}_not_unique")
    if str(df["protocol_id"].iloc[0]) != str(protocol["protocol_id"]):
        raise ValueError("protocol_mismatch")
    if df["phase"].iloc[0] not in ("pre", "post") or set(df["sweep"]) != {"forward", "reverse"}:
        raise ValueError("unknown_phase_or_sweep")
    if len(df) < protocol["qc"]["min_points"]:
        raise ValueError("too_few_points")
    if not np.isfinite(df[["vg_V", "id_A"]].to_numpy()).all():
        raise ValueError("non_finite_values")
    polarity = protocol.get("polarity", "n")
    if polarity not in ("p", "n"):
        raise ValueError("unknown_polarity")
    sign = -1 if polarity == "p" else 1
    low, high = protocol.get("fit_gate_axis_V", [20, 50])
    result = {}
    r2s = []
    for sweep in ("forward", "reverse"):
        part = df[df["sweep"] == sweep]
        if len(part) < 20:
            raise ValueError(f"too_few_{sweep}_points")
        vg = sign * part["vg_V"].to_numpy()
        ids = part["id_A"].to_numpy()
        if polarity == "p":
            ids = np.abs(ids)
        if not (np.all(np.diff(vg) > 0) or np.all(np.diff(vg) < 0)):
            raise ValueError(f"vg_not_monotonic_{sweep}")
        fit_mask = (vg >= low) & (vg <= high) & (ids > 0)
        if fit_mask.sum() < 10:
            raise ValueError("insufficient_fit_window")
        x = vg[fit_mask]
        y = np.sqrt(ids[fit_mask])
        slope, intercept = np.polyfit(x, y, 1)
        if slope <= 0:
            raise ValueError("nonpositive_fit_slope")
        pred = slope * x + intercept
        ss_res = float(np.sum((y - pred) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
        vth = sign * (-intercept / slope)
        result[f"vth_{sweep}_V"] = float(vth)
        r2s.append(r2)
    on_mask = sign * df["vg_V"] >= protocol.get("on_gate_axis_V", high)
    if not on_mask.any():
        raise ValueError("missing_on_state")
    result["vth_mean_V"] = float(np.mean([result["vth_forward_V"], result["vth_reverse_V"]]))
    result["hysteresis_V"] = float(abs(result["vth_reverse_V"] - result["vth_forward_V"]))
    result["on_current_A"] = float(df.loc[on_mask, "id_A"].abs().median())
    result["fit_r2"] = float(np.mean(r2s))
    if result["fit_r2"] < protocol["qc"]["min_fit_r2"]:
        raise ValueError(f"low_fit_r2:{result['fit_r2']:.3f}")
    return result


def ingest(root):
    protocol = json.loads((root / "protocol.json").read_text(encoding="utf-8"))
    samples = pd.read_csv(root / "samples.csv", dtype=str)
    con = connect(root)
    for row in samples.itertuples(index=False):
        con.execute("INSERT OR IGNORE INTO batches(batch_id,created_at) VALUES(?,?)", (row.batch_id, now()))
        con.execute("INSERT OR IGNORE INTO substrates(substrate_id,batch_id,blind_code) VALUES(?,?,?)", (row.substrate_id, row.batch_id, row.blind_code))
        con.execute("INSERT OR IGNORE INTO devices(device_id,substrate_id,stress_type) VALUES(?,?,?)", (row.device_id, row.substrate_id, row.stress_type))
    con.commit()
    imported = 0
    quarantined = 0
    for path in sorted((root / "raw").glob("*.csv")):
        run_id = path.stem
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        con.execute("DELETE FROM metrics WHERE run_id=?", (run_id,))
        try:
            metrics = extract_metrics(path, protocol)
            device_id = metrics.pop("device_id", None) or pd.read_csv(path, nrows=1).iloc[0]["device_id"]
            phase = pd.read_csv(path, nrows=1).iloc[0]["phase"]
            con.execute(
                "INSERT OR REPLACE INTO runs(run_id,device_id,phase,raw_path,sha256,status,error_code,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (run_id, str(device_id), str(phase), str(path), sha, "qc_pass", None, now()),
            )
            con.execute(
                "INSERT INTO metrics(run_id,vth_forward_V,vth_reverse_V,vth_mean_V,hysteresis_V,on_current_A,fit_r2,qc_status) VALUES(?,?,?,?,?,?,?,?)",
                (run_id, metrics["vth_forward_V"], metrics["vth_reverse_V"], metrics["vth_mean_V"], metrics["hysteresis_V"], metrics["on_current_A"], metrics["fit_r2"], "pass"),
            )
            imported += 1
        except Exception as exc:
            code = str(exc).split(":", 1)[0]
            con.execute(
                "INSERT OR REPLACE INTO runs(run_id,device_id,phase,raw_path,sha256,status,error_code,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (run_id, "unknown", "unknown", str(path), sha, "qc_fail", code, now()),
            )
            con.execute("INSERT INTO qc_events(run_id,severity,code,detail,created_at) VALUES(?,?,?,?,?)", (run_id, "error", code, str(exc), now()))
            shutil.copy2(path, root / "quarantine" / path.name)
            quarantined += 1
    con.commit()
    con.close()
    print(json.dumps({"status": "ingested", "imported": imported, "quarantined": quarantined}))


def ols_effect(substrate_df):
    df = substrate_df.copy()
    df["treated"] = (df["condition"] == "treated").astype(float)
    batch_levels = sorted(df["batch_id"].unique())
    X = [np.ones(len(df)), df["treated"].to_numpy()]
    names = ["intercept", "treated"]
    for batch in batch_levels[1:]:
        X.append((df["batch_id"] == batch).astype(float).to_numpy())
        names.append(f"batch_{batch}")
    X = np.column_stack(X)
    y = df["delta_vth_V"].to_numpy()
    beta, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
    if rank < X.shape[1]:
        raise ValueError("rank_deficient_design")
    resid = y - X @ beta
    df_resid = len(y) - X.shape[1]
    sigma2 = float(resid @ resid / df_resid)
    cov = sigma2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    idx = names.index("treated")
    effect = -float(beta[idx])
    ci_half = float(student_t.ppf(0.975, df_resid) * se[idx])
    return effect, effect - ci_half, effect + ci_half, df_resid


def analyze(root, unblind=False):
    protocol = json.loads((root / "protocol.json").read_text(encoding="utf-8"))
    con = connect(root)
    if not unblind:
        print(json.dumps({"status": "blinded", "message": "Use --unblind only after the second batch is locked."}))
        return
    key = pd.read_csv(root / "blinding_key.csv", dtype=str)
    query = """
    SELECT s.batch_id, s.substrate_id, s.blind_code, d.device_id, d.stress_type,
           r.phase, m.vth_mean_V, m.on_current_A, m.qc_status
    FROM substrates s
    JOIN devices d ON d.substrate_id=s.substrate_id
    JOIN runs r ON r.device_id=d.device_id
    JOIN metrics m ON m.run_id=r.run_id
    """
    df = pd.read_sql_query(query, con)
    if df.empty:
        raise ValueError("no_metrics")
    stress = df[df["stress_type"] == "stress"].copy()
    if stress.duplicated(["device_id", "phase"]).any():
        raise ValueError("ambiguous_device_phase")
    pivot = stress.pivot(index=["batch_id", "substrate_id", "blind_code", "device_id"], columns="phase", values=["vth_mean_V", "on_current_A"]).dropna()
    pivot.columns = [f"{a}_{b}" for a, b in pivot.columns]
    pivot = pivot.reset_index()
    pivot["delta_vth_V"] = pivot["vth_mean_V_post"] - pivot["vth_mean_V_pre"]
    if protocol["primary_endpoint"] == "abs_delta_vth_V":
        pivot["delta_vth_V"] = pivot["delta_vth_V"].abs()
    elif protocol["primary_endpoint"] != "delta_vth_V":
        raise ValueError("unsupported_endpoint")
    pivot["on_current_retention"] = pivot["on_current_A_post"] / pivot["on_current_A_pre"]
    substrate = pivot.groupby(["batch_id", "substrate_id", "blind_code"], as_index=False).agg(
        delta_vth_V=("delta_vth_V", "mean"),
        on_current_retention=("on_current_retention", "mean"),
        n_devices=("device_id", "nunique"),
    )
    substrate = substrate.merge(key, on="blind_code", how="left")
    if substrate["condition"].isna().any():
        raise ValueError("missing_blinding_key")
    effect, ci_low, ci_high, df_resid = ols_effect(substrate)
    batch_effects = substrate.groupby(["batch_id", "condition"])["delta_vth_V"].mean().unstack()
    batch_effects["effect_control_minus_treated"] = batch_effects["control"] - batch_effects["treated"]
    retention = substrate.groupby("condition")["on_current_retention"].mean()
    performance_cost = float(retention.get("control", np.nan) - retention.get("treated", np.nan))
    qc_fail = con.execute("select count(*) from runs where status='qc_fail'").fetchone()[0]
    qc_total = con.execute("select count(*) from runs").fetchone()[0]
    batch_effect_values = batch_effects["effect_control_minus_treated"].tolist()
    delta_star = protocol["delta_star_V"]
    epsilon = protocol["epsilon_on_current_retention"]
    if qc_total and qc_fail / qc_total > 0.20:
        decision = "qc_hold"
        reason = "QC failure rate exceeds 20%."
    elif len(batch_effect_values) < 2:
        decision = "third_batch"
        reason = "Fewer than two independent batches."
    elif effect >= delta_star and all(x > 0 for x in batch_effect_values) and ci_low > 0 and performance_cost <= epsilon:
        decision = "candidate"
        reason = "Effect exceeds delta*, batch directions agree, CI excludes zero, and performance cost is acceptable."
    elif all(x < delta_star for x in batch_effect_values) and ci_high < delta_star:
        decision = "stop_no_practical_benefit"
        reason = "Both batch effects are below delta* and the CI upper bound is below delta*."
    elif (any(x > 0 for x in batch_effect_values) and any(x < 0 for x in batch_effect_values)) or (ci_low <= 0 <= ci_high) or abs(effect - delta_star) <= protocol["mde_V"]:
        decision = "third_batch"
        reason = "Batch directions conflict, CI crosses zero, or effect is too close to delta*."
    else:
        decision = "inconclusive"
        reason = "Evidence does not meet candidate or clear-stop criteria."
    payload = {
        "decision_id": f"DEC-{protocol['protocol_id']}-{len(batch_effect_values)}B",
        "primary_endpoint": protocol["primary_endpoint"],
        "protocol_id": protocol["protocol_id"],
        "decision": decision,
        "reason": reason,
        "analysis_unit": "substrate",
        "n_substrates": int(len(substrate)),
        "n_devices": int(pivot.shape[0]),
        "effect_control_minus_treated_V": effect,
        "ci95_low_V": ci_low,
        "ci95_high_V": ci_high,
        "delta_star_V": delta_star,
        "mde_V": protocol["mde_V"],
        "batch_effects_V": batch_effects.reset_index().to_dict(orient="records"),
        "performance_cost_retention": performance_cost,
        "epsilon_retention": epsilon,
        "qc_fail": int(qc_fail),
        "qc_total": int(qc_total),
        "created_at": now(),
    }
    con.execute("INSERT OR REPLACE INTO decisions(decision_id,payload_json,created_at) VALUES(?,?,?)", (payload["decision_id"], json.dumps(payload, indent=2), now()))
    con.commit()
    con.close()
    (root / "reports" / "decision_card.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    substrate.to_csv(root / "reports" / "substrate_metrics.csv", index=False)
    lines = [
        "# Lab MVP Decision Report",
        "",
        f"- Decision: **{decision}**",
        f"- Reason: {reason}",
        f"- Effect (control − treated): {effect:.3f} V",
        f"- 95% CI: [{ci_low:.3f}, {ci_high:.3f}] V",
        f"- delta*: {delta_star:.3f} V",
        f"- Performance cost (retention): {performance_cost:.3f}",
        f"- QC failures: {qc_fail}/{qc_total}",
        "",
        "## Batch effects",
        "",
        batch_effects.reset_index().to_markdown(index=False),
        "",
        "## Substrate metrics",
        "",
        substrate.to_markdown(index=False),
        "",
        "> Synthetic replay only. Replace raw CSV with real instrument exports before scientific use.",
    ]
    (root / "reports" / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(payload, indent=2))


def status(root):
    con = connect(root)
    out = {
        "runs": con.execute("select count(*) from runs").fetchone()[0],
        "qc_pass": con.execute("select count(*) from runs where status='qc_pass'").fetchone()[0],
        "qc_fail": con.execute("select count(*) from runs where status='qc_fail'").fetchone()[0],
        "metrics": con.execute("select count(*) from metrics").fetchone()[0],
        "decisions": con.execute("select count(*) from decisions").fetchone()[0],
    }
    con.close()
    print(json.dumps(out, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init"); p.add_argument("--root", type=Path, required=True)
    p = sub.add_parser("simulate"); p.add_argument("--root", type=Path, required=True); p.add_argument("--batches", type=int, default=2); p.add_argument("--seed", type=int, default=42)
    p = sub.add_parser("ingest"); p.add_argument("--root", type=Path, required=True)
    p = sub.add_parser("analyze"); p.add_argument("--root", type=Path, required=True); p.add_argument("--unblind", action="store_true")
    p = sub.add_parser("status"); p.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "init": init_root(args.root)
    elif args.command == "simulate": simulate(args.root, args.batches, args.seed)
    elif args.command == "ingest": ingest(args.root)
    elif args.command == "analyze": analyze(args.root, args.unblind)
    elif args.command == "status": status(args.root)


if __name__ == "__main__":
    main()
