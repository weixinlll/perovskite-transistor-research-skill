"""Worker for compare_frames.py. Run in the selected model's own environment."""
import argparse
import os
from importlib.metadata import version
from pathlib import Path

from ase.io import write

from run_model import MODEL_FILES, calculator, read_structure


PACKAGES = {"mattersim": "mattersim", "dpa4": "deepmd-kit", "mace": "mace-torch"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=PACKAGES)
    parser.add_argument("output", type=Path)
    parser.add_argument("frames", type=Path, nargs=2)
    args = parser.parse_args()
    root = Path(os.environ.get("ATOMISTIC_ROOT") or Path(__file__).resolve().parents[3])
    calc = calculator(args.model, root, threads=4)
    for label, path in zip(("A", "B"), args.frames):
        atoms = read_structure(path, example=False)
        atoms.calc = calc
        atoms.info.update(
            checkpoint=MODEL_FILES[args.model],
            backend_version=version(PACKAGES[args.model]),
            ase_version=version("ase"),
        )
        energy = atoms.get_potential_energy()
        atoms.get_forces(apply_constraint=False)
        print(f"{label} {path} {energy:.10f} eV", flush=True)
        write(args.output / f"{args.model}-{label}.extxyz", atoms)


if __name__ == "__main__":
    main()
