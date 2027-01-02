"""Create a single-file, read-only console preview from the built UI."""
import base64
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
dist = ROOT / "dist"
js, = (dist / "assets").glob("*.js")
css, = (dist / "assets").glob("*.css")
data = (dist / "assessments.json").read_text(encoding="utf-8").replace("<", "\\u003c")
script = js.read_text(encoding="utf-8").replace("</script", "<\\/script")
digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
notices = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "third-party-licenses").glob("*.txt")))
notices = notices.replace("--", "- -")
page = (
    '<!doctype html><html lang="en" data-theme="dark"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    + f"""<meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'; object-src 'none'">"""
    '<title>FabricWise — Offline Console Preview</title><!-- Third-party license notices\n' + notices + '\n--><style>'
    + css.read_text(encoding="utf-8") + '</style></head><body><div id="root"></div>'
    + '<script type="application/json" id="fabricwise-data">' + data + '</script>'
    + '<script type="module">' + script + '</script></body></html>'
)
(ROOT / "FabricWise_Console_Preview.html").write_text(page, encoding="utf-8")
