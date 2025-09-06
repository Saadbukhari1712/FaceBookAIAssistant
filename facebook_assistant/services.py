import os, requests
from dotenv import load_dotenv

load_dotenv()

PAGE_ID = os.getenv("FB_PAGE_ID")
PAGE_TOKEN = os.getenv("FB_PAGE_TOKEN")
GRAPH_URL = "https://graph.facebook.com/v20.0"
M_TOKEN = os.getenv("MESSENGER_TOKEN")
def get_page_posts():
    url = f"{GRAPH_URL}/{PAGE_ID}/feed"
    params = {"fields": "id,message,created_time", "access_token": PAGE_TOKEN}
    res = requests.get(url, params=params).json()
    print("RAW RESPONSE:", res)
    return res.get("data", [])

def get_post_comments(post_id):
    url = f"{GRAPH_URL}/{post_id}/comments"
    params = {"fields": "id,from,message", "access_token": PAGE_TOKEN}
    res = requests.get(url, params=params).json()
    return res.get("data", [])

def send_comment_reply(comment_id, message):
    url = f"{GRAPH_URL}/{comment_id}/comments"
    data = {"message": message, "access_token": PAGE_TOKEN}
    res = requests.post(url, data=data).json()
    return res

def get_page_messages():
    url = f"{GRAPH_URL}/me/conversations"
    params = {"fields": "messages{message,from}", "access_token": M_TOKEN}
    res = requests.get(url, params=params).json()
    return res.get("data", [])
def reply_to_message(user_id, text):
    url = f"{GRAPH_URL}/me/messages"
    payload = {
        "recipient": {"id": user_id},
        "message": {"text": text}
    }
    params = {"access_token": M_TOKEN}

    response = requests.post(url, params=params, json=payload)
    print("SEND MESSAGE STATUS:", response.status_code, response.text)
    return response.json()