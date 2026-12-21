"""Compare two same-composition frames with local CPU models and optional QE SCFs."""
import argparse
import os
import json
from pathlib import Path
import subprocess

import numpy as np
from ase.io import read

from run_model import read_structure


ROOT = Path(os.environ.get("ATOMISTIC_ROOT") or Path(__file__).resolve().parents[3])
ENVIRONMENTS = {"mattersim": "mattersim-win", "dpa4": "dpa4-win", "mace": "mace"}


def check_geometry(atoms, reference, path):
    if not (np.array_equal(atoms.numbers, reference.numbers)
            and np.array_equal(atoms.pbc, reference.pbc)
            and np.allclose(atoms.cell, reference.cell, atol=1e-5, rtol=0)
            and np.allclose(atoms.positions, reference.positions, atol=1e-5, rtol=0)):
        raise ValueError(f"Atom order, PBC, cell or positions differ for {path}")


def read_scf(path, atoms):
    log = path.read_text(encoding="utf-8", errors="replace")
    if (log.count("JOB DONE") != 1 or log.count("convergence has been achieved") != 1
            or "convergence NOT achieved" in log):
        raise ValueError(f"Expected one completed, converged QE SCF in {path}")
    reference = read(path, format="espresso-out")
    check_geometry(atoms, reference, path)
    return reference


def values(frames):
    energies = np.array([frame.get_potential_energy() for frame in frames], dtype=float)
    forces = np.array([frame.get_forces(apply_constraint=False) for frame in frames])
    if not np.isfinite(energies).all() or not np.isfinite(forces).all():
        raise ValueError("Non-finite energy or force")
    return float(energies[1] - energies[0]), forces


def predict(model, paths, originals, output):
    python = ROOT / "envs" / ENVIRONMENTS[model] / "Scripts/python.exe"
    runner = Path(__file__).with_name("_predict_pair.py")
    command = [python, "-B", "-X", "utf8", runner, model, output, *paths]
    with (output / f"{model}.log").open("w", encoding="utf-8") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    frames = []
    for label, original in zip(("A", "B"), originals):
        result = output / f"{model}-{label}.extxyz"
        frame = read(result)
        check_geometry(original, frame, result)
        frames.append(frame)
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path, nargs=2, metavar=("A", "B"))
    parser.add_argument("--models", nargs="+", choices=ENVIRONMENTS, default=["mattersim", "dpa4"])
    parser.add_argument("--qe", type=Path, nargs=2, metavar=("A.out", "B.out"))
    parser.add_argument("--output", required=True, type=Path, help="New directory")
    args = parser.parse_args()
    if len(set(args.models)) != len(args.models):
        parser.error("Choose distinct models")
    frames = [read_structure(path, example=False) for path in args.frames]
    if any(np.any(frame.get_initial_charges()) or np.any(frame.get_initial_magnetic_moments())
           for frame in frames):
        parser.error("This comparison supports neutral nonmagnetic structures only")
    if frames[0].symbols.formula.count() != frames[1].symbols.formula.count():
        parser.error("Different compositions require chemical potentials, not a direct energy difference")
    if not np.array_equal(frames[0].pbc, frames[1].pbc):
        parser.error("Periodic boundary conditions differ")
    summary = {
        "frames_A_B": [str(path.resolve()) for path in args.frames],
        "formula": frames[0].get_chemical_formula(),
        "mode": "fixed_geometry_single_points",
        "models": {},
        "delta_B_minus_A_eV": {},
        "force_component_rmse_eV_A": {},
    }
    deltas = summary["delta_B_minus_A_eV"]
    forces = {}
    if args.qe:
        refs = [read_scf(path, frame) for path, frame in zip(args.qe, frames)]
        deltas["qe"], forces["qe"] = values(refs)
        summary["qe_A_B"] = [str(path.resolve()) for path in args.qe]
        summary["abs_delta_error_vs_qe_eV"] = {}

    args.output.mkdir(parents=True, exist_ok=False)
    for model in args.models:
        results = predict(model, args.frames, frames, args.output)
        summary["models"][model] = {
            key: results[0].info[key] for key in ("checkpoint", "backend_version", "ase_version")
        }
        delta, predicted = values(results)
        deltas[model] = delta
        if args.qe:
            summary["abs_delta_error_vs_qe_eV"][model] = abs(delta - deltas["qe"])
        for other, comparison in forces.items():
            rmse = np.sqrt(np.mean((predicted - comparison) ** 2))
            summary["force_component_rmse_eV_A"][f"{model}_vs_{other}"] = float(rmse)
        forces[model] = predicted
    result = json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False)
    (args.output / "summary.json").write_text(result, encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
