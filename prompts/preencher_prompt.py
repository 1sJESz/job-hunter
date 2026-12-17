"""Troca os {{MARCADORES}} do prompt pelos valores do seu .env.

Uso: python prompts/preencher_prompt.py .env prompts/prompt_maquina_candidaturas.md > meu_prompt.md
"""
import re
import sys


def ler_env(caminho):
    valores = {}
    for linha in open(caminho, encoding="utf-8"):
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            valores[chave.strip()] = valor.strip().strip('"').replace("\\\\", "\\")
    return valores


def preencher(texto, valores):
    faltando = sorted(set(re.findall(r"{{([A-Z_]+)}}", texto)) - set(valores))
    if faltando:
        sys.exit("Faltam no .env: " + ", ".join(faltando))
    return re.sub(r"{{([A-Z_]+)}}", lambda m: valores[m.group(1)], texto)


if __name__ == "__main__":
    print(preencher(open(sys.argv[2], encoding="utf-8").read(), ler_env(sys.argv[1])))
