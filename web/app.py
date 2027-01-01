"""
Member 4: Flask Web Dashboard for Lab PC Manager.
Runs on FLASK_HOST:FLASK_PORT from config.py with locally bundled Bootstrap CSS.
"""

import sqlite3

from flask import Flask, flash, redirect, render_template, request, url_for

from config import FLASK_HOST, FLASK_PORT
from web import db, worker

app = Flask(__name__)
app.secret_key = "lab-pc-manager-local-secret"

db.init_db()


@app.route("/", methods=["GET"])
def index():
    """Render the main dashboard with lab PCs, manifest packages, and task logs."""
    pcs = db.get_all_pcs()
    packages = worker.load_manifest()
    tasks = db.get_recent_tasks(limit=50)
    return render_template("index.html", pcs=pcs, packages=packages, tasks=tasks)


@app.route("/pcs/add", methods=["POST"])
def add_pc():
    """Register a new Windows or Linux lab PC in SQLite."""
    hostname = request.form.get("hostname", "").strip()
    ip = request.form.get("ip", "").strip()
    mac = request.form.get("mac", "").strip()
    os_type = request.form.get("os_type", "").strip().lower()
    ssh_user = request.form.get("ssh_user", "").strip()

    if not hostname or not ip or os_type not in ("windows", "linux") or not ssh_user:
        flash("Please fill in Hostname, IP, valid OS (windows/linux), and SSH User.", "danger")
        return redirect(url_for("index"))

    try:
        db.add_pc(hostname=hostname, ip=ip, mac=mac, os_type=os_type, ssh_user=ssh_user)
        flash(f"Added lab PC '{hostname}' ({ip}).", "success")
    except sqlite3.IntegrityError:
        flash(f"A lab PC with IP '{ip}' is already registered.", "warning")

    return redirect(url_for("index"))


@app.route("/pcs/<int:pc_id>/delete", methods=["POST"])
def delete_pc(pc_id: int):
    """Delete a lab PC and its task history."""
    pc = db.get_pc_by_id(pc_id)
    if not pc:
        flash("Lab PC not found.", "warning")
    else:
        db.delete_pc(pc_id)
        flash(f"Removed lab PC '{pc['hostname']}'.", "info")
    return redirect(url_for("index"))


@app.route("/tasks/install", methods=["POST"])
def queue_install():
    """Queue a silent software install task for a target PC."""
    pc_id = request.form.get("pc_id", type=int)
    package_id = request.form.get("package_id", "").strip()

    pc = db.get_pc_by_id(pc_id) if pc_id else None
    pkg = worker.find_package_by_id(package_id) if package_id else None

    if not pc or not pkg:
        flash("Invalid PC or package selected.", "danger")
        return redirect(url_for("index"))

    db.enqueue_task(pc_id=pc["id"], action_type="install", payload=package_id)
    flash(f"Queued install of '{pkg['name']}' for '{pc['hostname']}'.", "success")
    return redirect(url_for("index"))


@app.route("/tasks/cleanup", methods=["POST"])
def queue_cleanup():
    """Queue a safe student-folder cleanup task for a target PC."""
    pc_id = request.form.get("pc_id", type=int)
    pc = db.get_pc_by_id(pc_id) if pc_id else None

    if not pc:
        flash("Invalid PC selected.", "danger")
        return redirect(url_for("index"))

    db.enqueue_task(pc_id=pc["id"], action_type="cleanup")
    flash(f"Queued student cleanup for '{pc['hostname']}'.", "success")
    return redirect(url_for("index"))


@app.route("/worker/poll", methods=["POST"])
def manual_poll():
    """Trigger an immediate TCP Port-22 check and queued task run."""
    worker.run_poll_cycle()
    flash("Refreshed PC statuses and processed queued tasks.", "info")
    return redirect(url_for("index"))


if __name__ == "__main__":
    db.init_db()
    worker.start_worker()
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False)
