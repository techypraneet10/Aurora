import os
import sys
import sqlite3
import re
import json

def check_dbs():
    print("=== DATABASE INSPECTION ===")
    for db_path in ["aurora.db", "backend/aurora.db"]:
        if os.path.exists(db_path):
            size_mb = os.path.getsize(db_path) / (1024 * 1024)
            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            row_counts = {}
            for t in tables:
                try:
                    count = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                    row_counts[t] = count
                except Exception as e:
                    row_counts[t] = str(e)
            conn.close()
            print(f"Path: {db_path} ({size_mb:.2f} MB)")
            print(f"  Tables ({len(tables)}): {tables}")
            print(f"  Row counts: {row_counts}")
        else:
            print(f"Path: {db_path} NOT FOUND")
    print()

def check_data_dir():
    print("=== DATA DIRECTORY ===")
    if os.path.exists("backend/data"):
        for root, dirs, files in os.walk("backend/data"):
            total_size = sum(os.path.getsize(os.path.join(root, f)) for f in files)
            print(f"  {root}: {len(files)} files, {total_size / (1024*1024):.2f} MB")
            for f in files[:5]:
                print(f"    - {f} ({os.path.getsize(os.path.join(root, f)) / 1024:.1f} KB)")
            if len(files) > 5:
                print(f"    ... and {len(files) - 5} more files")
    print()

def check_scripts():
    print("=== SCRIPTS INSPECTION ===")
    for path in ["backend/scripts", "backend/app/scripts", "scratch"]:
        if os.path.exists(path):
            print(f"Directory: {path}")
            for f in os.listdir(path):
                fp = os.path.join(path, f)
                if os.path.isfile(fp):
                    print(f"  - {f} ({os.path.getsize(fp)} bytes)")
    print()

def check_references():
    print("=== FILE REFERENCES CHECK ===")
    targets = [
        "cloudflared.exe",
        "aurora.db",
        "backend/aurora.db",
        "AURORA_Complete_Project_Report.docx",
        "AURORA_SYSTEM_DOCUMENTATION.docx",
        "AURORA_SYSTEM_DOCUMENTATION.md",
        "AURORA_SYSTEM_DOCUMENTATION.pdf",
        "generate_complete_report.py",
        "run_ingestion.py",
        "export_docs.py",
        "scratch",
        "audit_metrics.py",
        "run_full_verification.py"
    ]
    # Scan all py, ts, tsx, yml, json, dockerfile, md files
    all_files = []
    for root, dirs, files in os.walk("."):
        if any(ignored in root for ignored in [".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"]):
            continue
        for f in files:
            all_files.append(os.path.join(root, f))

    ref_map = {t: [] for t in targets}
    for fpath in all_files:
        try:
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                for t in targets:
                    t_base = os.path.basename(t)
                    if t_base in content and fpath != os.path.join(".", t) and not fpath.endswith(t_base):
                        ref_map[t].append(fpath)
        except Exception:
            pass

    for t, refs in ref_map.items():
        print(f"Target '{t}': referenced in {len(refs)} files:")
        for r in refs[:5]:
            print(f"    <- {r}")
        if len(refs) > 5:
            print(f"    ... and {len(refs) - 5} more")
    print()

def check_python_dependencies():
    print("=== PYTHON REQUIREMENTS AUDIT ===")
    req_file = "backend/requirements.txt"
    if not os.path.exists(req_file):
        print("requirements.txt not found")
        return

    with open(req_file, "r") as f:
        declared_pkgs = []
        for line in f:
            line = line.strip().split("#")[0].strip()
            if line:
                pkg = re.split(r"[><=~!]", line)[0].strip()
                declared_pkgs.append((pkg, line))

    print(f"Declared packages in requirements.txt ({len(declared_pkgs)}):")
    
    # Scan python files in backend/ and tests/
    py_files = []
    for root in ["backend/app", "backend/scripts", "tests"]:
        if os.path.exists(root):
            for r, d, files in os.walk(root):
                if "__pycache__" in r:
                    continue
                for f in files:
                    if f.endswith(".py"):
                        py_files.append(os.path.join(r, f))

    imports = set()
    for pf in py_files:
        with open(pf, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                m1 = re.match(r"^import\s+([a-zA-Z0-9_\.]+)", line)
                m2 = re.match(r"^from\s+([a-zA-Z0-9_\.]+)\s+import", line)
                if m1:
                    imports.add(m1.group(1).split(".")[0])
                elif m2:
                    imports.add(m2.group(1).split(".")[0])

    print(f"Imported top-level modules across {len(py_files)} python files:")
    print(f"  {sorted(list(imports))}")
    
    # Map common pkg to import names
    pkg_to_import = {
        "fastapi": "fastapi",
        "uvicorn": "uvicorn",
        "pydantic": "pydantic",
        "pydantic-settings": "pydantic_settings",
        "google-genai": "google",
        "langgraph": "langgraph",
        "langchain": "langchain",
        "langchain-core": "langchain_core",
        "pandas": "pandas",
        "numpy": "numpy",
        "scipy": "scipy",
        "scikit-learn": "sklearn",
        "sqlglot": "sqlglot",
        "reportlab": "reportlab",
        "python-docx": "docx",
        "pytest": "pytest",
        "pytest-asyncio": "pytest_asyncio",
        "httpx": "httpx",
        "python-dotenv": "dotenv",
        "python-multipart": "multipart",
        "matplotlib": "matplotlib",
        "seaborn": "seaborn"
    }

    print("\nDependency Usage Analysis:")
    for pkg, full_line in declared_pkgs:
        mapped = pkg_to_import.get(pkg.lower(), pkg.lower().replace("-", "_"))
        is_used = mapped in imports
        status = "USED" if is_used else "CHECK"
        print(f"  [{status}] {full_line} (looks for '{mapped}')")
    print()

def check_frontend_dependencies():
    print("=== FRONTEND DEPENDENCIES AUDIT ===")
    pkg_json_path = "frontend/package.json"
    if not os.path.exists(pkg_json_path):
        print("frontend/package.json not found")
        return
    with open(pkg_json_path, "r") as f:
        pkg_data = json.load(f)

    deps = pkg_data.get("dependencies", {})
    dev_deps = pkg_data.get("devDependencies", {})
    print(f"Declared dependencies ({len(deps)}): {list(deps.keys())}")
    print(f"Declared devDependencies ({len(dev_deps)}): {list(dev_deps.keys())}")

    # Scan ts, tsx, css, html in frontend/src and root
    fe_files = []
    for r, d, files in os.walk("frontend/src"):
        for f in files:
            if f.endswith((".ts", ".tsx", ".css", ".html")):
                fe_files.append(os.path.join(r, f))

    all_fe_content = ""
    for ff in fe_files:
        with open(ff, "r", encoding="utf-8", errors="ignore") as f:
            all_fe_content += f.read() + "\n"

    print("\nFrontend Dependency Usage Analysis:")
    for d in deps:
        # Check if imported
        pattern = re.compile(rf"['\"]{re.escape(d)}(/.*)?['\"]")
        used = bool(pattern.search(all_fe_content))
        status = "USED" if used else "CHECK"
        print(f"  [{status}] {d}")

if __name__ == "__main__":
    check_dbs()
    check_data_dir()
    check_scripts()
    check_references()
    check_python_dependencies()
    check_frontend_dependencies()
