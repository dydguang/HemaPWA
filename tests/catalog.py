"""Check literal interface keys and positional substitutions without a browser."""
import json
import re
from pathlib import Path

src = Path(__file__).resolve().parents[1] / "frontend" / "src"
catalog = json.loads((src / "en.json").read_text(encoding="utf8"))
code = (src / "main.jsx").read_text(encoding="utf8")
keys = {json.loads(x) for x in re.findall(r'\bt\(("(?:[^"\\]|\\.)*")', code)}
assert not keys - catalog.keys(), sorted(keys - catalog.keys())
for key, value in catalog.items():
    assert value.strip() and key.count("{}") == value.count("{}"), key
print(f"{len(keys)} literal keys checked, {len(catalog)} translations")
