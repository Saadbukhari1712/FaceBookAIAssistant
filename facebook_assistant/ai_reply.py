import os
import google.generativeai as genai

genai.configure(
    api_key=os.environ["OPENAI_API_KEY"],
)
model = genai.GenerativeModel("gemini-1.5-flash")


def generate_ai_reply(user_message):

    response = model.generate_content(user_message)
    return response.text


