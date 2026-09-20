from __future__ import annotations
import argparse
from pathlib import Path
from ckd_sim.scenarios import build_registry_from_package, write_registry


def main(package: Path) -> None:
    scenarios = build_registry_from_package(package)
    out = package / "03_protocol/scenario_registry_v1.2.0.csv"
    write_registry(out, scenarios)
    print(f"wrote {len(scenarios)} scenarios to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    args = parser.parse_args()
    main(args.package)
