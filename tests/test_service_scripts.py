from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_service_scripts_are_copy_paste_free() -> None:
    expected_scripts = [
        "start_server.sh",
        "stop_server.sh",
        "status_server.sh",
        "restart_server.sh",
        "tail_server_log.sh",
    ]

    for script_name in expected_scripts:
        script_path = PROJECT_ROOT / "scripts" / script_name
        assert script_path.exists(), f"{script_path} is missing"
        assert script_path.stat().st_mode & 0o111, f"{script_path} is not executable"


def test_start_script_uses_fixed_environment_port_and_project_log() -> None:
    start_script = (PROJECT_ROOT / "scripts" / "start_server.sh").read_text(encoding="utf-8")

    assert "/home/lby/miniforge3/envs/vllm16/bin/python" in start_script
    assert "--host" in start_script
    assert "0.0.0.0" in start_script
    assert "--port" in start_script
    assert "8866" in start_script
    assert "setsid" in start_script
    assert "/health" in start_script
    assert "curl -fsS" in start_script
    assert 'LOG_DIR="${PROJECT_ROOT}/logs"' in start_script
    assert 'LOG_FILE="${LOG_DIR}/$(date +%F).log"' in start_script
    assert "/tmp/serverfactory" not in start_script


def test_tail_log_script_reads_today_project_log() -> None:
    tail_script = (PROJECT_ROOT / "scripts" / "tail_server_log.sh").read_text(encoding="utf-8")

    assert 'LOG_DIR="${PROJECT_ROOT}/logs"' in tail_script
    assert 'LOG_FILE="${LOG_DIR}/$(date +%F).log"' in tail_script
    assert "tail -f" in tail_script


def test_status_script_checks_http_health() -> None:
    status_script = (PROJECT_ROOT / "scripts" / "status_server.sh").read_text(encoding="utf-8")

    assert "/health" in status_script
    assert "curl -fsS" in status_script
