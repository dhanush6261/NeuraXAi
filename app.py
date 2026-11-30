
from flask import Flask, Response, jsonify, render_template, request

from core import config, memory
from core.chat import stream_reply
from core.intent import classify, extract_name, shortcut_reply
from core.facts import parse, reply as fact_reply
from core.language import detect_language
from core.llm import OllamaError, ask_llm_stream
from core.memory import (
    create_session,
    delete_session,
    get_history,
    get_facts,
    get_session_messages,
    get_user_name,
    list_sessions,
    list_memory_facts,
    save_message,
    update_memory_fact,
    delete_memory_fact,
    clear_memory,
    save_user_name,
    session_exists,
    search_messages,
)
from core.prompt import build_prompt


app = Flask(
    __name__,
    template_folder="web/templates",
    static_folder="web/static"
)

# Reject oversized bodies before they are read. A JSON-escaped character can
# take up to 12 bytes ("\ud83d\ude00"), plus room for the other fields.
app.config["MAX_CONTENT_LENGTH"] = config.MAX_MESSAGE_CHARS * 12 + 1024


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify(error="Request body is too large"), 413


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/sessions", methods=["GET", "POST"])
def sessions():
    if request.method == "GET":
        return jsonify(sessions=list_sessions())

    return jsonify(create_session()), 201


@app.route("/sessions/<int:session_id>", methods=["DELETE"])
def remove_session(session_id):
    if not delete_session(session_id):
        return jsonify(error="session not found"), 404
    return "", 204


@app.route("/sessions/<int:session_id>/messages")
def session_messages(session_id):
    if not session_exists(session_id):
        return jsonify(error="session not found"), 404
    return jsonify(messages=get_session_messages(session_id))


@app.route("/search")
def search():
    query = request.args.get("q", "")
    if not isinstance(query, str):
        return jsonify(error="q must be a string"), 400
    return jsonify(results=search_messages(query))


@app.route("/facts", methods=["GET", "PUT", "DELETE"])
def facts():
    if request.method == "GET":
        return jsonify(facts=list_memory_facts())

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Request body must be a JSON object"), 400
    category = data.get("category")
    value = data.get("value")
    if not isinstance(category, str) or not isinstance(value, str):
        return jsonify(error="category and value must be strings"), 400

    if request.method == "PUT":
        previous_value = data.get("previous_value")
        if previous_value is not None and not isinstance(previous_value, str):
            return jsonify(error="previous_value must be a string"), 400
        if not update_memory_fact(category, previous_value, value):
            return jsonify(error="memory entry could not be updated"), 404
        return jsonify(facts=list_memory_facts())

    if not delete_memory_fact(category, value):
        return jsonify(error="memory entry not found"), 404
    return jsonify(facts=list_memory_facts())


@app.route("/memory", methods=["DELETE"])
def remove_memory():
    clear_memory()
    return "", 204


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Request body must be a JSON object"), 400

    session_id = data.get("session_id", 1)
    if isinstance(session_id, bool) or not isinstance(session_id, int) or session_id < 1:
        return jsonify(error="session_id must be a positive integer"), 400
    memory_on = data.get("memory", True)
    if not isinstance(memory_on, bool):
        return jsonify(error="memory must be true or false"), 400
    # Preserve the memory-OFF guarantee for the legacy default session: it
    # should not create the database merely to validate an otherwise empty turn.
    if session_id != 1 or memory_on:
        if not session_exists(session_id):
            return jsonify(error="session not found"), 404

    message = data.get("message", "")
    if not isinstance(message, str):
        return jsonify(error="message must be a string"), 400
    if len(message) > config.MAX_MESSAGE_CHARS:
        return jsonify(error=f"message must not exceed {config.MAX_MESSAGE_CHARS} characters"), 413

    user_msg = message.strip()

    if not user_msg:
        return jsonify(error="message must not be empty"), 400

    command = parse(user_msg)
    if command:
        if not memory_on:
            return Response("Memory is off, so I can't manage saved memories.", mimetype="text/plain")
        response = fact_reply(command, memory)
        save_message("user", user_msg, session_id)
        save_message("assistant", response, session_id)
        return Response(response, mimetype="text/plain")

    language = detect_language(user_msg)

    # Deterministic shortcuts
    intent = classify(user_msg)
    if intent:
        user_name = (
            get_user_name()
            if memory_on and intent == "ask_name"
            else None
        )
        reply = shortcut_reply(intent, language, user_name)

        if memory_on:
            save_message("user", user_msg, session_id)
            save_message("assistant", reply, session_id)

        return Response(reply, mimetype="text/plain")

    # Explicit name capture
    name = extract_name(user_msg)
    if name:
        if memory_on:
            save_user_name(name)
            reply = f"Got it. Your name is {name}."
            save_message("user", user_msg, session_id)
            save_message("assistant", reply, session_id)
        else:
            reply = (
                f"Nice to meet you, {name}. "
                "Memory is off, so I won't remember your name."
            )

        return Response(reply, mimetype="text/plain")

    # Build the LLM prompt (memory OFF -> no name, no history)
    history = get_history(session_id).strip() if memory_on else ""
    user_name = get_user_name() if memory_on else None
    prompt = build_prompt(user_msg, language, user_name=user_name, history=history, facts=get_facts() if memory_on else None)

    # Handle initial Ollama failures
    chunks = iter(ask_llm_stream(prompt))
    try:
        first = next(chunks, "")
    except OllamaError as err:
        return jsonify(error=str(err)), 503

    return Response(
        stream_reply(
            chunks,
            first,
            user_msg,
            memory_on,
            lambda role, content: save_message(role, content, session_id),
        ),
        mimetype="text/plain",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=config.DEBUG)
