"""Build the public replay from an explicit set of assets and validated briefs."""

from pathlib import Path
from shutil import copyfile

from jinja2 import Environment, FileSystemLoader

from marketwise.library import samples
from marketwise.report import skill_label

ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    "geist.woff2",
    "geist-LICENSE.txt",
    "mark.svg",
    "globe.png",
    "workspace.css",
    "workspace.js",
    "pages.js",
)


def link(endpoint: str, **params) -> str:
    if endpoint == "static" and params["filename"] in ASSETS:
        return "static/" + params["filename"]
    if endpoint == "download":
        return f"{params['slug']}/brief.{params['fmt']}"
    if endpoint == "sample_brief":
        return f"{params['slug']}.html"
    raise ValueError(f"Unexpected server route {endpoint}")


def build(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("Use an empty directory to prevent publishing unrelated files.")
    env = Environment(loader=FileSystemLoader(ROOT / "marketwise/templates"), autoescape=True)
    env.filters["skill_label"] = skill_label
    env.globals["url_for"] = link
    template = env.get_template("index.html")
    saved = samples()
    # Keep one Austin route in the replay. The local app also has its older offline example.
    if "model-ambiguous" in saved:
        del saved["ambiguous"]
    (destination / ".nojekyll").touch()
    copyfile(ROOT / "marketwise/templates/walkthrough.html", destination / "walkthrough.html")
    for filename in ("walkthrough.mp4", "walkthrough.vtt"):
        copyfile(ROOT / filename, destination / filename)
    (destination / "static").mkdir()
    for asset in ASSETS:
        copyfile(ROOT / "marketwise/static" / asset, destination / "static" / asset)

    def render(name, **kwargs):
        html = template.render(pages=True, saved=saved, has_models="model-clear" in saved, **kwargs)
        (destination / f"{name}.html").write_text(html, encoding="utf-8")

    render("index")
    for slug, brief in saved.items():
        render(slug, brief=brief, sample=slug)
        folder = destination / slug
        folder.mkdir()
        (folder / "brief.md").write_text(brief.markdown(), encoding="utf-8")
        (folder / "brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
