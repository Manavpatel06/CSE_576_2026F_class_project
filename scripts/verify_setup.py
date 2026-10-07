import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "vendor/tau2-bench"
os.environ["TAU2_DATA_DIR"] = str(BENCH / "data")
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["LOGURU_LEVEL"] = "ERROR"
network_attempts = []


def block_network(*args, **kwargs):
    network_attempts.append("blocked")
    raise RuntimeError("Setup verification must remain offline")


socket.socket.connect = block_network
socket.socket.connect_ex = block_network
socket.create_connection = block_network

lock = json.loads((ROOT / "benchmark.lock.json").read_text())
commit = subprocess.check_output(
    ["git", "-c", "core.fsmonitor=false", "-C", str(BENCH), "rev-parse", "HEAD"], text=True
).strip()
assert commit == lock["commit"], "Benchmark revision differs from the pin"
assert importlib.metadata.version("tau2") == lock["package_version"]
assert sys.version_info[:2] in ((3, 12), (3, 13))
assert hashlib.sha256((BENCH / "uv.lock").read_bytes()).hexdigest() == lock["upstream_lock_sha256"]
for name, expected in lock["data_sha256"].items():
    assert hashlib.sha256((BENCH / name).read_bytes()).hexdigest() == expected, name

from tau2.data_model.message import ToolCall
from tau2.cli import main

sys.argv = ["tau2", "check-data"]
main()
domains = {}
for domain, expected_count in (("airline", 50), ("retail", 114), ("telecom", 114)):
    module = importlib.import_module(f"tau2.domains.{domain}.environment")
    tasks = module.get_tasks("base")
    all_tasks = module.get_tasks(None)
    assert len(tasks) == expected_count
    assert len({task.id for task in all_tasks}) == len(all_tasks)
    known_ids = {task.id for task in all_tasks}
    for split_ids in module.get_tasks_split().values():
        assert set(split_ids) <= known_ids
    environment = module.get_environment()
    assert environment.get_policy().strip()
    tools = environment.get_tools()
    assert tools
    for tool in tools:
        assert tool.model_dump(mode="json")
    state = tasks[0].initial_state
    if state is not None:
        environment.set_state(
            state.initialization_data,
            state.initialization_actions,
            state.message_history or [],
        )
    if domain == "telecom":
        name = "get_customer_by_id"
        arguments = {"customer_id": environment.tools.db.customers[0].customer_id}
        assert environment.get_user_tools()
    else:
        name = "get_user_details"
        arguments = {"user_id": next(iter(environment.tools.db.users))}
    before = (environment.get_db_hash(), environment.get_user_db_hash())
    response = environment.get_response(ToolCall(id="setup-check", name=name, arguments=arguments))
    assert not response.error, response.content
    assert json.loads(response.content)
    assert before == (environment.get_db_hash(), environment.get_user_db_hash())
    domains[domain] = {
        "base_tasks": len(tasks),
        "all_tasks": len(all_tasks),
        "agent_tools": len(tools),
        "user_tools": len(environment.get_user_tools()) if environment.user_tools else 0,
        "policy_loaded": True,
        "task_schema_and_splits_valid": True,
        "read_only_tool_lookup_passed": True,
        "database_unchanged_by_lookup": True,
    }
assert not network_attempts
report = {
    "status": "passed",
    "checked_at": datetime.now(ZoneInfo("America/Phoenix")).isoformat(),
    "benchmark_commit": commit,
    "tau2_package_version": importlib.metadata.version("tau2"),
    "python_version": sys.version.split()[0],
    "verified_data_files": len(lock["data_sha256"]),
    "domains": domains,
    "network_connection_attempts": len(network_attempts),
    "model_calls": 0,
    "benchmark_experiments": 0,
}
(ROOT / "reports").mkdir(exist_ok=True)
(ROOT / "reports/setup-verification.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
