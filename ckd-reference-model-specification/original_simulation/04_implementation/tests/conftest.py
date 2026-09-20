from __future__ import annotations
import json
from pathlib import Path
import pytest, yaml

PACKAGE = Path(__file__).resolve().parents[2]

@pytest.fixture(scope="session")
def model_cfg():
    return yaml.safe_load((PACKAGE / "03_protocol" / "model_definitions.yaml").read_text())

@pytest.fixture(scope="session")
def targets():
    return json.loads((PACKAGE / "02_empirical" / "empirical_calibration_targets_v1.0.json").read_text())

@pytest.fixture(scope="session")
def base_params():
    return {"lambda":0.8,"gamma":0.5,"beta":0.4,"theta_age":0.2,"theta_sex":0.1,
            "rho_P":0.0,"rho_ZS":0.0,"rho_W":0.8,"n_proxy":10,"n_noise":34,"tau_U":0.0}

from pathlib import Path
import pytest

@pytest.fixture(scope="session")
def package_root() -> Path:
    return Path(__file__).resolve().parents[2]
