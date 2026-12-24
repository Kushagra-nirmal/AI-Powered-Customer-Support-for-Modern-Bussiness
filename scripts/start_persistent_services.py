import os
import sys
import time
import socket
import subprocess
import urllib.request
import json
import re

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT_DIR)

PG_BIN = r"C:\Program Files\PostgreSQL\18\bin\postgres.exe"
PG_DATA = os.path.join(ROOT_DIR, "pgdata")
PG_LOG = os.path.join(ROOT_DIR, "logs", "postgres.log")
API_LOG = os.path.join(ROOT_DIR, "logs", "api_server.log")
TUNNEL_LOG = os.path.join(ROOT_DIR, "tunnel.log")
PYTHON_EXE = os.path.join(ROOT_DIR, ".venv", "Scripts", "python.exe")
CLOUDFLARED = os.path.join(ROOT_DIR, "cloudflared.exe")
TUNNEL_FILE = os.path.join(ROOT_DIR, "src", "static", "tunnel_url.txt")

DETACHED_FLAGS = (
    subprocess.DETACHED_PROCESS
    | subprocess.CREATE_NEW_PROCESS_GROUP
    | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
)

def is_port_open(port, host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0

def clean_stale_pid():
    pid_file = os.path.join(PG_DATA, "postmaster.pid")
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r") as f:
                first_line = f.readline().strip()
                if first_line:
                    pid = int(first_line)
                    # Check if process is running
                    try:
                        import psutil
                        if not psutil.pid_exists(pid):
                            os.remove(pid_file)
                            print(f"[Postgres] Cleaned stale postmaster.pid (PID {pid})")
                    except ImportError:
                        # Fallback using tasklist
                        res = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True)
                        if str(pid) not in res.stdout:
                            os.remove(pid_file)
                            print(f"[Postgres] Cleaned stale postmaster.pid (PID {pid})")
        except Exception as e:
            print(f"[Postgres] Warning checking pid: {e}")

def start_postgres():
    if is_port_open(5433):
        print("[Postgres] Already active on port 5433.")
        return True

    print("[Postgres] Starting detached PostgreSQL on port 5433...")
    clean_stale_pid()
    os.makedirs(os.path.join(ROOT_DIR, "logs"), exist_ok=True)
    log_file = open(PG_LOG, "a", encoding="utf-8")
    
    cmd = [PG_BIN, "-D", PG_DATA, "-p", "5433"]
    subprocess.Popen(
        cmd,
        stdout=log_file,
        stderr=log_file,
        cwd=ROOT_DIR,
        creationflags=DETACHED_FLAGS,
        close_fds=True
    )

    for i in range(20):
        time.sleep(0.5)
        if is_port_open(5433):
            print("[Postgres] Successfully listening on port 5433.")
            return True
    print("[Postgres] ERROR: PostgreSQL failed to start.")
    return False

def start_backend():
    if is_port_open(8000):
        try:
            req = urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)
            if req.status == 200:
                print("[Backend] Already healthy on port 8000.")
                return True
        except Exception:
            pass

    print("[Backend] Starting detached Uvicorn server on port 8000...")
    os.makedirs(os.path.join(ROOT_DIR, "logs"), exist_ok=True)
    log_file = open(API_LOG, "a", encoding="utf-8")
    
    env = os.environ.copy()
    env["APP_ENV"] = "development"
    env["PORT"] = "8000"
    env["HOST"] = "0.0.0.0"

    cmd = [PYTHON_EXE, "run.py"]
    subprocess.Popen(
        cmd,
        stdout=log_file,
        stderr=log_file,
        cwd=ROOT_DIR,
        env=env,
        creationflags=DETACHED_FLAGS,
        close_fds=True
    )

    for i in range(30):
        time.sleep(0.5)
        if is_port_open(8000):
            try:
                req = urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)
                if req.status == 200:
                    data = json.loads(req.read().decode("utf-8"))
                    print(f"[Backend] Healthy! Status: {data.get('status')} Components: {data.get('components')}")
                    return True
            except Exception:
                pass
    print("[Backend] ERROR: Backend failed to become healthy.")
    return False

def start_tunnel():
    print("[Tunnel] Checking Cloudflare Quick Tunnel...")
    if os.path.exists(TUNNEL_LOG):
        try:
            os.remove(TUNNEL_LOG)
        except Exception:
            pass

    cmd = [
        CLOUDFLARED,
        "tunnel",
        "--url", "http://127.0.0.1:8000",
        "--protocol", "http2",
        "--edge-ip-version", "4",
        "--logfile", TUNNEL_LOG
    ]
    subprocess.Popen(
        cmd,
        cwd=ROOT_DIR,
        creationflags=DETACHED_FLAGS,
        close_fds=True
    )

    public_url = ""
    for i in range(30):
        time.sleep(0.5)
        if os.path.exists(TUNNEL_LOG):
            try:
                with open(TUNNEL_LOG, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    matches = re.findall(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", content)
                    if matches:
                        public_url = matches[-1]
                        break
            except Exception:
                pass

    if public_url:
        print(f"[Tunnel] Active public URL: {public_url}")
        try:
            with open(TUNNEL_FILE, "w", encoding="utf-8") as f:
                f.write(public_url)
        except Exception:
            pass
        return public_url
    else:
        print("[Tunnel] Warning: Quick tunnel did not return a public URL in time.")
        return ""

if __name__ == "__main__":
    pg_ok = start_postgres()
    if not pg_ok:
        sys.exit(1)
    api_ok = start_backend()
    if not api_ok:
        sys.exit(1)
    tunnel_url = start_tunnel()
    print("\n" + "="*60)
    print("ALL SERVICES ARE PERSISTENTLY ONLINE AND IMMUNE TO CTRL+C!")
    print("Local App:   http://127.0.0.1:8000/")
    if tunnel_url:
        print(f"Public App:  {tunnel_url}")
    print("="*60)
