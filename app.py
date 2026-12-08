from flask import Flask, jsonify, render_template, request

from machines import PRIORITY_ORDER, screen
from parsers import parse_file

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/screen")
def api_screen():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="No file uploaded."), 400
    try:
        rows = parse_file(f.filename, f.read())
    except ValueError as e:
        return jsonify(error=str(e)), 422
    except Exception as e:  # corrupted / unreadable file
        return jsonify(error=f"Could not read the file: {e}"), 422

    results = []
    for section, comment in rows:  # only col 2 is read by the machines
        r = screen(comment)
        results.append({"section": section, "comment": comment, **r})
    results.sort(key=lambda r: PRIORITY_ORDER.index(r["priority"]))  # stable sort
    return jsonify(rows=results, order=PRIORITY_ORDER)


if __name__ == "__main__":
    app.run(debug=True)
