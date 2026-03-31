"""
Flask web server — serves the frontend and exposes the evaluation API.

Routes:
  GET  /              → frontend/index.html
  POST /api/evaluate  → accepts file uploads, returns JSON
  GET  /api/health    → health check
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from cli import evaluate
from output import format_result, format_comparison

FRONTEND_DIR = Path(__file__).parent / "frontend"
ALLOWED_EXTENSIONS = {".txt", ".md", ".json", ".log"}


def create_app() -> Flask:
    app = Flask(__name__, static_folder=str(FRONTEND_DIR))
    CORS(app)

    @app.route("/")
    def index():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.route("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "blasphemous-blade"})

    @app.route("/api/evaluate", methods=["POST"])
    def api_evaluate():
        files = request.files.getlist("transcripts")
        use_dynamic = request.form.get("dynamic", "true").lower() != "false"

        if not files or all(f.filename == "" for f in files):
            return jsonify({"error": "No transcript files provided."}), 400

        tmp_paths = []
        try:
            for f in files:
                if not f.filename:
                    continue
                ext = Path(f.filename).suffix.lower()
                if ext not in ALLOWED_EXTENSIONS:
                    return jsonify({"error": f"Unsupported file type: {ext}"}), 400

                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=ext, mode="wb"
                ) as tmp:
                    f.save(tmp)
                    tmp_paths.append(tmp.name)

            results = evaluate(tmp_paths, use_dynamic=use_dynamic)

            if len(results) == 1:
                payload = format_result(results[0])
            else:
                payload = format_comparison(results)

            return jsonify(payload)

        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

        finally:
            for p in tmp_paths:
                try:
                    os.unlink(p)
                except OSError:
                    pass

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
