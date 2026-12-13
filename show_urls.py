#!/usr/bin/env python3
import json
import shutil
import subprocess
import sys

PUBLIC_URLS = [
    ("Frontend", "https://app.localhost/"),
    ("API", "https://api.localhost/"),
    ("Traefik Dashboard", "http://localhost:8080/dashboard/"),
    ("Prometheus", "https://prometheus.localhost/"),
    ("Grafana", "https://grafana.localhost/"),
    ("RabbitMQ Management", "https://rabbitmq.localhost/"),
]

SERVICE_URLS = {
    "auth-service": (
        "https://api.localhost/api/v1/auth",
        "https://docs-auth.localhost/docs",
    ),
    "market-service": (
        "https://api.localhost/api/v1/market",
        "https://docs-market.localhost/docs",
    ),
    "fundamental-service": (
        "https://api.localhost/api/v1/fundamental",
        "https://docs-fundamental.localhost/docs",
    ),
    "technical-service": (
        "https://api.localhost/api/v1/technical",
        "https://docs-technical.localhost/docs",
    ),
    "portfolio-service": (
        "https://api.localhost/api/v1/portfolio",
        "https://docs-portfolio.localhost/docs",
    ),
    "notification-service": (
        "https://api.localhost/ws",
        "https://docs-notification.localhost/docs",
    ),
    "forecast-service": (
        "https://api.localhost/api/v1/forecast",
        "https://api.localhost/api/v1/forecast/docs",
    ),
    "frontend": ("https://app.localhost/", None),
    "traefik": ("http://localhost:8080/dashboard/", None),
    "timescaledb": ("postgresql://timescaledb:5432", None),
    "redis": ("redis://redis:6379", None),
    "rabbitmq": ("https://rabbitmq.localhost/", None),
    "redis-exporter": ("http://redis-exporter:9121/metrics", None),
    "postgres-exporter": ("http://postgres-exporter:9187/metrics", None),
    "prometheus": ("https://prometheus.localhost/", None),
    "grafana": ("https://grafana.localhost/", None),
}


def run_compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(message or "docker compose failed")
    return result.stdout


def compose_services() -> list[str]:
    output = run_compose("config", "--services")
    return sorted(line.strip() for line in output.splitlines() if line.strip())


def compose_status() -> dict[str, dict[str, str]]:
    output = run_compose("ps", "--format", "json").strip()
    if not output:
        return {}
    try:
        parsed = json.loads(output)
        rows = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        rows = [json.loads(line) for line in output.splitlines() if line.strip()]
    return {row.get("Service", ""): row for row in rows if row.get("Service")}


def print_public_urls() -> None:
    print("Публичные URL")
    print("-------------")
    for name, url in PUBLIC_URLS:
        print(f"{name:<22} {url}")


def print_services(services: list[str], statuses: dict[str, dict[str, str]]) -> None:
    print("\nКонтейнеры, API и Swagger")
    print("-------------------------")
    print("Swagger через Traefik на поддоменах docs-*.localhost.")
    print("Добавьте в /etc/hosts:")
    print("  127.0.0.1 docs-auth.localhost docs-market.localhost docs-fundamental.localhost")
    print("  127.0.0.1 docs-technical.localhost docs-portfolio.localhost docs-notification.localhost")
    for service in services:
        row = statuses.get(service, {})
        state = row.get("State") or "not running"
        status = row.get("Status") or "-"
        container = row.get("Name") or "-"
        api_url, swagger_url = SERVICE_URLS.get(service, ("-", None))

        print(f"\n{service}")
        print(f"  state:     {state} ({status})")
        print(f"  container: {container}")
        print(f"  url:       {api_url}")
        print(f"  swagger:   {swagger_url or '-'}")


def main() -> int:
    if not shutil.which("docker"):
        print("Docker не найден в PATH", file=sys.stderr)
        return 1
    try:
        services = compose_services()
        statuses = compose_status()
    except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        print(f"Не удалось получить состояние Compose: {exc}", file=sys.stderr)
        return 1
    print_public_urls()
    print_services(services, statuses)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
