"""
Flask application factory.
"""
import os
import logging
from flask import Flask, render_template, send_from_directory
from flask_cors import CORS
from app.config import config
from app.models.database import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(config_name: str = None) -> Flask:
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    # Use absolute path for templates and static files
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_dir = os.path.join(base_dir, "frontend", "templates")
    static_dir = os.path.join(base_dir, "frontend", "static")

    app = Flask(
        __name__,
        template_folder=template_dir,
        static_folder=static_dir,
        static_url_path="/static",
    )

    app.config.from_object(config.get(config_name, config["default"]))
    CORS(app)

    # Ensure data directories exist
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["PROCESSED_FOLDER"], exist_ok=True)

    # Initialize DB tables
    try:
        init_db()
        app.logger.info("Database initialized successfully")
    except Exception as e:
        app.logger.error(f"Database initialization failed: {e}")

    # Register blueprints
    from app.routes.health import health_bp
    from app.routes.upload import upload_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.chat import chat_bp
    from app.routes.filter import filter_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(filter_bp)

    # Frontend routes
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/dashboard/<dataset_id>")
    def dashboard_page(dataset_id: str):
        return render_template("dashboard.html", dataset_id=dataset_id)

    @app.route("/data/sample/<filename>")
    def serve_sample(filename: str):
        sample_dir = os.path.join(base_dir, "data", "sample")
        return send_from_directory(sample_dir, filename)

    @app.errorhandler(413)
    def too_large(e):
        return {"error": f"File too large. Maximum {app.config['MAX_UPLOAD_SIZE_MB']}MB."}, 413

    @app.errorhandler(404)
    def not_found(e):
        return {"error": "Not found"}, 404

    @app.errorhandler(500)
    def server_error(e):
        return {"error": "Internal server error"}, 500

    return app
