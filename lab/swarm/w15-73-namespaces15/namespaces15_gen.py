"""Regenera namespaces15_matriz.json + fixtures/ deterministicamente."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from namespaces15_policy import build_fixtures, build_matriz  # noqa: E402


def main():
    aqui = Path(__file__).resolve().parent
    (aqui / "namespaces15_matriz.json").write_text(
        json.dumps(build_matriz(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    fixtures = aqui / "fixtures"
    fixtures.mkdir(exist_ok=True)
    for nome, doc in sorted(build_fixtures().items()):
        (fixtures / (nome + ".json")).write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print("matriz + %d fixtures regeneradas" % len(build_fixtures()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
