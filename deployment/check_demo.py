"""Prepara dados numa API privada ou valida as duas APIs da demonstração."""
import argparse
import getpass
import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

PROJECT = "Demonstração TCC"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(base, path, *, method="GET", data=None, token=None, headers=None, expected=200):
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
    body = json.dumps(data).encode() if data is not None else None
    req = Request(base + path, data=body, headers=headers, method=method)
    try:
        response = build_opener(NoRedirect).open(req, timeout=100)
    except HTTPError as error:
        response = error
    with response:
        if response.status != expected:
            raise RuntimeError(f"{method} {path}: HTTP {response.status}, esperado {expected}")
        payload = response.read()
        if payload and response.headers.get_content_type() == "application/json":
            return response.headers, json.loads(payload)
        return response.headers, payload


def login(base, email, password, headers=None):
    _, data = request(base, "/auth/login", method="POST",
                      data={"email": email, "senha": password}, headers=headers)
    return data["accessToken"]


def secret(name, prompt):
    return os.environ.get(name) or getpass.getpass(prompt)


def seed(base, email):
    url = urlsplit(base)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("A preparação exige uma API HTTP privada em loopback.")
    token = login(base, os.environ.get("TASKMGR_SEED_ADMIN_EMAIL", "gestor@example.test"),
                  secret("TASKMGR_SEED_ADMIN_PASSWORD", "Senha do gestor local: "))
    _, existing = request(base, "/projetos?tamanho=100", token=token)
    if any(project["nome"] == PROJECT for project in existing["itens"]):
        raise RuntimeError("O projeto de demonstração já existe. Confira os dados antes de repetir.")
    _, user = request(base, "/responsaveis", method="POST", token=token, expected=201,
                      data={"nome": "Banca avaliadora", "email": email, "papel": "Usuario",
                            "senha": secret("TASKMGR_SEED_DEMO_PASSWORD", "Senha da conta Usuário: ")})
    _, project = request(base, "/projetos", method="POST", token=token, expected=201,
                         data={"nome": PROJECT, "descricao": "Projeto fictício para a banca."})
    for title in ("Revisar a documentação", "Organizar a demonstração"):
        _, task = request(base, "/tarefas", method="POST", token=token, expected=201,
                          data={"projetoId": project["id"], "titulo": title,
                                "descricao": "Atividade fictícia para testar o fluxo de tarefas."})
        request(base, f"/tarefas/{task['id']}/responsavel", method="PUT", token=token,
                data={"responsavelId": user["id"], "versao": task["versao"]})
    print("Projeto e tarefas criados e atribuídos à conta Usuário.")


def origin(value, scheme):
    parsed = urlsplit(value)
    if parsed.scheme != scheme or not parsed.hostname or value != f"{scheme}://{parsed.netloc}" or parsed.username is not None:
        raise RuntimeError(f"Informe uma origem {scheme.upper()} sem caminho nem credenciais.")
    return value


def wait_for_health(base):
    for attempt in range(3):
        try:
            request(base, "/health/live")
            return
        except (RuntimeError, URLError, OSError):
            if attempt == 2:
                raise
            print("API iniciando, aguardando para repetir o health check.", flush=True)
            time.sleep(5)


def smoke(web, targets, local_http=False, write=False):
    scheme = "http" if local_http else "https"
    origin(web, "https")
    tokens = []
    for name, base, email, password in targets:
        origin(base, scheme)
        wait_for_health(base)
        request(base, "/health")
        preflight = {"Access-Control-Request-Method": "POST",
                     "Access-Control-Request-Headers": "content-type,authorization"}
        cors = {"Origin": web}
        headers, _ = request(base, "/auth/login", method="OPTIONS", headers=preflight | cors,
                             expected=204)
        if headers.get("Access-Control-Allow-Origin") != web:
            raise RuntimeError(f"{name}: CORS da Vercel não autorizado")
        headers, _ = request(base, "/auth/login", method="OPTIONS",
                             headers=preflight | {"Origin": "https://rejeitar.invalid"}, expected=204)
        if headers.get("Access-Control-Allow-Origin"):
            raise RuntimeError(f"{name}: CORS liberado para origem indevida")
        token = login(base, email, password, cors)
        tokens.append(token)
        request(base, "/projetos", expected=401)
        request(base, "/projetos", method="POST", data={"nome": "Bloqueado"}, token=token, expected=403)
        _, projects = request(base, "/projetos?tamanho=100", token=token)
        project = next(project for project in projects["itens"] if project["nome"] == PROJECT)
        _, tasks = request(base, f"/tarefas?projetoId={project['id']}", token=token)
        if len(tasks["itens"]) < 2:
            raise RuntimeError(f"{name}: tarefas de demonstração ausentes")
        if write:
            task = next(task for task in tasks["itens"] if task["titulo"] == "Revisar a documentação")
            path = f"/tarefas/{task['id']}"
            data = {"titulo": task["titulo"], "descricao": "Alteração temporária do smoke test.",
                    "versao": task["versao"]}
            _, updated = request(base, path, method="PUT", token=token, data=data)
            request(base, path, method="PUT", token=token,
                    data=data | {"descricao": task["descricao"], "versao": updated["versao"]})
        print(f"{name}: saúde, CORS, autenticação, permissões, projetos e tarefas OK.")
    for (_, base, *_), foreign_token in zip(targets, reversed(tokens)):
        request(base, "/projetos", token=foreign_token, expected=401)
    if not local_http:
        headers, _ = request(web, "/projetos/rota-direta")
        if headers.get_content_type() != "text/html":
            raise RuntimeError("O fallback SPA não retornou HTML.")
    print("Isolamento dos JWTs OK.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    seed_parser = commands.add_parser("seed")
    seed_parser.add_argument("url")
    seed_parser.add_argument("email")
    smoke_parser = commands.add_parser("smoke")
    smoke_parser.add_argument("--local-http", action="store_true")
    smoke_parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.command == "seed":
        seed(args.url, args.email)
        return
    targets = [
        (name, os.environ[f"TASKMGR_{name}_URL"], os.environ[f"TASKMGR_{name}_DEMO_EMAIL"],
         secret(f"TASKMGR_{name}_DEMO_PASSWORD", f"Senha da conta {name}: "))
        for name in ("MVC", "CLEAN")
    ]
    if args.local_http and any(urlsplit(target[1]).hostname not in {"localhost", "127.0.0.1", "::1"}
                               for target in targets):
        raise RuntimeError("--local-http é exclusivo para loopback.")
    smoke(os.environ["TASKMGR_WEB_URL"], targets, args.local_http, args.write)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, RuntimeError, URLError, OSError, ValueError, StopIteration) as error:
        print(f"Falha de validação ({type(error).__name__}). {error}", file=sys.stderr)
        sys.exit(1)
