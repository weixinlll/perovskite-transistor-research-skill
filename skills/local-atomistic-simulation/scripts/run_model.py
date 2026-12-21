import argparse
import os
from pathlib import Path

import numpy as np
from ase.filters import FrechetCellFilter
from ase.io import read, write
from ase.io.cif import parse_cif
from ase.optimize import BFGS


MODEL_FILES = {
    "mace": "mace-mpa-0-medium.model",
    "dpa4": "DPA4-Neo-OMat24-v20260805.pt",
    "mattersim": "mattersim-v1.0.0-1M.pth",
    "grace": "grace-pero",
}


def read_structure(path, example):
    if path.suffix.lower() != ".cif":
        return read(path)

    with path.open("rb") as source:
        block = next(parse_cif(source))
    atoms = block.get_atoms()
    occupancies = np.asarray(block.get("_atom_site_occupancy", []), dtype=float)
    if not occupancies.size or np.allclose(occupancies, 1):
        return atoms
    if not example:
        raise SystemExit("This CIF has partial occupancies. Supply a resolved structure.")

    # This CIF lists split sites A and B. Retain the experimentally predominant sites.
    atoms = atoms[occupancies[atoms.get_array("spacegroup_kinds")] >= 0.5]
    if atoms.symbols.formula.count() != {"Cs": 4, "I": 12, "Sn": 4}:
        raise SystemExit("Unexpected composition after resolving the example's split sites.")
    return atoms


def calculator(backend, root, threads):
    model_path = str(root / "models" / MODEL_FILES[backend])
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
    os.environ.setdefault("OMP_NUM_THREADS", str(threads))
    os.environ.setdefault("TF_NUM_INTRAOP_THREADS", str(threads))
    os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
    if backend in {"mace", "dpa4", "mattersim"}:
        import torch

        torch.set_num_threads(threads)
    if backend == "mace":
        from mace.calculators import mace_mp

        return mace_mp(
            model=model_path,
            device="cpu",
            default_dtype="float64",
        )
    if backend == "dpa4":
        from deepmd.calculator import DP

        return DP(model=model_path)
    if backend == "mattersim":
        from mattersim.forcefield import MatterSimCalculator

        return MatterSimCalculator.from_checkpoint(
            load_path=model_path,
            device="cpu",
        )
    from tensorpotential.calculator import TPCalculator

    return TPCalculator(model=model_path)


def main():
    root = Path(os.environ.get("ATOMISTIC_ROOT") or Path(__file__).resolve().parents[3])
    parser = argparse.ArgumentParser(description="Run a local atomistic model on CPU.")
    parser.add_argument("--backend", choices=("mace", "dpa4", "mattersim", "grace"), default="mace")
    parser.add_argument("--structure", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--fmax", type=float, default=0.05)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--relax-cell", action="store_true")
    args = parser.parse_args()
    if args.steps < 0 or args.fmax <= 0 or args.threads < 1:
        parser.error("Provide nonnegative steps, positive fmax and at least one thread.")

    structure = args.structure or root / "benchmark" / "CsSnI3-COD4117959.cif"
    atoms = read_structure(structure, example=args.structure is None)
    if args.relax_cell and not atoms.pbc.all():
        parser.error("Cell relaxation requires three-dimensional periodicity.")

    atoms.calc = calculator(args.backend, root, args.threads)

    initial_energy = atoms.get_potential_energy()
    initial_force = np.linalg.norm(atoms.get_forces(), axis=1).max()
    target = FrechetCellFilter(atoms) if args.relax_cell else atoms
    opt = BFGS(target, logfile=None)
    converged = opt.run(fmax=args.fmax, steps=args.steps)
    energy = atoms.get_potential_energy()
    max_force = np.linalg.norm(atoms.get_forces(), axis=1).max()

    print(f"{atoms.get_chemical_formula()} | {len(atoms)} atoms | {args.backend} | CPU")
    print(f"Energy {initial_energy:.6f} -> {energy:.6f} eV")
    print(f"Max atomic force {initial_force:.6f} -> {max_force:.6f} eV/angstrom")
    print(f"Steps {opt.nsteps} | converged {converged} | target fmax {args.fmax:g}")
    if atoms.pbc.any():
        print(f"Cell lengths (angstrom): {atoms.cell.lengths()}")
    if args.output:
        write(args.output, atoms)


if __name__ == "__main__":
    main()
