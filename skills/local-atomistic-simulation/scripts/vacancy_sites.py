"""Enumerate neutral vacancy starting structures in a specified periodic supercell."""
import argparse
import json
from pathlib import Path

import numpy as np
import spglib
from ase.io import write

from run_model import read_structure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("structure", type=Path, help="Ordered bulk, e.g. a relaxed extxyz")
    parser.add_argument("--element", required=True, help="Element to remove, e.g. I or Sn")
    parser.add_argument("--repeat", type=int, nargs=3, required=True)
    parser.add_argument("--symprec", type=float, default=0.01, help="spglib tolerance in angstrom")
    parser.add_argument("--output", type=Path, required=True, help="New directory")
    args = parser.parse_args()
    if min(args.repeat) < 1 or not np.isfinite(args.symprec) or args.symprec <= 0:
        parser.error("Positive repeats and symmetry tolerance required")
    atoms = read_structure(args.structure, example=False)
    if not atoms.pbc.all() or atoms.constraints or args.element not in atoms.symbols:
        parser.error("Expected an unconstrained 3D bulk structure containing the requested element")
    if np.any(atoms.get_initial_charges()) or np.any(atoms.get_initial_magnetic_moments()):
        parser.error("Only neutral, nonmagnetic geometry screening is supported")
    bulk = atoms.repeat(tuple(args.repeat))
    # Parent CIF space group and split-site occupancies do not describe a vacancy.
    for key in ("spacegroup", "unit_cell", "occupancy"):
        bulk.info.pop(key, None)
    bulk.arrays.pop("spacegroup_kinds", None)
    scaled = bulk.get_scaled_positions()
    cell = (bulk.cell.array, scaled, bulk.numbers)
    symmetry = spglib.get_symmetry_dataset(cell, symprec=args.symprec)
    if symmetry is None:
        parser.error("spglib could not determine the supercell symmetry")
    groups = {}
    for index, representative in enumerate(symmetry.equivalent_atoms):
        if bulk[index].symbol == args.element:
            groups.setdefault(int(representative), []).append(index)

    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "bulk.extxyz", bulk)
    records = []
    for index, members in groups.items():
        vacancy = bulk.copy()
        del vacancy[index]
        filename = f"V_{args.element}_{index}.extxyz"
        write(args.output / filename, vacancy)
        records.append({
            "file": filename, "removed_bulk_index": index,
            "fractional_position": scaled[index].tolist(),
            "equivalent_bulk_indices": members, "multiplicity": len(members),
        })
    manifest = {
        "source": str(args.structure.resolve()), "repeat": args.repeat,
        "bulk_formula": bulk.get_chemical_formula(), "element": args.element,
        "charge": 0, "index_base": 0, "symprec_A": args.symprec,
        "spglib_version": spglib.__version__, "spacegroup": symmetry.international,
        "sites": records,
    }
    (args.output / "sites.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"{len(bulk)} atoms, {symmetry.international}, {len(groups)} distinct {args.element} sites")
    for record in records:
        print(f"{record['file']}  multiplicity {record['multiplicity']}")


if __name__ == "__main__":
    main()
