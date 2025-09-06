from django.http import JsonResponse , HttpResponse
from django.views.decorators.http import require_GET
from django.views.decorators.csrf import csrf_exempt
from .services import *
from .ai_reply import generate_ai_reply
from .mongo import comments_collection , message_collection ,faq_collection
import json
import re
import datetime

@require_GET
def fetch_and_reply(request):
    posts = get_page_posts()
    if not posts:
        return JsonResponse({"message": "No posts found"})

    all_comments = []

    #Fetch all posts' comments and store them in DB
    for post in posts:
        comments = get_post_comments(post["id"])
        for comment in comments:
            user_msg = comment.get("message", "")
            if user_msg:
                comment_data = {
                    "post_id": post["id"],
                    "comment_id": comment.get("id"),
                    "message": user_msg,
                    "from": comment.get("from", {}),
                }
                all_comments.append(comment_data)

                #Always update or insert
                comments_collection.update_one(
                    {"comment_id": comment.get("id")},
                    {"$set": comment_data},
                    upsert=True
                )

    # Find comments not replied yet
    not_replied_comments = list(comments_collection.find({"replied": {"$ne": True}}))

    final_replies = []

    if not_replied_comments:
        combined_messages = "\n".join(
            [f"Comment {i+1} (id={c['comment_id']}): {c['message']}" for i, c in enumerate(not_replied_comments)]
        )

        batched_reply = generate_ai_reply(
            "You are a helpful Facebook Page Assistant."
            "For each comment, classify it into one of these categories:\n"
            "1. FAQ (support/product info)\n"
            "2. General engagement (casual, greetings, etc.)\n"
            "3. Positive feedback (praise, compliments)\n"
            "4. Negative feedback (complaints, issues)\n\n"
            "Generate polite, professional, and engaging replies.\n"
            "- FAQs → provide clear helpful answers.\n"
            "- General → reply in friendly, conversational tone.\n"
            "- Positive → thank warmly and encourage.\n"
            "- Negative → apologize politely, empathize, and offer help.\n\n"
            f"Here are some Facebook comments:\n{combined_messages}\n\n"
            f"Please generate a JSON array of replies with only this format:\n"
            f'[{{"reply": "..."}}]'
        )

        print("RAW AI REPLY:", batched_reply)

        clean_json = re.sub(r"```(?:json)?", "", batched_reply, flags=re.IGNORECASE).strip()

        try:
            parsed = json.loads(clean_json)
            if isinstance(parsed, str):
                parsed = json.loads(parsed)

            for comment, parsed_reply in zip(not_replied_comments, parsed):
                reply_text = parsed_reply.get("reply") if isinstance(parsed_reply, dict) else None
                final_replies.append({
                    "comment_id": comment["comment_id"],
                    "reply": reply_text
                })

        except json.JSONDecodeError as e:
            final_replies = [{"error": f"Could not parse AI response: {str(e)}", "raw": batched_reply}]

    # Send replies only to not replied comments
    for s in final_replies:
        id = s["comment_id"]
        reply = s["reply"]

        if reply:
            send_comment_reply(id, reply)
            comments_collection.update_one(
                {"comment_id": id},
                {"$set": {"replied": True, "reply_text": reply}},
                upsert=True
            )
        else:
            comments_collection.update_one(
                {"comment_id": id},
                {"$set": {"replied": False}},
                upsert=True
            )

    return JsonResponse({
        "comments_saved": len(all_comments),
        "new_replied": len(final_replies),
        "replies": final_replies
    })

def messages(request):
    raw_data = get_page_messages()
    faqs = list(faq_collection.find({}, {"_id": 0, "question": 1, "answer": 1}))

    faq_text = "\n".join([
        f"Q: {faq['question']}\nA: {faq['answer']}"
        for faq in faqs
    ])
    messages_list = []
    for conversation in raw_data:  # each conversation thread
        if "messages" in conversation and "data" in conversation["messages"]:
            for msg in conversation["messages"]["data"]:
                message_text = msg.get("message")
                message_id = msg.get("id")
                user_id = msg.get("from", {}).get("id")
                if user_id == PAGE_ID:
                    continue
                message_doc = {
                    "_id": message_id,
                    "message": message_text,
                    "user_id": user_id,
                    "replied": False,
                }

                message_collection.update_one(
                    {"_id": message_id},
                    {"$setOnInsert": message_doc},
                    upsert=True
                )
                messages_list.append(message_doc)
    not_replied = list(message_collection.find({"replied": {"$ne": True}}))
    final_replies = []

    if not_replied:
        combined_messages = "\n".join(
            [f"Messages {i + 1} (id={c['_id']}): {c['message']}" for i, c in enumerate(not_replied)]
        )

        batched_reply = generate_ai_reply(
            "You are a helpful Facebook Page Assistant."
            "For each Message, classify it into one of these categories and answer them in conversational manner:\n"
            "1. FAQ (support/product info)\n"
            "2. General engagement (casual, greetings, etc.)\n"
            "3. Positive feedback (praise, compliments)\n"
            "4. Negative feedback (complaints, issues)\n\n"
            "Generate polite, professional, and engaging replies.\n"
            f"- FAQs → {faq_text} Answer the FAQs from here\n"
            "- General → reply in friendly, conversational tone.\n"
            "- Positive → thank warmly and encourage.\n"
            "- Negative → apologize politely, empathize, and offer help.\n\n"
            f"Here are some Facebook Messages:\n{combined_messages}\n\n"
            f"Please generate a JSON array of replies with only this format:\n"
            "Don't add the greeting message in every answer just add greeting to greeting messages only"
            f'[{{"reply": "..."}}]'
        )

        print("RAW AI REPLY:", batched_reply)

        clean_json = re.sub(r"```(?:json)?", "", batched_reply, flags=re.IGNORECASE).strip()

        try:
            parsed = json.loads(clean_json)
            if isinstance(parsed, str):
                parsed = json.loads(parsed)

            for comment, parsed_reply in zip(not_replied, parsed):
                reply_text = parsed_reply.get("reply") if isinstance(parsed_reply, dict) else None
                final_replies.append({
                    "_id": comment["_id"],
                    "user_id":comment["user_id"],
                    "reply": reply_text
                })

        except json.JSONDecodeError as e:
            final_replies = [{"error": f"Could not parse AI response: {str(e)}", "raw": batched_reply}]

    # Send replies only to not replied comments
    for s in final_replies:
        id = s["user_id"]
        m_id = s["_id"]
        reply = s["reply"]

        if reply:
            reply_to_message(id, reply)
            message_collection.update_one(
                {"_id": m_id},
                {"$set": {"replied": True, "reply_text": reply}},
                upsert=True
            )
        else:
            message_collection.update_one(
                {"_id": m_id},
                {"$set": {"replied": False}},
                upsert=True
            )

    return JsonResponse({"messages": final_replies})


