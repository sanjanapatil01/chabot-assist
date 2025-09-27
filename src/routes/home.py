from flask import render_template, request, jsonify
from flask_login import current_user, login_required
from ..app import app
from ..utils.google_gen_ai import GoogleAPIHandler

# Initialize Gemini API handler
api_handler = GoogleAPIHandler()

@app.get("/")
@app.get("/home/")
@app.get("/index/")
def index():
    """Landing page"""
    return render_template("index.jinja", user=current_user)

@app.get("/chat/")
@login_required
def chat():
    """Chat UI page"""
    return render_template("chat.jinja", user=current_user)

@app.post("/api/v1/chat")
@app.post("/api/v1/chat/")
@login_required
def chat_api():
    """Chat API endpoint - handles user queries and returns Gemini response"""
    try:
        user_query = request.json.get("message", "").strip()
        if not user_query:
            return jsonify({"response": "Please provide a message."}), 400

        # Generate response using Gemini
        chat_response = api_handler.chat(user_query)

        # Debug logging (critical for verifying Gemini output)
        if chat_response:
            print(f"🔵 Chat Response from Gemini: {chat_response.response}")

        # Return proper JSON response
        if chat_response and chat_response.response:
            return jsonify({"response": chat_response.response})
        else:
            return jsonify({
                "response": "Sorry, I couldn't generate a response right now. Please try again."
            }), 500

    except Exception as e:
        print(f"❌ Error in chat_api: {e}")
        return jsonify({
            "response": f"An unexpected error occurred: {str(e)}"
        }), 500
@app.post("/api/v1/general_chat")
@login_required
def general_chat_api():
    """General Gemini chatbot without document context"""
    try:
        user_query = request.json.get("message", "").strip()
        if not user_query:
            return jsonify({"response": "Please provide a message."}), 400

        from ..utils.google_gen_ai import GoogleAPIHandler
        api_handler = GoogleAPIHandler()

        print(f"🟢 General Chat Query: {user_query}")
        response = api_handler.model.generate_content(user_query)

        if response and response.candidates:
            text = response.candidates[0].content.parts[0].text.strip()
            return jsonify({"response": text})

        return jsonify({"response": "No response generated from Gemini."}), 500
    except Exception as e:
        print(f"❌ General Gemini API Error: {e}")
        return jsonify({"response": f"Error: {str(e)}"}), 500
