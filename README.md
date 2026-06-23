# AI Phone Simulator

## 📌 Overview

AI Phone Simulator is a Flask web app that looks like a smartphone in the browser. It includes a home screen, app icons, fake signal and battery indicators, theme switching, and several mini apps powered by the OpenAI API.

## 🎯 Features

- Phone-shaped browser interface
- AI Assistant powered by the OpenAI Responses API
- Messages app with conversational AI replies
- Notes CRUD with search
- Contacts CRUD with Pydantic validation
- Calendar events
- Basic calculator
- Smart Suggestions app
- AI Search app
- Light, dark, blue, and green themes
- JSON file storage for beginner-friendly persistence

## 🛠 Tech Stack
- Python
- Flask
- Pydantic
- OpenAI Python SDK
- HTML
- CSS
- JavaScript for the calculator


## 📸 Demo

<img src="images/demo.gif" width="600"/>

## Run It

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export OPENAI_API_KEY="your_api_key_here"
flask --app app run --debug

```

## Future Ideas

- Add SQLite instead of JSON files
- Add voice input
- Add image upload for an AI camera
- Add flashcards and quizzes for an AI Study Buddy
- Add a budget tracker app
