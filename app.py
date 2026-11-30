
from flask import Flask, Response, jsonify, render_template, request

from core import config
from core.chat import stream_reply
from core.intent import classify, extract_name, shortcut_reply
from core.language import detect_language
from core.llm import OllamaError, ask_llm_stream
from core.memory import (
    get_history,
    get_user_name,
    save_message,
    save_user_name,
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


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Request body must be a JSON object"), 400

    memory_on = data.get("memory", True)
    if not isinstance(memory_on, bool):
        return jsonify(error="memory must be true or false"), 400

    message = data.get("message", "")
    if not isinstance(message, str):
        return jsonify(error="message must be a string"), 400
    if len(message) > config.MAX_MESSAGE_CHARS:
        return jsonify(error=f"message must not exceed {config.MAX_MESSAGE_CHARS} characters"), 413

    user_msg = message.strip()

    if not user_msg:
        return jsonify(error="message must not be empty"), 400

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
            save_message("user", user_msg)
            save_message("assistant", reply)

        return Response(reply, mimetype="text/plain")

    # Explicit name capture
    name = extract_name(user_msg)
    if name:
        if memory_on:
            save_user_name(name)
            reply = f"Got it. Your name is {name}."
            save_message("user", user_msg)
            save_message("assistant", reply)
        else:
            reply = (
                f"Nice to meet you, {name}. "
                "Memory is off, so I won't remember your name."
            )

        return Response(reply, mimetype="text/plain")

    # Build the LLM prompt (memory OFF -> no name, no history)
    history = get_history().strip() if memory_on else ""
    user_name = get_user_name() if memory_on else None
    prompt = build_prompt(user_msg, language, user_name=user_name, history=history)

    # Handle initial Ollama failures
    chunks = iter(ask_llm_stream(prompt))
    try:
        first = next(chunks, "")
    except OllamaError as err:
        return jsonify(error=str(err)), 503

    return Response(
        stream_reply(chunks, first, user_msg, memory_on, save_message),
        mimetype="text/plain",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=config.DEBUG)
