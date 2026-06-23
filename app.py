from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import bleach
import markdown
from flask import Flask, jsonify, redirect, render_template, request, url_for
from dotenv import load_dotenv
from markupsafe import Markup
from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from models import Contact, Event, Message, Note

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
load_dotenv(BASE_DIR / ".env")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")
MARKDOWN_GUIDANCE = (
    " Format the response as compact Markdown. Use short headings, lists, tables, quotes, "
    "and fenced code blocks only when they make the answer easier to scan."
)

MARKDOWN_TAGS = {
    "a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3", "h4",
    "hr", "li", "ol", "p", "pre", "strong", "table", "tbody", "td", "th",
    "thead", "tr", "ul",
}
MARKDOWN_ATTRIBUTES = {
    "a": ["href", "title"],
    "code": ["class"],
}

AI_INSTRUCTIONS = {
    "assistant": (
        "You are Neo AI, the helpful assistant inside a phone simulator. Give accurate, "
        "friendly, concise answers. Help with schoolwork, coding, summaries, brainstorming, "
        "and travel planning. Use short lists when they improve readability."
    ),
    "messages": (
        "You are AI Friend in a casual text-message conversation. Reply naturally and warmly "
        "in one or two short paragraphs. Do not claim to be human."
    ),
    "suggestions": (
        "You are the recommendation app in a phone simulator. Give practical, specific "
        "recommendations for books, movies, travel, studying, or coding projects. Keep the "
        "answer concise and explain why each suggestion fits."
    ),
    "search": (
        "You are the AI Search app in a phone simulator. Answer with a clear explanation, "
        "a brief summary, and useful quick facts. Say when information may need verification."
    ),
}

FILES = {
    "notes": DATA_DIR / "notes.json",
    "contacts": DATA_DIR / "contacts.json",
    "events": DATA_DIR / "events.json",
    "messages": DATA_DIR / "messages.json",
}


@app.template_filter("markdown")
def render_markdown(value: str) -> Markup:
    rendered = markdown.markdown(
        value or "",
        extensions=["fenced_code", "tables", "sane_lists"],
    )
    sanitized = bleach.clean(
        rendered,
        tags=MARKDOWN_TAGS,
        attributes=MARKDOWN_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )
    return Markup(sanitized)


def ensure_data_files() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    for path in FILES.values():
        if not path.exists():
            path.write_text("[]", encoding="utf-8")


def load_items(name: str) -> list[dict]:
    ensure_data_files()
    return json.loads(FILES[name].read_text(encoding="utf-8"))


def save_items(name: str, items: list[dict]) -> None:
    ensure_data_files()
    FILES[name].write_text(json.dumps(items, indent=2), encoding="utf-8")


def next_id(items: list[dict]) -> int:
    return max((item.get("id", 0) for item in items), default=0) + 1


def to_dict(model) -> dict:
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


def remove_item(collection: str, item_id: int) -> None:
    items = [item for item in load_items(collection) if item.get("id") != item_id]
    save_items(collection, items)


def ai_reply(
    prompt: str,
    mode: str = "assistant",
    history: list[dict] | None = None,
) -> str:
    text = prompt.strip()
    if not text:
        return "Ask me anything and I will help."

    if not os.getenv("OPENAI_API_KEY"):
        return "OpenAI is not configured yet. Set OPENAI_API_KEY and restart the Flask app."

    input_messages = []
    for message in (history or [])[-10:]:
        input_messages.append({
            "role": "user" if message.get("sender") == "You" else "assistant",
            "content": message.get("text", ""),
        })
    input_messages.append({"role": "user", "content": text})

    try:
        response = OpenAI().responses.create(
            model=OPENAI_MODEL,
            instructions=(
                AI_INSTRUCTIONS.get(mode, AI_INSTRUCTIONS["assistant"])
                + MARKDOWN_GUIDANCE
            ),
            input=input_messages,
            max_output_tokens=500,
        )
        answer = response.output_text.strip()
        return answer or "OpenAI returned an empty response. Please try again."
    except OpenAIError:
        app.logger.exception("OpenAI request failed")
        return "I could not reach OpenAI right now. Check your API key, billing, and connection."


@app.context_processor
def inject_phone_status() -> dict:
    now = datetime.now()
    return {
        "phone_time": now.strftime("%I:%M").lstrip("0"),
        "phone_date": now.strftime("%A, %B %d"),
    }


@app.route("/")
def home():
    return render_template("home.html", active_app="home")


@app.route("/assistant", methods=["GET", "POST"])
def assistant():
    answer = ""
    question = ""
    if request.method == "POST":
        question = request.form.get("question", "")
        answer = ai_reply(question)
    return render_template("assistant.html", active_app="assistant", answer=answer, question=question)


