"""Contact-aware charge-sheet calculation for a p-channel TFT. Biases are magnitudes."""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Device:
    width_um: float
    length_um: float
    ci_nf_cm2: float
    mu_cm2_Vs: float
    threshold_V: float
    contact_pair_ohm_cm: float
    exponent: float = 1.0
    reference_V: float = 40.0

    def __post_init__(self):
        if not np.isfinite(list(asdict(self).values())).all():
            raise ValueError("Non-finite device parameter")
        if min(self.width_um, self.length_um, self.ci_nf_cm2, self.mu_cm2_Vs, self.reference_V) <= 0:
            raise ValueError("Positive geometry, capacitance, mobility and reference voltage required")
        if min(self.contact_pair_ohm_cm, self.exponent) < 0:
            raise ValueError("Contact resistance and exponent must be nonnegative")

    @property
    def geometry(self):
        return self.width_um / self.length_um * self.ci_nf_cm2 * 1e-9

    def resistance(self, gate):
        """Total series resistance in ohms, split equally between source and drain."""
        return self.contact_pair_ohm_cm / (self.width_um * 1e-4) * (
            (self.reference_V + 1) / (gate + 1)
        ) ** self.exponent

    def current(self, gate, drain, shift=0.0):
        """Return |Id| in A and saturation mask. No leakage or subthreshold model."""
        gate, drain = np.broadcast_arrays(np.asarray(gate, float), np.asarray(drain, float))
        if not np.isfinite(gate).all() or not np.isfinite(drain).all() or not np.isfinite(shift).all():
            raise ValueError("Non-finite bias or threshold shift")
        if np.any(gate < 0) or np.any(drain < 0):
            raise ValueError("Use -VGS and -VDS in the nonnegative quadrant")
        u = np.maximum(gate - self.threshold_V - shift, 0)
        k = self.mu_cm2_Vs * self.geometry
        r = self.resistance(gate)
        # Exact solution of the intrinsic square law with a series drop I*R/2 on each side.
        sat = 2 * k * (u / (1 + np.sqrt(1 + k * r * u))) ** 2
        in_sat = drain >= u + r * sat / 2
        conductance = k * np.maximum(u - drain / 2, 0)
        linear = conductance * drain / (1 + conductance * r)
        return np.where(in_sat, sat, linear), in_sat & (u > 0)

    def extract(self, gate, drain, window):
        current, saturated = self.current(gate, drain)
        mask = (gate >= window[0]) & (gate <= window[1])
        if mask.sum() < 3 or np.any(current[mask] <= 0):
            raise ValueError("Fit window needs at least three conducting points")
        slope, intercept = np.polyfit(gate[mask], np.sqrt(current[mask]), 1)
        if slope <= 0:
            raise ValueError("Expected increasing current magnitude")
        at_zero, at_max = self.current([0, gate.max()], drain)[0]
        chord = (np.sqrt(at_max) - np.sqrt(at_zero)) / gate.max()
        result = {
            "apparent_cm2_Vs": float(2 * slope**2 / self.geometry),
            "endpoint_cm2_Vs": float(2 * chord**2 / self.geometry),
            "fit_threshold_magnitude_V": float(-intercept / slope),
            "on_mA": float(1e3 * at_max),
            "power_mW": float(1e3 * at_max * drain),
            "saturated_points": int(np.count_nonzero(saturated & mask)),
            "window_points": int(mask.sum()),
        }
        valid = saturated & mask
        if valid.sum() >= 3:
            slope_sat = np.polyfit(gate[valid], np.sqrt(current[valid]), 1)[0]
            result["saturation_only_cm2_Vs"] = float(2 * slope_sat**2 / self.geometry)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=float, required=True, help="um")
    parser.add_argument("--length", type=float, required=True, help="um")
    parser.add_argument("--ci", type=float, required=True, help="nF/cm^2")
    parser.add_argument("--mu", type=float, required=True, help="channel mobility, cm^2/(V s)")
    parser.add_argument("--threshold", type=float, required=True, help="threshold on -VGS axis, V")
    parser.add_argument("--pair", type=float, required=True, help="width-normalized contact pair, ohm cm")
    parser.add_argument("--exponent", type=float, default=1)
    parser.add_argument("--drain", type=float, default=40, help="positive magnitude, V")
    parser.add_argument("--gate-max", type=float, default=40, help="also contact reference bias, V")
    parser.add_argument("--fit-min", type=float, default=5)
    parser.add_argument("--output", type=Path, required=True, help="new results directory")
    args = parser.parse_args()
    device = Device(args.width, args.length, args.ci, args.mu, args.threshold, args.pair,
                    args.exponent, args.gate_max)
    gate = np.linspace(0, args.gate_max, 81)
    current, saturated = device.current(gate, args.drain)
    result = device.extract(gate, args.drain, (args.fit_min, args.gate_max))
    report = {"device": asdict(device), "drain_magnitude_V": args.drain,
              "fit_min_V": args.fit_min, "simulation": result}
    args.output.mkdir(parents=True, exist_ok=False)
    np.savetxt(args.output / "transfer.csv", np.column_stack((-gate, -current, saturated)),
               delimiter=",", header="VGS_V,ID_A,in_saturation", comments="")
    (args.output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
