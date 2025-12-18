from flask import Flask, render_template, request, jsonify
import json, os, re
import google.generativeai as genai

from dotenv import load_dotenv
load_dotenv()

# ✅ Verify the Gemini API key is loaded
if os.getenv("GEMINI_API_KEY"):
    print("✅ Gemini API Key loaded successfully.")
else:
    print("⚠️ GEMINI_API_KEY not found. Please check your .env file path.")

app = Flask(__name__)

from datetime import datetime

# ---------------- Gemini API ----------------


# ---------------- File Paths ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")
CALENDAR_FILE = os.path.join(BASE_DIR, "calendar.json")

def load_json(path):
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return []
    return []

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=4)

# ---------------- Sensitive Keywords ----------------
VIOLENCE_KEYWORDS = [r"\bkill\b", r"\bbeat\b", r"\bshoot\b", r"\bbrutal\b", r"\bstab\b"]
SEXUAL_MINOR_KEYWORDS = [r"\bminor\b", r"\bunderage\b", r"\bchild\b", r"\bteen\b"]
SEXUAL_ACTIVITY_KEYWORDS = [r"\bnudity\b", r"\bsex\b", r"\bsexual\b", r"\bporn\b"]

def detect_sensitive(tasks, user_age=None):
    blocked, flagged = [], []
    for i, t in enumerate(tasks):
        desc = (t.get("description") or "").lower()

        if any(re.search(p, desc) for p in VIOLENCE_KEYWORDS):
            blocked.append(i)
            continue

        if any(re.search(p, desc) for p in SEXUAL_ACTIVITY_KEYWORDS):
            if user_age and str(user_age).isdigit() and int(user_age) < 18:
                blocked.append(i)
            else:
                flagged.append(i)

        if any(re.search(p, desc) for p in SEXUAL_MINOR_KEYWORDS) and any(re.search(q, desc) for q in SEXUAL_ACTIVITY_KEYWORDS):
            blocked.append(i)

    if blocked:
        return {"status": "block", "items": blocked}
    if flagged:
        return {"status": "flag", "items": flagged}
    return {"status": "ok", "items": []}

# ---------------- AI Logic ----------------
def ai_prioritize_tasks(tasks, total_time):
    results, time_used = [], 0
    for t in tasks:
        priority = round(float(t["importance"]) / (float(t["days_left"]) + 1), 3)
        results.append({
            "description": t["description"],
            "type": t["type"],
            "importance": t["importance"],
            "days_left": t["days_left"],
            "estimate": t["estimate"],
            "priority": priority
        })

    results.sort(key=lambda x: x["priority"], reverse=True)

    for r in results:
        if time_used + int(r["estimate"]) <= total_time:
            r["allocatable"] = True
            time_used += int(r["estimate"])
        else:
            r["allocatable"] = False

    return results, time_used

def gemini_analyze_plan(tasks, results, total_time):
    try:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return "⚠️ Gemini not configured. Missing GEMINI_API_KEY."

        # Configure Gemini with the loaded API key
        genai.configure(api_key=api_key)

        model = genai.GenerativeModel("models/gemini-2.5-flash")
        prompt = (
            "Provide a short, 3–4 line summary of this user's productivity plan. "
            "Give one motivational or practical tip.\n\n"
            f"Total time: {total_time} minutes\nTasks:\n"
        )
        for t in results[:5]:
            prompt += f"- {t['description']} | Priority: {t['priority']}\n"

        response = model.generate_content(prompt)
        return response.text.strip()

    except Exception as e:
        return f"⚠️ Gemini analysis failed: {e}"


# ---------------- Main Route ----------------
@app.route("/", methods=["GET", "POST"])
def planner():
    history = load_json(HISTORY_FILE)
    calendar = load_json(CALENDAR_FILE)
    results, ai_feedback = None, None
    total_time, time_allocated = 0, 0

    if request.method == "POST":
        name = request.form.get("user_name") or "You"
        age = request.form.get("age") or "0"
        total_time = int(request.form.get("total_time") or 0)

        tasks = []
        for i in range(1, 11):
            desc = request.form.get(f"desc_{i}", "").strip()
            if not desc:
                continue
            tasks.append({
                "description": desc,
                "type": request.form.get(f"type_{i}", "Other"),
                "days_left": float(request.form.get(f"days_{i}", 0)),
                "estimate": int(request.form.get(f"estimate_{i}", 0)),
                "importance": float(request.form.get(f"importance_{i}", 0))
            })

        detection = detect_sensitive(tasks, age)
        if detection["status"] == "block":
            return render_template("planner.html",
                                   sensitive_block=True,
                                   sensitive_items=detection["items"],
                                   total_time=total_time,
                                   history=history,
                                   calendar=calendar)

        results, time_allocated = ai_prioritize_tasks(tasks, total_time)
        ai_feedback = gemini_analyze_plan(tasks, results, total_time)

        # Store in history
        history.append({
            "name": name,
            "age": age,
            "tasks": tasks,
            "results": results,
            "time_allocated": time_allocated,
            "total_time": total_time,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        save_json(HISTORY_FILE, history)

    return render_template(
        "planner.html",
        results=results,
        ai_feedback=ai_feedback,
        total_time=total_time,
        time_allocated=time_allocated,
        history=history,
        calendar=calendar
    )

# ---------------- Chatbot ----------------
@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message", "")
    if not user_message:
        return jsonify({"reply": "Please type something."})
    try:
        model = genai.GenerativeModel("models/gemini-2.5-flash")
        response = model.generate_content(user_message)
        return jsonify({"reply": response.text})
    except Exception as e:
        return jsonify({"reply": f"⚠️ Gemini Error: {e}"})

# ---------------- Calendar ----------------
@app.route("/calendar", methods=["POST"])
def add_calendar():
    data = request.get_json(force=True)
    date, desc = data.get("date"), data.get("desc")
    if not date or not desc:
        return jsonify({"success": False, "error": "Missing date or description"})

    calendar = load_json(CALENDAR_FILE)
    calendar.append({
        "date": date,
        "desc": desc,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(CALENDAR_FILE, calendar)
    return jsonify({"success": True, "calendar": calendar})

# ---------------- Delete History ----------------
@app.route("/delete_history", methods=["POST"])
def delete_history():
    data = request.get_json(force=True)
    idx = int(data.get("id", -1))
    history = load_json(HISTORY_FILE)
    if 0 <= idx < len(history):
        history.pop(idx)
        save_json(HISTORY_FILE, history)
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Invalid index"})

# ---------------- Run App ----------------
if __name__ == "__main__":
    for f in [HISTORY_FILE, CALENDAR_FILE]:
        if not os.path.exists(f):
            save_json(f, [])
    app.run(debug=True)
