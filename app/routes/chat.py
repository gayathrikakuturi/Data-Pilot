"""
Chat route — handles user queries over a dataset via the LangGraph chat pipeline.
"""
import logging
import time
from flask import Blueprint, request, jsonify
from app.models.database import SessionLocal
from app.models.schemas import QueryLog
from app.services.dataset_service import load_dataset, get_metadata
from app.services.dashboard import update_dashboard_from_analysis, get_dashboard_state
from app.graph.workflow import run_chat_pipeline
from app.tools.visualization_tools import generate_initial_charts

logger = logging.getLogger(__name__)
chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/api/chat", methods=["POST"])
def chat():
    """
    POST /api/chat
    Body: { dataset_id, query, conversation_history (optional) }
    Returns: { insights, validation, tool_results_summary, dashboard_update, latency_ms }
    """
    start_time = time.time()
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request body required"}), 400

    dataset_id = data.get("dataset_id")
    query = data.get("query", "").strip()
    conversation_history = data.get("conversation_history", [])

    if not dataset_id:
        return jsonify({"error": "dataset_id is required"}), 400
    if not query:
        return jsonify({"error": "query is required"}), 400

    db = SessionLocal()
    try:
        # Load cleaned dataset
        df = load_dataset(db, dataset_id)
        meta_record = get_metadata(db, dataset_id)
        if not meta_record:
            return jsonify({"error": "Dataset metadata not found. Re-upload required."}), 404

        metadata = {
            "columns_info": meta_record.columns_info or {},
            "dimensions": meta_record.dimensions or [],
            "measures": meta_record.measures or [],
            "time_columns": meta_record.time_columns or [],
            "dataset_summary": "",
        }

        # Append current query to history for context
        conv_history = list(conversation_history)

        # Run chat pipeline
        final_state = run_chat_pipeline(
            df=df,
            dataset_id=dataset_id,
            user_query=query,
            conversation_history=conv_history,
            dataset_metadata=metadata,
        )

        insights = final_state.get("insights", "")
        validation = final_state.get("validation_result", {})
        tool_results = final_state.get("tool_results", {})
        analysis_plan = final_state.get("analysis_plan", {})
        elapsed_ms = int((time.time() - start_time) * 1000)

        # Update dashboard state
        dashboard_updated = False
        try:
            # Generate updated charts based on analysis plan
            updated_charts = _build_updated_charts(df, metadata, tool_results, analysis_plan)
            update_dashboard_from_analysis(
                db=db,
                dataset_id=dataset_id,
                active_analysis={
                    "query": query,
                    "plan": analysis_plan,
                    "results_summary": _results_summary(tool_results),
                },
                insight_panel=insights,
                chart_updates=updated_charts if updated_charts else None,
            )
            dashboard_updated = True
        except Exception as e:
            logger.warning(f"Dashboard update failed: {e}")

        # Log query
        try:
            log = QueryLog(
                dataset_id=dataset_id,
                user_query=query,
                analysis_plan=analysis_plan,
                agents_used=analysis_plan.get("agents_to_call", []),
                insights=insights,
                validation_passed=validation.get("passed"),
                critic_retries=final_state.get("retry_count", 0),
                total_latency_ms=elapsed_ms,
            )
            db.add(log)
            db.commit()
        except Exception as e:
            logger.warning(f"Query log failed: {e}")

        # Append to conversation history for client
        updated_history = conv_history + [
            {"role": "user", "content": query},
            {"role": "assistant", "content": insights},
        ]

        return jsonify({
            "insights": insights,
            "validation": {
                "passed": validation.get("passed", True),
                "severity": validation.get("severity", "none"),
                "issues": validation.get("issues", []),
                "retries": final_state.get("retry_count", 0),
            },
            "analysis_plan": analysis_plan,
            "dashboard_updated": dashboard_updated,
            "conversation_history": updated_history,
            "latency_ms": elapsed_ms,
        }), 200

    except FileNotFoundError:
        return jsonify({"error": "Dataset not found"}), 404
    except Exception as e:
        logger.exception(f"Chat failed: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()


def _results_summary(tool_results: dict) -> dict:
    """Lightweight summary of tool results for storage."""
    summary = {}
    for agent, results in tool_results.items():
        if isinstance(results, dict):
            summary[agent] = list(results.keys())
    return summary


def _build_updated_charts(df, metadata, tool_results, plan):
    """Build updated chart specs based on analysis results."""
    try:
        from app.tools.visualization_tools import line_chart_spec, bar_chart_spec

        charts = []
        time_cols = metadata.get("time_columns", [])
        primary = plan.get("primary_measure")
        group_by = plan.get("group_by", [])

        # Time series chart from analysis results
        ts_result = tool_results.get("analysis", {}).get("time_series")
        if ts_result and ts_result.get("result"):
            charts.append(line_chart_spec(
                ts_result["result"], "period", "value",
                title=f"{primary} Over Time (Analysis Focus)"
            ))

        # Top-N bar chart
        top_result = tool_results.get("analysis", {}).get("top_10")
        if top_result and top_result.get("result") and group_by:
            col = group_by[0]
            charts.append(bar_chart_spec(
                top_result["result"], col, f"sum_{primary}",
                title=f"Top {col.replace('_', ' ').title()} by {primary}",
                orientation="h",
            ))

        return charts if charts else None
    except Exception:
        return None
