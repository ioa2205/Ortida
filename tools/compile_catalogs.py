"""Compile authored draft translations to standard gettext .po/.mo, without system gettext.

Native-editor review is still required by ORT-106. This checks catalog completeness,
not linguistic quality. Only singular UI strings are used in this initial catalog.
"""
import ast
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def compile_catalogs():
    translations = json.loads((ROOT / "locale/messages.json").read_text(encoding="utf-8"))
    required = set()
    for source in (ROOT / "ortida/core").glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        required.update(node.args[0].value for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_" and node.args and isinstance(node.args[0], ast.Constant))
    missing = required - translations.keys()
    if missing:
        raise ValueError(f"Missing translations: {sorted(missing)}")
    for index, language in enumerate(("uz", "ru")):
        header = f"Project-Id-Version: Ortida 0.1\nLanguage: {language}\nContent-Type: text/plain; charset=UTF-8\nContent-Transfer-Encoding: 8bit\n"
        messages = {"": header}
        for original, values in translations.items():
            if not isinstance(values, list) or len(values) != 2 or not all(isinstance(v, str) and v.strip() for v in values):
                raise ValueError(f"Invalid translation: {original}")
            messages[original] = values[index]
        keys = sorted(messages)
        originals, translated = b"", b""
        original_index, translated_index = [], []
        data_offset = 28 + 16 * len(keys)
        for key in keys:
            encoded = key.encode("utf-8")
            original_index.extend((len(encoded), data_offset + len(originals)))
            originals += encoded + b"\0"
        for key in keys:
            encoded = messages[key].encode("utf-8")
            translated_index.extend((len(encoded), data_offset + len(originals) + len(translated)))
            translated += encoded + b"\0"
        folder = ROOT / "locale" / language / "LC_MESSAGES"
        folder.mkdir(parents=True, exist_ok=True)
        po = "# Authored draft translations. Native-editor sign-off pending.\n"
        po += "\n\n".join(f"msgid {json.dumps(key, ensure_ascii=False)}\nmsgstr {json.dumps(messages[key], ensure_ascii=False)}" for key in keys) + "\n"
        (folder / "django.po").write_text(po, encoding="utf-8")
        binary = struct.pack("<7I", 0x950412DE, 0, len(keys), 28, 28 + 8 * len(keys), 0, 0)
        binary += struct.pack(f"<{4 * len(keys)}I", *original_index, *translated_index) + originals + translated
        (folder / "django.mo").write_bytes(binary)
    print(f"Compiled {len(required)} UI messages in Uzbek Latin and Russian. Native review remains pending.")


if __name__ == "__main__":
    compile_catalogs()
