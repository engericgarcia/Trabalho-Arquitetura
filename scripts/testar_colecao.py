"""Roda a coleção do Thunder Client pelo terminal e confere o status de cada resposta.

Útil para conferir se tudo funciona (localmente ou no Render) antes da demonstração.

Uso (na raiz do projeto, com os 4 serviços ligados):
    python scripts/testar_colecao.py
    python scripts/testar_colecao.py --pasta Integrações
    python scripts/testar_colecao.py --ambiente thunder-client/thunder-environment_AdotaPet-Render.json --timeout 90
"""
import argparse
import json
import re
import sys
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
COLECAO = RAIZ / "thunder-client" / "thunder-collection_AdotaPet.json"
AMBIENTE = RAIZ / "thunder-client" / "thunder-environment_AdotaPet-Local.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ambiente", default=str(AMBIENTE), help="arquivo de ambiente do Thunder Client")
    parser.add_argument("--pasta", help="roda só as pastas cujo nome contém este texto")
    parser.add_argument("--timeout", type=float, default=30, help="segundos de espera por resposta")
    parser.add_argument("--detalhes", action="store_true", help="mostra o corpo de cada resposta")
    args = parser.parse_args()

    colecao = json.loads(COLECAO.read_text(encoding="utf-8"))
    ambiente = json.loads(Path(args.ambiente).read_text(encoding="utf-8"))
    variaveis = {v["name"]: v["value"].rstrip("/") for v in ambiente["variables"]}

    def trocar(texto):
        return re.sub(r"\{\{(\w+)\}\}", lambda m: variaveis[m.group(1)], texto)

    falhas = total = 0
    for pasta in sorted(colecao["folders"], key=lambda p: p["sortNum"]):
        if args.pasta and args.pasta.lower() not in pasta["name"].lower():
            continue
        print(f"\n== {pasta['name']} ==")
        itens = [r for r in colecao["requests"] if r["containerId"] == pasta["_id"]]
        for req in sorted(itens, key=lambda r: r["sortNum"]):
            esperado = int(next(t["value"] for t in req["tests"] if t["type"] == "res-code"))
            corpo = json.loads(req["body"]["raw"]) if req.get("body") else None
            total += 1
            try:
                resposta = requests.request(req["method"], trocar(req["url"]), json=corpo, timeout=args.timeout)
                obtido = resposta.status_code
            except requests.exceptions.RequestException as erro:
                obtido, resposta = f"erro: {erro.__class__.__name__}", None
            ok = obtido == esperado
            falhas += not ok
            print(f"  {'OK ' if ok else 'XX '} {obtido!s:>3} (esperado {esperado})  {req['name']}")
            if resposta is not None and (args.detalhes or not ok) and resposta.text:
                print("       ", resposta.text.strip().replace("\n", "\n        ")[:1500])

    print(f"\n{total - falhas}/{total} requisições com o status esperado.")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