@app.route("/messages", methods=["GET", "POST"])
def messages():
    items = load_items("messages")
    if request.method == "POST":
        text = request.form.get("text", "")
        try:
            user_message = to_dict(Message(id=next_id(items), sender="You", text=text))
            ai_message = to_dict(Message(
                id=user_message["id"] + 1,
                sender="AI Friend",
                text=ai_reply(text, mode="messages", history=items),
            ))
        except ValidationError as error:
            return render_template(
                "messages.html",
                active_app="messages",
                messages=items,
                error=error.errors()[0]["msg"],
            )
        items.extend([user_message, ai_message])
        save_items("messages", items)
        return redirect(url_for("messages"))
    return render_template("messages.html", active_app="messages", messages=items)


@app.route("/notes", methods=["GET", "POST"])
def notes():
    items = load_items("notes")
    query = request.args.get("q", "").strip().lower()
    if request.method == "POST":
        try:
            note = to_dict(Note(
                id=next_id(items),
                title=request.form.get("title", ""),
                content=request.form.get("content", ""),
            ))
        except ValidationError as error:
            return render_template(
                "notes.html",
                active_app="notes",
                notes=items,
                error=error.errors()[0]["msg"],
                query=query,
            )
        items.append(note)
        save_items("notes", items)
        return redirect(url_for("notes"))
    filtered = [
        note
        for note in items
        if not query or query in note["title"].lower() or query in note["content"].lower()
    ]
    return render_template("notes.html", active_app="notes", notes=filtered, query=query)


@app.route("/notes/<int:note_id>/edit", methods=["POST"])
def edit_note(note_id: int):
    items = load_items("notes")
    for index, note in enumerate(items):
        if note["id"] == note_id:
            items[index] = to_dict(Note(
                id=note_id,
                title=request.form.get("title", ""),
                content=request.form.get("content", ""),
            ))
            break
    save_items("notes", items)
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
def delete_note(note_id: int):
    remove_item("notes", note_id)
    return redirect(url_for("notes"))


@app.route("/contacts", methods=["GET", "POST"])
def contacts():
    items = load_items("contacts")
    if request.method == "POST":
        try:
            contact = to_dict(Contact(
                id=next_id(items),
                name=request.form.get("name", ""),
                phone=request.form.get("phone", ""),
                email=request.form.get("email", ""),
            ))
        except ValidationError as error:
            return render_template(
                "contacts.html",
                active_app="contacts",
                contacts=items,
                error=error.errors()[0]["msg"],
            )
        items.append(contact)
        save_items("contacts", items)
        return redirect(url_for("contacts"))
    return render_template("contacts.html", active_app="contacts", contacts=items)


@app.route("/contacts/<int:contact_id>/edit", methods=["POST"])
def edit_contact(contact_id: int):
    items = load_items("contacts")
    for index, contact in enumerate(items):
        if contact["id"] == contact_id:
            items[index] = to_dict(Contact(
                id=contact_id,
                name=request.form.get("name", ""),
                phone=request.form.get("phone", ""),
                email=request.form.get("email", ""),
            ))
            break
    save_items("contacts", items)
    return redirect(url_for("contacts"))


@app.route("/contacts/<int:contact_id>/delete", methods=["POST"])
def delete_contact(contact_id: int):
    remove_item("contacts", contact_id)
    return redirect(url_for("contacts"))


@app.route("/calendar", methods=["GET", "POST"])
def calendar():
    items = load_items("events")
    if request.method == "POST":
        try:
            event = to_dict(Event(
                id=next_id(items),
                title=request.form.get("title", ""),
                date=request.form.get("date", ""),
            ))
        except ValidationError as error:
            return render_template(
                "calendar.html",
                active_app="calendar",
                events=items,
                error=error.errors()[0]["msg"],
            )
        items.append(event)
        save_items("events", sorted(items, key=lambda item: item["date"]))
        return redirect(url_for("calendar"))
    return render_template("calendar.html", active_app="calendar", events=items)


@app.route("/calendar/<int:event_id>/delete", methods=["POST"])
def delete_event(event_id: int):
    remove_item("events", event_id)
    return redirect(url_for("calendar"))


@app.route("/calculator")
def calculator():
    return render_template("calculator.html", active_app="calculator")


@app.route("/suggestions", methods=["GET", "POST"])
def suggestions():
    answer = ""
    prompt = ""
    if request.method == "POST":
        prompt = request.form.get("prompt", "")
        answer = ai_reply(prompt, mode="suggestions")
    return render_template("suggestions.html", active_app="suggestions", answer=answer, prompt=prompt)


@app.route("/search", methods=["GET", "POST"])
def search():
    answer = ""
    question = ""
    if request.method == "POST":
        question = request.form.get("question", "")
        answer = ai_reply(question, mode="search")
    return render_template("search.html", active_app="search", answer=answer, question=question)


@app.route("/theme/<theme_name>")
def set_theme(theme_name: str):
    if theme_name not in {"light", "dark", "blue", "green"}:
        theme_name = "light"
    response = redirect(request.referrer or url_for("home"))
    response.set_cookie("theme", theme_name, max_age=60 * 60 * 24 * 365)
    return response


@app.route("/api/status")
def api_status():
    return jsonify({
        "status": "online",
        "app": "AI Phone Simulator",
        "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "openai_model": OPENAI_MODEL,
    })


if __name__ == "__main__":
    ensure_data_files()
    app.run(debug=True)
