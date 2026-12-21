"""Compare neutral vacancy sites in an ordered bulk with one MLIP backend."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
import spglib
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
    parser.add_argument("--symprec", type=float, default=0.01, help="Symmetry tolerance in angstrom")
    parser.add_argument("--chemical-potential", type=float, help="Removed species reservoir in eV/atom")
    parser.add_argument("--fmax", type=float, default=0.02)
    parser.add_argument("--steps", type=int, default=60)
    args = parser.parse_args()
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    repeat = tuple(int(x) for x in args.supercell.split(","))
    if len(repeat) != 3 or min(repeat) < 1 or args.sites < 1 or args.symprec <= 0:
        parser.error("Specify three positive repeats, a positive site limit and tolerance")
    parent = read(args.structure)
    if not parent.pbc.all() or parent.constraints or args.symbol not in parent.symbols:
        parser.error("Expected an unconstrained periodic bulk containing the requested element")
    for row in parent.info.get("occupancy", {}).values():
        if len(row) != 1 or not np.isclose(sum(row.values()), 1):
            parser.error("Resolve partial occupancies before screening")
    if np.any(parent.get_initial_charges()) or np.any(parent.get_initial_magnetic_moments()):
        parser.error("Use neutral, nonmagnetic input")
    bulk = parent.repeat(repeat)
    for key in ("spacegroup", "unit_cell", "occupancy"):
        bulk.info.pop(key, None)
    bulk.arrays.pop("spacegroup_kinds", None)
    args.outdir.mkdir(parents=True, exist_ok=True)
    calc = make_calculator(args.backend, args.model_path)
    bulk.calc = calc
    t0 = perf_counter()
    opt_bulk = BFGS(bulk, logfile=str(args.outdir / "bulk.log"))
    conv_bulk = opt_bulk.run(fmax=args.fmax, steps=args.steps)
    e_bulk = bulk.get_potential_energy()
    n_bulk = len(bulk)
    write(args.outdir / "bulk.extxyz", bulk)
    cell = (bulk.cell.array, bulk.get_scaled_positions(), bulk.numbers)
    symmetry = spglib.get_symmetry_dataset(cell, symprec=args.symprec)
    if symmetry is None:
        raise ValueError("Could not identify supercell symmetry")
    groups = {}
    for index, site in enumerate(symmetry.equivalent_atoms):
        if bulk[index].symbol == args.symbol:
            groups.setdefault(int(site), []).append(index)
    chosen = list(groups)[:args.sites]
    records = []
    for site in chosen:
        defect = bulk.copy()
        del defect[site]
        defect.calc = calc
        opt = BFGS(defect, logfile=str(args.outdir / f"vacancy-{site}.log"))
        converged = opt.run(fmax=args.fmax, steps=args.steps)
        e_def = defect.get_potential_energy()
        eligible = bool(conv_bulk and converged)
        e_form = None
        if eligible and args.chemical_potential is not None:
            e_form = float(e_def - e_bulk + args.chemical_potential)
        rec = {
            "backend": args.backend,
            "structure": args.structure.name,
            "site": site,
            "equivalent_sites": groups[site],
            "bulk_energy_eV": float(e_bulk),
            "defect_energy_eV": float(e_def),
            "relative_energy_eV": None,
            "n_bulk": n_bulk,
            "n_defect": len(defect),
            "bulk_converged": bool(conv_bulk),
            "defect_converged": bool(converged),
            "formation_energy_eV": e_form,
            "max_force_eV_A": float(np.linalg.norm(defect.get_forces(), axis=1).max()),
        }
        records.append(rec)
        write(args.outdir / f"vacancy-{site}.extxyz", defect)
    valid = [r for r in records if r["bulk_converged"] and r["defect_converged"]]
    if valid:
        minimum = min(r["defect_energy_eV"] for r in valid)
        for record in valid:
            record["relative_energy_eV"] = record["defect_energy_eV"] - minimum
    for record in records:
        print(json.dumps(record))
    result = {"records": records, "seconds": perf_counter() - t0, "species": args.symbol,
              "model": Path(args.model_path).name, "repeat": repeat, "charge": 0,
              "symprec_A": args.symprec, "distinct_sites": len(groups), "fmax_eV_A": args.fmax,
              "chemical_potential_eV": args.chemical_potential}
    (args.outdir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
