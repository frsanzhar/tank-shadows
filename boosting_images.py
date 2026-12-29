"""Apply the original Cushing measurements to the 2026 image windows."""
from cushing_images import ROOT, records
from fusion_images import OUT as PREVIOUS, extend_optical, extend_radar

OUT = ROOT.parent / "boosting"


if __name__ == "__main__":
    tanks = records(ROOT / "tanks.csv")
    extend_radar(tanks, OUT, PREVIOUS / "s1")
    extend_optical(tanks, OUT, PREVIOUS / "s2")
