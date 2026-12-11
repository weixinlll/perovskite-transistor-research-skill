"""Screen neutral vacancy formation energies with a local MLIP backend."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
from ase.io import read, write
from ase.optimize import BFGS


def make_calculator(backend, model_path, device="cpu"):
    if backend == "mattersim":
        from mattersim.forcefield import MatterSimCalculator
        return MatterSimCalculator.from_checkpoint(load_path=model_path, device=device)
    if backend == "dpa4":
        from deepmd.calculator import DP
        return DP(model=model_path)
    if backend == "mace":
        from mace.calculators import mace_mp
        return mace_mp(model=model_path, device=device, default_dtype="float64")
    raise ValueError(backend)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("mattersim", "dpa4", "mace"), required=True)
    parser.add_argument("--model-path", required=True)
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--supercell", default="2,1,2")
    parser.add_argument("--sites", type=int, default=3)
    parser.add_argument("--symbol", default="I")
    parser.add_argument("--fmax", type=float, default=0.02)
    parser.add_argument("--steps", type=int, default=60)
    args = parser.parse_args()
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    args.outdir.mkdir(parents=True, exist_ok=True)
    calc = make_calculator(args.backend, args.model_path)
    bulk = read(args.structure).repeat(tuple(int(x) for x in args.supercell.split(",")))
    bulk.calc = calc
    t0 = perf_counter()
    opt_bulk = BFGS(bulk, logfile=str(args.outdir / "bulk.log"))
    conv_bulk = opt_bulk.run(fmax=args.fmax, steps=args.steps)
    e_bulk = bulk.get_potential_energy()
    n_bulk = len(bulk)
    from ase import atomic_numbers
    indices = np.flatnonzero(bulk.numbers == atomic_numbers[args.symbol])
    chosen = [int(indices[i]) for i in np.linspace(0, len(indices) - 1, args.sites, dtype=int)]
    records = []
    for site in chosen:
        defect = bulk.copy()
        del defect[site]
        defect.calc = calc
        opt = BFGS(defect, logfile=str(args.outdir / f"vacancy-{site}.log"))
        converged = opt.run(fmax=args.fmax, steps=args.steps)
        e_def = defect.get_potential_energy()
        e_form = e_def - (len(defect) / n_bulk) * e_bulk
        rec = {
            "backend": args.backend,
            "structure": args.structure.name,
            "site": site,
            "n_bulk": n_bulk,
            "n_defect": len(defect),
            "bulk_converged": bool(conv_bulk),
            "defect_converged": bool(converged),
            "formation_energy_eV": float(e_form),
            "max_force_eV_A": float(np.linalg.norm(defect.get_forces(), axis=1).max()),
        }
        records.append(rec)
        write(args.outdir / f"vacancy-{site}.extxyz", defect)
        print(json.dumps(rec), flush=True)
    result = {"records": records, "seconds": perf_counter() - t0}
    (args.outdir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
