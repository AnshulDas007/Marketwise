from pathlib import Path

from .report import MarketBrief

ROOT = Path(__file__).resolve().parents[1] / "samples"
OFFLINE = ROOT / "offline"


def samples() -> dict[str, MarketBrief]:
    paths = {name: OFFLINE / name for name in ("clear", "ambiguous", "houston", "dallas")}
    generated = ROOT / "generated"
    if generated.is_dir():
        paths = {
            "model-clear": generated / "clear",
            "model-ambiguous": generated / "ambiguous",
            **paths,
        }
    return {
        slug: MarketBrief.model_validate_json((folder / "brief.json").read_bytes())
        for slug, folder in paths.items()
    }