VERIFY_TOKEN = "Saad1712"

@csrf_exempt
def facebook_webhook(request):
    if request.method == "GET":
        # Verification from Facebook
        print("VERIFY REQUEST:", request.GET.dict())
        print("METHOD:", request.method)
        print("PATH:", request.path)
        print("RAW GET:", request.GET.dict())
        print("RAW BODY:", request.body.decode("utf-8", errors="ignore"))

        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if mode == "subscribe" and token == VERIFY_TOKEN:
            return HttpResponse(challenge)
        return HttpResponse("Invalid verification token", status=403)

    elif request.method == "POST":
        data = json.loads(request.body.decode("utf-8"))
        print("Webhook received:", data)

        if "entry" in data:
            new_messages = []
            for entry in data["entry"]:
                for messaging in entry.get("messaging", []):
                    if "message" in messaging and "text" in messaging["message"]:
                        message_text = messaging["message"]["text"]
                        user_id = messaging["sender"]["id"]
                        message_id = messaging["message"]["mid"]

                        # Save message in MongoDB (only if new)
                        message_doc = {
                            "_id": message_id,
                            "message": message_text,
                            "user_id": user_id,
                            "replied": False,
                        }
                        message_collection.update_one(
                            {"_id": message_id},
                            {"$setOnInsert": message_doc},
                            upsert=True
                        )
                        new_messages.append(message_doc)

            # Now check for not replied messages
            not_replied = list(message_collection.find({"replied": {"$ne": True}}))
            if not_replied:
                # Load FAQs
                faqs = list(faq_collection.find({}, {"_id": 0, "question": 1, "answer": 1}))
                faq_text = "\n".join([
                    f"Q: {faq['question']}\nA: {faq['answer']}"
                    for faq in faqs
                ])

                combined_messages = "\n".join(
                    [f"Message {i+1} (id={c['_id']}): {c['message']}" for i, c in enumerate(not_replied)]
                )

                # Batched AI prompt
                batched_reply = generate_ai_reply(
                    "You are a helpful Facebook Page Assistant."
                    "For each Message, classify it into one of these categories and answer them in conversational manner:\n"
                    "1. FAQ (support/product info)\n"
                    "2. General engagement (casual, greetings, etc.)\n"
                    "3. Positive feedback (praise, compliments)\n"
                    "4. Negative feedback (complaints, issues)\n\n"
                    "Generate polite, professional, and engaging replies.\n"
                    f"- FAQs → {faq_text} Answer the FAQs from here\n"
                    "- General → reply in friendly, conversational tone.\n"
                    "- Positive → thank warmly and encourage.\n"
                    "- Negative → apologize politely, empathize, and offer help.\n\n"
                    f"Here are some Facebook Messages:\n{combined_messages}\n\n"
                    "Please generate a JSON array of replies with only this format:\n"
                    "Don't add the greeting message in every answer just add greeting to greeting messages only "
                    '[{"reply": "..."}]'
                )

                print("RAW AI REPLY:", batched_reply)

                # Clean and parse JSON
                clean_json = re.sub(r"```(?:json)?", "", batched_reply, flags=re.IGNORECASE).strip()
                final_replies = []

                try:
                    parsed = json.loads(clean_json)
                    if isinstance(parsed, str):
                        parsed = json.loads(parsed)

                    for comment, parsed_reply in zip(not_replied, parsed):
                        reply_text = parsed_reply.get("reply") if isinstance(parsed_reply, dict) else None
                        if reply_text:
                            reply_to_message(comment["user_id"], reply_text)
                            message_collection.update_one(
                                {"_id": comment["_id"]},
                                {"$set": {"replied": True, "reply_text": reply_text}},
                                upsert=True
                            )
                            final_replies.append({
                                "_id": comment["_id"],
                                "user_id": comment["user_id"],
                                "reply": reply_text
                            })

                except json.JSONDecodeError as e:
                    print("JSON parsing error:", str(e))
                    final_replies = [{"error": f"Could not parse AI response: {str(e)}", "raw": batched_reply}]

        return HttpResponse("EVENT_RECEIVED", status=200)