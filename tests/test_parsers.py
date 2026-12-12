from app.parsers import analyze_file


def test_compose_inventory_extracts_services_ports_volumes_and_dependencies():
    result = analyze_file(
        "compose.yml",
        """services:
  api:
    image: example/api
    ports:
      - "8080:80"
    depends_on:
      - db
    volumes:
      - uploads:/data
  db:
    image: postgres:16
volumes:
  uploads:
""",
    )

    assert result["type"] == "docker-compose"
    assert result["details"]["ports"] == ["8080:80"]
    assert result["details"]["volumes"] == ["uploads:/data"]
    assert result["details"]["services"][0]["depends_on"] == ["db"]


def test_nginx_extracts_proxy_and_tls_presence():
    result = analyze_file(
        "site.conf",
        """server {
  listen 443 ssl;
  server_name example.test;
  ssl_certificate /etc/ssl/site.pem;
  location / { proxy_pass http://api:8080; }
}""",
    )

    assert result["type"] == "nginx"
    assert result["details"]["listen"] == ["443 ssl"]
    assert result["details"]["upstreams"] == ["http://api:8080"]
    assert result["details"]["ssl_configured"] is True


def test_detects_deploy_and_firewall_files():
    script = analyze_file("deploy.sh", "docker compose up -d\n")
    firewall = analyze_file("firewall.sh", "ufw allow 443/tcp\n")

    assert script["details"]["operational_commands"] == ["docker compose up -d"]
    assert firewall["type"] == "firewall"
    assert firewall["details"]["rules"] == ["ufw allow 443/tcp"]
    assert firewall["details"]["ports"] == ["443"]


def test_invalid_compose_shape_returns_empty_inventory():
    result = analyze_file("docker-compose.yml", "- this is not a services map")

    assert result["type"] == "docker-compose"
    assert result["details"]["services"] == []


def test_compose_tolerates_null_and_scalar_fields():
    result = analyze_file(
        "docker-compose.yml",
        """services:
  app:
    ports: 8080
    volumes: null
networks:
  1: {}
  internal: {}
""",
    )

    assert result["details"]["services"][0]["ports"] == ["8080"]
    assert result["details"]["services"][0]["volumes"] == []
    assert result["details"]["networks"] == ["1", "internal"]
