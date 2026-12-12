import re
from pathlib import PurePosixPath
from typing import Any

import yaml


def detect_type(filename: str, content: str) -> str:
    name = PurePosixPath(filename).name.lower()
    if "iptables" in name or "ufw" in name or "firewall" in name or name.endswith((".rules", ".firewall")):
        return "firewall"
    if name in {"docker-compose.yml", "docker-compose.yaml"}:
        return "docker-compose"
    if name.endswith((".yml", ".yaml")):
        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("services"), dict):
            return "docker-compose"
    if name.endswith((".sh", ".bash")):
        return "deploy-script"
    if name.endswith((".conf", ".nginx")) or re.search(r"(?m)^\s*(?:server|http|events)\s*\{", content):
        return "nginx"
    return "configuration"


def _compose(content: str) -> dict[str, Any]:
    try:
        document = yaml.safe_load(content) or {}
    except yaml.YAMLError:
        return {"services": [], "ports": [], "volumes": []}

    if not isinstance(document, dict):
        return {"services": [], "ports": [], "volumes": []}

    raw_services = document.get("services") or {}
    if not isinstance(raw_services, dict):
        raw_services = {}
    raw_networks = document.get("networks") or {}
    if not isinstance(raw_networks, dict):
        raw_networks = {}

    def as_list(value: Any) -> list[Any]:
        if value is None:
            return []
        return value if isinstance(value, list) else [value]

    services = []
    ports: set[str] = set()
    volumes: set[str] = set()
    for service_name, config in raw_services.items():
        if not isinstance(config, dict):
            continue
        service_ports = [str(port) for port in as_list(config.get("ports"))]
        service_volumes = [str(volume) for volume in as_list(config.get("volumes"))]
        dependencies = config.get("depends_on", [])
        if isinstance(dependencies, dict):
            dependencies = list(dependencies)
        services.append({
            "name": str(service_name),
            "image": config.get("image") or ("build context" if config.get("build") else "unspecified"),
            "ports": service_ports,
            "volumes": service_volumes,
            "depends_on": [str(item) for item in dependencies] if isinstance(dependencies, list) else [],
            "healthcheck": "configured" if config.get("healthcheck") else "not configured",
        })
        ports.update(service_ports)
        volumes.update(service_volumes)
    return {
        "services": services,
        "ports": sorted(ports),
        "volumes": sorted(volumes),
        "networks": sorted(str(network) for network in raw_networks),
    }


def _nginx(content: str) -> dict[str, Any]:
    return {
        "listen": sorted(set(re.findall(r"(?m)^\s*listen\s+([^;]+);", content))),
        "server_names": sorted(set(re.findall(r"(?m)^\s*server_name\s+([^;]+);", content))),
        "upstreams": sorted(set(re.findall(r"\bproxy_pass\s+([^;]+);", content))),
        "ssl_configured": bool(re.search(r"(?m)^\s*ssl_certificate\s+", content)),
    }


def _shell(content: str) -> dict[str, Any]:
    commands = [
        line.strip()
        for line in content.splitlines()
        if re.search(r"\b(?:docker\s+compose|docker-compose|systemctl|kubectl|helm)\b", line)
        and not line.lstrip().startswith("#")
    ]
    return {"operational_commands": commands[:30]}


def _firewall(content: str) -> dict[str, Any]:
    rules = [
        line.strip()
        for line in content.splitlines()
        if re.search(r"\bufw\s+(?:allow|deny|reject)\b|\biptables\b", line, re.IGNORECASE)
        and not line.lstrip().startswith("#")
    ]
    ports: set[str] = set()
    for rule in rules:
        ports.update(re.findall(r"--dport\s+(\d{1,5})", rule))
        ports.update(re.findall(r"\bufw\s+(?:allow|deny|reject)\s+(\d{1,5})(?:/tcp|/udp)?\b", rule, re.IGNORECASE))
    return {"rules": rules[:50], "ports": sorted(ports)}


def analyze_file(filename: str, content: str) -> dict[str, Any]:
    kind = detect_type(filename, content)
    extractors = {
        "docker-compose": _compose,
        "nginx": _nginx,
        "deploy-script": _shell,
        "firewall": _firewall,
    }
    return {
        "filename": PurePosixPath(filename).name,
        "type": kind,
        "details": extractors.get(kind, lambda _content: {})(content),
    }
