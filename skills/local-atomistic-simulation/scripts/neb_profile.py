"""Audit discrete NEB image energies, including the local pilot JSON format."""
import argparse
import json
import math
from pathlib import Path


def profile(data):
    energies = data["relative_energies_eV"]
    if len(energies) < 3 or not all(math.isfinite(e) for e in energies):
        raise ValueError("Need at least three finite image energies including both endpoints")
    peak = max(energies)
    reaction = energies[-1] - energies[0]
    result = {
        "images_including_endpoints": len(energies),
        "highest_image_index_zero_based": energies.index(peak),
        "reaction_eV": reaction,
        "discrete_forward_eV": peak - energies[0],
        "discrete_reverse_eV": peak - energies[-1],
        "scope": "image energies only; convergence and path geometry require separate checks",
    }
    notes = []
    if peak in (energies[0], energies[-1]):
        notes.append("Highest image is an endpoint. No resolved interior peak.")
    if min(energies[1:-1]) < min(energies[0], energies[-1]):
        notes.append("Interior minimum below both endpoints. Inspect intermediates and endpoints.")
    if "reverse_barrier_eV" in data:
        reverse = data["reverse_barrier_eV"]
        if math.isclose(reverse, reaction, abs_tol=1e-6) and not math.isclose(
                reverse, result["discrete_reverse_eV"], abs_tol=1e-6):
            notes.append("Stored reverse_barrier_eV matches reaction energy. Check ASE get_barrier().")
        if "forward_barrier_eV" in data and not math.isclose(
                data["forward_barrier_eV"] - reverse, reaction, abs_tol=1e-6):
            notes.append("Stored forward minus reverse disagrees with endpoint energy difference.")
    result["review"] = notes
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json_file", type=Path, help="JSON with relative_energies_eV in path order")
    args = parser.parse_args()
    data = json.loads(args.json_file.read_text(encoding="utf-8-sig"))
    print(json.dumps(profile(data), indent=2, allow_nan=False))
