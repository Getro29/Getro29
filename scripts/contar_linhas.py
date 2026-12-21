"""Conta as linhas de código (não vazias) por linguagem em todos os repositórios do perfil
e escreve a tabela no README.md, entre <!-- LINHAS:INICIO --> e <!-- LINHAS:FIM -->.

Roda pela GitHub Action .github/workflows/linhas.yml.
Com o secret LOC_TOKEN (token pessoal com leitura dos repositórios) conta também os privados;
sem ele, só os públicos. Forks e repositórios arquivados ficam de fora.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import urllib.request

USUARIO = os.environ.get("USUARIO", "Getro29")
TOKEN = os.environ.get("LOC_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
PRIVADOS = bool(os.environ.get("LOC_TOKEN"))
README = pathlib.Path(__file__).resolve().parent.parent / "README.md"
INICIO, FIM = "<!-- LINHAS:INICIO -->", "<!-- LINHAS:FIM -->"

LINGUAGENS = {
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".html": "HTML", ".htm": "HTML", ".astro": "Astro", ".vue": "Vue", ".svelte": "Svelte",
    ".css": "CSS", ".scss": "CSS", ".sass": "CSS", ".less": "CSS",
    ".sql": "SQL", ".prisma": "Prisma",
    ".py": "Python", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".c": "C", ".h": "C",
    ".cpp": "C++", ".hpp": "C++", ".go": "Go", ".rs": "Rust", ".php": "PHP", ".rb": "Ruby",
    ".swift": "Swift", ".dart": "Dart", ".lua": "Lua", ".gd": "GDScript",
    ".sh": "Shell", ".ps1": "PowerShell",
}
ICONES = {
    "TypeScript": "ts", "JavaScript": "js", "HTML": "html", "CSS": "css", "SQL": "postgres", "Python": "py",
    "Astro": "astro", "Vue": "vue", "Svelte": "svelte", "Prisma": "prisma", "Java": "java", "Kotlin": "kotlin",
    "C#": "cs", "C": "c", "C++": "cpp", "Go": "go", "Rust": "rust", "PHP": "php", "Ruby": "ruby",
    "Swift": "swift", "Dart": "dart", "Lua": "lua", "GDScript": "godot", "Shell": "bash", "PowerShell": "powershell",
}
# Pastas e arquivos gerados ou de terceiros, que não são código escrito à mão.
IGNORAR_PASTAS = {".git", "node_modules", "dist", "build", "out", ".next", ".astro", ".vercel", ".svelte-kit",
                  "coverage", "vendor", ".cache", "__pycache__", ".venv", "venv", ".turbo", ".wrangler", ".claude"}
IGNORAR_SUFIXOS = (".min.js", ".min.css", ".d.ts", ".map", "-lock.json", ".lock")


def api(caminho):
    req = urllib.request.Request(f"https://api.github.com{caminho}", headers={"Accept": "application/vnd.github+json", "User-Agent": "contador-linhas"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def repositorios():
    repos, pagina = [], 1
    while True:
        if PRIVADOS:
            lote = api(f"/user/repos?per_page=100&page={pagina}&affiliation=owner&visibility=all")
        else:
            lote = api(f"/users/{USUARIO}/repos?per_page=100&page={pagina}&type=owner")
        repos += lote
        if len(lote) < 100:
            break
        pagina += 1
    return [r for r in repos if not r["fork"] and not r.get("archived")]


def contar(pasta, totais):
    for raiz, dirs, arquivos in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in IGNORAR_PASTAS]
        for nome in arquivos:
            if nome.endswith(IGNORAR_SUFIXOS):
                continue
            ling = LINGUAGENS.get(pathlib.Path(nome).suffix.lower())
            if not ling:
                continue
            try:
                with open(os.path.join(raiz, nome), encoding="utf-8", errors="ignore") as f:
                    linhas = sum(1 for l in f if l.strip())
            except OSError:
                continue
            totais[ling] = totais.get(ling, 0) + linhas


def tabela(totais, n_repos):
    itens = sorted(totais.items(), key=lambda x: -x[1])[:8]
    total = sum(totais.values())
    maior = itens[0][1] if itens else 1
    fmt = lambda n: f"{n:,}".replace(",", ".")
    linhas = ["| | Linguagem | Linhas | |", "|:-:|:--|--:|:--|"]
    for ling, n in itens:
        cheio = max(1, round(n / maior * 10))
        icone = ICONES.get(ling)
        img = f'<img src="https://skillicons.dev/icons?i={icone}" height="20" />' if icone else ""
        linhas.append(f"| {img} | **{ling}** | {fmt(n)} | `{'█' * cheio}{'░' * (10 - cheio)}` {n / total * 100:.0f}% |")
    escopo = "públicos e privados" if PRIVADOS else "públicos"
    linhas.append("")
    linhas.append(f"<sub>**{fmt(total)} linhas** de código em {n_repos} repositórios ({escopo}), "
                  "sem contar linhas vazias, dependências e arquivos gerados. Atualizado toda semana.</sub>")
    return "\n".join(linhas)


def main():
    repos = repositorios()
    totais = {}
    with tempfile.TemporaryDirectory() as tmp:
        for r in repos:
            destino = os.path.join(tmp, r["name"])
            url = r["clone_url"]
            if TOKEN and r.get("private"):
                url = url.replace("https://", f"https://x-access-token:{TOKEN}@")
            ok = subprocess.run(["git", "clone", "--depth", "1", "--quiet", url, destino],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
            if ok:
                contar(destino, totais)
            print(f"{'ok ' if ok else 'erro'} {r['name']}", file=sys.stderr)
    texto = README.read_text(encoding="utf-8")
    a, b = texto.index(INICIO) + len(INICIO), texto.index(FIM)
    README.write_text(texto[:a] + "\n" + tabela(totais, len(repos)) + "\n" + texto[b:], encoding="utf-8")


if __name__ == "__main__":
    main()
